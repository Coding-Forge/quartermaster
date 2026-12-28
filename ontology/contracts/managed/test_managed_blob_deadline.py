"""Absolute acquisition deadline against cooperative external HTTP trickles.

Real elapsed time and the public synchronous fetch are used. Only identity and
HTTP transport are doubled; no live storage, socket, SQL or wall-clock trust.
The transport models pool/response closure cancelling an in-flight exchange.
"""

import asyncio
from email.utils import format_datetime
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_bootstrap import Bootstrap, BootstrapError
from managed_materials import BundleDownload
from test_managed_acquisition import NOW, bootstrap_document, encode


class TrickleTransport(httpx.AsyncBaseTransport):
    """Activity more frequent than inactivity timeout, but beyond total budget."""

    def __init__(self, bootstrap, raw, phase):
        self.bootstrap, self.raw, self.phase = bootstrap, raw, phase
        self.cancelled = threading.Event()
        self.release = threading.Event()
        self.started = threading.Event()
        self.closed = threading.Event()
        self.stream_closed = threading.Event()
        self.progress = 0
        self.requests = 0
        self.finished = threading.Event()
        self.header_cancelled = threading.Event()
        self.body_cancelled = threading.Event()
        self.client_close_attempted = threading.Event()
        self.response_close_attempted = threading.Event()
        self.stall_closure = False

    async def tick(self):
        await asyncio.sleep(0.025)
        if self.cancelled.is_set():
            raise httpx.ReadError("test-only exchange cancelled")
        self.progress += 1

    async def handle_async_request(self, request):
        self.requests += 1
        self.started.set()
        if self.phase == "headers":
            # Partial header activity never completes a response in budget.
            try:
                for _ in range(160):
                    if self.release.is_set():
                        break
                    await self.tick()
            except asyncio.CancelledError:
                self.header_cancelled.set()
                raise
        return httpx.Response(200, headers={
            "Date": format_datetime(NOW, usegmt=True),
            "Content-Length": str(len(self.raw)),
            "x-ms-version-id": self.bootstrap.bundle_version,
        }, stream=TrickleBody(self))

    async def aclose(self):
        self.client_close_attempted.set()
        if self.stall_closure:
            await asyncio.sleep(60)
        self.cancelled.set()
        self.closed.set()


class TrickleBody(httpx.AsyncByteStream):
    def __init__(self, transport):
        self.transport = transport

    async def __aiter__(self):
        owner = self.transport
        try:
            for byte in owner.raw:
                if owner.phase == "body" and not owner.release.is_set():
                    await owner.tick()
                yield bytes([byte])
        except asyncio.CancelledError:
            owner.body_cancelled.set()
            raise
        finally:
            owner.finished.set()

    async def aclose(self):
        owner = self.transport
        owner.response_close_attempted.set()
        if owner.stall_closure:
            await asyncio.sleep(60)
        owner.stream_closed.set()


class ManagedBlobAbsoluteDeadlineTests(unittest.TestCase):
    def test_slow_trickle_headers_and_sub_16k_body_cancel_and_close_within_absolute_budget(self):
        # The whole body is <16KiB: checking only the rechunked iterator output
        # cannot enforce this deadline. Releasing in finally bounds a failing
        # implementation too; that release is never counted as cancellation.
        raw = encode({"delivery": "test-only", "padding": "x" * 512})
        bootstrap = Bootstrap.parse(encode(
            bootstrap_document(raw) | {"connect_timeout_seconds": 1, "transfer_timeout_seconds": 1}))
        for phase in ("headers", "body"):
            with self.subTest(phase=phase):
                transport = TrickleTransport(bootstrap, raw, phase)
                credential = Mock()
                credential.get_token.return_value = SimpleNamespace(token="test-only-token")
                completed = threading.Event()
                outcomes = []
                with patch("azure.identity.ManagedIdentityCredential", return_value=credential), \
                        patch("httpx.AsyncHTTPTransport", return_value=transport), \
                        patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
                        patch("socket.socket.connect_ex", side_effect=AssertionError("network forbidden")), \
                        patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
                        patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
                    download = BundleDownload(bootstrap)

                    def acquire():
                        started = time.monotonic()
                        try:
                            outcomes.append(("success", download.fetch(), time.monotonic() - started))
                        except BaseException as error:
                            outcomes.append(("failure", error, time.monotonic() - started))
                        finally:
                            completed.set()

                    thread = threading.Thread(target=acquire, daemon=True)
                    thread.start()
                    try:
                        self.assertTrue(transport.started.wait(1), "HTTP acquisition never started")
                        self.assertTrue(completed.wait(2.0),
                                        "absolute 1s budget did not cancel the in-flight exchange")
                        self.assertEqual(len(outcomes), 1)
                        outcome, error, elapsed = outcomes[0]
                        self.assertEqual(outcome, "failure")
                        self.assertIsInstance(error, BootstrapError)
                        self.assertEqual(str(error), "managed-bundle-deadline")
                        self.assertLess(elapsed, 2.0)
                        self.assertTrue(transport.closed.wait(0.5), "HTTP client/pool leaked")
                        self.assertTrue(transport.cancelled.is_set())
                        if phase == "body":
                            self.assertTrue(transport.stream_closed.is_set())
                            self.assertTrue(transport.body_cancelled.is_set())
                            self.assertLess(transport.progress, len(raw),
                                            "deadline merely rejected an already consumed body")
                        else:
                            self.assertTrue(transport.header_cancelled.is_set())
                        progress = transport.progress
                        time.sleep(0.1)
                        self.assertEqual(transport.progress, progress,
                                         "acquisition continued running after deadline return")
                        self.assertEqual(transport.requests, 1, "deadline must not trigger a retry")
                    finally:
                        transport.release.set()
                        transport.cancelled.set()
                        completed.wait(5)
                        thread.join(5)
                        download.close()
                    self.assertFalse(thread.is_alive(), "test acquisition helper leaked")
                    credential.close.assert_called_once()

    def test_stalled_response_and_client_closure_are_bounded_both_attempted_and_fail_closed(self):
        raw = encode({"delivery": "test-only"})
        bootstrap = Bootstrap.parse(encode(
            bootstrap_document(raw) | {"connect_timeout_seconds": 1, "transfer_timeout_seconds": 1}))
        transport = TrickleTransport(bootstrap, raw, "invalid-version")
        transport.stall_closure = True
        original_handle = transport.handle_async_request

        async def invalid_response(request):
            response = await original_handle(request)
            response.headers["x-ms-version-id"] = "test-only-wrong-version"
            return response

        transport.handle_async_request = invalid_response
        credential = Mock()
        credential.get_token.return_value = SimpleNamespace(token="test-only-token")
        with patch("azure.identity.ManagedIdentityCredential", return_value=credential), \
                patch("httpx.AsyncHTTPTransport", return_value=transport), \
                patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
                patch("socket.socket.connect_ex", side_effect=AssertionError("network forbidden")), \
                patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
                patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
            download = BundleDownload(bootstrap)
            started = time.monotonic()
            try:
                with self.assertRaises(BootstrapError) as caught:
                    download.fetch()
            finally:
                download.close()
        self.assertEqual(str(caught.exception), "managed-bundle-closure-unavailable")
        self.assertLess(time.monotonic() - started, 3.0,
                        "separately bounded response/client cleanup exceeded its combined budget")
        self.assertTrue(transport.response_close_attempted.is_set())
        self.assertTrue(transport.client_close_attempted.is_set())
        self.assertEqual(transport.requests, 1)
        credential.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
