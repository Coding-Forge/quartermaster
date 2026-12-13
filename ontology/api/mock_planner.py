"""Deterministic synthetic responses for the opt-in local workspace; never inference."""

import asyncio
import json

from mock_planning import _QUESTION


QUESTION_TEMPLATE = "Which programs depend on DEMO-SUP-001?"


def mock_token_count(payload):
    """No tokenizer or model is present; byte bounds remain enforced by orchestration."""
    return 0


async def mock_transport(payload, *, connect_timeout, read_timeout):
    await asyncio.sleep(0)
    data = payload["input"]
    wire = {key: None for key in payload["text"]["format"]["schema"]["required"]}
    if "sources" in data:
        if len(data["sources"]) != 1:
            wire.update(outcome="clarification", message="Specify one admitted source; no source was selected.")
        else:
            wire.update(outcome="select_source", source_id=data["sources"][0]["source_id"])
    else:
        question = _QUESTION.fullmatch(data["question"])
        if question is None:
            raise ValueError("The deterministic mock requires the reviewed synthetic question shape.")
        wire.update(
            outcome="plan", operation="supplier_dependencies",
            source_id=data["selected_source_id"], supplier_id=question.group(1),
        )
    return {"status": "completed", "output": [{
        "type": "message", "role": "assistant", "status": "completed",
        "content": [{"type": "output_text", "text": json.dumps(wire)}],
    }]}
