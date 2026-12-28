"""Explicit native composition; nothing imports/activates this at startup.

Management receives only its own delegation certificate, never witness custody.
Witness composition reuses an existing independently qualified AF2 deployment;
it cannot create genesis, install schema, qualify bindings or adopt a generation.
"""

import asyncio
from dataclasses import dataclass
from datetime import timedelta

from adapters.managed_authority_native import (
    ExistingWitnessCertificateObo, NativeOperationBackend, NativeWorkerStatusClient, WitnessProfile,
)
from adapters.managed_native import (
    ExistingCertificateObo, InstalledNativeQualification, NativeBinding, NativeOperatorBinding,
    NativeWorkerRegistry, WitnessTargetBinding,
)
from adapters.managed_outcome import SqlAbortVerifier, SqlOutcomeVerifier
from adapters.managed_reader import SqlManagedReader
from adapters.managed_sql import ManagedSqlTarget
from managed_authority import OntologyAuthority
from managed_canonical import ManagedError, require
from managed_contracts import Subject
from managed_import import ACTUAL_CAPTURE_ADMISSION
from managed_materialization import ManagedMaterializer, SourceCatalogValidation
from managed_packaging import require_packaged_artifacts
from managed_store import ManagedDependencies, ManagedStore


@dataclass(frozen=True)
class NativeClock:
    """One protected bounded-error UTC clock; separate wire/epoch encodings."""

    clock: object

    def checked(self):
        now, error = self.clock()
        require(now.tzinfo is not None and now.utcoffset() == timedelta(0)
                and type(error) in (float, int) and 0 <= error <= 1,
                "native-clock-unqualified", 503)
        return now

    def unix_seconds(self):
        return int(self.checked().timestamp())

    def recorded_at(self):
        return self.checked().isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class NativeMaterials:
    source_materials: tuple
    raw_manifests: dict
    raw_captures: dict
    float64_verifiers: dict
    retained_capture_objects: dict
    capture_admission: object = ACTUAL_CAPTURE_ADMISSION

    def compiler(self, *, reader, recorded_at):
        return ManagedMaterializer(
            source_materials=self.source_materials, raw_manifests=self.raw_manifests,
            raw_captures=self.raw_captures, float64_verifiers=self.float64_verifiers,
            retained_capture_objects=self.retained_capture_objects,
            capture_admission=self.capture_admission, reader=reader, now=recorded_at)


def _check_native_binding(qualification, binding):
    from datetime import datetime

    doc = qualification.document
    require(doc.target_reference == binding.target_reference
            and doc.schema_sha256 == binding.target_schema_fingerprint
            and doc.store_generation == str(binding.store_generation)
            and doc.initialization_descriptor_hash == binding.initialization_descriptor_hash
            and doc.native_artifact_sha256 == binding.native_transport_fingerprint
            and binding.operating_start <= datetime.fromisoformat(doc.approved_from)
            < datetime.fromisoformat(doc.approved_until) <= binding.operating_end,
            "native-composition-unqualified", 503)


def _native_store(*, subject, validated_caller, settings, profile, allowlist, qualification,
                  witness_profile, authority_binding, policy, cursors, materials, workers, operator,
                  certificate_materials=None):
    from authority_foundation.contracts import digest, parse
    from authority_foundation.ontology_operations import Binding

    require(type(qualification) is InstalledNativeQualification
            and qualification.document.binding_hash == witness_profile.binding_hash
            and qualification.document.transport_use == ("operator-import" if operator else "hosted-management")
            and workers.fingerprint == qualification.document.native_artifact_sha256,
            "native-composition-unqualified", 503)
    witness_profile.check()
    binding = parse(Binding, authority_binding)
    require(digest("ontology-binding", binding) == witness_profile.binding_hash,
            "native-composition-unqualified", 503)
    _check_native_binding(qualification, binding)
    clock = NativeClock(qualification.clock)

    def reader_factory(*, subject, operation):
        # Positive continuation requires separately approved retention evidence.
        # Never promise a cursor beyond this qualified operating window.
        from datetime import datetime
        retention = min(qualification.document.read_retention_seconds, max(0, int((
            datetime.fromisoformat(qualification.document.approved_until)
            - clock.checked()).total_seconds())))
        from managed_policy import CurrentPolicy, PolicyReader
        reader_type = PolicyReader if isinstance(policy, CurrentPolicy) else SqlManagedReader
        policy_args = ({"policy": policy, "subject": subject, "operation": operation}
                       if reader_type is PolicyReader else {})
        return reader_type(
            retained_format_hash=qualification.document.format_hash, now=clock.unix_seconds,
            retention_seconds=retention, **policy_args)

    class OperatorTokens(ExistingCertificateObo):
        async def approved_operator(self, actual_subject, scope):
            require(actual_subject == subject, "operator-admission-denied", 403)
            return await self.certificate_obo(actual_subject, scope)

    tokens = (OperatorTokens if operator else ExistingCertificateObo)(
        validated_caller=validated_caller, settings=settings, certificate_materials=certificate_materials)
    target_binding = (NativeOperatorBinding if operator else NativeBinding)(
        profile=profile, allowlist=allowlist, qualification=qualification, tokens=tokens,
        reader_factory=reader_factory,
        compiler_factory=lambda *, reader: materials.compiler(reader=reader, recorded_at=clock.recorded_at),
        worker_registry=workers)
    backend = NativeOperationBackend(
        profile=witness_profile, subject=subject, tokens=ExistingWitnessCertificateObo(
            validated_caller=validated_caller, settings=settings, approved_scope=witness_profile.scope,
            certificate_materials=certificate_materials))
    return ManagedStore(ManagedDependencies(
        target=ManagedSqlTarget(target_binding), authority=OntologyAuthority(backend),
        policy=policy, catalog_validation=SourceCatalogValidation(), cursors=cursors))


class NativeManagedRequests:
    """Request-local native store factory and reusable actual JWT verifier.

    `admission` is independently qualified CURRENT data-policy resolution, not
    pilot editor roles. The existing Identity is reused ONLY for Government JWT
    verification/allowed client and user checks. Its workflow roles are ignored.
    No current shared-object/program rule means admission must deny.
    """

    def __init__(self, *, repository_root, independently_approved_fingerprints,
                 identity, admission, profile, allowlist,
                 qualification: InstalledNativeQualification, witness_profile: WitnessProfile,
                 authority_binding, policy, cursors, materials: NativeMaterials, workers: NativeWorkerRegistry,
                 certificate_materials=None):
        self.identity, self.admission = identity, admission
        measured = require_packaged_artifacts(
            repository_root=repository_root,
            independently_approved_fingerprints=independently_approved_fingerprints)
        require(qualification.document.native_artifact_sha256
                == measured.fingerprints["native_transport_fingerprint"],
                "native-composition-unqualified", 503)
        self.arguments = dict(
            settings=identity.settings, profile=profile, allowlist=allowlist,
            qualification=qualification, witness_profile=witness_profile,
            authority_binding=authority_binding,
            policy=policy, cursors=cursors, materials=materials, workers=workers,
            certificate_materials=certificate_materials)

    async def authenticate(self, request):
        from pilot.contracts import PilotError

        try:
            caller, _ignored_workflow_roles = await asyncio.to_thread(
                self.identity.authenticate, request.headers.get("authorization", ""))
        except PilotError as error:
            raise ManagedError(error.code, error.status) from None
        subject = await self.admission(caller)
        require(type(subject) is Subject and caller.object_id == subject.oid
                and self.identity.settings.tenant_id == subject.tenant_id,
                "access-denied", 403)
        request.state.managed_native_caller = caller
        request.state.managed_native_subject = subject
        return subject

    async def store_factory(self, request, subject):
        require(getattr(request.state, "managed_native_subject", None) == subject
                and getattr(request.state, "managed_native_caller", None) is not None,
                "authentication-required", 401)
        return _native_store(
            subject=subject, validated_caller=request.state.managed_native_caller,
            operator=False, **self.arguments)


def native_operator_store(*, repository_root, independently_approved_fingerprints,
                          subject, validated_operator_caller, operator_settings, profile,
                          allowlist, qualification, witness_profile, policy, cursors,
                          materials, workers, authority_binding):
    """Separate approved human/certificate operator process, import ONLY.

    No HTTP import/init route, CLI-token fallback, reused management caller or
    witness credentials. Explicit operator config/caller is mandatory. Merely
    constructing this store grants nothing; both native and AF2 bindings deny
    absent the separately qualified import/initialization operation.
    """
    measured = require_packaged_artifacts(
        repository_root=repository_root,
        independently_approved_fingerprints=independently_approved_fingerprints)
    require(qualification.document.native_artifact_sha256
            == measured.fingerprints["native_transport_fingerprint"]
            and validated_operator_caller.object_id == subject.oid
            and operator_settings.tenant_id == subject.tenant_id,
            "operator-admission-denied", 403)
    return _native_store(
        subject=subject, validated_caller=validated_operator_caller, settings=operator_settings,
        profile=profile, allowlist=allowlist, qualification=qualification,
        witness_profile=witness_profile, policy=policy, cursors=cursors,
        materials=materials, workers=workers, authority_binding=authority_binding, operator=True)


def native_witness_coordinator(*, repository_root, provider, installation, profile, allowlist,
                               qualification: InstalledNativeQualification,
                               float64_verifiers,
                               capture_admission=ACTUAL_CAPTURE_ADMISSION):
    """Explicit witness-owned native wiring. Does not start/activate Provider.

    The unchanged authority_foundation.api.create_app must explicitly receive
    this returned coordinator AND enabled=True. An existing compatible
    independently retained root/genesis and fresh custody installation remain
    prerequisites; no implicit upgrade from an administrative-only root.
    """
    from authority_foundation.ontology_operations import Coordinator, Runtime

    require_packaged_artifacts(
        repository_root=repository_root,
        independently_approved_fingerprints=installation.installed_fingerprints)
    require(not provider.active and provider.mode == "established" and provider.ontology is None
            and type(qualification) is InstalledNativeQualification
            and qualification.document.transport_use == "witness-proof"
            and qualification.clock is provider.clock
            and qualification.document.binding_hash == installation.active_hash,
            "witness-composition-unqualified", 503)
    binding = installation.checked(provider.root)[installation.active_hash]
    clock = NativeClock(provider.clock)
    _check_native_binding(qualification, binding)
    require(profile.scope == provider.root.sql_scope,
            "witness-composition-unqualified", 503)
    target = WitnessTargetBinding(
        root=provider.root, profile=profile, allowlist=allowlist, qualification=qualification,
        reader_factory=lambda **_context: SqlManagedReader(
            retained_format_hash=qualification.document.format_hash, now=clock.unix_seconds))
    worker = NativeWorkerStatusClient(
        root=provider.root, profile=WitnessProfile(
            origin=binding.worker_origin, scope=binding.worker_scope,
            binding_hash=installation.active_hash, allowed_origins=frozenset((binding.worker_origin,))))
    verifier = SqlOutcomeVerifier(
        binding=target, float64_verifiers=float64_verifiers, capture_admission=capture_admission)
    abort = SqlAbortVerifier(
        binding=target, worker_client=worker, native_fingerprint=binding.native_transport_fingerprint)
    runtime = Runtime(
        root=provider.root, installation=installation, target_verifier=verifier, abort_verifier=abort)
    provider.ontology = runtime
    return Coordinator(provider=provider, runtime=runtime)


def native_operator_worker_app(*, workers, identity, expected_witness_client_id, public_host):
    """Explicit private operator supervisor, not an import/bootstrap HTTP API.

    The qualified operator process must host THIS SAME registry while work is
    alive. No launch, listener, proxy trust, restart adoption or activation here.
    """
    from fastapi import FastAPI
    from adapters.managed_native import create_worker_status_app

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.mount("/_ontology-worker", create_worker_status_app(
        registry=workers, identity=identity, expected_witness_client_id=expected_witness_client_id,
        public_host=public_host))
    return app
