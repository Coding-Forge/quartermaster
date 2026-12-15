"""Protected deployment inputs, retained public keys and fail-closed startup."""

import hashlib
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Literal
from urllib.parse import urlsplit
from uuid import UUID

from .contracts import Failure, Policy, canonical, digest, require, unb64


def exact_https(value, suffix, *, path=False):
    uri = urlsplit(value)
    require(uri.scheme == "https" and uri.hostname is not None
            and uri.hostname.endswith("." + suffix) and uri.port in (None, 443)
            and not uri.username and not uri.password and not uri.query and not uri.fragment
            and (path or uri.path in ("", "/")), 422, "invalid-protected-configuration")
    return value.rstrip("/")


@dataclass(frozen=True)
class PublicKey:
    reference: str
    pem: bytes = field(repr=False)
    sha256: str

    def load(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

        require(hashlib.sha256(self.pem).hexdigest() == self.sha256,
                503, "root-custody-unavailable")
        key = serialization.load_pem_public_key(self.pem)
        require(isinstance(key, RSAPublicKey) and key.key_size == 3072,
                503, "root-custody-unavailable")
        return key

    def verify(self, signature, data):
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        try:
            self.load().verify(unb64(signature), data,
                               padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
                               hashes.SHA256())
        except InvalidSignature:
            raise Failure(403, "approval-denied") from None


@dataclass(frozen=True)
class CertificateClient:
    tenant_id: UUID
    client_id: UUID
    certificate_pem: bytes = field(repr=False)
    private_key_pem: bytes = field(repr=False)
    certificate_sha256: str

    def check(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

        cert = x509.load_pem_x509_certificate(self.certificate_pem)
        key = serialization.load_pem_private_key(self.private_key_pem, password=None)
        require(isinstance(key, RSAPrivateKey) and key.key_size >= 3072
                and key.public_key().public_numbers() == cert.public_key().public_numbers()
                and hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()
                == self.certificate_sha256, 503, "credential-unavailable")
        return cert, key


@dataclass(frozen=True)
class Root:
    """All manifest fields are independently retained, never request-selected."""

    manifest: dict = field(repr=False)
    manifest_hash: str
    epoch: UUID
    tenant_id: UUID
    target_root_hash: str
    journal_host: str
    journal_database: str = field(repr=False)
    ledger_account: str
    ledger_container: str
    head_account: str
    head_container: str
    head_name: str
    signing_key: PublicKey
    signing_key_uri: str
    approval_keys: dict[str, PublicKey]
    initial_policy: Policy = field(repr=False)
    start: datetime
    end: datetime
    retention_approval_ref: str
    retained_genesis_checkpoint_hash: str | None
    api_host: str
    api_audience: str
    approved_clients: frozenset[str]
    delegated_scope: str
    preliminary_operator_oids: frozenset[UUID]
    human_signing_keys: dict[str, bytes] = field(repr=False)
    obo_client: CertificateClient = field(repr=False)
    witness_client: CertificateClient = field(repr=False)
    sql_scope: str = "https://database.usgovcloudapi.net/.default"
    # Storage uses this shared resource audience in sovereign clouds too;
    # token authority and all data-plane network endpoints remain Government.
    storage_scope: str = "https://storage.azure.com/.default"
    vault_scope: str = "https://vault.usgovcloudapi.net/.default"

    @property
    def namespace(self):
        return str(self.epoch) + "/"

    def check(self):
        from pydantic import TypeAdapter
        from .contracts import Hash, Id

        require(digest("root", self.manifest) == self.manifest_hash,
                503, "root-custody-unavailable")
        for value in (self.manifest_hash, self.target_root_hash,
                      self.obo_client.certificate_sha256, self.witness_client.certificate_sha256):
            TypeAdapter(Hash).validate_python(value)
        if self.retained_genesis_checkpoint_hash is not None:
            TypeAdapter(Hash).validate_python(self.retained_genesis_checkpoint_hash)
        for value in (self.retention_approval_ref, self.signing_key.reference,
                      *(key.reference for key in self.approval_keys.values())):
            TypeAdapter(Id).validate_python(value)
        key_identities = set()
        for key in (self.signing_key, *self.approval_keys.values()):
            public = key.load().public_numbers()
            key_identities.add((public.n, public.e))
        for client in (self.obo_client, self.witness_client):
            _, private_key = client.check()
            public = private_key.public_key().public_numbers()
            key_identities.add((public.n, public.e))
        require(re.fullmatch(r"[a-z0-9-]+\.high-database\.fabric\.microsoft\.us", self.journal_host)
                and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.journal_database),
                422, "invalid-protected-configuration")
        account_origins = set()
        for account in (self.ledger_account, self.head_account):
            uri = urlsplit(exact_https(account, "blob.core.usgovcloudapi.net"))
            account_origins.add((uri.scheme, uri.hostname, uri.port or 443))
        require(len(account_origins) == 2, 422, "role-exclusion")
        for name in (self.ledger_container, self.head_container):
            require(re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", name),
                    422, "invalid-protected-configuration")
        require(re.fullmatch(r"[a-zA-Z0-9._/-]{1,128}", self.head_name) and ".." not in self.head_name,
                422, "invalid-protected-configuration")
        host_labels = self.api_host.split(".")
        require(3 <= len(self.api_host) <= 253 and len(host_labels) >= 2
                and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                        and not label.startswith("xn--") for label in host_labels)
                and re.match(r"[a-z]", host_labels[-1]),
                422, "invalid-protected-configuration")
        require(bool(self.api_audience) and bool(self.delegated_scope)
                and 1 <= len(self.approved_clients) <= 8 and bool(self.human_signing_keys),
                422, "invalid-protected-configuration")
        key_uri = urlsplit(exact_https(self.signing_key_uri, "vault.usgovcloudapi.net", path=True))
        require(re.fullmatch(r"/keys/[A-Za-z0-9-]+/[A-Za-z0-9-]+", key_uri.path),
                422, "invalid-protected-configuration")
        require(self.obo_client.client_id != self.witness_client.client_id
                and self.obo_client.certificate_sha256 != self.witness_client.certificate_sha256
                and self.obo_client.tenant_id == self.witness_client.tenant_id == self.tenant_id,
                422, "role-exclusion")
        require(self.start.tzinfo == timezone.utc and self.end.tzinfo == timezone.utc
                and self.start < self.end, 422, "invalid-protected-configuration")
        require(self.initial_policy.version == 1
                and self.initial_policy.prospective_target_root_hash == self.target_root_hash
                and all(s.tenant_id == self.tenant_id for s in self.initial_policy.subjects),
                422, "invalid-protected-configuration")
        require(1 <= len(self.preliminary_operator_oids) <= 16
                and all(s.oid in self.preliminary_operator_oids
                        for s in self.initial_policy.subjects if s.roles == ["journal-operator"]),
                422, "invalid-protected-configuration")
        require(set(self.approval_keys) == {"security-approver", "records-approver"},
                422, "invalid-protected-configuration")
        require(len(key_identities) == 5, 422, "role-exclusion")
        # Pins are compared exhaustively: a signed unrelated manifest cannot bless config.
        pins = {
            "provider_epoch": str(self.epoch), "tenant_id": str(self.tenant_id),
            "prospective_target_root_hash": self.target_root_hash,
            "journal_host": self.journal_host, "journal_database": self.journal_database,
            "ledger_account": self.ledger_account, "ledger_container": self.ledger_container,
            "head_account": self.head_account, "head_container": self.head_container,
            "head_name": self.head_name, "signing_key_version_ref": self.signing_key.reference,
            "signing_key_uri": self.signing_key_uri,
            "signing_public_key_sha256": self.signing_key.sha256,
            "approval_keys": {r: {"reference": k.reference, "sha256": k.sha256}
                              for r, k in self.approval_keys.items()},
            "initial_policy": self.initial_policy.model_dump(mode="json"),
            "approved_operating_start": self.start.isoformat().replace("+00:00", "Z"),
            "approved_operating_end": self.end.isoformat().replace("+00:00", "Z"),
            "retention_approval_ref": self.retention_approval_ref,
            "physical_id": "authority-foundation-1", "format": "authority-foundation-json-1",
            "api_host": self.api_host, "api_audience": self.api_audience,
            "approved_clients": sorted(self.approved_clients), "delegated_scope": self.delegated_scope,
            "preliminary_operator_oids": sorted(str(oid) for oid in self.preliminary_operator_oids),
            "obo_client_id": str(self.obo_client.client_id),
            "obo_certificate_sha256": self.obo_client.certificate_sha256,
            "witness_client_id": str(self.witness_client.client_id),
            "witness_certificate_sha256": self.witness_client.certificate_sha256,
            "human_signing_keys": {kid: hashlib.sha256(pem).hexdigest()
                                   for kid, pem in self.human_signing_keys.items()},
            "sql_scope": self.sql_scope, "storage_scope": self.storage_scope,
            "vault_scope": self.vault_scope, "ontology_operations_enabled": False,
        }
        require(all(self.manifest.get(k) == v for k, v in pins.items())
                and bool(self.manifest.get("retained_build"))
                and bool(self.manifest.get("custody_approval_ref")),
                503, "root-custody-unavailable")
        require(self.sql_scope == "https://database.usgovcloudapi.net/.default"
                and self.storage_scope == "https://storage.azure.com/.default"
                and self.vault_scope == "https://vault.usgovcloudapi.net/.default",
                422, "invalid-protected-configuration")


@dataclass
class StartupGate:
    """Persistent, exclusive launch latch. Never delete on shutdown or failure.

    Deployment custody supplies a stable, exclusive path and independently checks
    single-instance/no-failover controls before authorizing a launch. A restart
    cannot clear this latch. Reconciliation/reopening is deliberately not an API.
    """

    latch: Path
    authorize_launch: Callable[[], bool] = field(repr=False)
    custody_current: Callable[[], bool] = field(repr=False)
    retain_genesis: Callable = field(repr=False)
    claimed: bool = False

    def claim(self, root):
        require(not self.claimed and self.authorize_launch(), 503, "operational-quarantine")
        try:
            fd = os.open(self.latch, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            try:
                data = canonical({"root_hash": root.manifest_hash, "state": "launch-consumed"})
                require(os.write(fd, data) == len(data), 503, "operational-quarantine")
                os.fsync(fd)
            finally:
                os.close(fd)
            directory = os.open(self.latch.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        except OSError:
            raise Failure(503, "operational-quarantine") from None
        self.claimed = True

    def check(self):
        require(self.claimed and self.custody_current(), 503, "operational-quarantine")


@dataclass
class Budget:
    root: Root
    clock: Callable[[], tuple[datetime, float]]
    custody: StartupGate
    started: float = field(default_factory=time.monotonic)
    reserved: bool = False
    native_closure_uncertain: bool = False
    scans: int = 0
    pages: int = 0
    inventory_bytes: int = 0

    def check(self, *, reserve=False):
        self.custody.check()
        require(time.monotonic() - self.started < 60, 504, "deadline")
        now, error = self.clock()
        require(now.tzinfo is not None and now.utcoffset() == timedelta(0)
                and type(error) in (float, int) and 0 <= error <= 1
                and now - timedelta(seconds=error) >= self.root.start
                and now + timedelta(seconds=error + (60 if reserve else 0)) < self.root.end,
                503, "operating-window-closed")
        return now

    def remaining(self):
        self.check()
        return min(15.0, 60 - (time.monotonic() - self.started))

    def scan(self):
        self.check()
        self.scans += 1
        require(self.scans <= 3, 503, "verification-budget")

    def page(self):
        self.check()
        self.pages += 1
        require(self.pages <= 48, 503, "verification-budget")

    def inventory(self, count):
        self.inventory_bytes += count
        require(self.inventory_bytes <= 24 * 1024 * 1024, 503, "verification-budget")
