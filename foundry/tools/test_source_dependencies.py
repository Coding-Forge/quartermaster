"""Actual captured-row replay against the SQL/evidence boundary; no SQL execution."""

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from source_dependencies import (
    DependencySlice, FIELDS, SourceAdmissionError, SourceEvidenceError,
    SourceStaleError, read_dependencies,
)


FIXTURE = Path(__file__).resolve().parents[2] / "ontology/contracts/fixtures/source-derived-observation.json"


def observation():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def captured_row():
    """Decode the recorded DB-API date representation; do not generate business data."""
    cells = observation()["raw_rows"][0]
    return {
        key: date.fromisoformat(cell["value"]) if cell.get("encoding") == "iso8601-date"
        else cell["value"]
        for key, cell in cells.items()
    }


def captured_fact():
    row = captured_row()
    return {
        "supplier_id": row["SupplierId"], "program_id": row["ProgramId"],
        "part_number": row["PartNumber"], "bom_id": row["BOMId"],
        "bom_quantity": row["BOMQuantity"], "sole_source": row["SoleSource"],
    }


def captured_description():
    """DB-API type codes from actual per-cell recorded Python types."""
    cells = observation()["raw_rows"][0]
    types = {
        "builtins.str": str, "builtins.int": int, "builtins.bool": bool,
        "datetime.date": date,
    }
    return [(field, types[cells[field]["python_type"]]) for field in FIELDS]


class SourceDependencyBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.row = captured_row()
        # Trusted scope/configuration mocks, NOT observed grants or registry state.
        obj = observation()["metadata"]["objects"][0]
        self.scope = DependencySlice(
            obj["schema_name"], obj["object_name"], (self.row["SupplierId"],),
            (self.row["ProgramId"],), self.row["AsOfDate"].isoformat(),
        )
        self.cursor = Mock()
        self.cursor.description = captured_description()
        self.cursor.fetchmany.return_value = [tuple(self.row[field] for field in FIELDS)]
        self.connection = Mock()
        self.connection.cursor.return_value = self.cursor
        self.current = Mock()

    def read(self, **changes):
        return read_dependencies(self.connection, self.scope, **{
            "supplier_id": self.row["SupplierId"],
            "allowed_program_ids": (self.row["ProgramId"],),
            "check_current": self.current,
        } | changes)

    def test_exact_captured_facts_parameterized_scope_and_identical_replay_dedup(self):
        # Replay of the SAME observed row, not a second operational fact.
        self.cursor.fetchmany.return_value *= 2
        result = self.read()
        self.assertEqual(result["facts"], [captured_fact()])
        self.assertEqual(result["programs"], [{
            "program_id": self.row["ProgramId"], "part_ids": [self.row["PartNumber"]],
        }])
        self.assertEqual(result["status"], "answered")
        self.assertIs(result["schedule_impact_calculated"], False)
        statement, *params = self.cursor.execute.call_args.args
        self.assertIn("SELECT TOP (201)", statement)
        self.assertIn("[dbo].[qm_gold_exposure_evidence]", statement)
        self.assertIn("[SupplierId] = ?", statement)
        self.assertIn("[AsOfDate] = ?", statement)
        self.assertIn("[ProgramId] IN (?)", statement)
        self.assertEqual(params, [
            self.row["SupplierId"], self.row["AsOfDate"], self.row["ProgramId"],
        ])
        for value in (self.row["SupplierId"], self.row["ProgramId"]):
            self.assertNotIn(value, statement)
        self.assertEqual(self.connection.timeout, 15)
        self.cursor.execute.assert_called_once()
        self.cursor.fetchmany.assert_called_once_with(201)
        self.cursor.close.assert_called_once()
        self.assertEqual(self.current.call_count, 2)

    def test_denied_scope_and_stale_pin_prevent_sql_and_final_staleness_withholds_result(self):
        with self.assertRaises(SourceAdmissionError):
            self.read(allowed_program_ids=())
        self.connection.cursor.assert_not_called()
        self.current.side_effect = SourceStaleError("source_pin_stale")
        with self.assertRaises(SourceStaleError):
            self.read()
        self.connection.cursor.assert_not_called()
        self.current.reset_mock(side_effect=True)
        self.current.side_effect = [None, SourceStaleError("source_pin_stale")]
        with self.assertRaises(SourceStaleError):
            self.read()
        self.cursor.execute.assert_called_once()
        self.cursor.close.assert_called_once()

    def test_overflow_is_checked_before_dedup_and_empty_result_is_not_no_impact(self):
        # 201 identical replays exercise transport overflow, not 201 invented facts.
        self.cursor.fetchmany.return_value *= 201
        with self.assertRaises(SourceEvidenceError):
            self.read()
        self.cursor.fetchmany.return_value = []
        result = self.read()
        self.assertEqual(result["status"], "no_matching_authorized_evidence")
        self.assertEqual(result["facts"], [])
        self.assertEqual(result["programs"], [])
        self.assertTrue(any("not proof" in text for text in result["limitations"]))

    def test_missing_evidence_columns_and_revoked_program_scope_fail_closed(self):
        # Negative cases remove required evidence/admission, never alter source facts.
        for missing in FIELDS:
            with self.subTest(missing=missing):
                self.cursor.description = [column for column in captured_description() if column[0] != missing]
                with self.assertRaises(SourceEvidenceError):
                    self.read()
        self.cursor.description = captured_description()
        self.cursor.fetchmany.return_value = [
            tuple(value for name, value in self.row.items() if name != "BOMQuantity"),
        ]
        with self.assertRaises(SourceEvidenceError):
            self.read()
        self.cursor.fetchmany.return_value = [tuple(self.row[field] for field in FIELDS)]
        with self.assertRaises(SourceAdmissionError):
            self.read(allowed_program_ids=())


if __name__ == "__main__":
    unittest.main()
