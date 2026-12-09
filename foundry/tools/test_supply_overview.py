from datetime import date
import json
import unittest
from unittest.mock import Mock

from exposure import AccessPolicy, ExposureError, FIELDS as EXPOSURE_FIELDS
from supply_overview import FIELDS, get_supply_overview, render_overview
from test_exposure import evidence


def overview_row(**changes):
    row = dict(zip(EXPOSURE_FIELDS, evidence(**changes)))
    return tuple(row[field] for field in FIELDS)


class SupplyOverviewTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.cursor = self.connection.cursor.return_value
        self.cursor.fetchmany.return_value = [overview_row()]
        self.policy = AccessPolicy(("DEMO-PROG-001", "DEMO-PROG-002"))

    def run_tool(self, **kwargs):
        return get_supply_overview(
            self.connection, self.policy, as_of_date="2026-12-01", **kwargs,
        )

    def test_scoped_overview_deduplicates_parts_and_pos_without_adding_quantities(self):
        self.cursor.fetchmany.return_value = [
            overview_row(), overview_row(ProgramId="DEMO-PROG-002", BOMId="DEMO-BOM-002"),
        ]
        result = self.run_tool()
        query, *parameters = self.cursor.execute.call_args.args
        self.assertIn("[ProgramId] IN (?,?)", query)
        self.assertEqual(parameters, [201, date(2026, 12, 1), *self.policy.allowed_program_ids])
        self.assertEqual(result["dependency_count"], 2)
        self.assertEqual(result["part_count"], 1)
        self.assertEqual(result["open_po_count"], 1)
        self.assertEqual(result["sole_source_part_count"], 1)
        self.assertEqual(result["suppliers"], [{"supplier_id": "DEMO-SUP-001", "part_ids": ["DEMO-PART-001"]}])
        self.assertIn("qm_bronze_bom", json.dumps(result))
        self.assertNotIn("quantity", json.dumps(result).lower())
        self.assertIn("not an inventory balance", render_overview(result))
        self.cursor.close.assert_called_once()

    def test_optional_supplier_is_parameterized_and_does_not_replace_program_scope(self):
        self.run_tool(supplier_id="DEMO-SUP-001")
        query, *parameters = self.cursor.execute.call_args.args
        self.assertIn("AND [SupplierId] = ?", query)
        self.assertNotIn("DEMO-SUP-001", query)
        self.assertEqual(parameters[-1], "DEMO-SUP-001")
        self.cursor.fetchmany.return_value = [overview_row(SupplierId="DEMO-SUP-002")]
        with self.assertRaises(ExposureError):
            self.run_tool(supplier_id="DEMO-SUP-001")

    def test_empty_snapshot_is_unknown_not_a_healthy_supply_claim(self):
        self.cursor.fetchmany.return_value = []
        result = self.run_tool()
        self.assertEqual(result["status"], "no_matching_evidence")
        self.assertIsNone(result["dataset_version"])
        self.assertIn("does not establish", render_overview(result))

    def test_invalid_or_out_of_scope_evidence_fails_closed(self):
        for changes in (
            {"ProgramId": "DEMO-PROG-003"}, {"IsSynthetic": False},
            {"AsOfDate": date(2026, 12, 2)}, {"SourceBOMTable": "unexpected"},
            {"ScheduleImpactCalculated": True}, {"CalculationVersion": "unknown"},
            {"OpenPOCount": True}, {"OpenPOEvidenceIds": "not-json"},
            {"OpenPOEvidenceIds": '["DEMO-PO-009","DEMO-PO-009"]', "OpenPOCount": 2},
        ):
            with self.subTest(changes=changes):
                self.cursor.fetchmany.return_value = [overview_row(**changes)]
                with self.assertRaises(ExposureError):
                    self.run_tool()
        self.cursor.fetchmany.return_value = [overview_row()] * 201
        with self.assertRaisesRegex(ExposureError, "row limit"):
            self.run_tool()

    def test_conflicting_parts_po_owners_and_versions_are_not_summarized(self):
        for changes in (
            {"SoleSource": False},
            {"PartNumber": "DEMO-PART-002"},
            {"DatasetVersion": "other"},
        ):
            with self.subTest(changes=changes):
                self.cursor.fetchmany.return_value = [
                    overview_row(), overview_row(ProgramId="DEMO-PROG-002", BOMId="DEMO-BOM-002", **changes),
                ]
                with self.assertRaises(ExposureError):
                    self.run_tool()


if __name__ == "__main__":
    unittest.main()
