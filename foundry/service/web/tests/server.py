"""Loopback-only browser test fixture; never included in the container."""

from pathlib import Path
import sys

import jwt

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hosted import Settings, create_app
from local_web import create_local_app


class RejectSigningKeys:
    def get_signing_key_from_jwt(self, token):
        raise jwt.InvalidTokenError("Browser fixture does not accept real tokens.")


def no_backend(*args):
    raise RuntimeError("Browser fixture has no SQL or Foundry backend.")


app = create_app(
    Settings(
        "11111111-1111-4111-8111-111111111111",
        "22222222-2222-4222-8222-222222222222",
        ("33333333-3333-4333-8333-333333333333",),
        {"44444444-4444-4444-8444-444444444444": ["DEMO-PROG-001"]},
    ),
    signing_keys=RejectSigningKeys(),
    answer_question=no_backend,
)


def local_answer(token, question):
    if token != "synthetic-native-token-only-in-python":
        raise ValueError("Unexpected test token.")
    if "end of life" in question:
        tool = "get_obsolescence_exposure"
    elif "risk as of" in question:
        tool = "get_supplier_risk_drivers"
    else:
        tool = "get_program_exposure"
    return {
        "request_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "agent_version": "3",
        "answer": f"Synthetic fixture answer from {tool}.",
        "tool_result": {"tool_name": tool, "authorized_program_scope": ["DEMO-PROG-001"]},
    }


local_app = create_local_app(
    "11111111-1111-4111-8111-111111111111",
    "33333333-3333-4333-8333-333333333333",
    "22222222-2222-4222-8222-222222222222",
    port=8767,
    acquire_token=lambda *args: "synthetic-native-token-only-in-python",
    send_question=local_answer,
)
