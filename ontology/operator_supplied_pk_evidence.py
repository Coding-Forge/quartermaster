"""Validate separately supplied PK assertions without reading or changing a source.

The origin and identity are operator assertions, not independently verified
facts. This contract does not modify mirror captures or import readiness.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError

try:
    from source_catalog import (
        MAX_CAPTURE_BYTES,
        SALES_OBJECT_NAMES,
        SourceCatalogError,
        _check_identifier,
        canonical_json_bytes,
        parse_strict_json,
    )
except ModuleNotFoundError as exc:
    if exc.name != "source_catalog":
        raise
    from .source_catalog import (
        MAX_CAPTURE_BYTES,
        SALES_OBJECT_NAMES,
        SourceCatalogError,
        _check_identifier,
        canonical_json_bytes,
        parse_strict_json,
    )


CONTRACT_VERSION = "operator-supplied-pk-evidence-1.0.0"
MAX_EVIDENCE_BYTES = MAX_CAPTURE_BYTES
MAX_KEY_MEMBERS = 64
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
_SCHEMA_PATH = Path(__file__).resolve().parent / "contracts" / (
    "operator-supplied-pk-evidence-1.0.0.schema.json"
)
_SCHEMA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA, format_checker=FormatChecker())


class PkEvidenceError(ValueError):
    """Fixed-code failure without operator-supplied text."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def validate_pk_evidence(data: bytes) -> bytes:
    """Validate bounded JSON and return canonical bytes preserving member order.

    This only validates the supplied assertion's shape and internal consistency.
    It does not authenticate its origin or verify any database metadata.
    """
    try:
        document = parse_strict_json(data)
    except SourceCatalogError:
        raise PkEvidenceError("invalid-evidence-json") from None

    try:
        _VALIDATOR.validate(document)
    except ValidationError:
        raise PkEvidenceError("invalid-evidence-schema") from None

    received_date = document["provenance"]["received_date"]
    if _DATE.fullmatch(received_date) is None:
        raise PkEvidenceError("invalid-received-date")
    try:
        date.fromisoformat(received_date)
    except ValueError:
        raise PkEvidenceError("invalid-received-date") from None

    tables = document["tables"]
    names = [table["table_name"] for table in tables]
    if len(names) != len(SALES_OBJECT_NAMES) or set(names) != set(SALES_OBJECT_NAMES):
        raise PkEvidenceError("invalid-table-inventory")

    for table in tables:
        try:
            _check_identifier(table["constraint_name"], sql=True)
            members = table["members"]
            columns = []
            for expected, member in enumerate(members, start=1):
                if type(member["ordinal"]) is not int or member["ordinal"] != expected:
                    raise PkEvidenceError("invalid-member-order")
                column = member["column_name"]
                _check_identifier(column, sql=True)
                columns.append(column.casefold())
            if len(columns) != len(set(columns)):
                raise PkEvidenceError("duplicate-key-column")
        except SourceCatalogError:
            raise PkEvidenceError("invalid-sql-identifier") from None

    try:
        result = canonical_json_bytes(document)
    except SourceCatalogError:
        raise PkEvidenceError("invalid-evidence-json") from None
    if len(result) > MAX_EVIDENCE_BYTES:
        raise PkEvidenceError("evidence-size-exceeded")
    return result
