"""Independent offline admission/pinning tests; never use operator configuration."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters import operator_initialization as oi
from adapters import operator_initialization_queries as queries
import operator_initialize as cli


NOW = datetime(2026, 12, 14, 17, 0, tzinfo=timezone.utc)
USER = "cccccccc-3333-4333-8333-333333333333"
READ_ID = "dddddddd-4444-4444-8444-444444444444"
DDL_ID = "eeeeeeee-5555-4555-8555-555555555555"
SECRET = "synthetic-private-diagnostic"
CONFIG = {
    "profile": {
        "host": "synthetic.high-database.fabric.microsoft.us",
        "database": "SyntheticDatabase",
        "authority": "https://login.microsoftonline.us",
        "scope": "https://database.usgovcloudapi.net/.default",
        "encrypt": True, "trust_server_certificate": False, "hostname_validation": True,
    },
    "allowlist": [{"host": "synthetic.high-database.fabric.microsoft.us",
                   "database": "SyntheticDatabase"}],
    "expected_tenant_id": "aaaaaaaa-1111-4111-8111-111111111111",
    "expected_subscription_id": "bbbbbbbb-2222-4222-8222-222222222222",
}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def permit(mode="read"):
    value = {
        "version": "1", "permit_id": READ_ID if mode == "read" else DDL_ID,
        "mode": mode, "approval_reference": "approval-1", "operator_reference": "operator-1",
        "config_sha256": hashlib.sha256(encode(CONFIG)).hexdigest(),
        "expected_user_oid": USER, "not_before_utc": "2026-12-14T16:59:00Z",
        "expires_utc": "2026-12-14T17:59:00Z",
        "query_set_sha256": queries.QUERY_SET_SHA256, "limits_id": "operator-init-linux-v1",
        "custody_reference": "custody-1",
    }
    if mode == "initialize":
        value.update({
            "read_permit_sha256": "0" * 64, "source_sql_sha256": oi.SOURCE_SHA256,
            "source_manifest_sha256": oi.SOURCE_MANIFEST_SHA256,
            "candidate_sql_sha256": oi.CANDIDATE_SHA256,
            "candidate_manifest_sha256": oi.CANDIDATE_MANIFEST_SHA256,
            "statement_map_sha256": "0" * 64, "owner": "dbo",
            "schema_change_window_reference": "window-1",
            "accept_existing_database_control": True,
            "accept_non_atomic_committed_prefix": True,
            "allow_session_controls": True, "allow_verification_reads": True,
        })
    return value


class OfflineCase(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("no processes")))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("no commands")))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("no network")))
        self.enterContext(patch("ctypes.CDLL", side_effect=AssertionError("no native library")))
        self.enterContext(patch.object(oi, "protect_process",
                                     side_effect=AssertionError("no actual protection changes")))

    def rejects(self, function, *args, code=None, **kwargs):
        with self.assertRaises(oi.InitializationError) as caught:
            function(*args, **kwargs)
        if code:
            self.assertEqual(caught.exception.code, code)
        return caught.exception


class AdmissionTests(OfflineCase):
    def test_q14_entry_transaction_values_must_both_be_zero(self):
        baseline = [0, 0, 5000, 0, 1, 1, 1, 1, 1, 1, 0]
        columns = [name for name, _ in queries.QUERIES["Q14"].columns]
        for after_ddl in (False, True):
            oi.AdmissionState().check(
                "Q14", {"columns": columns, "rows": [baseline], "diagnostics": []},
                after_ddl=after_ddl)
            for count, state in ((0, 1), (0, -1), (1, 0), (1, 1), (2, 1),
                                 (None, 0), (0, None), (0, True)):
                with self.subTest(after_ddl=after_ddl, count=count, state=state):
                    row = [count, state, *baseline[2:]]
                    self.rejects(
                        oi.AdmissionState().check, "Q14",
                        {"columns": columns, "rows": [row], "diagnostics": []},
                        after_ddl=after_ddl,
                        code="result-invalid" if state is True else
                        "verification-failed" if after_ddl else "eligibility-denied")

    def test_disabled_before_any_io_import_identity_or_runtime(self):
        with patch.object(oi, "Runtime", side_effect=AssertionError("runtime")), \
             patch.object(oi, "read_snapshot", side_effect=AssertionError("read")), \
             patch.object(oi, "acquire_token", side_effect=AssertionError("identity")):
            for enabled in (False, None, 1, "true"):
                result = oi.run_initialization(enabled=enabled, mode="initialize")
                self.assertIsInstance(result, oi.OperatorResult)
                self.assertEqual(result.code, "disabled")

    def test_strict_json_rejects_duplicate_nested_nonfinite_and_nonobjects(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}', b'{"a":NaN}',
                    b'{"a":Infinity}', b'[]', b'null', b'', b'\xff'):
            with self.subTest(raw=raw):
                self.rejects(oi.strict_json, raw)

    def test_permit_closed_types_literals_and_window_edges(self):
        self.assertEqual(oi.validate_permit(permit(), "read", NOW), permit())
        mutations = {
            "version": [1, True], "permit_id": [USER.upper(), "0" * 36, USER.replace("4333", "1333")],
            "expected_user_oid": ["00000000-0000-0000-0000-000000000000"],
            "config_sha256": ["A" * 64, "0" * 63, 0],
            "custody_reference": ["/tmp/private", "https://example.invalid", "a" * 129],
            "limits_id": ["other"], "query_set_sha256": ["0" * 64],
            "not_before_utc": ["2026-12-14T17:00:00+00:00", "2026-12-14T17:00:00.0Z",
                               "2026-12-14T17:00:60Z", "2026-02-30T17:00:00Z"],
            "expires_utc": ["2026-12-14T16:59:00Z", "2026-12-14T18:00:01Z"],
        }
        for key, values in mutations.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    data = permit()
                    data[key] = value
                    self.rejects(oi.validate_permit, data, "read", NOW, code="permit-invalid")
        for data in ({**permit(), "extra": 1},
                     {k: v for k, v in permit().items() if k != "operator_reference"}):
            self.rejects(oi.validate_permit, data, "read", NOW, code="permit-invalid")
        for instant in (NOW - timedelta(seconds=61), NOW + timedelta(minutes=59)):
            self.rejects(oi.validate_permit, permit(), "read", instant, code="permit-expired")
        for key in ("accept_existing_database_control", "accept_non_atomic_committed_prefix",
                    "allow_session_controls", "allow_verification_reads"):
            for value in (1, "true", False):
                data = permit("initialize")
                data[key] = value
                self.rejects(oi.validate_permit, data, "initialize", NOW, code="permit-invalid")

    def test_cli_disabled_and_bad_arguments_do_not_echo_private_inputs(self):
        with patch.object(oi, "run_initialization", side_effect=AssertionError("not admitted")):
            for arguments, expected in ((["--config", SECRET], "disabled"),
                (["--allow-operator-initialization", "--sql", SECRET], "request-invalid"),
                (["--allow-operator-initialization", "--mode=read", "--mode=read"],
                 "request-invalid")):
                output = io.StringIO()
                with patch("sys.stdout", output):
                    self.assertEqual(cli.main(arguments), 1)
                self.assertEqual(json.loads(output.getvalue())["code"], expected)
                self.assertNotIn(SECRET, output.getvalue())

    def test_unknown_visibility_permissions_collisions_and_session_state_block(self):
        def capture(operation, rows):
            return {"columns": [name for name, _ in queries.QUERIES[operation].columns],
                    "diagnostics": [], "rows": rows}

        for column in range(5):
            for value in (None, False, 0):
                with self.subTest(column=column, value=value):
                    row = [1, 1, 1, 1, 7]
                    row[column] = value
                    self.rejects(oi.AdmissionState().check, "Q1", capture("Q1", [row]),
                                 after_ddl=False)
        for operation, rows in (
            ("Q2", [[5, 7, 1]]),  # existing, even matching/empty, is a collision
            ("Q3", [[1, 2, 0, "U ", False]]),  # outside user objects
            ("Q4", [[1, 0, False]]),
            ("Q5", [[1, 0, "FormatRegistry", "U ", None]]),
            ("Q14", [[1, 0, 5000, 0, 1, 1, 1, 1, 1, 1, 0]]),
        ):
            with self.subTest(operation=operation):
                self.rejects(oi.AdmissionState().check, operation, capture(operation, rows),
                             after_ddl=False, code="eligibility-denied")
        for value in (1, None, False):
            self.rejects(oi.AdmissionState().check, "Q13:FormatRegistry",
                         capture("Q13:FormatRegistry", [[value]]),
                         after_ddl=True, code="verification-failed" if value is not False
                         else "result-invalid")


class SnapshotTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.local = self.root / ".local"
        self.local.mkdir(mode=0o700)
        self.config = self.local / "synthetic.json"
        self.config.write_bytes(encode(CONFIG))
        self.config.chmod(0o600)
        self.read = self.local / "read.json"
        self.ddl = self.local / "ddl.json"
        self.artifacts = {
            name: (Path(oi.ROOT) / "migrations" / name).read_bytes()
            for name in oi.ARTIFACT_NAMES
        }
        self.enterContext(patch.object(oi, "ROOT", str(self.root)))

    def write_permits(self):
        read = permit()
        ddl = permit("initialize")
        statements = json.loads(self.artifacts[oi.ARTIFACT_NAMES[3]])["statements"]
        ddl["read_permit_sha256"] = hashlib.sha256(encode(read)).hexdigest()
        ddl["statement_map_sha256"] = hashlib.sha256(encode(statements)).hexdigest()
        for path, data in ((self.read, read), (self.ddl, ddl)):
            path.write_bytes(encode(data))
            path.chmod(0o600)

    def load(self, mode="initialize"):
        real_read = oi.read_snapshot

        def snapshot(path, limit, **kwargs):
            name = Path(path).name
            if name in self.artifacts:
                raw = self.artifacts[name]
                oi.require(len(raw) <= limit, "snapshot-invalid")
                return raw
            return real_read(path, limit, **kwargs)

        with patch.object(oi, "read_snapshot", side_effect=snapshot) as reads:
            result = oi.load_snapshots({
                "mode": mode, "config": str(self.config),
                "read_permit": str(self.read), "ddl_permit": str(self.ddl),
            }, NOW)
        self.assertEqual(len(reads.call_args_list), 7 if mode == "initialize" else 6)
        return result

    def test_single_config_snapshot_hashes_and_parses_identical_raw_bytes(self):
        raw = encode(CONFIG) + b" \n"
        with patch.object(oi, "read_snapshot", return_value=raw) as read:
            value = oi.load_initialization_config_snapshot(str(self.config))
        read.assert_called_once_with(str(self.config), 16384)
        self.assertEqual(value.raw_hash, hashlib.sha256(raw).hexdigest())
        self.assertEqual(value.config.profile.database, CONFIG["profile"]["database"])
        with self.assertRaises((AttributeError, TypeError)):
            value.config.profile.database = "changed"

    def test_secure_snapshot_boundaries_permissions_links_and_mutation(self):
        self.config.write_bytes(b"x" * 16384)
        self.assertEqual(len(oi.read_snapshot(str(self.config), 16384)), 16384)
        for raw in (b"", b"x" * 16385):
            self.config.write_bytes(raw)
            self.rejects(oi.read_snapshot, str(self.config), 16384, code="snapshot-invalid")
        self.config.write_bytes(b"{}")
        self.config.chmod(0o640)
        self.rejects(oi.read_snapshot, str(self.config), 16384, code="snapshot-invalid")
        self.config.chmod(0o600)
        link = self.local / "symlink"
        link.symlink_to(self.config)
        with self.assertRaises((OSError, oi.InitializationError)):
            oi.read_snapshot(str(link), 16384)
        link.unlink()
        os.link(self.config, link)
        self.rejects(oi.read_snapshot, str(self.config), 16384, code="snapshot-invalid")
        link.unlink()
        real_read = os.read

        def mutate(fd, size):
            raw = real_read(fd, size)
            self.config.write_bytes(b"changed")
            return raw

        with patch.object(oi.os, "read", side_effect=mutate):
            self.rejects(oi.read_snapshot, str(self.config), 16384, code="snapshot-invalid")

    def test_exact_pins_transformation_and_all_38_retained_slices(self):
        self.write_permits()
        snapshots = self.load()
        manifest = json.loads(self.artifacts[oi.ARTIFACT_NAMES[3]])
        self.assertEqual(len(snapshots.slices), 38)
        candidate = self.artifacts[oi.ARTIFACT_NAMES[2]]
        for raw, entry in zip(snapshots.slices, manifest["statements"], strict=True):
            self.assertEqual(raw, candidate[entry["byte_offset"]:
                                           entry["byte_offset"] + entry["byte_length"]])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["sha256"])
        self.config.write_bytes(b"changed")
        self.artifacts[oi.ARTIFACT_NAMES[2]] = b"changed"
        self.assertEqual(snapshots.slices[0], b"CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;")
        self.assertEqual(snapshots.config.config.profile.database, "SyntheticDatabase")

    def test_every_artifact_mutation_and_cross_permit_binding_blocks(self):
        self.write_permits()
        for name in tuple(self.artifacts):
            with self.subTest(artifact=name):
                original = self.artifacts[name]
                self.artifacts[name] += b" "
                self.rejects(self.load, code="artifact-invalid")
                self.artifacts[name] = original
        for key, value in (("read_permit_sha256", "0" * 64), ("owner", "other"),
                           ("operator_reference", "other"), ("expected_user_oid", READ_ID),
                           ("custody_reference", "other"), ("permit_id", READ_ID),
                           ("statement_map_sha256", "0" * 64)):
            with self.subTest(key=key):
                self.write_permits()
                data = json.loads(self.ddl.read_bytes())
                data[key] = value
                self.ddl.write_bytes(encode(data))
                self.rejects(self.load, code="permit-invalid")

    def test_private_pins_include_both_raw_permit_hashes_and_authorization_bindings(self):
        self.write_permits()
        read = json.loads(self.read.read_bytes())
        ddl = json.loads(self.ddl.read_bytes())
        read["approval_reference"] = "read-approval-distinct"
        ddl["approval_reference"] = "ddl-approval-distinct"
        self.read.write_bytes(encode(read))
        ddl["read_permit_sha256"] = hashlib.sha256(self.read.read_bytes()).hexdigest()
        self.ddl.write_bytes(encode(ddl))
        snapshots = self.load()
        self.assertEqual(snapshots.pins.get("ddl_permit_sha256"),
                         hashlib.sha256(self.ddl.read_bytes()).hexdigest())
        self.assertEqual(snapshots.pins["read_permit_sha256"],
                         hashlib.sha256(self.read.read_bytes()).hexdigest())
        # Binding references travel in separate typed consumption frames, not
        # the worker's hash-only pins frame. Persistence is exercised separately.
        for label, data in (("read", read), ("ddl", ddl)):
            raw = encode(oi.authorization_record(data, snapshots.pins[label + "_permit_sha256"]))
            for key in ("permit_id", "approval_reference", "operator_reference",
                        "not_before_utc", "expires_utc", "custody_reference"):
                with self.subTest(mode=data["mode"], binding=key):
                    self.assertIn(encode(data[key]), raw)


class RegistryAndIPCTests(OfflineCase):
    def test_pre_entry_snapshot_query_permits_are_rejected(self):
        data = permit()
        data["query_set_sha256"] = (
            "803d18abba449100efb768992bfa24b5411fb10da323f951927ef9aab5c4ef26")
        for mode in ("read", "initialize"):
            with self.subTest(mode=mode):
                old = {**permit(mode), "query_set_sha256": data["query_set_sha256"]}
                self.rejects(oi.validate_permit, old, mode, NOW, code="permit-invalid")

    def test_sql_matches_reviewed_si2_definitions_not_a_duplicate_code_oracle(self):
        plan = (Path(__file__).resolve().parents[2] / "docs" / "plan.md").read_text()
        section = plan.split("### SI2.5 —", 1)[1].split("### SI2.6", 1)[0]
        definitions = dict(re.findall(
            r"\*\*(Q[0-9]+[ab]?) —[^`]*?```sql\n(.*?)\n```", section, re.S))
        for operation, query in queries.QUERIES.items():
            with self.subTest(operation=operation):
                expected = definitions["Q13"].replace("<table>", operation[4:]) \
                    if operation.startswith("Q13:") else definitions[operation]
                self.assertEqual(query.sql, expected)
        self.assertEqual(sum(q.sql.count("?") for q in queries.QUERIES.values()), 1)
        self.assertEqual(len([q for q in queries.QUERIES if q.startswith("Q13:")]), 29)
        preliminary = ("Q1", "Q2", "Q3", "Q4", "Q5", "Q12b")
        verification = ("Q14", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8",
                        "Q9", "Q10", "Q11a", "Q11b", "Q12a", "Q12b") + tuple(
                            "Q13:" + item["name"] for item in json.loads(
                                (Path(__file__).resolve().parents[1] / "migrations" /
                                 "i2_schema_initialization.manifest.json").read_bytes()
                            )["inventory"]["tables"])
        self.assertEqual(queries.SEQUENCES["read"], preliminary)
        self.assertEqual(queries.SEQUENCES["initialize"],
                         preliminary + tuple(f"C{i}" for i in range(1, 10)) + ("Q14",) +
                         preliminary + ("Q14",) + tuple(f"D{i:02}" for i in range(1, 39)) +
                         verification)
        for mapping in (queries.QUERIES, queries.CONTROLS, queries.SEQUENCES):
            with self.assertRaises(TypeError):
                mapping["arbitrary"] = "sql"

    def test_ipc_exact_envelope_limit_and_oversize_header_before_payload_read(self):
        channel = object.__new__(oi.Channel)
        channel._transfer = Mock(side_effect=[struct.pack("!I", 65536), b"x" * 65536])
        self.assertEqual(len(channel.receive(10, 65536)), 65536)
        channel._transfer = Mock(return_value=struct.pack("!I", 65537))
        self.rejects(channel.receive, 10, 65536, code="ipc-invalid")
        self.assertEqual(channel._transfer.call_count, 1)
        channel._transfer = Mock()
        channel.send(b"x" * 65536, 10, 65536)
        self.assertEqual(channel._transfer.call_args.kwargs["count"], 65540)
        self.rejects(channel.send, b"x" * 4097, 10, code="ipc-invalid")
        self.assertEqual(channel._transfer.call_count, 1)

    def test_incremental_encoding_charges_utf8_escaping_punctuation_and_scalars(self):
        self.assertEqual(oi.canonical({"z": "\U0001f600", "a": True}),
                         b'{"a":true,"z":"\\ud83d\\ude00"}')
        self.assertEqual(len(oi.canonical("x" * 16384, 16386)), 16386)
        for value in ("x" * 16385, "\u00e9" * 8193, float("inf"), object(), 2**64):
            self.rejects(oi.canonical, value, 65536, code="result-invalid")
        self.rejects(oi.canonical, ["\0" * 16384], 65536, code="result-invalid")
        self.assertEqual(oi.canonical({"a": 1}, 7), b'{"a":1}')
        self.rejects(oi.canonical, {"a": 1}, 6, code="result-invalid")


if __name__ == "__main__":
    unittest.main()
