"""AF2 extension unit/history tests using the existing offline AF2 fixtures.

No SQL/network execution or platform durability qualification. Mixed-history
checks use the real verifier and signed checkpoints. Coordinator tests inject
the proof/transport seam to isolate reservation and failure ordering.
"""

import asyncio
import base64
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID

ONTOLOGY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY / "contracts" / "managed"))

from test_af2 import (
    AF2Fixture, EPOCH, OPERATOR, OTHER, TENANT, c, hashed, independent_history, signed, wire,
)
from ontology.authority_foundation.ontology_operations import (
    Binding, Coordinator, Installation, Materials, Runtime, build_ontology_event,
    object_name, ontology_sql_artifact, policy_reference, prepared_reference,
)
from ontology.authority_foundation.provider import head_for
from ontology.authority_foundation.verification import verify
from managed_authority import Prepared, TargetProof
from managed_canonical import ManagedError, canonical, digest
from managed_capture_inputs import CaptureReference, dataset_document, reference_dataset
from managed_contracts import MutationIntent, Stamp, Subject
from managed_import import CaptureAdmission, CapturedFloat64Fidelity, prepare_dataset
from test_managed_portable_support import FIXTURES, projected_inputs, source_mapping
from test_managed_store import GENERATION, REQUEST, TARGET, proposed


FINGERPRINTS = {name: char * 64 for name, char in (
    ("extension_reader_fingerprint", "a"), ("coordinator_fingerprint", "b"),
    ("target_verifier_fingerprint", "c"), ("native_transport_fingerprint", "d"),
)}


def binding_document(root, *, refs=()):
    return {
        "format": "af2-ontology-operations-1", "provider_epoch": str(root.epoch),
        "root_hash": root.manifest_hash,
        "genesis_checkpoint_hash": root.retained_genesis_checkpoint_hash,
        "target_reference": "test-only-target", "store_generation": GENERATION,
        "initialization_descriptor_hash": None, "target_schema_fingerprint": "e" * 64,
        "journal_extension_schema_fingerprint": "f" * 64,
        "physical_version": "ontology-managed-records-3", **FINGERPRINTS,
        "worker_origin": "https://test-only.azurewebsites.us",
        "worker_scope": "api://00000000-0000-4000-8000-000000000001/.default",
        "approval_references": ["test-only-security", "test-only-records"],
        "operating_start": root.start.isoformat().replace("+00:00", "Z"),
        "operating_end": root.end.isoformat().replace("+00:00", "Z"),
        "retained_until": root.end.isoformat().replace("+00:00", "Z"),
        "maximum_reference_count": 64, "maximum_object_bytes": 1048576,
        "maximum_inventory_bytes": 8388608, "maximum_reconstruction_seconds": 15,
        "retained_captures": [r.model_dump(mode="json") for r in refs],
        "scopes": [{
            "tenant_id": str(TENANT), "oid": str(OPERATOR), "admission_fingerprint": "a" * 64,
            "operations": ["ontology.save-catalog", "ontology.copy-catalog-version", "ontology.import-dataset"],
            "read": True, "history": True, "catalog_ids": [TARGET["catalog_id"]],
            "source_uids": [], "version_uids": [],
            "scope_policy_reference": "test-only-current-program-policy",
        }],
    }


def checkpoint(case, event, prior):
    """Independent AF2 extension checkpoint encoding/signature oracle."""
    unsigned = {
        "format": "authority-foundation-json-1", "event": event.model_dump(mode="json"),
        "previous_checkpoint_hash": prior.checkpoint_hash,
        "pending_operation_id": str(event.operation_id) if event.phase == "prepare" else None,
        "acknowledged_terminal_sequence":
            prior.acknowledged_terminal_sequence if event.phase == "prepare" else event.sequence,
        "frontier": event.after.frontier.model_dump(mode="json"),
        "mutation_count": event.after.mutation_count,
        "target_root_hash": case.root.target_root_hash, "root_hash": case.root.manifest_hash,
        "signing_key_version_ref": case.root.signing_key.reference,
    }
    value = hashed("ontology-checkpoint", unsigned)
    return c.parse(c.Checkpoint, {
        **unsigned, "checkpoint_hash": value,
        "signature": signed(case.keys[0], "ontology-checkpoint", {**unsigned, "checkpoint_hash": value}),
    })


class ManagedAF2Tests(AF2Fixture):
    def setUp(self):
        super().setUp()
        self.legacy_head, self.legacy_checkpoints, self.legacy_snapshot = independent_history(
            self, aborted=True)
        self.root = replace(
            self.root, retained_genesis_checkpoint_hash=self.legacy_checkpoints[0].checkpoint_hash)
        self.subject = Subject(tenant_id=str(TENANT), oid=str(OPERATOR),
                               actor_ref="test-only-actor", admission_fingerprint="a" * 64)
        self.human = SimpleNamespace(tenant_id=TENANT, oid=OPERATOR, recheck=Mock())
        self.document = binding_document(self.root)
        self.binding = c.parse(Binding, self.document)
        self.binding_hash = c.digest("ontology-binding", self.binding)
        self.installation = Installation(
            active_hash=self.binding_hash, bindings={self.binding_hash: self.document},
            installed_fingerprints=FINGERPRINTS,
        )
        self.target_verifier = SimpleNamespace(
            current=AsyncMock(), verify=AsyncMock(), verify_retained=Mock())
        self.abort_verifier = SimpleNamespace(
            worker_client=SimpleNamespace(profile=SimpleNamespace(
                origin=self.binding.worker_origin, scope=self.binding.worker_scope)),
            native_fingerprint="d" * 64, verify=AsyncMock(), verify_retained=Mock(),
        )
        self.runtime = Runtime(root=self.root, installation=self.installation,
                               target_verifier=self.target_verifier, abort_verifier=self.abort_verifier)
        self.intent = MutationIntent(
            operation="ontology.save-catalog", operation_version="1", request_uuid=REQUEST,
            subject=self.subject, target=TARGET,
            expected=Stamp(store_generation=GENERATION, checkpoint=17),
            policy_reference=policy_reference(self.root, self.binding_hash, self.legacy_checkpoints[-1]),
            operator_approval_reference=None, proposed=proposed(),
        )

    def prepare_event(self, intent=None, *, version="test-only-intent-version"):
        intent = intent or self.intent
        raw = canonical(intent.model_dump(mode="json"))
        pointer = {
            "format": "af2-ontology-intent-reference-1", "operation": intent.operation,
            "binding_hash": self.binding_hash, "sha256": hashlib.sha256(raw).hexdigest(),
            "length": len(raw), "name": object_name(self.root, intent.request_uuid, "intent"),
            "version": version,
        }
        event = build_ontology_event(
            self.root, self.human, intent, self.binding_hash, self.legacy_snapshot.state,
            self.legacy_snapshot.policies[-1], self.now, pointer=pointer)
        prepared_checkpoint = checkpoint(self, event, self.legacy_checkpoints[-1])
        row = {
            "operation_id": intent.request_uuid, "operation": intent.operation,
            "tenant_id": intent.subject.tenant_id, "oid": intent.subject.oid,
            "intent_bytes": raw, "sha256": pointer["sha256"], "length": len(raw),
            "binding_hash": self.binding_hash, "intent_hash": event.intent_hash,
            "request_hash": intent.request_hash(), "prepare_sequence": event.sequence,
        }
        return prepared_checkpoint, row, {pointer["name"]: (raw, version)}

    def inventory_session(self, rows, objects):
        return SimpleNamespace(
            sql=SimpleNamespace(ontology_intents=AsyncMock(return_value=rows)),
            blobs=SimpleNamespace(ontology_objects=objects))

    def budget(self):
        return SimpleNamespace(check=Mock(return_value=self.now))

    def test_installation_binds_root_genesis_all_packaged_groups_and_retains_old_binding_history(self):
        self.assertEqual(self.installation.checked(self.root)[self.binding_hash], self.binding)
        for field in ("root_hash", "genesis_checkpoint_hash", *FINGERPRINTS):
            with self.subTest(field=field):
                document = deepcopy(self.document)
                document[field] = "0" * 64
                key = c.digest("ontology-binding", c.parse(Binding, document))
                changed = Installation(active_hash=key, bindings={key: document},
                                       installed_fingerprints=FINGERPRINTS)
                with self.assertRaises(c.Failure) as caught:
                    changed.checked(self.root)
                self.assertEqual(caught.exception.code, "ontology-extension-unqualified")
        old = deepcopy(self.document)
        old["approval_references"] = ["test-only-previous-security", "test-only-previous-records"]
        old_hash = c.digest("ontology-binding", c.parse(Binding, old))
        combined = Installation(
            active_hash=self.binding_hash,
            bindings={old_hash: old, self.binding_hash: self.document},
            installed_fingerprints=FINGERPRINTS)
        self.assertEqual(set(combined.checked(self.root)), {old_hash, self.binding_hash})

    def test_real_mixed_history_verifier_keeps_legacy_bytes_and_fences_pending_without_owner(self):
        async def exercise():
            prepared, row, objects = self.prepare_event()
            checkpoints = self.legacy_checkpoints + [prepared]
            session = self.inventory_session([row], objects)
            materials = await self.runtime.verify_inventory(
                session, self.budget(), checkpoints, None)
            snapshot = self.legacy_snapshot.model_copy(update={
                "state": prepared.event.after,
                "events": self.legacy_snapshot.events + [prepared.event],
            })
            head = head_for(self.root, prepared, UUID(REQUEST))
            before = [wire(value) for value in self.legacy_checkpoints]
            proof = verify(self.root, head, checkpoints, snapshot, owner=UUID(REQUEST),
                           ontology=materials)
            self.assertEqual(proof.checkpoint, prepared)
            self.assertEqual([wire(value) for value in checkpoints[:-1]], before)
            for arguments in ({}, {"owner": UUID(REQUEST)}):
                with self.subTest(arguments=arguments):
                    with self.assertRaises(c.Failure):
                        verify(self.root, head, checkpoints, snapshot, **arguments)
            with self.assertRaises(c.Failure):
                verify(self.root, head, checkpoints, snapshot, ontology=materials)
            # SQL and immutable intent disagreement must fail even with a
            # valid signed checkpoint and the initiating pending owner.
            bad = deepcopy(row)
            bad["intent_bytes"] += b"\n"
            with self.assertRaises(c.Failure):
                await self.runtime.verify_inventory(
                    self.inventory_session([bad], objects), self.budget(), checkpoints, None)
        asyncio.run(exercise())

    def test_inventory_requires_exact_immutable_version_no_extra_object_and_full_row_intent_equality(self):
        async def exercise():
            prepared, row, objects = self.prepare_event()
            for fault in ("missing-row", "duplicate-row", "missing-object", "extra-object", "wrong-bytes"):
                with self.subTest(fault=fault):
                    rows, values = [deepcopy(row)], dict(objects)
                    if fault == "missing-row":
                        rows.clear()
                    elif fault == "duplicate-row":
                        rows *= 2
                    elif fault == "missing-object":
                        values.clear()
                    elif fault == "extra-object":
                        values[self.root.namespace + "captures/" + "0" * 64 + ".bin"] = (b"x", "extra")
                    else:
                        name = next(iter(values))
                        values[name] = (values[name][0] + b"\n", values[name][1])
                    with self.assertRaises(c.Failure):
                        await self.runtime.verify_inventory(
                            self.inventory_session(rows, values), self.budget(),
                            self.legacy_checkpoints + [prepared], None)
            name = next(iter(objects))
            self.assertEqual(self.runtime.expected_version(self.root, name, [prepared]),
                             "test-only-intent-version")
            with self.assertRaises(c.Failure):
                self.runtime.expected_version(self.root, name, [])
        asyncio.run(exercise())

    def test_source_derived_referenced_capture_inventory_reconstructs_exact_full_import_bytes(self):
        async def exercise():
            portable = projected_inputs()
            pins = json.loads((FIXTURES / "portable-projection-pins.json").read_text())
            admission = CaptureAdmission(manifest_sha256=pins["manifest_sha256"],
                                         float64_fidelity_sha256=pins["float64_fidelity_sha256"])
            mapping = source_mapping(manifest_pin=pins["manifest_sha256"],
                                     fidelity_pin=pins["float64_fidelity_sha256"])
            dataset = prepare_dataset(
                raw_manifest=portable.raw_manifest, captures=portable.captures, mapping=mapping,
                admission=admission, float64_verifier=CapturedFloat64Fidelity(
                    raw_fidelity_evidence=portable.raw_fidelity,
                    raw_source_capture=portable.captures["qm_silver_supplier"], admission=admission))
            captures = [
                ("manifest", "portable-source-manifest", portable.raw_manifest),
                ("float64-fidelity", "portable-float64-fidelity", portable.raw_fidelity),
                *(("capture", name, raw) for name, raw in sorted(portable.captures.items())),
            ]
            refs, objects = [], {}
            for kind, name, raw in captures:
                sha = hashlib.sha256(raw).hexdigest()
                ref = CaptureReference(
                    name=self.root.namespace + "captures/" + sha + ".bin",
                    version="test-only-retained-version", sha256=sha, length=len(raw),
                    encoding="utf-8", kind=kind, object_name=name, source_uid=mapping.source_uid)
                refs.append(ref)
                objects[ref.name] = (raw, ref.version)
            document = binding_document(self.root, refs=refs)
            binding = c.parse(Binding, document)
            binding_hash = c.digest("ontology-binding", binding)
            installation = Installation(active_hash=binding_hash, bindings={binding_hash: document},
                                        installed_fingerprints=FINGERPRINTS)
            runtime = Runtime(root=self.root, installation=installation,
                              target_verifier=self.target_verifier, abort_verifier=self.abort_verifier)
            reference_proposed = reference_dataset(dataset, [r.model_dump(mode="json") for r in refs])
            self.assertEqual(dataset_document(reference_proposed, objects), dataset.model_dump(mode="json"))
            # Full and referenced modes preserve the same actual prepared rows;
            # neither creates a replacement capture or a new operational fact.
            for value in (dataset.model_dump(mode="json"), reference_proposed):
                intent = self.intent.model_copy(update={
                    "operation": "ontology.import-dataset", "proposed": value,
                    "operator_approval_reference": "test-only-import-approval",
                })
                old_hash = self.binding_hash
                self.binding_hash = binding_hash
                try:
                    prepared, row, retained = self.prepare_event(intent)
                finally:
                    self.binding_hash = old_hash
                retained.update(objects)
                materials = await runtime.verify_inventory(
                    self.inventory_session([row], retained), self.budget(),
                    self.legacy_checkpoints + [prepared], None)
                self.assertEqual(materials.intents[REQUEST][1].proposed, value)
            wrong = dict(objects)
            ref = refs[0]
            wrong[ref.name] = (objects[ref.name][0], "different-version")
            with self.assertRaises(ManagedError) as caught:
                dataset_document(reference_proposed, wrong)
            self.assertEqual(caught.exception.code, "retained-capture-mismatch")
        asyncio.run(exercise())

    def coordinator_fixture(self, *, rows=None, failure=None):
        """Transport/proof doubles isolate coordinator effects and barriers."""
        events = []
        prepared, row, objects = self.prepare_event()
        session = SimpleNamespace(
            open=AsyncMock(), cleanup=AsyncMock(), close_head=AsyncMock(),
            head_blobs=SimpleNamespace(
                head=AsyncMock(return_value=(self.legacy_head, "test-only-etag")),
                cas=AsyncMock(side_effect=lambda *args: events.append("head-reserved") or "test-only-etag")),
            sql=SimpleNamespace(
                ontology_intents=AsyncMock(return_value=[row] if rows is None else rows),
                append_ontology=AsyncMock(side_effect=lambda *args, **kw: events.append("sql-intent"))),
            blobs=SimpleNamespace(
                ontology_objects={},
                create_ontology_object=AsyncMock(
                    side_effect=lambda *args: events.append("immutable-intent") or "test-only-intent-version")),
        )
        baseline = SimpleNamespace(
            checkpoint=self.legacy_checkpoints[-1], checkpoints=self.legacy_checkpoints,
            state=self.legacy_snapshot.state, policy=self.legacy_snapshot.policies[-1],
            snapshot=self.legacy_snapshot,
        )
        checked = SimpleNamespace(checkpoint=prepared)
        provider = SimpleNamespace(
            root=self.root, clock=self.clock, gate=SimpleNamespace(check=Mock()),
            active=True, mode="established", quarantined=False, inflight=False,
            ontology=self.runtime,
            proof=AsyncMock(side_effect=[(baseline, "test-only-etag"), (checked, "test-only-etag")]),
        )
        coordinator = Coordinator(provider=provider, runtime=self.runtime,
                                  session_factory=lambda *a, **kw: session)
        if failure is not None:
            getattr(session.blobs, "create_ontology_object").side_effect = failure
        return coordinator, provider, session, prepared, events

    def test_prepare_returns_only_after_immutable_intent_sql_and_checkpoint_agree_and_keeps_live_barrier(self):
        async def exercise():
            coordinator, provider, session, prepared, events = self.coordinator_fixture()
            with patch.object(coordinator, "_identity", return_value=self.human), patch(
                "ontology.authority_foundation.ontology_operations.checkpoint_event",
                new=AsyncMock(return_value=prepared),
            ):
                result = await coordinator.prepare(
                    assertion="test-only", intent_bytes=canonical(self.intent.model_dump(mode="json")),
                    binding_reference=self.binding_hash)
            self.assertEqual(events, ["head-reserved", "immutable-intent", "sql-intent", "head-reserved"])
            self.assertTrue(provider.inflight)
            self.assertFalse(provider.quarantined)
            self.assertIs(coordinator.pending.session, session)
            self.assertEqual(result.reference, prepared_reference(self.root, self.binding_hash, prepared))
            self.assertEqual(session.sql.append_ontology.call_args.kwargs["intent_bytes"],
                             canonical(self.intent.model_dump(mode="json")))
            session.cleanup.assert_not_awaited()
            self.target_verifier.verify.assert_not_awaited()
        asyncio.run(exercise())

    def test_failure_after_reservation_quarantines_keeps_fence_and_cleans_without_replay(self):
        async def exercise():
            coordinator, provider, session, prepared, events = self.coordinator_fixture(
                failure=RuntimeError("test-only-immutable-write-uncertain"))
            with patch.object(coordinator, "_identity", return_value=self.human):
                with self.assertRaises(RuntimeError):
                    await coordinator.prepare(
                        assertion="test-only", intent_bytes=canonical(self.intent.model_dump(mode="json")),
                        binding_reference=self.binding_hash)
            self.assertTrue(provider.inflight)
            self.assertTrue(provider.quarantined)
            session.sql.append_ontology.assert_not_awaited()
            session.blobs.create_ontology_object.assert_awaited_once()
            session.cleanup.assert_awaited_once()
            session.close_head.assert_awaited_once()
        asyncio.run(exercise())

    def test_pending_status_resolves_subject_and_current_admission_before_owner_exception(self):
        async def exercise():
            coordinator, provider, session, prepared, events = self.coordinator_fixture()
            session.head_blobs.head.return_value = (head_for(self.root, prepared, UUID(REQUEST)), "test-only-etag")
            provider.proof.side_effect = None
            provider.proof.return_value = (
                SimpleNamespace(checkpoints=self.legacy_checkpoints + [prepared]), "test-only-etag")
            with patch.object(coordinator, "_identity", return_value=self.human):
                result = await coordinator.inspect(
                    assertion="test-only", subject=self.subject, request_uuid=REQUEST)
            self.assertEqual(result.status, "pending")
            self.assertIsNone(result.result)
            self.assertEqual(provider.proof.call_args.kwargs["owner"], UUID(REQUEST))
            self.target_verifier.current.assert_awaited_once()
            self.assertFalse(provider.inflight)
            session.head_blobs.cas.assert_not_awaited()
            for fault in ("other-subject", "current-admission-changed", "wrong-target"):
                with self.subTest(fault=fault):
                    provider.proof.reset_mock()
                    subject = self.subject
                    arguments = {}
                    if fault == "other-subject":
                        subject = subject.model_copy(update={"oid": str(OTHER)})
                    elif fault == "current-admission-changed":
                        subject = subject.model_copy(update={"admission_fingerprint": "0" * 64})
                    else:
                        arguments["expected_target"] = {"catalog_id": "unadmitted"}
                    with patch.object(coordinator, "_identity", return_value=self.human):
                        with self.assertRaises(c.Failure) as caught:
                            await coordinator.inspect(
                                assertion="test-only", subject=subject, request_uuid=REQUEST, **arguments)
                    self.assertEqual((caught.exception.status, caught.exception.code),
                                     (404, "operation-not-found"))
                    provider.proof.assert_not_awaited()
        asyncio.run(exercise())

    def test_fixed_seven_batch_extension_sql_requires_external_hash_and_never_executes(self):
        raw = (ONTOLOGY / "authority_foundation/ontology_operations.sql").read_bytes()
        expected = hashlib.sha256(raw).hexdigest()
        artifact = ontology_sql_artifact(approved_sql_sha256=expected)
        self.assertEqual(len(artifact.batches), 7)
        self.assertEqual(artifact.sha256, expected)
        self.assertNotIn("\nGO\n", "\n".join(artifact.batches))
        with self.assertRaises(c.Failure) as caught:
            ontology_sql_artifact(approved_sql_sha256="0" * 64)
        self.assertEqual((caught.exception.status, caught.exception.code),
                         (403, "ontology-sql-artifact-unapproved"))


if __name__ == "__main__":
    unittest.main()
