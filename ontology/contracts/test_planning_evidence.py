"""Offline preparation contracts; every database/output belongs to this test run."""

import asyncio
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from async_planning import plan_question_async
from local_catalog import CatalogAccess
from local_tools import call_tool
from planning_acceptance import corpus_reference, load_corpus
import planning_evidence as preparation
from publication import LocalPublicationStore, resolve_assignment_on_connection
from test_local_planning import PublishedPlanningFixture
from test_mock_planning import envelope


ROOT = Path(__file__).resolve().parents[1]
CASE_IDS = ("known-supplier", "unknown-fixture-supplier", "metadata-without-program-access")


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False,
    ).encode("utf-8")


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


class PlanningEvidenceTests(PublishedPlanningFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        directory = TemporaryDirectory(prefix="planning-preparation-test-")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.output = self.directory / "output"
        self.output.mkdir()
        self.assignment = {
            "use_case_id": self.use_case, "revision": 1,
            "catalog_id": self.catalog_id, "catalog_version": "0.1.0",
        }
        self.config = {
            "schema_version": "1.0.0", "mode": "offline-local-input-preparation",
            "expected_assignment": self.assignment,
            "source_id": "quartermaster-gold", "expected_snapshot": "2026-12-01",
            "actor": {
                "principal_id": "demo-reviewer", "roles": ["reviewer"],
                "catalog_ids": [self.catalog_id], "use_case_ids": [self.use_case],
            },
            "access": {
                "metadata_policy_refs": ["demo-catalog-readers"],
                "source_ids": ["quartermaster-gold"], "program_ids": ["DEMO-PROG-001"],
            },
        }
        for target in (
            "planning_acceptance.evaluate_acceptance",
            "planning_sdk.run_ledger.QualificationRunLedger.__init__",
            "local_planning.plan_question",
        ):
            self.enterContext(patch(target, side_effect=AssertionError("Forbidden execution")))

    def prepare(self, **changes):
        return preparation.prepare_planning_evidence(**({
            "store": self.store.path, "actor": self.actors["reviewer"], "access": self.access,
            "expected_assignment": self.assignment, "source_id": "quartermaster-gold",
            "expected_snapshot": "2026-12-01", "output_dir": self.output,
        } | changes))

    def snapshot(self, path=None):
        with closing(sqlite3.connect(path or self.store.path)) as connection:
            return "\n".join(connection.iterdump())

    def read_bundle(self, receipt, output=None):
        path = (output or self.output) / receipt.local_ref
        encoded = path.read_bytes()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), receipt.sha256)
        self.assertEqual(len(encoded), receipt.byte_count)
        self.assertEqual(encoded, canonical(json.loads(encoded)))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(receipt.local_ref, f"planning-inputs-{receipt.sha256}.json")
        self.assertEqual((receipt.case_count, receipt.projection_count), (3, 6))
        return json.loads(encoded)

    def assert_rejected(self, code, **changes):
        before = self.snapshot()
        with self.assertRaises(preparation.PreparationError) as caught:
            self.prepare(**changes)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_durable_unicode_bundle_matches_six_actual_shared_core_transport_inputs(self):
        document = deepcopy(self.catalog)
        document["catalog_version"] = "0.2.0"
        document["sources"][0]["description"] = "Synthetic café \u2603 \U0001f680"
        document["entity_types"][0]["description"] = "Untrusted text: inspect café locally."
        self.publish(document)
        self.assign("0.2.0", revision=1)
        self.assignment = self.assignment | {"revision": 2, "catalog_version": "0.2.0"}
        resolved = self.store.resolve_assignment(self.actors["reviewer"], self.use_case)
        before, file_before = self.snapshot(), self.store.path.read_bytes()
        with patch("planning_evidence.call_tool", wraps=call_tool) as tools, patch(
            "async_planning.plan_question_async", side_effect=AssertionError("Planner forbidden"),
        ), patch.object(
            LocalPublicationStore, "__init__", side_effect=AssertionError("Constructor forbidden"),
        ):
            receipt = self.prepare()
        bundle = self.read_bundle(receipt)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.store.path.read_bytes(), file_before)
        self.assertEqual(bundle["expected_assignment"], self.assignment)
        self.assertEqual(bundle["release"], {
            "hash_domain": "ontology-published-canonical-document-v1",
            "sha256": fingerprint(resolved["catalog"]),
        })
        without_governance = deepcopy(resolved["catalog"])
        del without_governance["governance"]
        self.assertNotEqual(bundle["release"]["sha256"], fingerprint(without_governance))
        corpus = load_corpus()
        self.assertEqual(bundle["corpus_ref"], corpus_reference(corpus))
        self.assertEqual([case["case_id"] for case in bundle["cases"]], list(CASE_IDS))
        self.assertEqual(bundle["status"], "UNAPPROVED")
        self.assertEqual(bundle["mode"], "offline-local-input-preparation")
        self.assertEqual(bundle["schema_version"], "1.0.0")
        self.assertEqual(bundle["scope"], "offline-local-input-review")
        for key in ("human_acceptance", "external_disclosure", "sdk_profile"):
            self.assertEqual(bundle[key], "pending")
        self.assertEqual((bundle["source_id"], bundle["snapshot"]), ("quartermaster-gold", "2026-12-01"))
        warnings = " ".join(bundle["warnings"]).lower()
        for text in ("unsanitized", "human", "external", "sdk", "no live"):
            self.assertIn(text, warnings)
        self.assertEqual([call.kwargs["name"] for call in tools.call_args_list], [
            "discover_sources", "get_semantic_context",
        ] * 3)
        for index, call in enumerate(tools.call_args_list):
            self.assertIsNone(call.args[2])
            self.assertEqual(call.kwargs["use_case_id"], self.use_case)
            policy = call.args[3]
            self.assertEqual(policy.metadata_policy_refs, self.access.metadata_policy_refs)
            self.assertEqual(policy.source_ids, self.access.source_ids)
            self.assertEqual(policy.program_ids, self.access.program_ids if index < 4 else frozenset())
        self.assertEqual(self.access.program_ids, frozenset({"DEMO-PROG-001"}))

        cases = {case["id"]: case for case in corpus["cases"]}
        for record in bundle["cases"]:
            case = cases[record["case_id"]]
            captured = []

            async def transport(payload, **timeouts):
                captured.append(deepcopy(payload["input"]))
                if len(captured) == 1:
                    return envelope(self.selection)
                proposal = self.proposal | {"supplier_id": case["question"].split()[-1][:-1]}
                return envelope(proposal, stage="plan")

            access = replace(self.access, program_ids=frozenset()) if record["case_id"] == CASE_IDS[2] else self.access
            result = asyncio.run(plan_question_async(
                self.store, self.actors["reviewer"], access, use_case_id=self.use_case,
                question=case["question"], enabled=True, transport=transport, count_tokens=lambda _: 100,
            ))
            self.assertEqual(result["status"], "planned")
            self.assertFalse(result["evidence_executed"])
            self.assertEqual(len(captured), 2)
            for stage, actual in zip(("select_source", "plan"), captured):
                self.assertEqual(record[stage]["projection"], actual)
                self.assertEqual(record[stage]["sha256"], fingerprint(actual))
        encoded = canonical(bundle)
        self.assertIn(b"caf\\u00e9", encoded)
        for excluded in (
            '"binding"', '"metadata_policy_ref"', '"connection_ref"', '"authentication"',
            '"program_ids"', '"rows"', '"model_results"', '"release_document"',
            "qm_gold_exposure_evidence", "demo-reviewer", "DEMO-PROG-001", "AsOfDate",
        ):
            self.assertNotIn(excluded, encoded.decode())
        second_output = self.directory / "second"
        second_output.mkdir()
        second = self.prepare(output_dir=second_output)
        self.assertEqual(second, receipt)
        self.assertEqual((second_output / second.local_ref).read_bytes(), encoded)

    def test_stale_missing_draft_retired_reassigned_and_denied_pins_leave_no_output(self):
        for changes, code in (
            ({"expected_assignment": self.assignment | {"revision": 99}}, "pin-conflict"),
            ({"expected_assignment": self.assignment | {"catalog_version": "9.0.0"}}, "pin-conflict"),
            ({"actor": replace(self.actors["reviewer"], catalog_ids=frozenset())}, "admission-denied"),
            ({"actor": replace(self.actors["reviewer"], use_case_ids=frozenset())}, "admission-denied"),
            ({"access": replace(self.access, metadata_policy_refs=frozenset())}, "admission-denied"),
            ({"access": replace(self.access, source_ids=frozenset())}, "admission-denied"),
            ({"source_id": "other-source"}, "invalid-config"),
            ({"expected_snapshot": "2026-12-02"}, "invalid-config"),
        ):
            with self.subTest(changes=changes):
                self.assert_rejected(code, **changes)
        for state in ("missing", "draft", "retired", "reassigned"):
            with self.subTest(state=state):
                database = self.directory / f"{state}.sqlite"
                shutil.copy2(self.store.path, database)
                store = LocalPublicationStore(database)
                if state == "missing":
                    store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
                elif state == "retired":
                    store.retire(self.actors["publisher"], self.catalog_id, "0.1.0", expected_revision=1)
                elif state == "reassigned":
                    store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
                    store.assign(self.actors["publisher"], self.use_case, self.catalog_id, "0.1.0", expected_revision=2)
                else:
                    # Corrupt/incompatible lifecycle state must never trigger draft fallback.
                    with closing(sqlite3.connect(database)) as connection, connection:
                        connection.execute("UPDATE versions SET state = 'draft', release = NULL")
                before = database.read_bytes()
                self.assert_rejected("pin-conflict", store=database)
                self.assertEqual(database.read_bytes(), before)

    def test_every_tool_rejects_changed_pin_source_snapshot_or_extra_eligible_candidate(self):
        for fault in ("assignment", "extra", "discovery-snapshot", "context-source", "context-snapshot"):
            def faulty(*args, **kwargs):
                response = deepcopy(call_tool(*args, **kwargs))
                if fault == "assignment":
                    response["assignment"]["revision"] += 1
                elif kwargs["name"] == "discover_sources":
                    if fault == "extra":
                        response["sources"].append(deepcopy(response["sources"][0]) | {"source_id": "extra"})
                    elif fault == "discovery-snapshot":
                        response["sources"][0]["snapshot"]["value"] = "2026-12-02"
                elif fault == "context-source":
                    response["context"]["source"]["id"] = "other"
                elif fault == "context-snapshot":
                    response["context"]["source"]["snapshot"]["value"] = "2026-12-02"
                return response

            code = "admission-denied" if fault in ("extra", "discovery-snapshot") else "pin-conflict"
            with self.subTest(fault=fault), patch("planning_evidence.call_tool", side_effect=faulty):
                self.assert_rejected(code)

    def test_final_pin_full_release_and_corpus_rechecks_prevent_publication(self):
        original_fsync = os.fsync
        for drift in ("pin", "governance", "corpus"):
            staged = False

            def fsync(fd):
                nonlocal staged
                original_fsync(fd)
                staged = True

            def resolve(*args):
                result = resolve_assignment_on_connection(*args)
                if staged and drift == "pin":
                    result["assignment_revision"] += 1
                if staged and drift == "governance":
                    result["catalog"]["governance"]["change_summary"] += " changed"
                return result

            def corpus():
                value = load_corpus()
                if staged and drift == "corpus":
                    value["cases"][0]["question"] += " "
                return value

            with self.subTest(drift=drift), patch("planning_evidence.os.fsync", side_effect=fsync), patch(
                "planning_evidence.resolve_assignment_on_connection", side_effect=resolve,
            ), patch("planning_evidence.load_corpus", side_effect=corpus):
                self.assert_rejected("prelink-failure" if drift == "corpus" else "pin-conflict")

    def test_existing_only_store_and_incompatible_schema_are_unchanged(self):
        missing = self.directory / "never-created.sqlite"
        self.assert_rejected("store-unavailable", store=missing)
        self.assertFalse(missing.exists())
        incompatible = self.directory / "incompatible.sqlite"
        with closing(sqlite3.connect(incompatible)) as connection, connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
            connection.execute("INSERT INTO unrelated VALUES ('preserve me')")
        before = incompatible.read_bytes()
        self.assert_rejected("store-unavailable", store=incompatible)
        self.assertEqual(incompatible.read_bytes(), before)
        self.assertEqual(sorted(path.name for path in self.directory.iterdir()), ["incompatible.sqlite", "output"])

    def test_one_rw_reservation_blocks_interleaving_writer_without_any_application_writes(self):
        connect = sqlite3.connect
        statements, connections, writer_results = [], [], []

        def traced(database, *args, **kwargs):
            self.assertTrue(str(database).endswith("?mode=rw"))
            self.assertTrue(kwargs["uri"])
            connection = connect(database, *args, **kwargs)
            connection.set_trace_callback(statements.append)
            connections.append(connection)
            return connection

        def writer():
            with closing(connect(self.store.path, timeout=0.05)) as connection:
                try:
                    connection.execute("BEGIN IMMEDIATE")
                    writer_results.append("interleaved")
                except sqlite3.OperationalError as error:
                    writer_results.append(str(error))

        attempted = False

        def metadata(*args, **kwargs):
            nonlocal attempted
            if not attempted:
                attempted = True
                thread = threading.Thread(target=writer)
                thread.start()
                thread.join(timeout=2)
                self.assertFalse(thread.is_alive())
            return call_tool(*args, **kwargs)

        before = self.snapshot()
        with patch("planning_evidence.sqlite3.connect", side_effect=traced), patch(
            "planning_evidence.call_tool", side_effect=metadata,
        ):
            self.prepare()
        self.assertEqual(writer_results, ["database is locked"])
        self.assertEqual(len(connections), 1)
        self.assertEqual(statements[0], "BEGIN IMMEDIATE")
        self.assertEqual(statements[-1], "ROLLBACK")
        self.assertEqual(sum(sql == "BEGIN IMMEDIATE" for sql in statements), 1)
        self.assertTrue(all(sql.lstrip().upper().startswith(("SELECT ", "BEGIN IMMEDIATE", "ROLLBACK")) for sql in statements))
        self.assertEqual(self.snapshot(), before)
        with closing(connect(self.store.path, timeout=0.05)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.rollback()

    def test_public_connection_resolver_retains_caller_transaction_and_only_reads(self):
        expected = self.store.resolve_assignment(self.actors["reviewer"], self.use_case)
        with closing(sqlite3.connect(self.store.path)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN IMMEDIATE")
            statements = []
            connection.set_trace_callback(statements.append)
            actual = resolve_assignment_on_connection(connection, self.actors["reviewer"], self.use_case)
            self.assertEqual(actual, expected)
            self.assertTrue(connection.in_transaction)
            self.assertTrue(all(sql.startswith("SELECT ") for sql in statements))
            connection.rollback()
            self.assertEqual(connection.execute("SELECT 1").fetchone()[0], 1)

    def test_strict_config_rejects_adversarial_json_types_unknowns_duplicates_and_limits(self):
        path = self.directory / "config.json"
        path.write_bytes(canonical(self.config))
        config = preparation.load_preparation_config(path)
        self.assertEqual(config.expected_assignment, self.assignment)
        self.assertEqual(config.actor, self.actors["reviewer"])
        self.assertEqual(config.access, self.access)
        invalid = []
        for section in (None, "actor", "access", "expected_assignment"):
            value = deepcopy(self.config)
            (value if section is None else value[section])["unknown"] = "PRIVATE-MARKER"
            invalid.append(canonical(value))
        for keys, bad in (
            (("expected_assignment", "revision"), True),
            (("expected_assignment", "revision"), 0),
            (("expected_assignment", "revision"), "1"),
            (("expected_assignment", "catalog_id"), "x" * 129),
            (("actor", "roles"), ["administrator"]),
            (("actor", "roles"), ["reviewer", "reviewer"]),
            (("actor", "principal_id"), ""),
            (("actor", "catalog_ids"), [1]),
            (("access", "source_ids"), "quartermaster-gold"),
            (("access", "program_ids"), [False]),
            (("expected_snapshot",), "2026-12-02"),
            (("mode",), "live"),
            (("schema_version",), "2.0.0"),
        ):
            value = deepcopy(self.config)
            target = value
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = bad
            invalid.append(canonical(value))
        good = canonical(self.config)
        invalid.extend([
            good.replace(b'"revision":1', b'"revision":1,"revision":1'),
            good.replace(b'"schema_version":"1.0.0"', b'"schema_version":"1.0.0","schema_version":"1.0.0"'),
            *(good.replace(b'"revision":1', b'"revision":' + number) for number in (b"NaN", b"Infinity", b"-Infinity")),
            b"[]", b"{}", b"{", b"\xff", b"[" * 1500 + b"]" * 1500,
            b" " * (1024 * 1024 + 1), good + b"{}",
        ])
        for index, encoded in enumerate(invalid):
            with self.subTest(case=index):
                path.write_bytes(encoded)
                with self.assertRaises(preparation.PreparationError) as caught:
                    preparation.load_preparation_config(path)
                self.assertEqual(caught.exception.code, "invalid-config")
                self.assertNotIn("PRIVATE-MARKER", str(caught.exception))
                self.assertNotIn(str(path), str(caught.exception))
        with self.assertRaises(preparation.PreparationError):
            preparation.load_preparation_config(self.directory / "missing-config")

    def test_resolved_destinations_no_clobber_and_partial_writes(self):
        file = self.directory / "not-directory"
        file.write_text("unchanged")
        alias = self.directory / "checkout-alias"
        alias.symlink_to(ROOT, target_is_directory=True)
        for destination in (ROOT, alias, self.directory / "missing-output", file):
            with self.subTest(destination=destination):
                self.assert_rejected("invalid-destination", output_dir=destination)
        self.assertEqual(file.read_text(), "unchanged")
        external_alias = self.directory / "external-alias"
        external_alias.symlink_to(self.output, target_is_directory=True)
        write = os.write

        def partial(fd, data):
            return write(fd, data[:31])

        with patch("planning_evidence.os.write", side_effect=partial):
            receipt = self.prepare(output_dir=external_alias)
        bundle = self.read_bundle(receipt)
        before = (self.output / receipt.local_ref).read_bytes()
        with self.assertRaises(preparation.PreparationError) as caught:
            self.prepare()
        self.assertEqual(caught.exception.code, "prelink-failure")
        self.assertEqual((self.output / receipt.local_ref).read_bytes(), before)
        self.assertEqual(list(self.output.iterdir()), [self.output / receipt.local_ref])
        self.assertEqual(json.loads(before), bundle)

    def test_prelink_failures_clean_staging_and_postlink_failure_keeps_complete_final(self):
        for target, effect in (
            ("os.write", OSError("PRIVATE-MARKER")),
            ("os.write", lambda *_: 0),
            ("os.fsync", OSError("PRIVATE-MARKER")),
            ("os.link", OSError("PRIVATE-MARKER")),
        ):
            with self.subTest(target=target, effect=type(effect).__name__), patch(
                f"planning_evidence.{target}", side_effect=effect,
            ):
                self.assert_rejected("prelink-failure")
        fsync = os.fsync
        calls = []

        def fail_directory(fd):
            calls.append(fd)
            if len(calls) == 2:
                raise OSError("PRIVATE-MARKER")
            return fsync(fd)

        before = self.snapshot()
        with patch("planning_evidence.os.fsync", side_effect=fail_directory):
            with self.assertRaises(preparation.PreparationError) as caught:
                self.prepare()
        self.assertEqual(caught.exception.code, "postlink-durability")
        self.assertNotIn("PRIVATE-MARKER", str(caught.exception))
        files = list(self.output.iterdir())
        self.assertEqual(len(files), 1)
        encoded = files[0].read_bytes()
        self.assertEqual(encoded, canonical(json.loads(encoded)))
        self.assertEqual(files[0].name, f"planning-inputs-{hashlib.sha256(encoded).hexdigest()}.json")
        self.assertEqual(stat.S_IMODE(files[0].stat().st_mode), 0o600)
        self.assertEqual(self.snapshot(), before)
        with self.assertRaises(preparation.PreparationError):
            self.prepare()
        self.assertEqual(files[0].read_bytes(), encoded)

    def cli(self, arguments, *, guarded=False):
        command = [sys.executable, str(ROOT / "prepare_planning_evidence.py")]
        if guarded:
            # A fresh interpreter checks transitive imports as well as runtime calls.
            script = """
import builtins, runpy, socket, subprocess, sys
real_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name.split('.')[0] in {'azure', 'openai', 'httpx', 'requests', 'tiktoken'} or name in {
        'planning_sdk.planning', 'planning_sdk.qualification_run', 'planning_sdk.qualification',
        'adapters.delegated_sql',
    }:
        raise AssertionError('Forbidden dependency: ' + name)
    return real_import(name, *args, **kwargs)
def forbidden(*args, **kwargs):
    raise AssertionError('Forbidden network or process action')
builtins.__import__ = guarded_import
socket.create_connection = forbidden
socket.socket.connect = forbidden
socket.socket.connect_ex = forbidden
socket.getaddrinfo = forbidden
subprocess.Popen = forbidden
sys.path.insert(0, sys.argv[1])
import local_tools, offline_demo, async_planning, planning_acceptance
local_tools.supplier_dependencies = forbidden
offline_demo.FixtureEvidence.read = forbidden
async_planning.plan_question_async = forbidden
planning_acceptance.evaluate_acceptance = forbidden
from planning_sdk.run_ledger import QualificationRunLedger
QualificationRunLedger.__init__ = forbidden
sys.argv = [sys.argv[1] + '/prepare_planning_evidence.py'] + sys.argv[2:]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
            command = [sys.executable, "-c", script, str(ROOT)]
        process = subprocess.Popen(
            command + arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=ROOT.parent, text=True,
        )
        try:
            stdout, stderr = process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        return process.returncode, stdout, stderr

    def test_real_cli_persistent_store_safe_receipt_opt_in_and_conflict(self):
        config_path = self.directory / "PRIVATE-MARKER-config.json"
        config_path.write_bytes(canonical(self.config))
        arguments = [
            "--store", str(self.store.path), "--config", str(config_path),
            "--output-dir", str(self.output),
        ]
        before = self.snapshot()
        code, stdout, stderr = self.cli(arguments)
        self.assertEqual((code, stdout), (2, ""))
        self.assertEqual(json.loads(stderr)["code"], "invalid-config")
        self.assertEqual(list(self.output.iterdir()), [])
        code, stdout, stderr = self.cli(arguments + ["--allow-test-identities"])
        self.assertEqual((code, stderr), (0, ""))
        receipt_data = json.loads(stdout)
        self.assertEqual(set(receipt_data), {"local_ref", "sha256", "case_count", "projection_count", "byte_count"})
        receipt = preparation.PreparationReceipt(**receipt_data)
        self.read_bundle(receipt)  # Child exited; the durable artifact still exists.
        original = (self.output / receipt.local_ref).read_bytes()
        code, repeated_stdout, error = self.cli(arguments + ["--allow-test-identities"])
        self.assertEqual((code, repeated_stdout), (2, ""))
        self.assertEqual(json.loads(error)["code"], "prelink-failure")
        self.assertEqual((self.output / receipt.local_ref).read_bytes(), original)
        self.assertEqual(self.snapshot(), before)
        for private in (str(config_path), str(self.store.path), str(self.output), "PRIVATE-MARKER", "Which programs", "demo-reviewer"):
            self.assertNotIn(private, stdout + stderr + error)
        code, stdout, error = self.cli(arguments + ["--PRIVATE-MARKER"])
        self.assertEqual((code, stdout), (2, ""))
        self.assertEqual(json.loads(error)["code"], "invalid-config")
        self.assertNotIn("PRIVATE-MARKER", error)

    def test_real_cli_renamed_required_store_column_fails_safely_without_changes(self):
        database = self.directory / "PRIVATE-MARKER-partial-schema.sqlite"
        shutil.copy2(self.store.path, database)
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("ALTER TABLE versions RENAME COLUMN state TO renamed_state")
        config_path = self.directory / "PRIVATE-MARKER-config.json"
        config_path.write_bytes(canonical(self.config))
        before_bytes = database.read_bytes()
        before_dump = self.snapshot(database)
        before_entries = sorted(path.name for path in self.directory.iterdir())

        code, stdout, stderr = self.cli([
            "--store", str(database), "--config", str(config_path),
            "--output-dir", str(self.output), "--allow-test-identities",
        ])

        self.assertEqual((code, stdout), (2, ""))
        self.assertEqual(stderr, json.dumps({
            "code": "store-unavailable",
            "message": "The existing local publication store is unavailable or invalid.",
        }) + "\n")
        for private in (
            "Traceback", "IndexError", "PRIVATE-MARKER", str(database),
            str(config_path), str(self.output), str(ROOT),
        ):
            self.assertNotIn(private, stdout + stderr)
        self.assertEqual(database.read_bytes(), before_bytes)
        self.assertEqual(self.snapshot(database), before_dump)
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(sorted(path.name for path in self.directory.iterdir()), before_entries)

    def test_fresh_cli_import_and_runtime_guards_allow_base_only_preparation(self):
        config_path = self.directory / "config.json"
        config_path.write_bytes(canonical(self.config))
        code, stdout, stderr = self.cli([
            "--store", str(self.store.path), "--config", str(config_path),
            "--output-dir", str(self.output), "--allow-test-identities",
        ], guarded=True)
        self.assertEqual((code, stderr), (0, ""))
        self.read_bundle(preparation.PreparationReceipt(**json.loads(stdout)))


if __name__ == "__main__":
    unittest.main()
