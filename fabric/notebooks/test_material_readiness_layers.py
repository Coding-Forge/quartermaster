from copy import deepcopy
from datetime import date
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

from test_planning_inputs import records_from_layers
from test_silver_gold import code_cells


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "foundry" / "tools"))
from exposure import AccessPolicy, ExposureError, get_program_exposure
from material_readiness import FIELDS, get_material_readiness


class MaterialReadinessTests(unittest.TestCase):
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
        self.dependencies = silver["build_layers"](sources)
        typed = records_from_layers(self.dependencies)
        planning = {}
        exec(code_cells("build_planning_inputs.ipynb")[1], planning)
        core = {entity: typed["qm_silver_" + entity] for entity in ("program", "part", "bom", "purchase_order")}
        plans = records_from_layers(planning["build_planning_inputs"](core, planning["planning_records"]))
        self.sources = core | {entity: plans["qm_silver_" + entity] for entity in planning["SCHEMAS"]}
        self.cells = code_cells("build_material_readiness.ipynb")
        self.namespace = {}
        exec(self.cells[1], self.namespace)
        self.rows, self.schema = self.build()
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        self.connection = Mock()

    def build(self):
        return self.namespace["build_material_evidence"](self.sources)

    def exposure(self, supplier="DEMO-SUP-001", delay=60):
        connection = Mock()
        rows, _ = self.dependencies["qm_gold_exposure_evidence"]
        connection.cursor.return_value.fetchmany.return_value = [
            row for row in rows if row[0] == supplier and row[1] in self.policy.allowed_program_ids
        ]
        return get_program_exposure(
            connection, self.policy, supplier_id=supplier, delay_days=delay, as_of_date="2026-12-01",
        )

    def assess(self, supplier="DEMO-SUP-001", delay=60, rows=None):
        available = self.rows if rows is None else rows
        self.connection.cursor.return_value.fetchmany.return_value = [
            row for row in available if row[0] == supplier and row[1] in self.policy.allowed_program_ids
        ]
        return get_material_readiness(self.connection, self.policy, exposure=self.exposure(supplier, delay))

    def test_real_fixture_calculates_material_delay_not_program_slip(self):
        before = deepcopy(self.sources)
        rows, schema = self.build()
        self.assertEqual(self.sources, before)
        self.assertEqual(tuple(field.split()[0] for field in schema.split(",")), FIELDS)
        self.assertEqual(len(rows), 6)
        result = self.assess()
        demand = result["demands"][0]
        self.assertEqual(result["status"], "ok")
        self.assertEqual(demand["required_quantity"], 80)
        self.assertEqual(demand["reserved_on_hand_quantity"], 20)
        self.assertEqual(demand["allocated_po_quantity"], 60)
        self.assertEqual(demand["baseline"]["material_ready_date"], "2026-12-31")
        self.assertEqual(demand["delayed"]["material_ready_date"], "2027-03-01")
        self.assertEqual(demand["delayed"]["days_after_need_by"], 45)
        self.assertEqual(demand["buffer_calendar_days"], 15)
        self.assertEqual(demand["delayed"]["days_beyond_buffer"], 30)
        self.assertEqual(demand["additional_days_beyond_buffer"], 30)
        self.assertFalse(result["schedule_impact_calculated"])
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        self.assertEqual(demand["purchase_order_evidence"][0]["po_number"], "DEMO-PO-009")
        call = self.connection.cursor.return_value.execute.call_args
        self.assertIn("[ProgramId] IN (?)", call.args[0])
        self.assertEqual(call.args[1:], (201, "DEMO-SUP-001", date(2026, 12, 1), "DEMO-PROG-001"))
        self.connection.cursor.return_value.close.assert_called_once()

    def test_need_by_and_buffer_boundaries_and_reserved_stock_only(self):
        for delay, expected_status, beyond in (
            (0, "on_time_for_material_need", 0), (15, "on_time_for_material_need", 0),
            (30, "within_material_buffer", 0), (31, "beyond_material_buffer", 1),
        ):
            with self.subTest(delay=delay):
                result = self.assess(delay=delay)["demands"][0]
                self.assertEqual(result["delayed"]["status"], expected_status)
                self.assertEqual(result["delayed"]["days_beyond_buffer"], beyond)
        stock_only = self.assess(supplier="DEMO-SUP-003", delay=365)["demands"][0]
        self.assertEqual(stock_only["reserved_on_hand_quantity"], 15)
        self.assertEqual(stock_only["allocated_po_quantity"], 0)
        self.assertEqual(stock_only["delayed"]["material_ready_date"], "2026-12-01")
        self.assertEqual(stock_only["delayed"]["days_beyond_buffer"], 0)

    def test_partial_supply_is_unknown_not_zero_and_shared_buffer_is_not_summed(self):
        self.policy = AccessPolicy(("DEMO-PROG-003",))
        result = self.assess("DEMO-SUP-004", 0)
        partial, covered = result["demands"]
        self.assertEqual(partial["unallocated_quantity"], 10)
        self.assertEqual(partial["delayed"]["status"], "insufficient_allocated_supply")
        self.assertIsNone(partial["delayed"]["material_ready_date"])
        self.assertIsNone(partial["delayed"]["buffer_remaining_days"])
        self.assertIsNone(partial["additional_days_beyond_buffer"])
        self.assertEqual(covered["delayed"]["days_after_need_by"], 2)
        self.assertEqual(covered["delayed"]["buffer_remaining_days"], 3)
        self.assertEqual(partial["milestone_id"], covered["milestone_id"])
        self.assertEqual(partial["buffer_calendar_days"], 5)
        self.assertEqual(covered["buffer_calendar_days"], 5)
        delayed = self.assess("DEMO-SUP-004", 10)["demands"][1]
        self.assertEqual(delayed["delayed"]["days_beyond_buffer"], 7)
        self.assertEqual(delayed["additional_days_beyond_buffer"], 7)

    def test_existing_lateness_is_not_attributed_entirely_to_the_new_delay(self):
        self.policy = AccessPolicy(("DEMO-PROG-003",))
        rows = deepcopy(self.rows)
        index = FIELDS.index("PurchaseOrderEvidence")
        changed = list(rows[-1])
        orders = json.loads(changed[index])
        orders[0].update(expected_receipt_date="2026-12-30", available_date="2027-01-01")
        changed[index] = json.dumps(orders)
        rows[-1] = tuple(changed)
        result = self.assess("DEMO-SUP-004", 5, rows)["demands"][1]
        self.assertEqual(result["baseline"]["days_beyond_buffer"], 5)
        self.assertEqual(result["delayed"]["days_beyond_buffer"], 10)
        self.assertEqual(result["additional_days_beyond_buffer"], 5)

    def test_missing_and_partial_planning_are_explicit_and_no_exposure_skips_sql(self):
        result = self.assess(rows=[])
        self.assertEqual(result["status"], "no_planning_data")
        self.assertEqual(result["missing_planning_dependencies"][0]["part_number"], "DEMO-PART-001")
        self.policy = AccessPolicy(("DEMO-PROG-001", "DEMO-PROG-002"))
        result = self.assess(rows=[self.rows[0]])
        self.assertEqual(result["status"], "partial_planning_data")
        self.assertEqual(result["missing_planning_dependencies"][0]["program_id"], "DEMO-PROG-002")
        self.connection.reset_mock()
        result = self.assess("DEMO-SUP-999")
        self.assertEqual(result["status"], "no_dependency_exposure")
        self.connection.cursor.assert_not_called()

    def test_runtime_scope_lineage_bounds_dates_and_allocation_tampering_fail(self):
        original = self.rows[0]
        mutations = (
            ("ProgramId", "DEMO-PROG-002"), ("SupplierId", "DEMO-SUP-999"),
            ("IsSynthetic", False), ("PlanningDatasetVersion", "other"),
            ("DependencyDatasetVersion", "other"), ("SourceDemandTable", "untrusted"),
            ("BufferCalendarDays", 14), ("QuantityUnit", "KG"),
            ("RequiredQuantity", True), ("InventoryEvidence", "invalid-json"),
            ("InventoryEvidence", " " * 50001),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=repr(value)[:50]):
                row = list(original)
                row[FIELDS.index(field)] = value
                self.connection.cursor.return_value.fetchmany.return_value = [tuple(row)]
                with self.assertRaises((ExposureError, ValueError)):
                    get_material_readiness(self.connection, self.policy, exposure=self.exposure())
        for field, change in (
            ("InventoryEvidence", {"allocated_quantity": 26}),
            ("InventoryEvidence", {"source_allocation_table": "untrusted"}),
            ("PurchaseOrderEvidence", {"allocated_quantity": 61}),
            ("PurchaseOrderEvidence", {"supplier_id": "DEMO-SUP-999"}),
            ("PurchaseOrderEvidence", {"available_date": "2026-12-30"}),
            ("PurchaseOrderEvidence", {"expected_receipt_date": "2026-11-29", "available_date": "2026-12-01"}),
        ):
            with self.subTest(field=field, change=change):
                row = list(original)
                entries = json.loads(row[FIELDS.index(field)])
                entries[0].update(change)
                row[FIELDS.index(field)] = json.dumps(entries)
                self.connection.cursor.return_value.fetchmany.return_value = [tuple(row)]
                with self.assertRaises(ExposureError):
                    get_material_readiness(self.connection, self.policy, exposure=self.exposure())
        self.connection.cursor.return_value.fetchmany.return_value = [original] * 201
        with self.assertRaisesRegex(ExposureError, "row limit"):
            get_material_readiness(self.connection, self.policy, exposure=self.exposure())

    def test_gold_rejects_global_overallocation_inconsistent_versions_and_dates(self):
        original = deepcopy(self.sources)
        for message, entity, index, change in (
            ("Inventory overallocated", "inventory_allocation", 4, {"AllocatedQuantity": 6}),
            ("PO overallocated", "po_allocation", 3, {"AllocatedQuantity": 41}),
            ("Combined allocations", "po_allocation", 0, {"AllocatedQuantity": 61}),
            ("Invalid planning lineage", "program_demand", 0, {"SourceRecordId": "DEMO-DEMAND-999"}),
            ("Planning/dependency", "program_demand", 0, {"DependencyDatasetVersion": "other"}),
            ("mixed snapshot", "schedule_buffer", 0, {"AsOfDate": date(2026, 12, 2)}),
            ("Buffer dates/day", "schedule_buffer", 0, {"BufferCalendarDays": 10}),
            ("Conflicting PO receipt", "po_allocation", 3, {"ExpectedReceiptDate": date(2026, 12, 16), "AvailableDate": date(2026, 12, 18)}),
            ("open part order", "po_allocation", 0, {"PONumber": "DEMO-PO-001"}),
        ):
            with self.subTest(message=message):
                self.sources = deepcopy(original)
                self.sources[entity][index].update(change)
                with self.assertRaisesRegex(ValueError, message):
                    self.build()

    def test_gold_write_requires_confirmation_and_only_targets_new_output(self):
        spark = Mock()
        self.namespace["spark"] = spark
        with self.assertRaisesRegex(RuntimeError, "Verify"):
            exec(self.cells[2], self.namespace)
        self.assertEqual(spark.mock_calls, [])
        confirmed = self.cells[2].replace("CONFIRM_TARGET = False", "CONFIRM_TARGET = True")
        spark.catalog.tableExists.return_value = True
        with self.assertRaisesRegex(RuntimeError, "Refusing to overwrite"):
            exec(confirmed, self.namespace)
        spark.table.assert_not_called()
        spark.catalog.tableExists.return_value = False
        spark.table.return_value.limit.return_value.collect.side_effect = [
            [Mock(asDict=Mock(return_value=row)) for row in self.sources[entity]]
            for entity in self.namespace["DEPENDENCIES"] | self.namespace["PLANNING"]
        ]
        spark.table.return_value.count.return_value = 6
        with contextlib.redirect_stdout(io.StringIO()):
            exec(confirmed, self.namespace)
        frame = spark.createDataFrame.return_value
        frame.write.format.return_value.mode.assert_called_once_with("errorifexists")
        frame.write.format.return_value.mode.return_value.saveAsTable.assert_called_once_with("qm_gold_material_readiness_evidence")


if __name__ == "__main__":
    unittest.main()
