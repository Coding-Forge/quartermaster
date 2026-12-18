"""Bounded HMAC continuations. Keys/clock/retention are explicitly injected."""

import base64
import hashlib
import hmac
import re
from typing import Callable

from managed_canonical import ManagedError, canonical, decode, require


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    require(type(text) is str and re.fullmatch(r"[A-Za-z0-9_-]+", text) is not None,
            "invalid-cursor", 400)
    try:
        raw = base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)
    except ValueError:
        require(False, "invalid-cursor", 400)
    require(_b64(raw) == text, "invalid-cursor", 400)
    return raw


class CursorProtector:
    def __init__(self, *, keys: dict[str, bytes], active_key: str,
                 now: Callable[[], int], retention_seconds: int):
        require(type(retention_seconds) is int and retention_seconds >= 0,
                "cursor-configuration-invalid")
        require(active_key in keys and all(
            type(k) is str and re.fullmatch(r"[a-z0-9-]{1,32}", k) is not None
            and type(v) is bytes and len(v) >= 32 for k, v in keys.items()
        ), "cursor-configuration-invalid")
        self._keys, self._active = dict(keys), active_key
        self._now, self._retention = now, retention_seconds

    def issue(self, binding: dict, *, last_key: str, limit: int,
              checkpoint_retained_until: int) -> str | None:
        if self._retention == 0:
            return None
        now = self._now()
        expiry = min(now + self._retention, checkpoint_retained_until)
        require(type(now) is int and type(expiry) is int and expiry > now,
                "selection-stale", 409)
        state = {"v": 1, "kid": self._active, "expires": expiry, "binding": binding,
                 "last_key": last_key, "limit": limit}
        raw = canonical(state, 2048)
        mac = hmac.new(self._keys[self._active], b"ontology.cursor.v1\x00" + raw,
                       hashlib.sha256).digest()
        token = _b64(raw) + "." + _b64(mac)
        require(len(token) <= 4096, "capacity-exceeded", 413)
        return token

    def _state(self, token: str) -> dict:
        require(type(token) is str and len(token) <= 4096 and token.count(".") == 1,
                "invalid-cursor", 400)
        raw_text, mac_text = token.split(".")
        raw, mac = _unb64(raw_text), _unb64(mac_text)
        try:
            state = decode(raw, 2048)
            require(type(state) is dict and set(state) == {
                "v", "kid", "expires", "binding", "last_key", "limit",
            } and canonical(state, 2048) == raw, "invalid-cursor", 400)
            require(type(state["kid"]) is str and type(state["v"]) is int and state["v"] == 1
                    and type(state["expires"]) is int and type(state["binding"]) is dict
                    and type(state["limit"]) is int and 1 <= state["limit"] <= 100
                    and type(state["last_key"]) is str, "invalid-cursor", 400)
            key = self._keys.get(state["kid"])
            require(key is not None, "invalid-cursor", 400)
            require(hmac.compare_digest(mac, hmac.new(
                key, b"ontology.cursor.v1\x00" + raw, hashlib.sha256,
            ).digest()), "invalid-cursor", 400)
            require(state["expires"] > self._now(),
                    "selection-stale", 409)
            return state
        except (KeyError, TypeError):
            require(False, "invalid-cursor", 400)
        except ManagedError as error:
            if error.code == "selection-stale":
                raise
            raise ManagedError("invalid-cursor", 400) from None

    def resolve(self, token: str, *, binding: dict) -> tuple[str, int]:
        state = self._state(token)
        require(state["binding"] == binding, "selection-stale", 409)
        return state["last_key"], state["limit"]

    def selection(self, token: str, *, subject: dict, target: dict,
                  operation: str) -> tuple[dict, str, int]:
        state = self._state(token)
        binding = state["binding"]
        require(type(binding) is dict
                and binding.get("subject") == {
                    "tenant_id": subject["tenant_id"], "oid": subject["oid"],
                } and binding.get("admission") == subject["admission_fingerprint"]
                and binding.get("target") == target and binding.get("operation") == operation,
                "selection-stale", 409)
        return binding, state["last_key"], state["limit"]
