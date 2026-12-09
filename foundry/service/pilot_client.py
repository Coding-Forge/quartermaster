"""Browser-authenticated synthetic check or interactive Q&A against the pilot."""

import argparse
import base64
from datetime import date
import json
import os
import shutil
import ssl
import subprocess
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from uuid import UUID
import webbrowser

import msal


API_URL = "https://quartermaster-api-app.azurewebsites.us/ask"
QUESTION = (
    "Which programs are exposed if DEMO-SUP-001 slips 60 days? "
    "Use the snapshot 2026-12-01."
)
MAX_RESPONSE_BYTES = 131072


class PilotError(ValueError):
    pass


class ApiError(PilotError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def canonical_guid(value):
    try:
        parsed = str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise PilotError("Tenant, API and pilot client IDs must be GUIDs.") from None
    if parsed != value.lower():
        raise PilotError("Tenant, API and pilot client IDs must be canonical GUIDs.")
    return parsed


class WindowsDefaultBrowser(webbrowser.BaseBrowser):
    def open(self, url, new=0, autoraise=True):
        command = "Start-Process -FilePath '" + url.replace("'", "''") + "'"
        encoded = base64.b64encode(command.encode("utf-16-le")).decode("ascii")
        try:
            return subprocess.run([
                self.name, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded,
            ], check=False).returncode == 0
        except OSError:
            return False


def configure_browser():
    launcher = shutil.which("powershell.exe") if os.name == "posix" else None
    if launcher:
        webbrowser.register(
            "quartermaster-windows", None,
            WindowsDefaultBrowser(launcher), preferred=True,
        )


def acquire_access_token(tenant_id, client_id, api_client_id):
    tenant_id, client_id, api_client_id = map(
        canonical_guid, (tenant_id, client_id, api_client_id),
    )
    configure_browser()
    app = msal.PublicClientApplication(
        client_id, authority=f"https://login.microsoftonline.us/{tenant_id}",
    )
    result = app.acquire_token_interactive(
        scopes=[f"api://{api_client_id}/access_as_user"],
        prompt="select_account", timeout=300,
    )
    token = result.get("access_token")
    if not isinstance(token, str) or not token:
        raise PilotError("Sign-in did not return an access token. No API request was sent.")
    return token


def ask_api(token, question=QUESTION, *, snapshot_date=None, clarification_context=()):
    if not isinstance(question, str) or not question.strip() or len(question) > 4000:
        raise PilotError("Enter a nonblank question of at most 4,000 characters.")
    body = {"question": question}
    if snapshot_date is not None:
        try:
            if date.fromisoformat(snapshot_date).isoformat() != snapshot_date:
                raise ValueError()
        except (ValueError, TypeError):
            raise PilotError("Snapshot must be YYYY-MM-DD.") from None
        body["snapshot_date"] = snapshot_date
    if clarification_context:
        if (
            not isinstance(clarification_context, (list, tuple)) or len(clarification_context) > 6
            or any(
                not isinstance(turn, dict) or set(turn) != {"role", "content"}
                or turn["role"] not in ("user", "assistant")
                or not isinstance(turn["content"], str) or not 1 <= len(turn["content"]) <= 4000
                for turn in clarification_context
            )
        ):
            raise PilotError("Invalid clarification context.")
        body["clarification_context"] = list(clarification_context)
    opener = build_opener(
        HTTPSHandler(context=ssl.create_default_context()), NoRedirect(),
    )
    request = Request(
        API_URL, data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(request, timeout=180) as response:
            if response.status != 200:
                raise ApiError(response.status, f"API returned HTTP {response.status}.")
            data = response.read(MAX_RESPONSE_BYTES + 1)
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip()
            if len(data) > MAX_RESPONSE_BYTES or content_type.lower() != "application/json":
                raise PilotError("API returned an oversized or non-JSON response.")
    except HTTPError as error:
        status = error.code
        with error:
            body = error.read(4096)
        correlation = ""
        try:
            detail = json.loads(body)["detail"]
            request_id = str(UUID(detail.rsplit("Request ID: ", 1)[1]))
            correlation = f" Request ID: {request_id}."
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            pass
        raise ApiError(
            status,
            f"API returned HTTP {status}.{correlation} No automatic retry was made."
        ) from None
    except (URLError, TimeoutError, OSError):
        raise PilotError("API connection failed. Check HTTPS connectivity and your IP restriction.") from None
    try:
        return json.loads(data)
    except (ValueError, UnicodeError):
        raise PilotError("API returned invalid JSON.") from None


def validate_result(payload, expected_agent_version="1"):
    try:
        tool = payload["tool_result"]
        programs = tool["programs"]
        request_id = str(UUID(payload["request_id"]))
        valid = (
            payload["agent_version"] == expected_agent_version
            and isinstance(payload["answer"], str) and bool(payload["answer"])
            and tool["status"] == "ok"
            and tool["supplier_id"] == "DEMO-SUP-001"
            and tool["as_of_date"] == "2026-12-01"
            and tool["hypothetical_delay_days"] == 60
            and tool["schedule_impact_calculated"] is False
            and tool["authorized_program_scope"] == ["DEMO-PROG-001"]
            and [program["program_id"] for program in programs] == ["DEMO-PROG-001"]
            and [row["bom_id"] for row in programs[0]["evidence"]] == ["DEMO-BOM-001"]
            and "DEMO-PROG-002" not in json.dumps(payload)
        )
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        raise PilotError("API response did not contain the expected scoped evidence.") from None
    if not valid:
        raise PilotError("API response did not match the Program 001-only synthetic check.")
    return request_id


def validate_answer(payload, expected_agent_version="1"):
    try:
        request_id = str(UUID(payload["request_id"]))
        valid = (
            payload["agent_version"] == expected_agent_version
            and isinstance(payload["answer"], str) and bool(payload["answer"].strip())
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        raise PilotError("API response did not contain a valid answer and request ID.") from None
    if not valid:
        raise PilotError(f"API response did not contain a valid version {expected_agent_version} answer.")
    return request_id


def interactive_session(token, expected_agent_version="1"):
    help_text = (
        "For synthetic supplier exposure, include supplier ID, snapshot date, and delay days.\n"
        f"Example: {QUESTION}\n"
        "Each question is independent; previous questions are not remembered.\n"
        "Program access remains server-controlled. Each question can incur model charges.\n"
        "Use /help for this message; /exit or /quit to leave."
    )
    if expected_agent_version != "1":
        help_text += (
            "\nUpgraded agent: for sole-source EOL questions, include program ID, horizon months, "
            "and snapshot date.\n"
            "Example: Which sole-source parts on DEMO-PROG-001 reach end of life within "
            "18 months of 2026-12-01?"
        )
    else:
        help_text += "\nAgent version 1 supports supplier exposure only, not date-horizon EOL queries."
    print(help_text)
    while True:
        try:
            question = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            return 0
        if question.lower() in ("/exit", "/quit"):
            print("Session ended.")
            return 0
        if not question:
            continue
        if question.lower() == "/help":
            print(help_text)
            continue
        try:
            if len(question) > 4000:
                raise PilotError("Enter a question of at most 4,000 characters.")
            print("Asking Quartermaster...", flush=True)
            payload = ask_api(token, question)
            request_id = validate_answer(payload, expected_agent_version)
        except ApiError as error:
            print(str(error), file=sys.stderr)
            if error.status == 401:
                print("Sign-in is no longer accepted. Rerun the command to sign in again.", file=sys.stderr)
                return 1
            continue
        except PilotError as error:
            print(str(error), file=sys.stderr)
            continue
        print(f"\nQuartermaster> {payload['answer']}")
        print(f"Request ID: {request_id}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant-id", default=os.environ.get("AZURE_GOV_TENANT_ID"))
    parser.add_argument(
        "--api-client-id", default=os.environ.get(
            "QUARTERMASTER_API_CLIENT_ID", os.environ.get("QUARTERMASTER_CLIENT_ID"),
        ),
    )
    parser.add_argument("--client-id", default=os.environ.get("QUARTERMASTER_PILOT_CLIENT_ID"))
    parser.add_argument(
        "--expected-agent-version", default="1",
        help="Expected server-managed agent version; this does not select or deploy a version.",
    )
    parser.add_argument(
        "--interactive", action="store_true",
        help="Sign in once and ask independent supported synthetic questions.",
    )
    args = parser.parse_args(argv)
    if not args.expected_agent_version.isascii() or not args.expected_agent_version.isdigit():
        parser.error("--expected-agent-version must be a numeric version.")
    try:
        print("Opening Government browser sign-in. Tokens stay in memory.", flush=True)
        token = acquire_access_token(args.tenant_id, args.client_id, args.api_client_id)
        if args.interactive:
            return interactive_session(token, args.expected_agent_version)
        payload = ask_api(token)
        request_id = validate_result(payload, args.expected_agent_version)
    except PilotError as error:
        print(str(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled. No automatic retry was made.", file=sys.stderr)
        return 130
    except Exception as error:
        print(f"Pilot check failed ({type(error).__name__}); credentials are not logged.", file=sys.stderr)
        return 1
    print(f"PASS: Program 001 only, BOM 001, no calculated schedule impact. Request ID: {request_id}")
    print(payload["answer"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
