"""Finite trusted seam. No production adapter is registered by this package."""

import hashlib
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID

from .config import ProtectedFiles, RuntimeFailure, canonical, check, decode


@dataclass(frozen=True)
class ReleaseIdentity:
    build_hash: str
    archive_hash: str
    dependency_hash: str
    runtime_profile_hash: str
    profile: dict = field(repr=False)


@dataclass(frozen=True, repr=False)
class LaunchBinding:
    release: ReleaseIdentity
    envelope_hash: str
    root_hash: str
    epoch: UUID
    mode: str
    retained_genesis_hash: str | None
    verification_pins: bytes
    tls_certificate_hash: str
    ca_bundle_hash: str
    protected_files: bytes
    process_id: int
    launch_id: UUID


class TrustedRuntime(Protocol):
    """Implementations must obey ADR 0008 §4, including OS-clock coverage.

    Sync methods have a <=1s local-platform bound. prepare authenticates the
    complete binding/profile, current keys and persistent mount/exclusion facts;
    hashes and successful local parsing are not that authentication.
    """

    def prepare(self, binding: LaunchBinding) -> None: ...
    def authorize_launch(self) -> bool: ...
    def custody_current(self) -> bool: ...
    def clock(self) -> tuple[datetime, float]: ...
    async def retain_genesis(self, checkpoint: bytes) -> bool: ...
    def close(self) -> None: ...


class UnavailableRuntime:
    def _unavailable(self, *args):
        raise RuntimeFailure("trusted-integration-unavailable", 3)

    prepare = authorize_launch = custody_current = clock = close = _unavailable

    async def retain_genesis(self, checkpoint: bytes) -> bool:
        self._unavailable()


def production_adapter(identifier: str) -> TrustedRuntime:
    # Reserved identifier only: no registry, discovery, import strings or fallback.
    raise RuntimeFailure("trusted-integration-unavailable", 3)


def release_identity(archive: Path, *, files: ProtectedFiles | None = None) -> ReleaseIdentity:
    """Read only fixed release siblings; independent trust authenticates identity."""
    try:
        files = files if files is not None else ProtectedFiles()
        check(archive.is_absolute() and archive.suffix == ".pyz",
              "runtime-prerequisite-unavailable", 3)
        raw = files.read(archive, limit=1024 * 1024)
        manifest_raw = files.read(archive.parent / "build-manifest.json")
        manifest = decode(manifest_raw)
        check(manifest["format"] == "authority-witness-build-1")
        archive_hash = hashlib.sha256(raw).hexdigest()
        check(manifest["archive_sha256"] == archive_hash)
        requirements = files.read(archive.parent / "requirements-runtime.txt")
        dependency_hash = hashlib.sha256(requirements).hexdigest()
        check(manifest["requirements_sha256"] == dependency_hash)
        profile = manifest["runtime_profile"]
        profile_hash = hashlib.sha256(canonical(profile)).hexdigest()
        check(profile_hash == manifest["runtime_profile_sha256"])
        check(profile["evidence"] == "observed", "runtime-profile-unverified", 3)
        check(profile["target"] == {"os": "linux", "architecture": "x86_64",
                                   "implementation": "CPython"})
        check(re.fullmatch(r"3\.13\.\d+", profile["python"]["version"]) is not None)
        check(sys.platform == "linux" and sys.implementation.name == "cpython"
              and ".".join(map(str, sys.version_info[:3])) == profile["python"]["version"],
              "runtime-profile-mismatch", 3)
        import os
        from importlib.metadata import version

        check(os.uname().machine == "x86_64", "runtime-profile-mismatch", 3)
        for item in profile["python_artifacts"]:
            check(version(item["name"]) == item["version"], "runtime-profile-mismatch", 3)
        # prepare must independently reconcile native bytes and installed artifacts,
        # not merely their version strings or this self-reported inventory.
        return ReleaseIdentity(hashlib.sha256(manifest_raw).hexdigest(), archive_hash,
                               dependency_hash, profile_hash, profile)
    except RuntimeFailure:
        raise
    except Exception:
        raise RuntimeFailure("runtime-prerequisite-unavailable", 3) from None
