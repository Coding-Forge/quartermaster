from datetime import date
import json
import unittest
from unittest.mock import Mock

from exposure import AccessPolicy, ExposureError
from obsolescence import FIELDS, get_obsolescence_exposure, horizon_end


def evidence(**changes):
    row = dict(zip(FIELDS, (
        "DEMO-PROG-001", "DEMO-PART-001", "DEMO-SUP-001", "DEMO-BOM-001",
        "Active", True, date(2027, 6, 1), "DEMO-LIFE-001",
        "qm_silver_part", "qm_silver_bom", "qm_bronze_part_lifecycle",
        "quartermaster-starter-v1", "sole-source-eol-window-v1",
        "quartermaster-lifecycle-v1", date(2026, 12, 1), True,
    )))
    row.update(changes)
    return tuple(row[field] for field in FIELDS)


class ObsolescenceTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.cursor = self.connection.cursor.return_value
        self.cursor.fetchmany.return_value = [evidence()]
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        self.arguments = {
            "program_id": "DEMO-PROG-001", "horizon_months": 18, "as_of_date": "2026-12-01",
        }

    def run_tool(self, **changes):
        return get_obsolescence_exposure(
            self.connection, self.policy, **(self.arguments | changes),
        )

    def test_scoped_query_and_traceable_eol_window(self):
        result = self.run_tool()
        query, *parameters = self.cursor.execute.call_args.args
        self.assertIn("[ProgramId] = ? AND [AsOfDate] = ?", query)
        self.assertNotIn("DEMO-PROG-001", query)
        self.assertEqual(parameters, [201, "DEMO-PROG-001", date(2026, 12, 1)])
        self.assertEqual(result["horizon_end_date"], "2028-06-01")
        self.assertEqual(result["parts"][0]["end_of_life_date"], "2027-06-01")
        self.assertEqual(
            result["parts"][0]["sources"]["lifecycle"],
            {"table": "qm_bronze_part_lifecycle", "record_id": "DEMO-LIFE-001"},
        )
        self.assertFalse(result["schedule_impact_calculated"])
        json.dumps(result)
        self.cursor.close.assert_called_once()

    def test_calendar_month_end_clamping_and_leap_year(self):
        for start, months, expected in (
            (date(2027, 8, 31), 6, date(2028, 2, 29)),
            (date(2028, 2, 29), 12, date(2029, 2, 28)),
            (date(2026, 12, 1), 18, date(2028, 6, 1)),
        ):
            with self.subTest(start=start):
                self.assertEqual(horizon_end(start, months), expected)

    def test_window_is_inclusive_and_missing_or_past_dates_are_not_future_matches(self):
        self.cursor.fetchmany.return_value = [
            evidence(EndOfLifeDate=date(2026, 12, 1), LifecycleStatus="EOL"),
            evidence(PartNumber="DEMO-PART-002", BOMId="DEMO-BOM-002", EndOfLifeDate=date(2028, 6, 1)),
            evidence(PartNumber="DEMO-PART-003", BOMId="DEMO-BOM-003", EndOfLifeDate=date(2028, 6, 2)),
            evidence(PartNumber="DEMO-PART-004", BOMId="DEMO-BOM-004", EndOfLifeDate=None),
            evidence(PartNumber="DEMO-PART-005", BOMId="DEMO-BOM-005", EndOfLifeDate=date(2026, 11, 30), LifecycleStatus="EOL"),
            evidence(PartNumber="DEMO-PART-006", BOMId="DEMO-BOM-006", SoleSource=False),
        ]
        result = self.run_tool()
        self.assertEqual([part["part_number"] for part in result["parts"]], ["DEMO-PART-001", "DEMO-PART-002"])
        self.assertEqual(result["unknown_eol_part_ids"], ["DEMO-PART-004"])
        self.assertEqual(result["already_eol_part_ids"], ["DEMO-PART-005"])
        shorter = self.run_tool(horizon_months=6)
        self.assertEqual([part["part_number"] for part in shorter["parts"]], ["DEMO-PART-001"])

    def test_no_matches_and_missing_snapshot_are_distinct_but_neither_proves_no_risk(self):
        self.cursor.fetchmany.return_value = [evidence(EndOfLifeDate=None)]
        result = self.run_tool()
        self.assertEqual(result["status"], "no_matching_obsolescence")
        self.assertEqual(result["unknown_eol_part_ids"], ["DEMO-PART-001"])
        self.cursor.fetchmany.return_value = []
        result = self.run_tool()
        self.assertEqual(result["status"], "no_snapshot_data")
        self.assertIsNone(result["dataset_version"])
        self.assertTrue(any("not proof" in limitation for limitation in result["limitations"]))

    def test_out_of_scope_and_invalid_inputs_never_query(self):
        for changes in (
            {"program_id": "DEMO-PROG-002"}, {"program_id": "' OR 1=1"},
            {"horizon_months": True}, {"horizon_months": 0}, {"horizon_months": 61},
            {"as_of_date": "20261201"}, {"as_of_date": "2026-02-30"},
            {"as_of_date": "9999-12-01"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ExposureError):
                self.run_tool(**changes)
        self.connection.cursor.assert_not_called()

    def test_invalid_or_out_of_scope_evidence_fails_closed(self):
        for changes in (
            {"ProgramId": "DEMO-PROG-002"}, {"AsOfDate": date(2026, 12, 2)},
            {"IsSynthetic": False}, {"CalculationVersion": "other"},
            {"EndOfLifeDate": "2027-06-01"}, {"EndOfLifeDate": date(2026, 11, 30)},
            {"LifecycleStatus": "EOL"}, {"SourceLifecycleTable": "unexpected"},
            {"SoleSource": 1}, {"LifecycleRecordId": "untrusted"},
            {"DependencyDatasetVersion": ""},
        ):
            with self.subTest(changes=changes), self.assertRaises(ExposureError):
                self.cursor.fetchmany.return_value = [evidence(**changes)]
                self.run_tool()

    def test_duplicates_mixed_versions_and_limits_are_not_partial_successes(self):
        for rows, message in (
            ([evidence(), evidence()], "Duplicate"),
            ([evidence()] * 201, "row limit"),
            ([evidence(), evidence(PartNumber="DEMO-PART-002", DatasetVersion="other")], "Mixed dataset"),
            ([evidence(), evidence(PartNumber="DEMO-PART-002", DependencyDatasetVersion="other")], "Mixed dataset"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ExposureError, message):
                self.cursor.fetchmany.return_value = rows
                self.run_tool()

    def test_sql_failure_closes_cursor(self):
        self.cursor.execute.side_effect = RuntimeError("SQL failed")
        with self.assertRaises(RuntimeError):
            self.run_tool()
        self.cursor.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
