"""Scripted, in-memory I3 lifecycle collaborators shared by the read/HTTP tests."""

import asyncio
from dataclasses import fields, replace
from datetime import datetime, timedelta, timezone
import hashlib
import builtins
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import SecretStr, ValidationError
from adapters.sql_profile import AUTHORITY, SQL_SCOPE, GovernmentDatabaseProfile
from api import authenticated_boundary as b
from api import authenticated_contract as c
from api.authenticated_reads import Candidate, Projection, ReadBatch


TENANT = "10000000-0000-4000-8000-000000000001"
WORKSPACE = "20000000-0000-4000-8000-000000000002"
OID = "30000000-0000-4000-8000-000000000003"
CLIENT = "40000000-0000-4000-8000-000000000004"
GENERATION = "50000000-0000-4000-8000-000000000005"
CORRELATION = "60000000-0000-4000-8000-000000000006"
OTHER = "abcdefab-0000-4000-8000-000000000007"
NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
ASSERTION = "synthetic-assertion-DO-NOT-DISCLOSE"
HASH = hashlib.sha256(b"[]").hexdigest()


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def isolated_io(case):
    """Block outbound operations and storage, not TestClient's in-process ASGI."""
    for name in (
        "socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex",
        "subprocess.run", "subprocess.Popen", "os.system", "sqlite3.connect",
        "urllib.request.urlopen",
    ):
        case.enterContext(patch(name, side_effect=AssertionError(f"Forbidden I3 I/O: {name}")))


class ScriptedManager:
    def __init__(self, harness, name, value):
        self.harness, self.name, self.value = harness, name, value
        self.entered = self.closed = 0

    async def __aenter__(self):
        self.entered += 1
        self.harness.step(self.name+".enter")
        return self.value

    async def __aexit__(self, *exc):
        self.closed += 1
        self.harness.step(self.name+".close")
        return False


class Harness:
    """No production adapters: every collaborator is an explicit scripted fake."""

    def __init__(self):
        self.calls = []
        self.hooks = {}
        self.now = NOW
        self.cancelled = False
        self.registry = SimpleNamespace(
            schema_versions=lambda: ("1.0.0",),
            schema=lambda version: (OTHER, HASH, b"{}"),
            validate_catalog=lambda encoded: False,
            validate_operational_group=lambda encoded: (_ for _ in ()).throw(
                AssertionError("Operational fixture not supplied")),
            source=lambda release_uid, source_uid: (_ for _ in ()).throw(
                AssertionError("Registered source fixture not supplied")),
            record_scope=lambda release_uid, source_uid, record_uid, revision: (_ for _ in ()).throw(
                AssertionError("Registered record scope fixture not supplied")),
        )
        profile = GovernmentDatabaseProfile(
            host="synthetic.high-database.fabric.microsoft.us", database="synthetic_only",
            authority=AUTHORITY, scope=SQL_SCOPE, encrypt=True,
            trust_server_certificate=False, hostname_validation=True,
        )
        self.settings = b.BoundarySettings(
            tenant_id=TENANT, workspace_id=WORKSPACE, authority=AUTHORITY,
            issuer=f"{AUTHORITY}/{TENANT}/v2.0", api_audience="api://synthetic-i3",
            approved_clients=frozenset({CLIENT}), delegated_scope="access_as_user",
            hosts=frozenset({"i3.invalid"}), origins=frozenset({"https://i3.invalid"}),
            profile=profile, profile_allowlist=frozenset({(profile.host, profile.database)}),
            certificate_version="synthetic-version-1", registry=self.registry,
            default_schema_version="1.0.0",
        )
        self.caller = b.VerifiedCaller(
            tenant_id=TENANT, oid=OID, client_id=CLIENT, issuer=self.settings.issuer,
            audience=self.settings.api_audience, delegated_scopes=("access_as_user",),
            delegated=True, expires_at=b.timestamp(NOW+timedelta(minutes=10)),
        )
        self.policy_snapshot = b.PolicySnapshot(
            subject_binding="opaque-subject", epoch="epoch-1", tenant_id=TENANT,
            workspace_id=WORKSPACE,
        )
        self.authority_snapshot = b.AuthoritySnapshot(
            store_generation=GENERATION, watermark=25, fence_revision=3,
            status_fingerprint=HASH, clear=True,
        )
        self.stamp = c.Stamp(store_generation=GENERATION, recorded_checkpoint=25)
        self.lease = b.DelegationLease(
            tenant_id=TENANT, oid=OID, subject_binding="opaque-subject",
            profile_fingerprint=self.settings.profile_fingerprint,
            certificate_version=self.settings.certificate_version, scope=SQL_SCOPE,
            expires_at=b.timestamp(NOW+timedelta(minutes=5)),
        )
        self.status = b.CurrentStatus(stamp=self.stamp, fingerprint=HASH, authority_revision=3,
                                      objects=())
        self.historical_status = None
        self.descriptors = {
            "root": self.descriptor("root"),
            "capabilities": self.descriptor("capabilities", kind="operation"),
        }
        self.batch = ReadBatch((Candidate("capabilities", ("capabilities",)),), True, "complete", ())
        self.payloads = {"capabilities": Projection(wire({
            "contract": "ontology-v1-proposed", "mode": "authenticated-synthetic-proposal",
            "stamp": self.stamp.model_dump(), "correlation_id": CORRELATION,
            "catalog_schema_versions": ["1.0.0"], "registered_tools": [],
        }))}
        self.denied = set()
        self.actor_allowed = True
        self.recheck_allowed = True
        self.snapshot_recheck = True
        self.audit_ack = True
        self.cursor_state = None
        self.issued_states = []
        self.candidate_requests = []
        self.projected = []
        self.admission_requests = []
        self.obo_managers = []
        self.read_managers = []
        self.snapshot = SimpleNamespace(
            stamp=self.stamp, current_status=self.status, root=self.root,
            describe=self.describe, candidates=self.candidates, project=self.project,
            recheck=self.check_snapshot, status_at=self.status_at,
        )
        self.dependencies = b.BoundaryDependencies(
            settings=self.settings, permit=b.MockOnlyPermit(mode="in-memory-mock-contracts-only"),
            verifier=SimpleNamespace(verify=self.verify),
            policy=SimpleNamespace(load=self.load, admit=self.admit, recheck=self.recheck),
            obo=SimpleNamespace(acquire=self.acquire),
            authority=SimpleNamespace(check=self.check_authority),
            reader=SimpleNamespace(open=self.open),
            audit=SimpleNamespace(attempt=self.attempt, complete=self.complete),
            cursors=SimpleNamespace(issue=self.issue, resolve=self.resolve),
            clock=SimpleNamespace(now=lambda: self.now),
            cancellation=SimpleNamespace(cancelled=lambda: self.cancelled),
            correlation_ids=lambda: str(uuid4()),
            diagnostics=SimpleNamespace(record=self.diagnostic),
        )
        self.diagnostics = []

    def step(self, name):
        self.calls.append(name)
        hook = self.hooks.get(name)
        if isinstance(hook, BaseException):
            raise hook
        if hook is not None:
            hook()

    def descriptor(self, ref, **changes):
        return b.TargetDescriptor(**{
            "target_ref": ref, "tenant_id": self.settings.tenant_id,
            "workspace_id": self.settings.workspace_id,
            "kind": "catalog", "catalog_id": None, "use_case_id": None, "source_id": None,
            "release_uid": None, "record_uid": None, "contract_hash": None,
            "resource_uid": None, "catalog_version": None, "record_revision": None, "segment_no": None,
            "requires_history": False, "required_programs": (), "linked_targets": (),
            **changes,
        })

    def intent(self, operation=c.Operation.CAPABILITIES, **changes):
        return c.ReadIntent(operation=operation, canonical_route="/ontology/v1/"+operation.value,
                            query=c.Query(), **changes)

    def context(self):
        return b.RequestContext(self.dependencies, CORRELATION, NOW, NOW+timedelta(seconds=60))

    async def execute(self, intent=None):
        return await b.execute_read(self.context(), SecretStr(ASSERTION), intent or self.intent())

    async def verify(self, assertion, settings, now, deadline):
        self.step("verify")
        assert isinstance(assertion, SecretStr)
        assert assertion.get_secret_value() == ASSERTION
        assert settings is self.settings
        return self.caller

    async def load(self, caller, workspace):
        self.step("policy.load")
        assert caller is self.caller and workspace == self.settings.workspace_id
        return self.policy_snapshot

    async def admit(self, snapshot, intent, target):
        self.step("admit:"+target.target_ref)
        self.admission_requests.append(target)
        disclose = target.target_ref not in self.denied
        return b.ProjectionDecision(
            disclose=disclose, disclose_actor=self.actor_allowed,
            actions=("read", "history") if disclose and target.kind in {"catalog", "use-case"} else ())

    async def recheck(self, caller, snapshot, targets):
        self.step("policy.recheck")
        return self.recheck_allowed

    async def check_authority(self, caller, epoch, expected_generation):
        self.step("authority")
        return self.authority_snapshot

    async def attempt(self, correlation, subject, operation, status):
        self.step("audit.attempt")
        assert str(UUID(correlation)) == correlation
        assert subject == "opaque-subject" and status == "attempt"
        return "audit-handle"

    async def complete(self, handle, digest, stamp, epoch, result):
        self.step("audit."+result)
        assert handle == "audit-handle" and epoch == "epoch-1"
        if result == "success":
            assert isinstance(digest, str) and len(digest) == 64
            assert stamp is not None
        else:
            assert digest is None and stamp is None
        return self.audit_ack

    def acquire(self, caller, assertion, policy, profile, certificate, deadline):
        self.step("obo.acquire")
        assert caller is self.caller and assertion.get_secret_value() == ASSERTION
        assert profile is self.settings.profile and certificate == self.settings.certificate_version
        manager = ScriptedManager(self, "obo", self.lease)
        self.obo_managers.append(manager)
        return manager

    def open(self, permit, subject, policy, authority, lease, intent, deadline):
        self.step("reader.open")
        assert permit is self.dependencies.permit and lease is self.lease
        assert b.instant(deadline) <= self.now+timedelta(seconds=15)
        manager = ScriptedManager(self, "reader", self.snapshot)
        self.read_managers.append(manager)
        return manager

    async def root(self, intent):
        self.step("root")
        descriptor = self.descriptors["root"]
        changes = {}
        for field, value in (
            ("catalog_id", intent.resource_id if intent.operation in {
                c.Operation.CATALOG, c.Operation.VERSIONS, c.Operation.CATALOG_HISTORY} else None),
            ("use_case_id", intent.resource_id if intent.operation in {
                c.Operation.ASSIGNMENT, c.Operation.ASSIGNMENT_HISTORY,
                c.Operation.BINDING, c.Operation.BINDING_HISTORY} else None),
            ("catalog_version", intent.version), ("source_id", intent.source_id),
            ("record_uid", intent.record_uid),
        ):
            if value is not None and getattr(descriptor, field) is None:
                changes[field] = value
        if intent.operation in c.HISTORY or intent.query.checkpoint is not None:
            changes["requires_history"] = True
        return descriptor.model_copy(update=changes)

    def set_status(self, objects, *, historical=None):
        digest = hashlib.sha256(wire([obj.model_dump(mode="json") for obj in objects])).hexdigest()
        self.status = b.CurrentStatus(
            stamp=self.stamp, fingerprint=digest, authority_revision=3, objects=tuple(objects))
        self.snapshot.current_status = self.status
        self.authority_snapshot = self.authority_snapshot.model_copy(update={"status_fingerprint": digest})
        self.historical_status = tuple(historical) if historical is not None else None

    async def status_at(self, stamp):
        self.step("status_at")
        if stamp != self.stamp and self.historical_status is not None:
            return self.historical_status
        return self.status.objects

    async def describe(self, ref):
        self.step("describe:"+ref)
        return self.descriptors[ref]

    async def candidates(self, intent, stamp, after, budget):
        self.step("candidates")
        self.candidate_requests.append((intent, stamp, after, budget))
        return self.batch

    async def project(self, candidate, stamp):
        self.step("project:"+candidate.target_ref)
        self.projected.append(candidate.target_ref)
        return self.payloads[candidate.target_ref]

    async def check_snapshot(self, captured):
        self.step("snapshot.recheck")
        assert captured == self.status
        return self.snapshot_recheck

    async def issue(self, state):
        self.step("cursor.issue")
        self.issued_states.append(state)
        return "opaque-synthetic-cursor"

    async def resolve(self, cursor, subject, tenant, workspace, route, now):
        self.step("cursor.resolve")
        assert isinstance(cursor, SecretStr)
        assert (subject, tenant, workspace) == ("opaque-subject", TENANT, WORKSPACE)
        return self.cursor_state

    def diagnostic(self, *args):
        self.diagnostics.append(args)


class AuthenticatedBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        isolated_io(self)
        self.h = Harness()

    async def assert_failure(self, h, code, intent=None):
        with self.assertRaises(c.BoundaryFailure) as raised:
            await h.execute(intent)
        self.assertEqual(raised.exception.code, code)
        self.assertNotIn(ASSERTION, str(raised.exception))

    def assert_closed(self, h):
        for manager in h.obo_managers+h.read_managers:
            if manager.entered:
                self.assertEqual(manager.closed, 1, h.calls)

    async def test_success_orders_identity_admission_authority_audit_obo_read_and_final_checks(self):
        data = await self.h.execute()
        self.assertEqual(json.loads(data)["registered_tools"], [])
        self.assertEqual(self.h.calls[:10], [
            "verify", "policy.load", "admit:operation", "authority", "audit.attempt",
            "obo.acquire", "obo.enter", "reader.open", "reader.enter", "root",
        ])
        calls = self.h.calls
        self.assertLess(calls.index("admit:capabilities"), calls.index("project:capabilities"))
        self.assertLess(calls.index("snapshot.recheck"), calls.index("audit.success"))
        self.assertLess(calls.index("audit.success"), calls.index("reader.close"))
        self.assertLess(calls.index("reader.close"), calls.index("obo.close"))
        self.assertEqual(calls[-2:], ["policy.recheck", "authority"])
        self.assert_closed(self.h)
        self.assertEqual(len(self.h.read_managers), 1)

    async def test_rejected_verifier_never_calls_policy_obo_or_reader(self):
        for code in ("authentication-required", "reauthentication-required"):
            h = Harness()
            h.hooks["verify"] = c.BoundaryFailure(code)
            await self.assert_failure(h, code)
            self.assertEqual(h.calls, ["verify"])

    async def test_wrong_tenant_issuer_audience_client_scope_and_expiry_stop_before_policy(self):
        for changes in (
            {"tenant_id": OTHER}, {"issuer": "https://login.microsoftonline.com/invalid"},
            {"audience": "wrong"}, {"client_id": OTHER}, {"delegated_scopes": ("other",)},
            {"delegated_scopes": ("access_as_user", "access_as_user")},
            {"expires_at": b.timestamp(NOW)},
        ):
            with self.subTest(changes=changes):
                h = Harness()
                h.caller = h.caller.model_copy(update=changes)
                await self.assert_failure(h, "reauthentication-required" if "expires_at" in changes
                                          else "authentication-required")
                self.assertEqual(h.calls, ["verify"])

    def test_app_only_missing_oid_and_mutable_or_extra_identity_are_not_valid_callers(self):
        value = self.h.caller.model_dump()
        for changes in ({"delegated": False}, {"oid": None}, {"oid": ""}, {"roles": ["owner"]}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                b.VerifiedCaller.model_validate({**value, **changes})
        del value["oid"]
        with self.assertRaises(ValidationError):
            b.VerifiedCaller.model_validate(value)

    async def test_operation_denial_and_wrong_policy_context_never_obtain_delegation(self):
        h = self.h
        h.denied.add("operation")
        await self.assert_failure(h, "scope-denied")
        self.assertEqual(h.calls, ["verify", "policy.load", "admit:operation"])
        for changes in ({"tenant_id": OTHER}, {"workspace_id": OTHER}):
            h = Harness()
            h.policy_snapshot = h.policy_snapshot.model_copy(update=changes)
            await self.assert_failure(h, "scope-denied")
            self.assertEqual(h.calls, ["verify", "policy.load"])

    async def test_authority_audit_and_obo_failures_stop_at_each_required_gate(self):
        cases = (
            ("authority", "authority-fenced", "audit.attempt"),
            ("audit.attempt", "audit-unavailable", "obo.acquire"),
            ("obo.enter", "delegation-denied", "reader.open"),
            ("obo.enter", "reauthentication-required", "reader.open"),
            ("obo.enter", "delegation-unavailable", "reader.open"),
        )
        for stage, code, forbidden in cases:
            with self.subTest(stage=stage, code=code):
                h = Harness()
                h.hooks[stage] = c.BoundaryFailure(code)
                await self.assert_failure(h, code)
                self.assertNotIn(forbidden, h.calls)
                self.assertEqual(len(h.read_managers), 0)

    async def test_wrong_or_expired_lease_is_closed_without_opening_reader(self):
        for change in (
            {"tenant_id": OTHER}, {"oid": OTHER}, {"subject_binding": "foreign"},
            {"profile_fingerprint": "b"*64}, {"certificate_version": "wrong-version"},
            {"expires_at": b.timestamp(NOW)},
            {"expires_at": b.timestamp(NOW+timedelta(hours=1))},
        ):
            with self.subTest(change=change):
                h = Harness()
                h.lease = h.lease.model_copy(update=change)
                await self.assert_failure(h, "reauthentication-required" if
                                          change.get("expires_at") == b.timestamp(NOW)
                                          else "delegation-denied")
                self.assertNotIn("reader.open", h.calls)
                self.assert_closed(h)

    async def test_audit_completion_denial_discards_buffer_and_closes_once(self):
        self.h.audit_ack = False
        await self.assert_failure(self.h, "audit-unavailable")
        self.assertIn("project:capabilities", self.h.calls)
        self.assert_closed(self.h)

    async def test_revocation_generation_pin_and_fence_changes_at_final_delivery(self):
        for stage in ("project:capabilities", "audit.success", "reader.close", "obo.close"):
            for change, code in (("policy", "scope-denied"), ("authority", "authority-fenced")):
                with self.subTest(stage=stage, change=change):
                    h = Harness()
                    if change == "policy":
                        h.hooks[stage] = lambda h=h: setattr(h, "recheck_allowed", False)
                    else:
                        h.hooks[stage] = lambda h=h: setattr(
                            h, "authority_snapshot",
                            h.authority_snapshot.model_copy(update={"store_generation": OTHER}))
                    await self.assert_failure(h, code)
                    self.assert_closed(h)
                    self.assertEqual(h.calls.count("reader.open"), 1)
        h = Harness()
        h.hooks["audit.success"] = lambda: setattr(h, "snapshot_recheck", False)
        await self.assert_failure(h, "pin-conflict")
        self.assert_closed(h)

    async def test_same_generation_authority_revision_watermark_or_status_drift_also_denies(self):
        for update in ({"fence_revision": 4}, {"watermark": 26}, {"status_fingerprint": "b"*64}):
            for stage in ("audit.success", "reader.close", "obo.close"):
                h = Harness()
                h.hooks[stage] = lambda h=h, update=update: setattr(
                    h, "authority_snapshot", h.authority_snapshot.model_copy(update=update))
                with self.subTest(stage=stage, update=update):
                    await self.assert_failure(h, "authority-fenced")
                    self.assert_closed(h)

    async def test_missing_authority_or_independent_watermark_cannot_initialize(self):
        self.h.authority_snapshot = None
        await self.assert_failure(self.h, "authority-fenced")
        self.assertNotIn("audit.attempt", self.h.calls)
        value = Harness().authority_snapshot.model_dump()
        del value["watermark"]
        with self.assertRaises(ValidationError):
            b.AuthoritySnapshot.model_validate(value)

    async def test_no_cloud_credential_sql_or_fixture_fallback_import_during_execution(self):
        original = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name.split(".")[0] in {"azure", "msal", "pyodbc", "pymssql", "sql_repository",
                                      "publication", "planning_sdk"} or name == "adapters.delegated_sql":
                raise AssertionError("Forbidden I3 runtime dependency: "+name)
            return original(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=guarded):
            await self.h.execute()
            self.h.hooks["obo.enter"] = c.BoundaryFailure("delegation-unavailable")
            await self.assert_failure(self.h, "delegation-unavailable")
        self.assertEqual(self.h.calls.count("reader.open"), 1)

    async def test_deadline_lease_expiry_and_cancellation_during_read_audit_or_cleanup(self):
        for stage in ("project:capabilities", "audit.success", "reader.close", "obo.close"):
            for cause in ("cancel", "deadline", "expiry"):
                with self.subTest(stage=stage, cause=cause):
                    h = Harness()
                    if cause == "cancel":
                        h.hooks[stage] = lambda h=h: setattr(h, "cancelled", True)
                    elif cause == "deadline":
                        h.hooks[stage] = lambda h=h: setattr(h, "now", NOW+timedelta(seconds=60))
                    else:
                        h.lease = h.lease.model_copy(update={
                            "expires_at": b.timestamp(NOW+timedelta(seconds=10))})
                        h.hooks[stage] = lambda h=h: setattr(h, "now", NOW+timedelta(seconds=10))
                    await self.assert_failure(h, "reauthentication-required" if cause == "expiry"
                                              else "deadline-exceeded")
                    self.assert_closed(h)

    async def test_read_budget_is_15_seconds_even_with_total_time_remaining(self):
        self.h.hooks["project:capabilities"] = lambda: setattr(
            self.h, "now", NOW+timedelta(seconds=15))
        await self.assert_failure(self.h, "deadline-exceeded")
        self.assert_closed(self.h)

    async def test_task_cancellation_propagates_and_closes_all_acquired_resources(self):
        for stage in ("project:capabilities", "audit.success"):
            h = Harness()
            h.hooks[stage] = asyncio.CancelledError()
            with self.subTest(stage=stage), self.assertRaises(asyncio.CancelledError):
                await h.execute()
            self.assert_closed(h)
            self.assertIn("audit.failed", h.calls)

    async def test_cleanup_failure_cannot_deliver_buffer_or_retry(self):
        for stage in ("reader.close", "obo.close"):
            h = Harness()
            h.hooks[stage] = RuntimeError("sensitive cleanup exception")
            with self.subTest(stage=stage), self.assertRaises(RuntimeError):
                await h.execute()
            self.assert_closed(h)
            self.assertEqual(h.calls.count("reader.open"), 1)

    def test_every_required_dependency_missing_fails_closed_and_settings_are_protected(self):
        for member in fields(b.BoundaryDependencies):
            with self.subTest(member=member.name), self.assertRaises(c.BoundaryFailure):
                replace(self.h.dependencies, **{member.name: None})
        for changes in (
            {"authority": "https://login.microsoftonline.com"},
            {"profile_allowlist": frozenset({("other", "other")})},
            {"read_seconds": 16}, {"total_seconds": 61}, {"cursor_seconds": 301},
            {"delegated_scope": "wrong"}, {"origins": frozenset({"http://i3.invalid"})},
        ):
            with self.subTest(changes=changes), self.assertRaises(Exception):
                replace(self.h.settings, **changes)

    def test_sensitive_internal_records_have_no_secret_repr(self):
        for value in (self.h.caller, self.h.lease, self.h.settings, self.h.dependencies,
                      self.h.context(), SecretStr(ASSERTION)):
            rendered = repr(value)
            for secret in (ASSERTION, OID, TENANT, self.h.settings.profile.host,
                           self.h.settings.profile.database, self.h.settings.certificate_version):
                self.assertNotIn(secret, rendered)
