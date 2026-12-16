"""Independent API18/ADR0010 artifact checks, not SQL execution or qualification.

These assertions inspect the shipped routines. They cannot establish Fabric
transaction isolation, permissions, principal identity, or JSON compatibility.
Behavioral adapter tests must separately exercise the real RPC serialization.
"""

from pathlib import Path
import re
import unittest


ONTOLOGY = Path(__file__).resolve().parents[2]
SCHEMA = "ontology_pilot_synthetic"
RUNTIME_ROUTINES = {
    "read_subject", "list_catalogs", "list_versions", "read_version",
    "list_version_history", "read_version_revision", "read_release",
    "read_assignment", "list_assignment_history", "resolve_assignment",
    "copy_draft", "save_draft", "validate_version", "review_version",
    "publish_version", "retire_version", "assign_release", "unassign",
}
TABLES = {
    "SchemaMigration", "StoreLock", "PolicyState", "PrincipalBinding",
    "CatalogGrant", "UseCaseGrant", "Catalog", "CatalogVersion",
    "CatalogRevision", "VersionEditor", "Release", "UseCaseAssignment",
    "AssignmentRevision", "AuditEvent",
}


def executable_sql(text):
    """Remove SQL comments while preserving quoted strings and identifiers."""
    tokens = re.compile(
        r"'(?:''|[^'])*'|\[(?:\]\]|[^\]])*\]|--[^\n]*|/\*.*?\*/",
        re.DOTALL,
    )
    return tokens.sub(
        lambda match: " " if match[0].startswith(("--", "/*")) else match[0],
        text,
    )


def routines_in(text):
    # GO is the SQL Server batch delimiter, never part of a routine body.
    result = {}
    for batch in re.split(r"(?im)^\s*GO\s*(?:--[^\n]*)?$", text):
        match = re.search(
            r"\bCREATE\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\s+"
            r"\[?ontology_pilot_synthetic\]?\s*\.\s*\[?(\w+)\]?",
            batch, re.IGNORECASE,
        )
        if match:
            name = match[1].lower()
            if name in result:
                raise AssertionError(f"Duplicate routine definition: {name}")
            result[name] = batch[match.end():]
    return result


class PilotSqlArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = sorted((ONTOLOGY / "migrations/cloud_pilot").rglob("*.sql"))
        if not paths:
            raise AssertionError("Missing pilot SQL migration artifacts")
        cls.sql = executable_sql("\n".join(path.read_text() for path in paths))
        cls.routines = routines_in(cls.sql)

    def test_pilot_schema_has_complete_persistence_and_fixed_rpc_surface(self):
        tables = set(re.findall(
            r"\bCREATE\s+TABLE\s+\[?ontology_pilot_synthetic\]?\s*\.\s*\[?(\w+)",
            self.sql, re.IGNORECASE,
        ))
        self.assertTrue(TABLES <= tables, f"Missing tables: {TABLES - tables}")
        self.assertTrue(
            RUNTIME_ROUTINES | {"seed_draft"} <= self.routines.keys(),
            f"Missing routines: {RUNTIME_ROUTINES | {'seed_draft'} - self.routines.keys()}",
        )
        self.assertNotRegex(
            self.sql.lower(),
            r"\b(?:ontology_i2|ontology_authority)\s*(?:\]?\s*\.)",
        )

    def test_rpc_parameters_cannot_supply_actor_grants_or_connection_identity(self):
        for name in sorted(RUNTIME_ROUTINES | {"seed_draft"}):
            with self.subTest(routine=name):
                body = self.routines[name]
                header = re.split(r"\bAS\b", body, maxsplit=1, flags=re.I)[0]
                parameters = re.findall(r"@(\w+)", header)
                self.assertFalse(
                    [p for p in parameters if re.search(
                        r"actor|principal|person|tenant|(?:^|_)oid(?:$|_)|"
                        r"role|grant|connection|credential|assertion|token|validated",
                        p, re.I,
                    )],
                    f"{name} accepts caller-controlled security authority",
                )
                self.assertNotRegex(body.upper(), r"\bEXECUTE\s+AS\s+(?:OWNER|SELF|'|N')")
        self.assertRegex(self.sql.upper(), r"\bUSER_ID\s*\(\s*\)")
        self.assertRegex(self.sql.lower(), r"\bsys\s*\.\s*database_principals\b")
        self.assertRegex(self.sql.lower(), r"\bsid\b")
        self.assertNotRegex(self.sql.upper(), r"\bSESSION_CONTEXT\s*\(")

    def test_every_top_level_rpc_owns_serializable_commit_and_rollback(self):
        # The implemented fixed wrappers delegate to one private transaction
        # owner. Check the actual call edge, not fictitious duplicated bodies.
        for name in sorted(RUNTIME_ROUTINES | {"seed_draft"}):
            with self.subTest(routine=name):
                self.assertRegex(
                    self.routines[name],
                    rf"(?i)^\s*@policy_digest varchar\(64\),@input nvarchar\(max\),"
                    rf"@request_id uniqueidentifier=NULL\s+AS EXEC "
                    rf"ontology_pilot_synthetic\.dispatch '{name}',"
                    rf"@policy_digest,@input,@request_id;\s*$",
                )
        body = self.routines["dispatch"].upper()
        self.assertRegex(body, r"\bSET\s+TRANSACTION\s+ISOLATION\s+LEVEL\s+SERIALIZABLE\b")
        self.assertRegex(body, r"@@TRANCOUNT<>0\s+THROW")
        self.assertRegex(body, r"\bBEGIN\s+TRAN(?:SACTION)?\b")
        self.assertRegex(body, r"\bROLLBACK(?:\s+TRAN(?:SACTION)?)?\b")
        self.assertRegex(body, r"\bBEGIN\s+CATCH\b")
        lock = re.search(r"\bSTORELOCK\b", body)
        self.assertIsNotNone(lock, "Dispatcher bypasses the common serialization lock")
        lock_statement = body[lock.start():].split(";", 1)[0]
        self.assertRegex(lock_statement, r"\bUPDLOCK\b")
        self.assertRegex(lock_statement, r"\bHOLDLOCK\b")
        for table in ("PRINCIPALBINDING", "CATALOGVERSION", "USECASEASSIGNMENT"):
            self.assertLess(lock.start(), re.search(rf"\b{table}\b", body).start())
        self.assertLess(body.index("COMMIT TRANSACTION"), body.index("SELECT COMMITTED=CAST(1"))

    def test_append_only_history_release_and_editor_records_are_not_rewritten(self):
        # API18 permits release_id completion on a newly inserted snapshot in
        # this same transaction, but no rewrite of a committed snapshot.
        protected = (
            "CatalogRevision", "AssignmentRevision", "AuditEvent",
            "Release", "VersionEditor",
        )
        for name in sorted(RUNTIME_ROUTINES | {"dispatch"}):
            for table in protected:
                with self.subTest(routine=name, table=table):
                    body = self.routines[name]
                    if table == "CatalogRevision":
                        bootstrap = (
                            r"(?i)UPDATE ontology_pilot_synthetic\.CatalogRevision SET release_id=@release"
                            r"\s+WHERE catalog_id=@c AND version=@v AND revision=@r "
                            r"AND request_id=@request_id AND release_id IS NULL;"
                        )
                        body = re.sub(bootstrap, "", body)
                    self.assertNotRegex(
                        body,
                        rf"(?i)\b(?:UPDATE|DELETE\s+(?:FROM\s+)?)\s+"
                        rf"(?:\[?{SCHEMA}\]?\s*\.\s*)?\[?{table}\]?\b",
                    )

    def test_runtime_permissions_are_not_schema_wide_or_owner_impersonation(self):
        sql = self.sql.upper()
        self.assertNotRegex(sql, r"\bGRANT\s+(?:CONTROL|ALTER|TAKE\s+OWNERSHIP|IMPERSONATE)\b")
        self.assertNotRegex(sql, r"\bGRANT\s+EXEC(?:UTE)?\s+ON\s+SCHEMA\s*::")
        self.assertNotRegex(sql, r"\bGRANT\s+(?:SELECT|INSERT|UPDATE|DELETE)\b")
        self.assertNotRegex(sql, r"\bEXEC(?:UTE)?\s*\(\s*@")
        self.assertNotRegex(sql, r"\bSP_EXECUTESQL\b")


if __name__ == "__main__":
    unittest.main()
