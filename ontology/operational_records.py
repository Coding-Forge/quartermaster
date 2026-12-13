"""Opt-in I1 operational validator. No files, environment, adapters or startup hooks.

The supplied JSON Schemas are trusted retained artifacts, never fetched by $id.
This proposed synthetic format is deliberately NOT a generic row executor, a
publication authority, a SQL implementation, or the proposed HTTP write shape.
All six records form one closed direct-dependency group. Only inline live facts
and string/integer/boolean properties are supported. Other variants fail closed.
"""

from copy import deepcopy
from datetime import datetime
import hashlib
import json
import re
from typing import Any, Callable

from jsonschema import Draft202012Validator, FormatChecker


MAX_BYTES = 1024 * 1024
MAX_INTEGER = 9007199254740991
RELEASE_DOMAIN = "ontology-published-canonical-document-v1"
ROLES = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
_ROLE_KINDS = {
    "supplier": "entity", "part": "entity", "program": "entity",
    "supplies": "relationship", "requires": "relationship", "direct-dependency": "evidence",
}
_LINKED_PROPERTY_TYPES = {
    "supplier": {"supplier-id": "string"},
    "part": {"part-number": "string", "sole-source": "boolean"},
    "program": {"program-id": "string"},
    "supplies": {},
    "requires": {"bom-id": "string", "bom-quantity": "integer"},
}
_INSTANT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", re.ASCII)


class OperationalError(ValueError):
    """Fixed safe code only; callers must not surface collaborator exception text."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def require(condition: bool, code: str = "validation-failed") -> None:
    if not condition:
        raise OperationalError(code)


def _bounded(value: Any, depth: int = 0) -> None:
    require(depth <= 32, "request-too-large")
    if type(value) is dict:
        require(len(value) <= 256, "request-too-large")
        for key, child in value.items():
            require(type(key) is str and len(key) <= 256)
            _bounded(child, depth + 1)
    elif type(value) is list:
        require(len(value) <= 2000, "request-too-large")
        for child in value:
            _bounded(child, depth + 1)
    elif type(value) is str:
        require(len(value) <= 16384, "request-too-large")
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise OperationalError("validation-failed") from None
    elif type(value) is int:
        require(abs(value) <= MAX_INTEGER)
    else:
        require(value is None or type(value) is bool, "contract-unsupported")


def canonical_bytes(value: Any) -> bytes:
    """Bounded ASCII-escaped UTF-8, sorted objects, preserved arrays, no floats.

    This matches the established release serialization for this supported subset,
    not RFC 8785. No trimming, case folding, Unicode normalization or coercion.
    """
    _bounded(value)
    result = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False,
    ).encode("utf-8")
    require(len(result) <= MAX_BYTES, "request-too-large")
    return result


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate-json-key")
        result[key] = value
    return result


def _unsupported_number(_: str) -> None:
    raise OperationalError("contract-unsupported")


def _bounded_integer(value: str) -> int:
    """Reject oversized integer tokens before Python's integer conversion limit."""
    digits = value[1:] if value.startswith("-") else value
    require(len(digits) <= len(str(MAX_INTEGER)))
    result = int(value)
    require(abs(result) <= MAX_INTEGER)
    return result


def decode_json(encoded: bytes) -> dict:
    """Decode bounded strict JSON; no file reading or reference resolution."""
    require(type(encoded) is bytes)
    require(len(encoded) <= MAX_BYTES, "request-too-large")
    try:
        result = json.loads(
            encoded.decode("utf-8"), object_pairs_hook=_pairs,
            parse_int=_bounded_integer,
            parse_float=_unsupported_number, parse_constant=_unsupported_number,
        )
        canonical_bytes(result)
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        raise OperationalError("validation-failed") from None
    require(type(result) is dict)
    return result


def instant(value: str) -> datetime:
    """I1 supports UTC microseconds only; seventh fractional digits are refused."""
    require(type(value) is str and _INSTANT.fullmatch(value) is not None, "contract-unsupported")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise OperationalError("validation-failed") from None


def role(record: dict) -> str:
    return record["definition_id"] or record["evidence_kind"]


def record_hash(record: dict) -> str:
    return digest({key: value for key, value in record.items() if key != "content_hash"})


def source_facts_hash(group: dict) -> str:
    """Content digest for this captured group, not a claim about an external file."""
    return digest(sorted([
        {
            "role": role(record), "key": record["key"],
            "segments": [
                {field: segment[field] for field in ("effective_from", "effective_to", "payload")}
                for segment in record["segments"]
            ],
        }
        for record in group["records"]
    ], key=lambda item: item["role"]))


def qualified_identity(group: dict, record: dict) -> bytes:
    """Full qualified identity bytes, NOT a digest-only identity comparison."""
    return canonical_bytes({
        "source": group["source"], "kind": record["kind"],
        "definition_uid": record["definition_uid"], "definition_id": record["definition_id"],
        "evidence_kind": record["evidence_kind"],
        "key": record["key"],
    })


def dataset_manifest(group: dict) -> dict:
    dataset = group["dataset"]
    return {
        "domain": "ontology-synthetic-dataset-manifest-v1",
        **{key: dataset[key] for key in (
            "dataset_uid", "release_uid", "source_uid", "snapshot_uid",
            "snapshot_manifest_hash", "dataset_version", "calculation_version",
        )},
        "members": sorted([
            {"record_uid": record["record_uid"], "revision": record["revision"],
             "segment_no": segment["segment_no"], "content_hash": record["content_hash"]}
            for record in group["records"] for segment in record["segments"]
        ], key=lambda item: (item["record_uid"], item["revision"], item["segment_no"])),
    }


def change_hash(group: dict) -> str:
    change = {key: value for key, value in group["change"].items() if key != "change_hash"}
    return digest({
        "domain": "ontology-synthetic-change-v1", "change": change,
        "group_hash": digest({key: value for key, value in group.items() if key != "change"}),
    })


def _local_refs(schema: Any) -> None:
    if type(schema) is dict:
        require("$dynamicRef" not in schema and "$recursiveRef" not in schema, "contract-unsupported")
        if "$ref" in schema:
            require(schema["$ref"].startswith("#/"), "contract-unsupported")
        for value in schema.values():
            _local_refs(value)
    elif type(schema) is list:
        for value in schema:
            _local_refs(value)


class OperationalValidator:
    """Explicit construction only; supply exact schemas and existing catalog checks.

    ``catalog_check`` should be contracts.validate.validate_catalog (import it
    explicitly at the opt-in call site; that legacy module reads its schema).
    No schema is loaded by this module. Schema hash is over canonical JSON.
    """

    def __init__(
        self, operational_schema: dict, catalog_schema: dict,
        catalog_check: Callable[[dict], Any],
    ):
        self.schema_hash = digest(operational_schema)
        require(operational_schema.get("$id") ==
                "urn:quartermaster:proposed-synthetic:operational-direct-dependency:0.1.0",
                "contract-unsupported")
        for schema in (operational_schema, catalog_schema):
            canonical_bytes(schema)
            _local_refs(schema)
            Draft202012Validator.check_schema(schema)
        self._rows = Draft202012Validator(deepcopy(operational_schema), format_checker=FormatChecker())
        self._catalog = Draft202012Validator(deepcopy(catalog_schema), format_checker=FormatChecker())
        self._catalog_check = catalog_check

    def validate(self, encoded: bytes) -> dict:
        """Return a detached validated committed group, or a fixed-code failure."""
        group = decode_json(encoded)
        require(self._rows.is_valid(group), "contract-unsupported")
        catalog = group["release"]["document"]
        require(self._catalog.is_valid(catalog))
        try:
            self._catalog_check(deepcopy(catalog))
        except (ValueError, TypeError, KeyError):
            raise OperationalError("validation-failed") from None
        self._release_source(group)
        records = group["records"]
        for variants in (records, group["contracts"]):
            require(len(variants) == len(ROLES)
                    and {role(item) for item in variants} == set(ROLES), "contract-unsupported")
            for item in variants:
                supported_role = role(item)
                require(item["kind"] == _ROLE_KINDS[supported_role], "contract-unsupported")
                if supported_role == "direct-dependency":
                    require(item["definition_id"] is None and item["definition_uid"] is None
                            and item["evidence_kind"] == supported_role, "contract-unsupported")
                else:
                    require(item["definition_id"] == supported_role and item["definition_uid"] is not None
                            and item["evidence_kind"] is None, "contract-unsupported")
            require(len({item["definition_uid"] for item in variants
                         if item["definition_uid"] is not None}) == 5, "contract-unsupported")
        require(len({record["record_uid"] for record in records}) == 6)
        require(len({contract["contract_uid"] for contract in group["contracts"]}) == 6)
        contracts = {contract["contract_uid"]: contract for contract in group["contracts"]}
        released_definitions = [
            (kind, item)
            for kind, field in (("entity", "entity_types"), ("relationship", "relationship_types"))
            for item in catalog[field]
        ]
        definitions = {}
        for supported_role, expected_types in _LINKED_PROPERTY_TYPES.items():
            matches = [(kind, item) for kind, item in released_definitions if item["id"] == supported_role]
            require(len(matches) == 1 and matches[0][0] == _ROLE_KINDS[supported_role],
                    "contract-unsupported")
            kind, definition = matches[0]
            property_types = {prop["id"]: prop["data_type"] for prop in definition["properties"]}
            require(all(property_types.get(field) == expected_type
                        for field, expected_type in expected_types.items()), "contract-unsupported")
            definitions[supported_role] = (kind, definition)
        identities: dict[str, bytes] = {}
        for record in records:
            self._record(group, record, contracts, definitions)
            identity = qualified_identity(group, record)
            hashed = hashlib.sha256(identity).hexdigest()
            require(hashed not in identities, "identity-collision-or-duplicate")
            identities[hashed] = identity
        self._closure(group, definitions)
        expected_input = source_facts_hash(group)
        require(group["snapshot"]["manifest"]["input_hash"] == expected_input, "integrity-mismatch")
        require(group["dataset"]["manifest"] == dataset_manifest(group), "integrity-mismatch")
        require(group["dataset"]["manifest_hash"] == digest(group["dataset"]["manifest"]), "integrity-mismatch")
        require(group["change"]["change_hash"] == change_hash(group), "integrity-mismatch")
        instant(group["change"]["recorded_at"])
        return group

    def _release_source(self, group: dict) -> None:
        release, source = group["release"], group["source"]
        catalog = release["document"]
        require(catalog["schema_version"] == "1.0.0" and catalog["is_synthetic"] is True)
        require(len(catalog["catalog_version"]) <= 128, "storage-format-unsupported")
        require(catalog["governance"]["status"] == "published", "release-unavailable")
        require(release["release_hash"] == digest(catalog), "integrity-mismatch")
        declarations = [item for item in catalog["sources"] if item["id"] == source["source_id"]]
        require(len(declarations) == 1, "source-declaration-mismatch")
        declaration = declarations[0]
        snapshot, dataset = group["snapshot"], group["dataset"]
        require(snapshot["source_uid"] == dataset["source_uid"] == source["source_uid"])
        require(dataset["release_uid"] == release["release_uid"])
        require(dataset["snapshot_uid"] == snapshot["snapshot_uid"])
        require(dataset["snapshot_manifest_hash"] == snapshot["manifest_hash"], "integrity-mismatch")
        require(
            snapshot["as_of_date"] == declaration["snapshot"]["value"]
            and dataset["dataset_version"] == declaration["dataset_version"]
            and dataset["calculation_version"] == declaration["calculation_version"],
            "source-declaration-mismatch",
        )
        manifest = snapshot["manifest"]
        require(manifest["source"] == source and manifest["snapshot_uid"] == snapshot["snapshot_uid"])
        require(manifest["as_of_date"] == snapshot["as_of_date"])
        require(snapshot["manifest_hash"] == digest(manifest), "integrity-mismatch")
        provenance = group["provenance"]
        require(provenance["snapshot_uid"] == snapshot["snapshot_uid"])
        require(provenance["input_manifest_hash"] == snapshot["manifest_hash"], "integrity-mismatch")
        require(provenance["calculation_version"] == dataset["calculation_version"])

    def _record(self, group: dict, record: dict, contracts: dict, definitions: dict) -> None:
        contract = contracts.get(record["contract_uid"])
        require(contract is not None, "contract-unsupported")
        for field in ("kind", "definition_uid", "definition_id", "evidence_kind", "release_uid", "source_uid"):
            require(record[field] == contract[field], "contract-unsupported")
        require(contract["schema_hash"] == self.schema_hash, "contract-unsupported")
        require(record["source_uid"] == group["source"]["source_uid"])
        require(record["release_uid"] == group["release"]["release_uid"])
        if record["kind"] == "evidence":
            require(record["definition_uid"] is None and record["definition_id"] is None
                    and record["evidence_kind"] == "direct-dependency")
            definition = None
        else:
            require(record["definition_uid"] is not None and record["evidence_kind"] is None
                    and record["definition_id"] in definitions)
            kind, definition = definitions[record["definition_id"]]
            require(kind == record["kind"], "contract-unsupported")
            binding = definition["binding"]
            require(binding["source_id"] == group["source"]["source_id"])
            require(binding["object_schema"] == "dbo" and binding["object_name"] == "qm_gold_exposure_evidence",
                    "contract-unsupported")
        require(record["key_hash"] == digest(record["key"]), "integrity-mismatch")
        for name, kind, value in record["key"]:
            self._scalar(value, kind)
        require(record["content_hash"] == record_hash(record), "integrity-mismatch")
        if record["revision"] == 1:
            require(record["prior_revision"] is None and record["correction_of_revision"] is None)
        else:
            require(record["prior_revision"] == record["revision"] - 1)
            require(record["correction_of_revision"] == record["prior_revision"], "contract-unsupported")
        previous_end = None
        for number, segment in enumerate(record["segments"], 1):
            require(segment["segment_no"] == number)
            start = instant(segment["effective_from"])
            end = instant(segment["effective_to"]) if segment["effective_to"] else None
            require(end is None or end > start)
            require(number == 1 or previous_end is not None and start >= previous_end)
            previous_end = end
            require(segment["snapshot_uid"] == group["snapshot"]["snapshot_uid"])
            require(segment["ingest_uid"] == group["provenance"]["ingest_uid"], "lineage-mismatch")
            # This slice does not infer a daily validity interval from the source date.
            require(start >= instant("2026-12-01T00:00:00Z")
                    and end is not None and end <= instant("2026-12-02T00:00:00Z"),
                    "contract-unsupported")
            if definition is not None:
                self._payload(segment["payload"], definition)
            else:
                self._evidence_payload(group, segment["payload"])
            if record["kind"] == "entity":
                expected_key = [
                    [key, next(prop["data_type"] for prop in definition["properties"] if prop["id"] == key),
                     segment["payload"][key]]
                    for key in definition["key"]
                ]
                require(record["key"] == expected_key, "identity-mismatch")
            if record["kind"] != "relationship":
                require(segment["endpoints"] == [])
            if record["kind"] != "evidence":
                require(segment["input_links"] == [] and segment["calculation_uid"] is None)
            else:
                require(segment["calculation_uid"] == group["provenance"]["calculation_uid"], "lineage-mismatch")

    @staticmethod
    def _scalar(value: Any, kind: str) -> None:
        expected = {"string": str, "integer": int, "boolean": bool}.get(kind)
        require(expected is not None, "contract-unsupported")
        require(type(value) is expected)
        if expected is str:
            require(0 < len(value) <= 256)

    def _payload(self, payload: dict, definition: dict) -> None:
        require(set(payload) == {prop["id"] for prop in definition["properties"]})
        for prop in definition["properties"]:
            value = payload[prop["id"]]
            if value is None:
                require(prop["nullable"] and prop["id"] not in definition.get("key", []))
            else:
                self._scalar(value, prop["data_type"])
        if definition["id"] == "requires":
            require(type(payload.get("bom-quantity")) is int and payload["bom-quantity"] > 0)
            require(type(payload.get("bom-id")) is str
                    and re.fullmatch(r"DEMO-BOM-[0-9]{3,8}", payload["bom-id"]) is not None)

    @staticmethod
    def _evidence_payload(group: dict, payload: dict) -> None:
        fields = {
            "supplier-id", "part-number", "program-id", "bom-id", "bom-quantity",
            "sole-source", "as-of-date", "dataset-version", "calculation-version",
            "is-synthetic", "schedule-impact-calculated", "object-schema", "object-name",
        }
        require(set(payload) == fields)
        for field, prefix in (("supplier-id", "SUP"), ("part-number", "PART"),
                              ("program-id", "PROG"), ("bom-id", "BOM")):
            require(type(payload[field]) is str and
                    re.fullmatch(rf"DEMO-{prefix}-[0-9]{{3,8}}", payload[field]) is not None)
        require(type(payload["bom-quantity"]) is int and payload["bom-quantity"] > 0)
        require(type(payload["sole-source"]) is bool)
        require(payload["is-synthetic"] is True and payload["schedule-impact-calculated"] is False)
        require(payload["as-of-date"] == group["snapshot"]["as_of_date"])
        require(payload["dataset-version"] == group["dataset"]["dataset_version"])
        require(payload["calculation-version"] == group["dataset"]["calculation_version"])
        require(payload["object-schema"] == "dbo" and payload["object-name"] == "qm_gold_exposure_evidence")

    def _closure(self, group: dict, definitions: dict) -> None:
        by_uid = {record["record_uid"]: record for record in group["records"]}
        by_role = {role(record): record for record in group["records"]}
        for record in group["records"]:
            for segment in record["segments"]:
                if record["kind"] == "relationship":
                    definition = definitions[record["definition_id"]][1]
                    endpoints = segment["endpoints"]
                    require(len(endpoints) == 2 and {end["direction"] for end in endpoints} == {"source", "target"})
                    key = []
                    for direction in ("source", "target"):
                        endpoint = next(end for end in endpoints if end["direction"] == direction)
                        entity = by_uid.get(endpoint["record_uid"])
                        require(entity is not None and entity["kind"] == "entity")
                        require(entity["definition_id"] == definition[direction]["entity_type_id"])
                        self._cover(segment, entity["segments"])
                        key.extend([[f"{direction}.{name}", kind, value] for name, kind, value in entity["key"]])
                    require(record["key"] == key, "identity-mismatch")
                if record["kind"] == "evidence":
                    self._evidence_closure(group, record, segment, by_uid, by_role)

    @staticmethod
    def _cover(segment: dict, inputs: list[dict]) -> None:
        """Partition at endpoint boundaries; require exactly one live state throughout."""
        start, end = instant(segment["effective_from"]), instant(segment["effective_to"])
        boundaries = {start, end}
        for item in inputs:
            for field in ("effective_from", "effective_to"):
                boundary = instant(item[field])
                if start < boundary < end:
                    boundaries.add(boundary)
        points = sorted(boundaries)
        for left, right in zip(points, points[1:]):
            require(sum(
                instant(item["effective_from"]) <= left and instant(item["effective_to"]) >= right
                for item in inputs
            ) == 1, "effective-state-unavailable")

    def _evidence_closure(self, group: dict, record: dict, segment: dict, by_uid: dict, by_role: dict) -> None:
        payload = segment["payload"]
        expected_key = [
            ["object-schema", "string", payload["object-schema"]],
            ["object-name", "string", payload["object-name"]],
            ["bom-id", "string", payload["bom-id"]],
        ]
        require(record["key"] == expected_key, "identity-mismatch")
        links = segment["input_links"]
        require(len({(link["role"], link["record_uid"], link["revision"], link["segment_no"])
                     for link in links}) == len(links))
        require({link["role"] for link in links} == set(ROLES[:-1]))
        for input_role in ROLES[:-1]:
            target = by_role[input_role]
            selected = []
            for link in links:
                if link["role"] != input_role:
                    continue
                require(link["record_uid"] in by_uid and link["record_uid"] == target["record_uid"])
                require(link["revision"] == target["revision"], "lineage-mismatch")
                matches = [item for item in target["segments"] if item["segment_no"] == link["segment_no"]]
                require(len(matches) == 1, "lineage-mismatch")
                item = matches[0]
                require(instant(item["effective_from"]) < instant(segment["effective_to"]) and
                        instant(item["effective_to"]) > instant(segment["effective_from"]), "lineage-mismatch")
                selected.append(item)
                expected_fields = {
                    "supplier": ("supplier-id",), "part": ("part-number", "sole-source"),
                    "program": ("program-id",), "requires": ("bom-id", "bom-quantity"), "supplies": (),
                }[input_role]
                require(all(type(item["payload"][field]) is type(payload[field])
                            and item["payload"][field] == payload[field] for field in expected_fields),
                        "lineage-mismatch")
            self._cover(segment, selected)
        # Fixed topology, rather than a general graph traversal/cross-dataset reader.
        for edge, first, last in (("supplies", "supplier", "part"), ("requires", "program", "part")):
            for item in by_role[edge]["segments"]:
                actual = {end["direction"]: end["record_uid"] for end in item["endpoints"]}
                require(actual == {"source": by_role[first]["record_uid"], "target": by_role[last]["record_uid"]})
