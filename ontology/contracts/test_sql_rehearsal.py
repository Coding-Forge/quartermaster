"""Independently assembled source inventory versus injected repository output."""

from copy import deepcopy
from dataclasses import replace
import json
import unittest

from test_operational_records import GENERATION, OTHER_UID, canonical, sha
from test_sql_repository import SqlFixture, audit_oracle, receipt_oracle
from operational_history import HistoryGap, HistoryState
from operational_records import OperationalError
from sql_rehearsal import SyntheticInventory, rehearse


class SqlRehearsalTests(SqlFixture, unittest.TestCase):
    def inventories(self):
        source_groups = (deepcopy(self.baseline), deepcopy(self.correction))
        commands = (self.scenario.baseline, self.scenario.correction)
        selections = (self.selection, self.correction_selection)
        audits, receipts = [], []
        previous = None
        for group, command, selection in zip(source_groups, commands, selections):
            audit = audit_oracle(group, command, selection, previous)
            audits.append(canonical(audit))
            receipts.append(canonical(receipt_oracle(group, command, selection, audit)))
            previous = sha(audit)
        source = SyntheticInventory(
            GENERATION, HistoryState(GENERATION, 25, tuple(map(canonical, source_groups))),
            selections, tuple(receipts), tuple(audits), True)
        self.populate()
        rows = self.client.tables
        target = SyntheticInventory(
            GENERATION, HistoryState(
                GENERATION, rows["StoreState"][0]["last_change"],
                tuple(r["group_bytes"] for r in rows["GroupHistory"])),
            tuple(replace(s) for s in selections),
            tuple(r["receipt_bytes"] for r in rows["MutationReceipt"]),
            tuple(r["envelope"] for r in rows["ChangeSet"]), True)
        return source, target

    def test_mr01_mr02_counts_full_keys_hashes_gaps_and_mock_provenance(self):
        source, target = self.inventories()
        result = rehearse(source, target, validator=self.validator)
        manifest = json.loads(result.manifest)
        inventory = manifest["inventory"]
        self.assertEqual(inventory["counts"], {
            "groups": 2, "identities": 6, "revisions": 12, "segments": 12,
            "endpoints": 8, "evidence_links": 10, "releases": 1,
            "datasets": 2, "snapshots": 2, "assignments": 1, "bindings": 2, "receipts": 2,
        })
        expected_keys = sorted([
            [r["record_uid"], {
                "source": self.baseline["source"], "kind": r["kind"],
                "definition_uid": r["definition_uid"], "definition_id": r["definition_id"],
                "evidence_kind": r["evidence_kind"], "key": r["key"],
            }] for r in self.baseline["records"]
        ], key=lambda item: item[0])
        self.assertEqual(inventory["keys"], expected_keys)
        self.assertEqual(inventory["group_hashes"], [sha(self.baseline), sha(self.correction)])
        self.assertEqual(inventory["receipt_hashes"], [sha(json.loads(r)) for r in source.receipts])
        self.assertEqual(inventory["mock_principals"], ["synthetic-author"])
        self.assertEqual(inventory["origin"], "mock-import")
        self.assertEqual(inventory["history_completeness"], "baseline-only")
        self.assertEqual(inventory["gaps"],
                         [{"code": "baseline-only", "from_revision": None, "to_revision": None}])
        self.assertFalse(inventory["data_moved"])
        self.assertEqual(inventory["legacy_sources_accessed"], [])
        self.assertEqual(manifest["source_inventory_hash"], sha(inventory))
        self.assertEqual(manifest["target_inventory_hash"], sha(inventory))
        self.assertEqual(result.manifest_hash, sha(manifest))
        self.assertTrue(result.inspection_only)
        self.assertFalse(result.durable_or_permissions_proof)

    def test_mr02_discrepant_counts_receipts_selection_audit_or_gaps_never_match(self):
        source, target = self.inventories()
        receipt = json.loads(target.receipts[-1])
        receipt["binding_revision"] = 1
        changed_selection = replace(target.selections[-1], expected_binding_revision=0)
        for changed in (
            replace(target, receipts=target.receipts[:1]),
            replace(target, receipts=(target.receipts[0], canonical(receipt))),
            replace(target, audit_envelopes=(target.audit_envelopes[0], b"{}")),
            replace(target, selections=(target.selections[0], changed_selection)),
            replace(target, state=replace(
                target.state, history_completeness="partial",
                gaps=(HistoryGap("missing-source-history"),))),
            replace(target, namespace_uid=OTHER_UID),
            replace(target, synthetic_only=False),
        ):
            with self.subTest(changed=changed):
                with self.assertRaises(OperationalError):
                    rehearse(source, changed, validator=self.validator)
        self.assertEqual(source.state.groups, target.state.groups)
        self.assertEqual(source.state.committed_checkpoint, 25)
