"""Bounded dependency reads from an explicitly admitted source (never fixtures)."""

from dataclasses import dataclass
from datetime import date
import re
from typing import Callable

from source_catalog_contract import (
    MAX_EVIDENCE_ROWS, SOURCE_COLUMNS, SOURCE_COLUMN_TYPES, validate_source_rows,
)


FIELDS = SOURCE_COLUMNS
MAX_ROWS = MAX_EVIDENCE_ROWS
LIMITATIONS = [
    "Only the admitted source, authorized programs and selected snapshot were read.",
    "No matches is not proof of no dependency or no impact.",
    "Quantities have no inferred unit. No delay, material readiness or schedule slip was calculated.",
    "Identities and dependency grain are checked within this result, not globally in the source.",
]


class SourceEvidenceError(ValueError):
    """Source evidence cannot safely establish an answer."""


class SourceAdmissionError(ValueError):
    """The caller or requested source slice is not admitted."""


class SourceStaleError(ValueError):
    """The exact protected pin or admission changed."""


def require_evidence(condition):
    if not condition:
        raise SourceEvidenceError("invalid_source_evidence")


@dataclass(frozen=True)
class DependencySlice:
    """Trusted configuration; never accepted from a model or HTTP request."""

    object_schema: str
    object_name: str
    supplier_ids: tuple[str, ...]
    program_ids: tuple[str, ...]
    snapshot: str

    def __post_init__(self):
        for value in (self.object_schema, self.object_name):
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", value):
                raise ValueError("Invalid trusted source identifier.")
        for values in (self.supplier_ids, self.program_ids):
            if (
                not isinstance(values, tuple) or not 1 <= len(values) <= 50
                or any(not isinstance(value, str) or not 1 <= len(value) <= 128 for value in values)
                or len(set(values)) != len(values)
            ):
                raise ValueError("Explicit unique source slice identifiers are required.")
        if date.fromisoformat(self.snapshot).isoformat() != self.snapshot:
            raise ValueError("An exact source snapshot is required.")


def read_dependencies(
    connection, source_slice: DependencySlice, *, supplier_id: str,
    allowed_program_ids: tuple[str, ...], check_current: Callable[[], None],
):
    """One parameterized eleven-column SELECT; caller owns its delegated connection."""
    if not isinstance(source_slice, DependencySlice):
        raise SourceAdmissionError("source_not_admitted")
    if not isinstance(supplier_id, str) or supplier_id not in source_slice.supplier_ids:
        raise SourceAdmissionError("source_slice_not_admitted")
    programs = tuple(sorted(set(allowed_program_ids).intersection(source_slice.program_ids)))
    if not programs:
        raise SourceAdmissionError("source_slice_not_admitted")
    snapshot = date.fromisoformat(source_slice.snapshot)
    check_current()
    connection.timeout = 15
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT TOP (201) " + ", ".join(f"[{field}]" for field in FIELDS)
            + f" FROM [{source_slice.object_schema}].[{source_slice.object_name}]"
            + " WHERE [SupplierId] = ? AND [AsOfDate] = ? AND [ProgramId] IN ("
            + ",".join("?" for _ in programs) + ")",
            supplier_id, snapshot, *programs,
        )
        description = cursor.description
        require_evidence(
            description is not None and len(description) == len(FIELDS)
            and tuple(column[0] for column in description) == FIELDS
            and all(
                len(column) > 1 and column[1] is {
                    "varchar": str, "int": int, "bit": bool, "date": date,
                }[sql_type]
                for column, sql_type in zip(description, SOURCE_COLUMN_TYPES)
            )
        )
        rows = cursor.fetchmany(MAX_ROWS + 1)
    finally:
        cursor.close()
    require_evidence(len(rows) <= MAX_ROWS)
    facts = validate_dependency_rows(rows, supplier_id=supplier_id, programs=programs, snapshot=snapshot)
    check_current()
    return {
        "format": "source-dependency-answer-v1",
        "status": "answered" if facts else "no_matching_authorized_evidence",
        "supplier_id": supplier_id,
        "authorized_program_scope": list(programs),
        "programs": [
            {"program_id": program, "part_ids": sorted({
                fact["part_number"] for fact in facts if fact["program_id"] == program
            })}
            for program in sorted({fact["program_id"] for fact in facts})
        ],
        "facts": facts,
        "schedule_impact_calculated": False,
        "limitations": list(LIMITATIONS),
    }


def validate_dependency_rows(rows, *, supplier_id, programs, snapshot):
    """Delegate evidence/identity/grain validation to the shared contract authority."""
    records = []
    for raw in rows:
        require_evidence(len(raw) == len(FIELDS))
        record = dict(zip(FIELDS, raw))
        require_evidence(record["AsOfDate"] == snapshot)
        records.append(record)
    return validate_source_rows(
        records, supplier_id=supplier_id, authorized_program_scope=list(programs),
    )


def render_dependency_answer(result):
    if result["status"] == "no_matching_authorized_evidence":
        return "No matching authorized dependency evidence was returned. This does not establish no impact."
    return (
        f"Authorized evidence records {len(result['facts'])} dependencies for supplier "
        f"{result['supplier_id']} across {len(result['programs'])} programs. "
        "See the source facts for the recorded parts, BOM quantities and sole-source flags. "
        "No schedule impact, delay or material readiness was calculated."
    )
