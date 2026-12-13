"""I6 offline transport evidence, NOT SQL syntax/locking/constraint qualification."""

from copy import deepcopy
from dataclasses import replace
import re
import unittest
from uuid import UUID

from test_operational_records import (
    GENERATION, NOON, OTHER_UID, OperationalFixture, canonical, seal, sha,
)
from adapters.sql_profile import GovernmentDatabaseProfile
from operational_records import OperationalError
from sql_contract import FORMAT, PHYSICAL_VERSION, RetainedFormat, Selection
from sql_repository import SqlDependencies, SqlHistoryRepository, append_group


HOST = "synthetic.high-database.fabric.microsoft.us"


def sql_guid_order(value):
    """Model SqlGuid significance over little-endian GUID bytes.

    SQL Server compares the final six bytes first, unlike canonical UUID text.
    This independent test ordering is not target-platform qualification.
    """
    raw = UUID(value).bytes_le
    return bytes(raw[i] for i in (10, 11, 12, 13, 14, 15, 8, 9, 6, 7, 4, 5, 0, 1, 2, 3))


def request_oracle(command, selection):
    """Hash public inputs independently, never use repository hash helpers."""
    import json
    return sha({
        "domain": "ontology-i2-sql-request-v1",
        "operation": "append-direct-dependency-group",
        "i1_request_hash": sha({
            "domain": "ontology-synthetic-group-request-v1",
            "operation": "append-direct-dependency-group",
            "expected_store_generation": command.expected_store_generation,
            "expected_revisions": [list(p) for p in command.expected_revisions],
            "request_id": command.request_id, "actor_ref": command.actor_ref,
            "reason": command.reason, "proposal_hash": sha(json.loads(command.proposal)),
        }),
        "selection": dict(selection.__dict__),
    })


def audit_oracle(group, command, selection, previous=None):
    return {
        "domain": "ontology-i2-audit-v1", "group": group,
        "selection": dict(selection.__dict__),
        "sql_request_hash": request_oracle(command, selection),
        "previous_audit_hash": previous,
    }


def receipt_oracle(group, command, selection, audit):
    return {
        "domain": "ontology-i2-mutation-receipt-v1",
        "request_id": command.request_id,
        "sql_request_hash": request_oracle(command, selection),
        "store_generation": GENERATION,
        "recorded_checkpoint": group["change"]["change_seq"],
        "change_hash": group["change"]["change_hash"], "audit_hash": sha(audit),
        "revisions": sorted([[r["record_uid"], r["revision"]] for r in group["records"]]),
        "catalog_revision": 1, "assignment_revision": 1,
        "binding_revision": 1 if selection.import_release else 2,
        "dataset_uid": group["dataset"]["dataset_uid"],
        "dataset_manifest_hash": group["dataset"]["manifest_hash"],
        "snapshot_uid": group["snapshot"]["snapshot_uid"],
        "snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
        "origin": "mock-import", "inspection_only": True,
    }


class TableClient:
    """Tiny relational fake: reads derive ONLY from staged rows, not proposals.

    Understands the bounded SELECT/INSERT/head-CAS vocabulary. Unknown statements
    fail loudly. This does not execute SQL, enforce DDL or simulate real isolation.
    """

    def __init__(self, retained):
        self.tables = {
            "StoreState": [dict(singleton=1, store_generation=GENERATION,
                                last_change=0, last_audit_hash=None,
                                physical_schema_version=PHYSICAL_VERSION,
                                format_id=FORMAT, restore_mode=0)],
            "FormatRegistry": [dict(format_id=FORMAT, format_bytes=retained.encoded(),
                                    format_hash=sha(dict(retained.__dict__)))],
        }
        self.events = []
        self.fail_insert = None
        self.commit_outcome = True
        self.persist_unknown = False
        self.before_commit = None
        self.read_hook = None
        self.sessions = []
        self.unsupported = []
        self.sql_guid_tables = frozenset()
        self.guid_readbacks = []
        self.transform_readback = None

    def begin_synthetic(self, profile, *, isolation, timeout_seconds):
        assert isolation == "SERIALIZABLE" and timeout_seconds == 15
        session = TableSession(self)
        self.sessions.append(session)
        return session


class TableSession:
    def __init__(self, owner):
        self.owner = owner
        self.tables = deepcopy(owner.tables)
        self.closed = False

    def fetch(self, sql, parameters, *, max_rows):
        try:
            return self._fetch(sql, parameters, max_rows=max_rows)
        except (AssertionError, KeyError, StopIteration) as error:
            self.owner.unsupported.append((sql, str(error)))
            raise

    def _fetch(self, sql, parameters, *, max_rows):
        self.owner.events.append(("fetch", sql, parameters, max_rows))
        if self.owner.read_hook:
            answer = self.owner.read_hook(sql, parameters)
            if answer is not None:
                return answer
        text = sql.replace(" WITH (UPDLOCK,HOLDLOCK)", "")
        match = re.fullmatch(r"SELECT (.+?) FROM ontology_i2\.(\w+)(.*)", text)
        assert match, sql
        projection, table, tail = match.groups()
        rows = [dict(row) for row in self.tables.get(table, [])]
        # A two-table equijoin, independently evaluated from persisted heads.
        join = re.match(
            r" (\w+) JOIN ontology_i2\.(\w+) (\w+) ON (.+?) WHERE (.*)", tail)
        if join:
            left, right_table, right, on, where = join.groups()
            candidates = [
                {**{left + "." + k: v for k, v in a.items()},
                 **{right + "." + k: v for k, v in b.items()}}
                for a in rows for b in self.tables.get(right_table, [])
            ]
            rows = [r for r in candidates if all(
                r[x] == r[y] for x, y in
                (part.split("=") for part in on.split(" AND ")))]
            tail = " WHERE " + where
        order = None
        if " ORDER BY " in tail:
            tail, order = tail.split(" ORDER BY ")
        if tail:
            assert tail.startswith(" WHERE "), sql
            where = tail[7:]
            if "definition_uid=? OR" in where:
                source, kind, key, definition, evidence = parameters
                rows = [r for r in rows if
                        (r["source_uid"], r["record_kind"], r["key_hash"]) == (source, kind, key)
                        and (r["definition_uid"] == definition
                             or r["definition_uid"] is None and r["evidence_kind"] == evidence)]
            else:
                values = iter(parameters)
                for condition in where.split(" AND "):
                    term = re.fullmatch(r"([\w.]+)(<=|=)(\?|[0-9]+)", condition)
                    assert term, condition
                    column, op, rhs = term.groups()
                    expected = next(values) if rhs == "?" else int(rhs)
                    rows = [r for r in rows if (r[column] == expected if op == "="
                                               else r[column] <= expected)]
                assert next(values, None) is None
        if order:
            descending = order.endswith(" DESC")
            columns = order.removesuffix(" DESC").split(",")
            rows.sort(key=lambda r: tuple(
                sql_guid_order(r[c]) if table in self.owner.sql_guid_tables and c == "record_uid"
                else r[c] for c in columns), reverse=descending)
        if projection.startswith("TOP (1) "):
            projection = projection[8:]
            rows = rows[:1]
        if projection.startswith("MAX("):
            column = projection[4:-1]
            result = ((max((r[column] for r in rows), default=None),),)
        else:
            result = tuple(tuple(r[c] for c in projection.split(",")) for r in rows)
        if table in self.owner.sql_guid_tables:
            self.owner.guid_readbacks.append((table, parameters, result))
        if self.owner.transform_readback:
            result = self.owner.transform_readback(table, parameters, result, max_rows)
        if len(result) > max_rows:
            raise RuntimeError("fake bounded allocation overflow")
        return result

    def execute(self, sql, parameters):
        self.owner.events.append(("execute", sql, parameters))
        insert = re.fullmatch(
            r"INSERT INTO ontology_i2\.(\w+) \(([^)]+)\) VALUES \([?,]+\)", sql)
        if insert:
            table, columns = insert.groups()
            if self.owner.fail_insert == table:
                raise RuntimeError("synthetic insertion failure")
            self.tables.setdefault(table, []).append(dict(zip(columns.split(","), parameters)))
            return 1
        if sql.startswith("UPDATE ontology_i2.StoreState SET last_audit_hash="):
            new, generation, old, repeated = parameters
            assert repeated == old
            row = self.tables["StoreState"][0]
            if (row["store_generation"], row["last_audit_hash"]) != (generation, old):
                return 0
            row["last_audit_hash"] = new
            return 1
        update = re.fullmatch(
            r"UPDATE ontology_i2\.(\w+) SET head_revision=\? WHERE (\w+)=\? "
            r"AND head_revision( IS NULL|=\?)", sql)
        assert update, sql
        table, key, predicate = update.groups()
        new, uid, *old = parameters
        expected = None if predicate == " IS NULL" else old[0]
        matches = [r for r in self.tables[table]
                   if r[key] == uid and r["head_revision"] == expected]
        for row in matches:
            row["head_revision"] = new
        return len(matches)

    def commit(self):
        self.owner.events.append(("commit",))
        if self.owner.before_commit:
            self.owner.before_commit()
        if self.owner.commit_outcome is True or self.owner.persist_unknown:
            self.owner.tables = deepcopy(self.tables)
        return self.owner.commit_outcome

    def rollback(self):
        self.owner.events.append(("rollback",))
        self.tables = deepcopy(self.owner.tables)

    def close(self):
        self.owner.events.append(("close",))
        self.closed = True


class Clock:
    def __init__(self, stamps):
        self.stamps = stamps
        self.calls = 0

    def allocate(self, session, generation, after):
        self.calls += 1
        state = session.tables["StoreState"][0]
        assert (state["store_generation"], state["last_change"]) == (generation, after)
        stamp = next(s for s in self.stamps if s.change_seq > after)
        state["last_change"] = stamp.change_seq
        return stamp


class Admission:
    def __init__(self):
        self.calls = []
        self.deny_at = None

    def admit(self, **context):
        self.calls.append(context)
        if len(self.calls) == self.deny_at:
            raise RuntimeError("synthetic revocation")
        return context["operation_hash"]


class Fence:
    def __init__(self):
        self.allowed = True
        self.intents = []
        self.acks = []
        self.aborts = []

    def check(self, generation):
        return self.allowed

    def prepare(self, generation, request_id, intent, intent_hash):
        import json
        assert sha(json.loads(intent)) == intent_hash
        self.intents.append(intent)
        return "synthetic-ticket"

    def acknowledge(self, ticket, change_hash):
        self.acks.append((ticket, change_hash))
        return True

    def aborted(self, ticket):
        self.aborts.append(ticket)
        return True


class SqlFixture(OperationalFixture):
    def setUp(self):
        super().setUp()
        self.selection = Selection(
            GENERATION, OTHER_UID, "00000000-0000-4000-8000-000000000003",
            1, 0, 0, True)
        self.current = replace(self.selection, expected_assignment_revision=1,
                               expected_binding_revision=2, import_release=False)
        self.correction_selection = replace(self.current, expected_binding_revision=1)
        self.retained = RetainedFormat(
            FORMAT, self.validator.schema_hash, sha(self.validator._catalog.schema),
            "1" * 64, "2" * 64)
        self.client = TableClient(self.retained)
        self.admission, self.fence = Admission(), Fence()
        self.clock = Clock((self.scenario.baseline_stamp, self.scenario.correction_stamp))
        self.dependencies = SqlDependencies(
            self.client,
            GovernmentDatabaseProfile(
                HOST, "synthetic", "https://login.microsoftonline.us",
                "https://database.usgovcloudapi.net/.default", True, False, True),
            frozenset({(HOST, "synthetic")}), self.validator, self.retained,
            self.admission, self.fence, self.clock)
        self.reader = SqlHistoryRepository(dependencies=self.dependencies)

    def append(self, command=None, selection=None):
        return append_group(command or self.scenario.baseline,
                            selection=selection or self.selection, dependencies=self.dependencies)

    def populate(self):
        self.append()
        self.append(self.scenario.correction, self.correction_selection)

    def inspect(self, checkpoint=25, **kwargs):
        return self.reader.inspect(
            store_generation=GENERATION, actor_ref=self.scenario.baseline.actor_ref,
            selection=self.current, group_uid=self.baseline["group_uid"],
            checkpoint=checkpoint, effective_at=kwargs.pop("effective_at", NOON),
            record_uid=self.scenario.evidence_record_uid, **kwargs)

    def error(self, code, function, *args, **kwargs):
        with self.assertRaises(OperationalError) as caught:
            function(*args, **kwargs)
        self.assertEqual(self.client.unsupported, [], "fake lacks required query support")
        self.assertEqual(caught.exception.code, code)

    def denied(self, function, *args, **kwargs):
        """A missing fake query must not masquerade as an application denial."""
        with self.assertRaises(OperationalError):
            function(*args, **kwargs)
        self.assertEqual(self.client.unsupported, [], "fake lacks required query support")
        self.assertTrue(self.client.sessions[-1].closed)


class SqlRepositoryTests(SqlFixture, unittest.TestCase):
    def test_sc06_sql_guid_order_preserves_append_and_historical_inspection_membership(self):
        import json
        self.client.sql_guid_tables = frozenset({"DatasetMember", "DatasetRecord"})
        self.populate()
        # Inspect BOTH retained groups, not merely the new append's readback.
        for checkpoint, quantity in ((10, 2), (25, 3)):
            result = self.inspect(checkpoint)
            self.assertEqual(json.loads(result.segment)["payload"]["bom-quantity"], quantity)
            self.assertTrue(result.inspection_only)
        for table in self.client.sql_guid_tables:
            for group in (self.baseline, self.correction):
                with self.subTest(table=table, checkpoint=group["change"]["change_seq"]):
                    dataset_uid = group["dataset"]["dataset_uid"]
                    reads = [rows for name, parameters, rows in self.client.guid_readbacks
                             if name == table and parameters == (dataset_uid,)]
                    self.assertTrue(reads, "the SQL-ordered query must actually be exercised")
                    expected = sorted(
                        (r["record_uid"], r["revision"], s["segment_no"])
                        if table == "DatasetMember" else (r["record_uid"], r["revision"])
                        for r in group["records"]
                        for s in (r["segments"] if table == "DatasetMember" else [None]))
                    for rows in reads:
                        self.assertEqual(sorted(rows), expected)
                        # The former direct tuple comparison would reject this
                        # exact valid response. Do not silently use Python order.
                        self.assertNotEqual(rows, tuple(expected))
        self.assertEqual(self.client.unsupported, [])
        self.assertEqual(sum(e[0] == "commit" for e in self.client.events), 2)

    def test_sc06_sql_guid_sorting_does_not_hide_missing_duplicate_extra_or_overflow_rows(self):
        for table in ("DatasetMember", "DatasetRecord"):
            for fault in ("missing", "duplicate", "extra", "overflow"):
                for path in ("append", "inspect"):
                    with self.subTest(table=table, fault=fault, path=path):
                        self.client = TableClient(self.retained)
                        self.client.sql_guid_tables = frozenset({"DatasetMember", "DatasetRecord"})
                        self.dependencies = replace(self.dependencies, client=self.client)
                        self.reader = SqlHistoryRepository(dependencies=self.dependencies)
                        if path == "inspect":
                            self.populate()
                        before = deepcopy(self.client.tables)
                        commits = sum(e[0] == "commit" for e in self.client.events)
                        injected = []

                        def corrupt_readback(name, parameters, rows, limit):
                            if name != table:
                                return rows
                            injected.append((name, parameters, limit))
                            if fault == "missing":
                                return rows[1:]
                            if fault == "duplicate":
                                return (*rows, rows[0])
                            if fault == "extra":
                                extra = ((OTHER_UID, 1, 1) if table == "DatasetMember"
                                         else (OTHER_UID, 1))
                                self.assertNotIn(extra[0], [row[0] for row in rows])
                                return (*rows, extra)
                            return (rows[0],) * (limit + 1)

                        self.client.transform_readback = corrupt_readback
                        self.error("storage-unavailable" if fault == "overflow"
                                   else "integrity-mismatch",
                                   self.append if path == "append" else self.inspect)
                        self.assertTrue(injected, "failure must reach the targeted readback")
                        self.assertEqual(self.client.tables, before)
                        self.assertEqual(sum(e[0] == "commit" for e in self.client.events), commits)
                        self.assertTrue(self.client.sessions[-1].closed)

    def test_tx01_tx02_tx08_baseline_correction_and_independent_heads(self):
        import json
        self.populate()
        rows = self.client.tables
        self.assertEqual([r["group_bytes"] for r in rows["GroupHistory"]],
                         [canonical(self.baseline), canonical(self.correction)])
        self.assertEqual(rows["CatalogVersion"][0]["head_revision"], 1)
        self.assertEqual(rows["UseCase"][0]["head_revision"], 1)
        self.assertEqual(rows["ExecutionBinding"][0]["head_revision"], 2)
        self.assertEqual(rows["StoreState"][0]["last_change"], 25)
        self.assertEqual({r["head_revision"] for r in rows["ManagedRecord"]}, {2})
        self.assertEqual(rows["Release"][0]["canonical_bytes"],
                         canonical(self.catalog))
        for stored in rows["ManagedRecord"]:
            record = next(r for r in self.baseline["records"]
                          if r["record_uid"] == stored["record_uid"])
            self.assertEqual(stored["identity_bytes"], canonical({
                "source": self.baseline["source"], "kind": record["kind"],
                "definition_uid": record["definition_uid"],
                "definition_id": record["definition_id"],
                "evidence_kind": record["evidence_kind"], "key": record["key"],
            }))
        self.assertTrue(all(s.closed for s in self.client.sessions))
        for checkpoint, quantity in ((9, None), (10, 2), (24, 2), (25, 3)):
            result = self.inspect(checkpoint)
            self.assertTrue(result.inspection_only)
            self.assertEqual(result.history_completeness, "baseline-only")
            self.assertEqual([g.code for g in result.gaps], ["baseline-only"])
            if quantity is None:
                self.assertEqual(result.availability, "unavailable")
                self.assertIsNone(result.segment)
            else:
                self.assertEqual(json.loads(result.segment)["payload"]["bom-quantity"], quantity)
        self.assertEqual(self.inspect(effective_at="2026-12-02T00:00:00Z").availability,
                         "unavailable")
        self.error("checkpoint-conflict", self.inspect, 26)
        for group, command, selection in (
                (self.baseline, self.scenario.baseline, self.selection),
                (self.correction, self.scenario.correction, self.correction_selection)):
            audit = audit_oracle(
                group, command, selection,
                None if group is self.baseline else rows["ChangeSet"][0]["audit_hash"])
            receipt = receipt_oracle(group, command, selection, audit)
            actual = next(r for r in rows["MutationReceipt"] if r["request_id"] == command.request_id)
            self.assertEqual(actual["receipt_bytes"], canonical(receipt))
            self.assertEqual(self.reader.lookup_receipt(command, selection=selection),
                             canonical(receipt))

    def test_tx04_generation_precedes_receipt_admission_clock_and_effects(self):
        self.append()
        before = deepcopy(self.client.tables)
        self.client.events.clear()
        admitted = len(self.admission.calls)
        self.error("store-generation-conflict", self.append,
                   replace(self.scenario.baseline, expected_store_generation=OTHER_UID))
        queries = [event for event in self.client.events if event[0] == "fetch"]
        self.assertEqual(len(queries), 1)
        self.assertIn("StoreState", queries[0][1])
        self.assertEqual(self.clock.calls, 1)
        self.assertEqual(len(self.admission.calls), admitted)
        self.assertEqual(self.client.tables, before)
        self.client.events.clear()
        self.error("store-generation-conflict", self.reader.lookup_receipt,
                   replace(self.scenario.baseline, expected_store_generation=OTHER_UID),
                   selection=self.selection)
        self.assertEqual(len([e for e in self.client.events if e[0] == "fetch"]), 1)
        self.assertEqual(len(self.admission.calls), admitted)
        self.assertEqual(self.client.tables, before)

    def test_tx03_failed_audit_or_receipt_rolls_back_every_staged_row_and_clock(self):
        for table in ("ChangeSet", "MutationReceipt"):
            with self.subTest(table=table):
                before = deepcopy(self.client.tables)
                self.client.fail_insert = table
                self.error("audit-unavailable" if table == "ChangeSet" else "storage-unavailable",
                           self.append)
                self.assertTrue(any(table in e[1] for e in self.client.events
                                    if e[0] == "execute"))
                self.assertEqual(self.client.tables, before)
                self.assertFalse(any(e[0] == "commit" for e in self.client.events))
                self.assertTrue(self.client.sessions[-1].closed)
                self.assertFalse(self.fence.intents)

    def test_tx05_ambiguous_commit_never_retries_or_relabels_receipt_as_success(self):
        for persisted in (False, True):
            with self.subTest(persisted=persisted):
                client = TableClient(self.retained)
                self.client = client
                self.dependencies = replace(self.dependencies, client=client)
                self.reader = SqlHistoryRepository(dependencies=self.dependencies)
                client.commit_outcome, client.persist_unknown = None, persisted
                self.error("commit-outcome-unknown", self.append)
                self.assertEqual(sum(e[0] == "commit" for e in client.events), 1)
                self.assertEqual(len(client.sessions), 1)
                self.assertFalse(self.fence.aborts)
                receipt = self.reader.lookup_receipt(self.scenario.baseline, selection=self.selection)
                self.assertEqual(receipt is not None, persisted)
                self.assertEqual(sum(e[0] == "commit" for e in client.events), 1)
                if persisted:
                    self.error("request-id-conflict", self.append)
                    self.error("request-id-conflict", self.reader.lookup_receipt,
                               replace(self.scenario.baseline, actor_ref="other-actor"),
                               selection=self.selection)

    def test_tx10_current_admission_and_fence_rechecked_before_delivery(self):
        self.populate()
        self.admission.deny_at = len(self.admission.calls) + 3
        self.error("admission-denied", self.inspect)
        self.admission.deny_at = None
        self.fence.allowed = False
        self.error("authority-unavailable", self.inspect)
        self.assertTrue(self.client.sessions[-1].closed)
        self.fence.allowed = True
        self.client.tables["FormatRegistry"][0]["format_bytes"] += b" "
        self.error("schema-incompatible", self.inspect)

    def test_mr04_tx05_prepare_precedes_commit_and_lost_ack_is_unknown(self):
        from unittest.mock import patch
        import json

        def verify_prepared():
            self.assertEqual(len(self.fence.intents), 1)
            intent = json.loads(self.fence.intents[0])
            self.assertEqual(intent["group"], self.baseline)
            self.assertEqual(intent["request_hash"],
                             request_oracle(self.scenario.baseline, self.selection))
            self.assertEqual(intent["authority_actions"],
                             ["mock-release-import", "first-assignment", "dataset-seal", "bind"])
            self.assertEqual(self.fence.acks, [])

        self.client.before_commit = verify_prepared
        with patch.object(self.fence, "acknowledge", return_value=False) as acknowledge:
            self.error("commit-outcome-unknown", self.append)
        acknowledge.assert_called_once_with("synthetic-ticket",
                                            self.baseline["change"]["change_hash"])
        self.assertEqual(len(self.client.tables["MutationReceipt"]), 1)
        self.assertEqual(self.client.tables["StoreState"][0]["last_change"], 10)
        self.assertFalse(self.fence.aborts)
        self.assertEqual(sum(e[0] == "commit" for e in self.client.events), 1)
        self.assertTrue(self.client.sessions[-1].closed)

    def test_tx01_typed_persisted_heads_refuse_boolean_and_float_aliases(self):
        self.populate()
        pristine = deepcopy(self.client.tables)
        for forged in (True, 1.0):
            with self.subTest(forged=forged):
                self.client.tables = deepcopy(pristine)
                self.client.tables["UseCase"][0]["head_revision"] = forged
                before = deepcopy(self.client.tables)
                self.error("integrity-mismatch", self.append,
                           replace(self.scenario.correction, request_id=OTHER_UID), self.current)
                self.assertEqual(self.client.tables, before)

    def test_sc02_sc10_tx09_persisted_identity_release_and_binding_corruption_refuse(self):
        self.populate()
        pristine = deepcopy(self.client.tables)
        attacks = (
            ("ManagedRecord", "identity_bytes", b'{"key":[["id","integer",1]]}',
             "revision-conflict"),
            ("ReleaseSource", "declaration_bytes", b"{}", "source-declaration-mismatch"),
            ("Release", "canonical_bytes", canonical({}), "release-unavailable"),
            ("BindingRevision", "dataset_uid", OTHER_UID, "binding-conflict"),
            ("BindingRevision", "dataset_manifest_hash", "0" * 64, "binding-conflict"),
            ("AssignmentRevision", "release_uid", OTHER_UID, "assignment-conflict"),
        )
        for table, field, value, code in attacks:
            with self.subTest(table=table, field=field):
                self.client.tables = deepcopy(pristine)
                self.client.tables[table][-1][field] = value
                before = deepcopy(self.client.tables)
                # Another append must first validate ALL current dependency heads.
                self.error(code, self.append,
                           replace(self.scenario.correction, request_id=OTHER_UID), self.current)
                self.assertEqual(self.client.tables, before)

    def test_sc02_full_typed_key_and_exact_source_declarations_rejected_before_writes(self):
        import json
        for attack in ("partial-key", "typed-key", "key-order", "source-date",
                       "dataset-version", "calculation"):
            with self.subTest(attack=attack):
                group = json.loads(self.scenario.baseline.proposal)
                evidence = next(r for r in group["records"] if r["kind"] == "evidence")
                if attack == "partial-key":
                    evidence["key"].pop()
                elif attack == "typed-key":
                    evidence["key"][0][1:] = ["integer", 1]
                elif attack == "key-order":
                    evidence["key"].reverse()
                elif attack == "source-date":
                    group["snapshot"]["as_of_date"] = "2026-12-02"
                elif attack == "dataset-version":
                    group["dataset"]["dataset_version"] = "different"
                else:
                    group["dataset"]["calculation_version"] = "different"
                seal(group)
                before = deepcopy(self.client.tables)
                with self.assertRaises(OperationalError):
                    self.append(replace(self.scenario.baseline, proposal=canonical(group)))
                self.assertEqual(self.client.tables, before)

    def test_sc09_tx02_history_bounds_gaps_and_exact_dataset_no_fallback(self):
        self.populate()
        old = self.baseline["dataset"]
        result = self.inspect(dataset_uid=old["dataset_uid"],
                              dataset_manifest_hash=old["manifest_hash"])
        import json
        self.assertEqual(json.loads(result.segment)["payload"]["bom-quantity"], 2)
        self.error("selector-invalid", self.inspect, dataset_uid=old["dataset_uid"])
        self.client.tables["HistoryStatus"][0].update(
            completeness="partial",
            gaps_bytes=canonical({"gaps": [{"code": "missing-source-history",
                                            "from_revision": 0, "to_revision": 0}]}))
        self.assertEqual([g.code for g in self.inspect().gaps], ["missing-source-history"])
        self.client.read_hook = lambda sql, params: (
            tuple((10, FORMAT, canonical(self.baseline)) for _ in range(65))
            if "FROM ontology_i2.GroupHistory " in sql else None)
        self.error("capacity-unavailable", self.inspect)
        self.client.read_hook = None
        self.client.tables["HistoryStatus"].clear()
        self.error("history-unavailable", self.inspect)

    def test_tx10_withdrawn_now_denies_historically_sealed_inspection_and_receipt(self):
        self.populate()
        # Revocation of the OLD dataset must still apply to checkpoint 10,
        # even though its historical DatasetState at 10 remains sealed.
        old_uid = self.baseline["dataset"]["dataset_uid"]
        row = next(r for r in self.client.tables["Dataset"] if r["dataset_uid"] == old_uid)
        row["status"] = "withdrawn"
        self.client.tables["DatasetState"].append(
            dict(dataset_uid=old_uid, revision=2, change_seq=25, status="withdrawn"))
        with self.subTest(path="historical-inspection"):
            self.denied(self.inspect, 10)
        with self.subTest(path="exact-historical-dataset"):
            self.denied(self.inspect, dataset_uid=old_uid,
                        dataset_manifest_hash=self.baseline["dataset"]["manifest_hash"])
        with self.subTest(path="receipt"):
            self.denied(self.reader.lookup_receipt, self.scenario.baseline,
                        selection=self.selection)

    def test_tx09_inspection_checks_current_and_historical_binding_without_substitution(self):
        import json
        self.populate()
        self.client.events.clear()
        historical = self.inspect(10)
        self.assertEqual(json.loads(historical.segment)["payload"]["bom-quantity"], 2)
        self.assertEqual(historical.record_revision, 1)
        self.assertEqual(json.loads(historical.segment)["snapshot_uid"],
                         self.baseline["snapshot"]["snapshot_uid"])
        # Current binding is D2 but explicit historical D1 is still D1, not D2.
        explicit = self.inspect(
            dataset_uid=self.baseline["dataset"]["dataset_uid"],
            dataset_manifest_hash=self.baseline["dataset"]["manifest_hash"])
        self.assertEqual(json.loads(explicit.segment)["payload"]["bom-quantity"], 2)
        self.assertEqual(explicit.selected_dataset_uid, self.baseline["dataset"]["dataset_uid"])
        reads = [e[1] for e in self.client.events if e[0] == "fetch"]
        for table in ("AssignmentRevision", "BindingRevision"):
            self.assertTrue(any("ontology_i2." + table in sql for sql in reads),
                            "inspection must resolve persisted " + table)

    def test_tx10_invalid_current_assignment_or_binding_denies_old_inspection(self):
        self.populate()
        pristine = deepcopy(self.client.tables)
        for table, field, value in (
            ("UseCase", "head_revision", 0),
            ("AssignmentRevision", "action", "unassign"),
            ("AssignmentRevision", "release_uid", OTHER_UID),
            ("ExecutionBinding", "head_revision", 1),
            ("BindingRevision", "action", "unbind"),
            ("BindingRevision", "dataset_manifest_hash", "0" * 64),
            ("BindingRevision", "assignment_revision", 0),
        ):
            with self.subTest(table=table, field=field):
                self.client.tables = deepcopy(pristine)
                self.client.tables[table][-1][field] = value
                self.denied(self.inspect, 10)
                self.assertEqual(self.client.tables[table][-1][field], value)

    def test_tx09_wrong_historical_binding_cannot_be_repaired_by_current_d2(self):
        self.populate()
        # Both datasets really exist, with identical labels. Only the revision-1
        # binding projection is corrupt; revision 2 and its current head are good.
        old_binding = self.client.tables["BindingRevision"][0]
        old_binding["dataset_uid"] = self.correction["dataset"]["dataset_uid"]
        self.denied(self.inspect, 10)

    def test_tx09_historical_assignment_not_inferred_from_matching_current_release(self):
        self.populate()
        # A current assignment with a matching release is not proof that an
        # assignment existed at the earlier requested checkpoint.
        self.client.tables["AssignmentRevision"][0]["change_seq"] = 25
        self.denied(self.inspect, 10)

    def test_tx10_dataset_state_rechecked_after_admission_before_read_delivery(self):
        from unittest.mock import patch
        self.populate()
        old_uid = self.baseline["dataset"]["dataset_uid"]
        for path in ("inspect", "receipt"):
            with self.subTest(path=path):
                admitted_groups = []
                original_admit = self.admission.admit

                def withdraw_after_admission(**context):
                    answer = original_admit(**context)
                    if context["group"] is not None and not admitted_groups:
                        admitted_groups.append(context["group"])
                        # Inject a later authoritative state at the disclosure
                        # boundary, leaving Dataset.status and old seal intact.
                        # This is branch testing, not an isolation simulation.
                        self.client.sessions[-1].tables["DatasetState"].append(
                            dict(dataset_uid=old_uid, revision=2,
                                 change_seq=25, status="withdrawn"))
                    return answer

                with patch.object(self.admission, "admit", side_effect=withdraw_after_admission):
                    if path == "inspect":
                        self.denied(self.inspect, 10)
                    else:
                        self.denied(self.reader.lookup_receipt, self.scenario.baseline,
                                    selection=self.selection)
                self.assertEqual(len(admitted_groups), 1)
                self.assertEqual(sum(e[0] == "commit" for e in self.client.events), 2)

    def test_sc02_source_normalized_columns_must_match_retained_bytes_on_reuse(self):
        source = self.baseline["source"]
        for field in ("tenant_uid", "workspace_uid", "source_id"):
            with self.subTest(field=field):
                self.client.tables["SourceIdentity"] = [{
                    **source, "source_bytes": canonical(source),
                    field: "other-source" if field == "source_id" else OTHER_UID,
                }]
                before = deepcopy(self.client.tables)
                self.denied(self.append)
                self.assertEqual(self.client.tables, before)

    def test_sc02_source_normalized_columns_must_match_on_inspect_and_receipt(self):
        self.populate()
        pristine = deepcopy(self.client.tables)
        for field in ("tenant_uid", "workspace_uid", "source_id"):
            for path in ("inspect", "receipt", "append"):
                with self.subTest(field=field, path=path):
                    self.client.tables = deepcopy(pristine)
                    row = self.client.tables["SourceIdentity"][0]
                    row[field] = "other-source" if field == "source_id" else OTHER_UID
                    if path == "inspect":
                        self.denied(self.inspect)
                    elif path == "receipt":
                        self.denied(self.reader.lookup_receipt, self.scenario.baseline,
                                    selection=self.selection)
                    else:
                        self.denied(self.append,
                                    replace(self.scenario.correction, request_id=OTHER_UID),
                                    self.current)
                    self.assertEqual(self.client.tables["SourceIdentity"][0], row)
