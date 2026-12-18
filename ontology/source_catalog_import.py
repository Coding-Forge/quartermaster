"""Narrow operator library: construct definitions and atomically retain artifacts.

No CLI/API, connector, credentials, migration runner, activation or publication.
Construction reads supplied capture BYTES, never source/target databases. Import
uses only an explicitly injected target store. A reference records an operator's
existing authorization; this library does not authenticate or issue approvals.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Protocol


_TOOLS = Path(__file__).resolve().parents[1] / "foundry/tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from source_catalog_contract import (
    CALCULATION_VERSION, DATASET_VERSION, MAX_ARTIFACT_BYTES, MAX_CAPTURE_BYTES,
    OBJECT_NAME, OBJECT_SCHEMA, SNAPSHOT, SOURCE_COLUMNS, SOURCE_COLUMN_TYPES,
    SourceCatalogError, SourceCatalogImportReceipt, ValidatedSourceCatalogArtifact,
    canonical_json_bytes, require, validate_artifact_identity, validate_artifact_sha256,
    validate_import_receipt, validate_import_request_id, validate_source_artifact,
)


# Exact retained observations approved for this bounded construction. These are
# capture identities, not invented source records or claims of hosted OBO proof.
METADATA_CAPTURE_SHA256 = "d0a87c1da40cf75cce35464b3f4228a43c1c62c4676aba28365b1d269159e643"
SOURCE_INSPECTION_CAPTURE_SHA256 = "c6edd843c9f2fb57de9eebb4bf9d2166c080fa8057906b4f91d816a4e4842ed3"
RAW_SOURCE_CAPTURE_SHA256 = "1c0648dced6315ef69a4aabe90d21007698c8d1799bc2b336d06c42c0507aede"


@dataclass(frozen=True)
class SourceCatalogBuildConfig:
    """Explicit operator metadata. No IDs, owner references or versions default."""

    artifact_id: str
    artifact_version: str
    catalog_id: str
    catalog_version: str
    source_id: str
    source_registry_id: str
    source_registry_revision: int
    owner_ref: str
    metadata_policy_ref: str
    name: str
    description: str
    source_description: str
    change_summary: str


def _capture(raw: bytes, expected_hash: str) -> dict[str, Any]:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_CAPTURE_BYTES, "capture_mismatch")
    require(hashlib.sha256(raw).hexdigest() == expected_hash, "capture_mismatch")
    # Exact approved capture bytes include fractional timing telemetry, unlike
    # the integer-only artifact contract. They are never reserialized or stored.
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"))
        require(type(value) is dict, "capture_mismatch")
        return value
    except (ValueError, UnicodeError):
        raise SourceCatalogError("capture_mismatch") from None


def build_source_artifact(
    metadata_capture: bytes, source_inspection_capture: bytes, raw_source_capture: bytes,
    *, config: SourceCatalogBuildConfig,
) -> ValidatedSourceCatalogArtifact:
    """Derive definitions from actual column observations and the Gold contract.

    Only the three exact approved captures are accepted. Business cells validate
    the observed contract but are never copied into definitions or persisted.
    Accepting another capture is an explicit future approval, not discovery or a
    latest-file fallback. Source keys remain scoped projections, not SQL keys.
    """
    require(type(config) is SourceCatalogBuildConfig, "invalid_artifact")
    metadata = _capture(metadata_capture, METADATA_CAPTURE_SHA256)
    inspection = _capture(source_inspection_capture, SOURCE_INSPECTION_CAPTURE_SHA256)
    raw = _capture(raw_source_capture, RAW_SOURCE_CAPTURE_SHA256)
    try:
        require(metadata["outcome"] == "observed" and metadata["writes"] == 0
                and metadata["target_connections"] == 0, "capture_mismatch")
        objects = [item for item in metadata["metadata"]["objects"]
                   if item["schema_name"] == OBJECT_SCHEMA and item["object_name"] == OBJECT_NAME]
        require(len(objects) == 1, "capture_mismatch")
        observed_columns = [item for item in metadata["metadata"]["columns"]
                            if item["object_name"] == objects[0]["object_name"]]
        columns = {item["column_name"]: item for item in observed_columns}
        require(len(columns) == len(observed_columns), "capture_mismatch")
        for name, sql_type in zip(SOURCE_COLUMNS, SOURCE_COLUMN_TYPES):
            require(name in columns and columns[name]["type_name"] == sql_type, "capture_mismatch")
        evidence = inspection["returned_source_evidence"]
        require(evidence["as_of_date"] == SNAPSHOT
                and evidence["dataset_version"] == DATASET_VERSION
                and evidence["calculation_version"] == CALCULATION_VERSION
                and evidence["schedule_impact_calculated"] is False
                and raw["outcome"] == "validated-raw-return"
                and raw["column_order"] == list(SOURCE_COLUMNS)
                and raw["sql_column_metadata_provenance"]["sha256"] == METADATA_CAPTURE_SHA256,
                "capture_mismatch")
        # Inspect actual typed cells, not guessed flattened capture fields.
        rows = raw["raw_rows"]
        require(type(rows) is list and len(rows) == raw["row_count"] and len(rows) > 0,
                "capture_mismatch")
        for row in rows:
            require(set(row) == set(SOURCE_COLUMNS), "capture_mismatch")
            for name, sql_type in zip(SOURCE_COLUMNS, SOURCE_COLUMN_TYPES):
                cell = row[name]
                expected_type = {
                    "varchar": "builtins.str", "int": "builtins.int",
                    "bit": "builtins.bool", "date": "datetime.date",
                }[sql_type]
                require(cell["python_type"] == expected_type, "capture_mismatch")
            require(row["AsOfDate"]["value"] == evidence["as_of_date"]
                    and row["AsOfDate"]["encoding"] == "iso8601-date"
                    and row["DatasetVersion"]["value"] == evidence["dataset_version"]
                    and row["CalculationVersion"]["value"] == evidence["calculation_version"]
                    and row["IsSynthetic"]["value"] is True
                    and row["ScheduleImpactCalculated"]["value"] is False, "capture_mismatch")
    except (KeyError, TypeError, IndexError):
        raise SourceCatalogError("capture_mismatch") from None

    def binding(mapping: dict[str, str]) -> dict[str, Any]:
        return {
            "source_id": config.source_id, "object_schema": objects[0]["schema_name"],
            "object_name": objects[0]["object_name"], "property_columns": mapping,
            "duplicate_policy": "collapse-identical-reject-conflicting",
        }

    def prop(identity: str, column: str, description: str) -> dict[str, Any]:
        observed = columns[column]
        return {
            "id": identity, "name": observed["column_name"], "description": description,
            "data_type": {"varchar": "string", "bit": "boolean", "int": "integer"}[
                observed["type_name"]
            ],
            # Projection requires values despite nullable physical columns.
            "nullable": False, "unit": None,
            "null_semantics": "A null required projection value rejects the evidence batch.",
        }

    qualification = (
        "Qualified by exact source registry/revision, schema/object, snapshot, "
        "dataset/calculation versions and admitted program scope; not a global key. "
        "Identical projections collapse; conflicting values reject the batch."
    )
    entity_specs = (
        ("supplier", "supplier-id", "SupplierId", "Supplier",
         "Recorded supplier in direct BOM evidence; not a supplier directory."),
        ("part", "part-id", "PartNumber", "Part",
         "Recorded part in direct BOM evidence; not an inventory or allocation."),
        ("program", "program-id", "ProgramId", "Program",
         "Recorded program in authorized direct BOM evidence; presence grants no access."),
    )
    entities = []
    for identity, key, column, name, description in entity_specs:
        properties = [prop(key, column, f"Recorded {column} projection identifier. {qualification}")]
        mapping = {key: columns[column]["column_name"]}
        if identity == "part":
            properties.append(prop(
                "sole-source", "SoleSource",
                "Recorded boolean classification; false does not establish an available alternate.",
            ))
            mapping["sole-source"] = columns["SoleSource"]["column_name"]
        entities.append({
            "id": identity, "name": name, "description": description, "synonyms": [],
            "grain": f"One distinct {column} projection. {qualification}",
            "key": [key], "properties": properties, "binding": binding(mapping),
        })
    relationships = []
    for identity, entity, key, column, description in (
        ("supplies", "supplier", "supplier-id", "SupplierId",
         "Recorded Supplier to Part dependency, not alternate-source availability."),
        ("requires", "program", "program-id", "ProgramId",
         "Direct Program to Part BOM dependency, not demand, readiness or schedule slip."),
    ):
        mapping = {}
        properties = []
        if identity == "requires":
            mapping = {"bom-id": columns["BOMId"]["column_name"],
                       "bom-quantity": columns["BOMQuantity"]["column_name"]}
            properties = [
                prop("bom-id", "BOMId", "Recorded direct BOM lineage identifier."),
                prop("bom-quantity", "BOMQuantity",
                     "Positive integer direct BOM quantity; not program demand or allocation. "
                     "No unit of measure is declared by this evidence contract."),
            ]
        relationships.append({
            "id": identity, "name": identity.capitalize(), "description": description,
            "grain": f"One distinct {column}/PartNumber projection. {qualification}",
            "source": {"entity_type_id": entity, "key_columns": {key: columns[column]["column_name"]}},
            "target": {"entity_type_id": "part",
                       "key_columns": {"part-id": columns["PartNumber"]["column_name"]}},
            "cardinality": {"targets_per_source": "zero-or-many", "sources_per_target": "zero-or-many"},
            "properties": properties, "binding": binding(mapping),
        })
    document = {
        "format": "quartermaster-source-catalog-v1", "origin": "source-derived",
        "artifact_id": config.artifact_id, "artifact_version": config.artifact_version,
        "catalog": {
            "schema_version": "1.0.0", "catalog_id": config.catalog_id,
            "catalog_version": config.catalog_version, "name": config.name,
            "description": config.description, "is_synthetic": True,
            "governance": {
                "status": "draft", "owner_ref": config.owner_ref,
                "metadata_policy_ref": config.metadata_policy_ref,
                "change_summary": config.change_summary,
                "reviewed_by": None, "reviewed_at": None, "published_at": None,
            },
            "sources": [{
                "id": config.source_id, "description": config.source_description,
                "connection_ref": config.source_registry_id, "adapter": "fabric-sql",
                "authentication": "delegated-user", "read_only": True,
                "snapshot": {"column": columns["AsOfDate"]["column_name"],
                             "value": evidence["as_of_date"]},
                "dataset_version": evidence["dataset_version"],
                "calculation_version": evidence["calculation_version"],
            }],
            "entity_types": entities, "relationship_types": relationships,
        },
        "provenance": {
            "metadata_capture_sha256": hashlib.sha256(metadata_capture).hexdigest(),
            "source_inspection_capture_sha256": hashlib.sha256(source_inspection_capture).hexdigest(),
            "source_registry_id": config.source_registry_id,
            "source_registry_revision": config.source_registry_revision,
        },
    }
    return validate_source_artifact(canonical_json_bytes(document))


class SourceCatalogSession(Protocol):
    """One bounded target-only transaction, owned by this invocation.

    begin() must establish SERIALIZABLE with a 15-second deadline. fetch() must
    enforce row and binary byte caps during retrieval, not after fetchall().
    Normalize UUID to lowercase canonical str, binary values to exact bytes.
    execute() returns affected-row count; commit() returns True ONLY when commit
    is confirmed. Any other result/exception is ambiguous. No automatic retries.
    """

    def fetch(self, sql: str, parameters: tuple[Any, ...], *,
              max_rows: int, max_bytes: int) -> tuple[tuple[Any, ...], ...]: ...
    def execute(self, sql: str, parameters: tuple[Any, ...]) -> int: ...
    def commit(self) -> bool: ...
    def rollback(self) -> None: ...
    def close(self) -> None: ...


class SourceCatalogTargetStore(Protocol):
    """Injected, separately qualified exact-target/transaction implementation.

    The implementation, not artifact/request values, owns endpoint allowlists,
    identity, encryption, idle-state checks and schema compatibility. No default
    implementation or connector is provided by this operator library.
    """

    def begin(self, *, isolation: str, timeout_seconds: int) -> SourceCatalogSession: ...


@dataclass(frozen=True)
class OperatorApproval:
    """Reference supplied by an authorized operator, bound to these exact bytes.

    This is not a permission claim or authenticated identity. The caller must
    already have obtained approval for this exact target and artifact.
    """

    reference: str
    artifact_sha256: str


_ARTIFACT_SELECT = (
    "SELECT artifact_id,artifact_version,artifact_sha256,canonical_bytes "
    "FROM ontology_i2.SourceCatalogArtifact WITH (UPDLOCK,HOLDLOCK) "
    "WHERE artifact_id=? AND artifact_version=?"
)
_RECEIPT_COLUMNS = (
    "request_id,artifact_id,artifact_version,artifact_sha256,imported_at,"
    "operator_approval_ref,receipt_bytes"
)
_RECEIPT_BY_REQUEST = (
    "SELECT " + _RECEIPT_COLUMNS
    + " FROM ontology_i2.SourceCatalogImportReceipt WITH (UPDLOCK,HOLDLOCK) WHERE request_id=?"
)
_RECEIPT_BY_HASH = (
    "SELECT " + _RECEIPT_COLUMNS
    + " FROM ontology_i2.SourceCatalogImportReceipt WITH (UPDLOCK,HOLDLOCK) WHERE artifact_sha256=?"
)
_ARTIFACT_INSERT = (
    "INSERT INTO ontology_i2.SourceCatalogArtifact "
    "(artifact_id,artifact_version,artifact_sha256,canonical_bytes) VALUES (?,?,?,?)"
)
_RECEIPT_INSERT = (
    "INSERT INTO ontology_i2.SourceCatalogImportReceipt "
    "(request_id,artifact_id,artifact_version,artifact_sha256,imported_at,"
    "operator_approval_ref,receipt_bytes) VALUES (?,?,?,?,?,?,?)"
)


def _fetch_one(session: SourceCatalogSession, sql: str, parameters: tuple[Any, ...],
               max_bytes: int) -> tuple[Any, ...] | None:
    rows = session.fetch(sql, parameters, max_rows=2, max_bytes=max_bytes)
    require(type(rows) is tuple and len(rows) <= 1
            and all(type(row) is tuple for row in rows), "integrity_mismatch")
    return rows[0] if rows else None


def _artifact(row: tuple[Any, ...]) -> ValidatedSourceCatalogArtifact:
    require(len(row) == 4, "integrity_mismatch")
    checked = validate_source_artifact(row[3])
    require((checked.artifact_id, checked.artifact_version, checked.artifact_sha256,
             checked.canonical_bytes) == row, "integrity_mismatch")
    return checked


def _receipt(row: tuple[Any, ...]) -> SourceCatalogImportReceipt:
    require(len(row) == 7, "integrity_mismatch")
    checked = validate_import_receipt(row[6])
    require((
        checked.request_id, checked.artifact_id, checked.artifact_version,
        checked.artifact_sha256, checked.imported_at, checked.operator_approval_ref,
        checked.canonical_bytes,
    ) == row, "integrity_mismatch")
    return checked


def _begin(store: SourceCatalogTargetStore) -> SourceCatalogSession:
    try:
        return store.begin(isolation="SERIALIZABLE", timeout_seconds=15)
    except Exception:
        raise SourceCatalogError("storage_unavailable") from None


def _cleanup(session: SourceCatalogSession) -> None:
    # Cleanup never establishes whether a previous commit succeeded. In
    # particular rollback after an ambiguous commit cannot turn it into success.
    try:
        session.rollback()
    except Exception:
        pass
    try:
        session.close()
    except Exception:
        pass


def import_source_artifact(
    artifact: ValidatedSourceCatalogArtifact, *, request_id: str,
    operator_approval: OperatorApproval, target_store: SourceCatalogTargetStore,
) -> SourceCatalogImportReceipt:
    """Insert only artifact+receipt, or return the original immutable receipt.

    No retry/replacement follows conflict, deadlock, cleanup failure or ambiguous
    commit. A later separately requested read may reconcile an unknown outcome.
    """
    require(type(artifact) is ValidatedSourceCatalogArtifact
            and type(operator_approval) is OperatorApproval, "invalid_artifact")
    checked = validate_source_artifact(artifact.canonical_bytes)
    require(artifact.artifact_sha256 == checked.artifact_sha256
            == operator_approval.artifact_sha256, "integrity_mismatch")
    # Validate the request and actual reference before beginning any transaction.
    proposed = SourceCatalogImportReceipt(
        request_id=request_id, artifact_id=checked.artifact_id,
        artifact_version=checked.artifact_version, artifact_sha256=checked.artifact_sha256,
        imported_at=datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
        operator_approval_ref=operator_approval.reference,
    )
    session = _begin(target_store)
    try:
        existing_request = _fetch_one(session, _RECEIPT_BY_REQUEST, (request_id,), 4096)
        if existing_request is not None:
            original = _receipt(existing_request)
            require(original.request_id == request_id, "integrity_mismatch")
            require(original.artifact_sha256 == checked.artifact_sha256
                    and original.operator_approval_ref == proposed.operator_approval_ref,
                    "import_conflict")
            stored = _fetch_one(session, _ARTIFACT_SELECT,
                                (original.artifact_id, original.artifact_version), MAX_ARTIFACT_BYTES)
            require(stored is not None and _artifact(stored) == checked, "integrity_mismatch")
            return original
        existing_artifact = _fetch_one(
            session, _ARTIFACT_SELECT, (checked.artifact_id, checked.artifact_version),
            MAX_ARTIFACT_BYTES,
        )
        existing_hash = _fetch_one(session, _RECEIPT_BY_HASH, (checked.artifact_sha256,), 4096)
        if existing_artifact is not None:
            require(_artifact(existing_artifact) == checked, "import_conflict")
            require(existing_hash is not None, "integrity_mismatch")
            original = _receipt(existing_hash)
            require((original.artifact_id, original.artifact_version) ==
                    (checked.artifact_id, checked.artifact_version)
                    and original.artifact_sha256 == checked.artifact_sha256, "integrity_mismatch")
            return original
        require(existing_hash is None, "integrity_mismatch")
        require(session.execute(
            _ARTIFACT_INSERT,
            (checked.artifact_id, checked.artifact_version, checked.artifact_sha256,
             checked.canonical_bytes),
        ) == 1, "storage_unavailable")
        require(session.execute(
            _RECEIPT_INSERT,
            (proposed.request_id, proposed.artifact_id, proposed.artifact_version,
             proposed.artifact_sha256, proposed.imported_at, proposed.operator_approval_ref,
             proposed.canonical_bytes),
        ) == 1, "storage_unavailable")
        retained_artifact = _fetch_one(
            session, _ARTIFACT_SELECT, (checked.artifact_id, checked.artifact_version),
            MAX_ARTIFACT_BYTES,
        )
        retained_receipt = _fetch_one(session, _RECEIPT_BY_REQUEST, (request_id,), 4096)
        require(retained_artifact is not None and _artifact(retained_artifact) == checked
                and retained_receipt is not None and _receipt(retained_receipt) == proposed,
                "integrity_mismatch")
        try:
            committed = session.commit()
        except Exception:
            raise SourceCatalogError("commit_outcome_unknown") from None
        require(committed is True, "commit_outcome_unknown")
        return proposed
    except SourceCatalogError:
        raise
    except Exception:
        raise SourceCatalogError("storage_unavailable") from None
    finally:
        _cleanup(session)


def read_source_artifact(
    *, artifact_id: str, artifact_version: str, artifact_sha256: str,
    target_store: SourceCatalogTargetStore,
) -> ValidatedSourceCatalogArtifact | None:
    """Exact immutable reconciliation read; never selects latest or activates."""
    validate_artifact_identity(artifact_id, artifact_version, artifact_sha256)
    session = _begin(target_store)
    try:
        row = _fetch_one(session, _ARTIFACT_SELECT, (artifact_id, artifact_version), MAX_ARTIFACT_BYTES)
        if row is None:
            return None
        checked = _artifact(row)
        require((checked.artifact_id, checked.artifact_version, checked.artifact_sha256)
                == (artifact_id, artifact_version, artifact_sha256), "integrity_mismatch")
        receipt_row = _fetch_one(session, _RECEIPT_BY_HASH, (artifact_sha256,), 4096)
        require(receipt_row is not None, "integrity_mismatch")
        receipt = _receipt(receipt_row)
        require((receipt.artifact_id, receipt.artifact_version) == (artifact_id, artifact_version),
                "integrity_mismatch")
        return checked
    except SourceCatalogError:
        raise
    except Exception:
        raise SourceCatalogError("storage_unavailable") from None
    finally:
        _cleanup(session)


def read_source_import_receipt(
    *, target_store: SourceCatalogTargetStore, request_id: str | None = None,
    artifact_sha256: str | None = None,
) -> SourceCatalogImportReceipt | None:
    """Reconcile by exactly one request/content selector, without retrying import."""
    require((request_id is None) != (artifact_sha256 is None), "invalid_receipt")
    if request_id is not None:
        validate_import_request_id(request_id)
        sql, parameters = _RECEIPT_BY_REQUEST, (request_id,)
    else:
        validate_artifact_sha256(artifact_sha256)
        sql, parameters = _RECEIPT_BY_HASH, (artifact_sha256,)
    session = _begin(target_store)
    try:
        row = _fetch_one(session, sql, parameters, 4096)
        if row is None:
            return None
        checked = _receipt(row)
        require((request_id is None or checked.request_id == request_id)
                and (artifact_sha256 is None or checked.artifact_sha256 == artifact_sha256),
                "integrity_mismatch")
        artifact_row = _fetch_one(
            session, _ARTIFACT_SELECT, (checked.artifact_id, checked.artifact_version),
            MAX_ARTIFACT_BYTES,
        )
        require(artifact_row is not None
                and _artifact(artifact_row).artifact_sha256 == checked.artifact_sha256,
                "integrity_mismatch")
        return checked
    except SourceCatalogError:
        raise
    except Exception:
        raise SourceCatalogError("storage_unavailable") from None
    finally:
        _cleanup(session)
