"""Independent I3 admission, snapshot, history and opaque-page acceptance tests."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from uuid import UUID, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "contracts"))

from api import authenticated_contract as c
from api import authenticated_boundary as b
from api.authenticated_reads import Candidate, GapProvenance, Projection, ReadBatch
from contracts.validate import SCHEMA, validate_catalog
from operational_example import synthetic_scenario
from operational_records import OperationalValidator
from test_operational_records import committed, seal
from test_authenticated_boundary import (
    Harness, isolated_io, wire, GENERATION, CORRELATION, TENANT, WORKSPACE, OTHER,
    NOW, HASH,
)


ROOT = Path(__file__).resolve().parents[1]


def admit_read_history_actions(h):
    """Explicit policy hints for fixtures that advertise both read actions."""
    async def admit(snapshot, intent, target):
        decision = await h.admit(snapshot, intent, target)
        if decision.disclose and target.kind in {"catalog", "use-case"}:
            return b.ProjectionDecision(disclose=True, disclose_actor=decision.disclose_actor,
                                        actions=("read", "history"))
        return decision

    h.dependencies = replace(h.dependencies, policy=SimpleNamespace(
        load=h.load, admit=admit, recheck=h.recheck))


def register_gap_provenance(h, intent, descriptor, *, stamp=None):
    """Explicit, admitted attribution for this fixture's exact page coverage."""
    ref = "coverage-"+intent.operation.value
    h.descriptors[ref] = descriptor.model_copy(update={
        "target_ref": ref, "requires_history": True, "history_gaps": h.batch.gaps,
        "history_completeness": h.batch.history_completeness})
    selected = stamp or (
        c.Stamp(store_generation=intent.query.store_generation, recorded_checkpoint=intent.query.checkpoint)
        if intent.query.checkpoint is not None else h.stamp)
    h.batch = replace(h.batch, gap_provenance=tuple(
        GapProvenance(
            target_ref=ref, gap=gap, operation=intent.operation, canonical_route=intent.canonical_route,
            normalized_query=intent.query, stamp=selected, policy_epoch=h.policy_snapshot.epoch,
            limit=intent.limit)
        for gap in h.batch.gaps))
    original = h.dependencies.policy.admit

    async def admit(snapshot, read_intent, target):
        decision = await original(snapshot, read_intent, target)
        if target.target_ref == ref and decision.disclose:
            return decision.model_copy(update={"disclose_gaps": True})
        return decision

    # Keep the explicitly injected bundle used by an already-built HTTP guard.
    h.dependencies.policy.admit = admit


def catalog_page(h, ids=("a", "b", "c"), *, exhausted=True):
    admit_read_history_actions(h)
    h.batch = ReadBatch(tuple(Candidate(name, (name,)) for name in ids),
                       exhausted, "complete", ())
    for name in ids:
        h.descriptors[name] = h.descriptor(
            name, catalog_id=name, resource_uid=str(uuid5(UUID(OTHER), "catalog:"+name)),
            requires_history=True)
        h.payloads[name] = Projection(wire({
            "catalog_id": name, "name": "Synthetic "+name, "actions": ["read", "history"],
        }))
    return h.intent(c.Operation.CATALOGS, limit=1)


def page_state(h, **changes):
    return c.PageState(**{
        "operation": c.Operation.CATALOGS, "canonical_route": "/ontology/v1/catalogs",
        "normalized_query": c.Query(), "limit": 1,
        "subject_binding": "opaque-subject", "tenant_id": TENANT, "workspace_id": WORKSPACE,
        "policy_epoch": "epoch-1", "store_generation": GENERATION, "recorded_checkpoint": 10,
        "relevant_assignment_binding_status_fingerprint": HASH,
        "last_admitted_stable_key": ("a",), "issued_at": b.timestamp(NOW),
        "expires_at": b.timestamp(NOW+timedelta(minutes=5)), **changes,
    })


def operational_fixture(h):
    """Use retained I1 schemas and its already-established pure test fixture."""
    catalog = json.loads((ROOT / "contracts/fixtures/supply-chain.catalog.json").read_text())
    catalog["governance"].update(
        status="published", reviewed_by="demo-reviewers",
        reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z")
    schema = json.loads((ROOT / "contracts/operational-direct-dependency.schema.json").read_text())
    validator = OperationalValidator(schema, SCHEMA, validate_catalog)
    scenario = synthetic_scenario(catalog, validator=validator, store_generation=GENERATION)
    baseline = committed(scenario.baseline, scenario.baseline_stamp)
    correction = committed(scenario.correction, scenario.correction_stamp,
                           baseline["change"]["change_hash"])
    h.registry.validate_operational_group = validator.validate

    def checked_catalog(encoded):
        validate_catalog(json.loads(encoded))
        return True

    h.registry.validate_catalog = checked_catalog
    source = baseline["source"]
    h.settings = replace(
        h.settings, tenant_id=source["tenant_uid"], workspace_id=source["workspace_uid"],
        issuer=f"{h.settings.authority}/{source['tenant_uid']}/v2.0")
    h.caller = h.caller.model_copy(update={
        "tenant_id": h.settings.tenant_id, "issuer": h.settings.issuer})
    h.lease = h.lease.model_copy(update={"tenant_id": h.settings.tenant_id})
    h.policy_snapshot = h.policy_snapshot.model_copy(update={
        "tenant_id": h.settings.tenant_id, "workspace_id": h.settings.workspace_id})
    h.dependencies = replace(h.dependencies, settings=h.settings)
    h.descriptors = {
        ref: obj.model_copy(update={"tenant_id": h.settings.tenant_id,
                                   "workspace_id": h.settings.workspace_id})
        for ref, obj in h.descriptors.items()}
    declared_source = c.SourceDeclaration(
        source_uid=source["source_uid"], source_id=source["source_id"],
        snapshot=c.SnapshotDeclaration(column=next(
            s["snapshot"]["column"] for s in catalog["sources"] if s["id"] == source["source_id"]),
            value=baseline["snapshot"]["as_of_date"]),
        dataset_version=baseline["dataset"]["dataset_version"],
        calculation_version=baseline["dataset"]["calculation_version"])
    h.registry.source = lambda release_uid, source_uid: declared_source
    h.registry.record_scope = lambda release_uid, source_uid, record_uid, revision: ("demo-prog-001",)
    return catalog, baseline, correction


def record_projection(h, group, prior_groups=(), *, effective_at="2026-12-01T12:00:00Z",
                      checkpoint=25, dataset=False):
    record = next(r for r in group["records"] if r["kind"] == "evidence")
    source = group["source"]
    refs = []
    for version in (*prior_groups, group):
        for row in version["records"]:
            for segment in row["segments"]:
                ref = "record-"+row["record_uid"]+"-"+str(row["revision"])+"-"+str(segment["segment_no"])
                bindings = {
                    "record_uid": row["record_uid"], "resource_uid": row["record_uid"],
                    "record_revision": row["revision"], "record_kind": row["kind"],
                    "segment_no": segment["segment_no"], "source_id": source["source_id"],
                    "source_uid": source["source_uid"], "release_uid": group["release"]["release_uid"],
                    "release_hash": group["release"]["release_hash"],
                    "catalog_id": group["release"]["document"]["catalog_id"],
                    "catalog_version": group["release"]["document"]["catalog_version"],
                    "contract_hash": group["contracts"][0]["schema_hash"],
                    "required_programs": ("demo-prog-001",),
                }
                for kind, prefix in (("record", ""), ("input", "input-")):
                    target_ref = prefix+ref
                    refs.append(target_ref)
                    h.descriptors[target_ref] = h.descriptor(target_ref, kind=kind, **bindings)
        for kind, uid in (("dataset", version["dataset"]["dataset_uid"]),
                          ("snapshot", version["snapshot"]["snapshot_uid"])):
            ref = kind+"-"+uid
            refs.append(ref)
            h.descriptors[ref] = h.descriptor(
                ref, kind=kind, resource_uid=uid,
                source_uid=source["source_uid"], source_id=source["source_id"],
                release_uid=group["release"]["release_uid"],
                required_programs=("demo-prog-001",) if kind == "dataset" else ())
    refs += ["release", "source"]
    h.descriptors["release"] = h.descriptor("release", kind="release",
        resource_uid=group["release"]["release_uid"], release_uid=group["release"]["release_uid"],
        release_hash=group["release"]["release_hash"],
        catalog_id=group["release"]["document"]["catalog_id"],
        catalog_version=group["release"]["document"]["catalog_version"])
    h.descriptors["source"] = h.descriptor(
        "source", kind="source", source_id=source["source_id"], source_uid=source["source_uid"],
        resource_uid=source["source_uid"], release_uid=group["release"]["release_uid"])
    h.batch = ReadBatch((Candidate("result", ("result",)),), True, "baseline-only", (
        c.HistoryGap(code="baseline-only", from_revision=None, to_revision=0),))
    stored_segment = next((segment for segment in record["segments"]
                           if segment["effective_from"] <= effective_at
                           and (segment["effective_to"] is None or effective_at < segment["effective_to"])),
                          record["segments"][0])
    stored_ref = ("record-"+record["record_uid"]+"-"+str(record["revision"])+"-"+
                  str(stored_segment["segment_no"]))
    h.descriptors["result"] = h.descriptors[stored_ref].model_copy(update={
        "target_ref": "result", "linked_targets": tuple(refs)})
    segment = deepcopy(stored_segment)
    del segment["classification"]
    segment["endpoints"] = [
        {"direction": link["direction"], "entity_record_uid": link["record_uid"]}
        for link in stored_segment["endpoints"]]
    segment["input_links"] = [
        {"record_uid": link["record_uid"], "record_revision": link["revision"],
         "segment_no": link["segment_no"], "role": link["role"]}
        for link in stored_segment["input_links"]]
    selected_dataset = None
    if dataset:
        selected_dataset = {
            "dataset_uid": group["dataset"]["dataset_uid"],
            "dataset_manifest_hash": group["dataset"]["manifest_hash"],
            "snapshot_uid": group["snapshot"]["snapshot_uid"],
            "snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
            "source_uid": source["source_uid"],
            "snapshot_as_of_date": group["snapshot"]["as_of_date"],
            "dataset_version": group["dataset"]["dataset_version"],
            "calculation_version": group["dataset"]["calculation_version"],
            "dataset_state_at_checkpoint": "sealed", "current_dataset_state": "sealed",
        }
    value = {
        "record_uid": record["record_uid"], "record_kind": record["kind"],
        "record_revision": record["revision"], "source_uid": source["source_uid"],
        "definition_uid": record["definition_uid"], "evidence_kind": record["evidence_kind"],
        "key": record["key"],
        "release": {key: group["release"][key] for key in ("release_uid", "release_hash", "hash_domain")},
        "contract_hash": group["contracts"][0]["schema_hash"],
        "stamp": {"store_generation": GENERATION, "recorded_checkpoint": checkpoint},
        "segment": segment, "historical_availability": "available",
        "release_state_at_checkpoint": "published", "current_release_state": "published",
        "selected_dataset": selected_dataset, "inspection_only": True,
        "history_completeness": "baseline-only",
        "gaps": [{"code": "baseline-only", "from_revision": None, "to_revision": 0}],
        "correlation_id": CORRELATION,
    }
    proof = Projection(
        wire(value), ((group["release"]["release_uid"], wire(group["release"]["document"])),),
        tuple(wire(g) for g in (*prior_groups, group)),
    )
    h.payloads["result"] = proof
    objects = [b.CurrentObjectStatus(
        kind="catalog-version", resource_uid=group["release"]["release_uid"],
        source_uid=None, state="published", revision=1)]
    if dataset:
        objects.append(b.CurrentObjectStatus(
            kind="dataset", resource_uid=group["dataset"]["dataset_uid"],
            source_uid=None, state="sealed", revision=None))
    h.set_status(objects)
    query = c.Query(
        store_generation=GENERATION, checkpoint=checkpoint, effective_at=effective_at,
        dataset_uid=group["dataset"]["dataset_uid"] if dataset else None,
        dataset_manifest_hash=group["dataset"]["manifest_hash"] if dataset else None,
    )
    intent = c.ReadIntent(
        operation=c.Operation.RECORD, canonical_route="/ontology/v1/records/"+record["record_uid"],
        record_uid=record["record_uid"], query=query,
    )
    return intent, value


def binding_fixture(h):
    catalog, group, _ = operational_fixture(h)
    record_projection(h, group, dataset=True)
    source = group["source"]
    h.descriptors["source"] = h.descriptors["source"].model_copy(update={
        "resource_uid": source["source_uid"]})
    for kind in ("catalog", "use-case"):
        h.descriptors[kind] = h.descriptor(
            kind, kind=kind, resource_uid=OTHER, catalog_id=catalog["catalog_id"] if kind == "catalog" else None,
            use_case_id="impact" if kind == "use-case" else None)
    h.descriptors["result"] = h.descriptors["result"].model_copy(update={
        "linked_targets": h.descriptors["result"].linked_targets+("catalog", "use-case")})
    declaration = h.registry.source(group["release"]["release_uid"], source["source_uid"])
    pin = {
        "store_generation": GENERATION, "use_case_uid": OTHER, "use_case_id": "impact",
        "assignment_revision": 7, "catalog_uid": OTHER, "catalog_id": catalog["catalog_id"],
        "catalog_version": catalog["catalog_version"], "release_uid": group["release"]["release_uid"],
        "release_hash": group["release"]["release_hash"], "hash_domain": group["release"]["hash_domain"],
    }
    bound = {
        "binding_uid": OTHER, "binding_revision": 3, "source": declaration.model_dump(mode="json"),
        "dataset_uid": group["dataset"]["dataset_uid"],
        "dataset_manifest_hash": group["dataset"]["manifest_hash"],
        "snapshot_uid": group["snapshot"]["snapshot_uid"],
        "snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
        "record_contracts": [
            {key: contract[key] for key in ("contract_uid", "contract_version", "schema_hash")}
            for contract in group["contracts"]],
        "calculation_code_hash": group["provenance"]["calculation_code_hash"],
    }
    value = {
        "use_case_uid": OTHER, "source_uid": source["source_uid"], "source_id": source["source_id"],
        "binding_uid": OTHER, "binding_revision": 3, "state": "bound", "current_state": "bound",
        "target": {"catalog_pin": pin, "bound_dataset": bound}, "stamp": h.stamp.model_dump(),
        "inspection_only": True, "correlation_id": CORRELATION, "history_completeness": "baseline-only",
    }
    h.descriptors["result"] = h.descriptor(
        "result", kind="source", source_id=source["source_id"], source_uid=source["source_uid"],
        resource_uid=source["source_uid"], use_case_id="impact", release_uid=group["release"]["release_uid"],
        linked_targets=h.descriptors["result"].linked_targets)
    old = h.payloads["result"]
    h.payloads["result"] = replace(old, payload=wire(value))
    h.set_status(h.status.objects+(
        b.CurrentObjectStatus(
            kind="binding", resource_uid=OTHER, source_uid=source["source_uid"], state="bound", revision=3,
            target=c.ExecutionPin.model_validate(value["target"])),
        b.CurrentObjectStatus(
            kind="use-case", resource_uid=OTHER, source_uid=None, state="published", revision=7,
            target=c.CatalogPin.model_validate(pin)),
    ))
    intent = c.ReadIntent(
        operation=c.Operation.BINDING,
        canonical_route=f"/ontology/v1/use-cases/impact/sources/{source['source_id']}/binding",
        resource_id="impact", source_id=source["source_id"], query=c.Query())
    return intent, value


def target_bearing_history_fixture(h):
    """One explicit synthetic SQL-shaped reassignment, with two distinct pins."""
    template = json.loads((ROOT / "contracts/fixtures/supply-chain.catalog.json").read_text())
    template["governance"].update(
        status="published", reviewed_by="demo-reviewers",
        reviewed_at="2026-12-01T10:00:00Z", published_at="2026-12-01T10:01:00Z")
    use_case_uid = str(uuid5(UUID(OTHER), "history-use-case"))
    refs = ["history-use-case"]
    h.descriptors["history-use-case"] = h.descriptor(
        "history-use-case", kind="use-case", resource_uid=use_case_uid,
        use_case_id="impact", requires_history=True)
    pins, documents, statuses = [], [], []
    for label, revision, version in (("prior", 3, "1.0.0"), ("new", 4, "2.0.0")):
        catalog = deepcopy(template)
        catalog["catalog_id"] = label+"-catalog"
        catalog["catalog_version"] = version
        validate_catalog(catalog)
        catalog_uid = str(uuid5(UUID(OTHER), label+"-catalog"))
        release_uid = str(uuid5(UUID(OTHER), label+"-release"))
        digest = hashlib.sha256(wire(catalog)).hexdigest()
        pin = {
            "store_generation": GENERATION, "use_case_uid": use_case_uid, "use_case_id": "impact",
            "assignment_revision": revision, "catalog_uid": catalog_uid,
            "catalog_id": catalog["catalog_id"], "catalog_version": version,
            "release_uid": release_uid, "release_hash": digest,
            "hash_domain": "ontology-published-canonical-document-v1",
        }
        pins.append(pin)
        documents.append((release_uid, wire(catalog)))
        for kind, uid in (("catalog", catalog_uid), ("release", release_uid)):
            ref = label+"-"+kind
            refs.append(ref)
            h.descriptors[ref] = h.descriptor(
                ref, kind=kind, resource_uid=uid, catalog_id=catalog["catalog_id"],
                catalog_version=version, release_uid=release_uid, release_hash=digest,
                requires_history=True)
        statuses.append(b.CurrentObjectStatus(
            kind="catalog-version", resource_uid=release_uid, source_uid=None,
            state="published", revision=1))
    statuses.append(b.CurrentObjectStatus(
        kind="use-case", resource_uid=use_case_uid, source_uid=None, state="published",
        revision=4, target=c.CatalogPin.model_validate(pins[1])))
    h.set_status(statuses)

    def checked_catalog(encoded):
        validate_catalog(json.loads(encoded))
        return True

    h.registry.validate_catalog = checked_catalog
    change_uid = str(uuid5(UUID(OTHER), "reassignment-change"))
    event = {
        "change_ref": change_uid, "change_seq": 25, "recorded_at": "2026-12-01T11:30:00Z",
        "action": "reassign", "revision": 4, "content_revision": None, "actor_ref": None,
        "origin": "mock-import", "prior_target": {"kind": "catalog-pin", "pin": pins[0]},
        "new_target": {"kind": "catalog-pin", "pin": pins[1]},
        "inspection_only": True, "availability": "available", "history_completeness": "baseline-only",
    }
    h.descriptors["history-event"] = h.descriptor(
        "history-event", kind="event", resource_uid=change_uid, use_case_id="impact",
        requires_history=True, linked_targets=tuple(refs))
    h.descriptors["root"] = h.descriptor(
        "root", kind="use-case", resource_uid=use_case_uid, use_case_id="impact",
        requires_history=True)
    gaps = (c.HistoryGap(
        code="legacy-events-not-exposed", from_revision=None, to_revision=None),)
    h.batch = ReadBatch((Candidate("history-event", (25, change_uid)),), True, "baseline-only", gaps)
    h.payloads["history-event"] = Projection(
        wire(event), release_documents=tuple(documents), change_fact=wire(event))
    intent = c.ReadIntent(
        operation=c.Operation.ASSIGNMENT_HISTORY,
        canonical_route="/ontology/v1/use-cases/impact/history", resource_id="impact", query=c.Query())
    register_gap_provenance(h, intent, h.descriptors["history-use-case"].model_copy(update={
        "linked_targets": ("history-use-case",)}))
    return intent, event


def historical_rebind_fixture(h, *, reassign=False):
    """Selected checkpoint retains A; today's explicit binding points to B."""
    intent, historical = binding_fixture(h)
    baseline = json.loads(h.payloads["result"].operational_groups[0])
    validator = h.registry.validate_operational_group.__self__
    scenario = synthetic_scenario(
        baseline["release"]["document"], validator=validator, store_generation=GENERATION)
    correction = committed(scenario.correction, scenario.correction_stamp,
                           baseline["change"]["change_hash"])
    selected_status = h.status.objects
    current_pin = deepcopy(historical["target"])
    bound = current_pin["bound_dataset"]
    bound.update(
        binding_revision=4, dataset_uid=correction["dataset"]["dataset_uid"],
        dataset_manifest_hash=correction["dataset"]["manifest_hash"],
        snapshot_uid=correction["snapshot"]["snapshot_uid"],
        snapshot_manifest_hash=correction["snapshot"]["manifest_hash"])
    if reassign:
        # A separate current assignment revision must not rewrite the old pin.
        current_pin["catalog_pin"]["assignment_revision"] = 8
    current_objects = []
    for obj in selected_status:
        if obj.kind == "binding":
            obj = obj.model_copy(update={"revision": 4,
                                         "target": c.ExecutionPin.model_validate(current_pin)})
        elif obj.kind == "use-case":
            obj = obj.model_copy(update={
                "revision": current_pin["catalog_pin"]["assignment_revision"],
                "target": c.CatalogPin.model_validate(current_pin["catalog_pin"])})
        current_objects.append(obj)
    current_objects.append(b.CurrentObjectStatus(
        kind="dataset", resource_uid=bound["dataset_uid"], source_uid=None, state="sealed", revision=None))
    h.set_status(current_objects, historical=selected_status)
    historical["stamp"]["recorded_checkpoint"] = 10
    h.payloads["result"] = replace(h.payloads["result"], payload=wire(historical))
    intent = intent.model_copy(update={"query": c.Query(store_generation=GENERATION, checkpoint=10)})
    return intent, historical, current_pin


class AuthenticatedReadTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        isolated_io(self)
        self.h = Harness()

    async def failure(self, h, intent, code):
        with self.assertRaises(c.BoundaryFailure) as raised:
            await h.execute(intent)
        self.assertEqual(raised.exception.code, code)
        self.assertNotIn("audit.success", h.calls)
        for manager in h.obo_managers+h.read_managers:
            if manager.entered:
                self.assertEqual(manager.closed, 1)

    async def test_first_page_filters_before_payload_and_binds_only_admitted_key(self):
        intent = catalog_page(self.h)
        self.h.denied.add("b")
        result = json.loads(await self.h.execute(intent))
        self.assertEqual([item["catalog_id"] for item in result["items"]], ["a"])
        self.assertEqual(result["next_cursor"], "opaque-synthetic-cursor")
        self.assertNotIn("b", self.h.projected)
        state, = self.h.issued_states
        self.assertEqual(state.last_admitted_stable_key, ("a",))
        self.assertEqual(state.recorded_checkpoint, 25)
        self.assertEqual(state.policy_epoch, "epoch-1")
        self.assertLessEqual(b.instant(state.expires_at)-b.instant(state.issued_at), timedelta(minutes=5))
        self.assertLessEqual(b.instant(state.expires_at), b.instant(self.h.lease.expires_at))
        self.assertEqual(self.h.candidate_requests[0][3], 200)
        self.assertFalse(result["inspection_only"])
        self.assertEqual(result["history_completeness"], "complete")
        self.assertEqual(result["gaps"], [])

    async def test_continuation_reacquires_obo_and_uses_fixed_checkpoint_and_keyset(self):
        h = self.h
        intent = catalog_page(h, ("b", "c"))
        h.cursor_state = page_state(h)
        result = json.loads(await h.execute(intent.model_copy(update={"cursor": "opaque"})))
        self.assertEqual(result["stamp"]["recorded_checkpoint"], 10)
        _, selected, after, budget = h.candidate_requests[0]
        self.assertEqual((selected.recorded_checkpoint, after, budget), (10, ("a",), 200))
        self.assertEqual(len(h.obo_managers), 1)
        self.assertLess(h.calls.index("verify"), h.calls.index("cursor.resolve"))
        self.assertLess(h.calls.index("admit:operation"), h.calls.index("cursor.resolve"))
        self.assertEqual(len(h.read_managers), 1)

    async def test_foreign_expired_mutated_policy_generation_and_status_cursors_never_restart(self):
        changes = (
            {"operation": c.Operation.USE_CASES}, {"canonical_route": "/ontology/v1/use-cases"},
            {"subject_binding": "foreign"}, {"tenant_id": OTHER}, {"workspace_id": OTHER},
            {"policy_epoch": "epoch-2"}, {"store_generation": OTHER},
            {"expires_at": b.timestamp(NOW)}, {"issued_at": b.timestamp(NOW+timedelta(seconds=1))},
            {"expires_at": b.timestamp(NOW+timedelta(seconds=301))},
            {"relevant_assignment_binding_status_fingerprint": "b"*64},
            {"recorded_checkpoint": 26},
        )
        for change in changes:
            with self.subTest(change=change):
                h = Harness()
                intent = catalog_page(h, ("b",))
                h.cursor_state = page_state(h, **change)
                await self.failure(h, intent.model_copy(update={"cursor": "opaque"}), "cursor-stale")
                self.assertEqual(h.issued_states, [])
                self.assertEqual(h.projected, [])
                self.assertLessEqual(h.calls.count("reader.open"), 1)
        h = Harness()
        intent = catalog_page(h)
        h.hooks["cursor.resolve"] = c.BoundaryFailure("cursor-stale")
        await self.failure(h, intent.model_copy(update={"cursor": "tampered"}), "cursor-stale")
        self.assertNotIn("obo.acquire", h.calls)

    async def test_cursor_resolution_caller_expiry_deadline_and_cancellation_keep_original_failure(self):
        for change, code in (("expiry", "reauthentication-required"),
                             ("deadline", "deadline-exceeded"), ("cancel", "deadline-exceeded")):
            h = Harness()
            intent = catalog_page(h)
            h.cursor_state = page_state(h)
            if change == "expiry":
                h.caller = h.caller.model_copy(update={
                    "expires_at": b.timestamp(NOW+timedelta(seconds=10))})
                h.hooks["cursor.resolve"] = lambda: setattr(h, "now", NOW+timedelta(seconds=10))
            elif change == "deadline":
                h.hooks["cursor.resolve"] = lambda: setattr(h, "now", NOW+timedelta(seconds=60))
            else:
                h.hooks["cursor.resolve"] = lambda: setattr(h, "cancelled", True)
            with self.subTest(change=change):
                await self.failure(h, intent.model_copy(update={"cursor": "opaque"}), code)
                self.assertNotIn("authority", h.calls)
                self.assertNotIn("obo.acquire", h.calls)
                self.assertEqual(h.projected, [])

    async def test_capability_list_payload_requires_exact_catalog_descriptor_and_history_action_admission(self):
        for mismatch in ("kind", "catalog", "history-action"):
            h = Harness()
            intent = catalog_page(h, ("a",))
            if mismatch == "kind":
                h.descriptors["a"] = h.descriptors["a"].model_copy(update={"kind": "source"})
            elif mismatch == "catalog":
                h.descriptors["a"] = h.descriptors["a"].model_copy(update={"catalog_id": "foreign"})
            else:
                # The policy admits only metadata reads, never history.
                original = h.admit

                async def metadata_only(snapshot, read_intent, target):
                    decision = await original(snapshot, read_intent, target)
                    if target.requires_history:
                        return b.ProjectionDecision(disclose=False, disclose_actor=False)
                    if decision.disclose and target.kind == "catalog":
                        return b.ProjectionDecision(disclose=True, disclose_actor=False, actions=("read",))
                    return decision

                from types import SimpleNamespace
                h.dependencies = replace(h.dependencies, policy=SimpleNamespace(
                    load=h.load, admit=metadata_only, recheck=h.recheck))
                h.descriptors["a"] = h.descriptors["a"].model_copy(update={"requires_history": False})
            with self.subTest(mismatch=mismatch):
                await self.failure(h, intent, "integrity-mismatch")
                self.assertEqual(h.issued_states, [])

    async def test_scan_budget_overflow_unresolved_hidden_run_and_no_cursor_only_page(self):
        for count, exhausted, denied in ((201, True, False), (200, False, True), (1, False, True)):
            h = Harness()
            ids = tuple(f"a{i:03}" for i in range(count))
            intent = catalog_page(h, ids, exhausted=exhausted)
            if denied:
                h.denied.update(ids)
            with self.subTest(count=count, exhausted=exhausted):
                await self.failure(h, intent, "capacity-unavailable")
                self.assertEqual(h.issued_states, [])
        h = Harness()
        intent = catalog_page(h, ("a",))
        h.denied.add("a")
        result = json.loads(await h.execute(intent))
        self.assertEqual(result["items"], [])
        self.assertIsNone(result["next_cursor"])
        self.assertEqual(h.projected, [])

    async def test_lookahead_cannot_skip_later_hidden_candidate_and_disclose_its_history_gap(self):
        for code, start, end in (("redacted", 17, 17), ("redacted", None, None),
                                 ("retention-disposed", None, None)):
            h = Harness()
            intent = catalog_page(h, ("a", "b", "c"))
            h.denied.add("c")
            # limit=1 fills a and its admitted lookahead b before hidden c.
            # Batch provenance is not automatically public merely because the
            # iterator could stop early; no authority admits this private gap.
            gap = c.HistoryGap(code=code, from_revision=start, to_revision=end)
            h.batch = ReadBatch(h.batch.candidates, True, "partial", (gap,))
            with self.subTest(code=code, start=start):
                await self.failure(h, intent, "capacity-unavailable")
                self.assertEqual(h.issued_states, [])

    async def test_filtered_redaction_or_disposition_gap_with_null_ends_does_not_become_public_or_fake_complete(self):
        for code in ("redacted", "retention-disposed"):
            h = Harness()
            intent = catalog_page(h, ("a", "b")).model_copy(update={"limit": 50})
            h.denied.add("b")
            h.batch = ReadBatch(h.batch.candidates, True, "partial", (
                c.HistoryGap(code=code, from_revision=None, to_revision=None),))
            with self.subTest(code=code):
                await self.failure(h, intent, "capacity-unavailable")
                self.assertNotIn("b", h.projected)
                self.assertEqual(h.issued_states, [])

    async def test_unordered_duplicate_or_forged_stable_keys_discard_entire_page(self):
        for candidates in (
            (Candidate("b", ("b",)), Candidate("a", ("a",))),
            (Candidate("a", ("a",)), Candidate("a", ("a",))),
            (Candidate("a", ("forged",)),),
        ):
            h = Harness()
            intent = catalog_page(h)
            h.batch = ReadBatch(candidates, True, "complete", ())
            await self.failure(h, intent, "integrity-mismatch")
            self.assertEqual(h.issued_states, [])

    async def test_current_admission_is_required_for_root_prior_target_linked_inputs_and_all_programs(self):
        for denied in ("root", "prior", "input", "source", "program-b"):
            h = Harness()
            h.descriptors["root"] = h.descriptor("root", linked_targets=("prior", "input", "source", "program-b"))
            for ref in ("prior", "input", "source", "program-b"):
                h.descriptors[ref] = h.descriptor(ref, required_programs=("program-a", "program-b"))
            h.denied.add(denied)
            with self.subTest(denied=denied):
                await self.failure(h, h.intent(), "resource-unavailable")
                self.assertEqual(h.projected, [])

    async def test_policy_denies_missing_history_source_program_or_metadata_only_data_access(self):
        for denied_scope in ("history", "source", "program-a", "program-b", "business-data"):
            h = Harness()
            h.descriptors["root"] = h.descriptor(
                "root", requires_history=True, source_id="gold",
                required_programs=("program-a", "program-b"))
            original = h.admit

            async def scoped(snapshot, intent, target):
                decision = await original(snapshot, intent, target)
                needs_missing_scope = target.kind != "operation" and (
                    (denied_scope == "history" and target.requires_history)
                    or (denied_scope == "source" and target.source_id is not None)
                    or denied_scope in target.required_programs
                    or denied_scope == "business-data")
                if needs_missing_scope:
                    return b.ProjectionDecision(disclose=False, disclose_actor=False)
                return decision

            from dataclasses import replace
            from types import SimpleNamespace
            h.dependencies = replace(h.dependencies, policy=SimpleNamespace(
                load=h.load, admit=scoped, recheck=h.recheck))
            with self.subTest(denied_scope=denied_scope):
                await self.failure(h, h.intent(), "resource-unavailable")
                self.assertEqual(h.projected, [])

    async def test_cross_workspace_descriptor_is_existence_hidden_before_payload(self):
        h = self.h
        h.descriptors["root"] = h.descriptor("root", workspace_id=OTHER)
        await self.failure(h, h.intent(), "resource-unavailable")
        self.assertEqual(h.projected, [])

    async def test_authority_frontier_watermark_and_status_revision_are_required(self):
        for change in (
            {"stamp": c.Stamp(store_generation=OTHER, recorded_checkpoint=25)},
            {"fingerprint": "b"*64}, {"authority_revision": 2},
            {"stamp": c.Stamp(store_generation=GENERATION, recorded_checkpoint=26)},
        ):
            h = Harness()
            h.snapshot.current_status = h.status.model_copy(update=change)
            with self.subTest(change=change):
                await self.failure(h, h.intent(), "integrity-mismatch" if "fingerprint" in change
                                   else "authority-fenced")
                self.assertEqual(h.projected, [])

    async def test_old_generation_history_and_future_checkpoint_do_not_remap_or_fallback(self):
        for query, code in (
            (c.Query(store_generation=OTHER, checkpoint=10), "history-unavailable"),
            (c.Query(store_generation=GENERATION, checkpoint=26), "store-generation-conflict"),
        ):
            h = Harness()
            intent = catalog_page(h).model_copy(update={"query": query})
            await self.failure(h, intent, code)
            self.assertEqual(h.projected, [])

    async def test_null_unassigned_current_and_historical_revision_is_not_reset(self):
        for historical in (False, True):
            h = Harness()
            value = {
                "use_case_uid": OTHER, "use_case_id": "impact", "assignment_revision": 9,
                "target": None, "state": "unassigned", "current_state": "unassigned",
                "stamp": h.stamp.model_dump(), "inspection_only": historical,
                "correlation_id": CORRELATION, "history_completeness": "baseline-only",
            }
            h.payloads["capabilities"] = Projection(wire(value))
            h.descriptors["capabilities"] = h.descriptor(
                "capabilities", kind="use-case", resource_uid=OTHER, use_case_id="impact",
                requires_history=historical)
            h.set_status((b.CurrentObjectStatus(
                kind="use-case", resource_uid=OTHER, source_uid=None, state="unassigned", revision=9),))
            query = c.Query(store_generation=GENERATION, checkpoint=25) if historical else c.Query()
            intent = c.ReadIntent(
                operation=c.Operation.ASSIGNMENT, canonical_route="/ontology/v1/use-cases/impact/assignment",
                resource_id="impact", query=query)
            result = json.loads(await h.execute(intent))
            self.assertEqual(result["assignment_revision"], 9)
            self.assertIsNone(result["target"])
            self.assertEqual(result["inspection_only"], historical)

    async def test_history_keeps_real_import_checkpoint_gaps_and_redacts_actor(self):
        h = self.h
        h.actor_allowed = False
        h.batch = ReadBatch((Candidate("event", (10, OTHER)),), True, "baseline-only", (
            c.HistoryGap(code="legacy-events-not-exposed", from_revision=None, to_revision=None),))
        h.descriptors["event"] = h.descriptor(
            "event", kind="event", resource_uid=OTHER, use_case_id="impact", requires_history=True)
        event = {
            "change_ref": OTHER, "change_seq": 10, "recorded_at": "2026-12-01T11:00:00Z",
            "action": "baseline-import", "revision": 8, "content_revision": None,
            "actor_ref": "mock-importer", "origin": "mock-import", "prior_target": None,
            "new_target": None, "inspection_only": True, "availability": "available",
            "history_completeness": "baseline-only",
        }
        h.payloads["event"] = Projection(wire(event), change_fact=wire(event))
        intent = c.ReadIntent(
            operation=c.Operation.ASSIGNMENT_HISTORY,
            canonical_route="/ontology/v1/use-cases/impact/history", resource_id="impact", query=c.Query())
        register_gap_provenance(h, intent, h.descriptor(
            "public-import-coverage", kind="use-case", resource_uid=OTHER, use_case_id="impact",
            requires_history=True))
        result = json.loads(await h.execute(intent))
        expected = {**event, "actor_ref": None}
        self.assertEqual(result["items"], [expected])
        self.assertTrue(result["inspection_only"])
        self.assertEqual(result["gaps"][0]["code"], "legacy-events-not-exposed")
        self.assertNotIn("legacy_claim", result["items"][0])

    async def test_actual_prior_and_new_target_history_succeeds_only_with_both_pin_closures_admitted(self):
        h = self.h
        intent, event = target_bearing_history_fixture(h)
        result = json.loads(await h.execute(intent))
        self.assertEqual(result, {
            "items": [event], "next_cursor": None, "stamp": h.stamp.model_dump(),
            "inspection_only": True, "correlation_id": CORRELATION,
            "history_completeness": "baseline-only",
            "gaps": [{"code": "legacy-events-not-exposed", "from_revision": None, "to_revision": None}],
        })
        admitted = {descriptor.target_ref for descriptor in h.admission_requests}
        self.assertTrue({"prior-catalog", "prior-release", "new-catalog", "new-release",
                         "history-use-case"} <= admitted)
        self.assertLess(h.calls.index("admit:prior-catalog"), h.calls.index("project:history-event"))
        self.assertLess(h.calls.index("admit:new-catalog"), h.calls.index("project:history-event"))

    async def test_denying_each_actual_prior_or_new_target_filters_entire_event_without_restricted_refs(self):
        for ref in ("prior-catalog", "prior-release", "new-catalog", "new-release", "history-use-case"):
            h = Harness()
            intent, event = target_bearing_history_fixture(h)
            h.denied.add(ref)
            with self.subTest(denied=ref):
                if ref == "history-use-case":
                    await self.failure(h, intent, "capacity-unavailable")
                    continue
                encoded = await h.execute(intent)
                result = json.loads(encoded)
                self.assertEqual(result["items"], [])
                self.assertIsNone(result["next_cursor"])
                self.assertTrue(result["inspection_only"])
                self.assertNotIn("history-event", h.projected)
                for target in (event["prior_target"], event["new_target"]):
                    for field in ("catalog_id", "catalog_uid", "release_uid", "release_hash"):
                        self.assertNotIn(target["pin"][field], encoded.decode())
                self.assertEqual(h.issued_states, [])

    async def test_omitting_each_actual_prior_or_new_target_coverage_rejects_projection_not_partial_event(self):
        for ref in ("prior-catalog", "prior-release", "new-catalog", "new-release", "history-use-case"):
            h = Harness()
            intent, event = target_bearing_history_fixture(h)
            descriptor = h.descriptors["history-event"]
            h.descriptors["history-event"] = descriptor.model_copy(update={
                "linked_targets": tuple(link for link in descriptor.linked_targets if link != ref)})
            with self.subTest(omitted=ref):
                await self.failure(h, intent, "integrity-mismatch")
                self.assertNotIn(ref, {target.target_ref for target in h.admission_requests})
                self.assertEqual(h.issued_states, [])
                for target in (event["prior_target"], event["new_target"]):
                    self.assertNotIn(target["pin"]["release_hash"], repr(h.diagnostics))

    async def test_injected_payload_duplicate_fields_extra_fields_coercion_and_overflow_fail_whole(self):
        for payload, code in (
            (b'{"contract":"x","contract":"y"}', "integrity-mismatch"),
            (wire({"unexpected": "sensitive-row"}), "integrity-mismatch"),
            (b"x"*(1024*1024+1), "capacity-unavailable"),
        ):
            h = Harness()
            h.payloads["capabilities"] = Projection(payload)
            await self.failure(h, h.intent(), code)
        h = Harness()
        value = json.loads(h.payloads["capabilities"].payload)
        value["stamp"]["recorded_checkpoint"] = "25"
        h.payloads["capabilities"] = Projection(wire(value))
        await self.failure(h, h.intent(), "integrity-mismatch")

    async def test_schema_is_exact_registered_retained_bytes_not_latest_or_patched(self):
        h = self.h
        encoded = wire({"type": "object", "description": "<script>not executable</script>"})
        digest = hashlib.sha256(encoded).hexdigest()
        h.registry.schema = lambda version: (OTHER, digest, encoded)
        value = {
            "schema_version": "1.0.0", "schema_hash": digest, "format_uid": OTHER,
            "schema": json.loads(encoded), "stamp": h.stamp.model_dump(), "correlation_id": CORRELATION,
        }
        h.payloads["capabilities"] = Projection(wire(value))
        h.descriptors["capabilities"] = h.descriptor("capabilities", kind="schema", resource_uid=OTHER)
        intent = h.intent(c.Operation.SCHEMA)
        self.assertEqual(json.loads(await h.execute(intent))["schema"], json.loads(encoded))
        h.calls.clear()
        await self.failure(h, intent.model_copy(update={"query": c.Query(schema_version="future")}),
                           "format-unavailable")
        h.calls.clear()
        value["schema_hash"] = "b"*64
        h.payloads["capabilities"] = Projection(wire(value))
        await self.failure(h, intent, "integrity-mismatch")

    async def test_binding_pin_is_inspection_only_with_independent_counters_and_no_context(self):
        intent, value = binding_fixture(self.h)
        result = json.loads(await self.h.execute(intent))
        self.assertEqual(result, value)
        self.assertEqual(result["binding_revision"], 3)
        self.assertEqual(result["target"]["catalog_pin"]["assignment_revision"], 7)
        self.assertTrue(result["inspection_only"])
        for excluded in ("token", "context_token", "plan_token", "execution_token", "grants"):
            self.assertNotIn(excluded, result)
            self.assertNotIn(excluded, result["target"])
        self.assertEqual(self.h.calls.count("reader.open"), 1)

    async def test_bound_pin_must_match_selected_assignment_publication_and_dataset_status(self):
        for mismatch in ("assignment-revision", "unassigned", "publication", "dataset"):
            h = Harness()
            intent, _ = binding_fixture(h)
            statuses = []
            for obj in h.status.objects:
                update = {}
                if obj.kind == "use-case":
                    if mismatch == "assignment-revision":
                        update = {"revision": 8,
                                  "target": obj.target.model_copy(update={"assignment_revision": 8})}
                    elif mismatch == "unassigned":
                        update = {"state": "unassigned", "target": None}
                elif obj.kind == "catalog-version" and mismatch == "publication":
                    update = {"state": "draft"}
                elif obj.kind == "dataset" and mismatch == "dataset":
                    update = {"state": "withdrawn"}
                statuses.append(obj.model_copy(update=update))
            h.set_status(statuses)
            with self.subTest(mismatch=mismatch):
                await self.failure(h, intent, "integrity-mismatch")

    async def test_historical_binding_after_rebind_and_reassignment_preserves_old_pin_current_stale_pin_rejects(self):
        for reassign in (False, True):
            h = Harness()
            intent, historical, current_pin = historical_rebind_fixture(h, reassign=reassign)
            with self.subTest(reassign=reassign):
                result = json.loads(await h.execute(intent))
                self.assertEqual(result, historical)
                self.assertEqual(result["target"]["bound_dataset"]["binding_revision"], 3)
                self.assertEqual(result["target"]["catalog_pin"]["assignment_revision"], 7)
                self.assertNotEqual(result["target"]["bound_dataset"]["dataset_uid"],
                                    current_pin["bound_dataset"]["dataset_uid"])
                self.assertTrue(result["inspection_only"])
                h.calls.clear()
                stale_current = deepcopy(historical)
                stale_current["stamp"] = h.stamp.model_dump()
                h.payloads["result"] = replace(h.payloads["result"], payload=wire(stale_current))
                await self.failure(h, intent.model_copy(update={"query": c.Query()}), "integrity-mismatch")

    async def test_historical_rebind_keeps_final_current_admission_and_authority_checks(self):
        for stage in ("audit.success", "reader.close"):
            for change, code in (("admission", "scope-denied"), ("authority", "authority-fenced")):
                h = Harness()
                intent, _, _ = historical_rebind_fixture(h, reassign=True)
                if change == "admission":
                    h.hooks[stage] = lambda h=h: setattr(h, "recheck_allowed", False)
                else:
                    h.hooks[stage] = lambda h=h: setattr(
                        h, "authority_snapshot", h.authority_snapshot.model_copy(update={"fence_revision": 4}))
                with self.subTest(stage=stage, change=change):
                    with self.assertRaises(c.BoundaryFailure) as raised:
                        await h.execute(intent)
                    self.assertEqual(raised.exception.code, code)
                    self.assertEqual(h.calls.count("reader.open"), 1)
                    self.assertTrue(all(manager.closed == 1 for manager in h.obo_managers+h.read_managers))

    async def test_future_operational_group_cannot_back_bound_pin_at_earlier_checkpoint(self):
        h = self.h
        intent, _ = binding_fixture(h)
        old = h.payloads["result"]
        group = json.loads(old.operational_groups[0])
        group["change"]["change_seq"] = 26
        seal(group)
        h.payloads["result"] = replace(old, operational_groups=(wire(group),))
        await self.failure(h, intent, "integrity-mismatch")

    async def test_corrupt_nested_pin_version_source_manifest_calculation_and_contract_fail_whole_binding(self):
        for mutation in ("version128", "dataset-manifest", "snapshot-manifest", "calculation", "source", "contract"):
            h = Harness()
            intent, value = binding_fixture(h)
            if mutation == "version128":
                value["target"]["catalog_pin"]["catalog_version"] = "1"*125+".0.0"
            else:
                bound = value["target"]["bound_dataset"]
                if mutation == "dataset-manifest":
                    bound["dataset_manifest_hash"] = "b"*64
                elif mutation == "snapshot-manifest":
                    bound["snapshot_manifest_hash"] = "b"*64
                elif mutation == "calculation":
                    bound["calculation_code_hash"] = "b"*64
                elif mutation == "source":
                    bound["source"]["dataset_version"] = "foreign"
                else:
                    bound["record_contracts"][0]["schema_hash"] = "b"*64
            h.payloads["result"] = replace(h.payloads["result"], payload=wire(value))
            with self.subTest(mutation=mutation):
                await self.failure(h, intent, "integrity-mismatch")

    async def test_catalog_exact_release_hash_schema_and_untrusted_prose_are_plain_data(self):
        h = self.h
        catalog, group, _ = operational_fixture(h)
        value = {
            "catalog": catalog, "catalog_uid": OTHER, "version_uid": group["release"]["release_uid"],
            "revision": 8, "content_revision": None, "state": "published", "current_state": "published",
            "document_hash": group["release"]["release_hash"],
            "release": {key: group["release"][key] for key in ("release_uid", "release_hash", "hash_domain")},
            "stamp": h.stamp.model_dump(), "inspection_only": False,
            "history_completeness": "baseline-only",
            "gaps": [{"code": "legacy-events-not-exposed", "from_revision": None, "to_revision": None}],
        }
        h.descriptors["capabilities"] = h.descriptor(
            "capabilities", kind="catalog", resource_uid=group["release"]["release_uid"],
            catalog_id=catalog["catalog_id"], catalog_version=catalog["catalog_version"],
            release_uid=group["release"]["release_uid"], release_hash=group["release"]["release_hash"],
            linked_targets=("catalog-root", "version"))
        h.descriptors["catalog-root"] = h.descriptor(
            "catalog-root", kind="catalog", resource_uid=OTHER, catalog_id=catalog["catalog_id"])
        h.descriptors["version"] = h.descriptor(
            "version", kind="release", resource_uid=group["release"]["release_uid"],
            release_uid=group["release"]["release_uid"], release_hash=group["release"]["release_hash"],
            catalog_id=catalog["catalog_id"], catalog_version=catalog["catalog_version"])
        h.set_status((b.CurrentObjectStatus(
            kind="catalog-version", resource_uid=group["release"]["release_uid"],
            source_uid=None, state="published", revision=8),))
        h.payloads["capabilities"] = Projection(
            wire(value), ((group["release"]["release_uid"], wire(catalog)),))
        intent = c.ReadIntent(
            operation=c.Operation.CATALOG,
            canonical_route=f"/ontology/v1/catalogs/{catalog['catalog_id']}/versions/{catalog['catalog_version']}",
            resource_id=catalog["catalog_id"], version=catalog["catalog_version"], query=c.Query())
        self.assertEqual(json.loads(await h.execute(intent)), value)
        h.calls.clear()
        corrupt = deepcopy(value)
        corrupt["document_hash"] = "b"*64
        h.payloads["capabilities"] = replace(h.payloads["capabilities"], payload=wire(corrupt))
        await self.failure(h, intent, "integrity-mismatch")
        h.calls.clear()
        corrupt = deepcopy(value)
        corrupt["catalog"]["catalog_version"] = "1"*125+".0.0"
        h.payloads["capabilities"] = replace(h.payloads["capabilities"], payload=wire(corrupt))
        await self.failure(h, intent, "integrity-mismatch")

    async def test_baseline_correction_exact_dataset_history_and_no_effective_carry_forward(self):
        for revision, dataset in ((1, False), (2, False), (1, True)):
            h = Harness()
            _, baseline, correction = operational_fixture(h)
            group = baseline if revision == 1 else correction
            checkpoint = 10 if revision == 1 and not dataset else 25
            intent, expected = record_projection(h, group, checkpoint=checkpoint, dataset=dataset)
            result = json.loads(await h.execute(intent))
            self.assertEqual(result, expected)
            self.assertEqual(result["segment"]["payload"]["bom-quantity"], 2 if revision == 1 else 3)
            self.assertTrue(result["inspection_only"])
            self.assertNotIn("execution_token", result)
        h = Harness()
        _, baseline, correction = operational_fixture(h)
        intent, _ = record_projection(h, correction, (baseline,), effective_at="2026-12-02T00:00:00Z")
        await self.failure(h, intent, "effective-state-unavailable")

    async def test_exact_dataset_hash_miss_does_not_choose_latest_dataset(self):
        h = self.h
        _, baseline, _ = operational_fixture(h)
        intent, _ = record_projection(h, baseline, dataset=True)
        intent = intent.model_copy(update={"query": intent.query.model_copy(update={
            "dataset_manifest_hash": "b"*64})})
        await self.failure(h, intent, "effective-state-unavailable")

    async def test_retired_release_withdrawn_dataset_is_inspection_only_with_current_history_admission(self):
        h = self.h
        _, baseline, _ = operational_fixture(h)
        intent, value = record_projection(h, baseline, dataset=True)
        value["current_release_state"] = "retired"
        value["selected_dataset"]["current_dataset_state"] = "withdrawn"
        selected = h.status.objects
        h.set_status(tuple(obj.model_copy(update={
            "state": "retired" if obj.kind == "catalog-version" else "withdrawn",
        }) for obj in selected), historical=selected)
        # A historical checkpoint is required to distinguish the selected
        # sealed/published state from truthful current retirement/withdrawal.
        value["stamp"]["recorded_checkpoint"] = 10
        intent = intent.model_copy(update={
            "query": intent.query.model_copy(update={"checkpoint": 10})})
        old = h.payloads["result"]
        h.payloads["result"] = Projection(wire(value), old.release_documents, old.operational_groups)
        result = json.loads(await h.execute(intent))
        self.assertEqual(result["current_release_state"], "retired")
        self.assertEqual(result["selected_dataset"]["current_dataset_state"], "withdrawn")
        self.assertTrue(result["inspection_only"])
        h.calls.clear()
        h.denied.add("root")
        await self.failure(h, intent, "resource-unavailable")

    async def test_record_history_keeps_revision_hash_import_time_and_effective_ranges(self):
        h = self.h
        _, baseline, correction = operational_fixture(h)
        record_projection(h, correction, (baseline,))
        items = []
        candidates = []
        for group in (baseline, correction):
            record = next(r for r in group["records"] if r["kind"] == "evidence")
            ref = "revision-"+str(record["revision"])
            h.descriptors[ref] = h.descriptors["result"].model_copy(update={
                "target_ref": ref, "record_revision": record["revision"]})
            change = group["change"]
            value = {
                "record_uid": record["record_uid"], "record_revision": record["revision"],
                "change_seq": change["change_seq"], "recorded_at": change["recorded_at"],
                "effective_ranges": [
                    {"from": s["effective_from"], "to": s["effective_to"]}
                    for s in record["segments"]],
                "content_hash": record["content_hash"], "origin": "mock-import",
                "history_completeness": "baseline-only",
            }
            items.append(value)
            candidates.append(Candidate(ref, (change["change_seq"], record["revision"])))
            h.payloads[ref] = Projection(
                wire(value), ((group["release"]["release_uid"], wire(group["release"]["document"])),),
                (wire(group),))
        h.batch = ReadBatch(tuple(candidates), True, "baseline-only", (
            c.HistoryGap(code="baseline-only", from_revision=None, to_revision=0),))
        intent = c.ReadIntent(
            operation=c.Operation.RECORD_HISTORY,
            canonical_route="/ontology/v1/records/"+record["record_uid"]+"/history",
            record_uid=record["record_uid"], query=c.Query())
        register_gap_provenance(h, intent, h.descriptors["result"])
        result = json.loads(await h.execute(intent))
        self.assertEqual(result["items"], items)
        self.assertTrue(result["inspection_only"])
        self.assertIsNone(result["next_cursor"])

    async def test_record_lineage_corrupt_hash_and_renumbered_segment_are_not_repaired(self):
        for mutate in ("segment", "hash", "lineage", "unknown-contract"):
            h = Harness()
            _, baseline, _ = operational_fixture(h)
            intent, value = record_projection(h, baseline)
            if mutate == "segment":
                value["segment"]["segment_no"] = 9
            elif mutate == "hash":
                value["release"]["release_hash"] = "b"*64
            elif mutate == "lineage":
                value["segment"]["input_links"][0]["record_revision"] = 99
            else:
                value["contract_hash"] = "b"*64
            old = h.payloads["result"]
            h.payloads["result"] = Projection(wire(value), old.release_documents, old.operational_groups)
            with self.subTest(mutate=mutate):
                await self.failure(h, intent, "integrity-mismatch")

    async def test_metadata_only_or_mismatched_descriptor_cannot_authorize_record_or_linked_input(self):
        for mismatch in ("kind", "source", "source-uid", "release", "release-hash", "contract",
                         "revision", "segment", "resource", "record-kind", "programs"):
            h = Harness()
            _, baseline, _ = operational_fixture(h)
            intent, _ = record_projection(h, baseline)
            for ref, descriptor in tuple(h.descriptors.items()):
                if not ref.startswith(("record-", "input-record-")) and ref != "result":
                    continue
                changes = {
                    "kind": {"kind": "catalog", "required_programs": ()},
                    "source": {"source_id": "foreign-source"},
                    "source-uid": {"source_uid": OTHER},
                    "release": {"release_uid": OTHER},
                    "release-hash": {"release_hash": "b"*64},
                    "contract": {"contract_hash": "b"*64},
                    "revision": {"record_revision": 99},
                    "segment": {"segment_no": 99},
                    "resource": {"resource_uid": OTHER},
                    "record-kind": {"record_kind": "entity"},
                    "programs": {"required_programs": ("foreign-program",)},
                }[mismatch]
                h.descriptors[ref] = descriptor.model_copy(update=changes)
            with self.subTest(mismatch=mismatch):
                await self.failure(h, intent, "integrity-mismatch")

    async def test_record_and_record_history_reject_registered_snapshot_column_mismatch(self):
        for operation in (c.Operation.RECORD, c.Operation.RECORD_HISTORY):
            h = Harness()
            _, baseline, _ = operational_fixture(h)
            intent, expected = record_projection(h, baseline)
            declaration = h.registry.source(baseline["release"]["release_uid"], baseline["source"]["source_uid"])
            if operation == c.Operation.RECORD_HISTORY:
                record = next(row for row in baseline["records"] if row["kind"] == "evidence")
                value = {
                    "record_uid": record["record_uid"], "record_revision": record["revision"],
                    "change_seq": baseline["change"]["change_seq"],
                    "recorded_at": baseline["change"]["recorded_at"],
                    "effective_ranges": [
                        {"from": s["effective_from"], "to": s["effective_to"]}
                        for s in record["segments"]],
                    "content_hash": record["content_hash"], "origin": "mock-import",
                    "history_completeness": "baseline-only",
                }
                h.payloads["result"] = replace(h.payloads["result"], payload=wire(value))
                h.batch = ReadBatch((Candidate("result", (10, 1)),), True, "baseline-only", h.batch.gaps)
                intent = c.ReadIntent(
                    operation=c.Operation.RECORD_HISTORY,
                    canonical_route="/ontology/v1/records/"+record["record_uid"]+"/history",
                    record_uid=record["record_uid"], query=c.Query())
                register_gap_provenance(h, intent, h.descriptors["result"])
                expected = {
                    "items": [value], "next_cursor": None, "stamp": h.stamp.model_dump(),
                    "inspection_only": True, "correlation_id": CORRELATION,
                    "history_completeness": "baseline-only",
                    "gaps": [gap.model_dump() for gap in h.batch.gaps],
                }
            with self.subTest(operation=operation):
                self.assertEqual(json.loads(await h.execute(intent)), expected)
                h.calls.clear()
                # Only the protected registered column changes after success.
                h.registry.source = lambda *args: declaration.model_copy(update={
                    "snapshot": declaration.snapshot.model_copy(update={"column": "foreign_snapshot_column"})})
                await self.failure(h, intent, "integrity-mismatch")

    async def test_stored_second_segment_number_and_hidden_input_are_preserved(self):
        h = self.h
        _, baseline, _ = operational_fixture(h)
        for record in baseline["records"]:
            second = deepcopy(record["segments"][0])
            record["segments"][0]["effective_to"] = "2026-12-01T12:00:00Z"
            second["effective_from"] = "2026-12-01T12:00:00Z"
            second["segment_no"] = 2
            for link in second["input_links"]:
                link["segment_no"] = 2
            record["segments"].append(second)
        seal(baseline)
        intent, _ = record_projection(h, baseline)
        result = json.loads(await h.execute(intent))
        self.assertEqual(result["segment"]["segment_no"], 2)
        self.assertTrue(all(link["segment_no"] == 2 for link in result["segment"]["input_links"]))
        h = Harness()
        _, baseline, _ = operational_fixture(h)
        intent, _ = record_projection(h, baseline)
        hidden = next(ref for ref in h.descriptors if ref.startswith("record-"))
        h.denied.add(hidden)
        await self.failure(h, intent, "resource-unavailable")
        self.assertEqual(h.projected, [])
