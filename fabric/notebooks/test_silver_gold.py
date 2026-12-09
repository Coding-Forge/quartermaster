import contextlib
from copy import deepcopy
from datetime import date
import io
import json
from pathlib import Path
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).parent


def code_cells(name):
    notebook = json.loads((ROOT / name).read_text())
    return [
        "".join(cell["source"])
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
    ]


class SilverGoldTests(unittest.TestCase):
    def setUp(self):
        bronze = {}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code_cells("load_synthetic_bronze.ipynb")[1], bronze)
        self.sources = {}
        for name, (rows, schema) in bronze["datasets"].items():
            fields = [field.split()[0] for field in schema.split(",")]
            self.sources[name.removeprefix("qm_bronze_")] = [
                dict(zip(fields, row)) for row in rows
            ]
        self.cells = code_cells("build_silver_gold.ipynb")
        self.namespace = {}
        exec(self.cells[1], self.namespace)
        self.build = self.namespace["build_layers"]

    def test_typed_lineage_and_summary_without_po_fanout(self):
        extra = deepcopy(self.sources["purchase_order"][8])
        extra["PONumber"] = "DEMO-PO-011"
        self.sources["purchase_order"].append(extra)
        output = self.build(self.sources)
        evidence, _ = output["qm_gold_exposure_evidence"]
        self.assertEqual(len(evidence), 12)
        first = next(row for row in evidence if row[3] == "DEMO-BOM-001")
        self.assertEqual(first[:5], ("DEMO-SUP-001", "DEMO-PROG-001", "DEMO-PART-001", "DEMO-BOM-001", 2))
        self.assertEqual(first[7:9], (2, 180))
        self.assertEqual(json.loads(first[9]), ["DEMO-PO-009", "DEMO-PO-011"])
        self.assertFalse(first[16])
        self.assertIsInstance(first[-2], date)
        summaries, _ = output["qm_gold_program_exposure"]
        self.assertEqual(len(summaries), 10)
        exposed = [row for row in summaries if row[0] == "DEMO-SUP-001"]
        self.assertEqual([row[1] for row in exposed], ["DEMO-PROG-001", "DEMO-PROG-002"])
        self.assertEqual([row[2:6] for row in exposed], [(1, 1, 0, 1), (1, 1, 1, 1)])
        self.assertEqual(output["qm_silver_purchase_order"][0][0][5], date(2026, 11, 3))

    def test_invalid_inputs_are_rejected(self):
        cases = [
            ("duplicate key", lambda s: s["part"].append(deepcopy(s["part"][0]))),
            ("Orphan BOM", lambda s: s["bom"][0].update(PartNumber="DEMO-MISSING")),
            ("Mixed dataset", lambda s: s["program"][0].update(AsOfDate="2026-12-02")),
            ("non-synthetic", lambda s: s["part"][0].update(IsSynthetic=False)),
            ("Invalid quantity", lambda s: s["bom"][0].update(Quantity=-1)),
            ("Only direct", lambda s: s["bom"][0].update(Level=2)),
            ("PO status/date", lambda s: s["purchase_order"][0].update(ActualDate=None)),
            ("Delivery after", lambda s: s["purchase_order"][0].update(ActualDate="2027-01-01")),
            ("PO supplier", lambda s: s["purchase_order"][0].update(SupplierId="DEMO-SUP-004")),
            ("Duplicate direct", lambda s: s["bom"].append(dict(s["bom"][0], BOMId="DEMO-BOM-999"))),
        ]
        for message, change in cases:
            with self.subTest(message=message):
                sources = deepcopy(self.sources)
                change(sources)
                with self.assertRaisesRegex(ValueError, message):
                    self.build(sources)
        self.sources["program"][0]["AsOfDate"] = "not-a-date"
        with self.assertRaises(ValueError):
            self.build(self.sources)

    def test_source_row_bound(self):
        self.namespace["MAX_SOURCE_ROWS"] = 2
        with self.assertRaisesRegex(ValueError, "row limit"):
            self.build(self.sources)

    def test_write_guards_precede_source_reads(self):
        spark = Mock()
        self.namespace["spark"] = spark
        with self.assertRaisesRegex(RuntimeError, "Verify"):
            exec(self.cells[2], self.namespace)
        self.assertEqual(spark.mock_calls, [])
        spark.catalog.tableExists.return_value = True
        confirmed = self.cells[2].replace("CONFIRM_TARGET = False", "CONFIRM_TARGET = True")
        with self.assertRaisesRegex(RuntimeError, "Refusing to overwrite"):
            exec(confirmed, self.namespace)
        spark.table.assert_not_called()
        spark.createDataFrame.assert_not_called()


if __name__ == "__main__":
    unittest.main()
