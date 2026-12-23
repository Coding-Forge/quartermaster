"""Build definition-only property fragments from validated source captures.

This is a bounded offline drafting step, not a catalog/import implementation.
It maps source-declared column types and nullability into catalog property
fields. It deliberately does not choose entity keys, business semantics,
relationships, source bindings, calculation classifications, or governance.
"""

from __future__ import annotations

from hashlib import sha256
import re
from typing import Any

import lakehouse_metadata_reader as lakehouse
import source_catalog_import_intent as intent
from source_catalog import CANDIDATES_BY_REF, SourceCapture, SourceCatalogError, parse_strict_json


_SQL_TYPE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)(?:\(([0-9]{1,5}|max)"
    r"(?:, ?([0-9]{1,5}))?\))?$",
    re.IGNORECASE,
)
_SQL_TO_CATALOG_TYPE = {
    "bigint": "integer",
    "int": "integer",
    "smallint": "integer",
    "tinyint": "integer",
    "decimal": "number",
    "numeric": "number",
    "money": "number",
    "smallmoney": "number",
    "float": "number",
    "real": "number",
    "bit": "boolean",
    "date": "date",
    "datetime": "date-time",
    "datetime2": "date-time",
    "smalldatetime": "date-time",
    "datetimeoffset": "date-time",
    "char": "string",
    "varchar": "string",
    "nchar": "string",
    "nvarchar": "string",
    "text": "string",
    "ntext": "string",
    "sysname": "string",
    "uniqueidentifier": "string",
}
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}\Z", re.ASCII)


class SourceCatalogDraftError(ValueError):
    """Fixed diagnostic for an unavailable or unsupported property fragment."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise SourceCatalogDraftError(code)


def _catalog_type(native_type: str) -> str:
    match = _SQL_TYPE.fullmatch(native_type)
    _require(match is not None, "unsupported-native-type")
    base = match.group(1).casefold()
    first, second = match.group(2), match.group(3)
    if first is not None:
        if base in {"char", "varchar", "nchar", "nvarchar"}:
            maximum = 4000 if base.startswith("n") else 8000
            valid = second is None and (
                first.casefold() == "max" and base in {"varchar", "nvarchar"}
                or first.isdecimal() and 1 <= int(first) <= maximum
            )
        elif base in {"decimal", "numeric"}:
            valid = (first.isdecimal() and 1 <= int(first) <= 38
                     and (second is None or int(second) <= int(first)))
        elif base == "float":
            valid = first.isdecimal() and 1 <= int(first) <= 53 and second is None
        elif base in {"datetime2", "datetimeoffset"}:
            valid = first.isdecimal() and 0 <= int(first) <= 7 and second is None
        else:
            valid = False
        _require(valid, "unsupported-native-type")
    result = _SQL_TO_CATALOG_TYPE.get(base)
    _require(result is not None, "unsupported-native-type")
    return result


def _properties(columns: list[tuple[str, str, bool]]) -> dict[str, Any]:
    properties: list[dict[str, Any]] = []
    property_columns: dict[str, str] = {}
    seen_names: set[str] = set()
    for name, native_type, nullable in columns:
        _require(type(name) is str and _IDENTIFIER.fullmatch(name) is not None,
                 "invalid-column-name")
        _require(name.casefold() not in {"passwordhash", "passwordsalt"},
                 "credential-column-excluded")
        _require(name.casefold() not in seen_names, "duplicate-column-name")
        seen_names.add(name.casefold())
        _require(type(native_type) is str, "native-type-unavailable")
        _require(type(nullable) is bool, "nullability-unavailable")

        property_id = "source-column-" + sha256(name.encode("ascii")).hexdigest()[:24]
        _require(property_id not in property_columns, "property-id-collision")
        properties.append({
            "id": property_id,
            "name": name,
            "description": "Source-declared column; business meaning is unreviewed.",
            "data_type": _catalog_type(native_type),
            "nullable": nullable,
            "unit": None,
            "null_semantics": (
                "NULL follows source schema nullability; business meaning is unreviewed."
            ),
        })
        property_columns[property_id] = name
    return {"properties": properties, "property_columns": property_columns}


def property_fragment(capture: SourceCapture, object_ref: str) -> dict[str, Any]:
    """Return catalog-shaped ``properties`` and ``property_columns`` only.

    The capture must already have been parsed by ``source_catalog``. Only a
    complete captured table with known native types and nullability is eligible.
    The returned fragment is compatible with the property shape shared by
    catalog schema versions 1.0 and 1.1, but is not itself a catalog.
    """
    _require(isinstance(capture, SourceCapture), "validated-capture-required")
    _require(type(object_ref) is str, "candidate-outside-allowlist")
    candidate = CANDIDATES_BY_REF.get(object_ref)
    _require(candidate is not None, "candidate-outside-allowlist")
    obj = next((item for item in capture.objects if item.object_ref == object_ref), None)
    _require(obj is not None, "object-not-captured")
    _require(
        obj.source_ref == candidate.source_ref
        and obj.schema_name == candidate.schema_name
        and obj.object_name == candidate.object_name
        and obj.layer == candidate.layer,
        "source-qualified-identity-mismatch",
    )
    _require(capture.completeness == "complete", "capture-incomplete")
    _require(obj.completeness == "complete", "object-incomplete")
    _require(
        obj.object_kind.state == "known"
        and obj.object_kind.value in {"TABLE", "table", "BASE TABLE", "base table"},
        "object-kind-unavailable",
    )
    _require(bool(obj.columns), "columns-unavailable")

    columns = []
    for column in obj.columns:
        _require(
            column.native_type.state == "known"
            and type(column.native_type.value) is str,
            "native-type-unavailable",
        )
        _require(
            column.nullable.state == "known"
            and type(column.nullable.value) is bool,
            "nullability-unavailable",
        )
        columns.append((column.name, column.native_type.value, column.nullable.value))
    return _properties(columns)


def captured_document_property_fragment(
    encoded: bytes, object_ref: str,
) -> dict[str, Any]:
    """Project properties from a validated import-intent capture document.

    The source capture is parsed using the same rules as import-intent
    preparation. Its provenance must be retained separately; this projection
    does not establish source identity, catalog admission or import readiness.
    """
    try:
        capture = intent._parse_capture(encoded)
    except intent.ImportIntentError as exc:
        raise SourceCatalogDraftError(exc.code) from None
    _require(type(object_ref) is str and object_ref in CANDIDATES_BY_REF,
             "candidate-outside-allowlist")
    obj = next((item for item in capture.objects if item["object_ref"] == object_ref), None)
    _require(obj is not None, "object-not-captured")
    _require(capture.provenance.completeness == "complete", "capture-incomplete")
    _require(obj["completeness"] == "complete", "object-incomplete")
    _require(obj["source_admission"] == "admitted", "object-not-admitted")
    _require(not obj["input_gaps"], "capture-gap-unresolved")
    kind = obj["object_kind"]
    _require(kind["state"] == "known"
             and kind["value"] in {"TABLE", "table", "BASE TABLE", "base table"},
             "object-kind-unavailable")
    _require(bool(obj["columns"]), "columns-unavailable")
    columns = []
    for column in obj["columns"]:
        native_type = column["native_type"]
        nullable = column["nullable"]
        _require(native_type["state"] == "known"
                 and type(native_type["value"]) is str, "native-type-unavailable")
        _require(nullable["state"] == "known"
                 and type(nullable["value"]) is bool, "nullability-unavailable")
        columns.append((column["name"], native_type["value"], nullable["value"]))
    return _properties(columns)


def recapture_property_fragment(
    encoded: bytes, *, expected_sha256: str, object_name: str,
) -> dict[str, Any]:
    """Project a pinned local recapture without asserting source qualification.

    The digest detects changes to supplied bytes; it does not authenticate their
    source. The result is not an importable catalog or proof of historical keys.
    """
    _require(type(encoded) is bytes and bool(encoded), "invalid-recapture")
    _require(type(expected_sha256) is str
             and re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None
             and sha256(encoded).hexdigest() == expected_sha256, "recapture-digest-mismatch")
    _require(type(object_name) is str and object_name in lakehouse.OBJECTS,
             "candidate-outside-allowlist")
    try:
        document = parse_strict_json(encoded)
    except SourceCatalogError:
        raise SourceCatalogDraftError("invalid-recapture") from None
    _require(type(document) is dict and document.get("format") == "ask-metadata-recapture-v1",
             "invalid-recapture")
    binding = document.get("binding")
    scope = document.get("query_scope")
    _require(type(binding) is dict and binding.get("schema") == "dbo"
             and binding.get("database_match") is True and type(scope) is dict,
             "invalid-recapture")
    queries, results, timings = (scope.get(name) for name in ("queries", "results", "timings"))
    _require(type(queries) is dict and type(results) is dict and type(timings) is dict,
             "invalid-recapture")
    for name in ("inventory", "columns"):
        _require(queries.get(name) == lakehouse._SQL[name]
                 and type(results.get(name)) is list and type(timings.get(name)) is dict
                 and type(timings[name].get("row_count")) is int
                 and timings[name].get("row_count") == len(results[name]),
                 "recapture-query-mismatch")
    inventory = results["inventory"]
    _require(len(inventory) == len(lakehouse.OBJECTS)
             and all(type(row) is list and len(row) == 2 and type(row[0]) is str
                     and type(row[1]) is str and row[1].rstrip(" ") == "U"
                     for row in inventory)
             and {row[0] for row in inventory} == set(lakehouse.OBJECTS),
             "recapture-inventory-invalid")
    rows = results["columns"]
    _require(0 < len(rows) <= lakehouse._LIMITS["columns"], "recapture-columns-invalid")
    by_object: dict[str, list[tuple[int, str, str, bool]]] = {
        name: [] for name in lakehouse.OBJECTS
    }
    for row in rows:
        _require(type(row) is list and len(row) == 17
                 and type(row[0]) is str and row[0] in by_object
                 and type(row[1]) is int and row[1] > 0
                 and type(row[2]) is str and type(row[3]) is str
                 and type(row[4]) in (bool, int) and row[4] in (0, 1)
                 and type(row[9]) is int and type(row[10]) is int and row[9] == row[10]
                 and all(type(flag) in (bool, int) and flag in (0, 1) for flag in row[11:15])
                 and type(row[15]) is int and row[15] == 0
                 and type(row[16]) in (bool, int) and row[16] in (0, 1),
                 "recapture-columns-invalid")
        _require(not any(row[11:15]) and not row[16], "recapture-column-unsupported")
        by_object[row[0]].append((row[1], row[2], row[3], bool(row[4])))
    for columns in by_object.values():
        columns.sort(key=lambda item: item[0])
        _require(bool(columns) and [item[0] for item in columns] == list(range(1, len(columns) + 1)),
                 "recapture-columns-invalid")
    return _properties([(name, native_type, nullable)
                        for _, name, native_type, nullable in by_object[object_name]])
