from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from local_web import COOKIE, create_local_app
from pilot_client import ApiError, PilotError


TENANT = "11111111-1111-4111-8111-111111111111"
API = "22222222-2222-4222-8222-222222222222"
CLIENT = "33333333-3333-4333-8333-333333333333"
REQUEST = "44444444-4444-4444-8444-444444444444"
TOKEN = "synthetic-token-kept-only-in-python"
ORIGIN = "http://127.0.0.1:8766"
HEADERS = {"Origin": ORIGIN, "X-Quartermaster-Local": "1"}


class LocalWebTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        (root / "web/dist/assets").mkdir(parents=True)
        (root / "web/dist/index.html").write_text("<html>Local UI</html>")
        self.acquire = Mock(return_value=TOKEN)
        self.send = Mock(return_value={
            "request_id": REQUEST, "agent_version": "3", "answer": "Synthetic scoped answer.",
            "tool_result": {"authorized_program_scope": ["DEMO-PROG-001"]},
        })
        with patch("hosted.__file__", str(root / "hosted.py")):
            self.app = create_local_app(
                TENANT, CLIENT, API, acquire_token=self.acquire, send_question=self.send,
            )
        self.client = TestClient(self.app, base_url=ORIGIN)
        self.root = self.client.get("/")

    def login(self):
        return self.client.post("/local-session/login", headers=HEADERS)

    def ask(self, body=None, headers=None):
        return self.client.post(
            "/ask", json=body or {"question": "Synthetic question"},
            headers=HEADERS if headers is None else headers,
        )

    def test_native_login_keeps_token_out_of_browser_and_logs_out(self):
        self.assertEqual(self.root.status_code, 200)
        self.assertIn("HttpOnly", self.root.headers["set-cookie"])
        self.assertIn("SameSite=strict", self.root.headers["set-cookie"])
        self.assertEqual(self.client.get("/local-session").json(), {"authenticated": False})
        self.assertEqual(self.login().json(), {"authenticated": True})
        self.acquire.assert_called_once_with(TENANT, CLIENT, API)
        self.assertEqual(self.ask().status_code, 200)
        self.send.assert_called_once_with(TOKEN, "Synthetic question")
        for path in ("/", "/web-config", "/local-session"):
            self.assertNotIn(TOKEN, self.client.get(path).text)
        self.assertEqual(self.client.post("/local-session/logout", headers=HEADERS).json(), {"authenticated": False})
        self.assertEqual(self.ask().status_code, 401)
        self.send.assert_called_once()

    def test_host_csrf_and_cookie_are_required_before_native_login_or_api_calls(self):
        for headers in (
            {}, {"Origin": "https://untrusted.example", "X-Quartermaster-Local": "1"},
            {"Origin": ORIGIN}, HEADERS | {"Host": "untrusted.example"},
        ):
            with self.subTest(headers=headers):
                self.assertIn(self.client.post("/local-session/login", headers=headers).status_code, (400, 403))
                self.assertIn(self.ask(headers=headers).status_code, (400, 403))
        self.client.cookies.clear()
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.ask().status_code, 401)
        self.assertEqual(self.client.get("/local-session").status_code, 401)
        self.client.cookies.set(COOKIE, "forged")
        self.assertEqual(self.login().status_code, 401)
        self.acquire.assert_not_called()
        self.send.assert_not_called()

    def test_question_requires_native_session_even_if_browser_sends_a_token(self):
        response = self.ask(headers=HEADERS | {"Authorization": "Bearer browser-supplied-token"})
        self.assertEqual(response.status_code, 401)
        self.send.assert_not_called()

    def test_all_three_questions_forward_only_question_with_native_token(self):
        self.login()
        for question in (
            "Which programs are exposed if DEMO-SUP-001 slips 60 days as of 2026-12-01?",
            "Which sole-source parts on DEMO-PROG-001 reach EOL within 18 months of 2026-12-01?",
            "What drives DEMO-SUP-001's risk as of 2026-12-01?",
        ):
            with self.subTest(question=question):
                self.send.reset_mock()
                response = self.ask({"question": question})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["request_id"], REQUEST)
                self.send.assert_called_once_with(TOKEN, question)

    def test_browser_cannot_override_scope_version_or_destination(self):
        self.login()
        for body in (
            {"question": "test", "allowed_programs": ["DEMO-PROG-002"]},
            {"question": "test", "api_url": "https://untrusted.example"},
            {"question": "test", "agent_version": "1"},
            {"question": " "}, {"question": "x" * 4001},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.ask(body).status_code, 422)
        self.send.assert_not_called()

    def test_failed_login_is_redacted_and_cannot_reuse_previous_session(self):
        self.login()
        self.acquire.side_effect = RuntimeError("private identity-provider details " + TOKEN)
        response = self.login()
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("private", response.text)
        self.assertNotIn(TOKEN, response.text)
        self.assertEqual(self.ask().status_code, 401)
        self.send.assert_not_called()

    def test_upstream_rejection_clears_session_and_never_retries(self):
        self.login()
        self.send.side_effect = ApiError(401, "private upstream details")
        response = self.ask()
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.client.get("/local-session").json(), {"authenticated": False})
        self.assertEqual(self.ask().status_code, 401)
        self.send.assert_called_once()

    def test_upstream_failures_keep_only_safe_status_and_correlation(self):
        self.login()
        for status in (403, 429, 503, 302):
            with self.subTest(status=status):
                self.send.side_effect = ApiError(
                    status, f"private {TOKEN}. Request ID: {REQUEST}. No retry.",
                )
                response = self.ask()
                self.assertEqual(response.status_code, status if status != 302 else 502)
                self.assertIn(REQUEST, response.text)
                self.assertNotIn(TOKEN, response.text)
                self.assertNotIn("private", response.text)
        self.send.side_effect = PilotError("private network error")
        self.assertNotIn("private", self.ask().text)

    def test_version_mismatch_and_missing_evidence_are_rejected(self):
        self.login()
        for result in (
            {"request_id": REQUEST, "agent_version": "2", "answer": "wrong version", "tool_result": {}},
            {"request_id": REQUEST, "agent_version": "3", "answer": "missing evidence"},
        ):
            with self.subTest(result=result):
                self.send.return_value = result
                self.assertEqual(self.ask().status_code, 502)

    def test_guidance_without_evidence_is_valid_and_assisted_context_can_be_forwarded(self):
        self.login()
        self.send.return_value = {
            "request_id": REQUEST, "agent_version": "3", "status": "clarification",
            "answer": "Which supplier should I examine?", "tool_result": None,
        }
        self.assertEqual(self.ask().status_code, 200)
        self.assertEqual(self.ask({"question": "test", "snapshot_date": "2026-12-01"}).status_code, 422)
        with patch("hosted.__file__", str(Path(self.directory.name) / "hosted.py")):
            app = create_local_app(
                TENANT, CLIENT, API, acquire_token=self.acquire, send_question=self.send,
                expected_agent_version="4", assisted_questions=True,
            )
        client = TestClient(app, base_url=ORIGIN)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.post("/local-session/login", headers=HEADERS).status_code, 200)
        self.send.return_value["agent_version"] = "4"
        context = [{"role": "user", "content": "Supplier indicators"}]
        result = client.post("/ask", headers=HEADERS, json={
            "question": "DEMO-SUP-001", "clarification_context": context,
        })
        self.assertEqual(result.status_code, 200)
        self.send.assert_called_with(
            TOKEN, "DEMO-SUP-001", snapshot_date="2026-12-01", clarification_context=context,
        )
        self.assertTrue(client.get("/web-config").json()["assisted_questions"])

    def test_concurrent_login_question_and_logout_cannot_switch_identity(self):
        self.login()
        started, release = Event(), Event()
        self.addCleanup(release.set)

        def delayed(*args):
            started.set()
            release.wait(5)
            return self.send.return_value

        self.send.side_effect = delayed
        responses = []
        thread = Thread(target=lambda: responses.append(self.ask()))
        thread.start()
        try:
            self.assertTrue(started.wait(5))
            self.assertEqual(self.ask().status_code, 429)
            self.assertEqual(self.login().status_code, 429)
            self.assertEqual(self.client.post("/local-session/logout", headers=HEADERS).status_code, 429)
        finally:
            release.set()
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(responses[0].status_code, 200)
        self.send.assert_called_once()

    def test_invalid_startup_configuration_fails_before_network_calls(self):
        for overrides in (
            {"port": 80}, {"expected_agent_version": "latest"},
            {"default_snapshot": "20261201"}, {"default_snapshot": None},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(PilotError):
                create_local_app(TENANT, CLIENT, API, **overrides)
        with self.assertRaises(PilotError):
            create_local_app(TENANT, None, API)
        self.acquire.assert_not_called()
        self.send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
