"""Worker-to-controller-to-disk regressions with fake native and identity calls."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_operator_initialization import CONFIG, NOW, OfflineCase, encode, oi
from test_operator_initialization_lifecycle import FakeRuntime, envelope
from adapters import operator_initialization_odbc as odbc


class WorkerCustodyTests(OfflineCase):
    def test_worker_rejected_results_reach_real_private_custody_without_next_dispatch(self):
        for rejected_operation, error, prefix in (
            ("Q14", "eligibility-denied", 0),
            ("Q13:FormatRegistry", "verification-failed", 38),
        ):
            with self.subTest(operation=rejected_operation):
                directory = Path(self.enterContext(TemporaryDirectory()))
                directory.chmod(0o700)
                fixture = FakeRuntime("initialize")
                config = oi.ConfigSnapshot(
                    fixture.read["config_sha256"], oi.parse_config(CONFIG), CONFIG)
                snapshots = oi.Snapshots(
                    config, fixture.read, fixture.ddl, fixture.pins,
                    tuple(b"CREATE TABLE synthetic (id int);" for _ in range(38)))
                threads = []
                failures = []

                class ThreadRuntime(oi.Runtime):
                    def utc(self):
                        return NOW

                    def protect(self):
                        pass

                    def spawn(self, role):
                        incoming, parent_write = os.pipe()
                        parent_read, outgoing = os.pipe()
                        parent = oi.Channel(parent_read, parent_write, self)
                        child = oi.Channel(incoming, outgoing, self)
                        process = SimpleNamespace(pid=999999, returncode=None)
                        process.poll = lambda: process.returncode

                        def run():
                            try:
                                {"worker": odbc.worker_role, "custody": oi.custody_role}[role](child)
                                process.returncode = 0
                            except BaseException as exc:
                                failures.append((role, type(exc).__name__))
                                process.returncode = 1
                                try:
                                    child.send_control(oi.error_control(exc), time.monotonic() + 1)
                                except BaseException:
                                    pass
                            finally:
                                child.close()

                        process.thread = threading.Thread(target=run, daemon=True)
                        threads.append(process.thread)
                        process.thread.start()
                        return oi.Child(process, parent)

                native = Mock()
                operations = []
                created = [False]
                rejected_raw = []

                def execute(operation, sql, database):
                    operations.append(operation)
                    if operation == "D38":
                        created[0] = True
                    if operation not in oi.QUERIES:
                        return None
                    raw = envelope(operation, created=created[0])
                    if operation == rejected_operation:
                        value = json.loads(raw)
                        value["rows"][0][0] = 1
                        raw = encode(value)
                        rejected_raw.append(raw)
                    return raw

                def terminate(child, runtime, deadline, **kwargs):
                    child.process.thread.join(max(0, deadline - runtime.clock()))
                    return not child.process.thread.is_alive()

                def fstatfs(fd, buffer):
                    buffer[0] = 0xEF53
                    return 0

                native.execute.side_effect = execute
                with patch.object(odbc, "load_snapshots", return_value=snapshots), \
                     patch.object(odbc, "verify_installed_manager",
                                  return_value=("/fixed/manager", "triplet")), \
                     patch.object(odbc, "verify_driver_registration", return_value="/fixed/driver"), \
                     patch.object(odbc, "NativeODBC", return_value=native), \
                     patch.object(odbc, "validate_token", return_value="offline-token"), \
                     patch.object(oi.Runtime, "utc", return_value=NOW), \
                     patch.object(oi, "acquire_token", return_value="offline-token"), \
                     patch.object(oi, "terminate_group", side_effect=terminate), \
                     patch("ctypes.CDLL", return_value=SimpleNamespace(
                         fstatfs=Mock(side_effect=fstatfs))):
                    try:
                        result = oi.run_initialization(
                            enabled=True, mode="initialize", config_path="/synthetic/config",
                            read_permit_path="/synthetic/read", ddl_permit_path="/synthetic/ddl",
                            custody_directory=str(directory), runtime=ThreadRuntime())
                    finally:
                        for thread in threads:
                            thread.join(2)
                        self.assertFalse(any(thread.is_alive() for thread in threads))
                self.assertEqual(failures, [])
                self.assertEqual((result.code, result.confirmed_prefix,
                                  result.capture_complete, result.closure_confirmed),
                                 (error, prefix, False, True))
                self.assertEqual(operations[-1], rejected_operation)
                self.assertEqual(len([op for op in operations if op.startswith("D")]), prefix)
                index = operations.index(rejected_operation)
                path = directory / result.attempt_id / f"{index:03}-capture.json"
                self.assertEqual(path.read_bytes(), rejected_raw[0])
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertFalse((path.parent / f"{index + 1:03}-intent.json").exists())
                final = json.loads((path.parent / "final.json").read_bytes())
                self.assertEqual(final["code"], error)
                self.assertFalse(final["capture_complete"])
                self.assertEqual(set(final["authorizations"]), {"read", "ddl"})
                native.close.assert_called_once()
