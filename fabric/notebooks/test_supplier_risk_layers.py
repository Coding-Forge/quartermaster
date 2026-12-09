import contextlib
from copy import deepcopy
from datetime import date
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

from test_silver_gold import code_cells


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "foundry" / "tools"))
from exposure import AccessPolicy
from supplier_risk import FIELDS, get_supplier_risk_drivers


class SupplierRiskLayerTests(unittest.TestCase):
    def setUp(self):
        bronze = {}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code_cells("load_synthetic_bronze.ipynb")[1], bronze)
        sources = {}
        for name, (rows, schema) in bronze["datasets"].items():
            fields = [field.split()[0] for field in schema.split(",")]
            sources[name.removeprefix("qm_bronze_")] = [dict(zip(fields, row)) for row in rows]
        silver = {}
        exec(code_cells("build_silver_gold.ipynb")[1], silver)
        self.inputs = {}
        for name, (rows, schema) in silver["build_layers"](sources).items():
            fields = [field.split()[0] for field in schema.split(",")]
            self.inputs[name] = [dict(zip(fields, row)) for row in rows]
        self.cells = code_cells("build_supplier_risk.ipynb")
        self.namespace = {}
        exec(self.cells[1], self.namespace)

    def build(self):
        return self.namespace["build_supplier_risk"](*[
            self.inputs["qm_silver_" + entity] for entity in ("part", "bom", "purchase_order")
        ])

    def run_tool(self, rows, supplier="DEMO-SUP-001"):
        connection = Mock()
        connection.cursor.return_value.fetchmany.return_value = [
            row for row in rows if row[0] == supplier and row[1] == "DEMO-PROG-001"
        ]
        return get_supplier_risk_drivers(
            connection, AccessPolicy(("DEMO-PROG-001",)),
            supplier_id=supplier, as_of_date="2026-12-01",
        )

    def test_existing_silver_fixture_produces_scoped_indicators_without_reading_scores(self):
        before = deepcopy(self.inputs)
        rows, schema = self.build()
        self.assertEqual(self.inputs, before)
        self.assertEqual(len(rows), 12)
        self.assertEqual(tuple(field.split()[0] for field in schema.split(",")), FIELDS)
        result = self.run_tool(rows)
        self.assertEqual(result["part_count"], 1)
        self.assertEqual(result["sole_source_part_count"], 1)
        self.assertEqual(result["eol_part_count"], 0)
        self.assertEqual(result["open_po_ids"], ["DEMO-PO-009"])
        self.assertEqual(result["overdue_open_po_count"], 0)
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        without_orders = self.run_tool(rows, "DEMO-SUP-002")
        self.assertEqual(without_orders["sole_source_part_count"], 0)
        self.assertIsNone(without_orders["overdue_open_po_share"])

    def test_only_open_orders_are_included_and_due_today_is_not_overdue(self):
        pos = self.inputs["qm_silver_purchase_order"]
        pos[0].update(PromiseDate=date(2026, 1, 1))
        pos[8].update(PromiseDate=date(2026, 11, 30))
        rows, _ = self.build()
        result = self.run_tool(rows)
        self.assertEqual(result["open_po_ids"], ["DEMO-PO-009"])
        self.assertEqual(result["overdue_po_ids"], ["DEMO-PO-009"])
        pos[8]["PromiseDate"] = date(2026, 12, 1)
        self.assertEqual(self.run_tool(self.build()[0])["overdue_po_ids"], [])
        self.inputs["qm_silver_purchase_order"] = []
        self.assertIsNone(self.run_tool(self.build()[0])["overdue_open_po_share"])

    def test_invalid_inputs_are_rejected_before_writing(self):
        cases = (
            ("Mixed dependency", "qm_silver_part", "DatasetVersion", "other"),
            ("Non-synthetic", "qm_silver_bom", "IsSynthetic", False),
            ("Invalid part", "qm_silver_part", "SoleSource", 1),
            ("Orphan BOM", "qm_silver_bom", "PartNumber", "DEMO-PART-999"),
            ("Only direct", "qm_silver_bom", "Level", 2),
            ("PO status/date", "qm_silver_purchase_order", "Status", "Open"),
            ("Delivery after", "qm_silver_purchase_order", "ActualDate", date(2027, 1, 1)),
            ("Invalid PO date", "qm_silver_purchase_order", "PromiseDate", "2026-12-01"),
            ("mismatched PO", "qm_silver_purchase_order", "SupplierId", "DEMO-SUP-999"),
        )
        for message, table, field, value in cases:
            with self.subTest(message=message):
                inputs = deepcopy(self.inputs)
                self.inputs[table][0][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    self.build()
                self.inputs = inputs
        for table, message in (
            ("qm_silver_part", "Duplicate part"),
            ("qm_silver_bom", "Duplicate BOM"),
            ("qm_silver_purchase_order", "duplicate PO"),
        ):
            with self.subTest(table=table):
                self.inputs[table].append(deepcopy(self.inputs[table][0]))
                with self.assertRaisesRegex(ValueError, message):
                    self.build()
                self.inputs[table].pop()
        self.namespace["MAX_SOURCE_ROWS"] = 2
        with self.assertRaisesRegex(ValueError, "row limit"):
            self.build()

    def test_guards_and_write_target_preserve_existing_tables(self):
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
            [Mock(asDict=Mock(return_value=row)) for row in self.inputs["qm_silver_" + entity]]
            for entity in ("part", "bom", "purchase_order")
        ]
        spark.table.return_value.count.return_value = 12
        with contextlib.redirect_stdout(io.StringIO()):
            exec(confirmed, self.namespace)
        frame = spark.createDataFrame.return_value
        frame.write.format.return_value.mode.assert_called_once_with("errorifexists")
        frame.write.format.return_value.mode.return_value.saveAsTable.assert_called_once_with("qm_gold_supplier_risk_evidence")


if __name__ == "__main__":
    unittest.main()
