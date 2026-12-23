"""Offline source-catalog import contracts and document preparation.

No source reader, SQL transaction adapter, credential provider, or target
transport is implemented in this module. Live source and target operations
remain unavailable pending separate qualification and approval.
"""

from __future__ import annotations

import hashlib
import json
import re
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

try:
    from source_catalog import (
        CANDIDATES_BY_REF,
        LAKEHOUSE_SOURCE,
        SALES_SOURCE,
        canonical_json_bytes,
        object_ref,
        verified_notebook_lineage,
    )
    from source_catalog_import_intent import (
        ALL_CANDIDATE_REFS,
        REQUIRED_CANDIDATE_REFS,
        SILVER_CANDIDATES,
        MAPPING_EVIDENCE_CONTRACT,
        ImportIntent,
        ImportIntentError,
        _expected_links,
        _parse_mapping_evidence,
        _CHARACTER_SEMANTICS as _INTENT_CHARACTER_SEMANTICS,
        _COLLATION as _INTENT_COLLATION,
        _NATIVE_TYPE as _INTENT_NATIVE_TYPE,
        _SQL_TYPE_NAMES as _INTENT_SQL_TYPE_NAMES,
    )
    from source_catalog_import_readiness import (
        ImportReadinessError,
        prepare_offline_evidence,
    )
except ModuleNotFoundError as exc:
    if exc.name not in {
        "source_catalog",
        "source_catalog_import_intent",
        "source_catalog_import_readiness",
    }:
        raise
    from .source_catalog import (
        CANDIDATES_BY_REF,
        LAKEHOUSE_SOURCE,
        SALES_SOURCE,
        canonical_json_bytes,
        object_ref,
        verified_notebook_lineage,
    )
    from .source_catalog_import_intent import (
        ALL_CANDIDATE_REFS,
        REQUIRED_CANDIDATE_REFS,
        SILVER_CANDIDATES,
        MAPPING_EVIDENCE_CONTRACT,
        ImportIntent,
        ImportIntentError,
        _expected_links,
        _parse_mapping_evidence,
        _CHARACTER_SEMANTICS as _INTENT_CHARACTER_SEMANTICS,
        _COLLATION as _INTENT_COLLATION,
        _NATIVE_TYPE as _INTENT_NATIVE_TYPE,
        _SQL_TYPE_NAMES as _INTENT_SQL_TYPE_NAMES,
    )
    from .source_catalog_import_readiness import (
        ImportReadinessError,
        prepare_offline_evidence,
    )


IMPORT_DOCUMENT_CONTRACT = "source-catalog-import-document-1.0.0"
SEMANTIC_MANIFEST_CONTRACT = "source-catalog-semantic-manifest-1.0.0"
IMPORT_MIGRATION_NAME = "0003_source_catalog_import.sql"
IMPORT_MIGRATION_SHA256 = "e7b9f4a43cdeb1be4a7d03b40bc04b1c21416ed6dc53df6ed936470e899c5cfb"
MAX_CAPTURE_BYTES = 1_048_576
MAX_DESCRIPTION_BYTES = 2048
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_SAFE_ID = re.compile(r"^[a-z][a-z0-9]*([._-][a-z0-9]+)*$")
_SAFE_COLUMN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_SENSITIVE = re.compile(
    r"password|passwd|pwd|credential|secret|token|connection|endpoint|"
    r"server|hostname|apikey|accesskey|privatekey|bearer",
    re.IGNORECASE,
)

_IMPORTABLE_REFS = frozenset(REQUIRED_CANDIDATE_REFS | {
    ref for ref in SILVER_CANDIDATES
    if ref not in {
        object_ref(LAKEHOUSE_SOURCE, "dbo", "qm_silver_supplier"),
        object_ref(LAKEHOUSE_SOURCE, "dbo", "qm_silver_part_lifecycle"),
    }
})
_EXPECTED_COUNTS = (
    ("DemoCatalog", 1),
    ("DemoExtension", 1),
    ("DemoImportReceipt", 2),
    ("DemoPublicationExtension", 1),
    ("DemoRecord", 6),
    ("DemoPublishedCatalog", 0),
    ("DemoPublicationEvent", 0),
    ("SourceCatalogArtifact", 1),
    ("SourceCatalogImportReceipt", 1),
    ("CatalogVersion", 0),
)
_EXPECTED_LINEAGE_PAIRS = frozenset(
    (object_ref(LAKEHOUSE_SOURCE, "dbo", source),
     object_ref(LAKEHOUSE_SOURCE, "dbo", target))
    for target, sources in (
        ("qm_gold_supplier_risk_evidence", (
            "qm_silver_part", "qm_silver_bom", "qm_silver_purchase_order",
        )),
        ("qm_gold_material_readiness_evidence", (
            "qm_silver_program", "qm_silver_part", "qm_silver_bom",
            "qm_silver_purchase_order", "qm_silver_inventory_balance",
            "qm_silver_schedule_buffer", "qm_silver_program_demand",
            "qm_silver_inventory_allocation", "qm_silver_po_allocation",
        )),
        ("qm_gold_obsolescence_evidence", ("qm_silver_part", "qm_silver_bom")),
    )
    for source in sources
)


class ImporterError(ValueError):
    """Fixed-code importer failure; source/driver details are never surfaced."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def pinned_lineage_evidence_document() -> bytes:
    """Return only the 14 code-pinned, verified direct Gold input links."""
    grouped: dict[str, dict[str, Any]] = {}
    seen: set[tuple[str, str]] = set()
    for evidence in verified_notebook_lineage():
        if evidence.evidence_state != "verified":
            continue
        notebook = grouped.setdefault(evidence.notebook_ref, {
            "notebook_ref": evidence.notebook_ref,
            "notebook_sha256": evidence.notebook_digest,
            "direct_table_links": [],
        })
        for source_ref in evidence.input_object_refs:
            pair = (source_ref, evidence.output_object_ref)
            if pair in seen or pair not in _EXPECTED_LINEAGE_PAIRS:
                raise ImporterError("PINNED_LINEAGE_CONFIGURATION_INVALID")
            seen.add(pair)
            notebook["direct_table_links"].append({
                "input_object_ref": source_ref,
                "output_object_ref": evidence.output_object_ref,
            })
    if seen != _EXPECTED_LINEAGE_PAIRS:
        raise ImporterError("PINNED_LINEAGE_CONFIGURATION_INVALID")
    for item in grouped.values():
        item["direct_table_links"].sort(
            key=lambda link: (link["output_object_ref"], link["input_object_ref"])
        )
    document = {
        "mapping_contract": MAPPING_EVIDENCE_CONTRACT,
        "notebooks": [grouped[key] for key in sorted(grouped)],
    }
    return canonical_json_bytes(document)


@dataclass(frozen=True)
class ExactTargetBinding:
    """Caller-supplied existing target identity and expected state, not proof."""

    target_ref: str
    catalog_uid: str
    catalog_version_uid: str
    store_generation: str
    expected_head_revision: int
    expected_head_hash: str
    preflight_inventory_hash: str
    protected_source_catalog_hashes: tuple[tuple[str, str], ...]
    table_counts: tuple[tuple[str, int], ...]

    def validate(self) -> None:
        for value in (self.target_ref, self.catalog_uid, self.catalog_version_uid,
                      self.store_generation):
            try:
                if type(value) is not str or not _UUID.fullmatch(value):
                    raise ValueError
            except (TypeError, ValueError):
                raise ImporterError("TARGET_BINDING_INVALID") from None
        if type(self.expected_head_revision) is not int or self.expected_head_revision <= 0:
            raise ImporterError("TARGET_HEAD_UNVERIFIED")
        protected_tables = ("SourceCatalogArtifact", "SourceCatalogImportReceipt")
        if (type(self.protected_source_catalog_hashes) is not tuple
                or len(self.protected_source_catalog_hashes) != 2
                or any(type(item) is not tuple or len(item) != 2
                       for item in self.protected_source_catalog_hashes)
                or tuple(name for name, _ in self.protected_source_catalog_hashes)
                != protected_tables):
            raise ImporterError("PROTECTED_TABLE_SNAPSHOT_REQUIRED")
        if any(type(value) is not str for _, value in self.protected_source_catalog_hashes):
            raise ImporterError("PROTECTED_TABLE_SNAPSHOT_REQUIRED")
        hashes = (
            self.expected_head_hash, self.preflight_inventory_hash,
            *(value for _, value in self.protected_source_catalog_hashes),
        )
        if any(type(value) is not str or not _SHA256.fullmatch(value) for value in hashes):
            raise ImporterError("TARGET_BINDING_INVALID")
        if type(self.table_counts) is not tuple:
            raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")
        if any(
            type(item) is not tuple or len(item) != 2
            or type(item[0]) is not str or type(item[1]) is not int
            for item in self.table_counts
        ):
            raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")
        if self.table_counts != _EXPECTED_COUNTS:
            raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")

    def document(self) -> dict[str, Any]:
        return {
            "target_ref": self.target_ref,
            "catalog_uid": self.catalog_uid,
            "catalog_version_uid": self.catalog_version_uid,
            "store_generation": self.store_generation,
            "expected_head_revision": self.expected_head_revision,
            "expected_head_hash": self.expected_head_hash,
            "preflight_inventory_hash": self.preflight_inventory_hash,
            "protected_source_catalog_hashes": [
                {"table": name, "sha256": value}
                for name, value in self.protected_source_catalog_hashes
            ],
            "table_counts": [
                {"table": name, "count": count} for name, count in self.table_counts
            ],
        }


def capture_saleslt_metadata(
    *,
    provider: Any = None,
    capture_id: str,
    captured_at: str,
) -> bytes:
    """Reject live capture until qualification and a separate read permit exist."""
    raise ImporterError("SOURCE_PROVIDER_UNAVAILABLE")


def import_request_hash(*, request_id: str, document: bytes,
                        binding: ExactTargetBinding) -> str:
    """Deterministic request hash bound to document, existing head and inventory."""
    try:
        if type(request_id) is not str or not _UUID.fullmatch(request_id):
            raise ValueError
    except (TypeError, ValueError):
        raise ImporterError("IMPORT_REQUEST_ID_INVALID") from None
    binding.validate()
    if type(document) is not bytes or not document or len(document) > MAX_CAPTURE_BYTES:
        raise ImporterError("IMPORT_DOCUMENT_INVALID")
    validate_catalog_import_document(document=document, binding=binding)
    request = {
        "domain": "source-catalog-import-request-v1",
        "request_id": request_id,
        "document_sha256": hashlib.sha256(document).hexdigest(),
        "target_binding": binding.document(),
    }
    return hashlib.sha256(canonical_json_bytes(request)).hexdigest()


def _document_metadata(value: Any, expected: type, *, allow_null: bool = False) -> None:
    if type(value) is not dict or set(value) != {"state", "value"}:
        raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
    state, raw = value["state"], value["value"]
    if state not in {"known", "unknown", "not-captured", "excluded", "unavailable"}:
        raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
    if state != "known":
        if raw is not None:
            raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
        return
    if raw is None:
        if not allow_null:
            raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
    elif expected is int:
        if type(raw) is not int or raw < 0:
            raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
    elif expected is bool:
        if type(raw) is not bool:
            raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
    elif expected is str:
        if (type(raw) is not str or not raw.strip() or len(raw) > 128
                or _SENSITIVE.search(raw)):
            raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")
    else:
        raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")


def _document_identity_metadata(value: Any) -> None:
    _document_metadata(value, str)
    if (value["state"] == "known"
            and (not _SAFE_ID.fullmatch(value["value"])
                 or _SENSITIVE.search(value["value"]))):
        raise ImporterError("IMPORT_DOCUMENT_METADATA_INVALID")


def _document_key_fact(fact: Any, column_names: set[str]) -> None:
    if (type(fact) is not dict or set(fact) != {
        "constraint_ref", "columns", "declaration_state", "constraint_state",
    }):
        raise ImporterError("IMPORT_DOCUMENT_KEY_INVALID")
    _document_identity_metadata(fact["constraint_ref"])
    _document_metadata(fact["constraint_state"], str)
    declaration = fact["declaration_state"]
    columns = fact["columns"]
    if (declaration not in {"declared", "unknown", "not-captured", "unavailable"}
            or type(columns) is not list
            or any(type(column) is not str or not _SAFE_COLUMN.fullmatch(column)
                   or _SENSITIVE.search(column) for column in columns)
            or len(columns) != len(set(columns))):
        raise ImporterError("IMPORT_DOCUMENT_KEY_INVALID")
    if declaration == "declared":
        if (not columns or fact["constraint_ref"]["state"] != "known"
                or fact["constraint_state"]["state"] != "known"
                or not set(columns) <= column_names):
            raise ImporterError("IMPORT_DOCUMENT_KEY_INVALID")
    elif columns:
        raise ImporterError("IMPORT_DOCUMENT_KEY_INVALID")


def _document_foreign_key(fact: Any, source_ref: str) -> None:
    fields = {
        "constraint_ref", "source_object_ref", "source_columns",
        "target_object_ref", "target_columns", "target_constraint_ref",
        "declaration_state", "constraint_state",
    }
    if type(fact) is not dict or set(fact) != fields:
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
    _document_identity_metadata(fact["constraint_ref"])
    _document_identity_metadata(fact["target_constraint_ref"])
    _document_metadata(fact["constraint_state"], str)
    declaration = fact["declaration_state"]
    source_columns, target_columns = fact["source_columns"], fact["target_columns"]
    target_ref = fact["target_object_ref"]
    if (declaration not in {"declared", "unknown", "not-captured", "unavailable"}
            or fact["source_object_ref"] != source_ref
            or type(target_ref) is not str or target_ref not in _IMPORTABLE_REFS
            or CANDIDATES_BY_REF[target_ref].source_ref
                != CANDIDATES_BY_REF[source_ref].source_ref
            or type(source_columns) is not list or type(target_columns) is not list
            or any(type(column) is not str or not _SAFE_COLUMN.fullmatch(column)
                   or _SENSITIVE.search(column)
                   for column in source_columns + target_columns)
            or len(source_columns) != len(set(source_columns))
            or len(target_columns) != len(set(target_columns))):
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
    if declaration == "declared":
        if (not source_columns or len(source_columns) != len(target_columns)
                or fact["constraint_ref"]["state"] != "known"
                or fact["constraint_state"]["state"] != "known"
                or fact["target_constraint_ref"]["state"] != "known"):
            raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
    elif source_columns or target_columns:
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")


def _expected_document_lineage() -> list[dict[str, Any]]:
    evidence_by_pair = {
        (source_ref, item.output_object_ref): (item.notebook_ref, item.notebook_digest)
        for item in verified_notebook_lineage()
        if item.evidence_state == "verified"
        for source_ref in item.input_object_refs
    }
    if set(evidence_by_pair) != _EXPECTED_LINEAGE_PAIRS:
        raise ImporterError("PINNED_LINEAGE_CONFIGURATION_INVALID")
    return [
        {
            "source_object_ref": source_ref,
            "output_object_ref": output_ref,
            "relation_kind": "notebook-derived-from",
            "evidence": {
                "notebook_ref": evidence_by_pair[(source_ref, output_ref)][0],
                "notebook_sha256": evidence_by_pair[(source_ref, output_ref)][1],
            },
            "completeness": "complete",
        }
        for source_ref, output_ref in sorted(_EXPECTED_LINEAGE_PAIRS)
    ]


def _validate_document_source_metadata(metadata: Any, object_ref_value: str) -> None:
    fields = {
        "source_ref", "object_ref", "schema_name", "object_name", "layer",
        "completeness", "admission", "object_kind", "columns", "primary_keys",
        "primary_key_capture_state", "unique_keys", "unique_key_capture_state",
        "foreign_keys", "foreign_key_capture_state", "foreign_key_eligibility",
        "lineage",
    }
    candidate = CANDIDATES_BY_REF.get(object_ref_value)
    if (candidate is None or type(metadata) is not dict or set(metadata) != fields
            or metadata["object_ref"] != object_ref_value
            or metadata["source_ref"] != candidate.source_ref
            or metadata["schema_name"] != candidate.schema_name
            or metadata["object_name"] != candidate.object_name
            or metadata["layer"] != candidate.layer
            or metadata["completeness"] != "complete"
            or metadata["admission"] != "admitted"):
        raise ImporterError("IMPORT_DOCUMENT_SOURCE_SCOPE_INVALID")

    kind = metadata["object_kind"]
    if (type(kind) is not dict or set(kind) != {"state", "value"}
            or kind["state"] != "known"
            or kind["value"] not in {"TABLE", "table", "BASE TABLE", "base table"}):
        raise ImporterError("IMPORT_DOCUMENT_SOURCE_SCOPE_INVALID")
    columns = metadata["columns"]
    if type(columns) is not list or not columns:
        raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INCOMPLETE")
    column_names: list[str] = []
    required_facets: tuple[tuple[str, type, bool], ...] = (
        ("native_type", str, False), ("nullable", bool, False),
        ("length", int, True), ("precision", int, True), ("scale", int, True),
        ("collation", str, True), ("character_semantics", str, True),
    )
    for column in columns:
        if (type(column) is not dict or set(column) != {
            "ordinal", "name", *(name for name, _, _ in required_facets),
        } or type(column["ordinal"]) is not int or column["ordinal"] < 1
                or type(column["name"]) is not str
                or not _SAFE_COLUMN.fullmatch(column["name"])
                or _SENSITIVE.search(column["name"])):
            raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INVALID")
        column_names.append(column["name"])
        for facet, expected, allow_null in required_facets:
            _document_metadata(column[facet], expected, allow_null=allow_null)
            if column[facet]["state"] != "known":
                raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INCOMPLETE")
        native_type = column["native_type"]["value"]
        native_match = _INTENT_NATIVE_TYPE.fullmatch(native_type)
        if (native_match is None
                or native_match.group(1).lower() not in _INTENT_SQL_TYPE_NAMES):
            raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INVALID")
        collation = column["collation"]["value"]
        if (collation is not None
                and _INTENT_COLLATION.fullmatch(collation) is None):
            raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INVALID")
        semantics = column["character_semantics"]["value"]
        if semantics is not None and semantics not in _INTENT_CHARACTER_SEMANTICS:
            raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INVALID")
    if (len(column_names) != len(set(name.casefold() for name in column_names))
            or [column["ordinal"] for column in columns] != list(range(1, len(columns) + 1))):
        raise ImporterError("IMPORT_DOCUMENT_COLUMNS_INVALID")
    column_set = set(column_names)

    all_key_refs: list[str] = []
    for key_field, state_field in (
        ("primary_keys", "primary_key_capture_state"),
        ("unique_keys", "unique_key_capture_state"),
    ):
        keys = metadata[key_field]
        if (type(keys) is not list or len(keys) > 64
                or metadata[state_field] != "complete"):
            raise ImporterError("IMPORT_DOCUMENT_KEY_INVENTORY_INCOMPLETE")
        refs: list[str] = []
        for fact in keys:
            _document_key_fact(fact, column_set)
            if fact["declaration_state"] != "declared":
                raise ImporterError("IMPORT_DOCUMENT_KEY_INVENTORY_INCOMPLETE")
            if fact["constraint_ref"]["state"] == "known":
                refs.append(fact["constraint_ref"]["value"])
                all_key_refs.append(fact["constraint_ref"]["value"])
        if len(refs) != len({ref.casefold() for ref in refs}):
            raise ImporterError("IMPORT_DOCUMENT_KEY_INVALID")
    if len(all_key_refs) != len({ref.casefold() for ref in all_key_refs}):
        raise ImporterError("IMPORT_DOCUMENT_KEY_INVALID")

    foreign_keys = metadata["foreign_keys"]
    if (type(foreign_keys) is not list or len(foreign_keys) > 256
            or metadata["foreign_key_capture_state"] != "complete"):
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVENTORY_INCOMPLETE")
    eligibility = metadata["foreign_key_eligibility"]
    if type(eligibility) is not list or len(eligibility) != len(foreign_keys):
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
    foreign_refs: list[str] = []
    for index, fact in enumerate(foreign_keys):
        _document_foreign_key(fact, object_ref_value)
        if fact["declaration_state"] != "declared":
            raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVENTORY_INCOMPLETE")
        if fact["constraint_ref"]["state"] == "known":
            foreign_refs.append(fact["constraint_ref"]["value"])
        supplied_eligibility = eligibility[index]
        if (type(supplied_eligibility) is not dict or set(supplied_eligibility) != {
            "constraint_ref", "target_object_ref", "target_constraint_ref",
            "source_columns", "target_columns", "eligibility",
        } or any(
            supplied_eligibility[key] != fact[key]
            for key in (
                "constraint_ref", "target_object_ref", "target_constraint_ref",
                "source_columns", "target_columns",
            )
        ) or supplied_eligibility["eligibility"] not in {"eligible", "unresolved"}):
            raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
    if len(foreign_refs) != len({ref.casefold() for ref in foreign_refs}):
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
    if any(
        column not in column_set
        for fact in foreign_keys if fact["declaration_state"] == "declared"
        for column in fact["source_columns"]
    ):
        raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")

    expected_links = sorted(
        (link for link in _expected_document_lineage()
         if object_ref_value in {link["source_object_ref"], link["output_object_ref"]}),
        key=lambda link: (link["output_object_ref"], link["source_object_ref"]),
    )
    if metadata["lineage"] != expected_links:
        raise ImporterError("IMPORT_DOCUMENT_LINEAGE_INVALID")


def _validate_document_provenance(provenance: Any) -> None:
    if type(provenance) is not dict or set(provenance) != {
        "captures", "mapping_evidence", "pinned_direct_lineage_count",
    } or provenance["pinned_direct_lineage_count"] != 14:
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
    captures = provenance["captures"]
    if type(captures) is not list or not 1 <= len(captures) <= 2:
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
    seen_sources: set[str] = set()
    for capture in captures:
        if type(capture) is not dict or set(capture) != {
            "capture_id", "source_ref", "source_scope", "captured_at",
            "capture_contract", "capture_method", "capture_tool_version",
            "completeness", "input_sha256",
        }:
            raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
        source_ref = capture["source_ref"]
        if (type(source_ref) is not str
                or source_ref not in {SALES_SOURCE, LAKEHOUSE_SOURCE}
                or capture["source_scope"] != source_ref
                or source_ref in seen_sources
                or type(capture["capture_id"]) is not str
                or not _UUID.fullmatch(capture["capture_id"])
                or capture["capture_contract"] != "source-capture-2.0.0"
                or capture["completeness"] != "complete"
                or type(capture["input_sha256"]) is not str
                or not _SHA256.fullmatch(capture["input_sha256"])
                or type(capture["captured_at"]) is not str
                or not re.fullmatch(
                    r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z",
                    capture["captured_at"],
                )
                or type(capture["capture_method"]) is not str
                or not capture["capture_method"].strip()
                or _SENSITIVE.search(capture["capture_method"])
                or type(capture["capture_tool_version"]) is not str
                or not capture["capture_tool_version"].strip()
                or _SENSITIVE.search(capture["capture_tool_version"])):
            raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
        try:
            datetime.fromisoformat(capture["captured_at"].replace("Z", "+00:00"))
        except ValueError:
            raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID") from None
        seen_sources.add(source_ref)
    if seen_sources != {SALES_SOURCE, LAKEHOUSE_SOURCE}:
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
    evidence = provenance["mapping_evidence"]
    if type(evidence) is not dict or set(evidence) != {
        "mapping_contract", "input_sha256", "notebooks",
    } or evidence["mapping_contract"] != MAPPING_EVIDENCE_CONTRACT:
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
    if (type(evidence["input_sha256"]) is not str
            or not _SHA256.fullmatch(evidence["input_sha256"])
            or type(evidence["notebooks"]) is not list):
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")
    try:
        notebooks = _parse_mapping_evidence(canonical_json_bytes({
            "mapping_contract": evidence["mapping_contract"],
            "notebooks": evidence["notebooks"],
        }))
    except ImportIntentError:
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID") from None
    if (list(notebooks) != evidence["notebooks"]
            or list(_expected_links(notebooks)) != _expected_document_lineage()):
        raise ImporterError("IMPORT_DOCUMENT_PROVENANCE_INVALID")


def _validate_catalog_import_document(
    *, document: bytes, binding: ExactTargetBinding,
) -> dict[str, Any]:
    """Strictly validate the complete artifact at every request/write boundary."""
    binding.validate()
    parsed = _strict_json_object(document, "IMPORT_DOCUMENT_INVALID")
    if canonical_json_bytes(parsed) != document:
        raise ImporterError("IMPORT_DOCUMENT_INVALID")
    required = {
        "contract", "source_intent_sha256", "semantic_manifest_sha256",
        "objects", "lineage", "provenance", "target_binding",
    }
    if (set(parsed) != required or parsed["contract"] != IMPORT_DOCUMENT_CONTRACT
            or parsed["target_binding"] != binding.document()
            or any(type(parsed[key]) is not str or not _SHA256.fullmatch(parsed[key])
                   for key in ("source_intent_sha256", "semantic_manifest_sha256"))):
        raise ImporterError("IMPORT_DOCUMENT_INVALID")

    objects = parsed["objects"]
    if (type(objects) is not list or len(objects) != len(_IMPORTABLE_REFS)
            or [item.get("object_ref") if type(item) is dict else None for item in objects]
                != sorted(_IMPORTABLE_REFS)):
        raise ImporterError("IMPORT_DOCUMENT_SOURCE_SCOPE_INVALID")
    document_mappings: dict[str, dict[str, Any]] = {}
    for item in objects:
        if type(item) is not dict or set(item) != {
            "object_ref", "catalog_definition_id", "description", "grain",
            "source_mapping", "source_metadata",
        }:
            raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")
        ref = item["object_ref"]
        _validate_document_source_metadata(item["source_metadata"], ref)
        if (type(item["catalog_definition_id"]) is not str
                or not _SAFE_ID.fullmatch(item["catalog_definition_id"])
                or _SENSITIVE.search(item["catalog_definition_id"])
                or type(item["description"]) is not str
                or not item["description"].strip()
                or len(item["description"].encode("utf-8")) > MAX_DESCRIPTION_BYTES
                or _SENSITIVE.search(item["description"])
                or type(item["grain"]) is not str or not item["grain"].strip()
                or len(item["grain"].encode("utf-8")) > MAX_DESCRIPTION_BYTES
                or _SENSITIVE.search(item["grain"])):
            raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")
        source_mapping = item["source_mapping"]
        candidate = CANDIDATES_BY_REF[ref]
        if (type(source_mapping) is not dict or set(source_mapping) != {
            "source_ref", "schema_name", "object_name", "columns",
        } or source_mapping["source_ref"] != candidate.source_ref
                or source_mapping["schema_name"] != candidate.schema_name
                or source_mapping["object_name"] != candidate.object_name
                or type(source_mapping["columns"]) is not list):
            raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")
        source_columns = [
            column["name"] for column in item["source_metadata"]["columns"]
        ]
        mapped: list[str] = []
        for mapping in source_mapping["columns"]:
            if (type(mapping) is not dict or set(mapping) != {
                "source_column", "target_property_id",
            } or type(mapping["source_column"]) is not str
                    or type(mapping["target_property_id"]) is not str
                    or not _SAFE_ID.fullmatch(mapping["target_property_id"])
                    or _SENSITIVE.search(mapping["target_property_id"])):
                raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")
            mapped.append(mapping["source_column"])
        if (set(mapped) != set(source_columns)
                or len(mapped) != len(set(mapped))):
            raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")
        document_mappings[ref] = {
            key: item[key] for key in (
                "object_ref", "catalog_definition_id", "description", "grain",
                "source_mapping",
            )
        }
    semantic_ids = [item["catalog_definition_id"] for item in objects]
    if len(semantic_ids) != len(set(semantic_ids)):
        raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")
    normalized_semantic_manifest = {
        "contract": SEMANTIC_MANIFEST_CONTRACT,
        "mappings": [
            document_mappings[ref] for ref in sorted(_IMPORTABLE_REFS)
        ],
    }
    if hashlib.sha256(canonical_json_bytes(normalized_semantic_manifest)).hexdigest() \
            != parsed["semantic_manifest_sha256"]:
        raise ImporterError("IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID")

    if parsed["lineage"] != _expected_document_lineage():
        raise ImporterError("IMPORT_DOCUMENT_LINEAGE_INVALID")
    _validate_document_provenance(parsed["provenance"])

    # Foreign-key resolution can only be proven for targets represented in
    # this exact import scope. Validate those edges against the captured keys.
    by_ref = {item["object_ref"]: item["source_metadata"] for item in objects}
    for ref, metadata in by_ref.items():
        expected_eligibility = []
        for fact in metadata["foreign_keys"]:
            eligible = False
            target = by_ref.get(fact["target_object_ref"])
            if target is not None and fact["declaration_state"] == "declared":
                eligible = any(
                    key["declaration_state"] == "declared"
                    and key["constraint_ref"] == fact["target_constraint_ref"]
                    and key["constraint_state"]["state"] == "known"
                    and key["columns"] == fact["target_columns"]
                    for key in target["primary_keys"] + target["unique_keys"]
                )
            expected_eligibility.append({
                "constraint_ref": fact["constraint_ref"],
                "target_object_ref": fact["target_object_ref"],
                "target_constraint_ref": fact["target_constraint_ref"],
                "source_columns": fact["source_columns"],
                "target_columns": fact["target_columns"],
                "eligibility": "eligible" if eligible else "unresolved",
            })
            if not eligible:
                raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")
        if metadata["foreign_key_eligibility"] != expected_eligibility:
            raise ImporterError("IMPORT_DOCUMENT_FOREIGN_KEY_INVALID")

    return parsed


def validate_catalog_import_document(
    *, document: bytes, binding: ExactTargetBinding,
) -> dict[str, Any]:
    """Translate malformed/unexpected payload shapes to a fixed validation error."""
    try:
        return _validate_catalog_import_document(document=document, binding=binding)
    except ImporterError:
        raise
    except Exception:
        raise ImporterError("IMPORT_DOCUMENT_INVALID") from None


def _validate_receipt(
    receipt_bytes: bytes,
    *,
    request_id: str,
    request_hash: str,
    document: bytes,
    binding: ExactTargetBinding,
) -> tuple[dict[str, Any], str]:
    receipt = _strict_json_object(receipt_bytes, "IMPORT_RECEIPT_INVALID")
    if canonical_json_bytes(receipt) != receipt_bytes:
        raise ImporterError("IMPORT_RECEIPT_INVALID")
    required = {
        "contract", "request_id", "request_hash", "artifact_sha256",
        "target_ref", "catalog_uid", "catalog_version_uid", "store_generation",
        "prior_head_revision", "resulting_head_revision", "prior_head_hash",
        "resulting_head_hash", "prior_provenance_hash", "resulting_provenance_hash",
        "change_seq", "audit_hash", "result_hash",
    }
    if set(receipt) != required or receipt["contract"] != "source-catalog-import-receipt-1.0.0":
        raise ImporterError("IMPORT_RECEIPT_INVALID")
    expected = {
        "request_id": request_id,
        "request_hash": request_hash,
        "artifact_sha256": hashlib.sha256(document).hexdigest(),
        "target_ref": binding.target_ref,
        "catalog_uid": binding.catalog_uid,
        "catalog_version_uid": binding.catalog_version_uid,
        "store_generation": binding.store_generation,
        "prior_head_revision": binding.expected_head_revision,
        "prior_head_hash": binding.expected_head_hash,
    }
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise ImporterError("IMPORT_RECEIPT_BINDING_MISMATCH")
    if (type(receipt["prior_head_revision"]) is not int
            or type(receipt["resulting_head_revision"]) is not int
            or receipt["resulting_head_revision"] != binding.expected_head_revision + 1
            or type(receipt["change_seq"]) is not int
            or receipt["change_seq"] != receipt["resulting_head_revision"]
            or receipt["resulting_head_hash"] != receipt["artifact_sha256"]):
        raise ImporterError("IMPORT_RECEIPT_INVALID")
    for key in (
        "resulting_head_hash", "prior_provenance_hash", "resulting_provenance_hash",
        "audit_hash", "result_hash",
    ):
        if type(receipt[key]) is not str or not _SHA256.fullmatch(receipt[key]):
            raise ImporterError("IMPORT_RECEIPT_INVALID")
    audit_payload = {
        "domain": "source-catalog-import-audit-v1",
        "request_id": request_id,
        "request_hash": request_hash,
        "artifact_sha256": hashlib.sha256(document).hexdigest(),
        "target_ref": binding.target_ref,
        "catalog_uid": binding.catalog_uid,
        "catalog_version_uid": binding.catalog_version_uid,
        "store_generation": binding.store_generation,
        "prior_head_revision": receipt["prior_head_revision"],
        "resulting_head_revision": receipt["resulting_head_revision"],
        "prior_head_hash": receipt["prior_head_hash"],
        "resulting_head_hash": receipt["resulting_head_hash"],
        "prior_provenance_hash": receipt["prior_provenance_hash"],
        "resulting_provenance_hash": receipt["resulting_provenance_hash"],
        "change_seq": receipt["change_seq"],
    }
    expected_audit_hash = hashlib.sha256(canonical_json_bytes(audit_payload)).hexdigest()
    if receipt["audit_hash"] != expected_audit_hash:
        raise ImporterError("IMPORT_AUDIT_HASH_MISMATCH")
    result_payload = {key: value for key, value in receipt.items() if key != "result_hash"}
    expected_result_hash = hashlib.sha256(
        b"source-catalog-import-result-v1" + canonical_json_bytes(result_payload)
    ).hexdigest()
    if receipt["result_hash"] != expected_result_hash:
        raise ImporterError("IMPORT_RECEIPT_HASH_MISMATCH")
    return receipt, expected_result_hash


def _strict_json_object(raw: bytes, code: str) -> dict[str, Any]:
    if type(raw) is not bytes or not raw or len(raw) > MAX_CAPTURE_BYTES:
        raise ImporterError(code)
    try:
        def pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            value: dict[str, Any] = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError
                value[key] = item
            return value
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    except (UnicodeError, ValueError, RecursionError):
        raise ImporterError(code) from None
    if type(value) is not dict:
        raise ImporterError(code)
    return value


@dataclass(frozen=True)
class ImportMigrationAssessment:
    artifact_sha256: str
    manifest_sha256: str
    execution_permitted: bool = False


def check_import_migration_artifact(
    *, sql_bytes: bytes, manifest_bytes: bytes,
) -> ImportMigrationAssessment:
    """Checksum authored metadata DDL and manifest without executing or loading it."""
    if (type(sql_bytes) is not bytes or not 0 < len(sql_bytes) <= MAX_CAPTURE_BYTES
            or hashlib.sha256(sql_bytes).hexdigest() != IMPORT_MIGRATION_SHA256):
        raise ImporterError("IMPORT_MIGRATION_ARTIFACT_INVALID")
    manifest = _strict_json_object(manifest_bytes, "IMPORT_MIGRATION_MANIFEST_INVALID")
    expected = {
        "manifest_version": "1",
        "migration_id": "source-catalog-import-2.0.0",
        "artifact": IMPORT_MIGRATION_NAME,
        "artifact_sha256": IMPORT_MIGRATION_SHA256,
        "artifact_kind": "additive-independent-metadata-catalog-extension",
        "from_physical_schema": "i2-direct-dependency-1",
        "to_physical_schema": "i2-direct-dependency-1+source-catalog-import-2",
        "catalog_schema_version": "2.0.0",
        "physical_schema_changed": True,
        "i2_tables_altered": False,
        "execution_permitted": False,
        "activation_permitted": False,
        "source_reader_default_enabled": False,
        "target_writer_default_enabled": False,
        "authority_provider_available": False,
        "store_state_seeded": False,
        "metadata_head_seeded": False,
        "demo_cleanup_included": False,
        "protected_source_catalog_tables_altered": False,
        "mock_import_or_29_table_initializer_repurposed": False,
        "routine_deployment": "not-supplied",
        "recovery_qualification": "not-supplied",
        "transaction_qualification": "not-supplied",
        "preflight": {
            "full_inventory_comparison_required": True,
            "table_counts_status": "UNVERIFIED",
            "protected_byte_snapshots_required": True,
            "protected_byte_snapshot_status": "UNVERIFIED",
            "existing_metadata_catalog_version_generation_head_binding_required": True,
            "metadata_head_bootstrap_permitted": False,
            "expected_counts": [{"table": name, "count": count} for name, count in _EXPECTED_COUNTS],
            "all_other_listed_existing_tables": 0,
        },
        "new_tables": [
            "ontology_catalog_import.MetadataCatalogHead",
            "ontology_catalog_import.MetadataCatalogRevision",
            "ontology_catalog_import.MetadataCatalogChange",
            "ontology_catalog_import.ArtifactRevision",
            "ontology_catalog_import.CommitReceipt",
            "ontology_catalog_import.UnknownImportFence",
        ],
        "idempotency": "exact-request-id-and-hash-receipt",
        "unknown_commit_or_ddl_outcome": "durable-authority-and-metadata-fence-no-blind-retry",
        "legacy_i2_write_tables": [],
        "protected_source_catalog_tables_write_targets": False,
        "catalog_or_generation_bootstrap": False,
        "drop_repair_or_bootstrap": False,
    }
    if canonical_json_bytes(manifest) != canonical_json_bytes(expected):
        raise ImporterError("IMPORT_MIGRATION_MANIFEST_INVALID")
    return ImportMigrationAssessment(
        artifact_sha256=IMPORT_MIGRATION_SHA256,
        manifest_sha256=hashlib.sha256(canonical_json_bytes(manifest)).hexdigest(),
    )


def build_catalog_import_document(
    *,
    intent: ImportIntent,
    semantic_manifest_bytes: bytes | None = None,
    target_binding: ExactTargetBinding | None = None,
) -> tuple[bytes, str]:
    """Compose the validator result with explicit semantics and a pinned head.

    No ontology IDs, descriptions, grain, or source-to-property mappings are
    inferred. The semantic manifest must cover exactly the admitted import
    objects; unrelated Silver candidates can never be promoted into it.
    """
    if target_binding is None:
        raise ImporterError("TARGET_BINDING_ABSENT")
    if semantic_manifest_bytes is None:
        raise ImporterError("SEMANTIC_MANIFEST_ABSENT")
    target_binding.validate()
    semantic = _strict_json_object(semantic_manifest_bytes, "SEMANTIC_MANIFEST_INVALID")
    if canonical_json_bytes(semantic) != semantic_manifest_bytes:
        raise ImporterError("SEMANTIC_MANIFEST_INVALID")
    if set(semantic) != {"contract", "mappings"} or semantic["contract"] != SEMANTIC_MANIFEST_CONTRACT:
        raise ImporterError("SEMANTIC_MANIFEST_INVALID")
    mappings = semantic["mappings"]
    if type(mappings) is not list or len(mappings) != len(_IMPORTABLE_REFS):
        raise ImporterError("SEMANTIC_MAPPING_SCOPE_MISMATCH")
    parsed_mappings: dict[str, dict[str, Any]] = {}
    semantic_ids: set[str] = set()
    for mapping in mappings:
        if type(mapping) is not dict or set(mapping) != {
            "object_ref", "catalog_definition_id", "description", "grain", "source_mapping",
        }:
            raise ImporterError("SEMANTIC_MANIFEST_INVALID")
        ref = mapping["object_ref"]
        semantic_id = mapping["catalog_definition_id"]
        if (type(ref) is not str or ref not in _IMPORTABLE_REFS
                or type(semantic_id) is not str or not _SAFE_ID.fullmatch(semantic_id)
                or _SENSITIVE.search(semantic_id)):
            raise ImporterError("SEMANTIC_MAPPING_SCOPE_MISMATCH")
        if semantic_id in semantic_ids:
            raise ImporterError("SEMANTIC_DEFINITION_ID_DUPLICATE")
        semantic_ids.add(semantic_id)
        for text, code in ((mapping["description"], "SEMANTIC_DESCRIPTION_REQUIRED"),
                           (mapping["grain"], "SEMANTIC_GRAIN_REQUIRED")):
            if (type(text) is not str or not text.strip() or len(text.encode("utf-8")) > MAX_DESCRIPTION_BYTES
                    or _SENSITIVE.search(text)):
                raise ImporterError(code)
        source_mapping = mapping["source_mapping"]
        if (type(source_mapping) is not dict or set(source_mapping) != {
            "source_ref", "schema_name", "object_name", "columns",
        } or type(source_mapping["columns"]) is not list):
            raise ImporterError("SEMANTIC_SOURCE_MAPPING_REQUIRED")
        parsed_mappings[ref] = mapping
    if set(parsed_mappings) != _IMPORTABLE_REFS:
        raise ImporterError("SEMANTIC_MAPPING_SCOPE_MISMATCH")

    source_document = intent.document
    if canonical_json_bytes(source_document) != intent.canonical_bytes:
        raise ImporterError("SOURCE_INTENT_INVALID")
    if source_document.get("contract") != "source-catalog-import-intent-1.0.0":
        raise ImporterError("SOURCE_INTENT_INVALID")
    if source_document.get("outcome") != "candidate-prepared":
        raise ImporterError("SOURCE_CAPTURE_NOT_READY")
    lineage = source_document.get("lineage")
    if (type(lineage) is not list or len(lineage) != 14
            or any(type(item) is not dict for item in lineage)
            or {
                (item.get("source_object_ref"), item.get("output_object_ref"))
                for item in lineage
            } != _EXPECTED_LINEAGE_PAIRS):
        raise ImporterError("PINNED_LINEAGE_INCOMPLETE")
    raw_candidates = source_document.get("candidate_objects")
    if type(raw_candidates) is not list or len(raw_candidates) != len(ALL_CANDIDATE_REFS):
        raise ImporterError("SOURCE_INVENTORY_INCOMPLETE")
    if any(type(item) is not dict or type(item.get("object_ref")) is not str
           for item in raw_candidates):
        raise ImporterError("SOURCE_INVENTORY_INCOMPLETE")
    candidates = {
        item["object_ref"]: item for item in raw_candidates
    }
    if set(candidates) != set(ALL_CANDIDATE_REFS):
        raise ImporterError("SOURCE_INVENTORY_INCOMPLETE")
    pinned_silver_refs = {
        source_ref for source_ref, _ in _EXPECTED_LINEAGE_PAIRS
    }
    if any(
        item.get("layer") == "silver"
        and item.get("admission") == "admitted"
        and ref not in pinned_silver_refs
        for ref, item in candidates.items()
    ):
        raise ImporterError("UNPINNED_SILVER_CANDIDATE_ADMITTED")
    if any(candidates[ref].get("admission") != "admitted" for ref in _IMPORTABLE_REFS):
        raise ImporterError("SOURCE_INVENTORY_INCOMPLETE")
    for ref, mapping in parsed_mappings.items():
        candidate = candidates[ref]
        if any(key not in candidate for key in ("source_ref", "schema_name", "object_name", "columns")):
            raise ImporterError("SOURCE_INVENTORY_INCOMPLETE")
        expected_identity = {
            "source_ref": candidate["source_ref"],
            "schema_name": candidate["schema_name"],
            "object_name": candidate["object_name"],
        }
        source_mapping = mapping["source_mapping"]
        if any(source_mapping[key] != value for key, value in expected_identity.items()):
            raise ImporterError("SEMANTIC_SOURCE_MAPPING_MISMATCH")
        source_columns = {column["name"] for column in candidate["columns"]}
        column_maps = source_mapping["columns"]
        if len(column_maps) != len(source_columns):
            raise ImporterError("SEMANTIC_SOURCE_MAPPING_INCOMPLETE")
        mapped: set[str] = set()
        for column_map in column_maps:
            if (type(column_map) is not dict
                    or set(column_map) != {"source_column", "target_property_id"}
                    or type(column_map["source_column"]) is not str
                    or type(column_map["target_property_id"]) is not str
                    or not _SAFE_ID.fullmatch(column_map["target_property_id"])
                    or _SENSITIVE.search(column_map["target_property_id"])):
                raise ImporterError("SEMANTIC_SOURCE_MAPPING_INVALID")
            column_name = column_map["source_column"]
            if column_name not in source_columns or column_name in mapped:
                raise ImporterError("SEMANTIC_SOURCE_MAPPING_MISMATCH")
            mapped.add(column_name)
        if mapped != source_columns:
            raise ImporterError("SEMANTIC_SOURCE_MAPPING_INCOMPLETE")

    normalized_semantic_manifest = {
        "contract": SEMANTIC_MANIFEST_CONTRACT,
        "mappings": [
            parsed_mappings[ref] for ref in sorted(_IMPORTABLE_REFS)
        ],
    }
    payload = {
        "contract": IMPORT_DOCUMENT_CONTRACT,
        "source_intent_sha256": hashlib.sha256(intent.canonical_bytes).hexdigest(),
        "semantic_manifest_sha256": hashlib.sha256(
            canonical_json_bytes(normalized_semantic_manifest)
        ).hexdigest(),
        "objects": [
            {
                **parsed_mappings[ref],
                "source_metadata": candidates[ref],
            }
            for ref in sorted(_IMPORTABLE_REFS)
        ],
        "lineage": lineage,
        "provenance": source_document["provenance"],
        "target_binding": target_binding.document(),
    }
    encoded = canonical_json_bytes(payload)
    if len(encoded) > MAX_CAPTURE_BYTES:
        raise ImporterError("IMPORT_DOCUMENT_TOO_LARGE")
    validate_catalog_import_document(document=encoded, binding=target_binding)
    return encoded, hashlib.sha256(encoded).hexdigest()


class CatalogImportAuthority(Protocol):
    """Independent prepare/ack/witness/abort contract; never AF2 allowlist."""

    def verify_qualification(self) -> "AuthorityQualification | None": ...
    def prepare(self, *, request_id: str, request_hash: str, intent: bytes) -> str: ...
    def acknowledge(self, *, ticket: str, result_hash: str) -> bool: ...
    def witness(self, *, ticket: str, result_hash: str) -> bool: ...
    def abort(self, *, ticket: str, reason_code: str) -> bool: ...
    def unknown(self, *, ticket: str | None, request_hash: str) -> None: ...


class UnavailableCatalogImportAuthority:
    """AF2 is closed to ontology actions; this adapter cannot prepare."""

    def verify_qualification(self) -> "AuthorityQualification | None":
        return None

    def prepare(self, *, request_id: str, request_hash: str, intent: bytes) -> str:
        raise ImporterError("AUTHORITY_PROVIDER_UNAVAILABLE")

    def acknowledge(self, *, ticket: str, result_hash: str) -> bool:
        return False

    def witness(self, *, ticket: str, result_hash: str) -> bool:
        return False

    def abort(self, *, ticket: str, reason_code: str) -> bool:
        return False

    def unknown(self, *, ticket: str | None, request_hash: str) -> None:
        return None


class TargetImportTransaction(Protocol):
    """Transaction-owning immutable target routine supplied by qualification."""

    def __enter__(self) -> "TargetImportTransaction": ...
    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool: ...
    @property
    def rollback_confirmed(self) -> bool: ...
    def verify_target_identity(self, binding: ExactTargetBinding) -> None: ...
    def verify_invariant_preflight(self, binding: ExactTargetBinding) -> None: ...
    def verify_mutable_baseline(self, binding: ExactTargetBinding) -> None: ...
    def lookup_receipt(self, request_id: str, request_hash: str) -> bytes | None: ...
    def verify_expected_head(self, binding: ExactTargetBinding) -> None: ...
    def compare_and_append(self, *, binding: ExactTargetBinding, document: bytes,
                           request_id: str, request_hash: str) -> bytes: ...
    def readback_exact(self, *, binding: ExactTargetBinding, request_id: str,
                       request_hash: str) -> bytes: ...


class TargetImportRepository(Protocol):
    def verify_qualification(self, binding: ExactTargetBinding) -> "ImportQualification": ...
    def transaction(self) -> AbstractContextManager[TargetImportTransaction]: ...
    def fence_unknown(
        self, *, binding: ExactTargetBinding, request_id: str,
        request_hash: str, reason_code: str,
    ) -> None: ...


class UnavailableTargetImportRepository:
    """No connection profile or routine provider is installed."""

    def verify_qualification(self, binding: ExactTargetBinding) -> "ImportQualification":
        raise ImporterError("TARGET_REPOSITORY_UNAVAILABLE")

    def transaction(self) -> AbstractContextManager[TargetImportTransaction]:
        raise ImporterError("TARGET_REPOSITORY_UNAVAILABLE")


@dataclass(frozen=True)
class AuthorityQualification:
    """Distinct, independently established import authority; not AF2 policy."""

    genesis_verified: bool
    provider_verified: bool
    current_policy_allows_import: bool
    prepare_ack_witness_abort_unknown_durable: bool
    independent_of_af2_closed_action_allowlist: bool

    def validate(self) -> None:
        for name, value in self.__dict__.items():
            if type(value) is not bool or value is not True:
                raise ImporterError(f"AUTHORITY_QUALIFICATION_MISSING_{name.upper()}")


@dataclass(frozen=True)
class ImportQualification:
    """Externally verified preconditions; none are inferred from row counts."""

    government_source_profile: bool
    government_target_profile: bool
    source_obo: bool
    target_obo: bool
    source_odbc: bool
    target_odbc: bool
    exact_existing_target_binding: bool
    complete_preflight_and_protected_snapshots: bool
    additive_migration_qualified: bool
    transaction_boundary_qualified: bool
    recovery_qualified: bool

    def validate(self) -> None:
        for name, value in self.__dict__.items():
            if type(value) is not bool or value is not True:
                raise ImporterError(f"IMPORT_QUALIFICATION_MISSING_{name.upper()}")


def commit_catalog_import(
    *,
    request_id: str,
    request_hash: str,
    document: bytes,
    binding: ExactTargetBinding | None = None,
    repository: TargetImportRepository | None = None,
    authority: CatalogImportAuthority | None = None,
) -> bytes:
    """Default-off transaction coordinator for a future qualified repository.

    The installed defaults reject before target connection. A qualified
    transaction provider must atomically own protected inventory comparison,
    exact-head CAS, immutable artifact/revision state, receipt/audit append and
    exact readback. Unknown commit outcomes are fenced, never retried.
    """
    if binding is None:
        raise ImporterError("TARGET_BINDING_ABSENT")
    binding.validate()
    try:
        if type(request_id) is not str or not _UUID.fullmatch(request_id):
            raise ValueError
    except (TypeError, ValueError):
        raise ImporterError("IMPORT_REQUEST_ID_INVALID") from None
    if type(request_hash) is not str or not _SHA256.fullmatch(request_hash):
        raise ImporterError("IMPORT_REQUEST_HASH_INVALID")
    if type(document) is not bytes or not document:
        raise ImporterError("IMPORT_DOCUMENT_INVALID")
    if import_request_hash(request_id=request_id, document=document, binding=binding) != request_hash:
        raise ImporterError("IMPORT_REQUEST_HASH_MISMATCH")

    if authority is None:
        authority = UnavailableCatalogImportAuthority()
    try:
        authority_qualification = authority.verify_qualification()
        if type(authority_qualification) is not AuthorityQualification:
            raise ImporterError("AUTHORITY_ONTOLOGY_ACTIONS_CLOSED")
        authority_qualification.validate()
    except ImporterError:
        raise
    except Exception:
        raise ImporterError("AUTHORITY_PROVIDER_UNAVAILABLE") from None
    if repository is None:
        raise ImporterError("TARGET_REPOSITORY_UNAVAILABLE")
    try:
        qualification = repository.verify_qualification(binding)
        if type(qualification) is not ImportQualification:
            raise ImporterError("TARGET_QUALIFICATION_UNAVAILABLE")
        qualification.validate()
    except ImporterError:
        raise
    except Exception:
        raise ImporterError("TARGET_QUALIFICATION_UNAVAILABLE") from None

    ticket: str | None = None
    transaction: TargetImportTransaction | None = None

    def fence_unknown() -> None:
        try:
            authority.unknown(ticket=ticket, request_hash=request_hash)
        except Exception:
            pass
        if repository is not None:
            try:
                repository.fence_unknown(
                    binding=binding, request_id=request_id, request_hash=request_hash,
                    reason_code="IMPORT_COMMIT_OUTCOME_UNKNOWN",
                )
            except Exception:
                pass

    try:
        prepared_ticket = authority.prepare(
            request_id=request_id, request_hash=request_hash, intent=document,
        )
        if type(prepared_ticket) is not str or not prepared_ticket or len(prepared_ticket) > 256:
            raise ImporterError("AUTHORITY_PREPARE_RESULT_INVALID")
        ticket = prepared_ticket
        with repository.transaction() as transaction:
            transaction.verify_target_identity(binding)
            transaction.verify_invariant_preflight(binding)
            receipt = transaction.lookup_receipt(request_id, request_hash)
            if receipt is not None:
                if type(receipt) is not bytes:
                    raise ImporterError("IMPORT_RECEIPT_INVALID")
                try:
                    _, result_hash = _validate_receipt(
                        receipt, request_id=request_id, request_hash=request_hash,
                        document=document, binding=binding,
                    )
                    readback = transaction.readback_exact(
                        binding=binding, request_id=request_id, request_hash=request_hash,
                    )
                    if readback != receipt:
                        raise ImporterError("IMPORT_READBACK_MISMATCH")
                    result = receipt
                except ImporterError:
                    # A receipt is a replay only after exact validation and
                    # readback. Every other outcome is a first-commit attempt
                    # and must prove the original mutable baseline.
                    transaction.verify_mutable_baseline(binding)
                    raise
            else:
                transaction.verify_mutable_baseline(binding)
                transaction.verify_expected_head(binding)
                result = transaction.compare_and_append(
                    binding=binding, document=document,
                    request_id=request_id, request_hash=request_hash,
                )
                if type(result) is not bytes:
                    raise ImporterError("IMPORT_RECEIPT_INVALID")
                _, result_hash = _validate_receipt(
                    result, request_id=request_id, request_hash=request_hash,
                    document=document, binding=binding,
                )
                readback = transaction.readback_exact(
                    binding=binding, request_id=request_id, request_hash=request_hash,
                )
                if readback != result:
                    raise ImporterError("IMPORT_READBACK_MISMATCH")
        if not authority.acknowledge(ticket=ticket, result_hash=result_hash):
            raise ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN")
        if not authority.witness(ticket=ticket, result_hash=result_hash):
            raise ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN")
        return result
    except ImporterError:
        if ticket is None:
            fence_unknown()
            raise ImporterError("AUTHORITY_PREPARE_OUTCOME_UNKNOWN") from None
        rollback_confirmed = False
        try:
            rollback_confirmed = (
                transaction is not None and transaction.rollback_confirmed is True
            )
        except Exception:
            rollback_confirmed = False
        if rollback_confirmed:
            try:
                if authority.abort(ticket=ticket, reason_code="IMPORT_ABORTED"):
                    raise
            except ImporterError:
                raise
            except Exception:
                pass
        fence_unknown()
        if rollback_confirmed:
            raise ImporterError("IMPORT_ABORT_OUTCOME_UNKNOWN") from None
        raise ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN") from None
    except Exception:
        fence_unknown()
        raise ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN") from None


def prepare_source_catalog_import(
    *,
    capture_documents: tuple[bytes, ...],
    lineage_evidence_document: bytes,
    semantic_manifest_bytes: bytes | None = None,
    target_binding: ExactTargetBinding | None = None,
) -> tuple[ImportIntent, bytes, str]:
    """Source capture → unchanged PR #111 validator → readiness → document."""
    try:
        evidence = prepare_offline_evidence(capture_documents, lineage_evidence_document)
        prepared = build_catalog_import_document(
            intent=evidence.intent,
            semantic_manifest_bytes=semantic_manifest_bytes,
            target_binding=target_binding,
        )
        return evidence.intent, prepared[0], prepared[1]
    except ImportReadinessError as exc:
        raise ImporterError(exc.code) from None
    except (ValueError, TypeError) as exc:
        code = getattr(exc, "code", "SOURCE_INTENT_INVALID")
        if type(code) is not str or not re.fullmatch(r"[A-Z0-9_]{1,96}", code):
            code = "SOURCE_INTENT_INVALID"
        raise ImporterError(code) from None
