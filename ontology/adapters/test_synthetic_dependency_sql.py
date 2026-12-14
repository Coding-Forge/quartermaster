"""Independent I4 static SQL and persisted-row adapter tests; never real SQL."""

import ast
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "contracts"))
from test_dependency_resolution import (
    DependencyFixture, EVIDENCE_LABELS, OTHER_UID, PROGRAM, SUPPLIER, canonical,
    is_group_payload_sql, module_tree, HistoryTarget, DependencyTableClient,
    require_closed_query, CLOSED_QUERY_SHA256, seal, sha,
)
from dependency_execution import DependencyReadGuard
from dependency_resolution import EvidenceBatch, MetadataResolutionProof, SelectedGroupResolutionProof
from adapters import synthetic_dependency_sql as sql
from operational_records import OperationalError


READ_TABLES = frozenset({
    "StoreState", "FormatRegistry", "Release", "CatalogVersion", "CatalogRevision",
    "SourceIdentity", "ReleaseSource", "RecordContract", "UseCase", "AssignmentRevision",
    "ExecutionBinding", "BindingRevision", "SourceSnapshot", "Dataset", "DatasetState",
    "IngestRun", "CalculationRun", "DatasetMember", "DatasetRecord", "HistoryStatus",
    "GroupHistory", "ManagedRecord", "RecordRevision", "RecordSegment",
    "RelationshipEndpoint", "EvidenceLink", "ChangeSet",
})


def assert_read_only_storage_select(test, statement):
    """Inspect the COMPLETE body, not merely the terminal SELECT in a CTE."""
    text = " ".join(statement.split())
    test.assertRegex(text, r"(?i)^(?:SELECT|WITH)\b")
    test.assertNotRegex(
        text, r"(?i)\b(?:INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|EXEC|EXECUTE|"
        r"TRUNCATE|INTO|GRANT|REVOKE|DENY|OPENROWSET|OPENDATASOURCE)\b")
    test.assertNotIn(";", text, "multiple statements are not the closed read vocabulary")
    ctes = set(re.findall(r"(?:^WITH|,)\s*(\w+)\s+AS\s*\(", text, re.IGNORECASE))
    sources = re.findall(r"\b(?:FROM|JOIN)\s+([^\s(,]+)", text, re.IGNORECASE)
    test.assertTrue(sources, "SQL must name a closed storage/JSON source")
    for source in sources:
        test.assertTrue(
            source == "OPENJSON" or source in ctes or (
                source.startswith("ontology_i2.") and source[12:] in READ_TABLES),
            "non-I2/non-CTE SQL source: " + source)
    # The protected six-role CTE projects a bounded, typed injected JSON array.
    # It is not SELECT * from storage. No other wildcard projection is allowed.
    without_typed_json = text.replace(
        "SELECT * FROM OPENJSON(?) WITH (", "SELECT role_id FROM OPENJSON(?) WITH (")
    test.assertNotRegex(without_typed_json, r"(?i)\bSELECT\s+\*")


class SyntheticDependencySqlBoundaryTests(unittest.TestCase):
    def test_reader_never_invokes_mutating_session_methods(self):
        for node in ast.walk(module_tree("adapters.synthetic_dependency_sql")):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                self.assertNotIn(
                    node.func.attr,
                    {"execute", "executemany", "executescript", "commit"},
                )

    def test_static_sql_contains_no_writes_or_live_gold_selects(self):
        # Inspect actual string constants rather than docstrings/comments.
        statements = []
        for node in ast.walk(module_tree("adapters.synthetic_dependency_sql")):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            text = node.value.strip()
            if re.match(r"^(SELECT|WITH|INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|EXEC)\b",
                        text, re.IGNORECASE):
                statements.append(text)
        self.assertTrue(statements, "reader must contain its static SELECT vocabulary")
        self.assertIn(sql.GROUP_SQL.strip(), statements, "WITH-led group query was not inspected")
        for statement in statements:
            with self.subTest(statement=statement):
                assert_read_only_storage_select(self, statement)

    def test_cte_read_only_check_rejects_writes_and_out_of_scope_sources_in_complete_body(self):
        for mutant in (
            sql.GROUP_SQL + "\nDELETE FROM ontology_i2.Dataset WHERE dataset_uid=?",
            sql.GROUP_SQL.replace("ontology_i2.GroupHistory", "dbo.qm_gold_exposure_evidence"),
            sql.GROUP_SQL.replace("ontology_i2.GroupHistory", "other_store.GroupHistory"),
        ):
            with self.subTest(mutant=mutant), self.assertRaises(AssertionError):
                assert_read_only_storage_select(self, mutant)

    def test_specialized_fake_dispatch_requires_complete_closed_query_bodies(self):
        for name in CLOSED_QUERY_SHA256:
            with self.subTest(query=name):
                require_closed_query(name, getattr(sql, name))

    def test_fetch_does_not_embed_interpolated_caller_sql(self):
        fetches = []
        for node in ast.walk(module_tree("adapters.synthetic_dependency_sql")):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "fetch"
            ):
                continue
            fetches.append(node)
            query = node.args[0] if node.args else next(
                (item.value for item in node.keywords if item.arg == "sql"), None
            )
            self.assertIsNotNone(query)
            self.assertNotIsInstance(query, (ast.JoinedStr, ast.BinOp))
            self.assertFalse(
                isinstance(query, ast.Call),
                "SQL must be a static statement, not a formatting call",
            )
            self.assertIn("max_rows", {item.arg for item in node.keywords})
        self.assertTrue(fetches, "reader must use the injected bounded fetch port")

    def test_inventory_is_bounded_length_metadata_not_payload_or_unbounded_fetch(self):
        statement = sql.HISTORY_INVENTORY_SQL
        self.assertIn("SELECT TOP (65)", statement)
        self.assertIn("h.change_seq<=?", statement)
        self.assertIn("DATALENGTH(h.group_bytes)", statement)
        self.assertIn("DATALENGTH(c.envelope)", statement)
        self.assertNotRegex(statement, r"SELECT\s+(?:TOP\s*\(\d+\)\s+)?h\.group_bytes")
        for field in ("record_bytes", "identity_bytes", "segment_bytes", "contract_bytes",
                      "provenance_bytes", "snapshot_bytes", "dataset_bytes"):
            self.assertIn("DATALENGTH(" + field + ")", statement) if "." not in field and field in {
                "contract_bytes", "provenance_bytes"} else self.assertRegex(
                    statement, r"DATALENGTH\(\w+\." + field + r"\)")

    def test_sql_binary_comparisons_encode_json_text_as_canonical_ascii_not_utf16(self):
        # OPENJSON/JSON_QUERY return nvarchar. Direct conversion to varbinary
        # produces UTF-16LE, not the retained ASCII-escaped UTF-8 bytes.
        for name, statement, expression in (
            ("segment-admission", sql.SEGMENTS_SQL,
             r"(?i)CONVERT\(varbinary\(max\),\s*CONVERT\(varchar\(max\),\s*admitted\.value\)\)"),
            ("change-envelope", sql.CHANGE_SQL,
             r"(?i)CONVERT\(varbinary\(max\),\s*CONVERT\(varchar\(max\),\s*JSON_QUERY\("),
        ):
            with self.subTest(predicate=name):
                self.assertRegex(statement, expression)

    def test_group_scope_gate_checks_persisted_role_identity_and_all_six_distinct_roles(self):
        normalized = " ".join(sql.GROUP_SQL.split())
        # Envelope-provided roles alone can be relabeled. Persisted protected
        # kind/definition/evidence identity must participate BEFORE bytes leave
        # the storage gate. Post-read OperationalValidator is too late.
        for column in ("m.record_kind", "m.definition_uid", "m.evidence_kind"):
            with self.subTest(column=column):
                self.assertIn(column, normalized)
        with self.subTest(predicate="six-distinct-roles"):
            self.assertRegex(normalized, r"(?i)COUNT\s*\(\s*DISTINCT\b")

    def test_evidence_and_group_queries_bind_exact_registration_membership_and_scope(self):
        for statement in (sql.EVIDENCE_SQL, sql.GROUP_SQL):
            self.assertIn("ontology_i2.DatasetMember", statement)
            self.assertIn("ontology_i2.DatasetRecord", statement)
            self.assertTrue("OPENJSON(?)" in statement)
            self.assertIn('program-id', statement)
            self.assertIn('supplier-id', statement)
            self.assertIn('as-of-date', statement)
            self.assertNotIn(SUPPLIER, statement)
            self.assertNotIn(PROGRAM, statement)
        for path in (
            "$.dataset.dataset_uid", "$.dataset.manifest_hash", "$.snapshot.snapshot_uid",
            "$.release.release_uid", "$.release.release_hash",
        ):
            self.assertIn(path, sql.GROUP_SQL)
        self.assertIn("JSON_QUERY(CONVERT(varchar(max),h.group_bytes),'$.source')", sql.GROUP_SQL)
        self.assertIn("=q.source_identity", sql.GROUP_SQL)
        self.assertIn("TOP (201)", sql.EVIDENCE_SQL)
        aliases = re.findall(r"\bAS\s+(\w+)\s*(?:,|\bFROM\b)", sql.EVIDENCE_SQL)
        self.assertEqual(tuple(aliases), EVIDENCE_LABELS)


class SyntheticDependencySqlTests(DependencyFixture, unittest.TestCase):
    def open(self, admission=None):
        return self.sql_reader.open(
            registration=self.registration, admission=admission or self.authority.current(),
            guard=DependencyReadGuard(self.time, self.cancel, self.time.monotonic()))

    def stage_matching_gate_representations(self, group):
        """Arrange adversarial synthetic bytes consistently, without a real store.

        This is NOT a valid-domain assertion or an authorization operation. It
        prevents a pre-read scope test from passing on unrelated byte/manifest/
        membership drift. Full payload semantic validation remains separate.
        """
        seal(group)
        change = group["change"]
        proposal = {key: value for key, value in group.items() if key != "change"}
        change["request_hash"] = sha({
            "domain": "ontology-synthetic-group-request-v1",
            "operation": "append-direct-dependency-group",
            "expected_store_generation": change["store_generation"],
            "expected_revisions": sorted([[r["record_uid"], r["revision"] - 1]
                                           for r in group["records"]]),
            "request_id": change["request_id"], "actor_ref": change["actor_ref"],
            "reason": change["reason"], "proposal_hash": sha(proposal),
        })
        seal(group)
        tables = self.sql_client.tables
        identities = {(r["record_uid"], r["revision"]) for r in group["records"]}
        for record in group["records"]:
            for stored in tables["RecordRevision"]:
                if (stored["record_uid"], stored["revision"]) == (
                    record["record_uid"], record["revision"]
                ):
                    stored.update(record_bytes=canonical(record), content_hash=record["content_hash"])
        tables["RecordSegment"] = [s for s in tables["RecordSegment"]
                                   if (s["record_uid"], s["revision"]) not in identities]
        for record in group["records"]:
            for segment in record["segments"]:
                tables["RecordSegment"].append({
                    "record_uid": record["record_uid"], "revision": record["revision"],
                    "segment_no": segment["segment_no"], "segment_bytes": canonical(segment),
                    **{key: segment[key] for key in ("snapshot_uid", "ingest_uid", "calculation_uid")},
                })
        dataset, snapshot, provenance = group["dataset"], group["snapshot"], group["provenance"]
        tables["DatasetMember"] = [m for m in tables["DatasetMember"]
                                   if m["dataset_uid"] != dataset["dataset_uid"]]
        tables["DatasetMember"].extend({
            "dataset_uid": dataset["dataset_uid"], "record_uid": r["record_uid"],
            "revision": r["revision"], "segment_no": s["segment_no"],
        } for r in group["records"] for s in r["segments"])
        for row in tables["Dataset"]:
            if row["dataset_uid"] == dataset["dataset_uid"]:
                row.update(dataset_bytes=canonical(dataset), manifest_hash=dataset["manifest_hash"])
        for row in tables["SourceSnapshot"]:
            if row["snapshot_uid"] == snapshot["snapshot_uid"]:
                row.update(snapshot_bytes=canonical(snapshot), manifest_hash=snapshot["manifest_hash"])
        for row in tables["BindingRevision"]:
            if row["dataset_uid"] == dataset["dataset_uid"]:
                row.update(dataset_manifest_hash=dataset["manifest_hash"],
                           snapshot_manifest_hash=snapshot["manifest_hash"])
        for row in tables["IngestRun"]:
            if row["ingest_uid"] == provenance["ingest_uid"]:
                row["provenance_bytes"] = canonical(provenance)
        for row in tables["CalculationRun"]:
            if row["calculation_uid"] == provenance["calculation_uid"]:
                row["provenance_bytes"] = canonical(provenance)
        for row in tables["GroupHistory"]:
            if row["change_seq"] == change["change_seq"]:
                row["group_bytes"] = canonical(group)
        for row in tables["ChangeSet"]:
            if row["change_seq"] != change["change_seq"]:
                continue
            envelope = json.loads(row["envelope"])
            envelope["group"] = group
            envelope["sql_request_hash"] = sha({
                "domain": "ontology-i2-sql-request-v1",
                "operation": "append-direct-dependency-group",
                "i1_request_hash": change["request_hash"], "selection": envelope["selection"],
            })
            row.update(change_hash=change["change_hash"], request_hash=envelope["sql_request_hash"],
                       envelope=canonical(envelope), audit_hash=sha(envelope))
            if tables["StoreState"][0]["last_change"] == change["change_seq"]:
                tables["StoreState"][0]["last_audit_hash"] = sha(envelope)

    def test_weakened_root_role_canonical_and_program_guards_cannot_use_fake_semantics(self):
        # A real successful control is essential: a fake that always rejects
        # queries would otherwise make every weakened-query control vacuous.
        self.verify(self.proof("execution"), "execution")
        statement = sql.GROUP_SQL
        root_start = statement.index("AND (SELECT COUNT(*) FROM OPENJSON(CONVERT(varchar(max),h.group_bytes)))=11")
        root_end = statement.index("AND (SELECT COUNT(*) FROM ontology_i2.DatasetRecord")
        canonical_guard = "rr.record_bytes=CONVERT(varbinary(max),CONVERT(varchar(max),r.value))"
        mutants = {
            "root-restrictions": statement[:root_start] + statement[root_end:],
            "protected-role": statement.replace("p.kind=m.record_kind", "1=1", 1),
            "canonical-record": statement.replace(canonical_guard, "1=1"),
            "canonical-or-tautology": statement.replace(
                canonical_guard, "(" + canonical_guard + " OR 1=1)"),
            "program-admission": statement.replace(
                """scope.value=JSON_VALUE(s.value,'$.payload."program-id"')""", "1=1"),
        }
        for name, mutant in mutants.items():
            with self.subTest(weakened_guard=name):
                self.assertNotEqual(mutant, statement)
                client = DependencyTableClient(self.retained, self.sql_client.tables)
                client.registration = self.registration
                reader = sql.SyntheticDependencySqlReader(
                    client=client, profile=self.dependencies.profile,
                    allowlist=self.dependencies.allowlist)
                delivered = []
                def watch(query, parameters, rows):
                    if is_group_payload_sql(query):
                        delivered.extend(rows)
                    return rows
                client.after_fetch = watch
                with patch.object(sql, "GROUP_SQL", mutant):
                    with reader.open(
                        registration=self.registration, admission=self.authority.current(),
                        guard=DependencyReadGuard(self.time, self.cancel, self.time.monotonic())
                    ) as scope:
                        with self.assertRaises(OperationalError) as caught:
                            reader.resolve_current(scope, phase="execution", supplier_id=SUPPLIER)
                self.assertEqual(caught.exception.code, "storage-unavailable")
                self.assertEqual(len(client.unsupported), 1)
                self.assertIn("closed-query-contract GROUP_SQL mismatch", client.unsupported[0][1])
                self.assertEqual(len(delivered), 0)
                self.assertTrue(all(session.closed for session in client.sessions))
                self.assertEqual(sum(e[0] == "rollback" for e in client.events), len(client.sessions))
        self.assert_clean()

    def test_metadata_resolves_only_references_even_with_missing_or_malformed_group_payload(self):
        for payload in (None, b"not-json"):
            with self.subTest(payload=payload):
                if payload is None:
                    self.sql_client.tables["GroupHistory"] = []
                else:
                    self.sql_client.tables["GroupHistory"] = [{
                        "group_uid": self.registration.group_uid, "change_seq": 10,
                        "format_id": "i1-canonical-json-0.1.0", "group_bytes": payload}]
                proof = self.proof()
                self.assertIsInstance(proof, MetadataResolutionProof)
                self.assertEqual(self.verify(proof).payload_validation, "not-performed")
        for event in self.sql_client.events:
            if event[0] == "sql":
                for forbidden in ("GroupHistory", "record_bytes", "segment_bytes", "envelope"):
                    self.assertNotIn(forbidden, event[1])
        self.assert_clean()

    def test_actual_adapter_baseline_and_explicit_rebound_correction_evidence(self):
        for revision, quantity in ((1, 2), (2, 3)):
            if revision == 2:
                self.apply_correction()
            with self.open() as scope:
                proof = self.sql_reader.resolve_current(
                    scope, phase="execution", supplier_id=SUPPLIER)
                self.verify(proof, "execution")
                batch = self.sql_reader.read_evidence(scope, proof=proof, supplier_id=SUPPLIER)
                self.assertEqual(batch.columns, EVIDENCE_LABELS)
                self.assertEqual(batch.rows[0][4], quantity)
                self.assertEqual(batch.rows[0][14], revision)
                self.assertEqual(batch.rows[0][15], 1)
            selected = [e for e in self.sql_client.events
                        if e[0] == "sql" and " AS SupplierId" in e[1]][-1]
            self.assertEqual(selected[3], 201)
            parameters = selected[2]
            group = self.selected_group()
            self.assertEqual(parameters[0], group["dataset"]["dataset_uid"])
            self.assertEqual(parameters[1], self.registration.source_uid)
            self.assertEqual(parameters[2], group["snapshot"]["snapshot_uid"])
            self.assertEqual(parameters[-3:-1], (SUPPLIER, "2026-12-01"))
            self.assertEqual(json.loads(parameters[-1]), [PROGRAM])
            self.assertNotIn(SUPPLIER, selected[1])
            group_query = [e for e in self.sql_client.events
                           if e[0] == "sql" and is_group_payload_sql(e[1])][-1]
            # The source-qualified scope is a canonical bound value, including
            # tenant/workspace; it is not reconstructed from a label by SQL.
            self.assertEqual(json.loads(group_query[2][-1]), group["source"])
        self.assert_clean()

    def test_64_group_and_8mib_preflight_boundaries_precede_all_payload_reads(self):
        reference = self.proof("execution").history.inventory.rows[0]
        base_admission = self.authority.current()
        limit = 8 * 1024 * 1024
        for case in ("64-groups", "65-groups", "8mib", "8mib-plus-one", "one-value-overflow"):
            with self.subTest(case=case):
                self.assert_clean()
                self.sql_client.events.clear()
                self.sql_client.sessions.clear()
                row = list(reference)
                through = 10
                if case.endswith("groups"):
                    through = 64
                    inventory = tuple((seq, *reference[1:6], 1, 1, 0)
                                      for seq in range(1, 66 if case == "65-groups" else 65))
                    targets = tuple(HistoryTarget(r[0], r[2], r[3], r[4], r[5])
                                    for r in inventory[:64])
                else:
                    row[8] = limit - row[6] - row[7] + (case == "8mib-plus-one")
                    if case == "one-value-overflow":
                        row[6] = 1024 * 1024 + 1
                    inventory = (tuple(row),)
                    targets = base_admission.history_targets
                def inventory_override(statement, parameters, rows):
                    if "SELECT TOP (65)" in statement:
                        self.assertEqual(parameters[-1], through)
                        return inventory
                    if "SELECT TOP (1) revision,change_seq,status" in statement:
                        return ((1, through, "sealed"),)
                    return rows
                self.sql_client.after_fetch = inventory_override
                admission = replace(base_admission, history_targets=targets)
                with self.open(admission) as scope:
                    try:
                        proof = self.sql_reader.resolve_current(
                            scope, phase="execution", supplier_id=SUPPLIER)
                    except OperationalError as error:
                        if case == "64-groups":
                            self.assertEqual(error.code, "selection-unproven")
                        else:
                            self.assertEqual(error.code, "request-too-large" if
                                             case == "one-value-overflow" else "capacity-unavailable")
                    else:
                        self.assertEqual(case, "8mib")
                        # The reservation accepts exactly 8 MiB, but these
                        # deliberately inflated length declarations are NOT
                        # accepted as a valid complete physical proof.
                        with self.assertRaises(OperationalError):
                            self.verify(proof, "execution")
                payload_reads = sum(is_group_payload_sql(e[1]) for e in self.sql_client.events
                                    if e[0] == "sql")
                self.assertEqual(payload_reads, 1 if case in {"64-groups", "8mib"} else 0)
                inventory_reads = [e for e in self.sql_client.events if e[0] == "sql"
                                   and "SELECT TOP (65)" in e[1]]
                self.assertEqual(len(inventory_reads), 1)
                self.assertEqual(inventory_reads[0][3], 65)
        self.assert_clean()

    def test_historical_target_subset_mismatch_denies_before_any_canonical_payload(self):
        self.apply_correction()
        admission = self.authority.current()
        with self.open(replace(admission, history_targets=(admission.history_targets[-1],))) as scope:
            with self.assertRaises(OperationalError):
                self.sql_reader.resolve_current(scope, phase="execution", supplier_id=SUPPLIER)
        self.assertFalse(any(is_group_payload_sql(e[1]) for e in self.sql_client.events if e[0] == "sql"))
        self.assert_clean()

    def test_duplicate_roles_hidden_fields_and_cross_identity_swaps_are_pre_read_failures(self):
        original = deepcopy(self.sql_client.tables)
        admission = self.authority.current()
        for fault in ("duplicate-role", "cross-identity", "hidden-root-field", "hidden-input"):
            self.sql_client.tables = deepcopy(original)
            stored = self.sql_client.tables["GroupHistory"][0]
            group = json.loads(stored["group_bytes"])
            if fault == "duplicate-role":
                group["records"][2] = deepcopy(group["records"][1])
            elif fault == "cross-identity":
                self.sql_client.tables["ManagedRecord"][0]["identity_bytes"] = (
                    self.sql_client.tables["ManagedRecord"][1]["identity_bytes"])
            elif fault == "hidden-root-field":
                group["hidden"] = {"program-id": "DEMO-PROG-999"}
            else:
                self.sql_client.tables["EvidenceLink"][0]["input_record_uid"] = OTHER_UID
            stored["group_bytes"] = canonical(group)
            delivered = []
            def watch(statement, parameters, rows):
                if is_group_payload_sql(statement):
                    delivered.extend(rows)
                return rows
            self.sql_client.after_fetch = watch
            with self.subTest(fault=fault):
                with self.assertRaises(OperationalError):
                    with self.open(admission) as scope:
                        self.sql_reader.resolve_current(
                            scope, phase="execution", supplier_id=SUPPLIER)
                self.assertEqual(len(delivered), 0)
                self.assert_clean()

    def test_empty_program_scope_denies_before_any_group_or_evidence_sql(self):
        with self.open(replace(self.authority.current(), program_ids=frozenset())) as scope:
            with self.assertRaises(OperationalError) as caught:
                self.sql_reader.resolve_current(scope, phase="execution", supplier_id=SUPPLIER)
            self.assertEqual(caught.exception.code, "scope-denied")
        self.assertFalse(any(e[0] == "sql" for e in self.sql_client.events))
        self.assert_clean()

    def test_exact_profile_allowlist_government_scope_and_tls_reject_before_client(self):
        profile = self.dependencies.profile
        changes = (
            {"host": "synthetic.database.windows.net"},
            {"host": "other.high-database.fabric.microsoft.us"},
            {"database": "other"}, {"authority": "https://login.microsoftonline.com"},
            {"scope": "https://database.windows.net/.default"},
            {"encrypt": False}, {"encrypt": 1}, {"trust_server_certificate": True},
            {"hostname_validation": False},
        )
        for change in changes:
            with self.subTest(change=change):
                reader = sql.SyntheticDependencySqlReader(
                    client=self.sql_client, profile=replace(profile, **change),
                    allowlist=self.dependencies.allowlist)
                with self.assertRaises(OperationalError):
                    with reader.open(
                        registration=self.registration, admission=self.authority.current(),
                        guard=DependencyReadGuard(self.time, self.cancel, 0)):
                        self.fail("untrusted profile opened")
        self.assertEqual(self.sql_client.sessions, [])

    def test_whole_group_mixed_program_closure_is_not_delivered(self):
        # Add an unauthorized timeline to a program while leaving the permitted
        # noon segment in place. The storage gate, not Python row filtering, must
        # withhold the WHOLE envelope. Physical bytes and member counts match;
        # rejection must not be caused by an unrelated representation mismatch.
        row = self.sql_client.tables["GroupHistory"][0]
        group = json.loads(row["group_bytes"])
        program = next(r for r in group["records"] if r["definition_id"] == "program")
        extra = deepcopy(program["segments"][0])
        extra["segment_no"] = 2
        extra["effective_from"] = "2026-12-01T12:30:00Z"
        extra["payload"]["program-id"] = "DEMO-PROG-999"
        program["segments"][0]["effective_to"] = extra["effective_from"]
        program["segments"].append(extra)
        self.stage_matching_gate_representations(group)
        stored_record = next(r for r in self.sql_client.tables["RecordRevision"]
                             if r["record_uid"] == program["record_uid"])
        self.assertEqual(stored_record["record_bytes"], canonical(program))
        stored_segments = [s["segment_bytes"] for s in self.sql_client.tables["RecordSegment"]
                           if s["record_uid"] == program["record_uid"]]
        self.assertEqual(set(stored_segments), {canonical(s) for s in program["segments"]})
        delivered = []
        def watch(statement, parameters, rows):
            if is_group_payload_sql(statement):
                delivered.extend(rows)
            return rows
        self.sql_client.after_fetch = watch
        with self.assertRaises(OperationalError):
            self.proof("execution")
        self.assertEqual(len(delivered), 0, "unauthorized whole-group payload left the SQL gate")
        # Positive pre-read control: admit BOTH timelines and the exact same
        # physical envelope now crosses the storage gate. This deliberately does
        # not claim OperationalValidator acceptance of the adversarial payload.
        admission = replace(self.authority.current(), program_ids=frozenset({PROGRAM, "DEMO-PROG-999"}))
        with self.open(admission) as scope:
            proof = self.sql_reader.resolve_current(scope, phase="execution", supplier_id=SUPPLIER)
        self.assertEqual(proof.group_bytes, canonical(group))
        self.assertEqual(len(delivered), 1)
        self.assert_clean()

    def test_relabeling_envelope_program_as_part_cannot_bypass_pre_read_program_scope(self):
        row = self.sql_client.tables["GroupHistory"][0]
        group = json.loads(row["group_bytes"])
        program = next(r for r in group["records"] if r["definition_id"] == "program")
        program["definition_id"] = "part"
        program["segments"][0]["payload"]["program-id"] = "DEMO-PROG-999"
        row["group_bytes"] = canonical(group)
        delivered = []
        def watch(statement, parameters, rows):
            if is_group_payload_sql(statement):
                delivered.extend(rows)
            return rows
        self.sql_client.after_fetch = watch
        try:
            self.proof("execution")
        except OperationalError:
            pass
        self.assertEqual(len(delivered), 0, "relabeled hidden-program payload crossed the read boundary")
        self.assert_clean()

    def test_bound_selected_membership_does_not_follow_current_heads_or_another_source(self):
        original = deepcopy(self.sql_client.tables)
        for table, field, value in (
            ("DatasetRecord", "selected_revision", 99),
            ("DatasetMember", "segment_no", 99),
            ("ManagedRecord", "source_uid", OTHER_UID),
            ("RecordRevision", "release_uid", OTHER_UID),
        ):
            with self.subTest(table=table):
                self.sql_client.tables = deepcopy(original)
                self.sql_client.tables[table][0][field] = value
                with self.assertRaises(OperationalError):
                    self.proof("execution")
        self.assert_clean()

    def test_200_201_rows_and_16_17_columns_are_checked_before_deduplication(self):
        with self.open() as scope:
            proof = self.sql_reader.resolve_current(scope, phase="execution", supplier_id=SUPPLIER)
            for count, width in ((200, 16), (201, 16), (1, 17)):
                def rows(statement, parameters, result):
                    if " AS SupplierId" in statement:
                        return ((result[0] + (("extra",) if width == 17 else ())),) * count
                    return result
                self.sql_client.after_fetch = rows
                with self.subTest(count=count, width=width):
                    if count == 200 and width == 16:
                        batch = self.sql_reader.read_evidence(
                            scope, proof=proof, supplier_id=SUPPLIER)
                        self.assertEqual(len(batch.rows), 200)
                    else:
                        with self.assertRaises(OperationalError):
                            self.sql_reader.read_evidence(scope, proof=proof, supplier_id=SUPPLIER)
        self.assert_clean()

    def test_projection_drift_binary_envelope_and_oversized_values_fail_closed(self):
        with self.open() as scope:
            proof = self.sql_reader.resolve_current(scope, phase="execution", supplier_id=SUPPLIER)
            for value in (b"{}", "x" * (1024 * 1024 + 1), {"rows": []}):
                def corrupt(statement, parameters, result):
                    if " AS SupplierId" in statement:
                        row = list(result[0])
                        row[0] = value
                        return (tuple(row),)
                    return result
                self.sql_client.after_fetch = corrupt
                with self.subTest(value_type=type(value).__name__), self.assertRaises(OperationalError):
                    self.sql_reader.read_evidence(scope, proof=proof, supplier_id=SUPPLIER)
        with self.assertRaises(OperationalError):
            EvidenceBatch(EVIDENCE_LABELS[::-1], ())
        self.assert_clean()

    def test_cleanup_occurs_on_read_failure_and_cleanup_errors_are_not_swallowed(self):
        for fault in ("read", "rollback", "close"):
            with self.subTest(fault=fault):
                self.sql_client.fail_cleanup = fault if fault != "read" else None
                def fail_read(statement, parameters, result):
                    if fault == "read":
                        raise RuntimeError("PRIVATE SQL error")
                    return result
                self.sql_client.after_fetch = fail_read
                with self.assertRaises(OperationalError):
                    self.proof()
                self.assert_clean()

    def test_fresh_recheck_rereads_released_bytes_declarations_and_status_not_cached_fingerprint(self):
        with self.open() as scope:
            first = self.sql_reader.resolve_current(scope)
            self.assertIsInstance(first, MetadataResolutionProof)
            scope.session.tables["CatalogRevision"][0]["state"] = "retired"
            second = self.sql_reader.recheck_current(scope)
            with self.assertRaises(OperationalError):
                self.verify(second)
            self.assertNotEqual(first, second)
        self.assert_clean()
