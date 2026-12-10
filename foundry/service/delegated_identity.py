"""Shared Government delegated-identity primitives; no credential fallback."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import re
from uuid import UUID

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
import msal
import pyodbc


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


class InvalidAssertion(ProbeError):
    pass


class CallerNotApproved(ProbeError):
    pass


class ReauthenticationRequired(ProbeError):
    pass


class CredentialUnavailable(ProbeError):
    pass


class DelegationUnavailable(ProbeError):
    pass


def canonical_guid(value):
    if not isinstance(value, str) or str(UUID(value)) != value.lower():
        raise ValueError("Expected a canonical GUID.")
    return value.lower()


@dataclass(frozen=True)
class Caller:
    object_id: str
    assertion: str = field(repr=False)


def validate_assertion(assertion, settings, signing_keys):
    if not isinstance(assertion, str) or not 1 <= len(assertion) <= 16384:
        raise InvalidAssertion("API token validation failed.")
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
            or canonical_guid(claims["azp"]) not in settings.allowed_client_ids
            or not isinstance(claims["scp"], str)
            or "access_as_user" not in claims["scp"].split()
        ):
            raise ValueError("Invalid delegated caller.")
        subject = canonical_guid(claims["oid"])
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise InvalidAssertion("API token validation failed.") from None
    if subject not in settings.allowed_user_ids:
        raise CallerNotApproved("This user is not approved for the delegated probe.")
    return Caller(subject, assertion)


def parse_certificate_credential(key_text, certificate_pem):
    key = serialization.load_pem_private_key(key_text.encode(), password=None)
    certificate = x509.load_pem_x509_certificate(certificate_pem)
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
    token_type = result.get("token_type")
    if not isinstance(token, str) or not token or not isinstance(token_type, str) or token_type.lower() != "bearer":
        if result.get("error") in ("interaction_required", "invalid_grant", "consent_required"):
            raise ReauthenticationRequired("Delegation requires consent or interactive reauthentication; no SQL request sent.")
        raise DelegationUnavailable("Delegated SQL token acquisition failed; no SQL request sent.")
    return token


def sql_error_codes(error):
    state = error.args[0] if error.args else None
    state = state if isinstance(state, str) and re.fullmatch(r"[A-Z0-9]{5}", state) else "unknown"
    messages = " ".join(value[:16000] for value in error.args[1:] if isinstance(value, str))
    codes = sorted(set(re.findall(r"\((-?[0-9]{1,10})\)", messages)))[:10]
    return state, codes


def query_identity_and_evidence(connection, *, restricted_view=False):
    try:
        connection.timeout = 15
        cursor = connection.cursor()
        try:
            cursor.execute(IDENTITY_QUERY)
            identity = cursor.fetchone()
            if identity is None or len(identity) != 2 or any(
                not isinstance(value, str) or not 1 <= len(value) <= 256 for value in identity
            ):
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
