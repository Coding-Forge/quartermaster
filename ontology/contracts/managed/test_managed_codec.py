"""Approved encoding oracles, not source-fidelity or import-admission proof."""

import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError, canonical, decode, digest, typed, validate_typed
from managed_contracts import RecordIdentity


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/managed-business"


class ManagedCodecTests(unittest.TestCase):
    def rejected(self, function, *args, **kwargs):
        with self.assertRaises(ManagedError) as caught:
            function(*args, **kwargs)
        return caught.exception

    def test_canonical_unicode_scalar_order_exact_strings_and_array_order(self):
        # Structural encoding vectors, not invented operational source rows.
        value = {"\U00010000": ["e\u0301", "\u00e9"], "\ue000": "\n\"\\", "a": True}
        expected = '{"a":true,"\ue000":"\\n\\"\\\\","\U00010000":["e\u0301","\u00e9"]}'.encode("utf-8")
        self.assertEqual(canonical(value), expected)
        self.assertEqual(decode(expected), value)
        self.assertNotEqual(canonical(["e\u0301", "\u00e9"]), canonical(["\u00e9", "e\u0301"]))
        self.assertNotEqual(canonical(" x "), canonical("x"))
        self.assertNotEqual(canonical("SupplierId"), canonical("supplierid"))

    def test_decode_rejects_duplicate_escaped_names_nonfinite_fraction_bom_and_surrogates(self):
        for raw in (
            b'{"a":1,"a":2}', b'{"a":1,"\\u0061":2}',
            b'{"n":1.0}', b'{"n":1e0}', b'{"n":NaN}', b'{"n":Infinity}',
            b'\xef\xbb\xbf{}', b'{"s":"\\ud800"}', b'{"s":"\\udfff"}', b"\xff",
        ):
            with self.subTest(raw=raw):
                self.rejected(decode, raw)

    def test_raw_python_floats_and_unsafe_metadata_integers_never_enter_canonical_json(self):
        for value in (1.0, float("nan"), float("inf"), {"n": 9007199254740992},
                      {1: "not-a-json-name"}, {"s": "\ud800"}):
            with self.subTest(type=type(value).__name__):
                self.rejected(canonical, value)
        self.assertEqual(canonical({"n": 9007199254740991}), b'{"n":9007199254740991}')

    def test_hashes_bind_domain_nul_and_exact_canonical_bytes(self):
        payload = {"key": [{"name": "SupplierId",
                            "value": {"t": "string", "v": "DEMO-SUP-001"}}]}
        raw = b'{"key":[{"name":"SupplierId","value":{"t":"string","v":"DEMO-SUP-001"}}]}'
        hashes = []
        for domain in ("identity", "mapping", "source-manifest", "dataset-manifest",
                       "request", "record-content"):
            with self.subTest(domain=domain):
                expected = hashlib.sha256(
                    ("ontology." + domain + ".v1").encode("utf-8") + b"\x00" + raw
                ).hexdigest()
                actual = digest(domain, payload)
                self.assertEqual(actual, expected)
                hashes.append(actual)
        self.assertEqual(len(set(hashes)), 6)
        self.rejected(digest, "source_manifest", payload)
        self.assertNotEqual(digest("identity", payload), hashlib.sha256(raw).hexdigest())

    def test_typed_values_preserve_large_integer_decimal_precision_and_timestamp_precision(self):
        huge = "1234567890123456789012345678901234567890"
        self.assertEqual(typed("integer", huge), {"t": "integer", "v": huge})
        self.assertEqual(typed("decimal", huge + ".12000"),
                         {"t": "decimal", "v": huge + ".12"})
        self.assertEqual(typed("decimal", "-0.000"), {"t": "decimal", "v": "0"})
        self.assertEqual(typed("timestamp", "2026-12-01T00:00:00.1234567Z"),
                         {"t": "timestamp", "v": "2026-12-01T00:00:00.1234567Z"})
        self.assertEqual(typed("timestamp", "2026-12-01T00:00:00.1234000Z"),
                         {"t": "timestamp", "v": "2026-12-01T00:00:00.1234Z"})
        for tag, value in (("integer", "-0"), ("integer", "01"), ("integer", True),
                           ("decimal", "1e2"), ("date", "2026-02-30"),
                           ("timestamp", "2026-12-01T00:00:00.12345678Z"),
                           ("timestamp", "2026-12-01T00:00:00+00:00")):
            with self.subTest(tag=tag, value=value):
                self.rejected(typed, tag, value)

    def test_validate_typed_rejects_noncanonical_values_extra_fields_and_coercions(self):
        for value in (
            {"t": "decimal", "v": "1.00"}, {"t": "integer", "v": 1},
            {"t": "boolean", "v": 1}, {"t": "null", "v": None},
            {"t": "string", "v": "DEMO-SUP-001", "unit": "invented"},
            {"t": "timestamp", "v": "2026-12-01T00:00:00.1200Z"},
            {"t": "float64", "v": "4052c00000000000"},
        ):
            with self.subTest(value=value):
                self.rejected(validate_typed, value)

    def test_actual_four_captured_native_values_match_independently_accepted_expected_bits(self):
        fixture = json.loads((FIXTURES / "actual-source-business-rows.json").read_text())
        proof = json.loads((FIXTURES / "actual-float64-provenance.json").read_text())
        source = next(obj for obj in fixture["objects"] if obj["object"] == proof["object"])
        names = [c[0] for c in source["columns"]]
        rows = [dict(zip(names, (fixture["typed_values"][i] for i in row), strict=True))
                for row in source["rows"]]
        self.assertEqual(len(rows), 4)
        for row, expected in zip(rows, proof["values"], strict=True):
            with self.subTest(supplier=expected["SupplierId"]):
                self.assertEqual(row["SupplierId"], {"type": "str", "value": expected["SupplierId"]})
                self.assertEqual(row["RiskScore"], {"type": "float", "value": expected["captured_hex"]})
                # This checks portable replay of the separately accepted proof.
                # It does NOT turn a generic float parser into source admission.
                raw_bits = bytes.fromhex(expected["bits"])
                self.assertEqual(struct.pack("!d", float.fromhex(expected["captured_hex"])), raw_bits)
                self.assertEqual(struct.unpack("!d", raw_bits)[0].hex(), expected["captured_hex"])
                tagged = {"t": "float64", "bits": expected["bits"]}
                self.assertEqual(typed("float64", expected["bits"]), tagged)
                self.assertEqual(validate_typed(tagged), tagged)
                raw = ('{"bits":"' + expected["bits"] + '","t":"float64"}').encode("ascii")
                self.assertEqual(canonical(tagged), raw)
                self.assertEqual(digest("record-content", tagged), hashlib.sha256(
                    b"ontology.record-content.v1\x00" + raw).hexdigest())

    def test_binary64_signed_zero_subnormal_and_finite_extremes_preserve_every_bit(self):
        # Codec edge vectors only; these are not added to captured business rows.
        bits = (
            "0000000000000000", "8000000000000000", "0000000000000001",
            "8000000000000001", "0010000000000000", "7fefffffffffffff",
        )
        hashes = set()
        for value in bits:
            with self.subTest(bits=value):
                tagged = {"t": "float64", "bits": value}
                self.assertEqual(validate_typed(typed("float64", value)), tagged)
                self.assertEqual(decode(canonical(tagged)), tagged)
                hashes.add(digest("record-content", tagged))
        self.assertEqual(len(hashes), len(bits))

    def test_binary64_rejects_nonfinite_bad_hex_uppercase_wrong_width_and_numeric_values(self):
        for value in (
            "7ff0000000000000", "fff0000000000000", "7ff0000000000001",
            "7fffffffffffffff", "FFF0000000000000", "4052C00000000000",
            "4052c0000000000", "04052c00000000000", "0x4052c00000000000",
            "4052c0000000000g", 75.0, 75, None,
        ):
            with self.subTest(value=value):
                self.rejected(typed, "float64", value)

    def test_float_or_null_identity_keys_are_forbidden_even_when_value_encoding_is_valid(self):
        for value in ({"t": "float64", "bits": "4052c00000000000"}, {"t": "null"}):
            with self.subTest(value=value):
                self.rejected(RecordIdentity.model_validate, {
                    "source_uid": "00000000-0000-4000-8000-000000000001",
                    "kind": "entity",
                    "definition_uid": "00000000-0000-4000-8000-000000000002",
                    "evidence_kind": None, "key": [{"name": "RiskScore", "value": value}],
                })

    def test_source_definition_and_ordered_complete_keys_are_separate_identity_hash_inputs(self):
        identity = {
            "source_uid": "00000000-0000-4000-8000-000000000001",
            "definition_uid": "00000000-0000-4000-8000-000000000002",
            "key": [{"name": "ProgramId", "value": {"t": "string", "v": "DEMO-PROG-001"}},
                    {"name": "PartNumber", "value": {"t": "string", "v": "DEMO-PART-001"}}],
        }
        original = digest("identity", identity)
        variants = [
            identity | {"source_uid": "00000000-0000-4000-8000-000000000003"},
            identity | {"definition_uid": "00000000-0000-4000-8000-000000000004"},
            identity | {"key": list(reversed(identity["key"]))},
            identity | {"key": identity["key"][:1]},
        ]
        for value in variants:
            self.assertNotEqual(digest("identity", value), original)


if __name__ == "__main__":
    unittest.main()
