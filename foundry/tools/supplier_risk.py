"""Evidence-only synthetic supplier indicators; no composite or causal risk score."""

import argparse
from datetime import date
import json
import re

from exposure import AccessPolicy, ExposureError, MAX_EVIDENCE_ROWS, connect_from_environment, require


CALCULATION_VERSION = "supplier-risk-indicators-v1"
MAX_PURCHASE_ORDERS = 200
TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_supplier_risk_drivers",
        "description": (
            "Return evidence-only synthetic supplier risk indicators at an exact snapshot: "
            "sole-source part share, current EOL part share, and overdue open PO share. "
            "Only authorized program dependencies are included. No composite score, "
            "ranking, financial/quality factors, or causal explanation of RiskScore is available."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "supplier_id": {"type": "string", "pattern": "^DEMO-SUP-[0-9]{3,8}$"},
                "as_of_date": {"type": "string", "format": "date"},
            },
            "required": ["supplier_id", "as_of_date"],
            "additionalProperties": False,
        },
    },
}
FIELDS = (
    "SupplierId", "ProgramId", "PartNumber", "BOMId", "LifecycleStatus",
    "SoleSource", "OpenPOEvidence", "SourcePartTable", "SourceBOMTable",
    "SourcePurchaseOrderTable", "CalculationVersion", "DependencyDatasetVersion",
    "DatasetVersion", "AsOfDate", "IsSynthetic",
)


def parse_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ExposureError("Dates must be YYYY-MM-DD.") from None
    require(parsed.isoformat() == value, "Dates must be YYYY-MM-DD.")
    return parsed


def identifier(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"[0-9]{3,8}", value)


def get_supplier_risk_drivers(connection, policy, *, supplier_id, as_of_date):
    require(isinstance(policy, AccessPolicy), "Trusted access policy is required.")
    require(identifier(supplier_id, "DEMO-SUP-"), "Invalid synthetic supplier ID.")
    snapshot = parse_date(as_of_date)
    placeholders = ",".join("?" for _ in policy.allowed_program_ids)
    query = (
        "SELECT TOP (?) " + ",".join(f"[{field}]" for field in FIELDS)
        + f" FROM [{policy.sql_schema}].[qm_gold_supplier_risk_evidence]"
        + f" WHERE [SupplierId] = ? AND [AsOfDate] = ? AND [ProgramId] IN ({placeholders})"
        + " ORDER BY [ProgramId], [PartNumber], [BOMId]"
    )
    cursor = connection.cursor()
    try:
        cursor.execute(query, MAX_EVIDENCE_ROWS + 1, supplier_id, snapshot, *policy.allowed_program_ids)
        fetched = cursor.fetchmany(MAX_EVIDENCE_ROWS + 1)
    finally:
        cursor.close()
    require(len(fetched) <= MAX_EVIDENCE_ROWS, "Evidence exceeds row limit; cannot return partial indicators.")
    parts, orders = {}, {}
    versions, dependency_versions, relationships, bom_ids = set(), set(), set(), set()
    for values in fetched:
        require(len(values) == len(FIELDS), "Incomplete supplier risk evidence row.")
        row = dict(zip(FIELDS, values))
        require(
            row["SupplierId"] == supplier_id and row["ProgramId"] in policy.allowed_program_ids
            and row["AsOfDate"] == snapshot,
            "Returned evidence violates the requested authorized scope.",
        )
        require(
            row["IsSynthetic"] is True and row["CalculationVersion"] == CALCULATION_VERSION,
            "Unsupported risk indicator calculation or classification.",
        )
        for field in ("DatasetVersion", "DependencyDatasetVersion"):
            require(isinstance(row[field], str) and bool(row[field]), "Missing dataset version.")
        versions.add(row["DatasetVersion"])
        dependency_versions.add(row["DependencyDatasetVersion"])
        require(
            identifier(row["PartNumber"], "DEMO-PART-") and identifier(row["BOMId"], "DEMO-BOM-"),
            "Invalid risk evidence identifier.",
        )
        require(
            row["LifecycleStatus"] in ("Active", "NRND", "EOL") and type(row["SoleSource"]) is bool,
            "Invalid part status.",
        )
        require(
            row["SourcePartTable"] == "qm_silver_part"
            and row["SourceBOMTable"] == "qm_silver_bom"
            and row["SourcePurchaseOrderTable"] == "qm_silver_purchase_order",
            "Unexpected risk evidence source lineage.",
        )
        key = (row["ProgramId"], row["PartNumber"])
        require(key not in relationships and row["BOMId"] not in bom_ids, "Duplicate BOM relationship or ID.")
        relationships.add(key)
        bom_ids.add(row["BOMId"])
        raw_orders = row["OpenPOEvidence"]
        require(isinstance(raw_orders, str) and len(raw_orders) <= 65536, "Invalid PO evidence size.")
        try:
            po_evidence = json.loads(raw_orders)
        except ValueError:
            raise ExposureError("Malformed PO evidence.") from None
        require(
            isinstance(po_evidence, list) and len(po_evidence) <= MAX_PURCHASE_ORDERS,
            "Invalid or excessive PO evidence.",
        )
        part_orders = {}
        for po in po_evidence:
            require(
                isinstance(po, dict) and set(po) == {"po_number", "promise_date"}
                and identifier(po["po_number"], "DEMO-PO-"),
                "Invalid PO evidence identifier or fields.",
            )
            promise = parse_date(po["promise_date"])
            require(po["po_number"] not in part_orders, "Duplicate PO evidence.")
            part_orders[po["po_number"]] = promise.isoformat()
            identity = (row["PartNumber"], promise.isoformat())
            require(
                po["po_number"] not in orders or orders[po["po_number"]] == identity,
                "Conflicting PO evidence across dependencies.",
            )
            orders[po["po_number"]] = identity
        require(len(orders) <= MAX_PURCHASE_ORDERS, "PO evidence exceeds total limit.")
        part_number = row["PartNumber"]
        facts = (row["LifecycleStatus"], row["SoleSource"], part_orders)
        if part_number in parts:
            require(parts[part_number]["facts"] == facts, "Conflicting part evidence across programs.")
        else:
            parts[part_number] = {"facts": facts, "program_ids": [], "bom_ids": []}
        parts[part_number]["program_ids"].append(row["ProgramId"])
        parts[part_number]["bom_ids"].append(row["BOMId"])
    require(
        len(versions) <= 1 and len(dependency_versions) <= 1,
        "Mixed dataset versions; cannot produce consistent indicators.",
    )
    evidence = []
    for part_number, part in sorted(parts.items()):
        status, sole_source, part_orders = part["facts"]
        evidence.append({
            "part_number": part_number, "lifecycle_status": status, "sole_source": sole_source,
            "program_ids": sorted(part["program_ids"]), "bom_ids": sorted(part["bom_ids"]),
            "open_purchase_orders": [
                {
                    "po_number": number, "promise_date": promise,
                    "overdue": promise < snapshot.isoformat(),
                    "source": {"table": "qm_silver_purchase_order", "record_id": number},
                }
                for number, promise in sorted(part_orders.items())
            ],
            "sources": {
                "part": {"table": "qm_silver_part", "record_id": part_number},
                "boms": [{"table": "qm_silver_bom", "record_id": number} for number in sorted(part["bom_ids"])],
            },
        })
    part_count = len(evidence)
    sole_count = sum(part["sole_source"] for part in evidence)
    eol_count = sum(part["lifecycle_status"] == "EOL" for part in evidence)
    overdue_ids = sorted(number for number, (_, promise) in orders.items() if promise < as_of_date)
    return {
        "status": "ok" if evidence else "no_matching_evidence",
        "supplier_id": supplier_id, "as_of_date": as_of_date,
        "dataset_version": next(iter(versions), None),
        "dependency_dataset_version": next(iter(dependency_versions), None),
        "calculation_version": CALCULATION_VERSION,
        "authorized_program_scope": list(policy.allowed_program_ids),
        "program_ids": sorted({program for part in evidence for program in part["program_ids"]}),
        "part_count": part_count, "sole_source_part_count": sole_count, "eol_part_count": eol_count,
        "open_po_count": len(orders), "overdue_open_po_count": len(overdue_ids),
        "sole_source_part_share": sole_count / part_count if part_count else None,
        "eol_part_share": eol_count / part_count if part_count else None,
        "overdue_open_po_share": len(overdue_ids) / len(orders) if orders else None,
        "open_po_ids": sorted(orders), "overdue_po_ids": overdue_ids, "parts": evidence,
        "risk_score_calculated": False, "schedule_impact_calculated": False,
        "limitations": [
            "Evidence-only indicators, not a weighted score, causal explanation, or supplier ranking.",
            "The illustrative supplier RiskScore is not read, used, or explained.",
            "Distinct parts and POs are counted once across authorized dependencies.",
            "Open POs are supplier/part context, not program allocations; due today is not overdue.",
            "No matching evidence may mean missing supplier/snapshot or no authorized dependency; it is not proof of no risk.",
            "No open POs means an undefined overdue share, not demonstrated on-time performance.",
            "No quality, financial, inventory, alternate-source, or schedule-impact assessment is available.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--supplier-id", required=True)
    parser.add_argument("--as-of-date", required=True)
    parser.add_argument("--allow-program", action="append", required=True)
    parser.add_argument("--sql-schema", default="dbo")
    args = parser.parse_args()
    connection = None
    try:
        policy = AccessPolicy(tuple(args.allow_program), args.sql_schema)
        connection = connect_from_environment()
        result = get_supplier_risk_drivers(
            connection, policy, supplier_id=args.supplier_id, as_of_date=args.as_of_date,
        )
        print(json.dumps(result, indent=2))
    except ExposureError as error:
        parser.exit(1, str(error) + "\n")
    except Exception:
        parser.exit(1, "Supplier indicator SQL tool failed; check dependencies, endpoint/table, and permissions. Credentials are not logged.\n")
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    main()
