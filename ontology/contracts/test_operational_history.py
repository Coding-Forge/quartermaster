"""I1/I6 orchestration tests; fixture transactions do not qualify SQL atomicity."""

from copy import deepcopy
from dataclasses import replace
import json
import unittest

from test_operational_records import (
    GENERATION, NOON, OTHER_UID, OperationalFixture, by_role, canonical,
    committed, seal, sha,
)
from operational_history import (
    HistoryGap, HistoryState, RecordedStamp, apply_group,
    inspect_record, request_hash, validate_history,
)
from operational_records import OperationalError


class FixtureRepository:
    """Single-test transactional collaborator, not an application storage engine.

    Only __exit__ publishes a confirmed staged state/audit/clock together.
    Failure before that point discards every staged effect.
    """

    def __init__(self, state, stamps):
        self.state = state
        self.stamps = tuple(stamps)
        self.audit_entries = ()
        self.clock = state.committed_checkpoint
        self.calls = []
        self.fail_at = None

    def transaction(self):
        self.calls.append("transaction")
        return FixtureTransaction(self)


class FixtureTransaction:
    def __init__(self, repository):
        self.repository = repository
        self.pending_audit = []
        self.pending_state = None
        self.confirmed = False

    def __enter__(self):
        return self

    def snapshot(self):
        self.repository.calls.append("snapshot")
        return self.repository.state

    def allocate_stamp(self):
        self.repository.calls.append("clock")
        return self.repository.stamps[0]

    def stage(self, state, committed_group):
        self.repository.calls.append("stage")
        if self.repository.fail_at == "stage":
            raise RuntimeError("private projection details must not escape")
        assert state.groups[-1] == committed_group
        self.pending_state = state

    def commit(self):
        self.repository.calls.append("commit")
        if self.repository.fail_at == "commit":
            raise RuntimeError("private commit details must not escape")
        self.confirmed = True
        return json.loads(self.pending_audit[-1])["change"]["change_hash"]

    def __exit__(self, exc_type, exc_value, traceback):
        repo = self.repository
        if exc_type is None and self.confirmed:
            repo.state = self.pending_state
            repo.audit_entries += tuple(self.pending_audit)
            repo.clock = repo.state.committed_checkpoint
            repo.stamps = repo.stamps[1:]
            repo.calls.append("committed")
        else:
            repo.calls.append("rollback")
        return False


class FixtureAudit:
    def __init__(self, fail=False, wrong_ack=False):
        self.fail = fail
        self.wrong_ack = wrong_ack
        self.calls = 0

    def stage(self, transaction, committed_group):
        self.calls += 1
        transaction.repository.calls.append("audit")
        transaction.pending_audit.append(committed_group)
        if self.fail:
            raise RuntimeError("sensitive synthetic audit diagnostic")
        if self.wrong_ack:
            return "0" * 64
        return json.loads(committed_group)["change"]["change_hash"]


class OperationalHistoryTests(OperationalFixture, unittest.TestCase):
    def repository(self):
        return FixtureRepository(
            HistoryState(GENERATION),
            (self.scenario.baseline_stamp, self.scenario.correction_stamp))

    def apply(self, repository, command, audit=None):
        return apply_group(command, validator=self.validator,
                           repository=repository, audit=audit or FixtureAudit())

    def retained_state(self, **kwargs):
        return HistoryState(GENERATION, 25, (
            canonical(self.baseline), canonical(self.correction)), **kwargs)

    def inspect(self, state, checkpoint=25, effective_at=NOON, **kwargs):
        return inspect_record(
            state, validator=self.validator, store_generation=GENERATION,
            checkpoint=checkpoint, effective_at=effective_at,
            record_uid=self.scenario.evidence_record_uid, **kwargs)

    def test_tx02_tx03_baseline_and_linked_correction_preserve_old_bytes(self):
        repo = self.repository()
        audit = FixtureAudit()
        first = self.apply(repo, self.scenario.baseline, audit)
        old_bytes = repo.state.groups[0]
        old_hash = sha(json.loads(old_bytes))
        second = self.apply(repo, self.scenario.correction, audit)
        self.assertEqual((first.recorded_checkpoint, second.recorded_checkpoint), (10, 25))
        self.assertEqual(repo.state.groups, (
            canonical(self.baseline), canonical(self.correction)))
        self.assertEqual(repo.state.groups[0], old_bytes)
        self.assertEqual(sha(json.loads(repo.state.groups[0])), old_hash)
        self.assertEqual(repo.audit_entries, repo.state.groups)
        self.assertEqual(repo.clock, 25)
        self.assertEqual(audit.calls, 2)
        self.assertEqual(repo.calls, [
            "transaction", "snapshot", "clock", "audit", "stage", "commit", "committed",
            "transaction", "snapshot", "clock", "audit", "stage", "commit", "committed"])
        self.assertEqual({rev for _, rev in first.revisions}, {1})
        self.assertEqual({rev for _, rev in second.revisions}, {2})
        self.assertTrue(first.inspection_only)
        self.assertEqual(first.mode, "proposed-synthetic-offline")
        old, new = validate_history(repo.state, self.validator)
        self.assertEqual(new["change"]["previous_hash"], old["change"]["change_hash"])
        self.assertEqual(new["change"]["request_hash"], request_hash(self.scenario.correction))
        for record in new["records"]:
            self.assertEqual((record["revision"], record["prior_revision"],
                              record["correction_of_revision"]), (2, 1, 1))

    def test_tx02_recorded_checkpoint_boundaries_use_independent_quantity_oracle(self):
        state = self.retained_state()
        for checkpoint, expected in ((0, None), (9, None), (10, 2), (24, 2), (25, 3)):
            for uid in (self.scenario.requires_record_uid, self.scenario.evidence_record_uid):
                with self.subTest(checkpoint=checkpoint, record_uid=uid):
                    result = inspect_record(
                        state, validator=self.validator, store_generation=GENERATION,
                        checkpoint=checkpoint, effective_at=NOON, record_uid=uid)
                    self.assertTrue(result.inspection_only)
                    self.assertEqual(result.recorded_checkpoint, checkpoint)
                    if expected is None:
                        self.assertEqual(result.availability, "unavailable")
                        self.assertIsNone(result.segment)
                        self.assertIsNone(result.record_revision)
                    else:
                        self.assertEqual(result.availability, "available")
                        self.assertEqual(json.loads(result.segment)["payload"]["bom-quantity"], expected)
                        self.assertEqual(result.record_revision, 1 if checkpoint < 25 else 2)
                        self.assertEqual(result.recorded_at,
                                         "2026-12-13T15:00:00Z" if checkpoint < 25
                                         else "2026-12-13T16:00:00Z")

    def test_sc02_tx02_independently_varied_synthetic_facts_are_not_hardcoded(self):
        repo = self.repository()
        original_first = None
        replacements = {
            "DEMO-SUP-001": "DEMO-SUP-417", "DEMO-PART-001": "DEMO-PART-823",
            "DEMO-PROG-001": "DEMO-PROG-629", "DEMO-BOM-001": "DEMO-BOM-551",
        }
        for template, quantity in ((self.scenario.baseline, 7),
                                   (self.scenario.correction, 11)):
            # Start from the public command shape, not the example's private
            # construction/rehashing functions; replace every key and fact.
            proposal = json.loads(template.proposal)
            for record in proposal["records"]:
                for part in record["key"]:
                    if isinstance(part[2], str):
                        part[2] = replacements.get(part[2], part[2])
                for segment in record["segments"]:
                    payload = segment["payload"]
                    for field, value in list(payload.items()):
                        if isinstance(value, str):
                            payload[field] = replacements.get(value, value)
                    if "bom-quantity" in payload:
                        payload["bom-quantity"] = quantity
            seal(proposal)
            self.apply(repo, replace(template, proposal=canonical(proposal)))
            if quantity == 7:
                original_first = repo.state.groups[0]
        self.assertEqual(repo.state.groups[0], original_first)
        for checkpoint, expected in ((10, 7), (24, 7), (25, 11)):
            result = self.inspect(repo.state, checkpoint=checkpoint)
            payload = json.loads(result.segment)["payload"]
            self.assertEqual(payload["bom-quantity"], expected)
            self.assertEqual(payload["supplier-id"], "DEMO-SUP-417")
            self.assertEqual(payload["part-number"], "DEMO-PART-823")
            self.assertEqual(payload["program-id"], "DEMO-PROG-629")
            self.assertEqual(payload["bom-id"], "DEMO-BOM-551")

    def test_tx02_half_open_effective_boundaries_and_no_carry_forward(self):
        state = self.retained_state()
        for instant, available in (
                ("2026-11-30T23:59:59.999999Z", False),
                ("2026-12-01T00:00:00Z", True),
                ("2026-12-01T23:59:59.999999Z", True),
                ("2026-12-02T00:00:00Z", False),
                ("2026-12-03T00:00:00Z", False)):
            with self.subTest(instant=instant):
                result = self.inspect(state, effective_at=instant)
                self.assertEqual(result.availability, "available" if available else "unavailable")
                if not available:
                    self.assertIsNone(result.segment)
                    self.assertIsNone(result.segment_no)
        # A gap in the current revision must not be filled from the old timeline.
        current = deepcopy(self.correction)
        for record in current["records"]:
            first = record["segments"][0]
            last = deepcopy(first)
            first["effective_to"] = "2026-12-01T11:00:00Z"
            last.update(segment_no=2, effective_from="2026-12-01T13:00:00Z")
            for link in last["input_links"]:
                link["segment_no"] = 2
            record["segments"].append(last)
        # Refresh request binding independently for the changed full proposal.
        seal(current)
        command = replace(self.scenario.correction, proposal=canonical({
            k: v for k, v in current.items() if k != "change"}))
        current = committed(command, self.scenario.correction_stamp,
                            self.baseline["change"]["change_hash"])
        state = HistoryState(GENERATION, 25, (canonical(self.baseline), canonical(current)))
        result = self.inspect(state)
        self.assertEqual(result.availability, "unavailable")
        self.assertEqual(result.record_revision, 2)
        self.assertIsNone(result.segment)

    def test_tx02_strict_temporal_selectors_and_future_checkpoint(self):
        state = self.retained_state()
        for value in ("2026-12-01", "2026-12-01T12:00:00",
                      "2026-12-01T12:00:00+00:00", "2026-12-01T12:00:00.0000001Z",
                      "2026-02-30T12:00:00Z"):
            with self.subTest(value=value):
                with self.assertRaises(OperationalError):
                    self.inspect(state, effective_at=value)
        for value in (True, 25.0, "25", -1, 26):
            with self.subTest(checkpoint=value):
                with self.assertRaises(OperationalError):
                    self.inspect(state, checkpoint=value)

    def test_tx09_exact_dataset_and_manifest_no_latest_or_future_fallback(self):
        state = self.retained_state()
        old = self.baseline["dataset"]
        new = self.correction["dataset"]
        result = self.inspect(state, dataset_uid=old["dataset_uid"],
                              dataset_manifest_hash=old["manifest_hash"])
        self.assertEqual(json.loads(result.segment)["payload"]["bom-quantity"], 2)
        self.assertEqual(result.selected_dataset_uid, old["dataset_uid"])
        for checkpoint, uid, fingerprint in (
                (24, new["dataset_uid"], new["manifest_hash"]),
                (25, old["dataset_uid"], new["manifest_hash"]),
                (25, OTHER_UID, new["manifest_hash"])):
            with self.subTest(checkpoint=checkpoint, dataset=uid):
                result = self.inspect(state, checkpoint=checkpoint, dataset_uid=uid,
                                      dataset_manifest_hash=fingerprint)
                self.assertEqual(result.availability, "unavailable")
                self.assertIsNone(result.segment)
        for selector in ({"dataset_uid": old["dataset_uid"]},
                         {"dataset_manifest_hash": old["manifest_hash"]}):
            with self.subTest(selector=selector):
                with self.assertRaisesRegex(OperationalError, "selector-invalid"):
                    self.inspect(state, **selector)

    def test_tx03_audit_failure_or_wrong_ack_rolls_back_without_success(self):
        for correction in (False, True):
            for mode in ("exception", "wrong-ack"):
                with self.subTest(correction=correction, mode=mode):
                    repo = self.repository()
                    if correction:
                        self.apply(repo, self.scenario.baseline)
                    before = (repo.state, repo.audit_entries, repo.clock, repo.stamps)
                    audit = FixtureAudit(fail=mode == "exception", wrong_ack=mode == "wrong-ack")
                    with self.assertRaises(OperationalError) as caught:
                        self.apply(repo, self.scenario.correction if correction
                                   else self.scenario.baseline, audit)
                    self.assertEqual(str(caught.exception), "audit-unavailable")
                    self.assertEqual((repo.state, repo.audit_entries, repo.clock, repo.stamps), before)
                    self.assertEqual(audit.calls, 1)
                    self.assertEqual(repo.calls[-1], "rollback")
                    self.assertNotEqual(repo.calls[-2], "commit")

    def test_tx03_tx07_stage_and_commit_failure_never_return_success_or_retry(self):
        for fail_at in ("stage", "commit"):
            with self.subTest(fail_at=fail_at):
                repo = self.repository()
                before = (repo.state, repo.audit_entries, repo.clock, repo.stamps)
                repo.fail_at = fail_at
                with self.assertRaisesRegex(OperationalError, "^commit-outcome-unknown$"):
                    self.apply(repo, self.scenario.baseline)
                self.assertEqual((repo.state, repo.audit_entries, repo.clock, repo.stamps), before)
                self.assertEqual(repo.calls.count("transaction"), 1)
                self.assertEqual(repo.calls.count("clock"), 1)
                self.assertEqual(repo.calls[-1], "rollback")

    def test_tx04_stale_generation_and_heads_fail_before_effects(self):
        for label, command, code in (
                ("generation", replace(self.scenario.baseline,
                                       expected_store_generation=OTHER_UID), "store-generation-conflict"),
                ("initial heads", replace(self.scenario.baseline, expected_revisions=tuple(
                    (uid, 1) for uid, _ in self.scenario.baseline.expected_revisions)), "revision-conflict"),
                ("stale heads", self.scenario.baseline, "request-id-conflict")):
            with self.subTest(label=label):
                repo = self.repository()
                if label == "stale heads":
                    self.apply(repo, self.scenario.baseline)
                repo.calls.clear()
                audit = FixtureAudit()
                before = (repo.state, repo.audit_entries, repo.clock, repo.stamps)
                with self.assertRaisesRegex(OperationalError, code):
                    self.apply(repo, command, audit)
                self.assertEqual(repo.calls, ["transaction", "snapshot", "rollback"])
                self.assertEqual(audit.calls, 0)
                self.assertEqual((repo.state, repo.audit_entries, repo.clock, repo.stamps), before)
        repo = self.repository()
        self.apply(repo, self.scenario.baseline)
        stale = replace(self.scenario.correction, expected_revisions=tuple(
            (uid, 0) for uid, _ in self.scenario.correction.expected_revisions))
        repo.calls.clear()
        with self.assertRaisesRegex(OperationalError, "revision-conflict"):
            self.apply(repo, stale)
        self.assertEqual(repo.calls, ["transaction", "snapshot", "rollback"])
        with self.assertRaisesRegex(OperationalError, "store-generation-conflict"):
            inspect_record(repo.state, validator=self.validator, store_generation=OTHER_UID,
                           checkpoint=10, effective_at=NOON,
                           record_uid=self.scenario.evidence_record_uid)

    def test_tx04_request_hash_binds_actor_generation_heads_and_full_proposal(self):
        original = self.scenario.baseline
        payload = json.loads(original.proposal)
        payload["provenance"]["parameter_hash"] = "0" * 64
        variants = [
            replace(original, actor_ref="other-synthetic-author"),
            replace(original, expected_store_generation=OTHER_UID),
            replace(original, reason="Other synthetic correction"),
            replace(original, request_id=OTHER_UID),
            replace(original, proposal=canonical(payload)),
            replace(original, expected_revisions=tuple(
                (uid, 1) for uid, _ in original.expected_revisions)),
        ]
        self.assertEqual(request_hash(original), self.baseline["change"]["request_hash"])
        self.assertEqual(len({request_hash(v) for v in [original, *variants]}), len(variants) + 1)

    def test_tx06_second_writer_on_same_heads_loses_without_clock_or_audit(self):
        repo = self.repository()
        self.apply(repo, self.scenario.baseline)
        # Both proposals were authored against revision 1. Serialized winner first.
        loser = replace(self.scenario.correction, request_id=OTHER_UID)
        self.apply(repo, self.scenario.correction)
        before = (repo.state, repo.clock, repo.audit_entries)
        repo.calls.clear()
        audit = FixtureAudit()
        with self.assertRaisesRegex(OperationalError, "revision-conflict"):
            self.apply(repo, loser, audit)
        self.assertEqual(repo.calls, ["transaction", "snapshot", "rollback"])
        self.assertEqual(audit.calls, 0)
        self.assertEqual((repo.state, repo.clock, repo.audit_entries), before)

    def test_tx02_tx03_history_chain_clock_and_correction_links_reject_tampering(self):
        for label, mutate in (
                ("previous hash", lambda g: g["change"].update(previous_hash="0" * 64)),
                ("checkpoint order", lambda g: g["change"].update(change_seq=10)),
                ("recorded time", lambda g: g["change"].update(recorded_at="2026-12-13T14:59:59Z")),
                ("old revision", lambda g: g["records"][0].update(prior_revision=None)),
                ("correction link", lambda g: g["records"][0].update(correction_of_revision=None)),
                ("generation", lambda g: g["change"].update(store_generation=OTHER_UID))):
            with self.subTest(label=label):
                current = deepcopy(self.correction)
                mutate(current)
                seal(current)
                state = HistoryState(GENERATION, 25, (
                    canonical(self.baseline), canonical(current)))
                with self.assertRaises(OperationalError):
                    validate_history(state, self.validator)
        # A correction cannot masquerade as a newly available baseline.
        state = HistoryState(GENERATION, 25, (canonical(self.correction),))
        with self.assertRaisesRegex(OperationalError, "history-unavailable"):
            validate_history(state, self.validator)

    def test_mr01_ev01_explicit_history_gaps_never_fabricate_or_fall_back(self):
        for code in ("overwritten-legacy-body", "missing-source-history",
                     "retention-disposed", "redacted", "unsupported-format"):
            with self.subTest(code=code):
                state = self.retained_state(
                    history_completeness="partial", gaps=(HistoryGap(code, 2, 2),))
                result = self.inspect(state)
                self.assertEqual(result.availability, "unavailable")
                self.assertIsNone(result.segment)
                self.assertEqual(result.gaps, (HistoryGap(code, 2, 2),))
                old = self.inspect(state, checkpoint=10)
                self.assertEqual(json.loads(old.segment)["payload"]["bom-quantity"], 2)
        state = self.retained_state(
            history_completeness="unavailable", gaps=(HistoryGap("missing-source-history"),))
        result = self.inspect(state)
        self.assertEqual(result.history_completeness, "unavailable")
        self.assertIsNone(result.segment)
        self.assertEqual(result.availability, "unavailable")
        repo = FixtureRepository(state, (RecordedStamp(26, "2026-12-13T17:00:00Z"),))
        with self.assertRaisesRegex(OperationalError, "history-unavailable"):
            self.apply(repo, self.scenario.correction)
        self.assertEqual(repo.calls, ["transaction", "snapshot", "rollback"])
        empty = self.inspect(HistoryState(GENERATION), checkpoint=0)
        self.assertEqual(empty.availability, "unavailable")
        self.assertIsNone(empty.record_revision)
        self.assertEqual(empty.gaps, (HistoryGap("baseline-only"),))

    def test_ev01_unsupported_retained_format_refuses_even_older_checkpoint(self):
        current = deepcopy(self.correction)
        current["schema_version"] = "99.0.0"
        state = HistoryState(GENERATION, 25, (
            canonical(self.baseline), canonical(current)))
        with self.assertRaisesRegex(OperationalError, "contract-unsupported"):
            self.inspect(state, checkpoint=10)
        self.assertEqual(json.loads(state.groups[1])["schema_version"], "99.0.0")

    def test_sc09_tx04_command_and_history_bounds_are_strict(self):
        original = self.scenario.baseline
        for value in (True, 0.0, None, -1):
            with self.subTest(revision=value):
                heads = list(original.expected_revisions)
                heads[0] = (heads[0][0], value)
                with self.assertRaises(OperationalError):
                    replace(original, expected_revisions=tuple(heads))
        for kwargs in (
                {"expected_revisions": original.expected_revisions[:-1]},
                {"expected_revisions": tuple(reversed(original.expected_revisions))},
                {"actor_ref": "request-selected@example.invalid"},
                {"reason": " "}, {"expected_store_generation": ""},
                {"proposal": b'{"x":1,"x":2}'}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(OperationalError):
                    replace(original, **kwargs)
        with self.assertRaises(OperationalError):
            HistoryGap("invented-history")
        with self.assertRaises(OperationalError):
            HistoryGap("redacted", 2, 1)
        with self.assertRaises(OperationalError):
            HistoryState(GENERATION, history_completeness="complete")
        with self.assertRaisesRegex(OperationalError, "capacity-unavailable"):
            HistoryState(GENERATION, 25, (canonical(self.baseline),) * 65)


if __name__ == "__main__":
    unittest.main()
