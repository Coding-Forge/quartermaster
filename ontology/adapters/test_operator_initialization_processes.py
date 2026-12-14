"""Real-clock watchdog tests using only controlled, owned Python processes."""

import json
import os
import select
import signal
import struct
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_operator_initialization import CONFIG, NOW, OfflineCase, encode, oi
from test_operator_initialization_lifecycle import FakeRuntime


# Capture only the subprocess constructor used for these fixed harmless helpers.
# OfflineCase continues to deny every production subprocess/identity/native path.
OWNED_POPEN = subprocess.Popen

ROLE_HELPER = r"""
import json, os, signal, struct, sys, time
role, incoming, outgoing, observer = sys.argv[1:5]
incoming, outgoing, observer = int(incoming), int(outgoing), int(observer)
fixtures = json.loads(sys.argv[5])
signal.alarm(40)
signal.signal(signal.SIGTERM, signal.SIG_IGN)
def read_exact(count):
    raw = b""
    while len(raw) < count:
        part = os.read(incoming, count - len(raw))
        if not part:
            raise SystemExit(0)
        raw += part
    return raw
def receive():
    length, = struct.unpack("!I", read_exact(4))
    assert 0 < length <= 65536
    return json.loads(read_exact(length))
def send(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    data = struct.pack("!I", len(raw)) + raw
    while data:
        data = data[os.write(outgoing, data):]
while True:
    message = receive()
    kind = message["type"]
    if role == "custody":
        ack = {"ack": message.get("label", kind)}
        if "index" in message:
            ack["index"] = message["index"]
        send(ack)
        if kind == "final":
            raise SystemExit(0)
    elif kind == "snapshot":
        for label in ("config", "read", "ddl", "pins"):
            send({"type": label, "value": fixtures[label]})
    elif kind == "abi":
        send({"type": "abi-verified"})
    elif kind == "token":
        pass
    elif kind == "token-part":
        send({"type": "token-admitted"})
    elif kind == "connect":
        send({"type": "connected"})
    elif kind == "execute":
        os.write(observer, b"H")
        # A genuine hung operation: do not read cancel/close or acknowledge.
        # No SQL, native library, identity, network or filesystem operation.
        time.sleep(120)
        raise SystemExit(99)
    else:
        raise SystemExit(98)
"""


GROUP_GUARDIAN = r"""
import ctypes, json, os, signal, subprocess, sys, time
# Keep orphan reaping confined to this owned helper, never the test runner.
# This Linux process-management syscall neither loads ODBC nor changes the host.
libc = ctypes.CDLL(None, use_errno=True)
libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                      ctypes.c_ulong, ctypes.c_ulong]
libc.prctl.restype = ctypes.c_int
assert libc.prctl(36, 1, 0, 0, 0) == 0  # PR_SET_CHILD_SUBREAPER
def stop(signum, frame):
    raise SystemExit(0)
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGALRM, stop)
signal.alarm(30)
metadata, raw_stdout = map(int, sys.argv[1:3])
ready_read, ready_write = os.pipe()
leader_code = r'''
import json, os, signal, sys, time
metadata = int(sys.argv[1])
ready_read, ready_write = os.pipe()
descendant = os.fork()
if descendant == 0:
    os.close(ready_read)
    os.close(metadata)
    os.close(1)  # Do not keep the early leader's stdout pipe open.
    signal.alarm(25)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    os.write(ready_write, b"R")
    os.close(ready_write)
    time.sleep(120)
    os._exit(99)
os.close(ready_write)
assert os.read(ready_read, 1) == b"R"
os.close(ready_read)
os.write(1, b"{}")
os.close(1)
os.write(metadata, json.dumps([os.getpid(), descendant]).encode() + b"\n")
os.close(metadata)
os._exit(0)
'''
leader = None
reaped = False
try:
    leader = subprocess.Popen(
        [sys.executable, "-I", "-B", "-c", leader_code, str(ready_write)],
        pass_fds=(ready_write,), process_group=0, stdin=subprocess.DEVNULL,
        stdout=raw_stdout, stderr=subprocess.DEVNULL, close_fds=True)
    os.close(ready_write)
    os.close(raw_stdout)
    raw = b""
    while not raw.endswith(b"\n"):
        part = os.read(ready_read, 1024)
        assert part
        raw += part
        assert len(raw) <= 1024
    os.close(ready_read)
    leader_pid, descendant_pid = json.loads(raw)
    assert leader.pid == leader_pid and leader.wait(timeout=3) == 0
    os.write(metadata, raw)  # Leader has exited AND been reaped.
    assert os.waitpid(descendant_pid, 0)[0] == descendant_pid
    reaped = True
    os.write(metadata, b"reaped\n")
    os.close(metadata)
finally:
    if leader is not None and not reaped:
        # Also runs when the parent requests cleanup after any failed assertion.
        # This group was created by this helper and contains only its children.
        try:
            os.killpg(leader.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        leader.wait(timeout=2)
        end = time.monotonic() + 2
        while time.monotonic() < end:
            try:
                child, status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if child == 0:
                time.sleep(0.005)
"""


class RecordingChannel(oi.Channel):
    def __init__(self, read_fd, write_fd, runtime, role):
        super().__init__(read_fd, write_fd, runtime)
        self.role = role
        self.is_closed = False
        self.close_lock = threading.Lock()

    def send_control(self, value, deadline):
        super().send_control(value, deadline)
        self.runtime.events.append((self.role, "send", value.copy(), deadline))

    def close(self):
        with self.close_lock:
            if not self.is_closed:
                self.is_closed = True
                super().close()


def reap_owned(process):
    """Specific direct child only; bounded waits are test safety, not production."""
    if process.poll() is None:
        try:
            os.kill(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=3)


class OwnedRuntime(FakeRuntime):
    def __init__(self):
        super().__init__()
        self.children = []
        self.observer_read, self.observer_write = os.pipe()

    def clock(self):
        return time.monotonic()

    def spawn(self, role):
        if role not in ("worker", "custody"):
            raise AssertionError("no CLI or identity subprocess is allowed")
        incoming, parent_write = os.pipe()
        parent_read, outgoing = os.pipe()
        fixtures = encode({"config": CONFIG, "read": self.read, "ddl": self.ddl,
                           "pins": self.pins}).decode()
        try:
            process = OWNED_POPEN(
                [sys.executable, "-I", "-B", "-c", ROLE_HELPER, role,
                 str(incoming), str(outgoing), str(self.observer_write), fixtures],
                pass_fds=(incoming, outgoing, self.observer_write),
                start_new_session=True, close_fds=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except BaseException:
            os.close(parent_write)
            os.close(parent_read)
            raise
        finally:
            os.close(incoming)
            os.close(outgoing)
        child = oi.Child(process, RecordingChannel(parent_read, parent_write, self, role))
        self.children.append(child)
        return child

    def cleanup(self):
        for child in self.children:
            reap_owned(child.process)
            child.channel.close()
        os.close(self.observer_read)
        os.close(self.observer_write)


class OwnedProcessTests(OfflineCase):
    def test_real_supervisor_times_out_hung_worker_cancels_kills_and_reaps(self):
        runtime = OwnedRuntime()
        outcome = {}

        def supervise():
            try:
                outcome["result"] = oi.run_initialization(
                    enabled=True, mode="read", config_path="/synthetic/config",
                    read_permit_path="/synthetic/read", custody_directory="/synthetic/custody",
                    runtime=runtime)
            except BaseException as exc:
                outcome["error"] = exc

        thread = threading.Thread(target=supervise, daemon=True)
        started = time.monotonic()
        with patch.object(oi, "acquire_token", return_value="offline-test-token") as token, \
             patch.object(oi, "read_snapshot", side_effect=AssertionError("parent file read")):
            try:
                thread.start()
                ready, _, _ = select.select([runtime.observer_read], [], [], 4)
                self.assertTrue(ready, "controlled child never entered its hung operation")
                self.assertEqual(os.read(runtime.observer_read, 1), b"H")
                self.assertIsNone(runtime.children[0].process.poll())
                thread.join(timeout=17)
                self.assertFalse(thread.is_alive(), "real parent watchdog exceeded safety bound")
                elapsed = time.monotonic() - started
                self.assertGreaterEqual(elapsed, 10)
                self.assertLess(elapsed, 18)
                self.assertNotIn("error", outcome)
                result = outcome["result"]
                self.assertEqual((result.code, result.disposition), ("timeout", "UNKNOWN"))
                self.assertFalse(result.closure_confirmed)
                self.assertFalse(result.capture_complete)
                controls = [value for role, kind, value, _ in runtime.events
                            if role == "worker" and kind == "send"]
                self.assertEqual([v["operation"] for v in controls if v["type"] == "execute"],
                                 ["Q1"])
                self.assertIn({"type": "cancel"}, controls)
                self.assertIn({"type": "close"}, controls)
                self.assertEqual(runtime.children[0].process.returncode, -signal.SIGKILL)
                token.assert_called_once()
                for child in runtime.children:
                    self.assertIsNotNone(child.process.poll(), "owned role was not reaped")
                    with self.assertRaises(ProcessLookupError):
                        os.killpg(child.process.pid, 0)
            finally:
                # If an assertion or regression fires, unblock real IPC first,
                # then allow the daemon supervisor to finish before unpatching.
                for child in runtime.children:
                    reap_owned(child.process)
                thread.join(timeout=3)
                runtime.cleanup()
        self.assertFalse(thread.is_alive())

    def test_real_early_leader_exit_live_descendant_gets_term_kill_and_reap(self):
        metadata_read, metadata_write = os.pipe()
        raw_read, raw_write = os.pipe()
        dummy_read, command_write = os.pipe()
        guardian = None
        channel = None
        try:
            guardian = OWNED_POPEN(
                [sys.executable, "-I", "-B", "-c", GROUP_GUARDIAN,
                 str(metadata_write), str(raw_write)],
                pass_fds=(metadata_write, raw_write), start_new_session=True, close_fds=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            os.close(metadata_write)
            metadata_write = -1
            os.close(raw_write)
            raw_write = -1
            ready, _, _ = select.select([metadata_read], [], [], 4)
            self.assertTrue(ready, "owned group helper did not become ready")
            metadata = os.read(metadata_read, 1024)
            self.assertTrue(metadata.endswith(b"\n"))
            leader_pid, descendant_pid = json.loads(metadata)
            self.assertNotEqual(leader_pid, descendant_pid)
            self.assertNotEqual(leader_pid, os.getpgrp())
            self.assertEqual(os.getpgid(descendant_pid), leader_pid)
            runtime = FakeRuntime()
            runtime.clock = time.monotonic
            channel = RecordingChannel(raw_read, command_write, runtime, "cli")
            raw_read = command_write = -1
            # The guardian, which alone can reap its child, has independently
            # confirmed the leader's successful exit before reporting its PID.
            leader_status = SimpleNamespace(pid=leader_pid, poll=lambda: 0, returncode=0)
            child = oi.Child(leader_status, channel)
            runtime.spawn = Mock(return_value=child)
            started = time.monotonic()
            actual_killpg = os.killpg
            with patch.object(oi.os, "killpg", wraps=actual_killpg) as kills:
                self.assertEqual(oi.run_cli("account", None, runtime, started + 15), b"{}")
            elapsed = time.monotonic() - started
            self.assertGreaterEqual(elapsed, 0.45)  # descendant ignores SIGTERM
            self.assertLess(elapsed, 3)
            sent = [call.args for call in kills.call_args_list if call.args[1] != 0]
            self.assertEqual(sent, [(leader_pid, signal.SIGTERM), (leader_pid, signal.SIGKILL)])
            guardian.wait(timeout=3)
            self.assertEqual(guardian.returncode, 0, "owned helper failed to reap descendant")
            self.assertEqual(os.read(metadata_read, 1024), b"reaped\n")
            with self.assertRaises(ProcessLookupError):
                actual_killpg(leader_pid, 0)
            self.assertTrue(channel.is_closed)
        finally:
            if guardian is not None:
                # The guardian handles SIGTERM in a finally block that kills and
                # reaps only its owned group, even if metadata was unavailable.
                if guardian.poll() is None:
                    try:
                        os.kill(guardian.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                try:
                    guardian.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    reap_owned(guardian)
            if channel is not None:
                channel.close()
            for fd in (metadata_read, metadata_write, raw_read, raw_write,
                       dummy_read, command_write):
                if fd >= 0:
                    os.close(fd)


if __name__ == "__main__":
    unittest.main()
