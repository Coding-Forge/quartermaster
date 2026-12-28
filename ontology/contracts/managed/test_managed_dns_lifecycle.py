"""Bound actual interpreter exit, not merely an acquisition coroutine timeout.

The child uses real BundleDownload/HTTP transport/loop shutdown. Only external
MI and DNS/network are mocked. A test-only sitecustomize propagates the resolver
stall to spawned Python workers without modifying production startup/source.
"""

import os
from pathlib import Path
import signal
import subprocess
import sys
import unittest


ONTOLOGY = Path(__file__).resolve().parents[2]
TEST_ROOT = Path(__file__).resolve().parent
DNS_FIXTURE = TEST_ROOT / "fixtures" / "stalled-dns"

CHILD = r"""
import os
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[2])

# Fail before importing optional SDKs if startup customization was disabled.
assert socket.getaddrinfo.__module__ == "sitecustomize", "DNS guard was not installed"
assert socket.socket.connect.__module__ == "sitecustomize", "network guard was not installed"

from managed_bootstrap import Bootstrap, BootstrapError
from managed_materials import BundleDownload
from test_managed_acquisition import bootstrap_document, encode

bootstrap = Bootstrap.parse(encode(
    bootstrap_document() | {"connect_timeout_seconds": 1, "transfer_timeout_seconds": 1}))
credential = Mock()
credential.get_token.return_value = SimpleNamespace(token="test-only-storage-token")
with patch("azure.identity.ManagedIdentityCredential", return_value=credential):
    download = BundleDownload(bootstrap)
    try:
        try:
            download.fetch()
        except BootstrapError:
            print("test-acquisition-error-returned", flush=True)
        else:
            raise AssertionError("stalled DNS must never admit a bundle")
    finally:
        download.close()
credential.close.assert_called_once()
print("test-main-completed", flush=True)
# A normal return intentionally exercises CPython's executor/thread shutdown.
# Never use os._exit: that would conceal the original process-lifecycle defect.
"""


class ManagedDnsProcessLifecycleTests(unittest.TestCase):
    def test_stalled_dns_allows_bounded_actual_process_exit_not_only_fetch_timeout(self):
        environment = dict(os.environ)
        environment.update(
            ONTOLOGY_TEST_DNS_LIFECYCLE="stalled-dns-exit-v1",
            PYTHONPATH=str(DNS_FIXTURE),
            PYTHONUNBUFFERED="1",
        )
        # Isolate all test-owned descendants for unconditional cleanup if the
        # source regresses. Eight seconds accommodates import and separately
        # bounded cleanup, but cannot be satisfied by the 30s resolver stall.
        process = subprocess.Popen(
            [sys.executable, "-c", CHILD, str(ONTOLOGY), str(TEST_ROOT)],
            cwd=ONTOLOGY.parent, env=environment, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, start_new_session=True,
        )
        timed_out = False
        stdout, stderr = "", ""
        try:
            try:
                stdout, stderr = process.communicate(timeout=8)
            except subprocess.TimeoutExpired as error:
                timed_out = True
                stdout = error.stdout or b""
                stderr = error.stderr or b""
                if isinstance(stdout, bytes):
                    stdout = stdout.decode(errors="replace")
                if isinstance(stderr, bytes):
                    stderr = stderr.decode(errors="replace")
        finally:
            # Kill descendants too: merely killing the launcher could leave a
            # stalled worker holding captured pipes open after a failed test.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            final_stdout, final_stderr = process.communicate(timeout=3)
            if not timed_out:
                stdout, stderr = final_stdout, final_stderr
        self.assertFalse(
            timed_out,
            "actual process did not exit within 8s; a returned coroutine is insufficient\n"
            f"stdout={stdout}\nstderr={stderr}",
        )
        self.assertEqual(process.returncode, 0, f"stdout={stdout}\nstderr={stderr}")
        self.assertIn("test-dns-entered\n", stdout, "real resolver path was not exercised")
        self.assertIn("test-acquisition-error-returned\n", stdout)
        self.assertIn("test-main-completed\n", stdout)


if __name__ == "__main__":
    unittest.main()
