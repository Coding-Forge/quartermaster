"""Native boundary tests with injected identity/driver doubles; never live SQL."""

import asyncio
import base64
from concurrent.futures import Future
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys
from threading import Lock
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from adapters.managed_native import (
    ExistingCertificateObo, InstalledNativeQualification, NativeBinding,
    NativeOperatorBinding, NativeSession, NativeWorkerRegistry,
)
from adapters.sql_profile import GovernmentDatabaseProfile
from managed_canonical import ManagedError
from managed_contracts import Subject


TENANT = "00000000-0000-4000-8000-000000000001"
OID = "00000000-0000-4000-8000-000000000002"
GENERATION = "00000000-0000-4000-8000-000000000003"
REQUEST = "00000000-0000-4000-8000-000000000004"
CLOSURE = "00000000-0000-4000-8000-000000000005"
NOW = datetime(2026, 12, 18, 19, tzinfo=timezone.utc)
SUBJECT = Subject(tenant_id=TENANT, oid=OID, actor_ref="test-only-caller",
                  admission_fingerprint="a" * 64)
PROFILE = GovernmentDatabaseProfile(
    host="test-only.high-database.fabric.microsoft.us", database="test_only",
    authority="https://login.microsoftonline.us",
    scope="https://database.usgovcloudapi.net/.default",
    encrypt=True, trust_server_certificate=False, hostname_validation=True,
)
ALLOWLIST = frozenset(((PROFILE.host, PROFILE.database),))


def qualification_document():
    """Structural custody double, not measured/approved native qualification."""
    return {
        "format": "ontology-native-operation-qualification-v1",
        "transport_use": "hosted-management", "physical_version": "ontology-managed-records-3",
        "binding_hash": "b" * 64, "target_reference": "test-only-target",
        "host": PROFILE.host, "database": PROFILE.database, "schema_sha256": "c" * 64,
        "routine_sha256": {name: "d" * 64 for name in (
            "ManagedSaveDraftCore", "ManagedImportDatasetCore",
            "ManagedInitializeImportCore", "ManagedAssertV3EmptyCore",
        )},
        "format_hash": "e" * 64, "store_generation": GENERATION,
        "initialization_descriptor_hash": None,
        "read_retention_seconds": 0, "retention_evidence_reference": None,
        "retention_evidence_sha256": None, "native_artifact_sha256": "f" * 64,
        "approved_from": (NOW - timedelta(hours=1)).isoformat(),
        "approved_until": (NOW + timedelta(hours=1)).isoformat(),
        "permissions_evidence_reference": "test-only-permissions",
        "driver_bounds_evidence_reference": "test-only-bounds",
        "isolation_closure_evidence_reference": "test-only-closure",
        "principal_mapping_evidence_reference": "test-only-mapping",
        "custody_approval_references": ["test-only-custodian-a", "test-only-custodian-b"],
        "principals": [{
            "tenant_id": TENANT, "oid": OID, "admission_fingerprint": "a" * 64,
            "delegated_sid_base64": base64.b64encode(b"test-only-sid").decode(),
            "database_principal": "test_only_principal",
            "operations": ["ontology.read-record", "ontology.save-catalog", "ontology.import-dataset"],
            "source_permission_evidence_references": ["test-only-source-permission"],
            "data_policy_reference": "test-only-program-policy",
        }],
    }


def install(document=None, *, clock=None, raw=None, approved=None, artifact="f" * 64):
    raw = raw if raw is not None else json.dumps(
        document or qualification_document(), sort_keys=True, separators=(",", ":"),
    ).encode()
    return InstalledNativeQualification(
        raw_evidence=raw,
        approved_evidence_sha256=approved or hashlib.sha256(raw).hexdigest(),
        installed_native_artifact_sha256=artifact, clock=clock or (lambda: (NOW, 0.1)),
    )


class ManagedNativeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))

    async def reject_binding(self, qualification, *, subject=SUBJECT,
                             operation="ontology.read-record", profile=PROFILE):
        with self.assertRaises(ManagedError) as caught:
            await qualification.require_binding(subject, operation, profile)
        self.assertEqual(caught.exception.code, "sql-operation-binding-unqualified")
        self.assertEqual(caught.exception.status, 503)

    async def test_exact_principal_operation_admission_and_target_pins_survive_qualification(self):
        binding = await install().require_binding(SUBJECT, "ontology.read-record", PROFILE)
        self.assertEqual(binding.delegated_sid, b"test-only-sid")
        self.assertEqual(binding.database_principal, "test_only_principal")
        self.assertEqual(binding.reference, "b" * 64)
        self.assertEqual(binding.target_pins.schema_sha256, "c" * 64)
        self.assertEqual(binding.target_pins.store_generation, GENERATION)
        for updates in ({"oid": GENERATION}, {"tenant_id": GENERATION},
                        {"admission_fingerprint": "0" * 64}):
            with self.subTest(updates=updates):
                await self.reject_binding(install(), subject=SUBJECT.model_copy(update=updates))
        await self.reject_binding(install(), operation="ontology.read-record-history")
        await self.reject_binding(install(), profile=SimpleNamespace(
            host=PROFILE.host, database="unadmitted"))
        duplicated = qualification_document()
        duplicated["principals"].append(deepcopy(duplicated["principals"][0]))
        await self.reject_binding(install(duplicated))

    async def test_clock_uncertainty_requires_full_operation_budget_inside_approved_window(self):
        for now, error in (
            (NOW - timedelta(hours=1), 0.1), (NOW + timedelta(hours=1, seconds=-60), 0),
            (NOW, True), (NOW, 1.01), (NOW, -0.1),
            (NOW.astimezone(timezone(timedelta(hours=1))), 0),
        ):
            with self.subTest(now=now, error=error):
                await self.reject_binding(install(clock=lambda: (now, error)))

    def test_pins_canonical_bytes_routine_set_and_retention_evidence_are_not_self_qualifying(self):
        raw = json.dumps(qualification_document(), sort_keys=True, separators=(",", ":")).encode()
        cases = [
            {"raw": raw, "approved": "0" * 64},
            {"raw": raw + b"\n"}, {"artifact": "0" * 64},
        ]
        missing = qualification_document()
        del missing["routine_sha256"]["ManagedAssertV3EmptyCore"]
        cases.append({"document": missing})
        for arguments in cases:
            with self.subTest(arguments=list(arguments)):
                with self.assertRaises(ManagedError) as caught:
                    install(**arguments)
                self.assertEqual(caught.exception.code, "sql-operation-binding-unqualified")
        document = qualification_document()
        document["read_retention_seconds"] = 60
        with self.assertRaises(ManagedError) as caught:
            install(document)
        self.assertEqual(caught.exception.code, "read-retention-unqualified")
        document.update(retention_evidence_reference="test-only-retention",
                        retention_evidence_sha256="1" * 64)
        self.assertEqual(install(document).document.read_retention_seconds, 60)

    async def test_hosted_and_operator_paths_never_fallback_and_readers_are_session_local(self):
        qualification = install()
        tokens = SimpleNamespace(
            certificate_obo=AsyncMock(return_value="test-only-assertion"),
            approved_operator=AsyncMock(return_value="test-only-operator-assertion"),
        )
        readers = []

        def reader_factory(**context):
            reader = SimpleNamespace(format_hash="e" * 64, context=context)
            readers.append(reader)
            return reader

        arguments = dict(
            profile=PROFILE, allowlist=ALLOWLIST, qualification=qualification,
            tokens=tokens, reader_factory=reader_factory, compiler_factory=lambda **kw: object(),
            worker_registry=NativeWorkerRegistry(native_fingerprint="f" * 64),
        )
        sessions = [SimpleNamespace(connect=AsyncMock()) for _ in range(3)]
        with patch("adapters.managed_native.NativeSession", side_effect=sessions) as factory:
            hosted = NativeBinding(**arguments)
            first = await hosted.open(SUBJECT, "ontology.read-record")
            second = await hosted.open(SUBJECT, "ontology.read-record")
            self.assertIsNot(first.reader, second.reader)
            with self.assertRaises(ManagedError) as caught:
                await hosted.open(SUBJECT, "ontology.import-dataset")
            self.assertEqual(caught.exception.code, "operator-binding-required")
            operator = NativeOperatorBinding(**arguments)
            await operator.open(SUBJECT, "ontology.import-dataset")
            with self.assertRaises(ManagedError) as caught:
                await operator.open(SUBJECT, "ontology.read-record")
            self.assertEqual(caught.exception.code, "operator-operation-unavailable")
            self.assertEqual(factory.call_count, 3)
        self.assertEqual(tokens.certificate_obo.await_count, 2)
        tokens.approved_operator.assert_awaited_once_with(SUBJECT, PROFILE.scope)
        tokens.certificate_obo.side_effect = ManagedError("delegation-unavailable", 503)
        with patch("adapters.managed_native.NativeSession") as factory:
            with self.assertRaises(ManagedError):
                await hosted.open(SUBJECT, "ontology.read-record")
            factory.assert_not_called()
        self.assertEqual(tokens.approved_operator.await_count, 1)

    async def test_obo_uses_only_validated_request_assertion_and_always_clears_certificate(self):
        exchange_module, certificate_module = ModuleType("delegated_identity"), ModuleType("delegated_probe")
        credentials = []

        def certificate(settings):
            value = {"private_key": "test-only-not-a-real-key", "thumbprint": "test-only"}
            credentials.append(value)
            return value

        certificate_module.vault_certificate_credential = Mock(side_effect=certificate)
        exchange_module.exchange_token = Mock(return_value="test-only-delegated")
        with patch.dict(sys.modules, {
            "delegated_identity": exchange_module, "delegated_probe": certificate_module,
        }):
            settings = SimpleNamespace(tenant_id=TENANT)
            callers = [SimpleNamespace(object_id=OID, assertion=f"test-only-request-{i}") for i in range(2)]
            for caller in callers:
                self.assertEqual(await ExistingCertificateObo(
                    validated_caller=caller, settings=settings,
                ).certificate_obo(SUBJECT, PROFILE.scope), "test-only-delegated")
            self.assertIs(exchange_module.exchange_token.call_args_list[0].args[0], callers[0])
            self.assertIs(exchange_module.exchange_token.call_args_list[1].args[0], callers[1])
            exchange_module.exchange_token.side_effect = RuntimeError("test-only-failure")
            with self.assertRaises(ManagedError) as caught:
                await ExistingCertificateObo(validated_caller=callers[0], settings=settings).certificate_obo(
                    SUBJECT, PROFILE.scope)
            self.assertEqual(caught.exception.code, "delegation-unavailable")
            self.assertEqual(credentials, [{}, {}, {}])
            before = exchange_module.exchange_token.call_count
            with self.assertRaises(ManagedError):
                await ExistingCertificateObo(validated_caller=callers[0], settings=settings).certificate_obo(
                    SUBJECT, "https://database.windows.net/.default")
            self.assertEqual(exchange_module.exchange_token.call_count, before)

    async def test_confirmed_native_cleanup_is_idempotent_but_failed_worker_cannot_claim_abort(self):
        cursor = Mock()
        cursor.nextset.return_value = False
        cursor.fetchone.side_effect = [(0, 0), None]
        connection = Mock()
        connection.cursor.return_value = cursor
        session = NativeSession()
        session._connection = connection
        closure = await session.rollback_and_close()
        self.assertFalse(closure["commit_dispatched"])
        self.assertTrue(closure["worker_closed"])
        connection.close.assert_called_once()
        self.assertIsNone(await session.rollback_and_close())
        self.assertEqual(cursor.execute.call_args_list[0].args,
                         ("IF @@TRANCOUNT>0 ROLLBACK TRANSACTION",))
        failed = NativeSession()
        failed._failed = True
        with self.assertRaises(ManagedError) as caught:
            await failed.rollback_and_close()
        self.assertEqual(caught.exception.code, "target-closure-uncertain")
        self.assertIsNone(failed._closure)

    def test_termination_requires_scoped_completed_uncommitted_worker_not_just_missing_receipt(self):
        registry = NativeWorkerRegistry(native_fingerprint="f" * 64)
        future = Future()
        future.set_result(None)
        session = SimpleNamespace(
            _lock=Lock(), _closed=True, _failed=False, _connection=None,
            _commit_dispatched=False, _futures={future},
            _closure={"reference": CLOSURE, "commit_dispatched": False},
        )
        registry.register(session, SimpleNamespace(request_uuid=REQUEST, subject=SUBJECT),
                          SimpleNamespace(intent_hash="1" * 64, binding_reference="b" * 64,
                                          reference="test-only-prepared"))
        arguments = dict(tenant_id=TENANT, oid=OID, request_uuid=REQUEST,
                         intent_hash="1" * 64, worker_reference=CLOSURE)
        self.assertTrue(registry.termination(**arguments)["native_jobs_complete"])
        for field, value in (("oid", GENERATION), ("intent_hash", "0" * 64)):
            with self.subTest(field=field):
                with self.assertRaises(ManagedError) as caught:
                    registry.termination(**(arguments | {field: value}))
                self.assertEqual((caught.exception.status, caught.exception.code),
                                 (404, "resource-unavailable"))
        for field, value in (
            ("_closed", False), ("_failed", True), ("_connection", object()),
            ("_commit_dispatched", True), ("_futures", {Future()}), ("_closure", None),
        ):
            with self.subTest(field=field):
                original = getattr(session, field)
                setattr(session, field, value)
                try:
                    with self.assertRaises(ManagedError) as caught:
                        registry.termination(**arguments)
                    self.assertEqual(caught.exception.code, "worker-termination-unavailable")
                finally:
                    setattr(session, field, original)


if __name__ == "__main__":
    unittest.main()
