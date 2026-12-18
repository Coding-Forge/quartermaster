"""Request-local composition using injected JWT/admission boundaries."""

import asyncio
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_composition import NativeClock, NativeManagedRequests, native_operator_store
from test_managed_native import GENERATION, NOW, OID, SUBJECT, TENANT, install


class ManagedCompositionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.packages = self.enterContext(patch(
            "managed_composition.require_packaged_artifacts",
            return_value=SimpleNamespace(fingerprints={"native_transport_fingerprint": "f" * 64}),
        ))
        self.identity = SimpleNamespace(
            settings=SimpleNamespace(tenant_id=TENANT),
            authenticate=Mock(),
        )
        self.admission = AsyncMock(return_value=SUBJECT)
        self.arguments = dict(
            repository_root=Path(__file__).resolve().parents[3],
            independently_approved_fingerprints={"test-only": "0" * 64},
            identity=self.identity, admission=self.admission,
            profile=object(), allowlist=object(), qualification=install(),
            witness_profile=object(), authority_binding=object(), policy=object(),
            cursors=object(), materials=object(), workers=object(),
        )

    @staticmethod
    def request(assertion):
        return SimpleNamespace(headers={"authorization": assertion}, state=SimpleNamespace())

    async def test_each_request_keeps_its_own_validated_assertion_while_workflow_roles_grant_nothing(self):
        callers = {
            "Bearer test-only-one": SimpleNamespace(object_id=OID, assertion="test-only-one"),
            "Bearer test-only-two": SimpleNamespace(object_id=OID, assertion="test-only-two"),
        }
        self.identity.authenticate.side_effect = lambda value: (
            callers[value], frozenset({"pilot-editor-not-managed-admission"}))
        requests = [self.request(value) for value in callers]
        factory = NativeManagedRequests(**self.arguments)
        subjects = await asyncio.gather(*(factory.authenticate(request) for request in requests))
        self.assertEqual(subjects, [SUBJECT, SUBJECT])
        self.assertEqual(self.admission.await_count, 2)
        with patch("managed_composition._native_store", side_effect=lambda **kw: kw) as stores:
            results = await asyncio.gather(*(
                factory.store_factory(request, subject)
                for request, subject in zip(requests, subjects, strict=True)
            ))
        for request, result in zip(requests, results, strict=True):
            self.assertIs(result["validated_caller"], callers[request.headers["authorization"]])
            self.assertFalse(result["operator"])
            self.assertEqual(result["subject"], SUBJECT)
        self.assertEqual(stores.call_count, 2)
        self.packages.assert_called_once()

    async def test_unmapped_admission_or_identity_mismatch_never_populates_request_state_or_builds_store(self):
        self.identity.authenticate.return_value = (SimpleNamespace(object_id=OID), {"editor"})
        factory = NativeManagedRequests(**self.arguments)
        for admitted in (
            None, SUBJECT.model_copy(update={"oid": GENERATION}),
            SUBJECT.model_copy(update={"tenant_id": GENERATION}),
        ):
            with self.subTest(admitted=admitted):
                request = self.request("Bearer test-only")
                self.admission.return_value = admitted
                with self.assertRaises(ManagedError) as caught:
                    await factory.authenticate(request)
                self.assertEqual((caught.exception.status, caught.exception.code), (403, "access-denied"))
                self.assertFalse(hasattr(request.state, "managed_native_caller"))
                with patch("managed_composition._native_store") as store:
                    with self.assertRaises(ManagedError) as caught:
                        await factory.store_factory(request, SUBJECT)
                    self.assertEqual(caught.exception.code, "authentication-required")
                    store.assert_not_called()

    async def test_authenticated_subject_cannot_be_substituted_at_store_factory(self):
        self.identity.authenticate.return_value = (SimpleNamespace(object_id=OID), set())
        factory = NativeManagedRequests(**self.arguments)
        request = self.request("Bearer test-only")
        await factory.authenticate(request)
        with patch("managed_composition._native_store") as store:
            with self.assertRaises(ManagedError) as caught:
                await factory.store_factory(
                    request, SUBJECT.model_copy(update={"admission_fingerprint": "0" * 64}))
            self.assertEqual(caught.exception.code, "authentication-required")
            store.assert_not_called()

    def test_packaged_native_mismatch_prevents_request_factory_construction(self):
        self.packages.return_value.fingerprints["native_transport_fingerprint"] = "0" * 64
        with self.assertRaises(ManagedError) as caught:
            NativeManagedRequests(**self.arguments)
        self.assertEqual(caught.exception.code, "native-composition-unqualified")
        self.identity.authenticate.assert_not_called()

    def test_separate_operator_composition_checks_subject_tenant_and_packaged_native_pin(self):
        arguments = {
            key: value for key, value in self.arguments.items()
            if key not in ("identity", "admission")
        }
        arguments.update(
            subject=SUBJECT, validated_operator_caller=SimpleNamespace(object_id=OID),
            operator_settings=self.identity.settings,
        )
        with patch("managed_composition._native_store", return_value="test-only-store") as store:
            self.assertEqual(native_operator_store(**arguments), "test-only-store")
            self.assertTrue(store.call_args.kwargs["operator"])
            for overrides in (
                {"validated_operator_caller": SimpleNamespace(object_id=GENERATION)},
                {"operator_settings": SimpleNamespace(tenant_id=GENERATION)},
            ):
                with self.subTest(overrides=list(overrides)):
                    store.reset_mock()
                    with self.assertRaises(ManagedError) as caught:
                        native_operator_store(**(arguments | overrides))
                    self.assertEqual(caught.exception.code, "operator-admission-denied")
                    store.assert_not_called()

    def test_protected_clock_produces_consistent_utc_wire_and_epoch_encodings(self):
        clock = NativeClock(lambda: (NOW, 0.1))
        self.assertEqual(clock.unix_seconds(), int(NOW.timestamp()))
        self.assertEqual(clock.recorded_at(), "2026-12-18T19:00:00.000000Z")
        for error in (True, -1, 1.01):
            with self.subTest(error=error):
                with self.assertRaises(ManagedError) as caught:
                    NativeClock(lambda: (NOW, error)).recorded_at()
                self.assertEqual(caught.exception.code, "native-clock-unqualified")


if __name__ == "__main__":
    unittest.main()
