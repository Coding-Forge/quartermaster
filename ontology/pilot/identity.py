"""Bounded Government JWT verification and explicit certificate-only delegation."""

import json
import math
import threading
import time
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import jwt

_REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPOSITORY / "foundry/service"))
sys.path.insert(0, str(_REPOSITORY / "foundry/tools"))

from delegated_identity import (
    CallerNotApproved, CredentialUnavailable, DelegationUnavailable, InvalidAssertion,
    ReauthenticationRequired, exchange_token, validate_assertion,
)
from delegated_probe import vault_certificate_credential
from pilot.contracts import PilotError, decode_json


class GovernmentKeys:
    def __init__(self, tenant_id: str):
        self.url = f"https://login.microsoftonline.us/{tenant_id}/discovery/v2.0/keys"
        self._keys = {}
        self._expires = 0.0
        self._lock = threading.Lock()

    def _refresh(self):
        try:
            with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
                with client.stream("GET", self.url) as response:
                    if response.status_code != 200:
                        raise ValueError()
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        data.extend(chunk)
                        if len(data) > 262144:
                            raise ValueError()
            payload = decode_json(bytes(data), 262144)
            keys = payload["keys"]
            if not isinstance(keys, list) or not 1 <= len(keys) <= 32:
                raise ValueError()
            accepted = {}
            for key in keys:
                if key.get("kty") != "RSA" or key.get("use", "sig") != "sig":
                    continue
                kid = key["kid"]
                if not isinstance(kid, str) or not 1 <= len(kid) <= 256 or kid in accepted:
                    raise ValueError()
                if key.get("alg", "RS256") != "RS256":
                    continue
                parsed = jwt.PyJWK.from_dict(key, algorithm="RS256")
                if parsed.key.key_size < 2048:
                    raise ValueError()
                accepted[kid] = parsed
            if not accepted:
                raise ValueError()
            self._keys, self._expires = accepted, time.monotonic() + 300
        except Exception:
            raise PilotError(503, "identity-unavailable") from None

    def get_signing_key_from_jwt(self, assertion):
        try:
            header = jwt.get_unverified_header(assertion)
            kid = header["kid"]
            if (header.get("alg") != "RS256" or not isinstance(kid, str)
                    or not 1 <= len(kid) <= 256 or "crit" in header):
                raise ValueError()
        except (ValueError, KeyError, jwt.PyJWTError):
            raise InvalidAssertion() from None
        with self._lock:
            refreshed = False
            if time.monotonic() >= self._expires:
                self._refresh()
                refreshed = True
            if kid not in self._keys and not refreshed:
                self._refresh()
            if kid not in self._keys:
                raise InvalidAssertion()
            return self._keys[kid]


class Identity:
    def __init__(self, settings):
        self.settings = settings
        self.keys = GovernmentKeys(settings.tenant_id)
        self.validation_settings = SimpleNamespace(
            tenant_id=settings.tenant_id, api_client_id=settings.api_client_id,
            allowed_client_ids=tuple(settings.spa_client_ids),
            allowed_user_ids=tuple(a.oid for a in settings.admission),
        )

    def authenticate(self, authorization: str):
        if (not isinstance(authorization, str) or not authorization.startswith("Bearer ")
                or not 1 <= len(authorization[7:]) <= 16384
                or any(c.isspace() for c in authorization[7:])):
            raise PilotError(401, "authentication-required")
        assertion = authorization[7:]
        try:
            # Additional numeric-date typing is required beyond the shared helper.
            parts = assertion.split(".")
            if len(parts) != 3:
                raise InvalidAssertion()
            decode_json(jwt.utils.base64url_decode(parts[0]), 16384)
            untrusted = decode_json(jwt.utils.base64url_decode(parts[1]), 16384)
            if not isinstance(untrusted, dict):
                raise InvalidAssertion()
            if any(type(untrusted.get(k)) not in (int, float)
                   or not math.isfinite(untrusted[k]) for k in ("exp", "nbf", "iat")):
                raise InvalidAssertion()
            caller = validate_assertion(assertion, self.validation_settings, self.keys)
        except CallerNotApproved:
            raise PilotError(403, "access-denied") from None
        except (InvalidAssertion, jwt.PyJWTError, ValueError, TypeError, OverflowError):
            raise PilotError(401, "token-invalid") from None
        except PilotError as error:
            if error.code == "identity-unavailable":
                raise
            raise PilotError(401, "token-invalid") from None
        admission = self.settings.subject(caller.object_id)
        if admission is None:
            raise PilotError(403, "access-denied")
        return caller, admission

    def sql_token(self, caller):
        try:
            credential = vault_certificate_credential(self.settings)
            try:
                return exchange_token(caller, self.settings, credential)
            finally:
                credential.clear()
        except ReauthenticationRequired:
            raise PilotError(401, "reauthentication-required") from None
        except DelegationUnavailable:
            raise PilotError(403, "delegation-denied") from None
        except Exception:
            raise PilotError(503, "identity-unavailable") from None
