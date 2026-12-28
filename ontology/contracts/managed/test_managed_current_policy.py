"""Concrete policy/metadata-closure tests over actual portable source identities.

Only SQL metadata delivery and qualified time/release inputs are mocked. No
business cells, endpoints or evidence references are invented or rewritten.
"""

from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_contracts import Stamp
from managed_import import CaptureAdmission, CapturedFloat64Fidelity, prepare_dataset
from managed_policy import CurrentPolicy, PolicyDisclosure, PolicyReader
from managed_store import ReadSelection
from test_managed_acquisition import NOW, encode
from test_managed_portable_support import FIXTURES, projected_inputs, source_mapping


TENANT = "00000000-0000-4000-8000-000000000001"
OID = "00000000-0000-4000-8000-000000000002"
CATALOG = "quartermaster-supply-chain"


def actual_prepared_dataset():
    pins = json.loads((FIXTURES / "portable-projection-pins.json").read_text())
    portable = projected_inputs()
    admission = CaptureAdmission(manifest_sha256=pins["manifest_sha256"],
                                 float64_fidelity_sha256=pins["float64_fidelity_sha256"])
    return prepare_dataset(
        raw_manifest=portable.raw_manifest, captures=portable.captures,
        mapping=source_mapping(manifest_pin=pins["manifest_sha256"],
                               fidelity_pin=pins["float64_fidelity_sha256"]),
        admission=admission, float64_verifier=CapturedFloat64Fidelity(
            raw_fidelity_evidence=portable.raw_fidelity,
            raw_source_capture=portable.captures["qm_silver_supplier"], admission=admission))


def policy_document(dataset, identity_hashes, *, whole_source=False, whole_datasets=(), history=False):
    return {
        "format": "ontology-managed-data-policy-v1", "generation": "test-only-generation",
        "valid_from": (NOW - timedelta(hours=1)).isoformat(),
        "valid_until": (NOW + timedelta(hours=1)).isoformat(),
        "principals": [{
            "tenant_id": TENANT, "oid": OID, "actor_ref": "test-only-actor",
            "catalogs": [{
                "catalog_id": CATALOG, "name": "Actual source catalog", "read": True,
                "edit": True, "history": history, "source_uids": [dataset.mapping.source_uid],
            }],
            "permitted_operations": [
                "ontology.read-catalog", "ontology.read-versions", "ontology.read-records",
                "ontology.read-record", "ontology.read-record-history", "ontology.read-catalog-history",
                "ontology.save-catalog", "ontology.copy-catalog-version",
            ],
            "data": [{
                "source_uid": dataset.mapping.source_uid, "whole_source": whole_source,
                "identity_hashes": [] if whole_source else sorted(identity_hashes),
                "source_admission_evidence": ["test-only-source-admission"],
                "program_admission_evidence": ["test-only-explicit-program-admission"],
                "shared_object_admission_evidence": ["test-only-explicit-shared-object-admission"],
                "whole_dataset_uids": list(whole_datasets),
            }],
        }],
    }


class ActualClosureMetadata:
    """Source-derived identity and relationship metadata only; payload fails."""

    def __init__(self, dataset):
        self.dataset = dataset
        self.uids = {
            record.identity_hash: f"00000000-0000-4000-8000-{index + 100:012x}"
            for index, record in enumerate(dataset.records)
        }
        self.by_uid = {self.uids[record.identity_hash]: record for record in dataset.records}
        self.calls = []

    async def execute(self, sql, parameters, *, max_rows, max_bytes):
        self.calls.append((sql, parameters, max_rows, max_bytes))
        if "SELECT selected_revision" in sql:
            return [{"selected_revision": 1}] if parameters[1] in self.by_uid else []
        if "m.key_hash AS identity_hash" in sql:
            uid, revision, checkpoint, repeated = parameters
            if checkpoint != repeated or revision not in (1, None):
                raise AssertionError("Unpinned authorization metadata")
            record = self.by_uid.get(uid)
            return [] if record is None else [{
                "source_uid": self.dataset.mapping.source_uid,
                "identity_hash": record.identity_hash, "revision": 1,
            }]
        if "FROM ontology_i2.RelationshipEndpoint" in sql:
            _, uid, revision = parameters
            return [{"record_uid": self.uids[key], "revision": 1}
                    for key in self.by_uid[uid].endpoint_identities.values()]
        if "FROM ontology_i2.EvidenceLink" in sql:
            uid, revision = parameters
            return [{"record_uid": self.uids[key], "revision": 1}
                    for _, key in self.by_uid[uid].input_identities]
        raise AssertionError("Payload/count loading before complete closure admission: " + sql)


class ManagedCurrentPolicyTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = actual_prepared_dataset()

    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.now = NOW
        self.release = Mock()
        self.metadata = ActualClosureMetadata(self.dataset)
        self.root = next(record for record in self.dataset.records if len(record.input_identities) >= 4)
        self.denied_input = self.root.input_identities[0][1]
        self.allowed = {record.identity_hash for record in self.dataset.records} - {self.denied_input}

    def make_policy(self, **kwargs):
        return CurrentPolicy(
            raw=encode(policy_document(self.dataset, self.allowed, **kwargs)),
            clock=lambda: (self.now, 0.1), release_check=self.release)

    async def subject(self, policy):
        return await policy.admission(SimpleNamespace(object_id=OID))

    async def reader(self, policy):
        subject = await self.subject(policy)
        reader = PolicyReader(
            policy=policy, subject=subject, operation="ontology.read-record",
            retained_format_hash="a" * 64, now=lambda: int(NOW.timestamp()), retention_seconds=0)
        reader._selection = ReadSelection(
            stamp=Stamp(store_generation=TENANT, checkpoint=17),
            retained_until=0, history={}, coverage=[])
        return reader

    async def test_editor_catalog_and_source_presence_do_not_admit_ungranted_actual_evidence_input(self):
        policy = self.make_policy()
        subject = await self.subject(policy)
        self.assertEqual(await policy.admit(subject, "ontology.save-catalog", {
            "catalog_id": CATALOG}), policy.fingerprint)
        self.assertTrue(policy.descriptor_allowed(subject, {
            "source_uid": self.dataset.mapping.source_uid, "identity_hash": self.root.identity_hash}))
        reader = await self.reader(policy)
        root_uid = self.metadata.uids[self.root.identity_hash]
        self.assertFalse(await reader.closure(
            self.metadata, root_uid, 1, dataset_uid=self.dataset.mapping.dataset_uid))
        with self.assertRaises(ManagedError) as caught:
            await reader.records(self.metadata, {"dataset_uid": self.dataset.mapping.dataset_uid}, [root_uid])
        self.assertEqual(caught.exception.code, "access-denied")
        for sql, _, _, _ in self.metadata.calls:
            self.assertNotIn("record_bytes", sql)
            self.assertNotIn("segment_bytes", sql)
            self.assertNotIn("payload", sql.lower())

    async def test_complete_actual_closure_is_admitted_but_cached_result_still_rechecks_release_and_validity(self):
        policy = CurrentPolicy(
            raw=encode(policy_document(self.dataset, {r.identity_hash for r in self.dataset.records})),
            clock=lambda: (self.now, 0.1), release_check=self.release)
        reader = await self.reader(policy)
        root_uid = self.metadata.uids[self.root.identity_hash]
        self.assertTrue(await reader.closure(
            self.metadata, root_uid, 1, dataset_uid=self.dataset.mapping.dataset_uid))
        calls = len(self.metadata.calls)
        self.assertTrue(await reader.closure(
            self.metadata, root_uid, 1, dataset_uid=self.dataset.mapping.dataset_uid))
        self.assertEqual(len(self.metadata.calls), calls)
        self.now += timedelta(hours=2)
        with self.assertRaises(ManagedError) as caught:
            await reader.closure(self.metadata, root_uid, 1, dataset_uid=self.dataset.mapping.dataset_uid)
        self.assertEqual(caught.exception.code, "admission-expired")
        self.assertGreater(self.release.call_count, 1)

    async def test_revision_and_history_permission_are_independent_of_editor_and_current_read(self):
        policy = self.make_policy()
        subject = await self.subject(policy)
        await policy.admit(subject, "ontology.read-record", {"catalog_id": CATALOG})
        for operation, extra in (
            ("ontology.read-record", {"revision": 1}),
            ("ontology.read-catalog", {"catalog_revision": 1}),
            ("ontology.read-record-history", {}),
            ("ontology.read-catalog-history", {}),
        ):
            with self.subTest(operation=operation, extra=extra):
                with self.assertRaises(ManagedError) as caught:
                    await policy.admit(subject, operation, {"catalog_id": CATALOG, **extra})
                self.assertEqual(caught.exception.code, "access-denied")
        for changed in (
            subject.model_copy(update={"tenant_id": OID}),
            subject.model_copy(update={"admission_fingerprint": "0" * 64}),
        ):
            with self.assertRaises(ManagedError) as caught:
                await policy.admit(changed, "ontology.read-record", {"catalog_id": CATALOG})
            self.assertEqual(caught.exception.code, "admission-changed")

    async def test_partial_or_whole_source_without_explicit_dataset_grant_withholds_raw_totals(self):
        visible = [{"record_uid": self.metadata.uids[self.root.identity_hash]}] * 2
        for whole_source in (False, True):
            with self.subTest(whole_source=whole_source):
                policy = self.make_policy(whole_source=whole_source)
                subject = await self.subject(policy)
                # Deliberately omit raw_reconciliation. Reading it without the
                # explicit whole-dataset grant would fail rather than be hidden.
                context, counts = await PolicyDisclosure(policy, subject).project(
                    dataset_uid=self.dataset.mapping.dataset_uid,
                    retained={
                        "source_uid": self.dataset.mapping.source_uid,
                        "admitted_members": visible, "whole_closure_admitted": True,
                    },
                    selection=Stamp(store_generation=TENANT, checkpoint=17))
                self.assertEqual(context.disclosure, "withheld")
                self.assertIsNone(context.objects)
                self.assertEqual(counts.count_scope, "caller-visible")
                self.assertEqual(counts.membership_records, 1)
                self.assertEqual(counts.managed_records, 1)
                for field in ("captured_rows", "accepted_source_rows", "rejected_source_rows",
                              "source_rows", "entity_records", "relationship_records",
                              "evidence_records", "by_definition"):
                    self.assertIsNone(getattr(counts, field), field)

    def test_missing_shared_object_evidence_duplicate_principal_and_noncanonical_policy_fail_closed(self):
        document = policy_document(self.dataset, self.allowed)
        missing = deepcopy(document)
        missing["principals"][0]["data"][0]["shared_object_admission_evidence"] = [""]
        duplicate = deepcopy(document)
        duplicate["principals"].append(deepcopy(duplicate["principals"][0]))
        for raw in (encode(missing), encode(duplicate), encode(document) + b"\n"):
            with self.subTest(length=len(raw)):
                with self.assertRaises(ManagedError) as caught:
                    CurrentPolicy(raw=raw, clock=lambda: (NOW, 0.1), release_check=self.release)
                self.assertEqual(caught.exception.code, "managed-policy-invalid")


if __name__ == "__main__":
    unittest.main()
