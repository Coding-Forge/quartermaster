"""Local synthetic-data exposure tool; not an authenticated HTTP service."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import json
import os
import re
import struct
import subprocess


CALCULATION_VERSION = "direct-dependency-v1"
MAX_EVIDENCE_ROWS = 200
TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_program_exposure",
        "description": (
            "Return authorized synthetic supplier dependency evidence at an exact "
            "snapshot date. A hypothetical supplier delay is context only, not a "
            "calculated program schedule slip. No matches is not proof of no impact."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "supplier_id": {"type": "string", "pattern": "^DEMO-SUP-[0-9]{3,8}$"},
                "delay_days": {"type": "integer", "minimum": 0, "maximum": 365},
                "as_of_date": {"type": "string", "format": "date"},
            },
            "required": ["supplier_id", "delay_days", "as_of_date"],
            "additionalProperties": False,
        },
    },
}


class ExposureError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ExposureError(message)


@dataclass(frozen=True)
class AccessPolicy:
    allowed_program_ids: tuple
    sql_schema: str = "dbo"

    def __post_init__(self):
        require(
            isinstance(self.allowed_program_ids, tuple)
            and 0 < len(self.allowed_program_ids) <= 50
            and all(
                isinstance(value, str) and re.fullmatch(r"DEMO-PROG-[0-9]{3,8}", value)
                for value in self.allowed_program_ids
            )
            and len(set(self.allowed_program_ids)) == len(self.allowed_program_ids),
            "A nonempty, unique operator-configured synthetic program allowlist is required.",
        )
        require(
            isinstance(self.sql_schema, str)
            and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", self.sql_schema),
            "Invalid SQL schema.",
        )


FIELDS = (
    "SupplierId", "ProgramId", "PartNumber", "BOMId", "BOMQuantity",
    "LifecycleStatus", "SoleSource", "OpenPOCount", "OpenPOQuantity",
    "OpenPOEvidenceIds", "SourceSupplierTable", "SourcePartTable",
    "SourceBOMTable", "SourceProgramTable", "SourcePurchaseOrderTable",
    "CalculationVersion", "ScheduleImpactCalculated", "DatasetVersion",
    "AsOfDate", "IsSynthetic",
)


def get_program_exposure(connection, policy, *, supplier_id, delay_days, as_of_date):
    require(isinstance(policy, AccessPolicy), "Trusted access policy is required.")
    require(
        isinstance(supplier_id, str)
        and re.fullmatch(r"DEMO-SUP-[0-9]{3,8}", supplier_id),
        "Invalid synthetic supplier ID.",
    )
    require(type(delay_days) is int and 0 <= delay_days <= 365, "Delay must be 0..365 days.")
    try:
        snapshot = date.fromisoformat(as_of_date)
    except (TypeError, ValueError):
        raise ExposureError("Snapshot date must be YYYY-MM-DD.") from None
    require(snapshot.isoformat() == as_of_date, "Snapshot date must be YYYY-MM-DD.")
    placeholders = ",".join("?" for _ in policy.allowed_program_ids)
    query = (
        "SELECT TOP (?) " + ",".join(f"[{field}]" for field in FIELDS)
        + f" FROM [{policy.sql_schema}].[qm_gold_exposure_evidence]"
        + f" WHERE [SupplierId] = ? AND [AsOfDate] = ? AND [ProgramId] IN ({placeholders})"
        + " ORDER BY [ProgramId], [PartNumber], [BOMId]"
    )
    cursor = connection.cursor()
    try:
        cursor.execute(
            query, MAX_EVIDENCE_ROWS + 1, supplier_id, snapshot, *policy.allowed_program_ids
        )
        fetched = cursor.fetchmany(MAX_EVIDENCE_ROWS + 1)
    finally:
        cursor.close()
    require(len(fetched) <= MAX_EVIDENCE_ROWS, "Evidence exceeds row limit; narrow the configured scope.")
    rows = [dict(zip(FIELDS, row)) for row in fetched]
    grouped = defaultdict(list)
    versions = set()
    keys = set()
    for row in rows:
        require(
            row["SupplierId"] == supplier_id
            and row["ProgramId"] in policy.allowed_program_ids
            and row["AsOfDate"] == snapshot,
            "Returned evidence violates the requested authorized scope.",
        )
        require(
            row["IsSynthetic"] is True
            and row["ScheduleImpactCalculated"] is False
            and row["CalculationVersion"] == CALCULATION_VERSION,
            "Unsupported evidence calculation or classification.",
        )
        require(
            isinstance(row["DatasetVersion"], str) and bool(row["DatasetVersion"]),
            "Missing dataset version.",
        )
        versions.add(row["DatasetVersion"])
        key = (row["ProgramId"], row["PartNumber"])
        require(key not in keys, "Duplicate program/part evidence.")
        keys.add(key)
        try:
            po_ids = json.loads(row["OpenPOEvidenceIds"])
        except (TypeError, ValueError):
            raise ExposureError("Invalid PO evidence identifiers.") from None
        require(
            isinstance(po_ids, list)
            and all(isinstance(value, str) and re.fullmatch(r"DEMO-PO-[0-9]{3,8}", value) for value in po_ids)
            and len(set(po_ids)) == len(po_ids)
            and len(po_ids) == row["OpenPOCount"],
            "PO evidence count/identifier mismatch.",
        )
        for field in ("BOMQuantity", "OpenPOCount", "OpenPOQuantity"):
            require(type(row[field]) is int and row[field] >= 0, "Invalid evidence quantity.")
        require(row["BOMQuantity"] > 0, "Invalid BOM quantity.")
        require(
            row["LifecycleStatus"] in ("Active", "NRND", "EOL")
            and type(row["SoleSource"]) is bool,
            "Invalid part status.",
        )
        sources = {
            "supplier": ("SourceSupplierTable", "qm_bronze_supplier", supplier_id),
            "program": ("SourceProgramTable", "qm_bronze_program", row["ProgramId"]),
            "part": ("SourcePartTable", "qm_bronze_part", row["PartNumber"]),
            "bom": ("SourceBOMTable", "qm_bronze_bom", row["BOMId"]),
        }
        require(
            all(row[field] == table for field, table, _ in sources.values())
            and row["SourcePurchaseOrderTable"] == "qm_bronze_purchase_order",
            "Unexpected source lineage.",
        )
        require(
            isinstance(row["PartNumber"], str) and re.fullmatch(r"DEMO-PART-[0-9]{3,8}", row["PartNumber"])
            and isinstance(row["BOMId"], str) and re.fullmatch(r"DEMO-BOM-[0-9]{3,8}", row["BOMId"]),
            "Invalid part/BOM evidence ID.",
        )
        grouped[row["ProgramId"]].append({
            "part_number": row["PartNumber"],
            "bom_id": row["BOMId"],
            "bom_quantity": row["BOMQuantity"],
            "lifecycle_status": row["LifecycleStatus"],
            "sole_source": row["SoleSource"],
            "open_po_count": row["OpenPOCount"],
            "open_po_quantity": row["OpenPOQuantity"],
            "sources": {
                name: {"table": table, "record_id": record}
                for name, (_, table, record) in sources.items()
            } | {"purchase_orders": {
                "table": "qm_bronze_purchase_order", "record_ids": po_ids,
            }},
        })
    require(len(versions) <= 1, "Mixed dataset versions; cannot produce a consistent answer.")
    programs = []
    for program_id, evidence in sorted(grouped.items()):
        programs.append({
            "program_id": program_id,
            "exposed_part_count": len(evidence),
            "sole_source_part_count": sum(item["sole_source"] for item in evidence),
            "eol_part_count": sum(item["lifecycle_status"] == "EOL" for item in evidence),
            "evidence": evidence,
        })
    return {
        "status": "ok" if programs else "no_matching_exposure",
        "supplier_id": supplier_id,
        "hypothetical_delay_days": delay_days,
        "as_of_date": snapshot.isoformat(),
        "dataset_version": next(iter(versions), None),
        "calculation_version": CALCULATION_VERSION,
        "authorized_program_scope": list(policy.allowed_program_ids),
        "programs": programs,
        "schedule_impact_calculated": False,
        "limitations": [
            "Dependency exposure only; the hypothetical delay does not calculate program schedule slip.",
            "This dependency calculation does not assess inventory, schedule buffers, alternate sources, or program PO allocations.",
            "PO quantities are supplier/part context, not program demand; do not sum them across programs.",
            "Results apply only to the requested snapshot and authorized scope, not current operational data.",
            "No matching exposure may mean unknown supplier, missing snapshot, or no authorized dependency; it is not proof of no impact.",
        ],
    }


def connect_with_token(access_token, *, server=None, database=None):
    import pyodbc

    require(isinstance(access_token, str) and bool(access_token), "SQL access token is required.")
    server = os.environ.get("QUARTERMASTER_SQL_SERVER", "") if server is None else server
    require(
        isinstance(server, str)
        and re.fullmatch(r"[A-Za-z0-9-]+\.high-datawarehouse\.fabric\.microsoft\.us", server.strip(), re.IGNORECASE),
        "Expected a GCC High Fabric SQL hostname.",
    )
    server = server.strip()
    database = os.environ.get("QUARTERMASTER_SQL_DATABASE", "") if database is None else database
    require(isinstance(database, str) and bool(database.strip()), "Missing environment variable: QUARTERMASTER_SQL_DATABASE")
    database = database.strip()
    token = access_token.encode("utf-16-le")

    def escape(value):
        return "{" + value.replace("}", "}}") + "}"

    connection = pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};SERVER=" + escape("tcp:" + server + ",1433")
        + ";DATABASE=" + escape(database)
        + ";Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;",
        attrs_before={1256: struct.pack("<I", len(token)) + token},
        autocommit=True,
    )
    connection.timeout = 30
    return connection


def connect_from_environment():
    def configuration(name):
        value = os.environ.get(name, "").strip()
        require(bool(value), f"Missing environment variable: {name}")
        return value

    account = json.loads(subprocess.check_output(
        ["az", "account", "show", "-o", "json"], stderr=subprocess.DEVNULL, timeout=30
    ))
    require(
        account.get("environmentName") == "AzureUSGovernment"
        and account.get("tenantId", "").lower() == configuration("AZURE_GOV_TENANT_ID").lower()
        and account.get("id", "").lower() == configuration("AZURE_GOV_SUBSCRIPTION_ID").lower(),
        "Azure CLI must match the configured Government tenant and subscription.",
    )
    result = subprocess.run(
        ["az", "account", "get-access-token", "--resource", "https://database.usgovcloudapi.net/", "-o", "json"],
        capture_output=True, text=True, timeout=30,
    )
    require(result.returncode == 0, "SQL token acquisition failed; interactive Azure CLI login may be required.")
    return connect_with_token(json.loads(result.stdout)["accessToken"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--supplier-id", required=True)
    parser.add_argument("--delay-days", type=int, required=True)
    parser.add_argument("--as-of-date", required=True)
    parser.add_argument("--allow-program", action="append", required=True,
                        help="Trusted local operator configuration, never a model argument.")
    parser.add_argument("--sql-schema", default="dbo")
    args = parser.parse_args()
    connection = None
    try:
        policy = AccessPolicy(tuple(args.allow_program), args.sql_schema)
        connection = connect_from_environment()
        result = get_program_exposure(
            connection, policy, supplier_id=args.supplier_id,
            delay_days=args.delay_days, as_of_date=args.as_of_date,
        )
        print(json.dumps(result, indent=2))
    except ExposureError as error:
        parser.exit(1, str(error) + "\n")
    except Exception:
        parser.exit(1, "SQL tool failed; check local dependencies, Azure login, endpoint/schema, and permissions. Credentials are not logged.\n")
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    main()
