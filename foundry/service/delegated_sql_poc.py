"""Local certificate-backed Government OBO probe; not a hosted API or query tool."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import sys
import jwt
import msal
import pyodbc

from pilot_client import acquire_access_token, PilotError
from delegated_identity import (
    Caller, EVIDENCE_QUERY, IDENTITY_QUERY, ProbeError, SNAPSHOT, SQL_SCOPE,
    VIEW_EVIDENCE_QUERY, canonical_guid, exchange_token,
    parse_certificate_credential, query_identity_and_evidence, sql_error_codes,
    validate_assertion,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from exposure import connect_with_token


@dataclass(frozen=True)
class Settings:
    tenant_id: str
    api_client_id: str
    native_client_id: str
    allowed_user_ids: tuple
    sql_server: str
    sql_database: str
    certificate_path: Path
    private_key_path: Path

    @property
    def allowed_client_ids(self):
        return (self.native_client_id,)

    def __post_init__(self):
        for name in ("tenant_id", "api_client_id", "native_client_id"):
            object.__setattr__(self, name, canonical_guid(getattr(self, name)))
        if self.api_client_id == self.native_client_id:
            raise ValueError("Use separate API and native-client registrations.")
        if not isinstance(self.allowed_user_ids, tuple) or not self.allowed_user_ids:
            raise ValueError("Explicitly approve test users in private configuration.")
        object.__setattr__(self, "allowed_user_ids", tuple(
            canonical_guid(value) for value in self.allowed_user_ids
        ))
        if not isinstance(self.sql_server, str) or not re.fullmatch(
            r"[A-Za-z0-9-]+\.high-datawarehouse\.fabric\.microsoft\.us", self.sql_server,
            re.IGNORECASE,
        ):
            raise ValueError("Expected a GCC High SQL endpoint.")
        if not isinstance(self.sql_database, str) or not 1 <= len(self.sql_database.strip()) <= 128:
            raise ValueError("Configure one SQL database.")
        if any(ord(char) < 32 for char in self.sql_database):
            raise ValueError("Invalid SQL database.")

    @classmethod
    def load(cls, filename):
        filename = Path(filename).resolve()
        config = json.loads(filename.read_text())
        config["allowed_user_ids"] = tuple(config["allowed_user_ids"])
        for name in ("certificate_path", "private_key_path"):
            config[name] = filename.parent / config[name]
        return cls(**config)


def certificate_credential(settings):
    path = settings.private_key_path
    info = path.stat()
    if os.name == "posix" and (
        info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077
    ):
        raise ProbeError("The private key must be owner-only (chmod 600).")
    return parse_certificate_credential(path.read_text(), settings.certificate_path.read_bytes())


def read_sql_identity_and_evidence(sql_token, *, restricted_view=False):
    # This standalone process disables ODBC pooling before its first connection.
    pyodbc.pooling = False
    return query_identity_and_evidence(
        connect_with_token(sql_token), restricted_view=restricted_view,
    )


def run_probe(settings, *, restricted_view=False):
    try:
        credential = certificate_credential(settings)
    except (OSError, ValueError, TypeError):
        raise ProbeError("Certificate setup failed; check the matching files, expiry and owner-only key permissions.") from None
    print("Sign in to the dedicated probe client. No website settings will change.", flush=True)
    try:
        assertion = acquire_access_token(
            settings.tenant_id, settings.native_client_id, settings.api_client_id,
        )
    except (PilotError, ValueError, OSError):
        raise ProbeError("Interactive API sign-in failed; no SQL request sent.") from None
    try:
        keys = jwt.PyJWKClient(
            f"https://login.microsoftonline.us/{settings.tenant_id}/discovery/v2.0/keys",
            timeout=30,
        )
        caller = validate_assertion(assertion, settings, keys)
        print(f"API caller signature and admission validated ({caller.object_id}).", flush=True)
        sql_token = exchange_token(caller, settings, credential)
        print("Delegated SQL token acquired through OBO.", flush=True)
    except ProbeError:
        raise
    except Exception:
        raise ProbeError("Delegation failed; no SQL request sent. Check consent, certificate and sign-in policy.") from None
    os.environ["QUARTERMASTER_SQL_SERVER"] = settings.sql_server
    os.environ["QUARTERMASTER_SQL_DATABASE"] = settings.sql_database
    try:
        result = read_sql_identity_and_evidence(sql_token, restricted_view=restricted_view)
    except ProbeError:
        raise
    except pyodbc.Error as error:
        state, codes = sql_error_codes(error)
        raise ProbeError(
            f"Delegated SQL probe failed (sqlstate={state}, native_codes={','.join(codes) or 'none'}). "
            "Check this user's item/SQL access and endpoint availability; no identity fallback was attempted."
        ) from None
    except Exception:
        raise ProbeError("Delegated SQL probe failed. Check this user's item/SQL access and endpoint availability; no identity fallback was attempted.") from None
    return {
        "validated_caller_object_id": caller.object_id,
        "authentication": "Government Entra certificate-backed OBO; no service-identity fallback",
        **result,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="Private operator JSON; never upload or commit.")
    parser.add_argument(
        "--restricted-view", action="store_true",
        help="Test the preapproved Program 001 view and require direct table permission denial.",
    )
    args = parser.parse_args(argv)
    try:
        settings = Settings.load(args.config)
        result = run_probe(settings, restricted_view=args.restricted_view)
    except ProbeError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (ValueError, KeyError, TypeError, OSError):
        print("Invalid private probe configuration.", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
