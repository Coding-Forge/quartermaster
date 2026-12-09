import json
from pathlib import Path
import unittest
from unittest.mock import Mock


NOTEBOOK = Path(__file__).with_name("load_synthetic_bronze.ipynb")


class SyntheticBronzeTests(unittest.TestCase):
    def setUp(self):
        notebook = json.loads(NOTEBOOK.read_text())
        self.cells = [
            "".join(cell["source"])
            for cell in notebook["cells"]
            if cell["cell_type"] == "code"
        ]
        self.namespace = {}
        exec(compile(self.cells[1], str(NOTEBOOK), "exec"), self.namespace)

    def test_relationships_and_exposure(self):
        data = self.namespace
        programs = {row[0] for row in data["programs"]}
        suppliers = {row[0] for row in data["suppliers"]}
        parts = {row[0]: row for row in data["parts"]}
        for rows, _ in data["datasets"].values():
            self.assertEqual(len(rows), len({row[0] for row in rows}))
        for part in parts.values():
            self.assertIn(part[2], suppliers)
        for _, program, part, quantity, level in data["bom"]:
            self.assertIn(program, programs)
            self.assertIn(part, parts)
            self.assertGreater(quantity, 0)
            self.assertEqual(level, 1)
        for _, supplier, part, quantity, promise, actual, status in data["purchase_orders"]:
            self.assertEqual(supplier, parts[part][2])
            self.assertGreater(quantity, 0)
            self.assertEqual(status == "Delivered", actual is not None)
            if actual:
                self.assertGreaterEqual(actual, promise)
                self.assertLessEqual(actual, data["AS_OF_DATE"].isoformat())
        exposed = {
            row[1] for row in data["bom"]
            if parts[row[2]][2] == "DEMO-SUP-001"
        }
        self.assertEqual(exposed, {"DEMO-PROG-001", "DEMO-PROG-002"})

    def test_confirmation_required_before_spark_access(self):
        spark = Mock()
        self.namespace["spark"] = spark
        with self.assertRaisesRegex(RuntimeError, "Verify the attached"):
            exec(compile(self.cells[2], str(NOTEBOOK), "exec"), self.namespace)
        self.assertEqual(spark.mock_calls, [])

    def test_existing_table_blocks_all_writes(self):
        spark = Mock()
        spark.catalog.tableExists.side_effect = lambda name: name == "qm_bronze_part"
        self.namespace["spark"] = spark
        confirmed = self.cells[2].replace("CONFIRM_TARGET = False", "CONFIRM_TARGET = True")
        with self.assertRaisesRegex(RuntimeError, "Refusing to overwrite"):
            exec(compile(confirmed, str(NOTEBOOK), "exec"), self.namespace)
        spark.createDataFrame.assert_not_called()


if __name__ == "__main__":
    unittest.main()
