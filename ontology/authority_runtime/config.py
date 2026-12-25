"""Bounded protected-file deployment envelope; never discovers configuration."""

import hashlib
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from ipaddress import IPv4Address
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StrictInt, StringConstraints, field_validator

from authority_foundation.config import CertificateClient, PublicKey, Root
from authority_foundation.contracts import (
    Checkpoint, Hash, Id, Model, Policy, Snapshot, UtcInstant, canonical, decode,
    digest, parse,
)

CA_BUNDLE_LIMIT = 524288


class RuntimeFailure(Exception):
    """Local diagnostics are drawn only from fixed codes, never caught values."""

    def __init__(self, code: str, status: int = 2):
        self.code, self.status = code, status
        super().__init__(code)


def check(condition: bool, code: str = "invalid-configuration", status: int = 2):
    if not condition:
        raise RuntimeFailure(code, status)


def absolute(value: str) -> Path:
    check(isinstance(value, str) and 1 <= len(value) <= 1024
          and value.startswith("/") and "\x00" not in value)
    check(all(part not in ("", ".", "..") for part in value.split("/")[1:]))
    return Path(value)


AbsolutePath = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=1024)]
Kid = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=128,
                                      pattern=r"^[\x21-\x7e]+$")]


class FileRef(Model):
    path: AbsolutePath

    @field_validator("path")
    @classmethod
    def path_only(cls, value):
        absolute(value)
        return value


class PublicRef(Model):
    reference: Id
    pem: FileRef
    sha256: Hash


class ApprovalRefs(Model):
    security_approver: PublicRef = Field(alias="security-approver")
    records_approver: PublicRef = Field(alias="records-approver")

    def items(self):
        return (("security-approver", self.security_approver),
                ("records-approver", self.records_approver))


class HumanRef(Model):
    kid: Kid
    pem: FileRef
    sha256: Hash


class ClientFiles(Model):
    tenant_id: UUID
    client_id: UUID
    certificate: FileRef
    private_key: FileRef
    certificate_sha256: Hash


class TLS(Model):
    certificate_chain: FileRef
    private_key: FileRef
    ca_bundle: FileRef
    certificate_der_sha256: Hash
    bind_ip: str
    port: Annotated[StrictInt, Field(ge=1024, le=65535)]

    @field_validator("bind_ip")
    @classmethod
    def ipv4(cls, value):
        check(str(IPv4Address(value)) == value)
        return value


class DeploymentV1(Model):
    format: Literal["authority-witness-deployment-1"]
    mode: Literal["genesis", "established"]
    root_manifest: FileRef
    retained_root_hash: FileRef
    signing_public_key: PublicRef
    approval_public_keys: ApprovalRefs
    human_signing_keys: Annotated[list[HumanRef], Field(min_length=1, max_length=16)]
    obo_client: ClientFiles
    witness_client: ClientFiles
    retained_genesis: FileRef | None
    latch: AbsolutePath
    audit: AbsolutePath
    tls: TLS
    trust_adapter: Literal["platform-custody-v1"]

    @field_validator("latch", "audit")
    @classmethod
    def state_path(cls, value):
        absolute(value)
        return value


class RootPins(Model):
    provider_epoch: UUID
    tenant_id: UUID
    prospective_target_root_hash: Hash
    journal_host: str
    journal_database: str
    ledger_account: str
    ledger_container: str
    head_account: str
    head_container: str
    head_name: str
    signing_key_version_ref: Id
    signing_key_uri: str
    signing_public_key_sha256: Hash
    approval_keys: dict[str, dict[str, str]]
    initial_policy: Policy
    approved_operating_start: UtcInstant
    approved_operating_end: UtcInstant
    retention_approval_ref: Id
    physical_id: Literal["authority-foundation-1"]
    format: Literal["authority-foundation-json-1"]
    api_host: str
    api_audience: str
    approved_clients: Annotated[list[str], Field(min_length=1, max_length=8)]
    delegated_scope: str
    preliminary_operator_oids: Annotated[list[UUID], Field(min_length=1, max_length=16)]
    obo_client_id: UUID
    obo_certificate_sha256: Hash
    witness_client_id: UUID
    witness_certificate_sha256: Hash
    human_signing_keys: dict[str, Hash]
    sql_scope: str
    storage_scope: str
    vault_scope: str
    ontology_operations_enabled: Literal[False]
    retained_build: Id
    custody_approval_ref: Id


def identity(info: os.stat_result) -> tuple:
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid,
            stat.S_IMODE(info.st_mode), info.st_nlink)


def stable(info: os.stat_result) -> tuple:
    return (*identity(info), info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@dataclass
class ProtectedFiles:
    """Traverse held no-follow descriptors; retain identities, not open keys."""

    total: int = 0
    directories: dict[Path, tuple] = field(default_factory=dict, repr=False)
    inputs: dict[Path, tuple] = field(default_factory=dict, repr=False)
    state: dict[Path, tuple | None] = field(default_factory=dict, repr=False)
    private: set[Path] = field(default_factory=set, repr=False)

    def _directory(self, path, descriptor):
        info = os.fstat(descriptor)
        check(stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.geteuid())
              and not info.st_mode & 0o022, "protected-file-refused")
        observed = identity(info)
        if path in self.directories:
            check(self.directories[path] == observed, "protected-file-changed", 4)
        else:
            self.directories[path] = observed

    @contextmanager
    def parent(self, path: Path):
        absolute(str(path))
        descriptor = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            self._directory(Path("/"), descriptor)
            current = Path("/")
            for part in path.parts[1:-1]:
                following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                    dir_fd=descriptor)
                os.close(descriptor)
                descriptor = following
                current = current / part
                self._directory(current, descriptor)
            yield descriptor
        finally:
            os.close(descriptor)

    @contextmanager
    def opened(self, path: Path, *, private=False):
        with self.parent(path) as parent:
            descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 dir_fd=parent)
            try:
                info = os.fstat(descriptor)
                check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                      and info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
                      "protected-file-refused")
                if private:
                    check(stat.S_IMODE(info.st_mode) in (0o400, 0o600),
                          "protected-file-refused")
                check(stable(info) == stable(os.stat(path.name, dir_fd=parent,
                                                     follow_symlinks=False)),
                      "protected-file-changed", 4)
                yield descriptor, info
                check(stable(info) == stable(os.fstat(descriptor))
                      == stable(os.stat(path.name, dir_fd=parent, follow_symlinks=False)),
                      "protected-file-changed", 4)
            finally:
                os.close(descriptor)

    def read(self, path: Path, limit=65536, *, private=False) -> bytes:
        with self.opened(path, private=private) as (descriptor, info):
            check(0 < info.st_size <= limit, "protected-file-capacity")
            raw = bytearray()
            while len(raw) <= limit:
                chunk = os.read(descriptor, min(16384, limit + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
            check(len(raw) == info.st_size <= limit, "protected-file-changed", 4)
            previous = self.inputs.get(path)
            check(previous is None or previous == stable(info), "protected-file-changed", 4)
            self.inputs[path] = stable(info)
        self.total += len(raw)
        check(self.total <= 2 * 1024 * 1024, "protected-file-capacity")
        if private:
            self.private.add(path)
        return bytes(raw)

    def state_path(self, path: Path, *, absent: bool):
        with self.parent(path) as parent:
            info = os.fstat(parent)
            check(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
                  "state-storage-refused")
            try:
                target = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                check(absent, "state-storage-refused")
                self.state[path] = None
                return
            check(not absent and stat.S_ISREG(target.st_mode) and target.st_nlink == 1
                  and target.st_uid == os.geteuid()
                  and stat.S_IMODE(target.st_mode) == 0o600, "state-storage-refused")
            self.state[path] = identity(target)

    def recheck(self):
        for path, observed in self.inputs.items():
            with self.opened(path, private=path in self.private) as (_, info):
                check(stable(info) == observed, "protected-file-changed", 4)
        for path, observed in self.state.items():
            with self.parent(path) as parent:
                if observed is None:
                    try:
                        os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    raise RuntimeFailure("state-storage-changed", 4)
                info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                check(identity(info) == observed, "state-storage-changed", 4)

    def claimed(self, path: Path):
        self.state_path(path, absent=False)


@dataclass(frozen=True, repr=False)
class ValidatedDeployment:
    envelope: DeploymentV1
    envelope_hash: str
    root: Root
    files: ProtectedFiles
    tls_chain: bytes
    tls_key: bytes
    ca_bundle: bytes
    genesis: bytes | None

    @property
    def mode(self):
        return self.envelope.mode


def _load(path: Path) -> ValidatedDeployment:
    files = ProtectedFiles()
    raw = files.read(absolute(str(path)))
    envelope = DeploymentV1.model_validate_json(canonical(decode(raw)))
    read = lambda ref, **kw: files.read(absolute(ref.path), **kw)
    manifest = decode(read(envelope.root_manifest))
    pins = parse(RootPins, manifest)
    retained = read(envelope.retained_root_hash, limit=65)
    check(re.fullmatch(rb"[0-9a-f]{64}\n?", retained) is not None)
    manifest_hash = retained.decode("ascii").rstrip("\n")
    check(digest("root", manifest) == manifest_hash, "root-pin-mismatch")

    def public(ref):
        return PublicKey(ref.reference, read(ref.pem), ref.sha256)

    def client(ref):
        key = read(ref.private_key, private=True)
        check(key.startswith(b"-----BEGIN PRIVATE KEY-----\n"), "credential-format-refused")
        return CertificateClient(ref.tenant_id, ref.client_id, read(ref.certificate),
                                 key, ref.certificate_sha256)

    humans = {}
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

    for ref in envelope.human_signing_keys:
        pem = read(ref.pem)
        check(ref.kid not in humans and hashlib.sha256(pem).hexdigest() == ref.sha256)
        key = serialization.load_pem_public_key(pem)
        check(isinstance(key, RSAPublicKey) and key.key_size >= 2048)
        humans[ref.kid] = pem
    genesis = read(envelope.retained_genesis) if envelope.retained_genesis else None
    check((envelope.mode == "genesis") == (genesis is None))
    checkpoint = parse(Checkpoint, decode(genesis)) if genesis is not None else None
    if checkpoint is not None:
        check(canonical(checkpoint) == genesis, "genesis-pin-mismatch")
    root = Root(
        manifest=manifest, manifest_hash=manifest_hash, epoch=pins.provider_epoch,
        tenant_id=pins.tenant_id, target_root_hash=pins.prospective_target_root_hash,
        journal_host=pins.journal_host, journal_database=pins.journal_database,
        ledger_account=pins.ledger_account, ledger_container=pins.ledger_container,
        head_account=pins.head_account, head_container=pins.head_container, head_name=pins.head_name,
        signing_key=public(envelope.signing_public_key), signing_key_uri=pins.signing_key_uri,
        approval_keys={role: public(ref) for role, ref in envelope.approval_public_keys.items()},
        initial_policy=pins.initial_policy,
        start=datetime.fromisoformat(pins.approved_operating_start),
        end=datetime.fromisoformat(pins.approved_operating_end),
        retention_approval_ref=pins.retention_approval_ref,
        retained_genesis_checkpoint_hash=checkpoint.checkpoint_hash if checkpoint else None,
        api_host=pins.api_host, api_audience=pins.api_audience,
        approved_clients=frozenset(pins.approved_clients), delegated_scope=pins.delegated_scope,
        preliminary_operator_oids=frozenset(pins.preliminary_operator_oids),
        human_signing_keys=humans, obo_client=client(envelope.obo_client),
        witness_client=client(envelope.witness_client), sql_scope=pins.sql_scope,
        storage_scope=pins.storage_scope, vault_scope=pins.vault_scope,
    )
    root.check()
    if checkpoint:
        from authority_foundation.provider import head_for
        from authority_foundation.verification import verify

        head = head_for(root, checkpoint, checkpoint.event.operation_id)
        head = head.model_copy(update={"phase": "idle", "busy_operation_id": None})
        verify(root, head, [checkpoint], Snapshot(
            state=checkpoint.event.after, events=[checkpoint.event],
            policies=[root.initial_policy], receipts=[checkpoint.event.receipt],
        ))
        check(checkpoint.event.phase == "genesis", "genesis-pin-mismatch")
    chain = read(envelope.tls.certificate_chain)
    tls_key = read(envelope.tls.private_key, private=True)
    ca = read(envelope.tls.ca_bundle, limit=CA_BUNDLE_LIMIT)
    check(tls_key.startswith(b"-----BEGIN PRIVATE KEY-----\n"), "credential-format-refused")
    private_paths = [envelope.obo_client.private_key.path,
                     envelope.witness_client.private_key.path, envelope.tls.private_key.path]
    check(len(set(private_paths)) == 3, "credential-separation-refused")
    latch, audit = absolute(envelope.latch), absolute(envelope.audit)
    check(latch != audit and latch not in files.inputs and audit not in files.inputs,
          "state-storage-refused")
    # State files may share their dedicated state directory, never an input tree.
    for state_path in (latch, audit):
        check(not any(state_path.is_relative_to(p.parent) for p in files.inputs),
              "state-storage-refused")
        build_tree = Path(__file__).absolute().parent.parent
        if build_tree.suffix == ".pyz":
            build_tree = build_tree.parent
        check(not state_path.is_relative_to(build_tree),
              "state-storage-refused")
    files.state_path(audit, absent=False)
    files.state_path(latch, absent=True)
    files.recheck()
    return ValidatedDeployment(envelope, hashlib.sha256(raw).hexdigest(), root, files,
                               chain, tls_key, ca, genesis)


def load(path: Path) -> ValidatedDeployment:
    try:
        return _load(path)
    except RuntimeFailure:
        raise
    except (ImportError, ModuleNotFoundError):
        raise RuntimeFailure("runtime-prerequisite-unavailable", 3) from None
    except Exception:
        raise RuntimeFailure("invalid-configuration") from None
