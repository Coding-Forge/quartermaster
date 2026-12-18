"""Pure capture-to-record preparation. No file, SQL, credential or network I/O.

Mappings are independently admitted inputs, not inferred from column names.
Preparation is not source admission, operator authority or an executed import.
Every captured object has an explicit disposition; blocked coverage is retained.
"""

import base64
from dataclasses import dataclass
import hashlib
import json
import re
from typing import Annotated, Any, Literal, Protocol

from pydantic import Field, model_validator

from managed_canonical import (
    CODEC_FINGERPRINT, CODEC_VERSION, ManagedError, canonical, decode, digest, require, typed,
)
from managed_contracts import (
    Coverage, Guid, Hash, Id, Kind, Revision, Strict,
)


CAPTURE_MANIFEST_SHA256 = "2e655716e90a1dffbb3f2f230c7ed7b4f5d7bca4bd5155f0ad82888f2ff913f7"
FLOAT64_FIDELITY_SHA256 = "5973f9fd44dc8411a41aa19fa20464015e9905c572c2ebad91039f884db8f3c0"
FLOAT64_ADMISSION_REFERENCE = "source-float-fidelity-sha256:" + FLOAT64_FIDELITY_SHA256


@dataclass(frozen=True, kw_only=True)
class CaptureAdmission:
    """Expected pins supplied ONLY by protected composition, never the input.

    Alternate retained artifacts (including independently approved redacted
    portable artifacts) have their own pins. They are not the original capture,
    a native qualification, or permission to write any target.
    """

    manifest_sha256: str
    float64_fidelity_sha256: str

    def __post_init__(self):
        require(all(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None
                    for value in (self.manifest_sha256, self.float64_fidelity_sha256)),
                "capture-admission-invalid")

    @property
    def float64_admission_reference(self):
        return "source-float-fidelity-sha256:" + self.float64_fidelity_sha256


ACTUAL_CAPTURE_ADMISSION = CaptureAdmission(
    manifest_sha256=CAPTURE_MANIFEST_SHA256,
    float64_fidelity_sha256=FLOAT64_FIDELITY_SHA256,
)


class EndpointMapping(Strict):
    direction: Literal["source", "target"]
    object_name: str
    # Ordered target-key column -> local relationship column.
    key_columns: list[tuple[str, str]]


class InputMapping(Strict):
    role: str
    object_name: str
    key_columns: list[tuple[str, str]]
    json_column: str | None
    array_path: list[str]


class ObjectMapping(Strict):
    object_schema: str
    object_name: str
    disposition: Literal["included", "excluded", "blocked"]
    reason: str
    kind: Kind | None
    definition_uid: Guid | None
    definition_id: Id | None
    evidence_kind: Id | None
    key_columns: Annotated[list[str], Field(max_length=32)]
    property_columns: dict[str, str]
    endpoints: Annotated[list[EndpointMapping], Field(max_length=2)]
    inputs: Annotated[list[InputMapping], Field(max_length=32)]
    visibility_rule_reference: str

    @model_validator(mode="after")
    def admitted_shape(self):
        if self.disposition == "included":
            require(bool(self.key_columns) and len(set(self.key_columns)) == len(self.key_columns),
                    "mapping-invalid")
            require(bool(self.visibility_rule_reference), "data-scope-unmapped", 403)
            require(self.kind in ("entity", "relationship", "evidence"), "mapping-invalid")
            require((self.kind == "evidence" and self.evidence_kind is not None
                     and self.definition_uid is None and self.definition_id is None)
                    or (self.kind != "evidence" and self.definition_uid is not None
                        and self.definition_id is not None and self.evidence_kind is None),
                    "mapping-invalid")
            require((self.kind == "relationship" and len(self.endpoints) == 2
                     and {e.direction for e in self.endpoints} == {"source", "target"})
                    or (self.kind != "relationship" and not self.endpoints), "mapping-invalid")
        else:
            require(bool(self.reason), "coverage-invalid")
        return self


class SourceMapping(Strict):
    """Protected qualification output; fields are not an approval by themselves."""

    source_uid: Guid
    tenant_uid: Guid
    workspace_uid: Guid
    source_id: Id
    registry_id: str
    registry_revision: Revision
    physical_item_evidence_reference: str
    classification_evidence_reference: str
    mapping_approval_reference: str
    source_binding_sha256: Hash
    capture_manifest_sha256: Hash
    version_uid: Guid
    catalog_revision: Revision
    contract_uid: Guid
    snapshot_uid: Guid
    dataset_uid: Guid
    ingest_uid: Guid
    float64_admission_references: dict[str, dict[str, str]]
    objects: Annotated[list[ObjectMapping], Field(min_length=1, max_length=64)]
    other_coverage: Annotated[list[Coverage], Field(min_length=1, max_length=64)]


class PreparedRecord(Strict):
    identity: dict[str, Any]
    identity_hash: Hash
    content: dict[str, Any]
    content_hash: Hash
    endpoint_identities: dict[str, Hash]
    input_identities: list[tuple[str, Hash]]


class PreparedDataset(Strict):
    mapping: SourceMapping
    mapping_hash: Hash
    source_manifest: dict[str, Any]
    source_manifest_hash: Hash
    records: Annotated[list[PreparedRecord], Field(max_length=10000)]
    coverage: list[Coverage]
    raw_capture_hashes: dict[str, Hash]
    raw_manifest_base64: str
    raw_captures_base64: dict[str, str]
    history_status: Literal["baseline-only"]
    history_gaps: list[str]


def _raw_json(raw: bytes) -> dict:
    """Capture telemetry can contain decimals; it never enters canonical payloads."""
    from decimal import Decimal

    require(type(raw) is bytes and 0 < len(raw) <= 1048576, "capture-invalid")

    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "capture-invalid")
            result[key] = value
        return result

    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_float=Decimal,
                            parse_constant=lambda _: require(False, "capture-invalid"))
        require(type(result) is dict, "capture-invalid")
        return result
    except (ValueError, UnicodeError, RecursionError):
        raise ManagedError("capture-invalid") from None


class Float64Verifier(Protocol):
    """Independently supplied fidelity verifier; no built-in self-qualification.

    Must match actual source/column/float53 descriptor, raw capture, row ordinal
    and retained repr to separately captured finite native binary64 bits.
    A reference string, repr roundtrip alone or a caller assertion is NOT proof.
    Never query a source from this callback during offline preparation.
    """

    def verified_bits(self, *, admission_reference: str, source_binding_sha256: str,
                      object_name: str, column: dict, capture_sha256: str,
                      row_ordinal: int, retained_repr: str) -> str: ...


class CapturedFloat64Fidelity:
    """Consume ONLY the independently supplied four-value fidelity artifact.

    Exact raw proof/capture hashes and typed source key/dataset/snapshot bind
    each bit pattern. No float parsing, decimal coercion, source call, updated
    capture, generic qualification flag or new metric calculation.
    """

    def __init__(self, *, raw_fidelity_evidence: bytes, raw_source_capture: bytes,
                 admission: CaptureAdmission = ACTUAL_CAPTURE_ADMISSION):
        require(type(admission) is CaptureAdmission, "capture-admission-invalid")
        require(hashlib.sha256(raw_fidelity_evidence).hexdigest() == admission.float64_fidelity_sha256,
                "float64-fidelity-unqualified")
        proof = _raw_json(raw_fidelity_evidence)
        require(hashlib.sha256(raw_source_capture).hexdigest() == proof["source_capture_sha256"]
                and proof["source_manifest_sha256"] == admission.manifest_sha256
                and proof["match_count"] == 4 and len(proof["proofs"]) == 4
                and proof["original_captures_modified"] is False
                and proof["atomic_snapshot_claimed"] is False
                and proof["source_writes"] == 0 and proof["fresh_sql_reads"] == 0
                and proof["azure_calls"] == 0, "float64-fidelity-unqualified")
        descriptor = proof["retained_actual_sql_descriptor"]
        require(descriptor["type_name"] == "float" and descriptor["precision"] == 53
                and descriptor["max_length"] == 8, "float64-fidelity-unqualified")
        capture = _raw_json(raw_source_capture)
        require(capture["object"] == proof["source_object"]
                and capture["schema"] == proof["source_schema"]
                and capture["source_binding_sha256"] == proof["source_binding_sha256"],
                "float64-fidelity-unqualified")
        self._proof, self._capture, self._admission = proof, capture, admission

    def verified_bits(self, *, admission_reference, source_binding_sha256,
                      object_name, column, capture_sha256, row_ordinal, retained_repr):
        proof, capture = self._proof, self._capture
        require(admission_reference == self._admission.float64_admission_reference
                and proof["source_binding_sha256"] == source_binding_sha256
                and proof["source_object"] == object_name
                and proof["source_capture_sha256"] == capture_sha256
                and proof["retained_actual_sql_descriptor"] == column
                and type(row_ordinal) is int and 0 <= row_ordinal < len(capture["rows"]),
                "float64-fidelity-unqualified")
        names = [c["column_name"] for c in capture["columns"]]
        row = dict(zip(names, capture["rows"][row_ordinal]))
        value = row[column["column_name"]]
        require(value == {"type": "float", "value": retained_repr},
                "float64-fidelity-unqualified")
        matches = [p for p in proof["proofs"] if (
            p["column"] == column["column_name"] and p["supplier_key"] == row["SupplierId"]
            and p["dataset_version"] == row["DatasetVersion"] and p["snapshot"] == row["AsOfDate"]
        )]
        require(len(matches) == 1 and matches[0]["integer_derivation_matches_struct_pack"] is True
                and matches[0]["unpack_to_float_hex_matches_original"] is True,
                "float64-fidelity-unqualified")
        return typed("float64", matches[0]["binary64_network_order_hex"])["bits"]


def _cell(cell: dict, physical_type: str, *, admitted_float_bits: str | None = None) -> dict:
    require(type(cell) is dict and set(cell) == {"type", "value"}, "capture-invalid")
    tags = {"varchar": ("str", "string"), "int": ("int", "integer"),
            "bigint": ("int", "integer"), "bit": ("bool", "boolean"),
            "date": ("date", "date")}
    if physical_type == "float":
        require(cell["type"] == "float" and type(cell["value"]) is str
                and admitted_float_bits is not None, "float64-fidelity-unqualified")
        return typed("float64", admitted_float_bits)
    require(physical_type in tags, "physical-type-unsupported")
    if cell["type"] == "null":
        return typed("null", cell["value"])
    capture_tag, canonical_tag = tags[physical_type]
    require(cell["type"] == capture_tag, "capture-type-mismatch")
    return typed(canonical_tag, cell["value"])


def _key(row: dict, columns: list[str]) -> list[dict]:
    require(all(c in row and row[c]["t"] not in ("null", "float64") for c in columns),
            "source-key-invalid")
    return [{"name": c, "value": row[c]} for c in columns]


def _identity(mapping: SourceMapping, obj: ObjectMapping, row: dict) -> dict:
    return {"source_uid": mapping.source_uid, "kind": obj.kind,
            "definition_uid": obj.definition_uid, "evidence_kind": obj.evidence_kind,
            "key": _key(row, obj.key_columns)}


def prepare_dataset(*, raw_manifest: bytes, captures: dict[str, bytes],
                    mapping: SourceMapping,
                    float64_verifier: Float64Verifier | None = None,
                    admission: CaptureAdmission = ACTUAL_CAPTURE_ADMISSION) -> PreparedDataset:
    """Validate the exact supplied capture; no arbitrary source query or key choice."""
    mapping = SourceMapping.model_validate_json(mapping.model_dump_json())
    require(type(admission) is CaptureAdmission, "capture-admission-invalid")
    require(mapping.capture_manifest_sha256 == admission.manifest_sha256
            and hashlib.sha256(raw_manifest).hexdigest() == mapping.capture_manifest_sha256,
            "capture-manifest-mismatch")
    manifest = _raw_json(raw_manifest)
    require(manifest.get("all_null_duplicate_orphan_conflict_checks_zero") is True
            and type(manifest.get("physical_item_type_verified")) is bool
            and manifest.get("source_database_matched") is True
            and manifest.get("atomic_snapshot_claimed") is False
            and manifest.get("explore_included") is False
            and manifest.get("gold_recalculated") is False
            and manifest.get("source_binding_sha256") == mapping.source_binding_sha256,
            "source-declaration-mismatch")
    declared = manifest["actual_source_capture_files"]
    objects = {o.object_name: o for o in mapping.objects}
    require(len(objects) == len(mapping.objects) and len(declared) == len(objects)
            and {x["object"] for x in declared} == set(objects) == set(captures),
            "coverage-invalid")
    require(any(c.disposition == "blocked" for c in mapping.other_coverage),
            "blocked-source-coverage-required")
    rows_by_object, metadata, contexts, hashes = {}, {}, {}, {}
    coverage = list(mapping.other_coverage)
    caveat = (
        "Verified configured SQL-source objects only. Fabric item kind UNKNOWN/unverified; "
        "not Warehouse/Lakehouse completeness or source-access authorization."
    )
    coverage.append(Coverage(
        source_uid=mapping.source_uid, disposition="blocked",
        reference="fabric-item-kind-unverified", reason=caveat,
    ))
    for entry in declared:
        name, raw = entry["object"], captures[entry["object"]]
        obj = objects[name]
        require(len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"],
                "capture-hash-mismatch")
        hashes[name] = entry["sha256"]
        capture = _raw_json(raw)
        require(capture["object"] == name and capture["schema"] == obj.object_schema
                and capture["source_binding_sha256"] == mapping.source_binding_sha256
                and capture["synthetic_only"] is True
                and capture["row_count"] == entry["rows"] == len(capture["rows"]),
                "capture-mismatch")
        coverage.append(Coverage(source_uid=mapping.source_uid, disposition=obj.disposition,
                                 reference=name, reason=obj.reason))
        contexts[name] = {k: capture[k] for k in (
            "schema", "object", "dataset_version", "snapshot", "observed_at_utc",
        )}
        contexts[name]["calculation_version"] = None
        contexts[name]["fabric_item_kind"] = "unknown"
        contexts[name]["fabric_item_kind_verified"] = False
        contexts[name]["coverage_basis"] = "verified configured SQL-source objects"
        columns = capture["columns"]
        names = [c["column_name"] for c in columns]
        require(len(names) == len(set(names)), "capture-invalid")
        metadata[name] = {c["column_name"]: c for c in columns}
        if obj.disposition != "included":
            continue
        require(obj.key_columns in manifest["logical_keys_within_source_object_dataset_snapshot"][name],
                "source-key-unqualified")
        rows = []
        seen = {}
        for row_ordinal, raw_row in enumerate(capture["rows"]):
            require(type(raw_row) is list and len(raw_row) == len(columns), "capture-invalid")
            row = {}
            for n, cell in zip(names, raw_row):
                descriptor = metadata[name][n]
                bits = None
                if descriptor["type_name"] == "float":
                    reference = mapping.float64_admission_references.get(name, {}).get(n)
                    require(n in obj.property_columns.values() and n not in obj.key_columns
                            and descriptor["precision"] == 53
                            and float64_verifier is not None and bool(reference),
                            "float64-fidelity-unqualified")
                    require(cell.get("type") == "float" and type(cell.get("value")) is str,
                            "float64-fidelity-unqualified")
                    bits = float64_verifier.verified_bits(
                        admission_reference=reference, source_binding_sha256=mapping.source_binding_sha256,
                        object_name=name, column=descriptor, capture_sha256=hashes[name],
                        row_ordinal=row_ordinal, retained_repr=cell["value"],
                    )
                row[n] = _cell(cell, descriptor["type_name"], admitted_float_bits=bits)
            for n, cell in row.items():
                require(cell["t"] != "null" or metadata[name][n]["is_nullable"] is True,
                        "capture-null-invalid")
            for column, expected, tag in (
                ("DatasetVersion", capture["dataset_version"], "string"),
                ("AsOfDate", capture["snapshot"], "date"),
                ("IsSynthetic", True, "boolean"),
            ):
                if column in row:
                    require(row[column] == typed(tag, expected), "source-context-mismatch")
            key = canonical(_key(row, obj.key_columns))
            require(key not in seen, "source-key-conflict")
            seen[key] = row
            rows.append(row)
        rows_by_object[name] = rows
        if rows and "CalculationVersion" in rows[0]:
            versions = {canonical(r["CalculationVersion"]) for r in rows}
            if len(versions) == 1 and rows[0]["CalculationVersion"]["t"] == "string":
                contexts[name]["calculation_version"] = rows[0]["CalculationVersion"]["v"]
    mapping_document = mapping.model_dump(mode="json")
    mapping_document["codec"] = {"version": CODEC_VERSION, "fingerprint": CODEC_FINGERPRINT}
    # Dataset/snapshot/run identities are observations, not the mapping meaning.
    for field in ("snapshot_uid", "dataset_uid", "ingest_uid"):
        mapping_document.pop(field)
    mapping_hash = digest("mapping", mapping_document)
    identities, index = {}, {}
    for name, rows in rows_by_object.items():
        for row in rows:
            identity = _identity(mapping, objects[name], row)
            key = canonical(_key(row, objects[name].key_columns))
            ident_hash = digest("identity", identity)
            require(ident_hash not in identities or identities[ident_hash] == identity,
                    "identity-hash-conflict")
            require(ident_hash not in identities, "duplicate-managed-identity")
            identities[ident_hash] = identity
            index[(name, key)] = ident_hash

    def resolve(target_name: str, values: dict, pairs: list[tuple[str, str]]) -> str:
        require(target_name in rows_by_object, "endpoint-source-unadmitted")
        target = objects[target_name]
        require([left for left, _ in pairs] == target.key_columns, "endpoint-key-invalid")
        require(all(right in values for _, right in pairs), "endpoint-key-invalid")
        key = canonical(_key({left: values[right] for left, right in pairs}, target.key_columns))
        require((target_name, key) in index, "source-orphan")
        return index[(target_name, key)]

    records = []
    for name, rows in rows_by_object.items():
        obj = objects[name]
        for row in rows:
            identity = _identity(mapping, obj, row)
            endpoints = {}
            for endpoint in obj.endpoints:
                require(objects[endpoint.object_name].kind == "entity", "endpoint-kind-invalid")
                endpoints[endpoint.direction] = resolve(endpoint.object_name, row, endpoint.key_columns)
            inputs = []
            for rule in obj.inputs:
                if rule.json_column is None:
                    require(not rule.array_path, "input-mapping-invalid")
                    values = [row]
                else:
                    require(rule.json_column in row and row[rule.json_column]["t"] == "string",
                            "input-mapping-invalid")
                    nested = decode(row[rule.json_column]["v"].encode("utf-8"))
                    for part in rule.array_path:
                        require(type(nested) is dict and part in nested, "input-mapping-invalid")
                        nested = nested[part]
                    require(type(nested) is list and len(nested) <= 200, "input-mapping-invalid")
                    values = []
                    for item in nested:
                        require(type(item) is dict, "input-mapping-invalid")
                        converted = {}
                        for target_column, local_column in rule.key_columns:
                            require(local_column in item, "input-key-invalid")
                            physical = metadata[rule.object_name][target_column]["type_name"]
                            tag = {"varchar": "string", "int": "integer", "bigint": "integer",
                                   "bit": "boolean", "date": "date"}.get(physical)
                            require(tag is not None, "physical-type-unsupported")
                            value = item[local_column]
                            if tag == "integer":
                                require(type(value) is int, "input-key-invalid")
                                value = str(value)
                            converted[local_column] = typed(tag, value)
                        values.append(converted)
                for values_row in values:
                    inputs.append((rule.role, resolve(rule.object_name, values_row, rule.key_columns)))
            require(obj.kind != "evidence" or bool(inputs), "evidence-inputs-unavailable")
            require(all(column in row for column in obj.property_columns.values()), "mapping-invalid")
            content = {
                "format": "ontology-source-record-v1", "state": "present",
                "properties": {p: row[c] for p, c in obj.property_columns.items()},
                "source_record": {"context": contexts[name], "key": identity["key"],
                                  "raw_capture_sha256": hashes[name]},
                "snapshot_uid": mapping.snapshot_uid, "contract_uid": mapping.contract_uid,
                "catalog_revision": mapping.catalog_revision, "mapping_hash": mapping_hash,
                "source_as_of": {"known": True, "value": contexts[name]["snapshot"]},
                "validity": {"known": False}, "calculation_run": {
                    "uid": None, "availability": "unavailable-not-evidenced",
                }, "visibility_rule_reference": obj.visibility_rule_reference,
                "endpoint_identities": endpoints,
                "input_identities": [[role, identity_hash] for role, identity_hash in inputs],
            }
            records.append(PreparedRecord(
                identity=identity, identity_hash=digest("identity", identity),
                content=content, content_hash=digest("record-content", content),
                endpoint_identities=endpoints, input_identities=inputs,
            ))
    source_manifest = {
        "source_uid": mapping.source_uid, "registry_id": mapping.registry_id,
        "registry_revision": mapping.registry_revision,
        "capture_manifest_sha256": mapping.capture_manifest_sha256,
        "raw_capture_hashes": hashes, "contexts": contexts,
        "mapping_hash": mapping_hash, "coverage": [c.model_dump(mode="json") for c in coverage],
        "capture_atomic": False, "hosted_obo_proven": False, "gold_recalculated": False,
        "codec": {"version": CODEC_VERSION, "fingerprint": CODEC_FINGERPRINT},
        "fabric_item_kind": {"value": "unknown", "verified": False, "caveat": caveat},
        "coverage_basis": "verified configured SQL-source objects",
        "capture_interval": {"started_at": manifest["started_at_utc"],
                             "completed_at": manifest["completed_at_utc"]},
    }
    return PreparedDataset(
        mapping=mapping, mapping_hash=mapping_hash, source_manifest=source_manifest,
        source_manifest_hash=digest("source-manifest", source_manifest), records=records,
        coverage=coverage, raw_capture_hashes=hashes, history_status="baseline-only",
        raw_manifest_base64=base64.b64encode(raw_manifest).decode("ascii"),
        raw_captures_base64={name: base64.b64encode(raw).decode("ascii")
                             for name, raw in captures.items()},
        history_gaps=["Earlier source changes unavailable; capture was sequential, not atomic."],
    )
