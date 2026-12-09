"""Bounded dependency overview; not an inventory balance or supply forecast."""

import json
import re

from exposure import AccessPolicy, CALCULATION_VERSION, ExposureError, MAX_EVIDENCE_ROWS, require
from supplier_risk import parse_date


FIELDS = (
    "SupplierId", "ProgramId", "PartNumber", "BOMId", "LifecycleStatus",
    "SoleSource", "OpenPOCount", "OpenPOEvidenceIds", "SourceSupplierTable",
    "SourcePartTable", "SourceBOMTable", "SourceProgramTable",
    "SourcePurchaseOrderTable", "CalculationVersion", "DatasetVersion",
    "AsOfDate", "IsSynthetic", "ScheduleImpactCalculated",
)
LIMITATIONS = [
    "Synthetic dependency snapshot only, not current operational data or all enterprise supplies.",
    "Parts and open POs are counted once across authorized dependencies; quantities are not summed.",
    "Open POs are supplier/part context, not allocated program supply or proof of coverage.",
    "This overview does not assess stock, material coverage, future EOL windows, or delivery schedules.",
    "No matching evidence can mean a missing snapshot or no authorized dependencies, not an absence of supply risk.",
]


def get_supply_overview(connection, policy, *, as_of_date, supplier_id=None):
    require(isinstance(policy, AccessPolicy), "Trusted access policy is required.")
    snapshot = parse_date(as_of_date)
    require(
        supplier_id is None or (
            isinstance(supplier_id, str) and re.fullmatch(r"DEMO-SUP-[0-9]{3,8}", supplier_id)
        ),
        "Invalid synthetic supplier ID.",
    )
    placeholders = ",".join("?" for _ in policy.allowed_program_ids)
    query = (
        "SELECT TOP (?) " + ",".join(f"[{field}]" for field in FIELDS)
        + f" FROM [{policy.sql_schema}].[qm_gold_exposure_evidence]"
        + f" WHERE [AsOfDate] = ? AND [ProgramId] IN ({placeholders})"
        + (" AND [SupplierId] = ?" if supplier_id is not None else "")
        + " ORDER BY [SupplierId], [ProgramId], [PartNumber], [BOMId]"
    )
    cursor = connection.cursor()
    try:
        cursor.execute(
            query, MAX_EVIDENCE_ROWS + 1, snapshot, *policy.allowed_program_ids,
            *((supplier_id,) if supplier_id is not None else ()),
        )
        fetched = cursor.fetchmany(MAX_EVIDENCE_ROWS + 1)
    finally:
        cursor.close()
    require(len(fetched) <= MAX_EVIDENCE_ROWS, "Overview exceeds row limit; cannot return partial counts.")
    parts, orders, suppliers = {}, {}, {}
    dependencies, relationships, bom_ids, versions = [], set(), set(), set()
    for values in fetched:
        require(len(values) == len(FIELDS), "Incomplete overview evidence.")
        row = dict(zip(FIELDS, values))
        require(
            row["ProgramId"] in policy.allowed_program_ids and row["AsOfDate"] == snapshot
            and (supplier_id is None or row["SupplierId"] == supplier_id),
            "Overview evidence violates authorized scope.",
        )
        require(
            row["IsSynthetic"] is True and row["ScheduleImpactCalculated"] is False
            and row["CalculationVersion"] == CALCULATION_VERSION,
            "Unsupported overview evidence classification or calculation.",
        )
        require(isinstance(row["DatasetVersion"], str) and bool(row["DatasetVersion"]), "Missing dataset version.")
        versions.add(row["DatasetVersion"])
        for field, prefix in (
            ("SupplierId", "DEMO-SUP-"), ("ProgramId", "DEMO-PROG-"),
            ("PartNumber", "DEMO-PART-"), ("BOMId", "DEMO-BOM-"),
        ):
            require(
                isinstance(row[field], str) and re.fullmatch(prefix + r"[0-9]{3,8}", row[field]),
                "Invalid overview evidence identifier.",
            )
        require(
            row["LifecycleStatus"] in ("Active", "NRND", "EOL") and type(row["SoleSource"]) is bool,
            "Invalid overview part status.",
        )
        sources = {
            "supplier": ("SourceSupplierTable", "qm_bronze_supplier", row["SupplierId"]),
            "program": ("SourceProgramTable", "qm_bronze_program", row["ProgramId"]),
            "part": ("SourcePartTable", "qm_bronze_part", row["PartNumber"]),
            "bom": ("SourceBOMTable", "qm_bronze_bom", row["BOMId"]),
        }
        require(
            all(row[field] == table for field, table, _ in sources.values())
            and row["SourcePurchaseOrderTable"] == "qm_bronze_purchase_order",
            "Unexpected overview source lineage.",
        )
        raw_orders = row["OpenPOEvidenceIds"]
        require(isinstance(raw_orders, str) and len(raw_orders) <= 16000, "Invalid overview PO evidence.")
        try:
            po_ids = json.loads(raw_orders)
        except ValueError:
            raise ExposureError("Malformed overview PO evidence.") from None
        require(
            isinstance(po_ids, list) and len(po_ids) <= MAX_EVIDENCE_ROWS
            and all(isinstance(value, str) and re.fullmatch(r"DEMO-PO-[0-9]{3,8}", value) for value in po_ids)
            and len(set(po_ids)) == len(po_ids)
            and type(row["OpenPOCount"]) is int and row["OpenPOCount"] == len(po_ids),
            "Overview PO count/identity mismatch.",
        )
        key = (row["ProgramId"], row["PartNumber"])
        require(key not in relationships and row["BOMId"] not in bom_ids, "Duplicate overview dependency.")
        relationships.add(key)
        bom_ids.add(row["BOMId"])
        part = row["PartNumber"]
        facts = (row["SupplierId"], row["SoleSource"], row["LifecycleStatus"], tuple(sorted(po_ids)))
        require(part not in parts or parts[part] == facts, "Conflicting overview part facts.")
        parts[part] = facts
        for po in po_ids:
            owner = (row["SupplierId"], part)
            require(po not in orders or orders[po] == owner, "Conflicting overview PO ownership.")
            orders[po] = owner
        require(len(orders) <= MAX_EVIDENCE_ROWS, "Overview PO evidence exceeds total limit.")
        suppliers.setdefault(row["SupplierId"], set()).add(part)
        dependencies.append({
            "supplier_id": row["SupplierId"], "program_id": row["ProgramId"],
            "part_number": part, "bom_id": row["BOMId"],
            "sole_source": row["SoleSource"], "lifecycle_status": row["LifecycleStatus"],
            "open_po_ids": sorted(po_ids),
            "sources": {
                name: {"table": table, "record_id": record}
                for name, (_, table, record) in sources.items()
            } | {"purchase_orders": {
                "table": "qm_bronze_purchase_order", "record_ids": sorted(po_ids),
            }},
        })
    require(len(versions) <= 1, "Mixed overview dataset versions.")
    return {
        "status": "ok" if dependencies else "no_matching_evidence",
        "overview_type": "supply_dependency_overview",
        "as_of_date": as_of_date, "authorized_program_scope": list(policy.allowed_program_ids),
        "dataset_version": next(iter(versions), None), "calculation_version": "supply-overview-v1",
        "program_ids": sorted({row["program_id"] for row in dependencies}),
        "supplier_count": len(suppliers), "part_count": len(parts),
        "dependency_count": len(dependencies), "open_po_count": len(orders),
        "sole_source_part_count": sum(facts[1] for facts in parts.values()),
        "eol_part_count": sum(facts[2] == "EOL" for facts in parts.values()),
        "suppliers": [
            {"supplier_id": supplier, "part_ids": sorted(part_ids)}
            for supplier, part_ids in sorted(suppliers.items())
        ],
        "dependencies": dependencies, "schedule_impact_calculated": False,
        "limitations": list(LIMITATIONS),
    }


def render_overview(result):
    if result["status"] == "no_matching_evidence":
        return (
            f"No matching supply dependency evidence was found for {result['as_of_date']} "
            "within your authorized programs. This may mean a missing snapshot or no matching "
            "authorized dependencies; it does not establish that supplies are healthy."
        )
    def counted(value, noun):
        return f"{value} {noun}{'' if value == 1 else 's'}"

    return (
        f"Your supply dependency overview for {result['as_of_date']} includes "
        f"{counted(result['supplier_count'], 'supplier')}, {counted(result['part_count'], 'distinct part')}, and "
        f"{counted(result['dependency_count'], 'program/part relationship')} across {counted(len(result['program_ids']), 'program')}. "
        f"Sole-source parts: {result['sole_source_part_count']}; parts with recorded EOL status: "
        f"{result['eol_part_count']}; distinct contextual open purchase orders: {result['open_po_count']}. "
        "This is not an inventory balance, coverage assessment, or delivery forecast."
    )
