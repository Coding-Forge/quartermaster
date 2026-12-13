"""Pure artifact/retained-reader preflight, deliberately NO migration runner.

The only authored transition is absent -> I2. No DDL execution, StoreState seed,
schema activation, downgrade, backfill, code loading or recovery is implemented.
Callers supply explicit bytes; this module never reads an artifact/path. Old
formats/readers remain immutable. Unknown formats/versions fail closed instead
of being reinterpreted by today's validator or rewritten with new hashes.
"""

from dataclasses import dataclass
import hashlib

from operational_history import _uuid
from operational_records import canonical_bytes, decode_json, digest, require
from sql_contract import FORMAT, PHYSICAL_VERSION, RetainedFormat


ARTIFACT_SHA256 = "e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3"
ARTIFACT_NAME = "0001_i2_direct_dependency.sql"


@dataclass(frozen=True)
class ArtifactAssessment:
    artifact_sha256: str
    manifest_hash: str
    execution_permitted: bool = False
    activation_permitted: bool = False


def check_artifact(*, sql_bytes: bytes, manifest_bytes: bytes) -> ArtifactAssessment:
    """Checksum authored bytes only. No parsing/executing SQL or filesystem I/O."""
    require(type(sql_bytes) is bytes and 0 < len(sql_bytes) <= 1024 * 1024,
            "migration-artifact-invalid")
    require(hashlib.sha256(sql_bytes).hexdigest() == ARTIFACT_SHA256,
            "migration-artifact-invalid")
    manifest = decode_json(manifest_bytes)
    expected = {
        "manifest_version": "1", "artifact": ARTIFACT_NAME, "artifact_sha256": ARTIFACT_SHA256,
        "from_version": "absent", "to_version": PHYSICAL_VERSION, "format_id": FORMAT,
        "catalog_schema_version": "1.0.0", "operational_schema_version": "0.1.0",
        "canonicalizer": "i1-sorted-ascii-json-preserve-arrays-v1",
        "execution_permitted": False, "store_state_seeded": False,
        "authenticated_use_permitted": False, "permissions_qualified": False,
        "old_bytes_rewritten": False, "supported_transition": "artifact-authoring-only",
        "routine_deployment": "not-supplied-real-activation-refused",
    }
    require(canonical_bytes(manifest) == canonical_bytes(expected), "migration-artifact-invalid")
    return ArtifactAssessment(ARTIFACT_SHA256, digest(manifest))


@dataclass(frozen=True)
class UpgradeAssessment:
    """Read-only compatibility result, NEVER authority to run DDL or activate."""

    retained_reader_hashes: tuple[str, ...]
    writes_permitted: bool = False
    activation_permitted: bool = False
    historical_bytes_mutable: bool = False


def check_upgrade(
    *, expected_generation: str, actual_generation: str,
    current_version: str, target_version: str,
    retained_before: tuple[RetainedFormat, ...],
    retained_after: tuple[RetainedFormat, ...],
    active_format_ids: tuple[str, ...],
    historical_bytes_unchanged: bool,
) -> UpgradeAssessment:
    """Only same-version reader preservation is admitted in the I2 package.

    Adding a changed validator/canonicalizer under an existing format ID,
    dropping a reader, another physical version, any byte rewrite or downgrade
    is incompatible. A future upgrade requires its OWN reviewed versioned
    artifact and retained readers, not a bypass parameter here. Failed checks
    have no effects; old schema/version/generation/bytes stay unchanged.
    """
    _uuid(expected_generation)
    _uuid(actual_generation)
    require(expected_generation == actual_generation, "store-generation-conflict")
    require(current_version == target_version == PHYSICAL_VERSION
            and historical_bytes_unchanged is True, "schema-incompatible")
    require(type(retained_before) is tuple and type(retained_after) is tuple
            and len(retained_before) == len(retained_after) == 1
            and type(active_format_ids) is tuple and active_format_ids == (FORMAT,),
            "schema-incompatible")
    require(retained_before[0].encoded() == retained_after[0].encoded(), "schema-incompatible")
    return UpgradeAssessment(tuple(item.reader_hash for item in retained_before))
