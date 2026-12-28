"""Pure explicit packaging inventory; no install, qualification or activation.

An independent executor/custodian measures these files and retains expected
group fingerprints OUTSIDE the target. Measurements do not supply approvals,
rewrite a root/genesis, admit bindings, grant permissions or discover captures.
This intentionally does not modify/reuse the existing pilot image.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path

from managed_canonical import canonical, require


COMMON = (
    "ontology/managed_canonical.py", "ontology/managed_contracts.py",
    "ontology/managed_import.py", "ontology/managed_capture_inputs.py",
    "ontology/managed_initialization.py", "ontology/managed_schema.py",
    "ontology/operational_records.py",
    "ontology/contracts/validate.py", "ontology/contracts/catalog.schema.json",
)
AUTHORITY = (
    "ontology/authority_foundation/config.py", "ontology/authority_foundation/contracts.py",
    "ontology/authority_foundation/provider.py", "ontology/authority_foundation/verification.py",
    "ontology/authority_foundation/transports.py", "ontology/authority_foundation/api.py",
    "ontology/authority_foundation/custody.py", "ontology/authority_foundation/ontology_operations.py",
    "ontology/authority_foundation/journal.sql", "ontology/authority_foundation/ontology_operations.sql",
)
TARGET = (
    "ontology/api/managed.py", "ontology/api/managed_app.py",
    "ontology/adapters/managed_native.py", "ontology/adapters/managed_sql.py",
    "ontology/adapters/managed_reader.py", "ontology/adapters/managed_outcome.py",
    "ontology/adapters/sql_profile.py", "ontology/managed_authority.py",
    "ontology/managed_store.py", "ontology/managed_cursor.py", "ontology/managed_materialization.py",
    "ontology/managed_composition.py", "ontology/adapters/managed_authority_native.py",
)
IDENTITY = (
    "ontology/pilot/identity.py", "ontology/pilot/contracts.py", "ontology/pilot/settings.py",
    "foundry/service/delegated_identity.py", "foundry/service/delegated_probe.py",
    # Imported by the existing certificate helper; no exposure tool is wired,
    # registered or called by the managed application or witness.
    "foundry/tools/exposure.py",
)
MIGRATIONS = (
    "ontology/migrations/0001_i2_direct_dependency.sql", "ontology/migrations/0005_source_catalog.sql",
    "ontology/migrations/0006_managed_records.sql", "ontology/migrations/0006_managed_catalog_routines.sql",
    "ontology/migrations/0006_managed_import_routines.sql", "ontology/migrations/0006_managed_initial_import.sql",
    "ontology/migrations/0007_managed_retire_unused.sql", "ontology/managed_retirement.py",
)
RUNTIME = (
    "ontology/pyproject.toml", "ontology/uv.lock", "ontology/managed_packaging.py",
    "ontology/managed_bootstrap.py", "ontology/managed_startup.py",
    "ontology/managed_settings.py", "ontology/managed_materials.py",
    "ontology/managed_policy.py", "ontology/managed_runtime.py",
    "ontology/managed/Dockerfile", "ontology/managed/context.py",
    "ontology/pilot/__init__.py", "ontology/authority_foundation/__init__.py",
)
ARTIFACT_GROUPS = {
    "extension_reader_fingerprint": COMMON + AUTHORITY + RUNTIME,
    "coordinator_fingerprint": COMMON + AUTHORITY + TARGET + IDENTITY + RUNTIME,
    "target_verifier_fingerprint": COMMON + TARGET + MIGRATIONS + RUNTIME,
    "native_transport_fingerprint": COMMON + AUTHORITY + TARGET + IDENTITY + MIGRATIONS + RUNTIME,
}
# Native Driver 18, trusted Government TLS roots and separately qualified
# operating/custody configuration are additional system prerequisites.
MANAGEMENT_UV_EXTRAS = ("cloud-pilot",)
WITNESS_UV_EXTRAS = ("authority-foundation", "authority-runtime")


@dataclass(frozen=True)
class PackagedArtifacts:
    files: dict[str, dict]
    fingerprints: dict[str, str]


def measure_packaged_artifacts(*, repository_root: Path) -> PackagedArtifacts:
    """Read only fixed source/dependency paths, never .local or private inputs."""
    root = repository_root
    require(root.is_absolute() and root.is_dir()
            and not any(p.is_symlink() for p in (root, *root.parents)),
            "packaged-artifact-unavailable", 503)
    files = {}
    for relative in sorted({p for group in ARTIFACT_GROUPS.values() for p in group}):
        filename = root / relative
        require(filename.is_file() and not any(
            p.is_symlink() for p in (filename, *filename.parents))
            and 0 < filename.stat().st_size <= 8388608,
            "packaged-artifact-unavailable", 503)
        raw = filename.read_bytes()
        require(0 < len(raw) <= 8388608, "packaged-artifact-unavailable", 503)
        files[relative] = {"length": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    fingerprints = {}
    for name, members in ARTIFACT_GROUPS.items():
        fingerprints[name] = hashlib.sha256(canonical({
            "format": "ontology-managed-packaging-v1", "group": name,
            "files": {p: files[p] for p in sorted(set(members))},
        })).hexdigest()
    return PackagedArtifacts(files=files, fingerprints=fingerprints)


def require_packaged_artifacts(*, repository_root: Path,
                               independently_approved_fingerprints: dict[str, str]) -> PackagedArtifacts:
    """Expected pins must come from protected custody, never the same proposal."""
    measured = measure_packaged_artifacts(repository_root=repository_root)
    require(set(independently_approved_fingerprints) == set(ARTIFACT_GROUPS)
            and measured.fingerprints == independently_approved_fingerprints,
            "packaged-artifact-incompatible", 503)
    return measured
