from copy import deepcopy
from datetime import date
import json
import unittest
from unittest.mock import Mock, patch

from exposure import AccessPolicy, ExposureError, FIELDS, connect_with_token, get_program_exposure


def evidence(**changes):
    row = dict(zip(FIELDS, (
        "DEMO-SUP-001", "DEMO-PROG-001", "DEMO-PART-001", "DEMO-BOM-001",
        2, "Active", True, 1, 90, '["DEMO-PO-009"]',
        "qm_bronze_supplier", "qm_bronze_part", "qm_bronze_bom",
        "qm_bronze_program", "qm_bronze_purchase_order",
        "direct-dependency-v1", False, "quartermaster-starter-v1",
        date(2026, 12, 1), True,
    )))
    row.update(changes)
    return tuple(row[field] for field in FIELDS)


class ExposureTests(unittest.TestCase):
    @patch("pyodbc.connect")
    def test_explicit_connection_targets_do_not_fall_back_to_environment(self, connect):
        with patch.dict("os.environ", {
            "QUARTERMASTER_SQL_SERVER": "other.high-datawarehouse.fabric.microsoft.us",
            "QUARTERMASTER_SQL_DATABASE": "other",
        }):
            connect_with_token(
                "synthetic-token", server="selected.high-datawarehouse.fabric.microsoft.us",
                database="selected}database",
            )
            text = connect.call_args.args[0]
            self.assertIn("selected.high-datawarehouse.fabric.microsoft.us", text)
            self.assertIn("DATABASE={selected}}database}", text)
            self.assertNotIn("other", text)
            for arguments in ({"server": ""}, {"database": ""}, {"server": "commercial.database.windows.net"}):
                with self.subTest(arguments=arguments), self.assertRaises(ExposureError):
                    connect_with_token("synthetic-token", **arguments)
        self.assertEqual(connect.call_count, 1)

    def setUp(self):
        self.connection = Mock()
        self.cursor = self.connection.cursor.return_value
        self.cursor.fetchmany.return_value = [evidence()]
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        self.arguments = {
            "supplier_id": "DEMO-SUP-001", "delay_days": 60, "as_of_date": "2026-12-01",
        }

    def run_tool(self, **changes):
        return get_program_exposure(self.connection, self.policy, **(self.arguments | changes))

    def test_scoped_parameterized_query_and_traceable_response(self):
        result = self.run_tool()
        query, *parameters = self.cursor.execute.call_args.args
        self.assertIn("[ProgramId] IN (?)", query)
        self.assertNotIn("DEMO-SUP-001", query)
        self.assertEqual(parameters, [201, "DEMO-SUP-001", date(2026, 12, 1), "DEMO-PROG-001"])
        program = result["programs"][0]
        self.assertEqual(program["program_id"], "DEMO-PROG-001")
        self.assertEqual(program["exposed_part_count"], 1)
        self.assertEqual(program["evidence"][0]["sources"]["purchase_orders"]["record_ids"], ["DEMO-PO-009"])
        self.assertFalse(result["schedule_impact_calculated"])
        json.dumps(result)
        self.cursor.close.assert_called_once()

    def test_no_matches_does_not_claim_no_impact(self):
        self.cursor.fetchmany.return_value = []
        result = self.run_tool()
        self.assertEqual(result["status"], "no_matching_exposure")
        self.assertEqual(result["programs"], [])
        self.assertIsNone(result["dataset_version"])
        self.assertIn("not proof of no impact", result["limitations"][-1])

    def test_invalid_requests_and_policy_fail_closed(self):
        for changes in (
            {"supplier_id": "' OR 1=1--"}, {"delay_days": True},
            {"delay_days": -1}, {"delay_days": 366},
            {"as_of_date": "20261201"}, {"as_of_date": "2026-02-30"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ExposureError):
                self.run_tool(**changes)
        self.connection.cursor.assert_not_called()
        for programs in ((), ("DEMO-PROG-001", "DEMO-PROG-001"), ("unknown",)):
            with self.assertRaises(ExposureError):
                AccessPolicy(programs)
        with self.assertRaises(ExposureError):
            AccessPolicy(("DEMO-PROG-001",), "dbo]; DROP TABLE x;--")

    def test_out_of_scope_or_invalid_evidence_is_never_returned(self):
        for changes in (
            {"ProgramId": "DEMO-PROG-002"},
            {"SupplierId": "DEMO-SUP-002"},
            {"AsOfDate": date(2026, 12, 2)},
            {"IsSynthetic": False},
            {"ScheduleImpactCalculated": True},
            {"CalculationVersion": "unknown"},
            {"OpenPOEvidenceIds": '["DEMO-PO-010", "DEMO-PO-010"]', "OpenPOCount": 2},
            {"OpenPOEvidenceIds": '["DEMO-PO-010"]', "OpenPOCount": 0},
            {"SourceBOMTable": "unexpected"},
        ):
            with self.subTest(changes=changes):
                self.cursor.fetchmany.return_value = [evidence(**changes)]
                with self.assertRaises(ExposureError):
                    self.run_tool()

    def test_row_limit_and_mixed_snapshots_are_not_partial_successes(self):
        self.cursor.fetchmany.return_value = [evidence()] * 201
        with self.assertRaisesRegex(ExposureError, "row limit"):
            self.run_tool()
        self.cursor.fetchmany.return_value = [
            evidence(),
            evidence(PartNumber="DEMO-PART-002", BOMId="DEMO-BOM-002", DatasetVersion="other"),
        ]
        with self.assertRaisesRegex(ExposureError, "Mixed dataset versions"):
            self.run_tool()

    def test_duplicate_relationships_are_rejected(self):
        self.cursor.fetchmany.return_value = [evidence(), evidence()]
        with self.assertRaisesRegex(ExposureError, "Duplicate"):
            self.run_tool()

    def test_delay_is_context_not_schedule_arithmetic(self):
        immediate = deepcopy(self.run_tool(delay_days=0))
        delayed = self.run_tool(delay_days=365)
        immediate.pop("hypothetical_delay_days")
        delayed.pop("hypothetical_delay_days")
        self.assertEqual(immediate, delayed)


if __name__ == "__main__":
    unittest.main()
