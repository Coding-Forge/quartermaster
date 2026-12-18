"""Default-off native ODBC transport for managed SQL, never pilot governance.

No import-time native/identity work. Callers explicitly supply a qualified
operation/principal binding and a request-local certificate OBO token source.
Operator tokens have a separate binding; neither path chooses credentials.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
import base64
import hashlib
import struct
import sys
import time
from pathlib import Path
from threading import Lock
from typing import Protocol
from uuid import UUID, uuid4

from adapters.managed_sql import QualifiedSession
from adapters.sql_profile import GovernmentDatabaseProfile
from managed_canonical import ManagedError, require
from managed_contracts import Subject


@dataclass(frozen=True)
class PrincipalBinding:
    reference: str
    delegated_sid: bytes
    database_principal: str
    target_pins: "NativeTargetPins | None" = None


class NativeQualification(Protocol):
    async def require_binding(self, subject: Subject, operation: str,
                              profile: GovernmentDatabaseProfile) -> PrincipalBinding:
        """Independently verify operation/profile/principal mapping, direct-DML
        denial, routines/formats/codec, isolation, custody and current approval.
        No declaration-only 'qualified' flag exists. Protected evidence is
        admitted only against a separately retained expected hash.
        """
        ...


class RequestToken(Protocol):
    async def certificate_obo(self, subject: Subject, scope: str) -> str:
        """Exchange THIS validated caller's assertion with the existing
        certificate-backed Government OBO helper. No workload/CLI fallback.
        """
        ...


class NativeBinding:
    def __init__(self, *, profile, allowlist, qualification: NativeQualification,
                 tokens: RequestToken, reader_factory, compiler_factory, worker_registry=None):
        profile.validate(allowlist)
        self.profile, self.allowlist = profile, allowlist
        self.qualification, self.tokens = qualification, tokens
        # Selection state and disclosure decisions belong to one SQL session.
        # Never share a mutable reader between concurrent callers or outcomes.
        self.reader_factory, self.compiler_factory = reader_factory, compiler_factory
        self.worker_registry = worker_registry

    async def open(self, subject: Subject, operation: str) -> QualifiedSession:
        require(operation != "ontology.import-dataset", "operator-binding-required", 503)
        return await self._open(subject, operation, self.tokens.certificate_obo)

    async def _open(self, subject, operation, acquire):
        self.profile.validate(self.allowlist)
        binding = await self.qualification.require_binding(subject, operation, self.profile)
        require(type(binding) is PrincipalBinding and bool(binding.reference)
                and type(binding.delegated_sid) is bytes and bool(binding.delegated_sid)
                and bool(binding.database_principal), "sql-operation-binding-unqualified", 503)
        reader = self.reader_factory(subject=subject, operation=operation)
        require(type(binding.target_pins) is NativeTargetPins
                and reader.format_hash == binding.target_pins.format_hash
                and (operation not in ("ontology.import-dataset", "ontology.save-catalog",
                                       "ontology.copy-catalog-version")
                     or self.worker_registry is not None),
                "sql-operation-binding-unqualified", 503)
        compiler = self.compiler_factory(reader=reader)
        # This native hosted boundary accepts certificate OBO only. A separately
        # approved operator transport cannot masquerade as this token source.
        token = await acquire(subject, self.profile.scope)
        require(type(token) is str and 0 < len(token) <= 24576, "delegation-denied", 403)
        session = NativeSession(worker_registry=self.worker_registry)
        try:
            await session.connect(self.profile, token, binding, operation=operation)
        finally:
            token = None
        return QualifiedSession(session, reader, compiler, operation, binding.reference)


class NativeOperatorBinding(NativeBinding):
    async def open(self, subject: Subject, operation: str) -> QualifiedSession:
        require(operation == "ontology.import-dataset", "operator-operation-unavailable", 403)
        # Separately supplied approved operator token provider. This is not a
        # fallback selected when a hosted user's certificate delegation fails.
        return await self._open(subject, operation, self.tokens.approved_operator)


class ExistingCertificateObo:
    """Reuse the existing explicit Government certificate/OBO implementation."""

    def __init__(self, *, validated_caller, settings, certificate_materials=None):
        self.caller, self.settings = validated_caller, settings
        self.certificate_materials = certificate_materials

    async def certificate_obo(self, subject: Subject, scope: str) -> str:
        require(scope == "https://database.usgovcloudapi.net/.default"
                and self.caller.object_id == subject.oid
                and self.settings.tenant_id == subject.tenant_id,
                "delegation-denied", 403)

        def acquire():
            service = Path(__file__).resolve().parents[2] / "foundry/service"
            tools = Path(__file__).resolve().parents[2] / "foundry/tools"
            for path in (str(service), str(tools)):
                if path not in sys.path:
                    sys.path.insert(0, path)
            from delegated_identity import exchange_token
            from delegated_probe import vault_certificate_credential

            credential = (self.certificate_materials.certificate_credential()
                          if self.certificate_materials is not None
                          else vault_certificate_credential(self.settings))
            require(type(credential) is dict and "private_key" in credential
                    and "thumbprint" in credential, "certificate-unavailable", 503)
            try:
                return exchange_token(self.caller, self.settings, credential)
            finally:
                credential.clear()
        try:
            async with asyncio.timeout(15):
                return await asyncio.to_thread(acquire)
        except Exception:
            raise ManagedError("delegation-unavailable", 503) from None


class NativeSession:
    def __init__(self, *, worker_registry=None):
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="managed-sql")
        self._connection = None
        self._failed = False
        self._closed = False
        self._lock = Lock()
        self._commit_dispatched = False
        self._binding_reference = None
        self._started = time.monotonic()
        self._futures = set()
        self._registry = worker_registry
        self._mutation = None
        self._closure = None
        self._target_pins = None

    def bind_mutation(self, intent, prepared):
        require(self._registry is not None, "native-worker-binding-unqualified", 503)
        if "initialization" in intent.proposed:
            from managed_canonical import digest
            require(self._target_pins is not None and digest("request", intent.proposed["initialization"])
                    == self._target_pins.initialization_descriptor_hash,
                    "native-initialization-binding-unqualified", 503)
        if self._mutation is None:
            self._registry.register(self, intent, prepared)
            self._mutation = intent.request_uuid
        require(self._mutation == intent.request_uuid, "native-worker-binding-mismatch", 503)

    def _dispose_abandoned(self):
        # Called on the ONE native worker, including a late return after an
        # asyncio timeout. Disposing is never a confirmed-abort assertion.
        with self._lock:
            abandoned = self._failed or self._closed
        if abandoned and self._connection is not None:
            connection, self._connection = self._connection, None
            connection.close()

    async def _run(self, callback, *, cleanup=False):
        with self._lock:
            require(not self._closed and (cleanup or not self._failed),
                    "target-session-unavailable", 503)
        try:
            remaining = 15 if cleanup else min(15, 60 - (time.monotonic() - self._started))
            require(remaining > 0, "target-session-uncertain", 503)
            native = self._executor.submit(callback)
            with self._lock:
                self._futures.add(native)
            async with asyncio.timeout(remaining):
                return await asyncio.shield(asyncio.wrap_future(native))
        except (Exception, asyncio.CancelledError):
            with self._lock:
                self._failed = True
            # Timing out a worker does NOT prove server cancellation or rollback.
            raise ManagedError("target-session-uncertain", 503) from None

    async def connect(self, profile, token, binding, *, operation):
        require(type(binding.target_pins) is NativeTargetPins
                and operation in binding.target_pins.operations,
                "sql-operation-binding-unqualified", 503)
        self._binding_reference = binding.reference
        self._target_pins = binding.target_pins
        def work():
            import pyodbc

            pyodbc.pooling = False
            pyodbc.native_uuid = True
            encoded = token.encode("utf-16-le")
            packed = struct.pack("<I", len(encoded)) + encoded
            self._connection = pyodbc.connect(
                "Driver={ODBC Driver 18 for SQL Server};"
                f"Server=tcp:{profile.host},1433;Database={{{profile.database}}};"
                "Encrypt=yes;TrustServerCertificate=no;"
                f"HostNameInCertificate={profile.host};"
                "ConnectRetryCount=0;Connection Timeout=10;",
                attrs_before={1256: packed}, autocommit=True, timeout=10,
            )
            self._connection.timeout = 15
            cursor = self._connection.cursor()
            try:
                cursor.execute(
                    "SET NOCOUNT ON; SET XACT_ABORT ON; SET LOCK_TIMEOUT 15000; "
                    "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE; BEGIN TRANSACTION;"
                    "DECLARE @r int; EXEC @r=sys.sp_getapplock "
                    "@Resource='ontology-managed:maintenance-schema',@LockMode='Shared',"
                    "@LockOwner='Transaction',@LockTimeout=15000; "
                    "IF @r<0 THROW 51063,'managed-schema-lock-unavailable',1;"
                )
                while cursor.nextset():
                    pass
                cursor.execute("SELECT SUSER_SID() AS principal_sid,USER_NAME() AS principal_name")
                row = cursor.fetchone()
                require(row is not None and bytes(row[0]) == binding.delegated_sid
                        and row[1] == binding.database_principal and cursor.fetchone() is None,
                        "identity-binding-denied", 403)
                pins = binding.target_pins
                from managed_schema import V3_INVENTORY_VALUE
                cursor.execute(
                    "SELECT CASE WHEN DATALENGTH(CONVERT(varchar(max),v.inventory "
                    "COLLATE Latin1_General_100_BIN2_UTF8))<=1048576 THEN v.inventory END "
                    "FROM(SELECT " + V3_INVENTORY_VALUE + " AS inventory)v")
                row = cursor.fetchone()
                require(row is not None and type(row[0]) is str
                        and hashlib.sha256(row[0].encode("utf-8")).hexdigest() == pins.schema_sha256
                        and cursor.fetchone() is None, "target-schema-unqualified", 503)
                cursor.execute(
                    "SELECT p.name,LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),"
                    "CONVERT(varchar(max),m.definition COLLATE Latin1_General_100_BIN2_UTF8))),2)) "
                    "FROM sys.procedures p JOIN sys.sql_modules m ON m.object_id=p.object_id "
                    "WHERE p.schema_id=SCHEMA_ID('ontology_i2') AND p.name IN("
                    "'ManagedSaveDraftCore','ManagedImportDatasetCore',"
                    "'ManagedInitializeImportCore','ManagedAssertV3EmptyCore')")
                found = cursor.fetchmany(5)
                require(len(found) == 4 and {r[0]: r[1] for r in found} == pins.routine_sha256,
                        "target-routines-unqualified", 503)
                # Effective permissions, not configured application roles.
                # This is an additional live denial check, NOT a substitute for
                # independent permission/network/client-closure qualification.
                cursor.execute(
                    "SELECT TOP(1) 1 FROM sys.tables t "
                    "WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND ("
                    "HAS_PERMS_BY_NAME('ontology_i2.'+QUOTENAME(t.name),'OBJECT','INSERT')=1 OR "
                    "HAS_PERMS_BY_NAME('ontology_i2.'+QUOTENAME(t.name),'OBJECT','UPDATE')=1 OR "
                    "HAS_PERMS_BY_NAME('ontology_i2.'+QUOTENAME(t.name),'OBJECT','DELETE')=1 OR "
                    "HAS_PERMS_BY_NAME('ontology_i2.'+QUOTENAME(t.name),'OBJECT','ALTER')=1 OR "
                    "HAS_PERMS_BY_NAME('ontology_i2.'+QUOTENAME(t.name),'OBJECT','CONTROL')=1 OR "
                    "EXISTS(SELECT 1 FROM sys.columns c WHERE c.object_id=t.object_id AND "
                    "HAS_PERMS_BY_NAME('ontology_i2.'+QUOTENAME(t.name),'OBJECT','UPDATE',"
                    "c.name,'COLUMN')=1))")
                require(cursor.fetchone() is None, "target-permissions-unqualified", 503)
                cursor.execute(
                    "SELECT HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CONTROL'),"
                    "HAS_PERMS_BY_NAME('ontology_i2.ManagedInitializeImportCore','OBJECT','EXECUTE'),"
                    "HAS_PERMS_BY_NAME('ontology_i2.ManagedAssertV3EmptyCore','OBJECT','EXECUTE'),"
                    "HAS_PERMS_BY_NAME('ontology_i2.ManagedSaveDraftCore','OBJECT','EXECUTE'),"
                    "HAS_PERMS_BY_NAME('ontology_i2.ManagedImportDatasetCore','OBJECT','EXECUTE')")
                permissions = cursor.fetchone()
                expect_save = int(any(op in pins.operations for op in (
                    "ontology.save-catalog", "ontology.copy-catalog-version")))
                expect_import = int("ontology.import-dataset" in pins.operations)
                require(permissions is not None and tuple(permissions) == (
                    0, 0, 0, expect_save, expect_import) and cursor.fetchone() is None,
                    "target-permissions-unqualified", 503)
                cursor.execute(
                    "SELECT LOWER(CONVERT(char(36),s.store_generation)),s.physical_schema_version,"
                    "s.restore_mode,f.format_hash,"
                    "CASE WHEN DATALENGTH(f.format_bytes)<=1048576 THEN f.format_bytes END "
                    "FROM ontology_i2.StoreState s "
                    "JOIN ontology_i2.FormatRegistry f ON f.format_id=s.format_id WHERE s.singleton=1")
                state = cursor.fetchone()
                if state is None:
                    require(operation == "ontology.import-dataset"
                            and pins.initialization_descriptor_hash is not None,
                            "store-uninitialized", 503)
                else:
                    require(state[0] == pins.store_generation
                            and state[1] == "ontology-managed-records-3" and not state[2]
                            and state[3] == pins.format_hash and type(state[4]) is bytes
                            and hashlib.sha256(state[4]).hexdigest() == pins.format_hash
                            and cursor.fetchone() is None,
                            "target-state-unqualified", 503)
            finally:
                try:
                    cursor.close()
                finally:
                    self._dispose_abandoned()
        try:
            await self._run(work)
        except BaseException:
            # Do not silently lose a failed-open connection. Cleanup uncertainty
            # propagates; no target mutation is dispatched by this constructor.
            await self.rollback_and_close()
            raise

    async def execute(self, sql, parameters, *, max_rows, max_bytes):
        require(type(sql) is str and type(parameters) is tuple
                and type(max_rows) is int and 0 <= max_rows <= 10001
                and type(max_bytes) is int and 0 < max_bytes <= 8388608,
                "target-call-invalid", 503)

        def work():
            cursor = self._connection.cursor()
            try:
                cursor.execute(sql, parameters)
                result, size, sets = [], 0, 0
                while True:
                    if cursor.description is not None:
                        sets += 1
                        require(sets == 1, "target-result-invalid", 503)
                        names = [c[0] for c in cursor.description]
                        require(len(set(names)) == len(names), "target-result-invalid", 503)
                        while True:
                            row = cursor.fetchone()
                            if row is None:
                                break
                            require(len(result) < max_rows, "capacity-exceeded", 503)
                            item = {}
                            for name, value in zip(names, row):
                                if isinstance(value, UUID):
                                    value = str(value)
                                if type(value) is bytearray:
                                    value = bytes(value)
                                require(value is None or type(value) in (str, bytes, int, bool),
                                        "target-physical-type-unsupported", 503)
                                size += (len(value.encode("utf-8")) if type(value) is str
                                         else len(value) if type(value) is bytes else 16)
                                require(size <= max_bytes, "capacity-exceeded", 503)
                                item[name] = value
                            result.append(item)
                    if not cursor.nextset():
                        break
                return result
            finally:
                try:
                    cursor.close()
                finally:
                    self._dispose_abandoned()
        return await self._run(work)

    async def commit(self):
        def work():
            with self._lock:
                require(not self._failed, "target-session-uncertain", 503)
                self._commit_dispatched = True
            cursor = self._connection.cursor()
            try:
                cursor.execute("COMMIT TRANSACTION")
                while cursor.nextset():
                    pass
            finally:
                try:
                    cursor.close()
                finally:
                    self._dispose_abandoned()
        await self._run(work)

    async def rollback_and_close(self):
        if self._closed:
            return

        def work():
            if self._connection is not None:
                try:
                    cursor = self._connection.cursor()
                    try:
                        cursor.execute("IF @@TRANCOUNT>0 ROLLBACK TRANSACTION")
                        while cursor.nextset():
                            pass
                        cursor.execute("SELECT @@TRANCOUNT AS transaction_count,XACT_STATE() AS transaction_state")
                        row = cursor.fetchone()
                        require(row is not None and row[0] == 0 and row[1] == 0
                                and cursor.fetchone() is None, "target-closure-uncertain", 503)
                    finally:
                        cursor.close()
                finally:
                    self._connection.close()
                    self._connection = None
        try:
            await self._run(work, cleanup=True)
            require(not self._failed, "target-closure-uncertain", 503)
            self._closure = {
                "format": "managed-native-worker-closure-v1", "reference": str(uuid4()),
                "binding_reference": self._binding_reference,
                "commit_dispatched": self._commit_dispatched,
                "worker_closed": True, "transaction_count": 0, "transaction_state": 0,
            }
            return self._closure
        finally:
            with self._lock:
                self._closed = True
            self._executor.shutdown(wait=False, cancel_futures=True)


class NativeWorkerRegistry:
    """Process-local termination supervisor; NEVER restart-adopted or replayed."""

    def __init__(self, *, native_fingerprint):
        require(type(native_fingerprint) is str and len(native_fingerprint) == 64,
                "native-worker-binding-unqualified", 503)
        self.fingerprint = native_fingerprint
        self._workers = {}
        self._accepting = True

    def stop_accepting(self):
        self._accepting = False

    def drained(self):
        return all(session._closed and not session._failed
                   and session._connection is None
                   and all(future.done() for future in session._futures)
                   for session, _, _ in self._workers.values())

    def register(self, session, intent, prepared):
        require(self._accepting and intent.request_uuid not in self._workers and len(self._workers) < 32,
                "native-worker-binding-unqualified", 503)
        self._workers[intent.request_uuid] = (session, intent, prepared)

    def termination(self, *, tenant_id, oid, request_uuid, intent_hash, worker_reference):
        entry = self._workers.get(request_uuid)
        require(entry is not None, "worker-termination-unavailable", 503)
        session, intent, prepared = entry
        require(intent.subject.tenant_id == tenant_id and intent.subject.oid == oid
                and prepared.intent_hash == intent_hash, "resource-unavailable", 404)
        with session._lock:
            require(session._closed and not session._failed and session._connection is None
                    and not session._commit_dispatched and session._closure is not None
                    and session._closure["reference"] == worker_reference
                    and all(future.done() for future in session._futures),
                    "worker-termination-unavailable", 503)
            return {
                "format": "managed-native-worker-termination-v1",
                "native_fingerprint": self.fingerprint,
                "tenant_id": tenant_id, "oid": oid, "request_uuid": request_uuid,
                "intent_hash": intent_hash, "binding_reference": prepared.binding_reference,
                "prepared_reference": prepared.reference,
                "closure": dict(session._closure),
                "native_jobs_complete": True, "connection_closed": True,
            }


class OperationBindings:
    """Explicit operator/hosted routing, never credential fallback."""

    def __init__(self, *, hosted: NativeBinding, operator: NativeOperatorBinding):
        self.hosted, self.operator = hosted, operator

    async def open(self, subject, operation):
        binding = self.operator if operation == "ontology.import-dataset" else self.hosted
        return await binding.open(subject, operation)


class WitnessTargetBinding:
    """Fresh, read-only proof session using the ACTUAL witness RPC human OBO."""

    def __init__(self, *, root, profile, allowlist, qualification, reader_factory):
        profile.validate(allowlist)
        self.root, self.profile, self.allowlist = root, profile, allowlist
        self.qualification, self.reader_factory = qualification, reader_factory

    async def open(self, subject, operation, *, witness_human, budget):
        from authority_foundation.transports import Http, Tokens

        require(str(witness_human.tenant_id) == subject.tenant_id
                and str(witness_human.oid) == subject.oid, "identity-binding-denied", 403)
        witness_human.recheck(budget)
        self.profile.validate(self.allowlist)
        binding = await self.qualification.require_binding(subject, operation, self.profile)
        require(type(binding) is PrincipalBinding and bool(binding.reference)
                and type(binding.delegated_sid) is bytes and bool(binding.delegated_sid)
                and bool(binding.database_principal) and type(binding.target_pins) is NativeTargetPins
                and operation in binding.target_pins.operations,
                "sql-operation-binding-unqualified", 503)
        reader = self.reader_factory(subject=subject, operation=operation)
        require(reader.format_hash == binding.target_pins.format_hash,
                "sql-operation-binding-unqualified", 503)
        http = Http(budget)
        try:
            token = await Tokens(self.root, budget, http).token(
                self.root.obo_client, self.root.sql_scope, assertion=witness_human.assertion)
        finally:
            await http.close()
        session = NativeSession()
        try:
            await session.connect(self.profile, token, binding, operation=operation)
        finally:
            token = None
        # This boundary deliberately has no mutation compiler/worker registry.
        return QualifiedSession(
            session, reader, None,
            operation, binding.reference)


from typing import Literal
from managed_contracts import Guid, Hash, Strict
from pydantic import Field
from typing import Annotated


@dataclass(frozen=True)
class NativeTargetPins:
    schema_sha256: str
    routine_sha256: dict[str, str]
    store_generation: str
    format_hash: str
    initialization_descriptor_hash: str | None
    operations: tuple[str, ...]


class QualifiedNativePrincipal(Strict):
    tenant_id: Guid
    oid: Guid
    admission_fingerprint: Hash
    delegated_sid_base64: str
    database_principal: Annotated[str, Field(min_length=1, max_length=256)]
    operations: Annotated[list[str], Field(min_length=1, max_length=9)]
    source_permission_evidence_references: Annotated[list[str], Field(min_length=1, max_length=64)]
    data_policy_reference: str


class NativeQualificationDocument(Strict):
    format: Literal["ontology-native-operation-qualification-v1"]
    transport_use: Literal["hosted-management", "operator-import", "witness-proof"]
    physical_version: Literal["ontology-managed-records-3"]
    binding_hash: Hash
    target_reference: str
    host: str
    database: str
    schema_sha256: Hash
    routine_sha256: dict[str, Hash]
    format_hash: Hash
    store_generation: Guid
    initialization_descriptor_hash: Hash | None
    read_retention_seconds: Annotated[int, Field(ge=0, le=9007199254740991)]
    retention_evidence_reference: str | None
    retention_evidence_sha256: Hash | None
    native_artifact_sha256: Hash
    approved_from: str
    approved_until: str
    permissions_evidence_reference: str
    driver_bounds_evidence_reference: str
    isolation_closure_evidence_reference: str
    principal_mapping_evidence_reference: str
    custody_approval_references: Annotated[list[str], Field(min_length=2, max_length=16)]
    principals: Annotated[list[QualifiedNativePrincipal], Field(min_length=1, max_length=64)]


class InstalledNativeQualification:
    """Consume independently qualified, externally pinned evidence.

    This does NOT perform/claim qualification, generate evidence, grant anything
    or admit a mock role. Live connect additionally reads actual schema/routines,
    actual delegated SID/name and StoreState against these protected pins.
    """

    def __init__(self, *, raw_evidence: bytes, approved_evidence_sha256: str,
                 installed_native_artifact_sha256: str, clock):
        from managed_canonical import canonical

        require(type(raw_evidence) is bytes and 0 < len(raw_evidence) <= 65536
                and hashlib.sha256(raw_evidence).hexdigest() == approved_evidence_sha256,
                "sql-operation-binding-unqualified", 503)
        document = NativeQualificationDocument.model_validate_json(raw_evidence)
        require(canonical(document.model_dump(mode="json"), 65536) == raw_evidence
                and document.native_artifact_sha256 == installed_native_artifact_sha256
                and set(document.routine_sha256) == {
                    "ManagedSaveDraftCore", "ManagedImportDatasetCore",
                    "ManagedInitializeImportCore", "ManagedAssertV3EmptyCore"}
                and all(bool(getattr(document, key)) for key in (
                    "target_reference", "permissions_evidence_reference", "driver_bounds_evidence_reference",
                    "isolation_closure_evidence_reference", "principal_mapping_evidence_reference"))
                and all(document.custody_approval_references),
                "sql-operation-binding-unqualified", 503)
        require((document.read_retention_seconds == 0
                 and document.retention_evidence_reference is None
                 and document.retention_evidence_sha256 is None)
                or (document.read_retention_seconds > 0
                    and bool(document.retention_evidence_reference)
                    and document.retention_evidence_sha256 is not None),
                "read-retention-unqualified", 503)
        self.document, self.clock = document, clock

    async def require_binding(self, subject, operation, profile):
        d = self.document
        now, error = self.clock()
        start, end = datetime.fromisoformat(d.approved_from), datetime.fromisoformat(d.approved_until)
        require(now.utcoffset() == timedelta(0) and start.utcoffset() == timedelta(0)
                and end.utcoffset() == timedelta(0) and type(error) in (float, int)
                and 0 <= error <= 1 and start <= now - timedelta(seconds=error)
                and now + timedelta(seconds=60 + error) < end
                and profile.host == d.host and profile.database == d.database,
                "sql-operation-binding-unqualified", 503)
        found = [p for p in d.principals if p.tenant_id == subject.tenant_id and p.oid == subject.oid
                 and p.admission_fingerprint == subject.admission_fingerprint
                 and operation in p.operations]
        require(len(found) == 1 and bool(found[0].data_policy_reference)
                and all(found[0].source_permission_evidence_references),
                "sql-operation-binding-unqualified", 503)
        principal = found[0]
        sid = base64.b64decode(principal.delegated_sid_base64, validate=True)
        require(0 < len(sid) <= 128 and operation in (
            "ontology.import-dataset", "ontology.save-catalog", "ontology.copy-catalog-version",
            "ontology.read-catalog", "ontology.read-versions", "ontology.read-records",
            "ontology.read-record", "ontology.read-record-history", "ontology.read-catalog-history"),
            "sql-operation-binding-unqualified", 503)
        return PrincipalBinding(
            reference=d.binding_hash, delegated_sid=sid, database_principal=principal.database_principal,
            target_pins=NativeTargetPins(
                schema_sha256=d.schema_sha256, routine_sha256=dict(d.routine_sha256),
                store_generation=d.store_generation, format_hash=d.format_hash,
                initialization_descriptor_hash=d.initialization_descriptor_hash,
                operations=tuple(principal.operations)))


class WorkerClosure(Strict):
    format: Literal["managed-native-worker-closure-v1"]
    reference: Guid
    binding_reference: Hash
    commit_dispatched: bool
    worker_closed: bool
    transaction_count: int
    transaction_state: int


class WorkerTermination(Strict):
    format: Literal["managed-native-worker-termination-v1"]
    native_fingerprint: Hash
    tenant_id: Guid
    oid: Guid
    request_uuid: Guid
    intent_hash: Hash
    binding_reference: Hash
    prepared_reference: str
    closure: WorkerClosure
    native_jobs_complete: bool
    connection_closed: bool


class WorkerQuery(Strict):
    request_uuid: Guid
    intent_hash: Hash
    worker_reference: Guid


def create_worker_status_app(*, registry: NativeWorkerRegistry, identity,
                             expected_witness_client_id: str, public_host: str,
                             transport_inspector=None):
    """Explicit internal composition, no startup work or browser capability.

    Reuses the existing Government JWT verifier. Its protected admission settings
    must admit ONLY the separately approved witness OBO client; this grants no
    target data, workflow role or permission to write.
    """
    from fastapi import FastAPI, Request
    from starlette.responses import JSONResponse
    from managed_canonical import canonical, decode
    from pilot.contracts import PilotError
    from pydantic import ValidationError

    require(tuple(identity.settings.spa_client_ids) == (expected_witness_client_id,),
            "worker-authentication-unqualified", 503)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.post("/v1/termination", response_model=WorkerTermination)
    async def termination(request: Request):
        try:
            async with asyncio.timeout(15):
                headers = request.scope.get("headers", [])
                if transport_inspector is None:
                    require(len({k.lower() for k, _ in headers}) == len(headers)
                            and sum(len(k) + len(v) for k, v in headers) <= 32768
                            and request.url.scheme == "https"
                            and request.headers.get("host") == public_host
                            and not request.url.query, "transport-denied", 403)
                    require(not any(k in request.headers for k in (
                        "origin", "cookie", "forwarded", "x-demo-actor", "x-ms-client-principal"))
                        and not any(k.lower().startswith(("x-forwarded-", "x-actor", "x-user",
                            "x-identity", "x-role", "x-tenant", "x-oid")) for k in request.headers),
                        "transport-denied", 403)
                else:
                    from managed_runtime import ValidatedTransport
                    inspected = await transport_inspector(request)
                    require(type(inspected) is ValidatedTransport and inspected.worker
                            and inspected.host == public_host, "transport-denied", 403)
                require("content-encoding" not in request.headers
                        and request.headers.get("content-type") == "application/json",
                        "media-type-unsupported", 415)
                raw = bytearray()
                async for chunk in request.stream():
                    require(len(raw) + len(chunk) <= 4096, "request-too-large", 413)
                    raw.extend(chunk)
                body = WorkerQuery.model_validate_json(canonical(decode(bytes(raw), 4096)))
                caller, _ = await asyncio.to_thread(
                    identity.authenticate, request.headers.get("authorization", ""))
                value = registry.termination(
                    tenant_id=identity.settings.tenant_id, oid=caller.object_id,
                    request_uuid=body.request_uuid, intent_hash=body.intent_hash,
                    worker_reference=body.worker_reference)
                result = WorkerTermination.model_validate(value).model_dump(mode="json")
                return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except ValidationError:
            return JSONResponse({"code": "worker-request-invalid"}, status_code=422,
                                headers={"Cache-Control": "no-store"})
        except TimeoutError:
            return JSONResponse({"code": "worker-deadline"}, status_code=504,
                                headers={"Cache-Control": "no-store"})
        except (ManagedError, PilotError) as error:
            return JSONResponse({"code": error.code}, status_code=error.status,
                                headers={"Cache-Control": "no-store", **(
                                    {"WWW-Authenticate": "Bearer"} if error.status == 401 else {})})
        except Exception:
            return JSONResponse({"code": "worker-termination-unavailable"}, status_code=503,
                                headers={"Cache-Control": "no-store"})
    return app
