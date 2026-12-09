"""Deterministic, authorized material-readiness enrichment; not a schedule forecast."""

from collections import defaultdict
from datetime import date, timedelta
import json
import re

from exposure import AccessPolicy, CALCULATION_VERSION as EXPOSURE_VERSION, ExposureError, require


CALCULATION_VERSION = "allocated-material-readiness-v1"
DATASET_VERSION = "quartermaster-material-readiness-v1"
PLANNING_VERSION = "quartermaster-planning-inputs-v1"
CONTRACT_VERSION = "material-planning-inputs-v1"
MAX_EVIDENCE_ROWS = 200
MAX_ALLOCATIONS = 200
MAX_JSON_CHARACTERS = 50000
FIELDS = (
    "SupplierId", "ProgramId", "PartNumber", "BOMId", "DemandId", "MilestoneId",
    "RequiredQuantity", "QuantityUnit", "NeedByDate", "LatestMaterialReadyDate",
    "BufferCalendarDays", "InventoryEvidence", "PurchaseOrderEvidence",
    "SourceDemandTable", "SourceBufferTable", "SourcePartTable", "SourceBOMTable",
    "PlanningDatasetVersion", "DependencyDatasetVersion", "InputContractVersion",
    "CalculationVersion", "DatasetVersion", "AsOfDate", "IsSynthetic",
)
STOCK_FIELDS = {
    "allocation_id", "inventory_id", "location_id", "on_hand_quantity",
    "quarantined_quantity", "allocated_quantity", "source_balance_table",
    "source_allocation_table",
}
PO_FIELDS = {
    "allocation_id", "po_number", "part_number", "supplier_id", "po_quantity",
    "allocated_quantity", "promise_date", "expected_receipt_date",
    "receiving_calendar_days", "available_date", "source_po_table",
    "source_allocation_table",
}
LIMITATIONS = [
    "Synthetic, explicitly allocated material only; unreserved stock and POs are not reassigned.",
    "Delay adds calendar days to the selected supplier's planned incoming receipts; receiving allowances are unchanged.",
    "Partial allocation means unknown completion, not a zero-day delay or proof that the buffer is sufficient.",
    "Buffers are shared milestone material allowances, not independent float to sum across parts.",
    "Only modeled demands for the exposed dependencies are assessed, not every activity or material at a milestone.",
    "No critical path, working calendar, approved alternates, or downstream program delivery-slip forecast is calculated.",
]


def identifier(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"[0-9]{3,8}", value)


def quantity(value, positive=False):
    return type(value) is int and (1 if positive else 0) <= value <= 2147483647


def iso_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ExposureError("Expected YYYY-MM-DD material date.") from None
    require(parsed.isoformat() == value, "Expected YYYY-MM-DD material date.")
    return parsed


def allocation_json(value, fields):
    require(isinstance(value, str) and len(value) <= MAX_JSON_CHARACTERS, "Invalid or oversized allocation evidence.")
    try:
        rows = json.loads(value)
    except (TypeError, ValueError):
        raise ExposureError("Invalid allocation JSON.") from None
    require(
        isinstance(rows, list) and len(rows) <= MAX_ALLOCATIONS
        and all(isinstance(row, dict) and set(row) == fields for row in rows),
        "Unexpected allocation evidence fields or row limit.",
    )
    return rows


def ready_date(events, required):
    available = 0
    for when, amount in sorted(events):
        available += amount
        if available >= required:
            return when
    return None


def timing(ready, need_by, latest):
    if ready is None:
        return {
            "material_ready_date": None, "days_after_need_by": None,
            "days_beyond_buffer": None, "buffer_remaining_days": None,
            "status": "insufficient_allocated_supply",
        }
    return {
        "material_ready_date": ready.isoformat(),
        "days_after_need_by": max(0, (ready - need_by).days),
        "days_beyond_buffer": max(0, (ready - latest).days),
        "buffer_remaining_days": (latest - need_by).days - min(
            (latest - need_by).days, max(0, (ready - need_by).days),
        ),
        "status": "on_time_for_material_need" if ready <= need_by else (
            "within_material_buffer" if ready <= latest else "beyond_material_buffer"
        ),
    }


def get_material_readiness(connection, policy, *, exposure):
    require(isinstance(policy, AccessPolicy) and isinstance(exposure, dict), "Trusted policy and exposure evidence are required.")
    supplier = exposure["supplier_id"]
    delay = exposure["hypothetical_delay_days"]
    snapshot = iso_date(exposure["as_of_date"])
    require(identifier(supplier, "DEMO-SUP-") and type(delay) is int and 0 <= delay <= 365, "Invalid supplier or hypothetical delay.")
    require(
        exposure["authorized_program_scope"] == list(policy.allowed_program_ids)
        and exposure["calculation_version"] == EXPOSURE_VERSION
        and exposure["schedule_impact_calculated"] is False
        and exposure["status"] in ("ok", "no_matching_exposure"),
        "Exposure does not match the authorized calculation.",
    )
    dependencies = set()
    for program in exposure["programs"]:
        require(program["program_id"] in policy.allowed_program_ids, "Unauthorized dependency program.")
        for part in program["evidence"]:
            key = (program["program_id"], part["part_number"], part["bom_id"])
            require(identifier(key[1], "DEMO-PART-") and identifier(key[2], "DEMO-BOM-") and key not in dependencies, "Invalid or duplicate exposure dependency.")
            dependencies.add(key)
    require(len(dependencies) <= MAX_EVIDENCE_ROWS, "Too many exposure dependencies.")
    result = {
        "status": "no_dependency_exposure", "supplier_id": supplier,
        "hypothetical_delay_days": delay, "as_of_date": snapshot.isoformat(),
        "authorized_program_scope": list(policy.allowed_program_ids),
        "calculation_version": CALCULATION_VERSION,
        "schedule_impact_calculated": False, "demands": [],
        "missing_planning_dependencies": [], "limitations": list(LIMITATIONS),
    }
    if not dependencies:
        return result
    placeholders = ",".join("?" for _ in policy.allowed_program_ids)
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT TOP (?) " + ",".join(f"[{field}]" for field in FIELDS)
            + f" FROM [{policy.sql_schema}].[qm_gold_material_readiness_evidence]"
            + f" WHERE [SupplierId] = ? AND [AsOfDate] = ? AND [ProgramId] IN ({placeholders})"
            + " ORDER BY [ProgramId], [DemandId]",
            MAX_EVIDENCE_ROWS + 1, supplier, snapshot, *policy.allowed_program_ids,
        )
        fetched = cursor.fetchmany(MAX_EVIDENCE_ROWS + 1)
    finally:
        cursor.close()
    require(len(fetched) <= MAX_EVIDENCE_ROWS, "Material evidence exceeds row limit.")
    seen_demands, seen_allocations, covered = set(), set(), set()
    stock_totals, po_totals = defaultdict(int), defaultdict(int)
    stock_facts, po_facts, milestones = {}, {}, {}
    allocation_count = 0
    for values in fetched:
        require(len(values) == len(FIELDS), "Unexpected material evidence columns.")
        row = dict(zip(FIELDS, values))
        dependency = (row["ProgramId"], row["PartNumber"], row["BOMId"])
        require(
            row["SupplierId"] == supplier and row["AsOfDate"] == snapshot
            and dependency in dependencies and row["ProgramId"] in policy.allowed_program_ids,
            "Material evidence violates authorized exposure scope.",
        )
        require(
            row["IsSynthetic"] is True and row["CalculationVersion"] == CALCULATION_VERSION
            and row["DatasetVersion"] == DATASET_VERSION and row["PlanningDatasetVersion"] == PLANNING_VERSION
            and row["DependencyDatasetVersion"] == exposure["dataset_version"]
            and row["InputContractVersion"] == CONTRACT_VERSION,
            "Material evidence has unsupported classification or versions.",
        )
        require(
            row["SourceDemandTable"] == "qm_silver_program_demand"
            and row["SourceBufferTable"] == "qm_silver_schedule_buffer"
            and row["SourcePartTable"] == "qm_silver_part" and row["SourceBOMTable"] == "qm_silver_bom",
            "Unexpected material source lineage.",
        )
        require(
            identifier(row["DemandId"], "DEMO-DEMAND-") and row["DemandId"] not in seen_demands
            and identifier(row["MilestoneId"], "DEMO-MILESTONE-")
            and quantity(row["RequiredQuantity"], True) and row["QuantityUnit"] == "EA",
            "Invalid demand identity, quantity or unit.",
        )
        need_by, latest = row["NeedByDate"], row["LatestMaterialReadyDate"]
        require(
            type(need_by) is date and type(latest) is date and need_by >= snapshot
            and quantity(row["BufferCalendarDays"]) and (latest - need_by).days == row["BufferCalendarDays"],
            "Invalid milestone dates or buffer.",
        )
        milestone = (row["ProgramId"], need_by, latest, row["BufferCalendarDays"])
        require(row["MilestoneId"] not in milestones or milestones[row["MilestoneId"]] == milestone, "Conflicting shared milestone.")
        milestones[row["MilestoneId"]] = milestone
        stock = allocation_json(row["InventoryEvidence"], STOCK_FIELDS)
        orders = allocation_json(row["PurchaseOrderEvidence"], PO_FIELDS)
        allocation_count += len(stock) + len(orders)
        require(allocation_count <= MAX_ALLOCATIONS, "Total allocation evidence exceeds row limit.")
        reserved = 0
        pairs = set()
        for item in stock:
            require(
                identifier(item["allocation_id"], "DEMO-INV-ALLOC-")
                and item["allocation_id"] not in seen_allocations
                and identifier(item["inventory_id"], "DEMO-INVENTORY-")
                and identifier(item["location_id"], "DEMO-LOC-")
                and item["inventory_id"] not in pairs,
                "Invalid or duplicate inventory allocation.",
            )
            require(
                quantity(item["on_hand_quantity"]) and quantity(item["quarantined_quantity"])
                and quantity(item["allocated_quantity"], True)
                and item["quarantined_quantity"] <= item["on_hand_quantity"]
                and item["source_balance_table"] == "qm_silver_inventory_balance"
                and item["source_allocation_table"] == "qm_silver_inventory_allocation",
                "Invalid stock quantities or lineage.",
            )
            facts = (row["PartNumber"], item["location_id"], item["on_hand_quantity"], item["quarantined_quantity"])
            key = item["inventory_id"]
            require(key not in stock_facts or stock_facts[key] == facts, "Conflicting shared stock.")
            stock_facts[key] = facts
            stock_totals[key] += item["allocated_quantity"]
            require(stock_totals[key] <= item["on_hand_quantity"] - item["quarantined_quantity"], "Stock allocated more than once beyond capacity.")
            reserved += item["allocated_quantity"]
            pairs.add(key)
            seen_allocations.add(item["allocation_id"])
        baseline_events, delayed_events, supplied = [(snapshot, reserved)], [(snapshot, reserved)], 0
        pairs = set()
        for item in orders:
            require(
                identifier(item["allocation_id"], "DEMO-PO-ALLOC-")
                and item["allocation_id"] not in seen_allocations and identifier(item["po_number"], "DEMO-PO-")
                and item["po_number"] not in pairs and item["part_number"] == row["PartNumber"]
                and item["supplier_id"] == supplier and quantity(item["po_quantity"], True)
                and quantity(item["allocated_quantity"], True) and quantity(item["receiving_calendar_days"])
                and item["source_po_table"] == "qm_silver_purchase_order"
                and item["source_allocation_table"] == "qm_silver_po_allocation",
                "Invalid incoming supply identity, quantity or lineage.",
            )
            promise = iso_date(item["promise_date"])
            receipt = iso_date(item["expected_receipt_date"])
            available = iso_date(item["available_date"])
            require(receipt >= snapshot and (available - receipt).days == item["receiving_calendar_days"], "Invalid incoming receipt/availability plan.")
            key = item["po_number"]
            facts = (row["PartNumber"], supplier, item["po_quantity"], promise, receipt, available, item["receiving_calendar_days"])
            require(key not in po_facts or po_facts[key] == facts, "Conflicting shared incoming supply.")
            po_facts[key] = facts
            po_totals[key] += item["allocated_quantity"]
            require(po_totals[key] <= item["po_quantity"], "PO allocated more than once beyond capacity.")
            try:
                delayed = available + timedelta(days=delay)
            except OverflowError:
                raise ExposureError("Delayed date exceeds supported date range.") from None
            item["delayed_available_date"] = delayed.isoformat()
            supplied += item["allocated_quantity"]
            baseline_events.append((available, item["allocated_quantity"]))
            delayed_events.append((delayed, item["allocated_quantity"]))
            pairs.add(key)
            seen_allocations.add(item["allocation_id"])
        required = row["RequiredQuantity"]
        require(reserved + supplied <= required, "Combined allocations exceed demand.")
        baseline = timing(ready_date(baseline_events, required), need_by, latest)
        delayed = timing(ready_date(delayed_events, required), need_by, latest)
        additional = None if delayed["days_beyond_buffer"] is None else max(
            0, delayed["days_beyond_buffer"] - baseline["days_beyond_buffer"],
        )
        result["demands"].append({
            "program_id": row["ProgramId"], "part_number": row["PartNumber"], "bom_id": row["BOMId"],
            "demand_id": row["DemandId"], "milestone_id": row["MilestoneId"], "required_quantity": required,
            "quantity_unit": "EA", "reserved_on_hand_quantity": reserved, "allocated_po_quantity": supplied,
            "unallocated_quantity": required - reserved - supplied, "need_by_date": need_by.isoformat(),
            "latest_material_ready_date": latest.isoformat(), "buffer_calendar_days": row["BufferCalendarDays"],
            "baseline": baseline, "delayed": delayed, "additional_days_beyond_buffer": additional,
            "inventory_evidence": stock, "purchase_order_evidence": orders,
            "sources": {"demand": {"table": row["SourceDemandTable"], "record_id": row["DemandId"]},
                        "buffer": {"table": row["SourceBufferTable"], "record_id": row["MilestoneId"]}},
        })
        seen_demands.add(row["DemandId"])
        covered.add(dependency)
    result["missing_planning_dependencies"] = [
        {"program_id": program, "part_number": part, "bom_id": bom}
        for program, part, bom in sorted(dependencies - covered)
    ]
    result["status"] = "no_planning_data" if not result["demands"] else (
        "partial_planning_data" if dependencies - covered else "ok"
    )
    result["dataset_version"] = DATASET_VERSION if result["demands"] else None
    result["planning_dataset_version"] = PLANNING_VERSION if result["demands"] else None
    result["dependency_dataset_version"] = exposure["dataset_version"]
    return result
