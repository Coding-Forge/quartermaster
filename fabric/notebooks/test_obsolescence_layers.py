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
from obsolescence import FIELDS, get_obsolescence_exposure


class ObsolescenceLayerTests(unittest.TestCase):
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
        layers = silver["build_layers"](sources)
        self.inputs = {}
        for entity in ("part", "bom"):
            rows, schema = layers["qm_silver_" + entity]
            fields = [field.split()[0] for field in schema.split(",")]
            self.inputs[entity] = [dict(zip(fields, row)) for row in rows]
        self.cells = code_cells("build_obsolescence.ipynb")
        self.namespace = {}
        exec(self.cells[1], self.namespace)
        self.lifecycle = deepcopy(self.namespace["lifecycle_records"])

    def build(self):
        return self.namespace["build_obsolescence_layers"](
            self.inputs["part"], self.inputs["bom"], self.lifecycle,
        )

    def test_additive_layers_feed_the_scoped_tool_with_real_fixture_rows(self):
        before = deepcopy(self.inputs)
        output = self.build()
        self.assertEqual(self.inputs, before)
        self.assertEqual(
            {name: len(rows) for name, (rows, _) in output.items()},
            {"qm_bronze_part_lifecycle": 8, "qm_silver_part_lifecycle": 8, "qm_gold_obsolescence_evidence": 12},
        )
        rows, schema = output["qm_gold_obsolescence_evidence"]
        self.assertEqual(tuple(field.split()[0] for field in schema.split(",")), FIELDS)
        connection = Mock()
        connection.cursor.return_value.fetchmany.return_value = [
            row for row in rows if row[0] == "DEMO-PROG-001"
        ]
        result = get_obsolescence_exposure(
            connection, AccessPolicy(("DEMO-PROG-001",)),
            program_id="DEMO-PROG-001", horizon_months=18, as_of_date="2026-12-01",
        )
        self.assertEqual([part["part_number"] for part in result["parts"]], ["DEMO-PART-001"])
        self.assertEqual(result["parts"][0]["end_of_life_date"], "2027-06-01")
        self.assertEqual(result["horizon_end_date"], "2028-06-01")
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        longer = get_obsolescence_exposure(
            connection, AccessPolicy(("DEMO-PROG-001",)),
            program_id="DEMO-PROG-001", horizon_months=24, as_of_date="2026-12-01",
        )
        self.assertEqual(
            [part["part_number"] for part in longer["parts"]],
            ["DEMO-PART-001", "DEMO-PART-005"],
        )

    def test_invalid_lifecycle_or_dependency_data_is_rejected(self):
        for message, change in (
            ("Duplicate lifecycle", lambda: self.lifecycle.append(deepcopy(self.lifecycle[0]))),
            ("Orphan lifecycle", lambda: self.lifecycle[0].update(PartNumber="DEMO-PART-999")),
            ("Every part", lambda: self.lifecycle.pop()),
            ("status/date", lambda: self.lifecycle[1].update(EndOfLifeDate="2027-06-01")),
            ("Invalid lifecycle audit", lambda: self.lifecycle[0].update(IsSynthetic=False)),
            ("Invalid lifecycle audit", lambda: self.lifecycle[0].update(AsOfDate="2026-12-02")),
            ("Mixed dependency", lambda: self.inputs["part"][0].update(DatasetVersion="other")),
            ("mixed snapshot", lambda: self.inputs["bom"][0].update(AsOfDate=date(2026, 12, 2))),
            ("Duplicate BOM", lambda: self.inputs["bom"].append(deepcopy(self.inputs["bom"][0]))),
            ("Only direct", lambda: self.inputs["bom"][0].update(Level=2)),
        ):
            with self.subTest(message=message):
                self.setUp()
                change()
                with self.assertRaisesRegex(ValueError, message):
                    self.build()

    def test_null_dates_survive_as_unknown_and_invalid_dates_are_rejected(self):
        self.lifecycle[0]["EndOfLifeDate"] = None
        output = self.build()
        self.assertIsNone(output["qm_gold_obsolescence_evidence"][0][0][6])
        self.lifecycle[0]["EndOfLifeDate"] = "2027-02-30"
        with self.assertRaises(ValueError):
            self.build()

    def test_write_guards_precede_reads_and_never_target_existing_dependency_tables(self):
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
        spark.catalog.tableExists.return_value = False
        frames = {name: Mock() for name in self.namespace["TARGETS"]}
        datasets = self.build()
        spark.createDataFrame.side_effect = list(frames.values())
        spark.table.return_value.limit.return_value.collect.side_effect = [
            [Mock(asDict=Mock(return_value=row)) for row in self.inputs[entity]]
            for entity in ("part", "bom")
        ]
        spark.table.return_value.count.side_effect = [8, 8, 12]
        exec(confirmed, self.namespace)
        for name, frame in frames.items():
            frame.write.format.assert_called_once_with("delta")
            frame.write.format.return_value.mode.assert_called_once_with("errorifexists")
            frame.write.format.return_value.mode.return_value.saveAsTable.assert_called_once_with(name)
        self.assertEqual(len(datasets), 3)


if __name__ == "__main__":
    unittest.main()
