"""Synthetic-only fixtures shared by the independent pilot tests."""

import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch


ONTOLOGY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY.parent / "foundry/service"))
sys.path.insert(0, str(ONTOLOGY.parent / "foundry/tools"))

TENANT = "11111111-1111-1111-1111-111111111111"
API = "22222222-2222-2222-2222-222222222222"
SPA = "33333333-3333-3333-3333-333333333333"
EDITOR = "44444444-4444-4444-4444-444444444444"
REVIEWER = "55555555-5555-5555-5555-555555555555"
REQUEST = "66666666-6666-4666-8666-666666666666"


def wire(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def configuration():
    admission = [
        {"tenant_id": TENANT, "oid": EDITOR, "person_ref": "synthetic-editor",
         "catalogs": {"supply-chain": ["editor"]}, "use_case_ids": ["dependencies"]},
        {"tenant_id": TENANT, "oid": REVIEWER, "person_ref": "synthetic-reviewer",
         "catalogs": {"supply-chain": ["reviewer", "publisher"]},
         "use_case_ids": ["dependencies"]},
    ]
    return {
        "enabled": True, "public_origin": "https://pilot.invalid",
        "trusted_proxy_cidrs": [], "tenant_id": TENANT, "api_client_id": API,
        "spa_client_ids": [SPA], "web_client_id": SPA,
        "certificate_secret_url":
            "https://synthetic-vault.vault.usgovcloudapi.net/secrets/pilot-cert/" + "a" * 32,
        "sql_server": "synthetic.high-database.fabric.microsoft.us",
        "sql_database": "SyntheticPilot", "sql_schema": "ontology_pilot_synthetic",
        "allowed_sql_targets": [
            ("synthetic.high-database.fabric.microsoft.us", "SyntheticPilot")],
        "schema_sha256": hashlib.sha256(
            (ONTOLOGY / "contracts/catalog.schema.json").read_bytes()).hexdigest(),
        "validator_sha256": hashlib.sha256(
            (ONTOLOGY / "contracts/validate.py").read_bytes()).hexdigest(),
        "migration_sha256": "b" * 64,
        "admission_sha256": hashlib.sha256(wire(admission)).hexdigest(),
        "admission": admission, "target_qualified": True,
        "target_qualification_ref": "synthetic-offline-owner-assertion",
    }


def block_external_io(case):
    """In-process ASGI is allowed; real sockets, DNS and CLI credentials are not."""
    for target in ("socket.socket.connect", "socket.create_connection", "socket.getaddrinfo",
                   "subprocess.run", "subprocess.Popen"):
        case.enterContext(patch(target, side_effect=AssertionError(
            "External I/O forbidden in synthetic pilot tests")))
