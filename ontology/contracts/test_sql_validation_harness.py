"""Independent §15 mock evidence; never SQL/platform/customer qualification.

The only SQL interpreter here is the existing repository test's TableSession.
Faults configure that model or remove real staged rows, never script SELECT
responses.  Hashes below deliberately do not call harness summary/hash helpers.
"""

from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import fields, is_dataclass, replace, FrozenInstanceError
import hashlib
import importlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from test_operational_records import GENERATION, canonical, sha
from test_sql_repository import (
    Admission, Clock, Fence, SqlFixture, TableClient, TableSession,
    audit_oracle, receipt_oracle,
)
import sql_repository as repository
from operational_records import OperationalError


SECRET = "SECRET-token-sql-host-actor-policy"
ROOT = Path(__file__).resolve().parents[2]
COLUMNS = {table: tuple(columns.split()) for table, columns in repository._COLUMNS.items()}
COLUMNS.update({
    "StoreState": ("singleton", "store_generation", "last_change", "last_audit_hash",
                   "physical_schema_version", "format_id", "restore_mode"),
    "FormatRegistry": ("format_id", "format_bytes", "format_hash"),
})
TABLES = tuple(sorted(COLUMNS))
PHASES = tuple(sorted(("setup", "first", "stage", "selected", "precommit",
                       "postcommit", "final", "cleanup")))
PORTS = tuple(sorted(("clock", "admit", "check", "prepare", "acknowledge", "aborted")))

# Independent schedules/oracles. None of these expected codes go to a factory,
# controller, repository, observer or production input.
SCHEDULES = {
    "tx03-baseline-control": ("B", "I10"),
    "tx03-correction-control": ("B", "C", "I10", "I25"),
    **{f"tx03-{version}-{fault}": (("B",) if version == "baseline" else ("B", "C"))
       for version in ("baseline", "correction")
       for fault in ("audit", "projection", "receipt", "closure")},
    "tx04-append-old-generation": ("B", "C"),
    "tx04-inspect-old-generation": ("B", "I10"),
    "tx04-receipt-old-generation": ("B", "L"),
    "tx05-unknown-not-published": ("B",),
    "tx05-unknown-published": ("B", "L"),
    "tx05-acknowledgement-lost": ("B",),
    "tx05-missing-then-unavailable": ("B", "L", "L"),
    "tx10-append-first-fence": ("B",),
    "tx10-append-precommit-fence": ("B",),
    "tx10-append-postcommit-fence": ("B",),
    "tx10-inspect-first-fence": ("B", "I10"),
    "tx10-inspect-final-fence": ("B", "I10"),
    "tx10-receipt-first-fence": ("B", "L"),
    "tx10-receipt-final-fence": ("B", "L"),
}


def raw_sha(value):
    return hashlib.sha256(value).hexdigest()


def array_bytes(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def cell_oracle(cell):
    if cell is None:
        return ["null"]
    if type(cell) is bool:
        return ["bool", cell]
    if type(cell) is int:
        return ["int", str(cell)]
    if type(cell) is str:
        return ["str", cell]
    if type(cell) is bytes:
        return ["bytes", len(cell), raw_sha(cell)]
    raise AssertionError("oracle received unsupported scalar")


def state_oracle(tables):
    """Direct modeled-row oracle, including duplicate rows and every byte."""
    if set(tables) - set(COLUMNS):
        raise AssertionError("oracle received an unknown modeled table")
    for table, actual_rows in tables.items():
        for row in actual_rows:
            if type(row) is not dict or set(row) != set(COLUMNS[table]):
                raise AssertionError("oracle received an inexact modeled row")
    digests = []
    for table in TABLES:
        rows = [[cell_oracle(row[column]) for column in COLUMNS[table]]
                for row in tables.get(table, ())]
        rows.sort(key=array_bytes)
        digest = raw_sha(array_bytes([
            "ontology-mock-sql-table-v1", table, list(COLUMNS[table]), rows,
        ]))
        digests.append({"table": table, "count": len(rows), "hash": digest})
    control, = tables["StoreState"]
    heads = []
    for table, key in (("CatalogVersion", "version_uid"), ("UseCase", "use_case_uid"),
                       ("ExecutionBinding", "binding_uid"), ("ManagedRecord", "record_uid")):
        heads.extend({"table": table, "uid": row[key], "revision": row["head_revision"]}
                     for row in tables.get(table, ()))
    heads.sort(key=lambda row: (row["table"], row["uid"],
                               -1 if row["revision"] is None else row["revision"]))
    receipts = sorted((
        {"request_id": row["request_id"], "length": len(row["receipt_bytes"]),
         "sha256": raw_sha(row["receipt_bytes"])}
        for row in tables.get("MutationReceipt", ())), key=lambda row: row["request_id"])
    return {
        "tables": digests,
        "state_hash": raw_sha(array_bytes([
            "ontology-mock-sql-state-v1",
            [[item["table"], item["count"], item["hash"]] for item in digests],
        ])),
        "heads": heads,
        "control": {"generation": control["store_generation"],
                    "checkpoint": control["last_change"],
                    "last_audit_hash": control["last_audit_hash"]},
        "audit_count": len(tables.get("ChangeSet", ())),
        "receipt_count": len(receipts),
        "receipt_bytes": receipts,
    }


def plain(value):
    """Serialize DTOs only, without invoking any production serializer."""
    if is_dataclass(value):
        return {field.name: plain(getattr(value, field.name)) for field in fields(value)}
    if type(value) is tuple:
        return [plain(item) for item in value]
    if value is None or type(value) in (str, int):
        return value
    raise AssertionError(f"non-DTO output type: {type(value).__name__}")


def input_oracle(value):
    scenario = value.scenario

    def metadata(command):
        return sha({
            "expected_store_generation": command.expected_store_generation,
            "expected_revisions": [list(pair) for pair in command.expected_revisions],
            "request_id": command.request_id, "actor_ref": command.actor_ref,
            "reason": command.reason,
        })

    return raw_sha(array_bytes([
        "ontology-mock-sql-input-v1",
        raw_sha(scenario.baseline.proposal), raw_sha(scenario.correction.proposal),
        metadata(scenario.baseline), metadata(scenario.correction),
        sha(dict(value.baseline_selection.__dict__)),
        sha(dict(value.correction_selection.__dict__)),
        sha({"baseline": dict(scenario.baseline_stamp.__dict__),
             "correction": dict(scenario.correction_stamp.__dict__)}),
        raw_sha(value.retained_format.encoded()),
    ]))


class Control:
    def __init__(self):
        self.value = False
        self.calls = 0
        self.callback = None

    def cancelled(self):
        self.calls += 1
        return self.callback() if self.callback else self.value


class RepositoryCalls:
    """Observe genuine method entry without replacing its installed bytecode."""

    def __init__(self):
        self.append, self.inspect, self.lookup = Mock(), Mock(), Mock()
        self.codes = {
            repository.append_group.__code__: "append",
            repository.SqlHistoryRepository.inspect.__code__: "inspect",
            repository.SqlHistoryRepository.lookup_receipt.__code__: "lookup",
        }

    def trace(self, frame, event, arg):
        if event != "call":
            return
        method = self.codes.get(frame.f_code)
        values = frame.f_locals
        if method == "append":
            self.append(values["command"], selection=values["selection"])
        elif method == "lookup":
            self.lookup(values["self"], values["command"], selection=values["selection"])
        elif method == "inspect":
            self.inspect(values["self"], **{key: values[key] for key in (
                "store_generation", "actor_ref", "selection", "group_uid", "checkpoint",
                "effective_at", "record_uid", "dataset_uid", "dataset_manifest_hash")})

    def __enter__(self):
        self.previous = sys.getprofile()
        sys.setprofile(self.trace)
        return self

    def __exit__(self, *exc):
        sys.setprofile(self.previous)


class ModelSession(TableSession):
    """Keep actual delegate calls as a second counter/reachability witness."""

    def fetch(self, sql, parameters, *, max_rows):
        if self.owner.fail_receipt_fetch and "FROM ontology_i2.MutationReceipt " in sql:
            self.owner.fail_receipt_fetch = False
            self.owner.actual.append(("fetch", "MutationReceipt", "attempt"))
            self.owner.actual.append(("fetch", "MutationReceipt", "raise"))
            raise RuntimeError(SECRET)
        match = __import__("re").search(r"FROM ontology_i2\.(\w+)", sql)
        table = match.group(1) if match else None
        self.owner.actual.append(("fetch", table, "attempt"))
        try:
            result = super().fetch(sql, parameters, max_rows=max_rows)
        except Exception:
            self.owner.actual.append(("fetch", table, "raise"))
            raise
        self.owner.actual.append(("fetch", table, "return"))
        return result

    def execute(self, sql, parameters):
        match = __import__("re").search(r"(?:INTO|UPDATE) ontology_i2\.(\w+)", sql)
        table = match.group(1) if match else None
        self.owner.actual.append(("execute", table, "attempt"))
        try:
            result = super().execute(sql, parameters)
        except Exception:
            self.owner.actual.append(("execute", table, "raise"))
            raise
        self.owner.actual.append(("execute", table, "return"))
        return result

    def commit(self):
        self.owner.actual.append(("commit", None, "attempt"))
        result = super().commit()
        self.owner.published.append(deepcopy(self.owner.tables))
        if self.owner.cancel_after_commit:
            self.owner.control.value = True
        self.owner.actual.append(("commit", None, "return"))
        return result

    def rollback(self):
        self.owner.actual.append(("rollback", None, "attempt"))
        return super().rollback()

    def close(self):
        self.owner.actual.append(("close", None, "attempt"))
        if self.owner.close_error:
            raise RuntimeError(SECRET)
        return super().close()


class ModelClient(TableClient):
    def __init__(self, retained, control):
        super().__init__(retained)
        self.model_identity = object()
        self.actual = []
        self.published = []
        self.fail_receipt_fetch = False
        self.close_error = False
        self.cancel_after_commit = False
        self.control = control

    def begin_synthetic(self, profile, *, isolation, timeout_seconds):
        assert isolation == "SERIALIZABLE" and timeout_seconds == 15
        self.actual.append(("begin", None, "attempt"))
        session = ModelSession(self)
        self.sessions.append(session)
        return session


class ModelClock(Clock):
    def allocate(self, session, generation, after):
        # §15 permits only this direct-table clock adaptation; no raw I/O.
        session.model_session.owner.actual.append(("clock", None, "attempt"))
        return super().allocate(session.model_session, generation, after)


class ModelAdmission(Admission):
    def __init__(self, client):
        super().__init__()
        self.client = client

    def admit(self, **context):
        self.client.actual.append(("admit", None, "attempt"))
        return super().admit(**context)


class ModelFence(Fence):
    def __init__(self, client):
        super().__init__()
        self.client = client
        self.deny_next = False
        self.lose_ack = False
        self.checks = []
        self.unresolved = False

    def check(self, generation):
        self.client.actual.append(("check", None, "attempt"))
        self.checks.append(generation)
        if self.deny_next:
            self.deny_next = False
            return False
        return not self.unresolved

    def prepare(self, *args):
        self.client.actual.append(("prepare", None, "attempt"))
        ticket = super().prepare(*args)
        self.unresolved = True
        return ticket

    def acknowledge(self, *args):
        self.client.actual.append(("acknowledge", None, "attempt"))
        result = super().acknowledge(*args)
        if self.lose_ack:
            return False
        self.unresolved = False
        return result

    def aborted(self, *args):
        self.client.actual.append(("aborted", None, "attempt"))
        result = super().aborted(*args)
        self.unresolved = False
        return result


class Observer:
    def __init__(self, harness, client):
        self.h = harness
        self.client = client
        self.model_identity = client.model_identity
        self.captures = []
        self.transform = None
        self.fail_at = None
        self.after_capture = None

    def image(self, tables):
        unknown = set(tables) - set(TABLES)
        if unknown:
            raise ValueError(SECRET)
        for table, actual_rows in tables.items():
            required_keys = frozenset(COLUMNS[table])
            for row in actual_rows:
                if type(row) is not dict or frozenset(row) != required_keys:
                    raise ValueError("invalid modeled row shape")
        return tuple(self.h.TableRows(
            table=table, columns=COLUMNS[table],
            rows=tuple(tuple(row[column] for column in COLUMNS[table])
                       for row in tables.get(table, ()))) for table in TABLES)

    def capture(self):
        number = len(self.captures) + 1
        raw = (deepcopy(self.client.tables),
               tuple((index, deepcopy(session.tables))
                     for index, session in enumerate(self.client.sessions, 1)
                     if not session.closed))
        self.captures.append(raw)
        if number == self.fail_at:
            raise RuntimeError(SECRET)
        result = self.h.ModelSnapshot(
            model_identity=self.model_identity, committed=self.image(raw[0]),
            active=tuple(self.h.ActiveImage(
                session_no=index, closed=False, tables=self.image(tables))
                for index, tables in raw[1]))
        if self.transform:
            result = self.transform(number, result)
        if self.after_capture:
            self.after_capture(number)
        return result


class Faults:
    def __init__(self, harness, client, fence):
        self.h, self.client, self.fence = harness, client, fence
        self.model_identity = client.model_identity
        self.context = None
        self.witness = None
        self.spec = None
        self.bindings, self.arms, self.sites, self.dispositions = [], [], [], []
        self.mutations = []
        self.disarms = self.unbinds = 0
        self.noop = False
        self.wrong_notice = False
        self.hook_error = False
        self.disarm_error = self.unbind_error = False
        self.on_before = None
        self.fired = False
        self.delegate_windows = []
        self.start = None

    def bind_step(self, context, witness):
        self.context, self.witness = context, witness
        self.bindings.append(context)
        self.start = len(self.client.actual)

    def arm(self, spec):
        self.spec = spec
        self.arms.append(spec)
        self.fired = False

    def notice(self, site, kind):
        self.witness(self.h.FaultNotice(
            call_no=site.call_no + int(self.wrong_notice), kind=kind))

    def before_call(self, site):
        self.sites.append(site)
        if self.hook_error:
            raise RuntimeError(SECRET)
        if self.on_before:
            self.on_before(site)
        if self.spec is None or self.noop or self.fired:
            return
        spec = self.spec
        kind = spec.kind
        selected = (
            kind == "insert-error" and site.method == "execute"
            and site.verb == "insert" and site.table == spec.table and site.occurrence == 1
            or kind == "remove-staged-member" and site.method == "fetch"
            and site.table == "DatasetMember"
            and any(row["dataset_uid"] == self.context.target_dataset_uid
                    for row in self.client.sessions[-1].tables.get("DatasetMember", ()))
            or kind == "unknown-commit" and site.method == "commit"
            or kind == "acknowledge-false" and site.method == "acknowledge"
            or kind == "fence-false" and site.method == "check" and site.phase == spec.phase
            or kind == "receipt-fetch-error" and site.method == "fetch"
            and site.table == "MutationReceipt" and site.occurrence == 1
        )
        if not selected:
            return
        self.notice(site, "reached")
        if kind == "insert-error":
            self.client.fail_insert = spec.table
        elif kind == "remove-staged-member":
            rows = self.client.sessions[-1].tables["DatasetMember"]
            victim = min((row for row in rows
                          if row["dataset_uid"] == self.context.target_dataset_uid),
                         key=lambda row: tuple(row[column] for column in COLUMNS["DatasetMember"]))
            rows.remove(victim)
        elif kind == "unknown-commit":
            self.client.commit_outcome = None
            self.client.persist_unknown = spec.publish
        elif kind == "acknowledge-false":
            self.fence.lose_ack = True
        elif kind == "fence-false":
            self.fence.deny_next = True
        elif kind == "receipt-fetch-error":
            self.client.fail_receipt_fetch = True
        self.fired = True
        self.mutations.append((self.context, site, kind))
        if kind != "unknown-commit":
            self.notice(site, "fired")

    def after_call(self, site, disposition):
        self.dispositions.append((site, disposition))
        if (self.spec is not None and self.spec.kind == "unknown-commit"
                and site.method == "commit" and self.fired):
            self.notice(site, "fired")

    def disarm(self):
        self.disarms += 1
        self.spec = None
        self.client.fail_insert = None
        self.client.commit_outcome = True
        self.client.persist_unknown = False
        if self.disarm_error:
            raise RuntimeError(SECRET)

    def unbind_step(self):
        self.unbinds += 1
        self.delegate_windows.append(tuple(self.client.actual[self.start:]))
        self.context = self.witness = None
        if self.unbind_error:
            raise RuntimeError(SECRET)


class Factory:
    def __init__(self, harness, fixture, control):
        self.h, self.fixture, self.control = harness, fixture, control
        self.calls = 0
        self.disposals = 0
        self.configure = None
        self.dispose_error = False
        self.client = self.observer = self.faults = self.dependencies = None

    def create(self, value):
        self.calls += 1
        client = self.client = ModelClient(value.retained_format, self.control)
        self.fence, self.receipt_fence = ModelFence(client), ModelFence(client)
        self.admission, self.receipt_admission = ModelAdmission(client), ModelAdmission(client)
        self.clock = ModelClock((value.scenario.baseline_stamp, value.scenario.correction_stamp))
        self.dependencies = replace(
            self.fixture.dependencies, client=client, fence=self.fence,
            admission=self.admission, clock=self.clock,
            retained_format=value.retained_format, validator=value.validator)
        self.observer = Observer(self.h, client)
        self.faults = Faults(self.h, client, self.fence)
        authority = None
        if value.case_id in ("tx05-unknown-published", "tx05-missing-then-unavailable"):
            authority = self.h.ReceiptAuthority(
                admission=self.receipt_admission, fence=self.receipt_fence,
                generation=GENERATION, synthetic_reconciled=True)
        case = self.h.SyntheticCase(
            model_identity=client.model_identity, dependencies=self.dependencies,
            observer=self.observer, faults=self.faults,
            receipt_authority=authority, dispose=self.dispose)
        return self.configure(case) if self.configure else case

    def dispose(self):
        self.disposals += 1
        # Disposal must never roll back/rewrite committed model rows.
        if self.dispose_error:
            raise RuntimeError(SECRET)


class SqlValidationHarnessTests(SqlFixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = importlib.import_module("sql_validation_harness")

    def make_input(self, case="tx03-baseline-control"):
        return self.h.HarnessInput(
            synthetic_only=True, case_id=case, scenario=self.scenario,
            baseline_selection=self.selection, correction_selection=self.correction_selection,
            validator=self.validator, retained_format=self.retained)

    def run_harness(self, case="tx03-baseline-control", configure=None, control=None, value=None):
        control = control or Control()
        factory = Factory(self.h, self, control)
        factory.configure = configure
        self.last_factory, self.last_control = factory, control
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            observation = self.h.run_case(
                value or self.make_input(case), factory=factory, control=control)
        self.assertEqual(stdout.getvalue(), "", "harness must not emit a console sink")
        self.assertEqual(stderr.getvalue(), "", "harness must not emit diagnostics")
        return observation, factory

    def assert_safe(self, observation):
        encoded = canonical(plain(observation))
        self.assertLessEqual(len(encoded), 262144)
        for forbidden in (SECRET, "synthetic-author", "synthetic.high-database",
                          "login.microsoftonline", "SELECT ", "INSERT INTO",
                          "Synthetic baseline;", "bom-quantity", "inspection_only",
                          "execution_token", "proposal", "synthetic-ticket"):
            self.assertNotIn(forbidden, encoded.decode())
        self.assertNotIn(SECRET, repr(observation))
        self.assertEqual(observation.mode, "mock-sql-only")
        header = {
            "mode", "case_id", "matrix_id", "input_hash", "retained_format_hash",
            "completion", "evidence_code", "cleanup", "cleanup_detail", "kind", "steps",
        }
        self.assertEqual(
            {field.name for field in fields(observation)},
            header | ({"stopped_steps"} if observation.kind == "detailed" else
                      {"detail_availability", "detail_code"}))
        self.assertEqual({field.name for field in fields(observation.cleanup_detail)},
                         {"disarm", "unbind", "dispose", "extra_close", "sessions_open_after"})
        for step in observation.steps:
            if observation.kind == "capacity":
                self.assertEqual({field.name for field in fields(step)}, {
                    "step_no", "selector", "outcome", "operation_code", "result_state",
                    "commit", "rollback", "close", "evidence", "fault_status",
                })
                continue
            self.assertEqual({field.name for field in fields(step)}, {
                "step_no", "role", "operation", "selector", "outcome", "operation_code",
                "result", "pre", "boundaries", "post", "events", "counters", "fault_status",
            })
            self.assertEqual({field.name for field in fields(step.counters)}, {
                "begin", "commit", "rollback", "close", "sql", "ports", "first_storage_read",
                "sessions_opened", "sessions_open_after", "unsupported_statements",
                "suppressed_calls", "authority_source",
            })
            for event in step.events:
                self.assertEqual({field.name for field in fields(event)}, {
                    "step_no", "ordinal", "kind", "edge", "phase", "table", "occurrence",
                })
            if step.result is not None:
                expected = {
                    "append": {"kind", "store_generation", "recorded_checkpoint",
                               "request_id", "revisions", "change_hash"},
                    "inspect": {"kind", "availability", "recorded_checkpoint", "record_revision",
                                "segment_no", "segment_length", "segment_sha256", "quantity"},
                    "receipt": {"kind", "presence", "length", "sha256"},
                }
                self.assertEqual({field.name for field in fields(step.result)},
                                 expected[step.result.kind])

    def assert_image(self, image, raw):
        self.assertEqual(image.availability, "available")
        self.assertEqual(plain(image.value.committed), state_oracle(raw[0]))
        self.assertEqual(plain(image.value.active), [
            {"session_no": number, "state": state_oracle(tables)}
            for number, tables in raw[1]])

    def assert_all_images(self, observation, factory):
        captures = iter(factory.observer.captures)
        for step in observation.steps:
            self.assert_image(step.pre, next(captures))
            for boundary in step.boundaries:
                self.assert_image(boundary.image, next(captures))
            self.assert_image(step.post, next(captures))
        self.assertEqual(list(captures), [])

    def assert_counters(self, observation, factory):
        sites = factory.faults.sites
        self.assertEqual([site.call_no for site in sites], list(range(1, len(sites) + 1)))
        events = [event for step in observation.steps for event in step.events]
        self.assertEqual([event.ordinal for event in events], list(range(1, len(events) + 1)))
        self.assertEqual(len(factory.faults.bindings), len(observation.steps))
        self.assertEqual(factory.faults.unbinds, len(observation.steps))
        for step in observation.steps:
            counts = step.counters
            self.assertEqual([(x.verb, x.table) for x in counts.sql],
                             [(v, t) for v in ("insert", "select", "update") for t in TABLES])
            self.assertEqual([(x.method, x.phase) for x in counts.ports],
                             [(m, p) for m in PORTS for p in PHASES])
            self.assertEqual(counts.sessions_opened, 1)
            self.assertEqual(counts.sessions_open_after, 0)
            self.assertEqual(counts.begin.attempts, 1)
            self.assertEqual(counts.close.attempts, 1)
            self.assertEqual(counts.unsupported_statements, 0)
            self.assertEqual(counts.suppressed_calls, 0)
            self.assertEqual(counts.first_storage_read, "StoreState")
            tallies = [counts.begin, counts.commit, counts.rollback, counts.close,
                       *(x.tally for x in counts.sql), *(x.tally for x in counts.ports)]
            self.assertTrue(all(type(t.attempts) is int and
                                t.attempts == t.returns + t.raises for t in tallies))
            actual_sites = [site for site in sites if site.step_no == step.step_no]
            occurrences = {}
            for site in actual_sites:
                key = ((site.method, site.table, site.verb)
                       if site.method in ("fetch", "execute") else (site.method,))
                occurrences[key] = occurrences.get(key, 0) + 1
                self.assertEqual(site.occurrence, occurrences[key])
                if site.method in ("rollback", "close", "aborted"):
                    self.assertEqual(site.phase, "cleanup")
                elif site.method == "check":
                    expected_phase = ("first" if site.occurrence == 1 else
                                      "precommit" if step.operation == "append"
                                      and site.occurrence == 2 else
                                      "postcommit" if step.operation == "append" else "final")
                    self.assertEqual(site.phase, expected_phase)
                elif site.method == "admit":
                    if step.operation == "append":
                        expected_phase = ("first", "stage", "precommit", "postcommit")[
                            site.occurrence - 1]
                    else:
                        missing = (step.operation == "lookup-receipt"
                                   and step.pre.value.committed.receipt_count == 0)
                        expected_phase = ("first" if site.occurrence == 1 else
                                          "final" if site.occurrence == 3 or missing else "selected")
                    self.assertEqual(site.phase, expected_phase)
                elif site.method in ("begin", "clock", "prepare", "commit", "acknowledge"):
                    self.assertEqual(site.phase, {"begin": "first", "clock": "stage",
                                                 "prepare": "precommit", "commit": "postcommit",
                                                 "acknowledge": "postcommit"}[site.method])
            self.assertEqual(sum(t.attempts for t in tallies), len(actual_sites))
            self.assertEqual(
                [(site.method, site.table, "attempt") for site in actual_sites],
                [entry for entry in factory.faults.delegate_windows[step.step_no - 1]
                 if entry[2] == "attempt"])
            for entry in counts.sql:
                method = "fetch" if entry.verb == "select" else "execute"
                self.assertEqual(entry.tally.attempts, sum(
                    site.method == method and site.verb == entry.verb and site.table == entry.table
                    for site in actual_sites))
            for entry in counts.ports:
                self.assertEqual(entry.tally.attempts, sum(
                    site.method == entry.method and site.phase == entry.phase
                    for site in actual_sites))
        self.assertEqual(factory.client.unsupported, [])
        self.assertTrue(all(session.closed for session in factory.client.sessions))
        self.assertEqual(factory.disposals, 1)

    def test_all_24_schedules_actual_repository_calls_rows_faults_and_safe_codes(self):
        self.assertEqual(len(SCHEDULES), 24)
        self.assertEqual(set(self.h.CASE_IDS), set(SCHEDULES))
        self.assertEqual(len(self.h.CASE_IDS), 24)
        for case, selectors in SCHEDULES.items():
            with self.subTest(case=case):
                with RepositoryCalls() as calls:
                    observation, factory = self.run_harness(case)
                append, inspect, lookup = calls.append, calls.inspect, calls.lookup
                self.assertEqual(observation.kind, "detailed")
                self.assertEqual(observation.completion, "complete")
                self.assertIsNone(observation.evidence_code)
                self.assertEqual(observation.cleanup, "closed")
                self.assertEqual(observation.stopped_steps, ())
                self.assertEqual(observation.matrix_id, case[:4].upper())
                self.assertEqual(tuple(s.selector for s in observation.steps), selectors)
                self.assertEqual(append.call_count, sum(s in ("B", "C") for s in selectors))
                self.assertEqual(inspect.call_count, sum(s in ("I10", "I25") for s in selectors))
                self.assertEqual(lookup.call_count, selectors.count("L"))
                for call, selector in zip(append.call_args_list,
                                          (s for s in selectors if s in ("B", "C"))):
                    command = call.args[0]
                    expected = self.scenario.baseline if selector == "B" else self.scenario.correction
                    if case == "tx04-append-old-generation" and selector == "C":
                        self.assertNotEqual(command.expected_store_generation, GENERATION)
                        command = replace(command, expected_store_generation=GENERATION)
                    self.assertEqual(command, expected)
                    self.assertEqual(call.kwargs["selection"],
                                     self.selection if selector == "B" else self.correction_selection)
                for call in lookup.call_args_list:
                    command = call.args[1]  # autospec records the repository instance first
                    if case == "tx04-receipt-old-generation":
                        self.assertNotEqual(command.expected_store_generation, GENERATION)
                        command = replace(command, expected_store_generation=GENERATION)
                    self.assertEqual(command, self.scenario.baseline)
                    self.assertEqual(call.kwargs["selection"], self.selection)
                for call in inspect.call_args_list:
                    checkpoint = call.kwargs["checkpoint"]
                    group = self.baseline if checkpoint == 10 else self.correction
                    self.assertEqual(call.kwargs["effective_at"], "2026-12-01T12:00:00Z")
                    self.assertEqual(call.kwargs["record_uid"], self.scenario.evidence_record_uid)
                    self.assertEqual(call.kwargs["dataset_uid"], group["dataset"]["dataset_uid"])
                    self.assertEqual(call.kwargs["dataset_manifest_hash"],
                                     group["dataset"]["manifest_hash"])
                self.assertEqual(observation.input_hash, input_oracle(self.make_input(case)))
                self.assertEqual(observation.retained_format_hash, raw_sha(self.retained.encoded()))
                self.assert_all_images(observation, factory)
                self.assert_counters(observation, factory)
                self.assert_safe(observation)
                target = next(step for step in observation.steps if step.role == "target")
                suffix = case.rsplit("-", 1)[-1]
                code = None
                if case.startswith("tx03-") and suffix != "control":
                    code = {"audit": "audit-unavailable", "projection": "storage-unavailable",
                            "receipt": "storage-unavailable", "closure": "integrity-mismatch"}[suffix]
                elif case.startswith("tx04-"):
                    code = "store-generation-conflict"
                elif case.startswith("tx05-") or case == "tx10-append-postcommit-fence":
                    code = "commit-outcome-unknown"
                elif case.startswith("tx10-"):
                    code = "authority-unavailable"
                self.assertEqual(target.operation_code, code)
                self.assertEqual(target.outcome, "raised" if code else "returned")
                if code:
                    self.assertIsNone(target.result)
                    self.assertEqual(target.fault_status, "fired")
                    notices = [event for event in target.events
                               if event.kind in ("armed", "reached", "fired", "disarmed")]
                    self.assertEqual([event.kind for event in notices],
                                     ["armed", "reached", "fired", "disarmed"])
                    self.assertTrue(any("fault" in b.labels for b in target.boundaries))
                    fault_image = next(b.image.value for b in target.boundaries
                                       if "fault" in b.labels)
                    if case.startswith("tx03-"):
                        self.assertEqual(fault_image.committed, target.pre.value.committed)
                        self.assertEqual(len(fault_image.active), 1)
                        staged = fault_image.active[0].state
                        staged_counts = {row.table: row.count for row in staged.tables}
                        pre_counts = {row.table: row.count
                                      for row in target.pre.value.committed.tables}
                        self.assertEqual(staged.control.checkpoint,
                                         10 if "baseline" in case else 25)
                        if suffix == "audit":
                            self.assertEqual(staged_counts["RecordRevision"],
                                             pre_counts["RecordRevision"])
                        else:
                            self.assertGreater(staged_counts["RecordRevision"],
                                               pre_counts["RecordRevision"])
                        if suffix == "closure":
                            self.assertEqual(staged_counts["DatasetMember"],
                                             pre_counts["DatasetMember"] + 5)
                        self.assertEqual(target.post.value.active, ())
                else:
                    self.assertEqual(target.fault_status, "none")
                uncertain = code == "commit-outcome-unknown"
                self.assertEqual(target.counters.commit.attempts, int(uncertain or code is None))
                self.assertEqual(target.counters.commit.returns, target.counters.commit.attempts)
                if code and not uncertain:
                    self.assertEqual(target.pre.value.committed, target.post.value.committed)
                published = uncertain and case not in (
                    "tx05-unknown-not-published", "tx05-missing-then-unavailable")
                if uncertain:
                    post = target.post.value.committed
                    self.assertEqual(post.control.checkpoint, 10 if published else 0)
                    self.assertEqual(post.receipt_count, int(published))
                    self.assertEqual(factory.fence.aborts, [])
                    self.assertTrue(factory.fence.unresolved or case == "tx10-append-postcommit-fence")
                    commit_image = next(b.image.value for b in target.boundaries
                                        if "commit" in b.labels)
                    self.assertEqual(commit_image.committed.control.checkpoint,
                                     10 if published else 0)
                    self.assertEqual(commit_image.active[0].state.control.checkpoint, 10)
                if case.startswith("tx04-"):
                    self.assertEqual(sum(x.tally.attempts for x in target.counters.sql), 1)
                    self.assertEqual(sum(x.tally.attempts for x in target.counters.ports), 0)
                if case.startswith("tx10-"):
                    phase = case.split("-")[2]
                    checks = sum(x.tally.attempts for x in target.counters.ports
                                 if x.method == "check")
                    self.assertEqual(checks, {"first": 1, "precommit": 2,
                                              "postcommit": 3, "final": 2}[phase])
                    self.assertEqual(sum(x.tally.attempts for x in target.counters.ports
                                         if x.method == "prepare"),
                                     int(phase == "postcommit"))
                for step in observation.steps:
                    if step.operation == "inspect" and step.outcome == "returned":
                        self.assertEqual(step.result.quantity, 2 if step.selector == "I10" else 3)
                    if step.selector == "L" and case.startswith("tx05-"):
                        self.assertEqual(step.counters.authority_source, "receipt")
                        self.assertEqual(step.counters.commit.attempts, 0)
                if case == "tx05-unknown-published":
                    receipt = observation.steps[-1].result
                    actual = factory.client.tables["MutationReceipt"][0]["receipt_bytes"]
                    self.assertEqual((receipt.kind, receipt.presence, receipt.length, receipt.sha256),
                                     ("receipt", "present", len(actual), raw_sha(actual)))
                    self.assertTrue(factory.fence.unresolved)
                    self.assertEqual(factory.receipt_fence.intents, [])
                if case == "tx05-missing-then-unavailable":
                    self.assertEqual(observation.steps[1].result.presence, "missing")
                    self.assertEqual(observation.steps[2].operation_code, "storage-unavailable")
                    self.assertEqual(observation.steps[2].fault_status, "fired")

    def test_control_counts_heads_old_bytes_audit_receipt_and_checkpoint_oracles(self):
        observation, factory = self.run_harness("tx03-correction-control")
        first, second = observation.steps[:2]
        for index, step in enumerate((first, second), 1):
            state = step.post.value.committed
            counts = {row.table: row.count for row in state.tables}
            self.assertEqual(counts["ManagedRecord"], 6)
            self.assertEqual(counts["RecordRevision"], 6 * index)
            for table in ("GroupHistory", "Dataset", "SourceSnapshot", "MutationReceipt", "ChangeSet"):
                self.assertEqual(counts[table], index)
            self.assertEqual(state.control.checkpoint, 10 if index == 1 else 25)
            for head in state.heads:
                self.assertEqual(head.revision,
                                 index if head.table in ("ManagedRecord", "ExecutionBinding") else 1)
            self.assertEqual(len(step.boundaries), 1)
            self.assertEqual(step.boundaries[0].labels, ("commit",))
        rows = factory.client.tables
        for table in ("RecordRevision", "RecordSegment", "GroupHistory", "SourceSnapshot"):
            old = factory.client.published[0][table]
            self.assertTrue(all(row in rows[table] for row in old), table)
        previous = None
        for group, command, selection, audit_row, receipt_row in zip(
                (self.baseline, self.correction),
                (self.scenario.baseline, self.scenario.correction),
                (self.selection, self.correction_selection),
                rows["ChangeSet"], rows["MutationReceipt"]):
            audit = audit_oracle(group, command, selection, previous)
            self.assertEqual(audit_row["envelope"], canonical(audit))
            self.assertEqual(receipt_row["receipt_bytes"],
                             canonical(receipt_oracle(group, command, selection, audit)))
            previous = sha(audit)
        self.assertEqual(rows["StoreState"][0]["last_audit_hash"], previous)

    def test_disabled_invalid_inputs_never_call_factory(self):
        control = Control()
        factory = Factory(self.h, self, control)
        for value, code in (
                (replace(self.make_input(), synthetic_only=False), "harness-disabled"),
                (replace(self.make_input(), synthetic_only=1), "harness-disabled"),
                (replace(self.make_input(), case_id=SECRET), "harness-input-invalid"),
                (replace(self.make_input(), baseline_selection=self.correction_selection),
                 "harness-input-invalid"),
                (replace(self.make_input(), scenario=replace(
                    self.scenario, effective_at="2026-12-02T12:00:00Z")), "harness-input-invalid")):
            with self.subTest(code=code):
                with self.assertRaises(OperationalError) as caught:
                    self.h.run_case(value, factory=factory, control=control)
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn(SECRET, repr(caught.exception))
        self.assertEqual(factory.calls, 0)

    def test_input_fingerprint_actual_metadata_canonical_tuple_list_and_retained_bytes(self):
        for scenario, retained in (
                (self.scenario, self.retained),
                (replace(self.scenario, baseline=replace(
                    self.scenario.baseline, actor_ref="synthetic-alternate-author")), self.retained),
                (replace(self.scenario, baseline_stamp=replace(
                    self.scenario.baseline_stamp, recorded_at="2026-12-13T15:00:01Z")), self.retained),
                (self.scenario, replace(self.retained, reader_hash="3" * 64))):
            value = replace(self.make_input(), scenario=scenario, retained_format=retained)
            result, _ = self.run_harness(value=value)
            self.assertEqual(result.input_hash, input_oracle(value))
            self.assertEqual(result.retained_format_hash, raw_sha(retained.encoded()))
            self.assertEqual(result.completion, "complete")

    def test_fresh_factory_state_detached_bundle_and_deeply_immutable_output(self):
        one, first = self.run_harness()
        two, second = self.run_harness()
        self.assertIsNot(first.client.model_identity, second.client.model_identity)
        self.assertIs(first.dependencies.client, first.client)
        self.assertIs(first.dependencies.fence, first.fence)
        self.assertIs(first.dependencies.clock, first.clock)
        self.assertEqual(plain(one), plain(two))
        encoded = canonical(plain(one))
        first.client.tables.clear()
        for session in first.client.sessions:
            session.tables.clear()
        self.assertEqual(canonical(plain(one)), encoded)

        def immutable(value):
            if is_dataclass(value):
                self.assertTrue(value.__dataclass_params__.frozen)
                for field in fields(value):
                    immutable(getattr(value, field.name))
                with self.assertRaises((FrozenInstanceError, AttributeError, TypeError)):
                    setattr(value, fields(value)[0].name, None)
            elif type(value) is tuple:
                for child in value:
                    immutable(child)
            else:
                self.assertTrue(value is None or type(value) in (str, int, bool))
        immutable(one)

    def test_noop_or_wrong_call_fault_witness_never_counts_as_coverage(self):
        for mode in ("noop", "wrong_notice"):
            def configure(case):
                setattr(case.faults, mode, True)
                return case
            observation, factory = self.run_harness("tx03-baseline-audit", configure)
            step = observation.steps[0]
            self.assertIn(step.fault_status, ("unreached", "invalid"))
            self.assertNotEqual(step.fault_status, "fired")
            if mode == "noop":
                self.assertEqual(step.outcome, "returned")
                self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
            self.assert_safe(observation)

    def test_false_identity_prepopulated_business_state_and_missing_receipt_authority_refused(self):
        def identity(case):
            case.observer.model_identity = object()
            return case

        def prepopulated(case):
            case.dependencies.client.tables["ManagedRecord"] = [{
                "record_uid": self.scenario.evidence_record_uid, "source_uid": GENERATION,
                "record_kind": "evidence", "definition_uid": None, "evidence_kind": "direct-dependency",
                "key_hash": "1" * 64, "identity_bytes": b"{}", "head_revision": 1,
            }]
            return case

        for configure, case_id in ((identity, "tx03-baseline-control"),
                                    (prepopulated, "tx03-baseline-control"),
                                    (lambda case: replace(case, receipt_authority=None),
                                     "tx05-unknown-published")):
            result, factory = self.run_harness(case_id, configure)
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(result.evidence_code, "harness-model-invalid")
            self.assertEqual(factory.client.sessions, [])
            self.assert_safe(result)

    def test_capture_failure_latches_without_replacing_actual_success_or_commit_boundary(self):
        for capture in (2, 3):
            def configure(case):
                case.observer.fail_at = capture
                return case
            result, factory = self.run_harness(configure=configure)
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(result.evidence_code, "harness-observation-unavailable")
            self.assertEqual(len(result.steps), 1)
            step = result.steps[0]
            self.assertEqual(step.outcome, "returned")
            self.assertIsNone(step.operation_code)
            self.assertEqual(step.counters.commit.attempts, 1)
            self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
            unavailable = ([boundary.image for boundary in step.boundaries] + [step.post])
            self.assertTrue(any(image.availability == "unavailable" for image in unavailable))
            self.assertEqual(factory.disposals, 1)
            self.assertTrue(factory.client.sessions[0].closed)
            self.assert_safe(result)

    def test_receipt_authority_requires_exact_generation_strict_marker_and_both_ports(self):
        for changes in ({"generation": "00000000-0000-4000-8000-000000000099"},
                        {"synthetic_reconciled": False}, {"synthetic_reconciled": 1},
                        {"admission": None}, {"fence": None}):
            def configure(case):
                return replace(case, receipt_authority=replace(case.receipt_authority, **changes))
            result, factory = self.run_harness("tx05-unknown-published", configure)
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(result.evidence_code, "harness-model-invalid")
            self.assertEqual(factory.client.sessions, [])
            self.assertEqual(factory.disposals, 1)
            self.assert_safe(result)

    def test_cleanup_secret_errors_are_separate_from_published_unknown_outcome(self):
        for failure in ("disarm_error", "unbind_error", "dispose_error", "close_error"):
            def configure(case):
                if failure == "dispose_error":
                    self.last_factory.dispose_error = True
                elif failure == "close_error":
                    case.dependencies.client.close_error = True
                else:
                    setattr(case.faults, failure, True)
                return case
            result, factory = self.run_harness("tx05-acknowledgement-lost", configure)
            self.assertEqual(result.cleanup, "uncertain")
            self.assertEqual(result.evidence_code, "harness-cleanup-uncertain")
            self.assertEqual(result.steps[0].operation_code, "commit-outcome-unknown")
            self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
            self.assertEqual(len(factory.client.tables["MutationReceipt"]), 1)
            self.assertEqual(factory.fence.aborts, [])
            self.assertEqual(factory.disposals, 1)
            if failure == "close_error":
                self.assertEqual(result.cleanup_detail.extra_close, "raised")
                self.assertEqual(sum(event == ("close", None, "attempt")
                                     for event in factory.client.actual), 2)
                self.assertNotEqual(result.cleanup_detail.sessions_open_after, 0)
            else:
                self.assertTrue(all(session.closed for session in factory.client.sessions))
            self.assert_safe(result)

    def test_cancellation_precommit_discards_staging_postcommit_preserves_published_state(self):
        for after in ("clock", "commit"):
            control = Control()

            def configure(case):
                if after == "commit":
                    case.dependencies.client.cancel_after_commit = True
                else:
                    def callback(site):
                        if site.method == "clock":
                            control.value = True
                    case.faults.on_before = callback
                return case
            result, factory = self.run_harness(configure=configure, control=control)
            self.assertEqual(result.completion, "cancelled")
            self.assertEqual(result.evidence_code, "harness-cancelled")
            self.assertEqual(len(result.steps), 1)
            self.assertEqual(factory.client.tables["StoreState"][0]["last_change"],
                             10 if after == "commit" else 0)
            self.assertEqual(result.steps[0].counters.commit.attempts, int(after == "commit"))
            if after == "commit":
                self.assertEqual(result.steps[0].operation_code, "commit-outcome-unknown")
            self.assertTrue(all(session.closed for session in factory.client.sessions))
            self.assertEqual(factory.disposals, 1)
            self.assert_safe(result)

    def test_cancel_after_final_postcommit_admission_raises_unknown_and_retains_commit(self):
        control = Control()
        reached = []

        def configure(case):
            original_after = case.faults.after_call

            def after(site, disposition):
                original_after(site, disposition)
                if (site.method == "admit" and site.phase == "postcommit"
                        and site.occurrence == 4):
                    client = case.dependencies.client
                    reached.append((site, disposition, len(client.actual),
                                    client.sessions[0].closed, deepcopy(client.tables)))
                    control.value = True

            case.faults.after_call = after
            return case

        with RepositoryCalls() as calls:
            result, factory = self.run_harness(configure=configure, control=control)

        self.assertEqual(len(reached), 1, "cancel only after the actual final admission")
        site, disposition, after_admission, was_closed, committed = reached[0]
        self.assertEqual((site.step_no, site.method, site.phase, site.occurrence),
                         (1, "admit", "postcommit", 4))
        self.assertEqual(disposition, "returned")
        self.assertFalse(was_closed)
        self.assertEqual(committed["StoreState"][0]["last_change"], 10)
        self.assertEqual(len(committed["MutationReceipt"]), 1)
        self.assertEqual(factory.client.tables, committed, "cleanup must retain committed rows")
        self.assertEqual(factory.client.published, [committed])
        self.assertEqual(result.completion, "cancelled")
        self.assertEqual(result.evidence_code, "harness-cancelled")
        self.assertEqual(len(result.steps), 1, "no later inspection step after cancellation")
        self.assertEqual(result.stopped_steps, ())
        step = result.steps[0]
        self.assertEqual(step.outcome, "raised")
        self.assertEqual(step.operation_code, "commit-outcome-unknown")
        self.assertIsNone(step.result)
        self.assertEqual((step.post.availability, step.post.code),
                         ("unavailable", "harness-cancelled"))
        admission = next(port.tally for port in step.counters.ports
                         if port.method == "admit" and port.phase == "postcommit")
        for tally, expected in ((admission, 1), (step.counters.commit, 1),
                                (step.counters.rollback, 0), (step.counters.close, 1)):
            self.assertEqual((tally.attempts, tally.returns, tally.raises),
                             (expected, expected, 0))
        self.assertEqual(factory.client.actual[after_admission:], [("close", None, "attempt")])
        self.assertEqual(len(factory.client.sessions), 1)
        self.assertTrue(factory.client.sessions[0].closed)
        self.assertEqual((step.counters.sessions_opened, step.counters.sessions_open_after), (1, 0))
        self.assertEqual(len(factory.faults.bindings), 1)
        calls.append.assert_called_once()
        calls.inspect.assert_not_called()
        calls.lookup.assert_not_called()
        self.assertEqual(factory.fence.aborts, [])
        self.assertEqual(result.cleanup, "closed")
        self.assertEqual((factory.disposals, factory.faults.unbinds), (1, 1))
        self.assert_safe(result)

    def test_invalid_control_after_final_postcommit_admission_raises_unknown_and_retains_commit(self):
        for mode in ("control-error", "control-type"):
            with self.subTest(mode=mode):
                control = Control()
                reached, polls = [], []

                def invalid_control():
                    polls.append(mode)
                    if mode == "control-error":
                        raise RuntimeError(SECRET)
                    return 1

                def configure(case):
                    original_after = case.faults.after_call

                    def after(site, disposition):
                        original_after(site, disposition)
                        if (site.method == "admit" and site.phase == "postcommit"
                                and site.occurrence == 4):
                            client = case.dependencies.client
                            reached.append((site, disposition, len(client.actual),
                                            client.sessions[0].closed,
                                            deepcopy(client.tables)))
                            control.callback = invalid_control

                    case.faults.after_call = after
                    return case

                with RepositoryCalls() as calls:
                    result, factory = self.run_harness(configure=configure, control=control)

                self.assertEqual(len(reached), 1)
                self.assertEqual(polls, [mode], "poll must latch invalid control after the hook")
                site, disposition, after_admission, was_closed, committed = reached[0]
                self.assertEqual((site.step_no, site.method, site.phase, site.occurrence),
                                 (1, "admit", "postcommit", 4))
                self.assertEqual(disposition, "returned")
                self.assertFalse(was_closed)
                self.assertEqual(factory.client.actual.count(("commit", None, "attempt")), 1)
                self.assertEqual(factory.client.actual.count(("commit", None, "return")), 1)
                self.assertEqual(committed["StoreState"][0]["last_change"], 10)
                audit = audit_oracle(self.baseline, self.scenario.baseline, self.selection, None)
                self.assertEqual(committed["MutationReceipt"][0]["receipt_bytes"],
                                 canonical(receipt_oracle(
                                     self.baseline, self.scenario.baseline, self.selection, audit)))
                self.assertEqual(factory.client.published, [committed])
                self.assertEqual(factory.client.tables, committed)
                self.assertEqual(result.completion, "stopped")
                self.assertEqual(result.evidence_code, "harness-fault-invalid")
                self.assertEqual(len(result.steps), 1)
                self.assertEqual(result.stopped_steps, ())
                step = result.steps[0]
                self.assertEqual(step.outcome, "raised",
                                 "invalid control must stop inside repository normalization")
                self.assertEqual(step.operation_code, "commit-outcome-unknown")
                self.assertIsNone(step.result)
                # Invalid control stops the operation, not a successful snapshot.
                # This raised outcome has no returned success result to withhold.
                self.assert_image(step.post, factory.observer.captures[-1])
                self.assertEqual(plain(step.post.value.committed), state_oracle(committed))
                self.assertEqual(step.post.value.active, ())
                admission = next(port.tally for port in step.counters.ports
                                 if port.method == "admit" and port.phase == "postcommit")
                for tally, expected in ((admission, 1), (step.counters.commit, 1),
                                        (step.counters.rollback, 0), (step.counters.close, 1)):
                    self.assertEqual((tally.attempts, tally.returns, tally.raises),
                                     (expected, expected, 0))
                self.assertEqual(factory.client.actual[after_admission:],
                                 [("close", None, "attempt")])
                calls.append.assert_called_once()
                calls.inspect.assert_not_called()
                calls.lookup.assert_not_called()
                self.assertEqual(len(factory.client.sessions), 1)
                self.assertTrue(factory.client.sessions[0].closed)
                self.assertEqual((step.counters.sessions_opened,
                                  step.counters.sessions_open_after), (1, 0))
                self.assertEqual(len(factory.faults.bindings), 1)
                self.assertEqual((factory.faults.disarms, factory.faults.unbinds,
                                  factory.disposals), (0, 1, 1))
                self.assertIsNone(factory.faults.context)
                self.assertIsNone(factory.faults.witness)
                self.assertEqual(factory.fence.aborts, [])
                self.assertEqual(result.cleanup, "closed")
                self.assertEqual((result.cleanup_detail.disarm, result.cleanup_detail.unbind,
                                  result.cleanup_detail.dispose, result.cleanup_detail.extra_close,
                                  result.cleanup_detail.sessions_open_after),
                                 ("not-needed", "returned", "returned", "not-needed", 0))
                self.assert_safe(result)

    def test_predelegate_fault_capture_cancel_or_capacity_suppresses_pending_insert(self):
        for mode in ("cancel", "capacity"):
            control = Control()
            def configure(case):
                if mode == "cancel":
                    def after_capture(number):
                        if number == 2:  # predelegate ChangeSet fired boundary
                            control.value = True
                    case.observer.after_capture = after_capture
                else:
                    def transform(number, snapshot):
                        if number != 2:
                            return snapshot
                        tables = list(snapshot.committed)
                        index = next(i for i, table in enumerate(tables)
                                     if table.table == "FormatRegistry")
                        tables[index] = replace(tables[index], rows=tables[index].rows * 2049)
                        return replace(snapshot, committed=tuple(tables))
                    case.observer.transform = transform
                return case
            result, factory = self.run_harness("tx03-baseline-audit", configure, control)
            with self.subTest(mode=mode):
                self.assertEqual(result.completion, "cancelled" if mode == "cancel" else "stopped")
                self.assertEqual(result.evidence_code,
                                 "harness-cancelled" if mode == "cancel" else "harness-capacity")
                self.assertFalse(any(
                    method == "execute" and table == "ChangeSet" and edge == "attempt"
                    for method, table, edge in factory.client.actual),
                    "the selected INSERT must not delegate after its boundary latches stop")
                step = result.steps[0]
                self.assertEqual(step.commit.attempts if result.kind == "capacity"
                                 else step.counters.commit.attempts, 0)
                self.assertEqual(step.rollback.attempts if result.kind == "capacity"
                                 else step.counters.rollback.attempts, 1)
                self.assertEqual(step.close.attempts if result.kind == "capacity"
                                 else step.counters.close.attempts, 1)
                if result.kind == "detailed":
                    insert = next(entry for entry in step.counters.sql
                                  if entry.verb == "insert" and entry.table == "ChangeSet")
                    self.assertEqual(insert.tally.attempts, 0)
                    self.assertGreaterEqual(step.counters.suppressed_calls, 1)
                self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 0)
                self.assertTrue(factory.client.sessions[0].closed)
                self.assertEqual(factory.disposals, 1)
                self.assertEqual(factory.faults.disarms, 1)
                self.assertEqual(factory.faults.unbinds, 1)
                self.assert_safe(result)

    def test_bad_control_and_hook_errors_suppress_noncleanup_but_not_cleanup(self):
        for mode in ("hook", "control-type", "control-error"):
            control = Control()
            def configure(case):
                if mode == "hook":
                    case.faults.hook_error = True
                elif mode == "control-type":
                    control.callback = lambda: 1
                else:
                    def broken():
                        raise RuntimeError(SECRET)
                    control.callback = broken
                return case
            result, factory = self.run_harness(configure=configure, control=control)
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(result.evidence_code, "harness-fault-invalid")
            self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 0)
            self.assertEqual(factory.disposals, 1)
            self.assertTrue(all(session.closed for session in factory.client.sessions))
            self.assert_safe(result)

    def test_late_hook_and_control_failures_after_staging_forward_real_cleanup_only(self):
        for mode in ("hook", "control-type", "control-error"):
            control = Control()
            reached = []

            def configure(case):
                def before(site):
                    if site.method != "execute" or site.table != "MutationReceipt":
                        return
                    client = case.dependencies.client
                    self.assertEqual(len(client.sessions), 1)
                    session = client.sessions[0]
                    self.assertFalse(session.closed)
                    self.assertEqual(len(session.tables["RecordRevision"]), 6)
                    self.assertEqual(len(session.tables["GroupHistory"]), 1)
                    self.assertEqual(session.tables["StoreState"][0]["last_change"], 10)
                    reached.append(len(client.actual))
                    if mode == "hook":
                        raise RuntimeError(SECRET)
                    if mode == "control-type":
                        control.callback = lambda: 1
                    else:
                        def broken():
                            raise RuntimeError(SECRET)
                        control.callback = broken
                case.faults.on_before = before
                return case

            result, factory = self.run_harness(configure=configure, control=control)
            with self.subTest(mode=mode):
                self.assertEqual(len(reached), 1, "failure must occur with an open staged session")
                self.assertEqual(result.completion, "stopped")
                self.assertEqual(result.evidence_code, "harness-fault-invalid")
                self.assertEqual(len(result.steps), 1)
                step = result.steps[0]
                self.assertEqual(step.outcome, "raised")
                self.assertEqual(step.operation_code, "storage-unavailable")
                self.assertIsNone(step.result)
                self.assertEqual(len(factory.client.sessions), 1)
                self.assertTrue(factory.client.sessions[0].closed)
                self.assertEqual(step.counters.sessions_opened, 1)
                self.assertEqual(step.counters.sessions_open_after, 0)
                self.assertEqual((step.counters.commit.attempts, step.counters.commit.returns,
                                  step.counters.commit.raises), (0, 0, 0))
                for tally in (step.counters.rollback, step.counters.close):
                    self.assertEqual((tally.attempts, tally.returns, tally.raises), (1, 1, 0))
                self.assertEqual(factory.client.actual[reached[0]:], [
                    ("rollback", None, "attempt"), ("close", None, "attempt"),
                ], "no pending INSERT or later business call may forward after failure")
                self.assertEqual(step.pre.value.committed, step.post.value.committed)
                self.assertEqual(step.post.value.active, ())
                self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 0)
                self.assertNotIn("MutationReceipt", factory.client.tables)
                self.assertEqual((factory.faults.disarms, factory.faults.unbinds,
                                  factory.disposals), (0, 1, 1))
                self.assertEqual(result.cleanup, "closed")
                self.assertEqual((result.cleanup_detail.disarm, result.cleanup_detail.unbind,
                                  result.cleanup_detail.dispose, result.cleanup_detail.extra_close,
                                  result.cleanup_detail.sessions_open_after),
                                 ("not-needed", "returned", "returned", "not-needed", 0))
                self.assert_safe(result)

    def test_after_call_failure_after_commit_preserves_disposition_publication_and_cleanup(self):
        for case_id, expected_rollback in (("tx03-baseline-control", 0),
                                            ("tx05-unknown-published", 1)):
            reached = []

            def configure(case):
                original_after = case.faults.after_call
                def after(site, disposition):
                    original_after(site, disposition)
                    if site.method == "commit":
                        client = case.dependencies.client
                        self.assertEqual(disposition, "returned")
                        self.assertEqual(len(client.sessions), 1)
                        self.assertFalse(client.sessions[0].closed)
                        self.assertEqual(client.tables["StoreState"][0]["last_change"], 10)
                        self.assertEqual(len(client.tables["MutationReceipt"]), 1)
                        reached.append((len(client.actual), client.commit_outcome))
                        raise RuntimeError(SECRET)
                case.faults.after_call = after
                return case

            result, factory = self.run_harness(case_id, configure)
            with self.subTest(case=case_id):
                self.assertEqual(len(reached), 1)
                self.assertIs(reached[0][1], None if expected_rollback else True)
                self.assertEqual(result.completion, "stopped")
                self.assertEqual(result.evidence_code, "harness-fault-invalid")
                self.assertEqual(len(result.steps), 1, "no inspection/receipt step after hook failure")
                step = result.steps[0]
                self.assertEqual(step.outcome, "raised")
                self.assertEqual(step.operation_code, "commit-outcome-unknown")
                self.assertIsNone(step.result)
                self.assertEqual((step.counters.commit.attempts, step.counters.commit.returns,
                                  step.counters.commit.raises), (1, 1, 0))
                self.assertEqual((step.counters.rollback.attempts, step.counters.rollback.returns,
                                  step.counters.rollback.raises),
                                 (expected_rollback, expected_rollback, 0))
                self.assertEqual((step.counters.close.attempts, step.counters.close.returns,
                                  step.counters.close.raises), (1, 1, 0))
                self.assertEqual(factory.client.actual[reached[0][0]:],
                                 [("rollback", None, "attempt")] * expected_rollback
                                 + [("close", None, "attempt")])
                self.assertEqual(len(factory.client.sessions), 1)
                self.assertTrue(factory.client.sessions[0].closed)
                self.assertEqual((step.counters.sessions_opened,
                                  step.counters.sessions_open_after), (1, 0))
                self.assertEqual(state_oracle(factory.client.tables),
                                 state_oracle(factory.client.published[0]))
                self.assertEqual(step.post.value.committed.control.checkpoint, 10)
                self.assertEqual(step.post.value.committed.receipt_count, 1)
                self.assertTrue(factory.fence.unresolved)
                self.assertEqual(factory.fence.acks, [])
                self.assertEqual(factory.fence.aborts, [])
                self.assertEqual((factory.faults.disarms, factory.faults.unbinds,
                                  factory.disposals), (int(bool(expected_rollback)), 1, 1))
                self.assertEqual(result.cleanup, "closed")
                self.assertEqual((result.cleanup_detail.disarm, result.cleanup_detail.unbind,
                                  result.cleanup_detail.dispose, result.cleanup_detail.extra_close,
                                  result.cleanup_detail.sessions_open_after),
                                 ("returned" if expected_rollback else "not-needed",
                                  "returned", "returned", "not-needed", 0))
                self.assert_safe(result)

    def test_actual_extra_row_keys_refused_by_adapter_and_independent_oracle(self):
        for timing in ("pre", "staged", "published"):
            reached = []

            def configure(case):
                client = case.dependencies.client
                if timing == "pre":
                    client.tables["StoreState"][0][SECRET] = SECRET
                    reached.append(True)
                elif timing == "staged":
                    def before(site):
                        if site.method == "execute" and site.table == "MutationReceipt":
                            client.sessions[0].tables["StoreState"][0][SECRET] = SECRET
                            reached.append(True)
                    case.faults.on_before = before
                else:
                    original_after = case.faults.after_call
                    def after(site, disposition):
                        original_after(site, disposition)
                        if site.method == "commit":
                            client.tables["MutationReceipt"][0][SECRET] = SECRET
                            reached.append(True)
                    case.faults.after_call = after
                return case

            result, factory = self.run_harness(configure=configure)
            with self.subTest(timing=timing):
                self.assertEqual(reached, [True])
                with self.assertRaisesRegex(AssertionError, "^oracle received an inexact modeled row$"):
                    state_oracle(factory.client.tables)
                with self.assertRaisesRegex(ValueError, "^invalid modeled row shape$"):
                    factory.observer.image(factory.client.tables)
                self.assertEqual(result.completion, "stopped")
                self.assertEqual(result.evidence_code, "harness-observation-unavailable")
                self.assertEqual(len(result.steps), 1)
                step = result.steps[0]
                if timing == "pre":
                    self.assertEqual(step.outcome, "not-started")
                    self.assertEqual(step.pre.availability, "unavailable")
                    self.assertEqual(factory.client.sessions, [])
                else:
                    self.assertEqual(step.outcome, "returned")
                    self.assertIsNone(step.operation_code)
                    self.assertIsNone(step.result)
                    self.assertEqual(step.post.availability, "unavailable")
                    self.assertTrue(all(boundary.image.availability == "unavailable"
                                        for boundary in step.boundaries))
                    self.assertEqual(len(factory.client.sessions), 1)
                    self.assertTrue(factory.client.sessions[0].closed)
                    self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
                self.assertEqual(factory.disposals, 1)
                self.assert_safe(result)

    def test_snapshot_schema_types_arity_missing_duplicates_and_unknown_tables_fail_closed(self):
        def changed(snapshot, mode):
            images = list(snapshot.committed)
            row = images[0]
            if mode == "missing":
                images.pop()
            elif mode == "duplicate":
                images.append(images[0])
            elif mode == "unknown":
                images[0] = replace(row, table=SECRET)
            elif mode == "columns":
                images[0] = replace(row, columns=row.columns + ("extra",))
            else:
                index = next(i for i, table in enumerate(images) if table.table == "StoreState")
                table = images[index]
                values = list(table.rows[0])
                if mode == "float":
                    values[2] = 0.0
                elif mode == "bool":
                    values[2] = False
                elif mode == "arity":
                    values.append(None)
                elif mode == "mutable":
                    values[2] = []
                elif mode == "unsafe-int":
                    values[2] = 9007199254740992
                images[index] = replace(table, rows=(tuple(values),))
            return replace(snapshot, committed=tuple(images))

        for mode in ("missing", "duplicate", "unknown", "columns", "float", "bool",
                     "arity", "mutable", "unsafe-int"):
            def configure(case):
                case.observer.transform = lambda number, snapshot: changed(snapshot, mode)
                return case
            result, factory = self.run_harness(configure=configure)
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(result.evidence_code, "harness-model-invalid")
            self.assertEqual(factory.client.sessions, [])
            self.assert_safe(result)

    def test_snapshot_row_and_binary_caps_return_small_explicitly_incomplete_envelope(self):
        for mode in ("rows", "binary", "total-bytes"):
            def configure(case):
                def transform(number, snapshot):
                    images = list(snapshot.committed)
                    index = next(i for i, image in enumerate(images) if image.table == "FormatRegistry")
                    table = images[index]
                    if mode == "rows":
                        images[index] = replace(table, rows=table.rows * 2049)
                    elif mode == "binary":
                        values = list(table.rows[0])
                        values[1] = b"x" * (1048576 + 1)
                        images[index] = replace(table, rows=(tuple(values),))
                    else:
                        values = list(table.rows[0])
                        values[1] = b"x" * 1048576
                        images[index] = replace(table, rows=(tuple(values),) * 33)
                    return replace(snapshot, committed=tuple(images))
                case.observer.transform = transform
                return case
            result, factory = self.run_harness(configure=configure)
            self.assertEqual(result.kind, "capacity")
            self.assertEqual(result.detail_code, "harness-capacity")
            self.assertEqual(result.detail_availability, "unavailable")
            self.assertEqual(result.evidence_code, "harness-capacity")
            self.assertLessEqual(len(canonical(plain(result))), 16384)
            self.assertEqual(factory.client.sessions, [])
            self.assert_safe(result)

    def test_hashes_derive_all_actual_cells_preserve_duplicate_rows_and_strict_scalar_types(self):
        # Mutate after commit (not the result or proposal), so observer must
        # describe corruption faithfully; the next business step is not an oracle.
        mutations = (
            ("ManagedRecord", "identity_bytes", b"changed-identity"),
            ("RecordRevision", "record_bytes", b"changed-record"),
            ("RecordRevision", "content_hash", "f" * 64),
            ("RecordSegment", "segment_bytes", b"changed-segment"),
            ("Dataset", "dataset_bytes", b"changed-dataset"),
            ("SourceSnapshot", "snapshot_bytes", b"changed-snapshot"),
            ("ChangeSet", "envelope", b"changed-audit"),
            ("ChangeSet", "previous_audit_hash", "e" * 64),
            ("MutationReceipt", "receipt_bytes", b"forged-receipt"),
            ("DatasetMember", "revision", True),
            ("DatasetMember", "revision", "1"),
        )
        for table, column, value in mutations:
            def configure(case):
                def after(site, disposition):
                    case.faults.dispositions.append((site, disposition))
                    if site.method == "commit":
                        case.dependencies.client.tables[table][0][column] = value
                case.faults.after_call = after
                return case
            result, factory = self.run_harness(configure=configure)
            with self.subTest(table=table, column=column, type=type(value).__name__):
                self.assert_image(result.steps[0].boundaries[0].image, factory.observer.captures[1])
                self.assert_image(result.steps[0].post, factory.observer.captures[2])
                actual_hash = next(t.hash for t in result.steps[0].post.value.committed.tables
                                   if t.table == table)
                original_hash = next(t["hash"] for t in state_oracle(
                    factory.client.published[0])["tables"] if t["table"] == table)
                self.assertNotEqual(actual_hash, original_hash)
                self.assert_safe(result)

    def test_forged_receipt_after_unknown_is_not_accepted_as_inspection(self):
        def configure(case):
            def after(site, disposition):
                case.faults.dispositions.append((site, disposition))
                if site.method == "commit":
                    case.dependencies.client.tables["MutationReceipt"][0]["receipt_bytes"] = b"{}"
                    case.faults.notice(site, "fired")
            case.faults.after_call = after
            return case
        result, factory = self.run_harness("tx05-unknown-published", configure)
        self.assertEqual(result.steps[0].operation_code, "commit-outcome-unknown")
        self.assertEqual(result.steps[1].operation_code, "integrity-mismatch")
        self.assertIsNone(result.steps[1].result)
        self.assertTrue(factory.fence.unresolved)
        self.assertEqual(factory.fence.aborts, [])
        self.assert_safe(result)

    def test_duplicates_and_row_order_have_exact_not_deduplicated_hashes_and_heads(self):
        def configure(case):
            def after(site, disposition):
                case.faults.dispositions.append((site, disposition))
                if site.method == "commit":
                    rows = case.dependencies.client.tables
                    for table in ("DatasetMember", "ManagedRecord"):
                        rows[table].append(deepcopy(rows[table][0]))
                        rows[table].reverse()
            case.faults.after_call = after
            return case
        result, factory = self.run_harness(configure=configure)
        first = result.steps[0]
        self.assert_image(first.post, factory.observer.captures[2])
        state = first.post.value.committed
        self.assertEqual(next(row.count for row in state.tables if row.table == "ManagedRecord"), 7)
        self.assertEqual(len([head for head in state.heads if head.table == "ManagedRecord"]), 7)
        self.assertEqual(next(row.count for row in state.tables if row.table == "DatasetMember"), 7)
        self.assertEqual(result.steps[1].outcome, "raised")
        self.assertIsNone(result.steps[1].result)
        self.assert_safe(result)

    def test_wrong_actual_heads_and_control_are_not_reconstructed_from_append_result(self):
        for table, column, value in (
                ("ManagedRecord", "head_revision", 8),
                ("ExecutionBinding", "head_revision", 9),
                ("StoreState", "last_change", 11),
                ("StoreState", "last_audit_hash", "a" * 64)):
            def configure(case):
                def after(site, disposition):
                    case.faults.dispositions.append((site, disposition))
                    if site.method == "commit":
                        case.dependencies.client.tables[table][0][column] = value
                case.faults.after_call = after
                return case
            result, factory = self.run_harness(configure=configure)
            self.assert_image(result.steps[0].post, factory.observer.captures[2])
            self.assertEqual(result.steps[0].result.recorded_checkpoint, 10)
            self.assertNotEqual(result.steps[0].post.value.committed.state_hash,
                                state_oracle(factory.client.published[0])["state_hash"])
            self.assert_safe(result)

    def test_unadmitted_head_id_and_bad_control_make_evidence_unavailable_without_leaks(self):
        for table, column, value in (
                ("ManagedRecord", "record_uid", SECRET),
                ("ManagedRecord", "head_revision", True),
                ("StoreState", "store_generation", SECRET),
                ("StoreState", "last_change", False)):
            def configure(case):
                def after(site, disposition):
                    case.faults.dispositions.append((site, disposition))
                    if site.method == "commit":
                        case.dependencies.client.tables[table][0][column] = value
                case.faults.after_call = after
                return case
            result, factory = self.run_harness(configure=configure)
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(result.evidence_code, "harness-model-invalid")
            self.assertEqual(result.steps[0].outcome, "returned")
            self.assertEqual(result.steps[0].post.availability, "unavailable")
            self.assertEqual(len(result.steps), 1)
            self.assertTrue(factory.client.sessions[0].closed)
            self.assert_safe(result)

    def test_return_projection_bad_type_or_id_withheld_without_relabeling_operation(self):
        for changes in ({"request_id": SECRET}, {"recorded_checkpoint": True},
                        {"revisions": ((self.scenario.evidence_record_uid, 1),)}):
            def bad_projection(*args, **kwargs):
                actual = repository.append_group(*args, **kwargs)
                return replace(actual, **changes)
            with patch.object(self.h, "append_group", side_effect=bad_projection):
                result, factory = self.run_harness()
            self.assertEqual(result.steps[0].outcome, "returned")
            self.assertIsNone(result.steps[0].operation_code)
            self.assertIsNone(result.steps[0].result)
            self.assertEqual(result.evidence_code, "harness-observation-unavailable")
            self.assertEqual(result.completion, "stopped")
            self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
            self.assert_safe(result)

    def test_inspection_projects_actual_payload_not_expected_quantity_and_rejects_bad_types(self):
        original = repository.inspect_record
        for quantity in (7, True, "2", None):
            def changed(*args, **kwargs):
                actual = original(*args, **kwargs)
                segment = json.loads(actual.segment)
                segment["payload"]["bom-quantity"] = quantity
                return replace(actual, segment=canonical(segment))
            with patch.object(repository, "inspect_record", changed):
                result, _ = self.run_harness()
            step = result.steps[-1]
            self.assertEqual(step.outcome, "returned")
            self.assertIsNone(step.operation_code)
            if type(quantity) is int:
                self.assertEqual(step.result.quantity, 7)
                self.assertEqual(result.completion, "complete")
            else:
                self.assertIsNone(step.result)
                self.assertEqual(result.evidence_code, "harness-observation-unavailable")
            self.assert_safe(result)

    def test_unknown_secret_operation_code_is_mapped_without_exception_data(self):
        with patch.object(self.h, "append_group", side_effect=OperationalError(SECRET)):
            result, _ = self.run_harness()
        self.assertEqual(result.steps[0].outcome, "raised")
        self.assertEqual(result.steps[0].operation_code, "harness-operation-failed")
        self.assertIsNone(result.steps[0].result)
        self.assert_safe(result)

    def test_mutable_snapshot_container_is_rejected_not_silently_aliased(self):
        def configure(case):
            case.observer.transform = lambda number, snapshot: replace(
                snapshot, committed=list(snapshot.committed))
            return case
        result, factory = self.run_harness(configure=configure)
        self.assertEqual(result.evidence_code, "harness-model-invalid")
        self.assertEqual(factory.client.sessions, [])
        self.assert_safe(result)

    def test_capacity_after_published_unknown_and_cleanup_precedence_keep_terminal_truth(self):
        def configure(case):
            def transform(number, snapshot):
                if number == 1:
                    return snapshot
                images = list(snapshot.committed)
                index = next(i for i, image in enumerate(images) if image.table == "FormatRegistry")
                images[index] = replace(images[index], rows=images[index].rows * 2049)
                return replace(snapshot, committed=tuple(images))
            case.observer.transform = transform
            self.last_factory.dispose_error = True
            return case
        result, factory = self.run_harness("tx05-unknown-published", configure)
        self.assertEqual(result.kind, "capacity")
        self.assertEqual(result.detail_code, "harness-capacity")
        self.assertEqual(result.evidence_code, "harness-cleanup-uncertain")
        self.assertEqual(result.cleanup, "uncertain")
        self.assertEqual(len(result.steps), 1)
        terminal = result.steps[0]
        self.assertEqual(terminal.outcome, "raised")
        self.assertEqual(terminal.operation_code, "commit-outcome-unknown")
        self.assertEqual(terminal.commit.attempts, 1)
        self.assertEqual(terminal.commit.returns, 1)
        self.assertEqual(terminal.evidence, "unavailable")
        self.assertEqual(terminal.result_state, "none")
        self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
        self.assertEqual(len(factory.client.sessions), 1)
        self.assertEqual(factory.fence.aborts, [])
        self.assertLessEqual(len(canonical(plain(result))), 16384)
        self.assert_safe(result)

    def test_serialized_detail_overflow_discards_all_images_events_and_results_not_prefix(self):
        def configure(case):
            def after(site, disposition):
                case.faults.dispositions.append((site, disposition))
                if site.method == "commit":
                    rows = case.dependencies.client.tables["ManagedRecord"]
                    rows.extend(deepcopy(rows[0]) for _ in range(900))
            case.faults.after_call = after
            return case
        result, factory = self.run_harness(configure=configure)
        # Prove this is return-size pressure, not a row/cell snapshot overflow.
        for committed_rows, active_rows in factory.observer.captures:
            row_count = sum(len(rows) for rows in committed_rows.values())
            row_count += sum(len(rows) for _, tables in active_rows for rows in tables.values())
            self.assertLessEqual(row_count, 2048)
        lower_bound = sum(len(canonical(state_oracle(rows)))
                          for rows, _ in factory.observer.captures)
        self.assertGreater(lower_bound, 262144)
        self.assertEqual(result.kind, "capacity")
        self.assertEqual(result.detail_code, "harness-capacity")
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(result.steps[0].outcome, "returned")
        self.assertEqual(result.steps[0].result_state, "withheld")
        self.assertEqual(result.steps[0].commit.attempts, 1)
        self.assertTrue(all(step.evidence == "unavailable" for step in result.steps))
        self.assertLessEqual(len(canonical(plain(result))), 16384)
        self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 10)
        self.assert_safe(result)

    def test_cancel_before_factory_is_default_closed_and_has_no_business_effect(self):
        control = Control()
        control.value = True
        result, factory = self.run_harness(control=control)
        self.assertEqual(factory.calls, 0)
        self.assertEqual(result.completion, "cancelled")
        self.assertEqual(result.evidence_code, "harness-cancelled")
        self.assertEqual(result.steps, ())
        self.assert_safe(result)

    def test_cancel_after_post_capture_withholds_result_but_retains_returned_outcome(self):
        control = Control()
        reached = []

        def configure(case):
            def after(number):
                if number == 3:
                    client = case.dependencies.client
                    reached.append((len(client.actual), client.sessions[0].closed,
                                    deepcopy(client.tables)))
                    control.value = True
            case.observer.after_capture = after
            return case

        with RepositoryCalls() as calls:
            result, factory = self.run_harness(configure=configure, control=control)

        self.assertEqual(len(reached), 1, "cancel only at the first operation's post capture")
        after_capture, was_closed, committed = reached[0]
        self.assertTrue(was_closed, "repository cleanup must precede post capture")
        self.assertEqual(factory.client.actual.count(("commit", None, "attempt")), 1)
        self.assertEqual(factory.client.actual.count(("commit", None, "return")), 1)
        self.assertEqual(committed["StoreState"][0]["last_change"], 10)
        audit = audit_oracle(self.baseline, self.scenario.baseline, self.selection, None)
        self.assertEqual(committed["MutationReceipt"][0]["receipt_bytes"],
                         canonical(receipt_oracle(
                             self.baseline, self.scenario.baseline, self.selection, audit)))
        self.assertEqual(factory.client.published, [committed])
        self.assertEqual(factory.client.tables, committed, "cleanup must retain published rows")
        self.assertEqual(factory.client.actual[after_capture:], [],
                         "no new delegates after post-capture cancellation")
        calls.append.assert_called_once()
        calls.inspect.assert_not_called()
        calls.lookup.assert_not_called()
        self.assertEqual(result.completion, "cancelled")
        self.assertEqual(result.evidence_code, "harness-cancelled")
        self.assertEqual(len(result.steps), 1)
        self.assertEqual(result.stopped_steps, ())
        self.assertEqual(result.steps[0].outcome, "returned")
        self.assertIsNone(result.steps[0].operation_code)
        self.assertIsNone(result.steps[0].result)
        self.assertEqual((result.steps[0].post.availability, result.steps[0].post.code),
                         ("unavailable", "harness-cancelled"))
        step = result.steps[0]
        for tally, expected in ((step.counters.commit, 1), (step.counters.rollback, 0),
                                (step.counters.close, 1)):
            self.assertEqual((tally.attempts, tally.returns, tally.raises),
                             (expected, expected, 0))
        self.assertEqual(len(factory.client.sessions), 1)
        self.assertTrue(factory.client.sessions[0].closed)
        self.assertEqual((step.counters.sessions_opened, step.counters.sessions_open_after), (1, 0))
        self.assertEqual(len(factory.faults.bindings), 1)
        self.assertEqual((factory.faults.disarms, factory.faults.unbinds, factory.disposals),
                         (0, 1, 1))
        self.assertIsNone(factory.faults.context)
        self.assertIsNone(factory.faults.witness)
        self.assertEqual(factory.fence.aborts, [])
        self.assertEqual(result.cleanup, "closed")
        self.assertEqual((result.cleanup_detail.disarm, result.cleanup_detail.unbind,
                          result.cleanup_detail.dispose, result.cleanup_detail.extra_close,
                          result.cleanup_detail.sessions_open_after),
                         ("not-needed", "returned", "returned", "not-needed", 0))
        self.assert_safe(result)

    def test_bind_pre_and_arm_failure_allocate_only_one_terminal_and_cleanup_once(self):
        for mode in ("bind", "pre", "arm"):
            def configure(case):
                def broken(*args):
                    raise RuntimeError(SECRET)
                if mode == "bind":
                    case.faults.bind_step = broken
                elif mode == "pre":
                    case.observer.fail_at = 1
                else:
                    case.faults.arm = broken
                return case
            result, factory = self.run_harness("tx03-baseline-audit", configure)
            self.assertEqual(result.completion, "stopped")
            allocated = result.steps + result.stopped_steps
            self.assertEqual(len(allocated), 1)
            self.assertEqual(allocated[0].outcome, "not-started")
            self.assertIsNone(allocated[0].operation_code)
            self.assertEqual(factory.client.sessions, [])
            self.assertEqual(factory.faults.unbinds, 1)
            self.assertEqual(factory.faults.disarms, int(mode == "arm"))
            self.assertEqual(factory.disposals, 1)
            self.assert_safe(result)

    def test_failed_setup_never_arms_target_or_runs_correction(self):
        def configure(case):
            case.dependencies.client.fail_insert = "ChangeSet"
            return case
        result, factory = self.run_harness("tx03-correction-receipt", configure)
        self.assertEqual(len(result.steps), 1)
        self.assertEqual(result.steps[0].role, "setup")
        self.assertEqual(result.steps[0].operation_code, "audit-unavailable")
        self.assertEqual(factory.faults.arms, [])
        self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 0)
        self.assertEqual(factory.disposals, 1)
        self.assert_safe(result)

    def test_duplicate_and_out_of_hook_notices_are_invalid_not_new_calls(self):
        for mode in ("duplicate", "late"):
            def configure(case):
                original_before = case.faults.before_call
                retained = {}

                def bind(context, witness):
                    Faults.bind_step(case.faults, context, witness)
                    retained["witness"] = witness

                def before(site):
                    original_before(site)
                    retained["site"] = site
                    if case.faults.fired and mode == "duplicate":
                        case.faults.notice(site, "fired")

                def disarm():
                    if mode == "late" and "site" in retained:
                        retained["witness"](self.h.FaultNotice(
                            call_no=retained["site"].call_no, kind="fired"))
                    Faults.disarm(case.faults)
                case.faults.bind_step = bind
                case.faults.before_call = before
                case.faults.disarm = disarm
                return case
            result, _ = self.run_harness("tx03-baseline-audit", configure)
            self.assertEqual(result.evidence_code, "harness-fault-invalid")
            self.assertNotEqual(result.steps[0].fault_status, "fired")
            self.assert_safe(result)

    def test_instrumented_call_capacity_reserves_cleanup_and_does_not_publish(self):
        def configure(case):
            class ManyReads(ModelClock):
                def allocate(clock, session, generation, after):
                    for _ in range(5000):
                        session.fetch(
                            "SELECT store_generation,last_change FROM ontology_i2.StoreState WHERE singleton=1",
                            (), max_rows=1)
                    return super().allocate(session, generation, after)
            return replace(case, dependencies=replace(
                case.dependencies, clock=ManyReads((
                    self.scenario.baseline_stamp, self.scenario.correction_stamp))))
        result, factory = self.run_harness(configure=configure)
        self.assertEqual(result.kind, "capacity")
        self.assertEqual(result.evidence_code, "harness-capacity")
        self.assertEqual(result.steps[0].commit.attempts, 0)
        self.assertEqual(result.steps[0].rollback.attempts, 1)
        self.assertEqual(result.steps[0].close.attempts, 1)
        self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 0)
        self.assertTrue(factory.client.sessions[0].closed)
        self.assertLessEqual(len([entry for entry in factory.client.actual
                                  if entry[2] == "attempt"]), 4096 + 32)
        self.assertEqual(factory.disposals, 1)
        self.assert_safe(result)

    def test_event_capacity_is_not_truncated_into_complete_evidence(self):
        original = repository.SqlGroupTransaction.stage
        def many_checks(transaction, *args):
            for _ in range(600):
                transaction._fence_check(GENERATION)
            return original(transaction, *args)
        with patch.object(repository.SqlGroupTransaction, "stage", many_checks):
            result, factory = self.run_harness()
        self.assertEqual(result.kind, "capacity")
        self.assertEqual(result.evidence_code, "harness-capacity")
        self.assertEqual(result.steps[0].commit.attempts, 0)
        self.assertTrue(factory.client.sessions[0].closed)
        self.assertEqual(factory.disposals, 1)
        self.assert_safe(result)

    def test_unsupported_statement_is_counted_and_never_sent_to_model_interpreter(self):
        original = repository.SqlGroupTransaction._control
        def unsupported(transaction):
            transaction._session().fetch(
                "SELECT secret FROM ontology_i2.NotAnAllowedTable", (), max_rows=1)
            return original(transaction)
        with patch.object(repository.SqlGroupTransaction, "_control", unsupported):
            result, factory = self.run_harness()
        self.assertEqual(result.completion, "stopped")
        self.assertEqual(result.steps[0].counters.unsupported_statements, 1)
        self.assertEqual(result.steps[0].counters.commit.attempts, 0)
        self.assertEqual(factory.client.unsupported, [])
        self.assertEqual(factory.client.tables["StoreState"][0]["last_change"], 0)
        self.assert_safe(result)

    def test_no_live_mode_default_factory_or_network_capability_is_exposed(self):
        with self.assertRaises(TypeError):
            self.h.run_case(self.make_input(), control=Control())
        with self.assertRaises(TypeError):
            self.h.run_case(self.make_input(), factory=Factory(self.h, self, Control()),
                            control=Control(), live=True)
        self.assertFalse(self.h.HarnessInput.__dataclass_fields__["synthetic_only"].default)
        for forbidden in ("connect", "LiveFactory", "default_factory", "main", "app"):
            self.assertFalse(hasattr(self.h, forbidden))

    def test_factory_failure_is_safe_empty_uncertain_evidence(self):
        class BrokenFactory:
            def create(self, value):
                raise RuntimeError(SECRET)
        result = self.h.run_case(self.make_input(), factory=BrokenFactory(), control=Control())
        self.assertEqual(result.steps, ())
        self.assertEqual(result.stopped_steps, ())
        self.assertEqual(result.completion, "stopped")
        self.assertEqual(result.cleanup, "uncertain")
        self.assertEqual(result.evidence_code, "harness-factory-unavailable")
        self.assert_safe(result)

    def test_process_termination_is_not_swallowed_and_disposal_is_attempted(self):
        for error in (KeyboardInterrupt, SystemExit):
            def configure(case):
                def terminate(site):
                    raise error()
                case.faults.on_before = terminate
                return case
            with self.assertRaises(error):
                self.run_harness(configure=configure)
            self.assertEqual(self.last_factory.disposals, 1)

    def test_import_is_inert_no_environment_file_network_sdk_or_runtime_wiring(self):
        # Dependencies are imported before guards: only this module's import is
        # under test. Import machinery itself may read its Python source.
        code = """
import sys, importlib, socket, os, builtins
from unittest.mock import patch
sys.path.insert(0, 'ontology')
import sql_repository, operational_example
def deny(*args, **kwargs):
    raise AssertionError('import side effect')
before = set(sys.modules)
with patch.object(socket, 'socket', deny), patch.object(socket, 'getaddrinfo', deny), \\
     patch.object(os, 'getenv', deny), patch.object(builtins, 'open', deny):
    module = importlib.import_module('sql_validation_harness')
added = set(sys.modules) - before
assert not any(name.split('.')[0] in
    {'pyodbc', 'pymssql', 'azure', 'msal', 'requests', 'httpx'} for name in added)
assert not hasattr(module, 'main')
assert not hasattr(module, 'app')
"""
        completed = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                                   capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout, "")


if __name__ == "__main__":
    unittest.main()
