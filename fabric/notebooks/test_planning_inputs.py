import contextlib
from copy import deepcopy
from datetime import date
import io
import unittest
from unittest.mock import Mock

from test_silver_gold import code_cells


def records_from_layers(layers):
    return {
        name: [dict(zip([field.split()[0] for field in schema.split(",")], row)) for row in rows]
        for name, (rows, schema) in layers.items()
    }


class PlanningInputTests(unittest.TestCase):
    def setUp(self):
        bronze = {}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code_cells("load_synthetic_bronze.ipynb")[1], bronze)
        sources = {
            name.removeprefix("qm_bronze_"): rows
            for name, rows in records_from_layers(bronze["datasets"]).items()
        }
        silver = {}
        exec(code_cells("build_silver_gold.ipynb")[1], silver)
        layers = records_from_layers(silver["build_layers"](sources))
        self.sources = {
            entity: layers["qm_silver_" + entity]
            for entity in ("program", "part", "bom", "purchase_order")
        }
        self.cells = code_cells("build_planning_inputs.ipynb")
        self.namespace = {}
        exec(self.cells[1], self.namespace)
        self.records = deepcopy(self.namespace["planning_records"])

    def build(self):
        return self.namespace["build_planning_inputs"](self.sources, self.records)

    def test_typed_additive_data_preserves_inputs_and_explicit_lineage(self):
        before = deepcopy((self.sources, self.records))
        output = self.build()
        self.assertEqual((self.sources, self.records), before)
        rows = records_from_layers(output)
        self.assertEqual(
            {name.removeprefix("qm_silver_"): len(values) for name, values in rows.items() if name.startswith("qm_silver_")},
            {"inventory_balance": 5, "schedule_buffer": 5, "program_demand": 6,
             "inventory_allocation": 5, "po_allocation": 5},
        )
        for entity in self.records:
            id_field, _ = self.namespace["ID_FIELDS"][entity]
            for bronze, silver in zip(rows["qm_bronze_" + entity], rows["qm_silver_" + entity]):
                self.assertEqual(silver["SourceTable"], "qm_bronze_" + entity)
                self.assertEqual(silver["SourceRecordId"], bronze[id_field])
                self.assertEqual(silver["DependencyDatasetVersion"], "quartermaster-starter-v1")
                for field in bronze:
                    if field.endswith("Date"):
                        self.assertEqual(silver[field], date.fromisoformat(bronze[field]))
                    else:
                        self.assertEqual(silver[field], bronze[field])
        first = rows["qm_silver_program_demand"][0]
        self.assertEqual(first["RequiredQuantity"], 80)
        self.assertEqual(self.sources["bom"][0]["Quantity"], 2)
        supply = rows["qm_silver_po_allocation"][0]
        self.assertEqual(supply["PONumber"], "DEMO-PO-009")
        self.assertEqual(supply["AvailableDate"], date(2026, 12, 31))

    def test_shared_stock_and_po_are_not_duplicated_per_program(self):
        rows = records_from_layers(self.build())
        reservations = rows["qm_silver_inventory_allocation"]
        shared = [row for row in reservations if row["InventoryId"] == "DEMO-INVENTORY-004"]
        self.assertEqual({row["DemandId"] for row in shared}, {"DEMO-DEMAND-004", "DEMO-DEMAND-005"})
        self.assertEqual(sum(row["AllocatedQuantity"] for row in shared), 15)
        supply = [row for row in rows["qm_silver_po_allocation"] if row["PONumber"] == "DEMO-PO-007"]
        self.assertEqual(sum(row["AllocatedQuantity"] for row in supply), 45)
        partial = sum(row["AllocatedQuantity"] for row in reservations + rows["qm_silver_po_allocation"] if row["DemandId"] == "DEMO-DEMAND-005")
        self.assertEqual(partial, 20)
        self.assertEqual(rows["qm_silver_program_demand"][4]["RequiredQuantity"], 30)
        self.records["inventory_allocation"] = []
        self.records["po_allocation"] = []
        empty = self.build()
        self.assertEqual(empty["qm_silver_inventory_allocation"][0], [])
        self.assertEqual(empty["qm_silver_po_allocation"][0], [])

    def test_allocation_validation_rejects_overcommit_or_wrong_dependencies(self):
        original = deepcopy(self.records)
        cases = (
            ("Inventory overallocated", "inventory_allocation", 4, {"AllocatedQuantity": 6}),
            ("Combined inventory/PO", "po_allocation", 0, {"AllocatedQuantity": 61}),
            ("PO overallocated", "po_allocation", 3, {"AllocatedQuantity": 41}),
            ("Orphan inventory allocation", "inventory_allocation", 0, {"InventoryId": "DEMO-INVENTORY-999"}),
            ("Orphan PO allocation", "po_allocation", 0, {"DemandId": "DEMO-DEMAND-999"}),
            ("Inventory allocation part mismatch", "inventory_allocation", 0, {"InventoryId": "DEMO-INVENTORY-002"}),
            ("match an open part order", "po_allocation", 0, {"PONumber": "DEMO-PO-001"}),
            ("match an open part order", "po_allocation", 0, {"PONumber": "DEMO-PO-005"}),
            ("Invalid allocation quantity", "inventory_allocation", 0, {"AllocatedQuantity": 0}),
            ("Invalid allocation quantity", "po_allocation", 0, {"AllocatedQuantity": True}),
            ("Conflicting receipt plans", "po_allocation", 3, {"ExpectedReceiptDate": "2026-12-16", "AvailableDate": "2026-12-18"}),
            ("Invalid receipt/availability", "po_allocation", 0, {"AvailableDate": "2026-12-30"}),
            ("Invalid receipt/availability", "po_allocation", 0, {"ExpectedReceiptDate": "2026-11-29", "AvailableDate": "2026-12-01"}),
        )
        for message, entity, index, change in cases:
            with self.subTest(message=message, change=change):
                self.records = deepcopy(original)
                self.records[entity][index].update(change)
                with self.assertRaisesRegex(ValueError, message):
                    self.build()

    def test_missing_inventory_and_invalid_demand_or_buffers_are_rejected(self):
        original = deepcopy(self.records)
        for message, entity, index, change in (
            ("Invalid inventory balance", "inventory_balance", 0, {"QuarantinedQuantity": 31}),
            ("Invalid inventory balance", "inventory_balance", 0, {"OnHandQuantity": -1}),
            ("Orphan inventory part", "inventory_balance", 0, {"PartNumber": "DEMO-PART-999"}),
            ("Orphan milestone", "schedule_buffer", 0, {"ProgramId": "DEMO-PROG-999"}),
            ("Buffer dates/day count", "schedule_buffer", 0, {"BufferCalendarDays": 14}),
            ("Buffer dates/day count", "schedule_buffer", 0, {"LatestMaterialReadyDate": "2027-01-14"}),
            ("Invalid buffer calendar", "schedule_buffer", 0, {"CalendarBasis": "WorkingDays"}),
            ("Past baseline", "schedule_buffer", 0, {"BaselineNeedByDate": "2026-11-30"}),
            ("Orphan demand", "program_demand", 0, {"MilestoneId": "DEMO-MILESTONE-999"}),
            ("program/part relationship", "program_demand", 0, {"ProgramId": "DEMO-PROG-002"}),
            ("program/part relationship", "program_demand", 0, {"PartNumber": "DEMO-PART-005"}),
            ("need-by/milestone", "program_demand", 0, {"NeedByDate": "2027-01-16"}),
            ("Invalid demand quantity", "program_demand", 0, {"RequiredQuantity": False}),
            ("Unsupported quantity unit", "inventory_balance", 0, {"QuantityUnit": "KG"}),
        ):
            with self.subTest(message=message, change=change):
                self.records = deepcopy(original)
                self.records[entity][index].update(change)
                with self.assertRaisesRegex(ValueError, message):
                    self.build()
        self.records = deepcopy(original)
        self.records["inventory_balance"].pop()
        with self.assertRaisesRegex(ValueError, "Missing inventory balance"):
            self.build()

    def test_bad_snapshots_versions_duplicates_and_bounds_fail_closed(self):
        original_records, original_sources = deepcopy(self.records), deepcopy(self.sources)
        cases = (
            ("Invalid planning audit", lambda: self.records["program_demand"][0].update(IsSynthetic=False)),
            ("Invalid planning audit", lambda: self.records["program_demand"][0].update(DatasetVersion="other")),
            ("Invalid planning audit", lambda: self.records["program_demand"][0].update(InputContractVersion="other")),
            ("Mixed planning snapshot", lambda: self.records["inventory_balance"][0].update(AsOfDate="2026-12-02")),
            ("Unexpected planning fields", lambda: self.records["program_demand"][0].update(DelayDays=60)),
            ("duplicate planning ID", lambda: self.records["inventory_balance"].append(deepcopy(self.records["inventory_balance"][0]))),
            ("Duplicate part/location", lambda: self.records["inventory_balance"].append(dict(self.records["inventory_balance"][0], InventoryId="DEMO-INVENTORY-999"))),
            ("Duplicate inventory/demand", lambda: self.records["inventory_allocation"].append(dict(self.records["inventory_allocation"][0], InventoryAllocationId="DEMO-INV-ALLOC-999"))),
            ("Duplicate PO/demand", lambda: self.records["po_allocation"].append(dict(self.records["po_allocation"][0], SupplyAllocationId="DEMO-PO-ALLOC-999"))),
            ("Mixed dependency versions", lambda: self.sources["part"][0].update(DatasetVersion="other")),
            ("mixed dependency snapshot", lambda: self.sources["program"][0].update(AsOfDate=date(2026, 12, 2))),
            ("Non-synthetic", lambda: self.sources["bom"][0].update(IsSynthetic=False)),
            ("mismatched PO dependency", lambda: self.sources["purchase_order"][8].update(SupplierId="DEMO-SUP-004")),
            ("Invalid direct BOM", lambda: self.sources["bom"][0].update(Level=2)),
            ("Invalid source PO quantity", lambda: self.sources["purchase_order"][8].update(Quantity=-1)),
        )
        for message, change in cases:
            with self.subTest(message=message):
                self.records, self.sources = deepcopy(original_records), deepcopy(original_sources)
                change()
                with self.assertRaisesRegex(ValueError, message):
                    self.build()
        self.records, self.sources = deepcopy(original_records), deepcopy(original_sources)
        self.records["program_demand"][0]["NeedByDate"] = "2027-02-30"
        with self.assertRaises(ValueError):
            self.build()
        self.namespace["MAX_SOURCE_ROWS"] = 2
        with self.assertRaisesRegex(ValueError, "row limit"):
            self.build()

    def test_write_guards_and_validation_precede_all_new_table_writes(self):
        spark = Mock()
        self.namespace["spark"] = spark
        self.namespace["planning_records"] = self.records
        with self.assertRaisesRegex(RuntimeError, "Verify"):
            exec(self.cells[2], self.namespace)
        self.assertEqual(spark.mock_calls, [])
        confirmed = self.cells[2].replace("CONFIRM_TARGET = False", "CONFIRM_TARGET = True")
        spark.catalog.tableExists.return_value = True
        with self.assertRaisesRegex(RuntimeError, "Refusing to overwrite"):
            exec(confirmed, self.namespace)
        spark.table.assert_not_called()
        spark.createDataFrame.assert_not_called()
        spark.catalog.tableExists.return_value = False

        def source_reads():
            return [[Mock(asDict=Mock(return_value=row)) for row in rows] for rows in self.sources.values()]

        spark.table.return_value.limit.return_value.collect.side_effect = source_reads()
        self.records["po_allocation"][0]["AllocatedQuantity"] = 61
        with self.assertRaisesRegex(ValueError, "Combined inventory/PO"):
            exec(confirmed, self.namespace)
        spark.createDataFrame.assert_not_called()
        self.records["po_allocation"][0]["AllocatedQuantity"] = 60
        output = self.build()
        frames = {name: Mock() for name in output}
        spark.table.return_value.limit.return_value.collect.side_effect = source_reads()
        spark.table.return_value.count.side_effect = [len(rows) for rows, _ in output.values()]
        spark.createDataFrame.side_effect = list(frames.values())
        with contextlib.redirect_stdout(io.StringIO()):
            exec(confirmed, self.namespace)
        self.assertEqual(set(frames), set(self.namespace["TARGETS"]))
        for name, frame in frames.items():
            frame.count.assert_called_once()
            frame.write.format.assert_called_once_with("delta")
            frame.write.format.return_value.mode.assert_called_once_with("errorifexists")
            frame.write.format.return_value.mode.return_value.saveAsTable.assert_called_once_with(name)


if __name__ == "__main__":
    unittest.main()
