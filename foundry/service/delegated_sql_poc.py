"""Local certificate-backed Government OBO probe; not a hosted API or query tool."""

import argparse
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys
from uuid import UUID

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
import msal
import pyodbc

from pilot_client import acquire_access_token, PilotError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from exposure import connect_with_token


SQL_SCOPE = "https://database.usgovcloudapi.net/.default"
SNAPSHOT = date(2026, 12, 1)
IDENTITY_QUERY = "SELECT SUSER_SNAME() AS login_name, USER_NAME() AS database_user"
EVIDENCE_QUERY = (
    "SELECT TOP (10) [ProgramId], COUNT_BIG(*) AS evidence_rows "
    "FROM [dbo].[qm_gold_exposure_evidence] "
    "WHERE [IsSynthetic] = 1 AND [AsOfDate] = ? "
    "GROUP BY [ProgramId] ORDER BY [ProgramId]"
)
VIEW_EVIDENCE_QUERY = EVIDENCE_QUERY.replace(
    "[qm_gold_exposure_evidence]", "[qm_poc_program_001_exposure]",
)


class ProbeError(ValueError):
    pass


def canonical_guid(value):
    if not isinstance(value, str) or str(UUID(value)) != value.lower():
        raise ValueError("Expected a canonical GUID.")
    return value.lower()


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


@dataclass(frozen=True)
class Caller:
    object_id: str
    assertion: str = field(repr=False)


def validate_assertion(assertion, settings, signing_keys):
    if not isinstance(assertion, str) or not 1 <= len(assertion) <= 16384:
        raise ProbeError("API token validation failed.")
    try:
        key = signing_keys.get_signing_key_from_jwt(assertion).key
        claims = jwt.decode(
            assertion, key, algorithms=["RS256"], audience=settings.api_client_id,
            issuer=f"https://login.microsoftonline.us/{settings.tenant_id}/v2.0",
            leeway=30,
            options={
                "strict_aud": True,
                "require": ["exp", "nbf", "iat", "aud", "iss", "tid", "oid", "azp", "scp", "ver"],
            },
        )
        if (
            claims["ver"] != "2.0"
            or canonical_guid(claims["tid"]) != settings.tenant_id
            or canonical_guid(claims["azp"]) != settings.native_client_id
            or not isinstance(claims["scp"], str)
            or "access_as_user" not in claims["scp"].split()
        ):
            raise ValueError("Invalid delegated caller.")
        subject = canonical_guid(claims["oid"])
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise ProbeError("API token validation failed.") from None
    if subject not in settings.allowed_user_ids:
        raise ProbeError("This user is not approved for the local probe.")
    return Caller(subject, assertion)


def certificate_credential(settings):
    path = settings.private_key_path
    info = path.stat()
    if os.name == "posix" and (
        info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077
    ):
        raise ProbeError("The private key must be owner-only (chmod 600).")
    key_text = path.read_text()
    key = serialization.load_pem_private_key(key_text.encode(), password=None)
    certificate = x509.load_pem_x509_certificate(settings.certificate_path.read_bytes())
    now = datetime.now(timezone.utc)
    if not (
        isinstance(key, rsa.RSAPrivateKey) and key.key_size >= 2048
        and certificate.not_valid_before_utc <= now < certificate.not_valid_after_utc
        and key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo,
        ) == certificate.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    ):
        raise ProbeError("A valid matching RSA certificate and private key are required.")
    return {"private_key": key_text, "thumbprint": certificate.fingerprint(hashes.SHA1()).hex()}


def exchange_token(caller, settings, credential):
    # Each invocation owns its confidential client and in-memory token cache.
    client = msal.ConfidentialClientApplication(
        settings.api_client_id, client_credential=credential,
        authority=f"https://login.microsoftonline.us/{settings.tenant_id}",
        token_cache=msal.TokenCache(), timeout=30, enable_pii_log=False,
    )
    result = client.acquire_token_on_behalf_of(
        user_assertion=caller.assertion, scopes=[SQL_SCOPE],
    )
    token = result.get("access_token")
    if not isinstance(token, str) or not token or result.get("token_type", "").lower() != "bearer":
        if result.get("error") in ("interaction_required", "invalid_grant", "consent_required"):
            raise ProbeError("Delegation requires consent or interactive reauthentication; no SQL request sent.")
        raise ProbeError("Delegated SQL token acquisition failed; no SQL request sent.")
    return token


def sql_error_codes(error):
    state = error.args[0] if error.args else None
    state = state if isinstance(state, str) and re.fullmatch(r"[A-Z0-9]{5}", state) else "unknown"
    messages = " ".join(value[:16000] for value in error.args[1:] if isinstance(value, str))
    codes = sorted(set(re.findall(r"\((-?[0-9]{1,10})\)", messages)))[:10]
    return state, codes


def read_sql_identity_and_evidence(sql_token, *, restricted_view=False):
    # This standalone process disables ODBC pooling before its first connection.
    pyodbc.pooling = False
    connection = connect_with_token(sql_token)
    try:
        connection.timeout = 15
        cursor = connection.cursor()
        try:
            cursor.execute(IDENTITY_QUERY)
            identity = cursor.fetchone()
            if identity is None or any(not isinstance(value, str) for value in identity):
                raise ProbeError("SQL did not return a usable caller identity.")
            cursor.execute(VIEW_EVIDENCE_QUERY if restricted_view else EVIDENCE_QUERY, SNAPSHOT)
            rows = cursor.fetchmany(11)
            if len(rows) > 10 or any(
                len(row) != 2 or not isinstance(row[0], str)
                or not re.fullmatch(r"DEMO-PROG-[0-9]{3,8}", row[0])
                or type(row[1]) is not int or row[1] < 0
                for row in rows
            ):
                raise ProbeError("SQL evidence was outside the fixed synthetic probe contract.")
            if restricted_view:
                if len(rows) != 1 or rows[0][0] != "DEMO-PROG-001" or rows[0][1] == 0:
                    raise ProbeError("The restricted view did not return the expected Program 001-only evidence.")
                try:
                    cursor.execute(EVIDENCE_QUERY, SNAPSHOT)
                    cursor.fetchmany(1)
                except pyodbc.Error as error:
                    state, codes = sql_error_codes(error)
                    if state != "42000" or not {"229", "373"}.intersection(codes):
                        raise
                else:
                    raise ProbeError("Direct table access unexpectedly succeeded; limited-access acceptance failed.")
            return {
                "sql_login": identity[0], "sql_database_user": identity[1],
                "snapshot": SNAPSHOT.isoformat(),
                "synthetic_program_counts": [
                    {"program_id": row[0], "evidence_rows": row[1]} for row in rows
                ],
                "source": "dbo.qm_poc_program_001_exposure" if restricted_view else "dbo.qm_gold_exposure_evidence",
                "direct_table_access": "denied" if restricted_view else "permitted",
                "limit": "At most 10 programs; not a full permission inventory or program restriction.",
            }
        finally:
            cursor.close()
    finally:
        connection.close()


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
