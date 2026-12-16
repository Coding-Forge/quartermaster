"""Inspect shipped lifecycle SQL; deliberately no pretend full SQL interpreter.

These are source-contract assertions. Fabric must separately qualify execution,
caller identity, permissions, JSON semantics, lock ordering and atomic rollback.
"""

import re
import unittest

from test_sql_artifacts import ONTOLOGY, executable_sql, routines_in


class PilotWorkflowSqlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = executable_sql(
            (ONTOLOGY / "migrations/cloud_pilot/0003_routines.sql").read_text())
        cls.routines = routines_in(cls.sql)
        cls.dispatch = cls.routines["dispatch"]

    def test_native_caller_binding_and_policy_precede_catalog_or_assignment_access(self):
        sql = self.dispatch
        self.assertIn("@pid int=USER_ID()", sql)
        self.assertRegex(sql, r"SELECT @sid=sid FROM sys\.database_principals WHERE principal_id=@pid AND type='E'")
        self.assertIn("WHERE principal_id=@pid AND principal_sid=@sid AND enabled=1", sql)
        self.assertIn("manifest_digest=CONVERT(binary(32),@policy_digest,2)", sql)
        self.assertRegex(sql, r"@pid IN\(0,1,2,3,4\)")
        bind = sql.index("WHERE principal_id=@pid AND principal_sid=@sid AND enabled=1")
        for table in ("CatalogVersion", "UseCaseAssignment", "CatalogRevision", "AssignmentRevision"):
            self.assertLess(bind, sql.index("ontology_pilot_synthetic." + table))
        for wrapper, body in self.routines.items():
            header = re.split(r"\bAS\b", body, maxsplit=1, flags=re.I)[0]
            self.assertNotRegex(header, r"(?i)@(?:actor|oid|tenant|person|role|grant)\w*\b")
        # No grant of private dispatcher/helper or base-table rights is shipped.
        self.assertNotRegex(self.sql, r"(?i)\bGRANT\b")

    def test_catalog_and_assignment_snapshot_head_and_audit_share_precommit_checks(self):
        sql = self.dispatch
        commit = sql.index("COMMIT TRANSACTION;")
        rollback = sql.index("IF XACT_STATE()<>0 ROLLBACK TRANSACTION;")
        self.assertGreater(rollback, commit)
        # Both mutation pipelines must insert exactly one authoritative audit,
        # join it to their complete snapshot/head, then commit before success.
        for domain, revision_table, head_table in (
            ("catalog", "CatalogRevision", "CatalogVersion"),
            ("assignment", "AssignmentRevision", "UseCaseAssignment"),
        ):
            insert = sql.index(f"INSERT ontology_pilot_synthetic.{revision_table}")
            audit_pattern = rf"INSERT ontology_pilot_synthetic\.AuditEvent VALUES\(\s*@request_id,'{domain}'"
            audits = list(re.finditer(audit_pattern, sql))
            self.assertEqual(len(audits), 1, domain)
            audit = audits[0].start()
            check = sql.index(f"IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.{head_table} h", audit)
            self.assertLess(insert, audit)
            self.assertLess(audit, check)
            self.assertLess(check, commit)
            self.assertIn("JOIN ontology_pilot_synthetic.AuditEvent a ON a.request_id=s.request_id",
                          sql[check:commit])
        self.assertIn("AND a.revision=s.revision AND a.action=s.action", sql)
        self.assertIn("s.document_hash=HASHBYTES('SHA2_256',s.document_bytes)", sql)
        self.assertLess(commit, sql.index("SELECT committed=CAST(1 AS bit)"))
        self.assertNotIn("TRY", sql[sql.index("INSERT ontology_pilot_synthetic.CatalogRevision"):commit],
                         "No audit failure may be swallowed by a nested TRY")

    def test_copy_save_and_all_lifecycle_mutations_advance_and_keep_cumulative_editor_exclusion(self):
        sql = self.dispatch
        self.assertRegex(sql, r"@sr<>TRY_CONVERT\(bigint,JSON_VALUE\(@input,'\$\.expected_source_revision'\)\)")
        self.assertIn("IF @sc<>@c AND EXISTS(SELECT 1 FROM ontology_pilot_synthetic.Catalog WHERE catalog_id=@c)", sql)
        self.assertIn("SET @r=0; SET @role='editor'; SET @state='draft'", sql)
        for field in ("reviewed_by", "reviewed_at", "published_at"):
            self.assertIn(f"JSON_MODIFY(@doc,'strict $.governance.{field}',NULL)", sql)
        self.assertIn("IF @state NOT IN('draft','validated','reviewed')", sql)
        self.assertIn("SET @validation=NULL; SET @reviewer=NULL; SET @reviewed=NULL; SET @reviewhash=NULL", sql)
        self.assertIn("EXEC ontology_pilot_synthetic.assert_preserved @old,@doc", sql)
        self.assertIn("EXEC ontology_pilot_synthetic.assert_catalog @doc", sql)
        self.assertIn("SET @r+=1", sql)
        self.assertIn("@expected<>@r", sql)
        self.assertIn("@r>=9007199254740991", sql)
        self.assertIn("((tenant_id=@tenant AND oid=@oid) OR person_ref=@person)", sql)
        self.assertIn("@operation IN('review_version','publish_version')", sql)
        self.assertIn("@validation IS NULL OR @validation<>@hash", sql)
        self.assertIn("@reviewhash IS NULL OR @reviewhash<>@hash", sql)
        self.assertRegex(sql, r"(?s)@action IN\('copy-draft','seed-draft','save-draft'\).*?INSERT ontology_pilot_synthetic\.VersionEditor")
        self.assertNotRegex(sql, r"(?i)\b(?:DELETE|UPDATE)\s+(?:FROM\s+)?ontology_pilot_synthetic\.VersionEditor\b")
        for state in ("draft", "validated", "reviewed", "published"):
            self.assertIn(f"@state<>'{state}'", sql)

    def test_pins_compare_every_field_history_filters_both_targets_and_retirement_never_rewrites_release(self):
        sql = self.dispatch
        assignment = sql[sql.index("ELSE IF @u IS NOT NULL"):sql.index("ELSE IF @c IS NOT NULL")]
        self.assertIn("@expected<>@r", assignment)
        self.assertIn("SET @r+=1", assignment)
        self.assertIn("SET @previous=@release", assignment)
        self.assertIn("SET @release=NULL; SET @state=NULL; SET @action='unassign'", assignment)
        self.assertIn("x.release_id IN(h.previous_target,h.target)", assignment)
        self.assertIn("g.principal_id=@pid AND g.catalog_id=x.catalog_id", assignment)
        self.assertLess(assignment.index("catalog_id=@c)"), assignment.index("IF @operation='list_assignment_history'"))
        self.assertIn("IF @operation='resolve_assignment'", assignment)
        self.assertIn("IF @release IS NULL THROW 51000,'assignment-unassigned',1", assignment)
        self.assertIn("IF @state='retired' THROW 51000,'target-retired',1", assignment)
        self.assertIn("IF @state IS NULL OR @state<>'published'", assignment)
        self.assertIn("FROM OPENJSON(@pin)", assignment)
        self.assertIn("FROM OPENJSON(@target)", assignment)
        self.assertGreaterEqual(assignment.count("EXCEPT SELECT"), 2)
        retire = sql[sql.index("IF @operation='retire_version'"):sql.index("IF @action IS NULL OR @role IS NULL")]
        self.assertIn("SET @state='retired'", retire)
        self.assertNotIn("JSON_MODIFY", retire)
        self.assertNotRegex(sql, r"(?i)\bUPDATE\s+ontology_pilot_synthetic\.Release\b")
        self.assertIn("release_bytes=@bytes", sql)
        self.assertIn("release_hash=HASHBYTES('SHA2_256',release_bytes)", sql)

    def test_seed_is_digest_permitted_draft_only_with_no_assignment_or_release_bootstrap(self):
        sql = self.dispatch
        seed = sql[sql.index("IF @operation='seed_draft'"):sql.index("SET @action='seed-draft';")]
        self.assertIn("ontology_pilot_synthetic.SeedPermit", seed)
        self.assertIn("catalog_digest=HASHBYTES('SHA2_256'", seed)
        self.assertIn("manifest_digest", seed)
        self.assertIn("JSON_VALUE(@input,'$.manifest_sha256')", seed)
        self.assertIn("@operation IN('copy_draft','seed_draft','save_draft')", sql)
        self.assertIn("JSON_VALUE(@doc,'$.governance.status')<>'draft'", sql)
        for field in ("reviewed_by", "reviewed_at", "published_at"):
            self.assertIn(f"JSON_VALUE(@doc,'$.governance.{field}') IS NOT NULL", sql)
        self.assertNotIn("INSERT ontology_pilot_synthetic.Release", seed)
        self.assertNotIn("INSERT ontology_pilot_synthetic.UseCaseAssignment", seed)
        self.assertIn("EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogVersion WHERE catalog_id=@c AND version=@v)", sql)


if __name__ == "__main__":
    unittest.main()
