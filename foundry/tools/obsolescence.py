"""Scoped synthetic sole-source EOL evidence over an exact calendar-month window."""

import argparse
from calendar import monthrange
from datetime import date
import json
import re

from exposure import AccessPolicy, ExposureError, MAX_EVIDENCE_ROWS, connect_from_environment, require


CALCULATION_VERSION = "sole-source-eol-window-v1"
TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_obsolescence_exposure",
        "description": (
            "Find authorized synthetic sole-source parts reaching their recorded EOL "
            "date from an exact snapshot through an inclusive calendar-month horizon. "
            "Requires program ID, horizon months, and snapshot date. Missing dates "
            "are unknown, not proof of no obsolescence risk. No schedule impact is calculated."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "program_id": {"type": "string", "pattern": "^DEMO-PROG-[0-9]{3,8}$"},
                "horizon_months": {"type": "integer", "minimum": 1, "maximum": 60},
                "as_of_date": {"type": "string", "format": "date"},
            },
            "required": ["program_id", "horizon_months", "as_of_date"],
            "additionalProperties": False,
        },
    },
}
FIELDS = (
    "ProgramId", "PartNumber", "SupplierId", "BOMId", "LifecycleStatus",
    "SoleSource", "EndOfLifeDate", "LifecycleRecordId", "SourcePartTable",
    "SourceBOMTable", "SourceLifecycleTable", "DependencyDatasetVersion",
    "CalculationVersion", "DatasetVersion", "AsOfDate", "IsSynthetic",
)


def horizon_end(snapshot, months):
    require(type(months) is int and 1 <= months <= 60, "Horizon must be 1..60 calendar months.")
    year, month = divmod(snapshot.year * 12 + snapshot.month - 1 + months, 12)
    month += 1
    require(year <= 9999, "Horizon exceeds the supported date range.")
    return date(year, month, min(snapshot.day, monthrange(year, month)[1]))


def get_obsolescence_exposure(connection, policy, *, program_id, horizon_months, as_of_date):
    require(isinstance(policy, AccessPolicy), "Trusted access policy is required.")
    require(
        isinstance(program_id, str) and re.fullmatch(r"DEMO-PROG-[0-9]{3,8}", program_id),
        "Invalid synthetic program ID.",
    )
    require(program_id in policy.allowed_program_ids, "Requested program is outside the authorized scope.")
    try:
        snapshot = date.fromisoformat(as_of_date)
    except (TypeError, ValueError):
        raise ExposureError("Snapshot date must be YYYY-MM-DD.") from None
    require(snapshot.isoformat() == as_of_date, "Snapshot date must be YYYY-MM-DD.")
    end = horizon_end(snapshot, horizon_months)
    query = (
        "SELECT TOP (?) " + ",".join(f"[{field}]" for field in FIELDS)
        + f" FROM [{policy.sql_schema}].[qm_gold_obsolescence_evidence]"
        + " WHERE [ProgramId] = ? AND [AsOfDate] = ? ORDER BY [PartNumber], [BOMId]"
    )
    cursor = connection.cursor()
    try:
        cursor.execute(query, MAX_EVIDENCE_ROWS + 1, program_id, snapshot)
        fetched = cursor.fetchmany(MAX_EVIDENCE_ROWS + 1)
    finally:
        cursor.close()
    require(len(fetched) <= MAX_EVIDENCE_ROWS, "Evidence exceeds row limit; cannot return partial lifecycle results.")
    parts, unknown, already_eol = [], [], []
    versions, dependency_versions, keys = set(), set(), set()
    for values in fetched:
        require(len(values) == len(FIELDS), "Incomplete lifecycle evidence row.")
        row = dict(zip(FIELDS, values))
        require(
            row["ProgramId"] == program_id and row["AsOfDate"] == snapshot,
            "Returned evidence violates the requested authorized scope.",
        )
        require(
            row["IsSynthetic"] is True and row["CalculationVersion"] == CALCULATION_VERSION,
            "Unsupported lifecycle calculation or classification.",
        )
        for field in ("DatasetVersion", "DependencyDatasetVersion"):
            require(isinstance(row[field], str) and bool(row[field]), "Missing dataset version.")
        versions.add(row["DatasetVersion"])
        dependency_versions.add(row["DependencyDatasetVersion"])
        for field, pattern in (
            ("PartNumber", r"DEMO-PART-[0-9]{3,8}"),
            ("SupplierId", r"DEMO-SUP-[0-9]{3,8}"),
            ("BOMId", r"DEMO-BOM-[0-9]{3,8}"),
            ("LifecycleRecordId", r"DEMO-LIFE-[0-9]{3,8}"),
        ):
            require(
                isinstance(row[field], str) and re.fullmatch(pattern, row[field]),
                "Invalid lifecycle evidence identifier.",
            )
        require(row["PartNumber"] not in keys, "Duplicate program/part lifecycle evidence.")
        keys.add(row["PartNumber"])
        require(
            row["SourcePartTable"] == "qm_silver_part"
            and row["SourceBOMTable"] == "qm_silver_bom"
            and row["SourceLifecycleTable"] == "qm_bronze_part_lifecycle",
            "Unexpected lifecycle source lineage.",
        )
        eol = row["EndOfLifeDate"]
        require(eol is None or type(eol) is date, "Invalid EOL date.")
        require(
            type(row["SoleSource"]) is bool and row["LifecycleStatus"] in ("Active", "NRND", "EOL"),
            "Invalid part status.",
        )
        require(
            eol is None
            or (row["LifecycleStatus"] == "EOL" and eol <= snapshot)
            or (row["LifecycleStatus"] != "EOL" and eol >= snapshot),
            "Lifecycle status conflicts with the recorded EOL date.",
        )
        if not row["SoleSource"]:
            continue
        if eol is None:
            unknown.append(row["PartNumber"])
        elif eol < snapshot:
            already_eol.append(row["PartNumber"])
        elif eol <= end:
            parts.append({
                "part_number": row["PartNumber"], "supplier_id": row["SupplierId"],
                "bom_id": row["BOMId"], "end_of_life_date": eol.isoformat(),
                "lifecycle_status": row["LifecycleStatus"], "sole_source": True,
                "sources": {
                    "part": {"table": "qm_silver_part", "record_id": row["PartNumber"]},
                    "bom": {"table": "qm_silver_bom", "record_id": row["BOMId"]},
                    "lifecycle": {
                        "table": "qm_bronze_part_lifecycle", "record_id": row["LifecycleRecordId"],
                    },
                },
            })
    require(
        len(versions) <= 1 and len(dependency_versions) <= 1,
        "Mixed dataset versions; cannot produce a consistent lifecycle answer.",
    )
    return {
        "status": "ok" if parts else ("no_matching_obsolescence" if fetched else "no_snapshot_data"),
        "program_id": program_id, "as_of_date": snapshot.isoformat(),
        "horizon_months": horizon_months, "horizon_end_date": end.isoformat(),
        "dataset_version": next(iter(versions), None),
        "dependency_dataset_version": next(iter(dependency_versions), None),
        "calculation_version": CALCULATION_VERSION,
        "authorized_program_scope": list(policy.allowed_program_ids),
        "parts": sorted(parts, key=lambda part: (part["end_of_life_date"], part["part_number"])),
        "unknown_eol_part_ids": sorted(unknown), "already_eol_part_ids": sorted(already_eol),
        "schedule_impact_calculated": False,
        "limitations": [
            "Synthetic recorded EOL dates only; not a prediction or current operational data.",
            "Window includes both the snapshot and calendar-month end date; earlier EOL dates are reported separately.",
            "Missing EOL dates are unknown; no matches is not proof of no obsolescence risk.",
            "Sole-source flags do not model approved alternates, inventory, or program schedule impact.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--program-id", required=True)
    parser.add_argument("--horizon-months", type=int, required=True)
    parser.add_argument("--as-of-date", required=True)
    parser.add_argument("--allow-program", action="append", required=True)
    parser.add_argument("--sql-schema", default="dbo")
    args = parser.parse_args()
    connection = None
    try:
        policy = AccessPolicy(tuple(args.allow_program), args.sql_schema)
        connection = connect_from_environment()
        result = get_obsolescence_exposure(
            connection, policy, program_id=args.program_id,
            horizon_months=args.horizon_months, as_of_date=args.as_of_date,
        )
        print(json.dumps(result, indent=2))
    except ExposureError as error:
        parser.exit(1, str(error) + "\n")
    except Exception:
        parser.exit(1, "Lifecycle SQL tool failed; check dependencies, endpoint/table, and permissions. Credentials are not logged.\n")
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    main()
