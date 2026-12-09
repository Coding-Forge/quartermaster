from datetime import date
import json
import unittest
from unittest.mock import Mock

from exposure import AccessPolicy, ExposureError
from supplier_risk import FIELDS, get_supplier_risk_drivers


def evidence(**changes):
    row = dict(zip(FIELDS, (
        "DEMO-SUP-001", "DEMO-PROG-001", "DEMO-PART-001", "DEMO-BOM-001",
        "Active", True, '[{"po_number":"DEMO-PO-009","promise_date":"2026-12-29"}]',
        "qm_silver_part", "qm_silver_bom", "qm_silver_purchase_order",
        "supplier-risk-indicators-v1", "quartermaster-starter-v1",
        "quartermaster-risk-indicators-v1", date(2026, 12, 1), True,
    )))
    row.update(changes)
    return tuple(row[field] for field in FIELDS)


class SupplierRiskTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.cursor = self.connection.cursor.return_value
        self.cursor.fetchmany.return_value = [evidence()]
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        self.arguments = {"supplier_id": "DEMO-SUP-001", "as_of_date": "2026-12-01"}

    def run_tool(self, **changes):
        return get_supplier_risk_drivers(
            self.connection, self.policy, **(self.arguments | changes),
        )

    def test_scoped_parameterized_indicators_and_traceable_evidence(self):
        result = self.run_tool()
        query, *parameters = self.cursor.execute.call_args.args
        self.assertIn("[ProgramId] IN (?)", query)
        self.assertNotIn("DEMO-SUP-001", query)
        self.assertEqual(parameters, [201, "DEMO-SUP-001", date(2026, 12, 1), "DEMO-PROG-001"])
        self.assertEqual(result["part_count"], 1)
        self.assertEqual(result["sole_source_part_share"], 1)
        self.assertEqual(result["eol_part_share"], 0)
        self.assertEqual(result["overdue_open_po_share"], 0)
        self.assertFalse(result["risk_score_calculated"])
        self.assertFalse(result["schedule_impact_calculated"])
        self.assertEqual(
            result["parts"][0]["open_purchase_orders"][0]["source"],
            {"table": "qm_silver_purchase_order", "record_id": "DEMO-PO-009"},
        )
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        self.cursor.close.assert_called_once()

    def test_overdue_is_strictly_before_snapshot_and_current_eol_is_counted(self):
        orders = [
            {"po_number": "DEMO-PO-001", "promise_date": "2026-11-30"},
            {"po_number": "DEMO-PO-002", "promise_date": "2026-12-01"},
            {"po_number": "DEMO-PO-003", "promise_date": "2026-12-02"},
        ]
        self.cursor.fetchmany.return_value = [evidence(
            LifecycleStatus="EOL", OpenPOEvidence=json.dumps(orders),
        )]
        result = self.run_tool()
        self.assertEqual(result["overdue_po_ids"], ["DEMO-PO-001"])
        self.assertEqual(result["overdue_open_po_share"], 1 / 3)
        self.assertEqual(result["eol_part_count"], 1)

    def test_shared_parts_and_pos_are_not_double_counted_across_authorized_programs(self):
        self.policy = AccessPolicy(("DEMO-PROG-001", "DEMO-PROG-002"))
        self.cursor.fetchmany.return_value = [
            evidence(), evidence(ProgramId="DEMO-PROG-002", BOMId="DEMO-BOM-005"),
        ]
        result = self.run_tool()
        self.assertEqual(result["part_count"], 1)
        self.assertEqual(result["sole_source_part_count"], 1)
        self.assertEqual(result["open_po_count"], 1)
        self.assertEqual(result["parts"][0]["bom_ids"], ["DEMO-BOM-001", "DEMO-BOM-005"])
        self.assertEqual(result["program_ids"], ["DEMO-PROG-001", "DEMO-PROG-002"])
        self.assertEqual(self.cursor.execute.call_args.args[-2:], self.policy.allowed_program_ids)

    def test_no_open_orders_is_undefined_not_zero_percent_and_no_matches_has_no_denominator(self):
        self.cursor.fetchmany.return_value = [evidence(OpenPOEvidence="[]")]
        result = self.run_tool()
        self.assertEqual(result["status"], "ok")
        self.assertIsNone(result["overdue_open_po_share"])
        self.assertEqual(result["overdue_open_po_count"], 0)
        self.cursor.fetchmany.return_value = []
        result = self.run_tool()
        self.assertEqual(result["status"], "no_matching_evidence")
        self.assertIsNone(result["sole_source_part_share"])
        self.assertIsNone(result["eol_part_share"])
        self.assertIsNone(result["dataset_version"])
        self.assertTrue(any("not proof" in text for text in result["limitations"]))

    def test_invalid_requests_never_query(self):
        for changes in (
            {"supplier_id": "' OR 1=1"}, {"supplier_id": None},
            {"as_of_date": "20261201"}, {"as_of_date": "2026-02-30"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ExposureError):
                self.run_tool(**changes)
        self.connection.cursor.assert_not_called()

    def test_invalid_or_out_of_scope_rows_are_rejected(self):
        for changes in (
            {"ProgramId": "DEMO-PROG-002"}, {"SupplierId": "DEMO-SUP-002"},
            {"AsOfDate": date(2026, 12, 2)}, {"IsSynthetic": False},
            {"CalculationVersion": "other"}, {"DependencyDatasetVersion": ""},
            {"SoleSource": 1}, {"LifecycleStatus": "unknown"},
            {"SourcePurchaseOrderTable": "unexpected"},
            {"OpenPOEvidence": "{}"}, {"OpenPOEvidence": "not-json"},
            {"OpenPOEvidence": '[{"po_number":"DEMO-PO-001","promise_date":"2026-02-30"}]'},
            {"OpenPOEvidence": '[{"po_number":"DEMO-PO-001","promise_date":"2026-12-01","weight":100}]'},
        ):
            with self.subTest(changes=changes), self.assertRaises(ExposureError):
                self.cursor.fetchmany.return_value = [evidence(**changes)]
                self.run_tool()

    def test_conflicting_shared_part_or_order_and_duplicate_relationships_fail_closed(self):
        self.policy = AccessPolicy(("DEMO-PROG-001", "DEMO-PROG-002"))
        for second in (
            evidence(),
            evidence(ProgramId="DEMO-PROG-002", BOMId="DEMO-BOM-005", SoleSource=False),
            evidence(ProgramId="DEMO-PROG-002", BOMId="DEMO-BOM-005", OpenPOEvidence="[]"),
            evidence(PartNumber="DEMO-PART-002", BOMId="DEMO-BOM-002"),
        ):
            with self.subTest(second=second), self.assertRaises(ExposureError):
                self.cursor.fetchmany.return_value = [evidence(), second]
                self.run_tool()
        duplicate = [{"po_number": "DEMO-PO-009", "promise_date": "2026-12-29"}] * 2
        self.cursor.fetchmany.return_value = [evidence(OpenPOEvidence=json.dumps(duplicate))]
        with self.assertRaisesRegex(ExposureError, "Duplicate PO"):
            self.run_tool()

    def test_row_po_limits_and_mixed_versions_prevent_partial_results(self):
        orders = [
            {"po_number": f"DEMO-PO-{index:03d}", "promise_date": "2026-12-01"}
            for index in range(1, 202)
        ]
        for rows, message in (
            ([evidence()] * 201, "row limit"),
            ([evidence(OpenPOEvidence=json.dumps(orders))], "excessive PO"),
            ([evidence(), evidence(PartNumber="DEMO-PART-002", BOMId="DEMO-BOM-002", OpenPOEvidence="[]", DatasetVersion="other")], "Mixed dataset"),
            ([evidence(), evidence(PartNumber="DEMO-PART-002", BOMId="DEMO-BOM-002", OpenPOEvidence="[]", DependencyDatasetVersion="other")], "Mixed dataset"),
            ([
                evidence(OpenPOEvidence=json.dumps(orders[:100])),
                evidence(PartNumber="DEMO-PART-002", BOMId="DEMO-BOM-002", OpenPOEvidence=json.dumps(orders[100:])),
            ], "total limit"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ExposureError, message):
                self.cursor.fetchmany.return_value = rows
                self.run_tool()

    def test_sql_failure_closes_cursor(self):
        self.cursor.fetchmany.side_effect = RuntimeError("SQL failed")
        with self.assertRaises(RuntimeError):
            self.run_tool()
        self.cursor.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
