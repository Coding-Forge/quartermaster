"""ontology-canonical-v1. Pure encoding; never changes retained I1/I2 formats."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from typing import Any


DOMAINS = frozenset({
    "identity", "mapping", "source-manifest", "dataset-manifest", "request",
    "record-content",
})
MAX_BYTES = 1048576
CODEC_VERSION = "ontology-canonical-v1-float64-1"
# Explicit retained clause fingerprint, not a claim that source fidelity passed.
CODEC_CLAUSE = (
    "ontology-canonical-v1;float64={t:float64,bits:16-lowercase-hex};"
    "ieee754-binary64-msb-first;finite;preserve-signed-zero-and-subnormal;"
    "qualified-sql-float53-attributes-only;no-float-keys-or-endpoints"
)
CODEC_FINGERPRINT = hashlib.sha256(CODEC_CLAUSE.encode("ascii")).hexdigest()


class ManagedError(Exception):
    """Only fixed codes and explicitly admitted conflict fields cross HTTP."""

    def __init__(self, code: str, status: int = 422, *, conflict: dict | None = None):
        self.code, self.status, self.conflict = code, status, conflict
        super().__init__(code)


def require(condition: bool, code: str = "integrity-mismatch", status: int = 422):
    if not condition:
        raise ManagedError(code, status)


def canonical(value: Any, maximum: int = MAX_BYTES) -> bytes:
    """Unicode scalar order, exact strings, integer JSON metadata; no floats."""
    count = 0

    def check(item, depth=0):
        nonlocal count
        count += 1
        require(depth <= 32 and count <= 65536, "capacity-exceeded", 413)
        if type(item) is str:
            item.encode("utf-8", "strict")
        elif item is None or type(item) is bool:
            return
        elif type(item) is int:
            require(abs(item) <= 9007199254740991, "numeric-value-invalid")
        elif type(item) is list:
            for child in item:
                check(child, depth + 1)
        elif type(item) is dict:
            for key, child in item.items():
                require(type(key) is str, "canonical-value-invalid")
                check(key, depth + 1)
                check(child, depth + 1)
        else:
            raise ManagedError("canonical-value-invalid")

    try:
        check(value)
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (UnicodeError, RecursionError, ValueError, OverflowError):
        raise ManagedError("canonical-value-invalid") from None
    require(len(raw) <= maximum, "capacity-exceeded", 413)
    return raw


def decode(raw: bytes, maximum: int = MAX_BYTES) -> Any:
    require(type(raw) is bytes and 0 < len(raw) <= maximum, "request-too-large", 413)

    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate-json-name", 400)
            result[key] = value
        return result

    def reject(_):
        raise ManagedError("numeric-value-invalid", 400)

    try:
        require(not raw.startswith(b"\xef\xbb\xbf"), "request-invalid", 400)
        value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=pairs,
                           parse_float=reject, parse_constant=reject)
        canonical(value, maximum)
        return value
    except (ValueError, UnicodeError, RecursionError):
        raise ManagedError("request-invalid", 400) from None


def digest(domain: str, value: Any) -> str:
    require(domain in DOMAINS, "hash-domain-invalid")
    return hashlib.sha256(
        f"ontology.{domain}.v1".encode("utf-8") + b"\x00" + canonical(value)
    ).hexdigest()


def typed(tag: str, value: Any = None) -> dict:
    """Validate/normalize only the representations approved by the contract."""
    if tag == "null":
        require(value is None, "typed-value-invalid")
        return {"t": "null"}
    if tag == "float64":
        # Encoding validity only. Attribute/physical-type/fidelity admission is
        # separately mandatory in managed_import; never infer it from hex.
        require(type(value) is str and re.fullmatch(r"[0-9a-f]{16}", value) is not None,
                "typed-value-invalid")
        require(((int(value, 16) >> 52) & 0x7ff) != 0x7ff, "nonfinite-float64")
        return {"t": "float64", "bits": value}
    if tag == "string":
        require(type(value) is str, "typed-value-invalid")
    elif tag == "boolean":
        require(type(value) is bool, "typed-value-invalid")
    elif tag == "integer":
        require(type(value) is str and len(value) <= 4096
                and re.fullmatch(r"0|-?[1-9][0-9]*", value) is not None,
                "typed-value-invalid")
    elif tag == "decimal":
        require(type(value) is str and len(value) <= 4096
                and re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value) is not None,
                "typed-value-invalid")
        try:
            number = Decimal(value)
            require(number.is_finite(), "typed-value-invalid")
            value = format(number, "f")
            if "." in value:
                value = value.rstrip("0").rstrip(".")
            if number.is_zero():
                value = "0"
        except InvalidOperation:
            raise ManagedError("typed-value-invalid") from None
    elif tag == "date":
        require(type(value) is str and re.fullmatch(r"\d{4}-\d\d-\d\d", value) is not None,
                "typed-value-invalid")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ManagedError("typed-value-invalid") from None
    elif tag == "timestamp":
        require(type(value) is str and re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z", value
        ) is not None, "typed-value-invalid")
        try:
            # Validate the calendar/clock without round-tripping precision.
            datetime.fromisoformat(value)
        except ValueError:
            raise ManagedError("typed-value-invalid") from None
        if "." in value:
            value = value[:-1].rstrip("0").rstrip(".") + "Z"
    else:
        raise ManagedError("physical-type-unsupported")
    result = {"t": tag, "v": value}
    canonical(result)
    return result


def validate_typed(value: dict) -> dict:
    require(type(value) is dict and "t" in value, "typed-value-invalid")
    expected = ({"t"} if value["t"] == "null" else
                {"t", "bits"} if value["t"] == "float64" else {"t", "v"})
    require(set(value) == expected,
            "typed-value-invalid")
    require(typed(value["t"], value.get("bits") if value["t"] == "float64" else value.get("v"))
            == value, "typed-value-not-canonical")
    return value
