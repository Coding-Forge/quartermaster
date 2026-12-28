"""Concrete managed management process; no SQL or authority work at startup."""

import asyncio
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import ipaddress
import math
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from api.managed import (
    Capabilities, CatalogCapability, ManagedHttpDependencies, WebConfiguration,
)
from api.managed_app import FACTORY_ID, ManagedComposition, _assets, create_app, wire_fingerprint
from adapters.managed_authority_native import WitnessProfile
from adapters.managed_native import (
    InstalledNativeQualification, NativeWorkerRegistry, create_worker_status_app,
)
from adapters.sql_profile import GovernmentDatabaseProfile
from authority_foundation.contracts import digest as authority_digest, parse
from authority_foundation.ontology_operations import Binding
from contracts.validate import SCHEMA
from managed_bootstrap import ASSET_DIRECTORY, IMAGE_METADATA_PATH, strict_json
from managed_canonical import ManagedError, canonical, require
from managed_composition import NativeClock, NativeManagedRequests
from managed_contracts import Stamp
from managed_cursor import CursorProtector
from managed_materials import GovernmentSecrets, prepare_native_materials
from managed_packaging import require_packaged_artifacts
from managed_policy import CurrentPolicy
from managed_settings import Settings
from pilot.contracts import PilotError
from pilot.identity import Identity


@dataclass(frozen=True)
class ValidatedTransport:
    profile: str
    host: str
    worker: bool


class ManagedTransport:
    def __init__(self, *, settings, acquisition):
        self.settings, self.acquisition = settings, acquisition
        self.host = urlsplit(settings.public_origin).netloc
        self.peers = tuple(ipaddress.ip_network(c, strict=True)
                           for c in settings.transport.trusted_proxy_cidrs)
        raw = acquisition.materials.read("transport-qualification")
        require(hashlib.sha256(raw).hexdigest() == settings.transport.qualification_sha256,
                "transport-unqualified", 503)
        self.qualification = qualification = strict_json(raw, 65536)
        require(type(qualification) is dict and set(qualification) == {
            "format", "profile", "public_origin", "trusted_proxy_cidrs",
            "qualification_reference", "valid_from", "valid_until"}
            and qualification["format"] == "ontology-managed-transport-qualification-v1"
            and qualification["profile"] == settings.transport.profile
            and qualification["public_origin"] == settings.public_origin
            and qualification["trusted_proxy_cidrs"] == settings.transport.trusted_proxy_cidrs
            and qualification["qualification_reference"] == settings.transport.qualification_reference,
            "transport-unqualified", 503)
        self.accepting = True
        self.check()

    def check(self):
        require(self.accepting, "worker-stopping", 503)
        self.acquisition.check_release()
        now, error = self.acquisition.clock()
        start, end = (datetime.fromisoformat(self.qualification[k].replace("Z", "+00:00"))
                      for k in ("valid_from", "valid_until"))
        require(start.utcoffset() == end.utcoffset() == timedelta(0)
                and start <= now - timedelta(seconds=error)
                and now + timedelta(seconds=error) < end, "transport-unqualified", 503)

    async def inspect(self, request, *, worker=False):
        self.check()
        settings = self.settings
        raw = request.scope.get("headers", [])
        require(len(raw) <= 64 and len({k.lower() for k, _ in raw}) == len(raw)
                and sum(len(k) + len(v) for k, v in raw) <= 32768,
                "transport-denied", 403)
        headers = request.headers
        require(headers.get("host") == self.host and "forwarded" not in headers
                and not any(k.startswith((
                    "x-ms-client-principal", "x-demo-", "x-local-", "x-actor", "x-user",
                    "x-identity", "x-role", "x-tenant", "x-oid", "x-grant"))
                            for k in headers), "transport-denied", 403)
        forwarded = {k for k in headers if k.startswith("x-forwarded-")}
        if settings.transport.profile == "direct-https":
            require(request.scope.get("scheme") == "https" and not forwarded,
                    "transport-denied", 403)
        else:
            peer = request.scope.get("client")
            try:
                address = ipaddress.ip_address(peer[0]) if peer else None
            except ValueError:
                address = None
            require(address is not None and any(address in network for network in self.peers)
                    and forwarded <= {"x-forwarded-proto", "x-forwarded-host", "x-forwarded-for"}
                    and headers.get("x-forwarded-proto") == "https"
                    and headers.get("x-forwarded-host", self.host) == self.host
                    and all("," not in headers[k] and len(headers[k]) <= 256 for k in forwarded),
                    "transport-denied", 403)
        if worker:
            require("origin" not in headers and "cookie" not in headers
                    and not request.scope.get("query_string"), "transport-denied", 403)
        else:
            # Government sign-in returns by browser navigation to this pinned
            # public bridge document. This is NOT cross-origin API admission;
            # MSAL validates the response/state, and no server token is read here.
            auth_return = (
                request.method == "GET" and request.url.path == "/auth/redirect"
                and "origin" not in headers and headers.get("sec-fetch-mode") == "navigate"
                and headers.get("sec-fetch-dest") in ("document", "iframe"))
            require(headers.get("origin", settings.public_origin) == settings.public_origin
                    and (headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")
                         or auth_return),
                    "transport-denied", 403)
        return ValidatedTransport(settings.transport.profile, self.host, worker)

    async def management(self, request):
        # Mounted worker app independently calls worker(), never trusts middleware state.
        await self.inspect(request, worker=request.url.path.startswith("/_ontology-worker/"))

    async def worker(self, request):
        return await self.inspect(request, worker=True)


class ManagedIdentity(Identity):
    """Reuse Government signature/key fetching, not pilot settings/workflow roles."""

    def __init__(self, settings, policy, clock, *, worker=False):
        self.policy, self.clock = policy, clock
        identity_settings = SimpleNamespace(
            tenant_id=settings.tenant_id, api_client_id=settings.api_client_id,
            spa_client_ids=(settings.witness_client_id,) if worker else tuple(settings.spa_client_ids),
            admission=tuple(policy.document.principals),
            subject=policy.principal, certificate_secret_url=settings.certificate_secret_url)
        super().__init__(identity_settings)

    def authenticate(self, authorization):
        import jwt

        self.policy.check()
        caller, admission = super().authenticate(authorization)
        # Signature/audience/tenant/scope/client already verified by the shared
        # helper. Tighten its wall-clock leeway using this process's UTC interval.
        try:
            claims = jwt.decode(caller.assertion, options={"verify_signature": False})
            values = [claims[k] for k in ("nbf", "iat", "exp")]
            now, error = self.clock()
            require(all(type(v) in (int, float) and math.isfinite(v) for v in values)
                    and claims["nbf"] <= now.timestamp() - error
                    and claims["iat"] <= now.timestamp() - error
                    and now.timestamp() + error < claims["exp"], "token-invalid", 401)
        except ManagedError:
            raise
        except Exception:
            raise ManagedError("token-invalid", 401) from None
        self.policy.check()
        return caller, admission


class ManagedRuntime:
    def __init__(self, *, repository_root: Path, acquisition):
        import pyodbc

        require("ODBC Driver 18 for SQL Server" in pyodbc.drivers(),
                "native-driver-unavailable", 503)
        self.root, self.acquisition = repository_root, acquisition
        self.binding = None
        materials = acquisition.materials
        self.settings = settings = Settings.model_validate_json(materials.read("settings"))
        require(settings.generation == materials.generation
                and settings.contract_fingerprint == wire_fingerprint(),
                "managed-composition-incompatible", 503)
        self.policy = CurrentPolicy(
            raw=materials.read("policy"), clock=acquisition.clock,
            release_check=acquisition.check_release)
        require(self.policy.document.generation == settings.generation
                and all(p.tenant_id == settings.tenant_id for p in self.policy.document.principals),
                "managed-policy-invalid", 503)
        expected = materials.json("packaging")
        measured = require_packaged_artifacts(
            repository_root=repository_root, independently_approved_fingerprints=expected)
        self.qualification = qualification = InstalledNativeQualification(
            raw_evidence=materials.read("qualification"),
            approved_evidence_sha256=settings.qualification_sha256,
            installed_native_artifact_sha256=measured.fingerprints["native_transport_fingerprint"],
            clock=acquisition.clock)
        require(qualification.document.transport_use == "hosted-management",
                "native-composition-unqualified", 503)
        binding_doc = materials.json("binding")
        binding = parse(Binding, binding_doc)
        self.binding = binding
        require(authority_digest("ontology-binding", binding) == settings.binding_hash
                and all(getattr(binding, k) == measured.fingerprints[k] for k in expected)
                and binding.worker_origin == settings.public_origin
                and binding.worker_scope == f"api://{settings.api_client_id}/.default"
                and qualification.document.binding_hash == settings.binding_hash,
                "native-composition-unqualified", 503)
        from managed_composition import _check_native_binding
        _check_native_binding(qualification, binding)
        now, error = acquisition.clock()
        require(binding.operating_start <= now - timedelta(seconds=error)
                and now + timedelta(seconds=60 + error) < binding.operating_end
                and datetime.fromisoformat(qualification.document.approved_from)
                <= now - timedelta(seconds=error)
                and now + timedelta(seconds=60 + error)
                < datetime.fromisoformat(qualification.document.approved_until),
                "native-composition-unqualified", 503)
        # Startup checks protected documents, NEVER target health via a SQL call.
        for principal in self.policy.document.principals:
            subject = SimpleNamespace(
                tenant_id=principal.tenant_id, oid=principal.oid,
                admission_fingerprint=self.policy.fingerprint)
            for catalog in principal.catalogs:
                for operation in principal.permitted_operations:
                    binding.admit(subject, operation, {"catalog_id": catalog.catalog_id})
            qualified = [p for p in qualification.document.principals
                         if p.tenant_id == principal.tenant_id and p.oid == principal.oid
                         and p.admission_fingerprint == self.policy.fingerprint]
            require(len(qualified) == 1
                    and set(principal.permitted_operations) <= set(qualified[0].operations),
                    "native-composition-unqualified", 503)
        self.profile = profile = GovernmentDatabaseProfile(
            host=settings.sql_host, database=settings.sql_database,
            authority="https://login.microsoftonline.us",
            scope="https://database.usgovcloudapi.net/.default",
            encrypt=True, trust_server_certificate=False, hostname_validation=True)
        allowlist = frozenset(settings.allowed_sql_targets)
        profile.validate(allowlist)
        require(profile.host == qualification.document.host
                and profile.database == qualification.document.database,
                "native-composition-unqualified", 503)
        self.secrets = secrets = GovernmentSecrets(
            client_id=acquisition.download.bootstrap.managed_identity_client_id,
            settings=settings, clock=acquisition.clock)
        # Required dependencies must be available BEFORE listen, but no SQL/OBO.
        credential = secrets.certificate_credential()
        credential.clear()
        clock = NativeClock(acquisition.clock)
        cursors = CursorProtector(
            keys={settings.cursor.key_id: secrets.cursor_key()},
            active_key=settings.cursor.key_id, now=clock.unix_seconds,
            retention_seconds=qualification.document.read_retention_seconds)
        native_materials = prepare_native_materials(materials)
        self.workers = NativeWorkerRegistry(
            native_fingerprint=measured.fingerprints["native_transport_fingerprint"])
        self.identity = ManagedIdentity(settings, self.policy, acquisition.clock)
        self.native = NativeManagedRequests(
            repository_root=repository_root, independently_approved_fingerprints=expected,
            identity=self.identity, admission=self.policy.admission, profile=profile, allowlist=allowlist,
            qualification=qualification,
            witness_profile=WitnessProfile(
                origin=settings.witness_origin, scope=settings.witness_scope,
                binding_hash=settings.binding_hash,
                allowed_origins=frozenset(settings.allowed_witness_origins)),
            authority_binding=binding_doc, policy=self.policy, cursors=cursors,
            materials=native_materials, workers=self.workers, certificate_materials=secrets)
        self.transport = ManagedTransport(settings=settings, acquisition=acquisition)
        self._capability_caller = ContextVar("managed-request-caller", default=None)
        composition = ManagedComposition(
            factory_id=FACTORY_ID, public_origin=settings.public_origin,
            asset_directory=repository_root / ASSET_DIRECTORY,
            asset_manifest_sha256=settings.asset_manifest_sha256,
            asset_build_id=settings.asset_build_id, contract_fingerprint=settings.contract_fingerprint)
        _assets(composition)
        metadata_path = repository_root / IMAGE_METADATA_PATH
        require(metadata_path.is_file() and not metadata_path.is_symlink()
                and metadata_path.stat().st_size <= 65536,
                "managed-image-incompatible", 503)
        metadata = strict_json(metadata_path.read_bytes(), 65536)
        require(metadata == {
            "format": "ontology-managed-image-v1", "build_id": settings.asset_build_id,
            "contract_fingerprint": settings.contract_fingerprint,
            "asset_manifest_sha256": settings.asset_manifest_sha256,
        }, "managed-image-incompatible", 503)
        dependencies = ManagedHttpDependencies(
            store=None, inspect_transport=self.inspect_transport, authenticate=self.authenticate,
            capabilities=self.capabilities,
            web_configuration=WebConfiguration(
                tenant_id=settings.tenant_id, client_id=settings.web_client_id,
                api_scope=f"api://{settings.api_client_id}/access_as_user",
                authority=f"https://login.microsoftonline.us/{settings.tenant_id}",
                redirect_uri=settings.public_origin + "/auth/redirect"),
            catalog_schema_bytes=canonical(SCHEMA), store_factory=self.native.store_factory)
        worker_app = create_worker_status_app(
            registry=self.workers,
            identity=ManagedIdentity(settings, self.policy, acquisition.clock, worker=True),
            expected_witness_client_id=settings.witness_client_id,
            public_host=self.transport.host, transport_inspector=self.inspect_worker)
        self.app = create_app(composition, dependencies, worker_status_app=worker_app)
        self.stopping = False
        self._tls_fds = {}

    def check(self):
        self.policy.check()
        now, error = self.acquisition.clock()
        require(self.binding.operating_start <= now - timedelta(seconds=error)
                and now + timedelta(seconds=60 + error) < self.binding.operating_end
                and datetime.fromisoformat(self.qualification.document.approved_from)
                <= now - timedelta(seconds=error)
                and now + timedelta(seconds=60 + error)
                < datetime.fromisoformat(self.qualification.document.approved_until),
                "native-composition-unqualified", 503)
        self.secrets.check_cached(self.settings.cursor.secret_url)
        if self._tls_fds:
            self.secrets.check_cached(self.settings.transport.tls_secret_url)

    async def inspect_transport(self, request):
        self.check()
        await self.transport.management(request)

    async def inspect_worker(self, request):
        self.check()
        return await self.transport.worker(request)

    def tls_options(self):
        if self.settings.transport.profile == "appservice-proxy":
            return {}
        import fcntl
        import os
        from cryptography import x509

        credential, certificate, key, parsed = self.secrets.certificate_bundle(
            self.settings.transport.tls_secret_url,
            self.settings.transport.tls_certificate_sha256)
        credential.clear()
        names = parsed.extensions.get_extension_for_class(
            x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
        require(urlsplit(self.settings.public_origin).hostname in names,
                "managed-tls-unqualified", 503)
        options = {}
        try:
            for name, content in (("ssl_certfile", certificate), ("ssl_keyfile", key)):
                raw = content.encode()
                fd = os.memfd_create("managed-tls", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
                self._tls_fds[name] = fd
                offset = 0
                while offset < len(raw):
                    written = os.write(fd, raw[offset:])
                    require(written > 0, "managed-tls-unavailable", 503)
                    offset += written
                os.fchmod(fd, 0o400)
                seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
                fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
                require(fcntl.fcntl(fd, fcntl.F_GET_SEALS) == seals,
                        "managed-tls-unavailable", 503)
                options[name] = "/proc/self/fd/" + str(self._tls_fds[name])
            return options
        except BaseException:
            for fd in self._tls_fds.values():
                os.close(fd)
            self._tls_fds.clear()
            raise

    async def authenticate(self, request):
        subject = await self.native.authenticate(request)
        self._capability_caller.set(request.state.managed_native_caller)
        return subject

    async def capabilities(self, subject):
        principal = self.policy._principal(subject)
        operation = "ontology.read-versions"
        require(operation in principal.permitted_operations and any(c.read for c in principal.catalogs),
                "access-denied", 403)
        store = self.native
        # Capabilities must consult real current authority using this user's OBO.
        # A local permission document alone never asserts current can_edit.
        caller = self._capability_caller.get()
        require(caller is not None and caller.object_id == subject.oid,
                "authentication-required", 401)
        from adapters.managed_authority_native import ExistingWitnessCertificateObo, NativeOperationBackend
        backend = NativeOperationBackend(
            profile=store.arguments["witness_profile"], subject=subject,
            tokens=ExistingWitnessCertificateObo(
                validated_caller=caller, settings=self.identity.settings,
                approved_scope=self.settings.witness_scope, certificate_materials=self.secrets))
        for catalog in principal.catalogs:
            if catalog.read:
                await backend.current(subject, operation, {"catalog_id": catalog.catalog_id})
        # The stamp cannot be invented: actual read-only native StoreState via
        # this subject's qualified certificate OBO supplies it.
        from managed_composition import _native_store
        native_store = _native_store(
            subject=subject, validated_caller=caller, operator=False, **store.arguments)
        tx = await native_store.dependencies().target.open(subject, operation)
        try:
            selection = await tx.read_selection({}, None)
        finally:
            await tx.close()
        self.policy.check()
        for catalog in principal.catalogs:
            if catalog.read:
                await backend.current(subject, operation, {"catalog_id": catalog.catalog_id})
            if catalog.edit and "ontology.save-catalog" in principal.permitted_operations:
                await backend.current(subject, "ontology.save-catalog", {"catalog_id": catalog.catalog_id})
        return Capabilities(
            catalogs=[CatalogCapability(
                catalog_id=c.catalog_id, name=c.name,
                can_edit=c.edit and "ontology.save-catalog" in principal.permitted_operations)
                for c in principal.catalogs if c.read],
            features=["managed-records", "catalog-drafts", "history"], stamp=selection.stamp)

    async def shutdown(self):
        self.stopping = True
        self.transport.accepting = False
        self.workers.stop_accepting()
        deadline = asyncio.get_running_loop().time() + 15
        while not self.workers.drained() and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.1)
        # Never clear/reconstruct registry or assert abort on uncertain closure.
        import os
        for fd in self._tls_fds.values():
            os.close(fd)
        self._tls_fds.clear()
