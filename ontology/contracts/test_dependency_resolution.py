"""Independent I4 proof tests and shared, persisted-I2 synthetic test fixtures.

The relational fake evaluates the closed query vocabulary, NOT target SQL syntax,
locking, collation, JSON semantics or live authorization.
"""

import ast
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from test_operational_records import GENERATION, OTHER_UID, by_role, canonical, seal, sha
from test_sql_repository import SqlFixture, TableClient, TableSession
from dependency_resolution import (
    ContractReference, DependencyRegistration, MetadataResolutionProof,
    SelectedGroupResolutionProof, StoredProjection, context_fingerprint,
    HistoricalGroupProof, HistoryTarget, RetainedHistoryProof,
    plan_fingerprint, verify_resolution_proof,
)
from operational_history import HistoryGap, HistoryState
from dependency_execution import (
    DependencyAdmission, DependencyCallContext, DependencyExecutionDependencies,
    DependencyExecutionService, DependencyExecutionSettings, DependencyMockPermit,
    DependencyReadGuard,
)
from adapters.synthetic_dependency_sql import SyntheticDependencySqlReader
from operational_records import OperationalError
from operational_example import synthetic_scenario

I4_MODULES = (
    "dependency_resolution",
    "dependency_execution",
    "adapters.synthetic_dependency_sql",
)

# Neither direct imports nor __import__/importlib of these packages belong in
# the offline integration. Pure retained validators and sql_profile are allowed.
FORBIDDEN_IMPORTS = frozenset({
    "azure", "msal", "pyodbc", "pymssql", "sqlalchemy", "requests", "httpx",
    "aiohttp", "urllib", "socket", "sqlite3", "fastapi", "uvicorn", "openai",
    "semantic_kernel", "local_api", "local_web", "local_tools",
    "delegated_sql", "authenticated_http", "authenticated_boundary",
    "authenticated_reads", "authenticated_contract",
})


def module_tree(name):
    """Read only one of the three approved implementation files."""
    if name not in I4_MODULES:
        raise AssertionError("not an I4 implementation module")
    path = ROOT.joinpath(*name.split(".")).with_suffix(".py")
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def imported_names(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                yield node.module
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.Call) and node.args:
            dynamic = (
                isinstance(node.func, ast.Name) and node.func.id == "__import__"
            ) or (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "import_module"
            )
            if dynamic:
                argument = node.args[0]
                if not isinstance(argument, ast.Constant) or not isinstance(
                    argument.value, str
                ):
                    raise AssertionError("computed dynamic import in offline module")
                yield argument.value


class DependencyResolutionBoundaryTests(unittest.TestCase):
    def test_new_modules_have_no_identity_driver_network_or_runtime_imports(self):
        for module in I4_MODULES:
            with self.subTest(module=module):
                for imported in imported_names(module_tree(module)):
                    self.assertTrue(
                        FORBIDDEN_IMPORTS.isdisjoint(imported.split(".")),
                        (module, imported),
                    )

    def test_imports_are_inert_in_fresh_network_and_store_blocked_process(self):
        # A fresh interpreter avoids a false pass due to an existing import
        # cache. An audit hook catches effects from transitive dependencies too.
        code = textwrap.dedent(
            """
            import importlib
            import sys

            forbidden = {
                "socket.connect", "socket.connect_ex", "socket.bind",
                "socket.getaddrinfo", "sqlite3.connect", "subprocess.Popen",
                "os.system", "os.putenv", "os.unsetenv",
            }

            def guard(event, args):
                if event in forbidden:
                    raise AssertionError("offline import side effect: " + event)
                if event == "open":
                    mode, flags = args[1], args[2]
                    if isinstance(mode, str) and any(c in mode for c in "wax+"):
                        raise AssertionError("offline import wrote a file")
                    if isinstance(flags, int) and flags & (1 | 2 | 64 | 512 | 1024):
                        raise AssertionError("offline import wrote a file")

            sys.addaudithook(guard)
            for name in (
                "dependency_resolution", "dependency_execution",
                "adapters.synthetic_dependency_sql",
            ):
                importlib.import_module(name)
            print("I4 imports inert")
            """
        )
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        # Do not inherit a developer-selected external module search path.
        environment["PYTHONPATH"] = str(ROOT)
        result = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=ROOT.parent,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "I4 imports inert")

    def test_resolution_does_not_depend_on_execution_or_sql_adapter(self):
        imports = set(imported_names(module_tree("dependency_resolution")))
        for forbidden in (
            "dependency_execution", "synthetic_dependency_sql", "sql_repository",
        ):
            self.assertFalse(
                any(forbidden in name.split(".") for name in imports), forbidden
            )


EVIDENCE_LABELS = (
    "SupplierId", "PartNumber", "ProgramId", "BOMId", "BOMQuantity", "SoleSource",
    "AsOfDate", "DatasetVersion", "CalculationVersion", "IsSynthetic",
    "ScheduleImpactCalculated", "ObjectSchema", "ObjectName",
    "record_uid", "record_revision", "segment_no",
)
SUPPLIER = "DEMO-SUP-001"
PROGRAM = "DEMO-PROG-001"
SUBJECT = "00000000-0000-4000-8000-000000000099"


def evidence_row(record, segment):
    p = segment["payload"]
    return tuple(p[key] for key in (
        "supplier-id", "part-number", "program-id", "bom-id", "bom-quantity",
        "sole-source", "as-of-date", "dataset-version", "calculation-version",
        "is-synthetic", "schedule-impact-calculated", "object-schema", "object-name",
    )) + (record["record_uid"], record["revision"], segment["segment_no"])


def is_group_payload_sql(statement):
    return "h.group_uid,h.change_seq,h.format_id,h.group_bytes" in " ".join(statement.split())


# Test-owned CLOSED vocabulary for the five statements whose JSON/aggregate
# semantics the relational fake models rather than parses. These fingerprints
# cover each ENTIRE whitespace-normalized body, including predicates, operators,
# CTEs and parameter positions. They are deliberately NOT read from the adapter
# or regenerated at test runtime. The inspected bodies include the protected
# role/identity, exact canonical bytes, whole-timeline program, root-field,
# supplier/date, membership, closure and length-allocation gates.
#
# Any SQL edit is unsupported by this fake until the query AND its modeled
# semantics receive independent review. This binding does not qualify SQL Server
# execution; it prevents the fake from silently supplying guards omitted by SQL.
CLOSED_QUERY_SHA256 = {
    "GROUP_SQL": "7be2c78ece5b33d90ef94de49507a9a5e74a176f423bbade879f3739dbbb8f1f",
    "SEGMENTS_SQL": "5369b6a4b1ba67a7b01b3d53b3f6d8adad94e4875ae77261ccf7e9f9b15fffde",
    "CHANGE_SQL": "e0ae054b9c856ff31dde2421034df5ddd3da1525a38687cabe659a84114b57da",
    "HISTORY_INVENTORY_SQL": "4237d1a136e532768162273eeab1af73b86e0946a674ed549a33098c9946d4fa",
    "EVIDENCE_SQL": "c7cf19bce27510bc948c7800edabc1656142a4a1429c80915e3407b857b12698",
}


def require_closed_query(name, statement):
    fingerprint = hashlib.sha256(" ".join(statement.split()).encode("utf-8")).hexdigest()
    if fingerprint != CLOSED_QUERY_SHA256[name]:
        raise AssertionError("closed-query-contract " + name + " mismatch")


def metadata_from_tables(tables, registration):
    """Independent authority projection from persisted rows, never reader output."""
    r = registration

    def rows(table, columns, **where):
        return tuple(tuple(row[c] for c in columns.split()) for row in tables.get(table, [])
                     if all(row[k] == value for k, value in where.items()))

    def only(table, **where):
        found = [row for row in tables.get(table, [])
                 if all(row[k] == value for k, value in where.items())]
        if len(found) != 1:
            raise AssertionError(("fixture expected one persisted row", table, where))
        return found[0]

    release = only("Release", release_uid=r.release_uid)
    catalog = only("CatalogVersion", version_uid=r.version_uid)
    current_catalog = only("CatalogRevision", version_uid=r.version_uid,
                           revision=catalog["head_revision"])
    assignment = only("UseCase", use_case_uid=r.use_case_uid)
    current_assignment = only("AssignmentRevision", use_case_uid=r.use_case_uid,
                              revision=assignment["head_revision"])
    bindings = rows("ExecutionBinding", "head_revision", binding_uid=r.binding_uid)
    binding = None if not bindings else only(
        "BindingRevision", binding_uid=r.binding_uid, revision=bindings[0][0])
    data = {
        "control": rows("StoreState", "store_generation last_change physical_schema_version "
                        "format_id restore_mode"),
        "format": rows("FormatRegistry", "format_bytes format_hash"),
        "release": rows("Release", "version_uid published_revision canonical_bytes release_hash "
                        "hash_domain approval_origin", release_uid=r.release_uid),
        "catalog": ((catalog["head_revision"], current_catalog["state"],
                     current_catalog["document_bytes"], current_catalog["document_hash"]),),
        "published": rows("CatalogRevision", "state document_bytes document_hash",
                          version_uid=r.version_uid, revision=release["published_revision"]),
        "catalog-max": ((max(row["revision"] for row in tables["CatalogRevision"]
                            if row["version_uid"] == r.version_uid),),),
        "source": rows("SourceIdentity", "tenant_uid workspace_uid source_id source_bytes",
                       source_uid=r.source_uid),
        "declaration": rows("ReleaseSource", "declaration_bytes",
                            release_uid=r.release_uid, source_uid=r.source_uid),
        "contracts": tuple(sorted(rows("RecordContract",
                          "contract_uid release_uid source_uid contract_bytes",
                          release_uid=r.release_uid, source_uid=r.source_uid))),
        "assignment": ((assignment["head_revision"], current_assignment["release_uid"],
                        current_assignment["release_hash"], current_assignment["action"]),),
        "assignment-max": ((max(row["revision"] for row in tables["AssignmentRevision"]
                               if row["use_case_uid"] == r.use_case_uid),),),
        "binding": () if binding is None else (
            tuple(binding[k] for k in (
                "revision", "use_case_uid", "assignment_revision", "source_uid", "release_uid",
                "dataset_uid", "dataset_manifest_hash", "snapshot_uid",
                "snapshot_manifest_hash", "action")),),
        "binding-max": ((None if binding is None else max(
            row["revision"] for row in tables["BindingRevision"]
            if row["binding_uid"] == r.binding_uid),),),
    }
    if binding is not None and binding["action"] != "unbind":
        dataset, snapshot = binding["dataset_uid"], binding["snapshot_uid"]
        states = [row for row in tables["DatasetState"] if row["dataset_uid"] == dataset]
        state = max(states, key=lambda row: row["revision"])
        data.update({
            "snapshot": rows("SourceSnapshot", "source_uid manifest_hash snapshot_bytes",
                             snapshot_uid=snapshot),
            "dataset": rows("Dataset", "release_uid source_uid snapshot_uid manifest_hash "
                            "dataset_bytes status", dataset_uid=dataset),
            "dataset-state": ((state["revision"], state["change_seq"], state["status"]),),
            "ingests": tuple(sorted(rows("IngestRun", "ingest_uid snapshot_uid provenance_bytes origin",
                                         snapshot_uid=snapshot))),
            "calculations": tuple(sorted(rows("CalculationRun",
                                 "calculation_uid dataset_uid ingest_uid provenance_bytes",
                                 dataset_uid=dataset))),
            "members": tuple(sorted(rows("DatasetMember", "record_uid revision segment_no",
                                         dataset_uid=dataset))),
            "selected": tuple(sorted(rows("DatasetRecord", "record_uid selected_revision",
                                          dataset_uid=dataset))),
            "history-status": rows("HistoryStatus", "completeness gaps_bytes", group_uid=r.group_uid),
        })
    return MetadataResolutionProof(tuple(StoredProjection(name, value)
                                         for name, value in data.items()))


def authority_hash(proof):
    return sha({
        "domain": "ontology-i4-current-state-v1",
        "projections": [
            {"name": p.name, "rows": [
                [{"binary_sha256": __import__("hashlib").sha256(v).hexdigest(),
                  "byte_length": len(v)} if type(v) is bytes else v for v in row]
                for row in p.rows]}
            for p in sorted(proof.projections, key=lambda p: p.name)
        ],
    })


def inventory_from_tables(tables, registration, through):
    """Evaluate scalar DATALENGTH/join inventory, without constructing a proof."""
    result = []
    for row in sorted(tables.get("GroupHistory", ()), key=lambda row: row["change_seq"]):
        if row["group_uid"] != registration.group_uid or row["change_seq"] > through:
            continue
        group = json.loads(row["group_bytes"])
        dataset = next((d for d in tables["Dataset"]
                        if d["dataset_uid"] == group["dataset"]["dataset_uid"]), None)
        if dataset is None:
            continue
        snapshot = next((s for s in tables["SourceSnapshot"]
                         if s["snapshot_uid"] == dataset["snapshot_uid"]), None)
        change = next((c for c in tables["ChangeSet"] if c["change_seq"] == row["change_seq"]), None)
        if snapshot is None or change is None:
            continue
        size = len(dataset["dataset_bytes"]) + len(snapshot["snapshot_bytes"])
        for selected in tables["DatasetRecord"]:
            if selected["dataset_uid"] != dataset["dataset_uid"]:
                continue
            uid, revision = selected["record_uid"], selected["selected_revision"]
            managed = [m for m in tables["ManagedRecord"] if m["record_uid"] == uid]
            revisions = [r for r in tables["RecordRevision"]
                         if (r["record_uid"], r["revision"]) == (uid, revision)]
            size += sum(len(m["identity_bytes"]) + len(r["record_bytes"])
                        for m in managed for r in revisions)
            size += sum(len(s["segment_bytes"]) for s in tables["RecordSegment"]
                        if (s["record_uid"], s["revision"]) == (uid, revision))
        size += sum(len(c["contract_bytes"]) for c in tables["RecordContract"]
                    if (c["release_uid"], c["source_uid"]) ==
                    (registration.release_uid, registration.source_uid))
        size += sum(len(i["provenance_bytes"]) for i in tables["IngestRun"]
                    if i["snapshot_uid"] == snapshot["snapshot_uid"])
        size += sum(len(c["provenance_bytes"]) for c in tables["CalculationRun"]
                    if c["dataset_uid"] == dataset["dataset_uid"])
        result.append((row["change_seq"], row["format_id"], dataset["dataset_uid"],
                       dataset["manifest_hash"], snapshot["snapshot_uid"], snapshot["manifest_hash"],
                       len(row["group_bytes"]), len(change["envelope"]), size))
    return tuple(result[:65])


def retained_fixture(tables, registration, metadata):
    """Build the external mock authority's attestation input from persisted rows.

    Never calls the SQL reader, production proof verifier, history fingerprint or
    validator. This models an independently supplied mock authority, not a real
    security service. Metadata operations never call this payload-valued helper.
    """
    r = registration
    by_name = {part.name: part.rows for part in metadata.projections}
    if "dataset-state" not in by_name:
        return None
    through = by_name["dataset-state"][0][1]

    def rows(table, columns, **where):
        return tuple(tuple(row[c] for c in columns.split()) for row in tables.get(table, ())
                     if all(row[k] == value for k, value in where.items()))

    def one(table, **where):
        values = [row for row in tables.get(table, ())
                  if all(row[k] == value for k, value in where.items())]
        if len(values) != 1:
            raise AssertionError(("incomplete independent authority fixture", table, where))
        return values[0]

    proofs, inventory, audits = [], [], []
    for stored in sorted(tables.get("GroupHistory", ()), key=lambda row: row["change_seq"]):
        if stored["group_uid"] != r.group_uid or stored["change_seq"] > through:
            continue
        group = json.loads(stored["group_bytes"])
        seq = stored["change_seq"]
        parts = [StoredProjection("group", (tuple(stored[k] for k in (
            "group_uid", "change_seq", "format_id", "group_bytes")),))]
        for record in group["records"]:
            uid, revision = record["record_uid"], record["revision"]
            prefix = uid + "-" + str(revision)
            parts.extend((
                StoredProjection(prefix + "-identity", rows("ManagedRecord",
                    "source_uid record_kind definition_uid evidence_kind key_hash identity_bytes",
                    record_uid=uid)),
                StoredProjection(prefix + "-record", rows("RecordRevision",
                    "change_seq release_uid contract_uid prior_revision correction_of_revision "
                    "content_hash record_bytes", record_uid=uid, revision=revision)),
                StoredProjection(prefix + "-segments", tuple(sorted(rows("RecordSegment",
                    "segment_no segment_bytes snapshot_uid ingest_uid calculation_uid",
                    record_uid=uid, revision=revision)))),
            ))
            for segment in record["segments"]:
                number = segment["segment_no"]
                suffix = prefix + "-" + str(number)
                parts.extend((
                    StoredProjection(suffix + "-endpoints", tuple(sorted(rows(
                        "RelationshipEndpoint", "direction entity_record_uid",
                        record_uid=uid, revision=revision, segment_no=number)))),
                    StoredProjection(suffix + "-links", tuple(sorted(rows(
                        "EvidenceLink", "ordinal input_record_uid input_revision input_segment_no role",
                        record_uid=uid, revision=revision, segment_no=number)))),
                ))
        change = one("ChangeSet", change_seq=seq)
        parts.append(StoredProjection("change", (tuple(change[k] for k in (
            "store_generation", "namespace_uid", "request_id", "change_hash", "request_hash",
            "origin", "previous_audit_hash", "audit_hash", "envelope")),)))
        dataset, snapshot = group["dataset"]["dataset_uid"], group["snapshot"]["snapshot_uid"]
        state = max((row for row in tables["DatasetState"] if row["dataset_uid"] == dataset),
                    key=lambda row: row["revision"])
        binding = one("BindingRevision", binding_uid=r.binding_uid, change_seq=seq)
        deps = {
            "snapshot": rows("SourceSnapshot", "source_uid manifest_hash snapshot_bytes",
                             snapshot_uid=snapshot),
            "dataset": rows("Dataset", "release_uid source_uid snapshot_uid manifest_hash "
                            "dataset_bytes status", dataset_uid=dataset),
            "dataset-state": ((state["revision"], state["change_seq"], state["status"]),),
            "ingests": tuple(sorted(rows("IngestRun", "ingest_uid snapshot_uid provenance_bytes origin",
                                         snapshot_uid=snapshot))),
            "calculations": tuple(sorted(rows("CalculationRun",
                                 "calculation_uid dataset_uid ingest_uid provenance_bytes",
                                 dataset_uid=dataset))),
            "members": tuple(sorted(rows("DatasetMember", "record_uid revision segment_no",
                                         dataset_uid=dataset))),
            "selected": tuple(sorted(rows("DatasetRecord", "record_uid selected_revision",
                                          dataset_uid=dataset))),
            "contracts": by_name["contracts"],
            "historical-binding": (tuple(binding[k] for k in (
                "revision", "change_seq", "use_case_uid", "assignment_revision", "source_uid",
                "release_uid", "dataset_uid", "dataset_manifest_hash", "snapshot_uid",
                "snapshot_manifest_hash", "action", "prior_revision")),),
            "historical-assignment": rows("AssignmentRevision",
                "revision change_seq release_uid release_hash action prior_revision",
                use_case_uid=r.use_case_uid, revision=binding["assignment_revision"]),
        }
        dependencies = tuple(StoredProjection(name, value) for name, value in deps.items())
        payload = SelectedGroupResolutionProof(
            metadata, stored["group_bytes"], tuple(parts), change["envelope"])
        proofs.append(HistoricalGroupProof(payload, dependencies))
        physical = sum(len(v) for part in (*parts, *dependencies)
                       if part.name not in {"group", "change"}
                       for row in part.rows for v in row if type(v) is bytes)
        inventory.append((
            seq, stored["format_id"], dataset, group["dataset"]["manifest_hash"],
            snapshot, group["snapshot"]["manifest_hash"], len(stored["group_bytes"]),
            len(change["envelope"]), physical))
        audits.append((seq, change["audit_hash"], change["previous_audit_hash"], change["envelope"]))
    if not proofs:
        return None
    completeness, encoded_gaps = by_name["history-status"][0]
    state = HistoryState(
        by_name["control"][0][0], by_name["control"][0][1],
        tuple(item.payload.group_bytes for item in proofs), completeness,
        tuple(HistoryGap(**gap) for gap in json.loads(encoded_gaps)["gaps"]))
    return RetainedHistoryProof(state, tuple(proofs),
                                StoredProjection("history-inventory", tuple(inventory)),
                                StoredProjection("audit-references", tuple(audits)))


def independent_history_hash(history):
    def projections(parts):
        return sha({"projections": [
            {"name": p.name, "rows": [
                [{"binary_sha256": __import__("hashlib").sha256(v).hexdigest(),
                  "byte_length": len(v)} if type(v) is bytes else v for v in row]
                for row in p.rows]}
            for p in sorted(parts, key=lambda p: p.name)]})
    return sha({
        "domain": "ontology-i4-history-state-v1",
        "inventory": projections((history.inventory,)),
        "audit_references": projections((history.audit_references,)),
        "groups": [{
            "payload_hash": __import__("hashlib").sha256(item.payload.group_bytes).hexdigest(),
            "envelope_hash": __import__("hashlib").sha256(item.payload.audit_envelope).hexdigest(),
            "dependencies": projections(item.dependencies),
            "physical": projections(item.payload.projections),
        } for item in history.groups],
        "completeness": history.state.history_completeness,
        "gaps": [{"code": g.code, "from_revision": g.from_revision, "to_revision": g.to_revision}
                 for g in history.state.gaps],
    })


class DependencyTableClient(TableClient):
    """I2 persisted rows plus closed I4 JSON selection, not canned proof results."""

    def __init__(self, retained, tables):
        super().__init__(retained)
        self.tables = deepcopy(tables)
        self.after_fetch = None
        self.cleanup_hook = None
        self.fail_cleanup = None

    def begin_synthetic(self, profile, *, isolation, timeout_seconds):
        assert isolation == "SERIALIZABLE" and timeout_seconds == 15
        self.events.append(("open", isolation, timeout_seconds))
        session = DependencyTableSession(self)
        self.sessions.append(session)
        return session


class DependencyTableSession(TableSession):
    def fetch(self, sql, parameters, *, max_rows):
        self.owner.events.append(("sql", sql, parameters, max_rows))
        text = " ".join(sql.split())
        try:
            if "SELECT TOP (65)" in text and "GroupHistory" in text:
                require_closed_query("HISTORY_INVENTORY_SQL", sql)
                release, source, uid, through = parameters
                r = self.owner.registration
                assert (release, source, uid) == (r.release_uid, r.source_uid, r.group_uid)
                result = inventory_from_tables(self.tables, r, through)
            elif is_group_payload_sql(text):
                require_closed_query("GROUP_SQL", sql)
                result = self.group_rows(parameters)
            elif " AS SupplierId" in text:
                require_closed_query("EVIDENCE_SQL", sql)
                result = self.evidence_rows(parameters)
            elif "FROM ontology_i2.RecordSegment WHERE" in text and "NOT EXISTS" in text:
                require_closed_query("SEGMENTS_SQL", sql)
                uid, revision, repeated_uid, repeated_revision, admitted = parameters
                assert (uid, revision) == (repeated_uid, repeated_revision)
                selected = [r for r in self.tables["RecordSegment"]
                            if (r["record_uid"], r["revision"]) == (uid, revision)]
                allowed = {value.encode("ascii") for value in json.loads(admitted)}
                result = () if any(r["segment_bytes"] not in allowed for r in selected) else tuple(
                    tuple(r[k] for k in ("segment_no", "segment_bytes", "snapshot_uid",
                                         "ingest_uid", "calculation_uid"))
                    for r in sorted(selected, key=lambda r: r["segment_no"]))
            elif "FROM ontology_i2.ChangeSet" in text and "JSON_QUERY" in text:
                require_closed_query("CHANGE_SQL", sql)
                seq, encoded_group, namespace, use_case, binding = parameters
                result = tuple(tuple(r[k] for k in (
                    "store_generation", "namespace_uid", "request_id", "change_hash",
                    "request_hash", "origin", "previous_audit_hash", "audit_hash", "envelope"))
                    for r in self.tables["ChangeSet"] if r["change_seq"] == seq
                    and canonical(json.loads(r["envelope"])["group"]) == encoded_group
                    and tuple(json.loads(r["envelope"])["selection"][k] for k in (
                        "namespace_uid", "use_case_uid", "binding_uid")) == (namespace, use_case, binding))
            else:
                result = super().fetch(
                    text.replace(" WITH (HOLDLOCK)", ""), parameters, max_rows=max_rows)
        except (AssertionError, KeyError, ValueError, StopIteration) as error:
            self.owner.unsupported.append((sql, str(error)))
            raise
        assert len(result) <= max_rows, "fake allocation exceeded requested bound"
        if self.owner.after_fetch:
            result = self.owner.after_fetch(sql, parameters, result)
        return result

    def group_rows(self, parameters):
        (encoded_roles, uid, seq, dataset, dataset_hash, snapshot, snapshot_hash,
         source, release, release_hash, supplier, day, programs, encoded_source) = parameters
        source_identity = json.loads(encoded_source)
        tenant, workspace = source_identity["tenant_uid"], source_identity["workspace_uid"]
        protected_roles = json.loads(encoded_roles)
        programs = set(json.loads(programs))
        result = []
        for row in self.tables["GroupHistory"]:
            group = json.loads(row["group_bytes"])
            if (row["group_uid"], row["change_seq"], group["dataset"]["dataset_uid"],
                group["dataset"]["manifest_hash"], group["snapshot"]["snapshot_uid"],
                group["snapshot"]["manifest_hash"], group["snapshot"]["as_of_date"], group["source"]["source_uid"],
                group["release"]["release_uid"], group["source"]["tenant_uid"],
                group["source"]["workspace_uid"], group["release"]["release_hash"]) != (
                    uid, seq, dataset, dataset_hash, snapshot, snapshot_hash, day, source, release, tenant,
                    workspace, release_hash):
                continue
            ds = next((r for r in self.tables["Dataset"] if r["dataset_uid"] == dataset), None)
            states = [r for r in self.tables["DatasetState"] if r["dataset_uid"] == dataset]
            admitted = (len(group) == 11 and canonical(group["source"]) == encoded_source
                        and ds is not None and ds["status"] == "sealed" and bool(states)
                        and max(states, key=lambda r: r["revision"])["status"] == "sealed"
                        and len([r for r in self.tables["DatasetRecord"]
                                 if r["dataset_uid"] == dataset]) == 6)
            admitted &= len(group["records"]) == 6 and len({
                rec["record_uid"] for rec in group["records"]}) == 6
            seen_roles = set()
            for record in group["records"]:
                identity = (record["record_uid"], record["revision"])
                admitted &= any((r["dataset_uid"], r["record_uid"], r["selected_revision"])
                                == (dataset, *identity) for r in self.tables["DatasetRecord"])
                admitted &= any((r["record_uid"], r["source_uid"]) == (identity[0], source)
                                for r in self.tables["ManagedRecord"])
                admitted &= any((r["record_uid"], r["revision"], r["release_uid"])
                                == (*identity, release) for r in self.tables["RecordRevision"])
                managed = next((r for r in self.tables["ManagedRecord"]
                                if r["record_uid"] == identity[0]), None)
                matches = [] if managed is None else [
                    p for p in protected_roles
                    if (p["kind"], p["definition_uid"], p["evidence_kind"]) == (
                        managed["record_kind"], managed["definition_uid"], managed["evidence_kind"])]
                if len(matches) != 1:
                    admitted = False
                    continue
                protected = matches[0]
                name = protected["role_id"]
                seen_roles.add(name)
                admitted &= (record["kind"], record["definition_uid"], record["evidence_kind"],
                             record["definition_id"], record["contract_uid"]) == (
                    protected["kind"], protected["definition_uid"], protected["evidence_kind"],
                    None if name == "direct-dependency" else name, protected["contract_uid"])
                admitted &= any((r["record_uid"], r["revision"], r["record_bytes"]) ==
                                (*identity, canonical(record)) for r in self.tables["RecordRevision"])
                expected_identity = {
                    "source": group["source"], "kind": record["kind"],
                    "definition_uid": record["definition_uid"], "definition_id": record["definition_id"],
                    "evidence_kind": record["evidence_kind"], "key": record["key"]}
                admitted &= managed["identity_bytes"] == canonical(expected_identity)
                admitted &= bool(record["segments"])
                admitted &= len(record["segments"]) == len([
                    s for s in self.tables["RecordSegment"]
                    if (s["record_uid"], s["revision"]) == identity])
                admitted &= len(record["segments"]) == len([
                    s for s in self.tables["DatasetMember"]
                    if (s["dataset_uid"], s["record_uid"], s["revision"]) == (dataset, *identity)])
                for segment in record["segments"]:
                    admitted &= any(
                        (r["dataset_uid"], r["record_uid"], r["revision"], r["segment_no"])
                        == (dataset, *identity, segment["segment_no"])
                        for r in self.tables["DatasetMember"])
                    admitted &= segment["snapshot_uid"] == snapshot
                    admitted &= any(
                        (s["record_uid"], s["revision"], s["segment_no"], s["segment_bytes"]) ==
                        (*identity, segment["segment_no"], canonical(segment))
                        for s in self.tables["RecordSegment"])
                    payload = segment["payload"]
                    if name in {"program", "direct-dependency"}:
                        admitted &= payload.get("program-id") in programs
                    if name in {"supplier", "direct-dependency"}:
                        admitted &= payload.get("supplier-id") == supplier
                    if name == "direct-dependency":
                        admitted &= payload.get("as-of-date") == day
            admitted &= len(seen_roles) == 6
            member_keys = {(m["record_uid"], m["revision"], m["segment_no"])
                           for m in self.tables["DatasetMember"] if m["dataset_uid"] == dataset}
            selected_uids = {m["record_uid"] for m in self.tables["DatasetRecord"]
                             if m["dataset_uid"] == dataset}
            for link in self.tables.get("EvidenceLink", ()):
                if (link["record_uid"], link["revision"], link["segment_no"]) in member_keys:
                    admitted &= (link["input_record_uid"], link["input_revision"],
                                 link["input_segment_no"]) in member_keys
            for endpoint in self.tables.get("RelationshipEndpoint", ()):
                if (endpoint["record_uid"], endpoint["revision"], endpoint["segment_no"]) in member_keys:
                    admitted &= endpoint["entity_record_uid"] in selected_uids
            if admitted:
                result.append(tuple(row[k] for k in
                                    ("group_uid", "change_seq", "format_id", "group_bytes")))
        return tuple(result[:2])

    def evidence_rows(self, parameters):
        dataset, source, snapshot, uid, revision, number, supplier, day, programs = parameters
        result = []
        for row in self.tables["RecordSegment"]:
            if (row["record_uid"], row["revision"], row["segment_no"], row["snapshot_uid"]) != (
                uid, revision, number, snapshot
            ):
                continue
            if not any((m["dataset_uid"], m["record_uid"], m["revision"], m["segment_no"]) ==
                       (dataset, uid, revision, number) for m in self.tables["DatasetMember"]):
                continue
            if not any((r["dataset_uid"], r["record_uid"], r["selected_revision"]) ==
                       (dataset, uid, revision) for r in self.tables["DatasetRecord"]):
                continue
            if not any((m["record_uid"], m["source_uid"], m["record_kind"], m["evidence_kind"]) ==
                       (uid, source, "evidence", "direct-dependency")
                       for m in self.tables["ManagedRecord"]):
                continue
            segment = json.loads(row["segment_bytes"])
            p = segment["payload"]
            if (p["supplier-id"], p["as-of-date"]) != (supplier, day) or (
                p["program-id"] not in json.loads(programs)
            ):
                continue
            result.append(evidence_row({"record_uid": uid, "revision": revision}, segment))
        return tuple(result[:201])

    def execute(self, *args, **kwargs):
        raise AssertionError("I4 read session attempted a write")

    def commit(self):
        raise AssertionError("I4 read session attempted a commit")

    def rollback(self):
        self.owner.events.append(("rollback",))
        if self.owner.cleanup_hook:
            self.owner.cleanup_hook("rollback")
        if self.owner.fail_cleanup == "rollback":
            raise RuntimeError("PRIVATE cleanup detail")

    def close(self):
        self.owner.events.append(("close",))
        self.closed = True
        if self.owner.cleanup_hook:
            self.owner.cleanup_hook("close")
        if self.owner.fail_cleanup == "close":
            raise RuntimeError("PRIVATE cleanup detail")


class MockClock:
    wall = "2026-12-13T23:00:00Z"
    elapsed = 0.0

    def now(self):
        return self.wall

    def monotonic(self):
        return self.elapsed


class MockCancellation:
    value = False

    def cancelled(self):
        return self.value


class MockAuthority:
    def __init__(self, fixture):
        self.f = fixture
        self.overrides = {}
        self.hook = None

    def current(self, include_history=True):
        r = self.f.registration
        metadata = metadata_from_tables(self.f.sql_client.tables, r)
        history = retained_fixture(self.f.sql_client.tables, r, metadata) if include_history else None
        meta = {p.name: p.rows for p in metadata.projections}
        through = meta.get("dataset-state", ((0, 0, None),))[0][1]
        targets = () if not include_history else tuple(
            HistoryTarget(b["change_seq"], b["dataset_uid"], b["dataset_manifest_hash"],
                          b["snapshot_uid"], b["snapshot_manifest_hash"])
            for b in sorted(self.f.sql_client.tables["BindingRevision"], key=lambda b: b["change_seq"])
            if b["action"] == "bind" and b["change_seq"] <= through)
        return DependencyAdmission(
            SUBJECT, r.tenant_uid, r.workspace_uid, 1, GENERATION, 1,
            authority_hash(metadata),
            "2026-12-13T23:05:00Z", True, True, True, True,
            frozenset({PROGRAM}), True, bool(targets), targets,
            (sha({"required-history": "missing"}) if history is None
             else independent_history_hash(history)) if targets else None,
        )

    def answer(self, stage, *, include_history):
        self.f.sql_client.events.append(("authority", stage))
        if self.hook:
            self.hook(stage)
        return replace(self.current(include_history=include_history), **self.overrides)

    def capture(self, **kwargs):
        return self.answer("capture", include_history=kwargs["operation"] == "execute_query_plan")

    def recheck(self, **kwargs):
        return self.answer("recheck", include_history=kwargs["operation"] == "execute_query_plan")


class MockReadAudit:
    def __init__(self, fixture):
        self.f = fixture
        self.hook = None
        self.fail = None

    def answer(self, stage, values):
        self.f.sql_client.events.append(("audit", stage, values))
        if self.hook:
            self.hook(stage)
        if self.fail == stage:
            raise RuntimeError("PRIVATE audit rows SQL secrets")
        return True

    def attempt(self, **values):
        return self.answer("attempt", values)

    def complete(self, **values):
        return self.answer("complete", values)


class DependencyFixture(SqlFixture):
    """Use public I2 append only to arrange baseline; no application store/network."""

    def setUp(self):
        super().setUp()
        self.configure_scenario()
        self.append()
        self.sql_client = DependencyTableClient(self.retained, self.client.tables)
        group = json.loads(self.sql_client.tables["GroupHistory"][0]["group_bytes"])
        release, source, provenance = group["release"], group["source"], group["provenance"]
        self.registration = DependencyRegistration(
            source["tenant_uid"], source["workspace_uid"], self.selection.use_case_uid,
            "synthetic-dependencies", OTHER_UID, release["version_uid"],
            self.catalog["catalog_id"], self.catalog["catalog_version"], release["release_uid"],
            release["release_hash"], source["source_uid"], self.selection.binding_uid,
            group["group_uid"], self.selection.namespace_uid,
            canonical(next(s for s in self.catalog["sources"] if s["id"] == "quartermaster-gold")),
            tuple(sorted((r["definition_id"], r["definition_uid"])
                         for r in group["records"] if r["definition_id"])),
            tuple(sorted((ContractReference(c["contract_uid"], c["contract_version"],
                                             c["schema_hash"]) for c in group["contracts"]),
                         key=lambda c: c.contract_uid)),
            provenance["calculation_code_hash"], provenance["transform_hash"],
            provenance["parameter_hash"],
        )
        self.sql_client.registration = self.registration
        self.call = DependencyCallContext(SUBJECT, source["tenant_uid"], source["workspace_uid"])
        self.time, self.cancel = MockClock(), MockCancellation()
        self.authority, self.read_audit = MockAuthority(self), MockReadAudit(self)
        self.sql_reader = SyntheticDependencySqlReader(
            client=self.sql_client, profile=self.dependencies.profile,
            allowlist=self.dependencies.allowlist)
        self.bundle = DependencyExecutionDependencies(
            (self.registration,), DependencyMockPermit(frozenset({self.registration.fingerprint})),
            self.dependencies.profile, self.dependencies.allowlist, self.sql_reader,
            self.authority, self.read_audit, self.validator, self.retained, self.time, self.cancel)
        self.service = DependencyExecutionService(
            settings=DependencyExecutionSettings(enabled=True), dependencies=self.bundle)

    def configure_scenario(self):
        """Subclass hook changes detached test input only, never shared fixtures."""

    def selected_group(self):
        binding = max(self.sql_client.tables["BindingRevision"], key=lambda r: r["revision"])
        return next(json.loads(r["group_bytes"]) for r in self.sql_client.tables["GroupHistory"]
                    if json.loads(r["group_bytes"])["dataset"]["dataset_uid"] == binding["dataset_uid"])

    def apply_correction(self, *, rebind=True):
        previous = {name: deepcopy(self.sql_client.tables[name])
                    for name in ("ExecutionBinding", "BindingRevision")}
        self.append(self.scenario.correction, self.correction_selection)
        self.sql_client.tables = deepcopy(self.client.tables)
        if not rebind:
            self.sql_client.tables.update(previous)

    def proof(self, phase="metadata"):
        guard = DependencyReadGuard(self.time, self.cancel, self.time.monotonic())
        with self.sql_reader.open(
            registration=self.registration,
            admission=self.authority.current(include_history=phase != "metadata"), guard=guard
        ) as scope:
            return self.sql_reader.resolve_current(
                scope, phase=phase, supplier_id=SUPPLIER if phase != "metadata" else None)

    def verify(self, proof, phase="metadata", **kwargs):
        return verify_resolution_proof(
            proof, phase=phase, registration=self.registration, validator=self.validator,
            retained_format=self.retained, **kwargs)

    def replace_projection(self, proof, name, rows):
        return replace(proof, projections=tuple(
            StoredProjection(name, rows) if p.name == name else p for p in proof.projections))

    def assert_clean(self):
        self.assertEqual(self.sql_client.unsupported, [], "synthetic SQL fake lacks query support")
        self.assertTrue(all(s.closed for s in self.sql_client.sessions))
        self.assertEqual(sum(e[0] == "rollback" for e in self.sql_client.events),
                         len(self.sql_client.sessions))
        self.assertEqual(sum(e[0] == "close" for e in self.sql_client.events),
                         len(self.sql_client.sessions))


class DependencyResolutionTests(DependencyFixture, unittest.TestCase):
    def test_metadata_is_detached_payload_free_and_cannot_prove_execution(self):
        proof = self.proof()
        verified = self.verify(proof)
        self.assertEqual(verified.payload_validation, "not-performed")
        self.assertIsNone(verified.group_bytes)
        self.assertEqual(verified.state_fingerprint, authority_hash(proof))
        for phase in ("execution", "final-delivery"):
            with self.subTest(phase=phase), self.assertRaises(OperationalError):
                self.verify(proof, phase)
        detached = verified.pin.document()
        detached["catalog_pin"]["assignment_revision"] = 99
        self.assertEqual(verified.pin.document()["catalog_pin"]["assignment_revision"], 1)
        for name in ("group", "records", "segments", "envelope"):
            with self.subTest(name=name), self.assertRaises(OperationalError):
                MetadataResolutionProof((StoredProjection(name, ()),))
        self.assert_clean()

    def test_full_baseline_and_corrected_proof_quantities_at_fixed_noon(self):
        for correction, quantity, revision in ((False, 2, 1), (True, 3, 2)):
            if correction:
                self.apply_correction()
            proof = self.proof("execution")
            for phase in ("execution", "final-delivery"):
                verified = self.verify(proof, phase)
                self.assertEqual(verified.payload_validation, "complete-selected-group-validated")
                group = json.loads(verified.group_bytes)
                roles = by_role(group)
                self.assertEqual(len(group["records"]), 6)
                for name in ("requires", "direct-dependency"):
                    segment = roles[name]["segments"][0]
                    self.assertLessEqual(segment["effective_from"], "2026-12-01T12:00:00Z")
                    self.assertGreater(segment["effective_to"], "2026-12-01T12:00:00Z")
                    self.assertEqual(segment["payload"]["bom-quantity"], quantity)
                self.assertEqual({link["revision"] for link in
                                  roles["direct-dependency"]["segments"][0]["input_links"]},
                                 {revision})
                self.assertEqual(verified.pin.document()["bound_dataset"]["binding_revision"], revision)
        self.assert_clean()

    def test_fingerprints_use_s4_domains_and_exact_canonical_input(self):
        pin = self.verify(self.proof()).pin
        context = sha({"domain": "ontology-source-context-v1", "pin": pin.document()})
        self.assertEqual(context_fingerprint(pin), context)
        self.assertEqual(plan_fingerprint(pin, SUPPLIER), sha({
            "domain": "ontology-dependency-plan-v1", "context_fingerprint": context,
            "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
            "supplier_id": SUPPLIER, "expected_pin": pin.document(),
        }))

    def test_each_metadata_projection_identity_revision_hash_and_status_is_verified(self):
        proof = self.proof()
        mutations = {
            "release": (0, OTHER_UID), "catalog": (1, "retired"),
            "catalog-max": (0, 2), "published": (0, "retired"),
            "source": (0, OTHER_UID), "assignment": (1, OTHER_UID),
            "assignment-max": (0, 3), "binding": (2, 99), "binding-max": (0, 3),
            "snapshot": (1, "0" * 64), "dataset": (0, OTHER_UID),
            "dataset-state": (2, "withdrawn"), "ingests": (3, "authenticated"),
            "calculations": (2, OTHER_UID), "members": (1, 99), "selected": (1, 99),
            "format": (1, "0" * 64), "control": (4, 1),
        }
        for name, (column, value) in mutations.items():
            with self.subTest(projection=name):
                old = next(p.rows for p in proof.projections if p.name == name)
                row = list(old[0])
                row[column] = value
                bad = self.replace_projection(proof, name, (tuple(row), *old[1:]))
                with self.assertRaises(OperationalError):
                    self.verify(bad)

    def test_missing_lineage_member_contract_or_payload_is_unavailable_not_empty(self):
        meta = self.proof()
        for name in ("contracts", "ingests", "calculations", "members", "selected"):
            with self.subTest(name=name), self.assertRaises(OperationalError):
                self.verify(self.replace_projection(meta, name, ()))
        full = self.proof("execution")
        for name in ("group", "change", next(p.name for p in full.projections
                                             if p.name.endswith("-record"))):
            with self.subTest(name=name), self.assertRaises(OperationalError):
                self.verify(replace(full, projections=tuple(
                    p for p in full.projections if p.name != name)), "execution")

    def test_complete_payload_validator_rejects_resealed_semantic_attacks_in_both_phases(self):
        proof = self.proof("execution")
        for fault in ("typed-key", "quantity", "noon", "input-revision",
                      "input-segment", "calculation", "missing-record", "release-date"):
            group = json.loads(proof.group_bytes)
            roles = by_role(group)
            if fault == "typed-key":
                roles["supplier"]["key"][0][1:] = ["integer", True]
            elif fault == "quantity":
                roles["requires"]["segments"][0]["payload"]["bom-quantity"] = 3
            elif fault == "noon":
                for record in group["records"]:
                    record["segments"][0]["effective_to"] = "2026-12-01T12:00:00Z"
            elif fault.startswith("input-"):
                roles["direct-dependency"]["segments"][0]["input_links"][0][
                    "revision" if fault == "input-revision" else "segment_no"] = 2
            elif fault == "calculation":
                group["provenance"]["calculation_code_hash"] = "0" * 64
            elif fault == "missing-record":
                group["records"].pop()
            else:
                group["release"]["document"]["sources"][0]["snapshot"]["value"] = "2026-12-02"
                group["release"]["release_hash"] = sha(group["release"]["document"])
            seal(group)
            bad = replace(proof, group_bytes=canonical(group))
            for phase in ("execution", "final-delivery"):
                with self.subTest(fault=fault, phase=phase), self.assertRaises(OperationalError):
                    self.verify(bad, phase)

    def test_execution_and_final_delivery_crosscheck_each_persisted_payload_projection(self):
        full = self.proof("execution")
        for projection in full.projections:
            if not projection.rows:
                continue
            # Deletion leaves canonical payload untouched, isolating the
            # persisted projection completeness requirement.
            bad = self.replace_projection(full, projection.name, projection.rows[1:])
            for phase in ("execution", "final-delivery"):
                with self.subTest(name=projection.name, phase=phase), self.assertRaises(OperationalError):
                    self.verify(bad, phase)

    def test_declaration_only_changes_do_not_hide_behind_matching_uids(self):
        proof = self.proof()
        for name, column, field, value in (
            ("snapshot", 2, "as_of_date", "2026-12-02"),
            ("dataset", 4, "dataset_version", "other-v1"),
            ("dataset", 4, "calculation_version", "other-v1"),
        ):
            rows = next(p.rows for p in proof.projections if p.name == name)
            row = list(rows[0])
            doc = json.loads(row[column])
            doc[field] = value
            row[column] = canonical(doc)
            with self.subTest(field=field), self.assertRaises(OperationalError):
                self.verify(self.replace_projection(proof, name, (tuple(row),)))

    def test_truthful_baseline_partial_and_missing_gap_annotations(self):
        proof = self.proof()
        verified = self.verify(proof)
        self.assertEqual(verified.history_completeness, "baseline-only")
        self.assertTrue(verified.gaps)
        partial = self.replace_projection(
            proof, "history-status",
            (("partial", canonical({"gaps": [{"code": "baseline-only",
                                              "from_revision": None, "to_revision": None}]})),))
        self.assertEqual(self.verify(partial).history_completeness, "partial")
        for state in ("baseline-only", "partial", "unavailable"):
            with self.subTest(state=state), self.assertRaises(OperationalError):
                self.verify(self.replace_projection(
                    proof, "history-status", ((state, canonical({"gaps": []})),)))

    def test_corrected_selection_needs_retained_baseline_and_unbroken_change_chain(self):
        self.apply_correction()
        original = deepcopy(self.sql_client.tables)
        for fault in ("missing-baseline", "broken-baseline-hash", "broken-correction-link"):
            self.sql_client.tables = deepcopy(original)
            if fault == "missing-baseline":
                self.sql_client.tables["GroupHistory"] = [
                    r for r in self.sql_client.tables["GroupHistory"] if r["change_seq"] != 10]
            else:
                seq = 10 if fault == "broken-baseline-hash" else 25
                row = next(r for r in self.sql_client.tables["GroupHistory"] if r["change_seq"] == seq)
                group = json.loads(row["group_bytes"])
                group["change"]["change_hash" if seq == 10 else "previous_hash"] = "0" * 64
                row["group_bytes"] = canonical(group)
            for phase in ("execution", "final-delivery"):
                with self.subTest(fault=fault, phase=phase), self.assertRaises(OperationalError):
                    proof = self.proof(phase)
                    self.verify(proof, phase)

    def test_self_consistent_corrected_projection_cannot_assert_a_forged_predecessor_hash(self):
        self.apply_correction()
        proof = self.proof("execution")
        group = json.loads(proof.group_bytes)
        group["change"]["previous_hash"] = "0" * 64
        seal(group)
        encoded = canonical(group)
        envelope = json.loads(proof.audit_envelope)
        envelope["group"] = group
        encoded_envelope = canonical(envelope)
        group_row = list(next(p.rows[0] for p in proof.projections if p.name == "group"))
        group_row[3] = encoded
        change_row = list(next(p.rows[0] for p in proof.projections if p.name == "change"))
        change_row[3], change_row[7], change_row[8] = (
            group["change"]["change_hash"], sha(envelope), encoded_envelope)
        bad = replace(proof, group_bytes=encoded, audit_envelope=encoded_envelope)
        bad = self.replace_projection(bad, "group", (tuple(group_row),))
        bad = self.replace_projection(bad, "change", (tuple(change_row),))
        history = bad.history
        last = replace(history.groups[-1], payload=replace(bad, history=None))
        inventory = list(history.inventory.rows)
        inventory[-1] = (*inventory[-1][:6], len(encoded), len(encoded_envelope), inventory[-1][8])
        audits = list(history.audit_references.rows)
        audits[-1] = (group["change"]["change_seq"], sha(envelope),
                      envelope["previous_audit_hash"], encoded_envelope)
        history = replace(
            history, groups=(*history.groups[:-1], last),
            state=replace(history.state, groups=(*history.state.groups[:-1], encoded)),
            inventory=StoredProjection("history-inventory", tuple(inventory)),
            audit_references=StoredProjection("audit-references", tuple(audits)))
        bad = replace(bad, history=history)
        # All selected hashes/projections now agree. Only retained predecessor
        # continuity can detect that this is not the selected baseline's hash.
        for phase in ("execution", "final-delivery"):
            with self.subTest(phase=phase), self.assertRaises(OperationalError):
                self.verify(bad, phase)

    def test_retained_proof_uses_actual_predecessors_membership_and_independent_fingerprint(self):
        from dependency_resolution import history_fingerprint

        self.apply_correction()
        proof = self.proof("execution")
        history = proof.history
        self.assertEqual([json.loads(b)["change"]["change_seq"] for b in history.state.groups], [10, 25])
        self.assertEqual(history_fingerprint(history), independent_history_hash(history))
        old, selected = (json.loads(item.payload.group_bytes) for item in history.groups)
        self.assertEqual(selected["change"]["previous_hash"], old["change"]["change_hash"])
        self.assertNotEqual(old["dataset"]["dataset_uid"], selected["dataset"]["dataset_uid"])
        for item, group in zip(history.groups, (old, selected)):
            dependencies = {p.name: p.rows for p in item.dependencies}
            self.assertEqual(dependencies["dataset"][0][4], canonical(group["dataset"]))
            self.assertEqual(set(dependencies["selected"]), {
                (r["record_uid"], r["revision"]) for r in group["records"]})
        self.assertEqual(self.verify(proof, "final-delivery").history, history)

    def test_each_predecessor_physical_and_historical_binding_projection_is_required(self):
        self.apply_correction()
        proof = self.proof("execution")
        old = proof.history.groups[0]
        for part in old.dependencies:
            with self.subTest(dependency=part.name):
                bad_old = replace(old, dependencies=tuple(
                    StoredProjection(p.name, ()) if p.name == part.name else p
                    for p in old.dependencies))
                bad = replace(proof, history=replace(
                    proof.history, groups=(bad_old, *proof.history.groups[1:])))
                for phase in ("execution", "final-delivery"):
                    with self.subTest(phase=phase), self.assertRaises(OperationalError):
                        self.verify(bad, phase)
        for part in old.payload.projections:
            if not part.rows:
                continue
            with self.subTest(physical=part.name):
                changed = self.replace_projection(old.payload, part.name, part.rows[1:])
                bad = replace(proof, history=replace(
                    proof.history, groups=(replace(old, payload=changed), *proof.history.groups[1:])))
                for phase in ("execution", "final-delivery"):
                    with self.subTest(phase=phase), self.assertRaises(OperationalError):
                        self.verify(bad, phase)

    def test_group_local_chain_does_not_prove_external_global_audit_predecessor(self):
        self.apply_correction()
        proof = self.proof("execution")
        for position in (0, 1):
            history = proof.history
            item = history.groups[position]
            envelope = json.loads(item.payload.audit_envelope)
            envelope["previous_audit_hash"] = "9" * 64
            encoded = canonical(envelope)
            row = list(next(p.rows[0] for p in item.payload.projections if p.name == "change"))
            row[6:9] = ["9" * 64, sha(envelope), encoded]
            payload = self.replace_projection(
                replace(item.payload, audit_envelope=encoded), "change", (tuple(row),))
            groups = list(history.groups)
            groups[position] = replace(item, payload=payload)
            inventory = list(history.inventory.rows)
            inv = list(inventory[position])
            inv[7] = len(encoded)
            inventory[position] = tuple(inv)
            refs = list(history.audit_references.rows)
            refs[position] = (json.loads(payload.group_bytes)["change"]["change_seq"],
                              sha(envelope), "9" * 64, encoded)
            altered = replace(history, groups=tuple(groups),
                              inventory=StoredProjection("history-inventory", tuple(inventory)),
                              audit_references=StoredProjection("audit-references", tuple(refs)))
            bad = replace(proof, history=altered)
            if position == 1:
                bad = replace(bad, audit_envelope=encoded, projections=payload.projections)
            for phase in ("execution", "final-delivery"):
                with self.subTest(position=position, phase=phase), self.assertRaises(OperationalError):
                    self.verify(bad, phase)

    def test_omitting_history_or_claiming_gap_cannot_downgrade_required_correction_proof(self):
        self.apply_correction()
        proof = self.proof("execution")
        for phase in ("execution", "final-delivery"):
            with self.subTest(phase=phase), self.assertRaises(OperationalError):
                self.verify(replace(proof, history=None), phase)
        history = proof.history
        only_last = replace(
            history, groups=(history.groups[-1],),
            state=replace(history.state, groups=(history.state.groups[-1],)),
            inventory=StoredProjection("history-inventory", (history.inventory.rows[-1],)),
            audit_references=StoredProjection("audit-references", (history.audit_references.rows[-1],)))
        with self.assertRaises(OperationalError):
            self.verify(replace(proof, history=only_last), "execution")

    def test_strict_canonical_records_reject_unknown_fields_and_oversized_projections(self):
        from dependency_resolution import DependencyClaims, DependencyPin, EvidenceBatch

        pin = self.verify(self.proof()).pin
        catalog = pin.document()["catalog_pin"]
        catalog["extra"] = "not-allowed"
        with self.assertRaises(OperationalError):
            DependencyPin(canonical(catalog), pin.bound_dataset)
        for value in (True, "1", 1.0):
            catalog = pin.document()["catalog_pin"]
            catalog["assignment_revision"] = value
            with self.subTest(value=value), self.assertRaises(OperationalError):
                DependencyPin(canonical(catalog), pin.bound_dataset)
        with self.assertRaises(OperationalError):
            StoredProjection("large", ((b"x" * (1024 * 1024 + 1),),))
        with self.assertRaises(OperationalError):
            StoredProjection("many", ((1,),) * 194)
        with self.assertRaises(OperationalError):
            EvidenceBatch(EVIDENCE_LABELS + ("extra",), ())
        for expiry in ("2026-12-13T23:05:01Z", "2026-12-13T23:00:00Z",
                       "2026-12-13T23:01:00.0000001Z"):
            with self.subTest(expiry=expiry), self.assertRaises(OperationalError):
                DependencyClaims("source-context", SUBJECT, self.call.tenant_uid,
                                 self.call.workspace_uid, 1, "2026-12-13T23:00:00Z", expiry)
