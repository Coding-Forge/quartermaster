"""Independent HMAC/expiry/context oracles; no authority or live-read claims."""

import base64
from copy import deepcopy
import hashlib
import hmac
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_cursor import CursorProtector


KEY = b"synthetic-test-only-cursor-key-0001"
OTHER_KEY = b"synthetic-test-only-cursor-key-0002"


def b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def sign(state, key=KEY):
    raw = json.dumps(state, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return b64(raw) + "." + b64(hmac.new(
        key, b"ontology.cursor.v1\x00" + raw, hashlib.sha256).digest())


class ManagedCursorTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.protector = CursorProtector(
            keys={"test-a": KEY}, active_key="test-a", now=lambda: self.now, retention_seconds=60)
        self.subject = {
            "tenant_id": "00000000-0000-4000-8000-000000000001",
            "oid": "00000000-0000-4000-8000-000000000002",
            "admission_fingerprint": "a" * 64,
        }
        self.target = {
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "dataset_uid": "00000000-0000-4000-8000-000000000003",
            "kind": "entity", "definition_id": "program",
        }
        self.binding = {
            "subject": {"tenant_id": self.subject["tenant_id"], "oid": self.subject["oid"]},
            "admission": self.subject["admission_fingerprint"],
            "target": self.target, "operation": "ontology.read-records",
            "store_generation": "00000000-0000-4000-8000-000000000004",
            "checkpoint": 17, "ordering": "canonical-lowercase-uuid-binary",
        }
        self.last = "00000000-0000-4000-8000-000000000020"

    def issue(self, retained=1020, limit=50):
        return self.protector.issue(self.binding, last_key=self.last,
                                    limit=limit, checkpoint_retained_until=retained)

    def reject(self, code, function, *args, **kwargs):
        with self.assertRaises(ManagedError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(caught.exception.status, 409 if code == "selection-stale" else 400)

    def test_cursor_signature_domain_payload_and_expiry_match_independent_oracle(self):
        expected = {
            "v": 1, "kid": "test-a", "expires": 1020, "binding": self.binding,
            "last_key": self.last, "limit": 50,
        }
        token = self.issue()
        self.assertEqual(token, sign(expected))
        self.assertEqual(self.protector.resolve(token, binding=self.binding), (self.last, 50))
        self.assertEqual(self.protector.selection(
            token, subject=self.subject, target=self.target, operation="ontology.read-records"),
            (self.binding, self.last, 50))

    def test_no_retention_guarantee_disables_continuation_instead_of_minting_a_current_cursor(self):
        disabled = CursorProtector(
            keys={"test-a": KEY}, active_key="test-a", now=lambda: self.now, retention_seconds=0)
        self.assertIsNone(disabled.issue(
            self.binding, last_key=self.last, limit=50, checkpoint_retained_until=2000))

    def test_expiry_never_exceeds_checkpoint_retention_or_configured_guarantee(self):
        for retained, expected in ((1020, 1020), (2000, 1060)):
            with self.subTest(retained=retained):
                token = self.issue(retained)
                payload = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
                self.assertEqual(payload["expires"], expected)
                self.now = expected
                self.reject("selection-stale", self.protector.resolve, token, binding=self.binding)
                self.now = 1000
        for retained in (999, 1000):
            self.reject("selection-stale", self.issue, retained)

    def test_any_bound_subject_admission_dataset_generation_checkpoint_filter_or_order_change_is_stale(self):
        token = self.issue()
        variants = []
        for field in ("admission", "store_generation", "checkpoint", "ordering", "operation"):
            value = deepcopy(self.binding)
            value[field] = 18 if field == "checkpoint" else "changed-test-context"
            variants.append(value)
        for field in ("oid", "tenant_id"):
            value = deepcopy(self.binding)
            value["subject"][field] = "00000000-0000-4000-8000-000000000099"
            variants.append(value)
        for field in ("dataset_uid", "catalog_id", "catalog_version", "kind", "definition_id"):
            value = deepcopy(self.binding)
            value["target"][field] = "changed-test-selection"
            variants.append(value)
        for value in variants:
            with self.subTest(binding=value):
                self.reject("selection-stale", self.protector.resolve, token, binding=value)
        self.assertEqual(self.protector.resolve(token, binding=self.binding), (self.last, 50))

    def test_selection_rechecks_current_subject_and_admission_without_cursor_renewal(self):
        token = self.issue()
        for subject in (
            self.subject | {"oid": "00000000-0000-4000-8000-000000000099"},
            self.subject | {"admission_fingerprint": "b" * 64},
        ):
            self.reject("selection-stale", self.protector.selection, token, subject=subject,
                        target=self.target, operation="ontology.read-records")
        self.assertEqual(self.issue(), token)

    def test_tampered_mac_payload_unknown_key_and_noncanonical_base64_are_invalid(self):
        token = self.issue()
        raw, mac = token.split(".")
        replacement = "A" if mac[0] != "A" else "B"
        candidates = [
            "", "not-a-token", token + ".", raw + "=" + "." + mac,
            raw + "." + replacement + mac[1:], "!" + raw[1:] + "." + mac,
        ]
        state = json.loads(base64.urlsafe_b64decode(raw + "=="))
        changed = deepcopy(state)
        changed["last_key"] = "00000000-0000-4000-8000-000000000099"
        raw_changed = json.dumps(changed, sort_keys=True, separators=(",", ":")).encode()
        candidates.append(b64(raw_changed) + "." + mac)
        candidates.append(sign(state | {"kid": "unknown-key"}))
        for candidate in candidates:
            with self.subTest(token=candidate[:40]):
                self.reject("invalid-cursor", self.protector.resolve, candidate, binding=self.binding)

    def test_even_correctly_signed_invalid_envelopes_do_not_become_valid_cursors(self):
        base = {
            "v": 1, "kid": "test-a", "expires": 1020, "binding": self.binding,
            "last_key": self.last, "limit": 50,
        }
        for changes in ({"v": 2}, {"v": True}, {"expires": True}, {"limit": 0}, {"limit": 101},
                        {"limit": True}, {"last_key": 17}, {"extra": "not-admitted"}):
            with self.subTest(changes=changes):
                self.reject("invalid-cursor", self.protector.resolve,
                            sign(base | changes), binding=self.binding)

    def test_key_rotation_accepts_retained_old_key_without_reissuing_or_extending_expiry(self):
        token = self.issue()
        rotated = CursorProtector(
            keys={"test-a": KEY, "test-b": OTHER_KEY}, active_key="test-b",
            now=lambda: self.now, retention_seconds=60)
        self.assertEqual(rotated.resolve(token, binding=self.binding), (self.last, 50))
        self.assertNotEqual(rotated.issue(self.binding, last_key=self.last, limit=50,
                                         checkpoint_retained_until=1020), token)
        removed = CursorProtector(
            keys={"test-b": OTHER_KEY}, active_key="test-b",
            now=lambda: self.now, retention_seconds=60)
        self.reject("invalid-cursor", removed.resolve, token, binding=self.binding)
        self.now = 1020
        self.reject("selection-stale", rotated.resolve, token, binding=self.binding)


if __name__ == "__main__":
    unittest.main()
