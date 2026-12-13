"""I1/I6 contract evidence only: synthetic records, no transport or storage."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import operational_records as records
from operational_example import synthetic_scenario
from validate import SCHEMA, validate_catalog


ROOT = Path(__file__).resolve().parents[1]
GENERATION = "00000000-0000-4000-8000-000000000001"
OTHER_UID = "00000000-0000-4000-8000-000000000002"
NOON = "2026-12-01T12:00:00Z"


def canonical(value):
    """Test oracle, deliberately independent of the implementation serializer."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def by_role(group):
    return {r["definition_id"] or r["evidence_kind"]: r for r in group["records"]}


def seal(group):
    """Rebuild integrity fields so negative tests reach semantic checks.

    All identities, references, declarations, intervals and payloads are left as
    supplied by the test. This is not a call to the production _finish helper.
    """
    for record in group["records"]:
        record["key_hash"] = sha(record["key"])
        record["content_hash"] = sha({
            k: v for k, v in record.items() if k != "content_hash"
        })
    facts = sorted([
        {"role": r["definition_id"] or r["evidence_kind"], "key": r["key"],
         "segments": [{k: s[k] for k in ("effective_from", "effective_to", "payload")}
                      for s in r["segments"]]}
        for r in group["records"]
    ], key=lambda r: r["role"])
    snapshot = group["snapshot"]
    snapshot["manifest"]["input_hash"] = sha(facts)
    snapshot["manifest_hash"] = sha(snapshot["manifest"])
    group["provenance"]["input_manifest_hash"] = snapshot["manifest_hash"]
    dataset = group["dataset"]
    dataset["snapshot_manifest_hash"] = snapshot["manifest_hash"]
    dataset["manifest"] = {
        "domain": "ontology-synthetic-dataset-manifest-v1",
        **{k: dataset[k] for k in (
            "dataset_uid", "release_uid", "source_uid", "snapshot_uid",
            "snapshot_manifest_hash", "dataset_version", "calculation_version")},
        "members": sorted([
            {"record_uid": r["record_uid"], "revision": r["revision"],
             "segment_no": s["segment_no"], "content_hash": r["content_hash"]}
            for r in group["records"] for s in r["segments"]
        ], key=lambda m: (m["record_uid"], m["revision"], m["segment_no"])),
    }
    dataset["manifest_hash"] = sha(dataset["manifest"])
    if "change" in group:
        group["change"]["change_hash"] = sha({
            "domain": "ontology-synthetic-change-v1",
            "change": {k: v for k, v in group["change"].items() if k != "change_hash"},
            "group_hash": sha({k: v for k, v in group.items() if k != "change"}),
        })
    return group


def committed(command, stamp, previous_hash=None):
    group = json.loads(command.proposal)
    group["change"] = {
        "store_generation": command.expected_store_generation,
        "change_seq": stamp.change_seq, "recorded_at": stamp.recorded_at,
        "request_id": command.request_id, "actor_ref": command.actor_ref,
        "reason": command.reason, "origin": "mock-import", "previous_hash": previous_hash,
        "request_hash": sha({
            "domain": "ontology-synthetic-group-request-v1",
            "operation": "append-direct-dependency-group",
            "expected_store_generation": command.expected_store_generation,
            "expected_revisions": [list(p) for p in command.expected_revisions],
            "request_id": command.request_id, "actor_ref": command.actor_ref,
            "reason": command.reason, "proposal_hash": sha(group),
        }),
    }
    return seal(group)


class OperationalFixture:
    def setUp(self):
        # Fail at the boundary, rather than relying on an unavailable endpoint.
        for target in ("socket.socket", "socket.getaddrinfo", "sqlite3.connect"):
            guard = patch(target, side_effect=AssertionError("offline I1 boundary: " + target))
            guard.start()
            self.addCleanup(guard.stop)
        self.catalog = json.loads(
            (ROOT / "contracts/fixtures/supply-chain.catalog.json").read_text())
        # A detached mock release precondition, not publication or a new store.
        self.catalog["governance"].update(
            status="published", reviewed_by="demo-reviewers",
            reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z")
        self.schema = json.loads(
            (ROOT / "contracts/operational-direct-dependency.schema.json").read_text())
        self.validator = records.OperationalValidator(self.schema, SCHEMA, validate_catalog)
        self.scenario = synthetic_scenario(
            self.catalog, validator=self.validator, store_generation=GENERATION)
        self.baseline = committed(self.scenario.baseline, self.scenario.baseline_stamp)
        self.correction = committed(
            self.scenario.correction, self.scenario.correction_stamp,
            self.baseline["change"]["change_hash"])

    def reject(self, group, code=None, reseal=True):
        if reseal:
            seal(group)
        with self.assertRaises(records.OperationalError) as caught:
            self.validator.validate(canonical(group))
        if code:
            self.assertEqual(caught.exception.code, code)


class OperationalRecordTests(OperationalFixture, unittest.TestCase):
    def assert_schema_valid_group(self, group):
        """Check adversarial inputs are admitted by both public schemas."""
        validate_catalog(group["release"]["document"])
        Draft202012Validator(
            self.schema, format_checker=FormatChecker()).validate(group)

    def entity_replacements(self, roles, *, reuse_definition=False):
        """Declare real catalog entities, not merely relabel operational rows."""
        group = deepcopy(self.baseline)
        catalog = group["release"]["document"]
        rows = by_role(group)
        contracts = {c["contract_uid"]: c for c in group["contracts"]}
        supplier = next(d for d in catalog["entity_types"] if d["id"] == "supplier")
        for name in roles:
            definition = deepcopy(supplier)
            definition.update(id=name, name="Synthetic " + name)
            payload = deepcopy(rows["supplier"]["segments"][0]["payload"])
            key_field = "supplier-id"
            if name == "requires":
                relationship = next(d for d in catalog["relationship_types"]
                                    if d["id"] == name)
                definition["properties"] = deepcopy(relationship["properties"])
                definition["binding"] = deepcopy(relationship["binding"])
                payload = deepcopy(rows[name]["segments"][0]["payload"])
                key_field = "bom-id"
            definition["key"] = [key_field]
            catalog["entity_types"].append(definition)
            row = rows[name]
            definition_uid = row["definition_uid"]
            if name == "direct-dependency":
                definition_uid = rows["supplier"]["definition_uid"] if reuse_definition else OTHER_UID
            variant = {
                "kind": "entity", "definition_id": name,
                "definition_uid": definition_uid, "evidence_kind": None,
            }
            row.update(variant)
            contracts[row["contract_uid"]].update(variant)
            row["key"] = [[key_field, "string", payload[key_field]]]
            row["segments"][0].update(
                payload=payload, endpoints=[], input_links=[], calculation_uid=None)
        catalog["relationship_types"] = [
            d for d in catalog["relationship_types"] if d["id"] not in roles]
        group["release"]["release_hash"] = sha(catalog)
        return seal(group)

    def test_sc03_fixed_group_rejects_all_entity_roles_with_five_definition_uids(self):
        group = self.entity_replacements(
            ("supplies", "requires", "direct-dependency"), reuse_definition=True)
        self.assert_schema_valid_group(group)
        self.assertEqual({d["id"] for d in group["release"]["document"]["entity_types"]},
                         {"supplier", "part", "program", "supplies", "requires", "direct-dependency"})
        self.assertEqual([r["kind"] for r in group["records"]], ["entity"] * 6)
        self.assertEqual(len({c["definition_uid"] for c in group["contracts"]}), 5)
        self.assertEqual(by_role(group)["supplier"]["definition_uid"],
                         by_role(group)["direct-dependency"]["definition_uid"])
        self.reject(group, reseal=False)

    def test_sc03_fixed_group_rejects_missing_relationship_or_evidence_kinds(self):
        for roles in (("supplies",), ("requires",), ("direct-dependency",),
                      ("supplies", "requires", "direct-dependency")):
            with self.subTest(entity_roles=roles):
                group = self.entity_replacements(roles)
                self.assert_schema_valid_group(group)
                self.reject(group, reseal=False)

    def test_sc03_fixed_group_requires_distinct_definitions_and_null_evidence(self):
        for variant in ("reused-definition", "evidence-definition-id", "evidence-definition-uid"):
            with self.subTest(variant=variant):
                group = deepcopy(self.baseline)
                rows = by_role(group)
                if variant == "reused-definition":
                    row = rows["part"]
                    update = {"definition_uid": rows["supplier"]["definition_uid"]}
                else:
                    row = rows["direct-dependency"]
                    update = ({"definition_id": "direct-dependency"}
                              if variant == "evidence-definition-id"
                              else {"definition_uid": OTHER_UID})
                row.update(update)
                contract = next(c for c in group["contracts"]
                                if c["contract_uid"] == row["contract_uid"])
                contract.update(update)
                if variant == "reused-definition":
                    self.assert_schema_valid_group(seal(group))
                self.reject(group)

    def test_sc08_sc10_linked_sole_source_rejects_integer_boolean_coercion(self):
        for integer, boolean in ((1, True), (0, False)):
            with self.subTest(entity_value=integer, evidence_value=boolean):
                group = deepcopy(self.baseline)
                catalog = group["release"]["document"]
                part = next(d for d in catalog["entity_types"] if d["id"] == "part")
                flag = next(p for p in part["properties"] if p["id"] == "sole-source")
                flag["data_type"] = "integer"
                group["release"]["release_hash"] = sha(catalog)
                rows = by_role(group)
                rows["part"]["segments"][0]["payload"]["sole-source"] = integer
                rows["direct-dependency"]["segments"][0]["payload"]["sole-source"] = boolean
                seal(group)
                self.assert_schema_valid_group(group)
                # Both values satisfy their individual declarations. They are
                # nevertheless different JSON facts, including for 0 / false.
                self.assertIs(type(rows["part"]["segments"][0]["payload"]["sole-source"]), int)
                self.assertIs(type(rows["direct-dependency"]["segments"][0]["payload"]["sole-source"]), bool)
                self.assertNotEqual(canonical(integer), canonical(boolean))
                self.reject(group, reseal=False)

    def test_sc03_sc10_independent_six_record_oracle_and_manifests(self):
        for group, quantity, revision in (
                (self.baseline, 2, 1), (self.correction, 3, 2)):
            with self.subTest(quantity=quantity):
                result = self.validator.validate(canonical(group))
                roles = by_role(result)
                self.assertEqual(set(roles), {
                    "supplier", "part", "program", "supplies", "requires", "direct-dependency"})
                self.assertEqual([r["kind"] for r in roles.values()].count("entity"), 3)
                evidence = roles["direct-dependency"]
                self.assertIsNone(evidence["definition_uid"])
                self.assertIsNone(evidence["definition_id"])
                self.assertEqual(roles["requires"]["segments"][0]["payload"],
                                 {"bom-id": "DEMO-BOM-001", "bom-quantity": quantity})
                payload = evidence["segments"][0]["payload"]
                self.assertEqual(payload["bom-quantity"], quantity)
                self.assertEqual(payload["supplier-id"], "DEMO-SUP-001")
                self.assertEqual(payload["program-id"], "DEMO-PROG-001")
                self.assertFalse(payload["schedule-impact-calculated"])
                self.assertTrue(payload["is-synthetic"])
                self.assertEqual({r["revision"] for r in result["records"]}, {revision})
                self.assertEqual(result["release"]["release_hash"], sha(self.catalog))
                self.assertEqual(result["release"]["document"]["schema_version"], "1.0.0")
                self.assertEqual(result["snapshot"]["as_of_date"], "2026-12-01")
                self.assertEqual(result["source"]["source_id"], "quartermaster-gold")
                self.assertEqual(result["dataset"]["dataset_version"], "quartermaster-starter-v1")
                self.assertEqual(result["dataset"]["calculation_version"], "direct-dependency-v1")
                self.assertEqual(len(result["dataset"]["manifest"]["members"]), 6)
                self.assertEqual(result, seal(deepcopy(result)))
                result["records"][0]["segments"][0]["payload"].clear()
                self.assertTrue(group["records"][0]["segments"][0]["payload"])
        self.assertNotEqual(self.baseline["dataset"]["dataset_uid"],
                            self.correction["dataset"]["dataset_uid"])
        self.assertNotEqual(self.baseline["dataset"]["manifest_hash"],
                            self.correction["dataset"]["manifest_hash"])

    def test_sc10_exact_released_source_declarations_override_valid_manifests(self):
        for field in ("snapshot", "dataset_version", "calculation_version"):
            with self.subTest(field=field):
                group = deepcopy(self.baseline)
                declaration = group["release"]["document"]["sources"][0]
                if field == "snapshot":
                    declaration[field]["value"] = "2026-11-30"
                else:
                    declaration[field] = "different-version"
                group["release"]["release_hash"] = sha(group["release"]["document"])
                self.reject(group, "source-declaration-mismatch")

    def test_sc03_exact_contract_release_source_and_variant_references(self):
        cases = [
            ("dataset release", lambda g: g["dataset"].update(release_uid=OTHER_UID)),
            ("dataset snapshot", lambda g: g["dataset"].update(snapshot_uid=OTHER_UID)),
            ("snapshot source", lambda g: g["snapshot"].update(source_uid=OTHER_UID)),
            ("record source", lambda g: g["records"][0].update(source_uid=OTHER_UID)),
            ("record release", lambda g: g["records"][0].update(release_uid=OTHER_UID)),
            ("contract source", lambda g: g["contracts"][0].update(source_uid=OTHER_UID)),
            ("contract release", lambda g: g["contracts"][0].update(release_uid=OTHER_UID)),
            ("contract format", lambda g: g["contracts"][0].update(schema_hash="0" * 64)),
            ("missing contract", lambda g: g["records"][0].update(contract_uid=OTHER_UID)),
            ("entity evidence", lambda g: g["records"][0].update(evidence_kind="direct-dependency")),
            ("evidence definition", lambda g: by_role(g)["direct-dependency"].update(
                definition_uid=OTHER_UID, definition_id="supplier")),
            ("wrong entity variant", lambda g: g["records"][0].update(kind="relationship")),
            ("unknown source", lambda g: g["source"].update(source_id="other-source")),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                group = deepcopy(self.baseline)
                mutate(group)
                self.reject(group)

    def test_sc01_sc06_sc10_tampering_is_not_silently_repaired(self):
        for name, mutate in [
            ("release", lambda g: g["release"]["document"].update(name="changed")),
            ("snapshot", lambda g: g["snapshot"]["manifest"].update(input_hash="0" * 64)),
            ("dataset member", lambda g: g["dataset"]["manifest"]["members"].pop()),
            ("duplicate member", lambda g: g["dataset"]["manifest"]["members"].append(
                deepcopy(g["dataset"]["manifest"]["members"][0]))),
            ("record", lambda g: g["records"][0]["segments"][0]["payload"].update(
                **{"supplier-id": "DEMO-SUP-999"})),
            ("change", lambda g: g["change"].update(reason="rewritten")),
        ]:
            with self.subTest(name=name):
                group = deepcopy(self.baseline)
                mutate(group)
                before = canonical(group)
                self.reject(group, reseal=False)
                self.assertEqual(canonical(group), before)

    def test_sc02_identity_preserves_all_qualifiers_types_order_and_bytes(self):
        record = self.baseline["records"][0]
        identity = records.qualified_identity(self.baseline, record)
        for field in ("tenant_uid", "workspace_uid", "source_uid", "source_id"):
            with self.subTest(field=field):
                group = deepcopy(self.baseline)
                group["source"][field] = OTHER_UID if field != "source_id" else "other-source"
                self.assertNotEqual(identity, records.qualified_identity(group, record))
        variants = [
            [["a", "string", "1"], ["b", "integer", 1]],
            [["b", "integer", 1], ["a", "string", "1"]],
            [["a", "string", "1"]],
            [["a", "integer", 1]],
            [["a", "boolean", True]],
            [["a", "string", " 1"]],
        ]
        encoded = [records.qualified_identity(self.baseline, {**record, "key": key})
                   for key in variants]
        self.assertEqual(len(set(encoded)), len(variants))
        for field, value in (("kind", "relationship"), ("definition_uid", OTHER_UID),
                             ("definition_id", "part"), ("evidence_kind", "direct-dependency")):
            self.assertNotEqual(identity, records.qualified_identity(
                self.baseline, {**record, field: value}))

    def test_sc02_forced_digest_collision_rejects_instead_of_merging(self):
        real_sha = hashlib.sha256

        def colliding(data):
            value = json.loads(data)
            if isinstance(value, dict) and set(value) == {
                    "source", "kind", "definition_uid", "definition_id", "evidence_kind", "key"}:
                return real_sha(b"forced-test-identity-collision")
            return real_sha(data)

        with patch.object(records.hashlib, "sha256", side_effect=colliding):
            self.reject(deepcopy(self.baseline), "identity-collision-or-duplicate", reseal=False)

    def test_sc02_full_typed_composite_entity_and_relationship_keys(self):
        catalog = deepcopy(self.catalog)
        supplier = catalog["entity_types"][0]
        for field, kind, column in (
                ("supplier-region", "string", "SupplierRegion"),
                ("supplier-edition", "integer", "SupplierEdition"),
                ("supplier-active", "boolean", "SupplierActive")):
            supplier["properties"].append({
                **deepcopy(supplier["properties"][0]), "id": field, "data_type": kind})
            supplier["key"].append(field)
            supplier["binding"]["property_columns"][field] = column
            catalog["relationship_types"][0]["source"]["key_columns"][field] = column
        validate_catalog(catalog)
        scenario = synthetic_scenario(catalog, validator=self.validator, store_generation=GENERATION)
        group = committed(scenario.baseline, scenario.baseline_stamp)
        self.validator.validate(canonical(group))
        supplier_key = by_role(group)["supplier"]["key"]
        self.assertEqual(supplier_key, [
            ["supplier-id", "string", "DEMO-SUP-001"],
            ["supplier-region", "string", "DEMO-KEY-001"],
            ["supplier-edition", "integer", 1], ["supplier-active", "boolean", True]])
        edge_key = by_role(group)["supplies"]["key"]
        self.assertEqual(edge_key[:4], [[f"source.{n}", t, v] for n, t, v in supplier_key])
        for role in ("supplier", "supplies"):
            for operation in ("omit", "reorder", "bool-as-int", "int-as-bool", "null", "float"):
                with self.subTest(role=role, operation=operation):
                    bad = deepcopy(group)
                    key = by_role(bad)[role]["key"]
                    if operation == "omit":
                        key.pop(1)
                    elif operation == "reorder":
                        key[0], key[1] = key[1], key[0]
                    elif operation == "bool-as-int":
                        key[2][2] = True
                    elif operation == "int-as-bool":
                        key[3][2] = 1
                    elif operation == "null":
                        key[1][2] = None
                    else:
                        key[2][2] = 1.0
                    self.reject(bad)

    def test_sc07_sc08_endpoints_and_exact_evidence_links(self):
        cases = [
            ("wrong endpoint", lambda g: by_role(g)["requires"]["segments"][0]["endpoints"][0].update(
                record_uid=by_role(g)["supplier"]["record_uid"])),
            ("missing endpoint", lambda g: by_role(g)["supplies"]["segments"][0]["endpoints"].pop()),
            ("wrong revision", lambda g: by_role(g)["direct-dependency"]["segments"][0]["input_links"][0].update(revision=2)),
            ("wrong segment", lambda g: by_role(g)["direct-dependency"]["segments"][0]["input_links"][0].update(segment_no=2)),
            ("missing input", lambda g: by_role(g)["direct-dependency"]["segments"][0]["input_links"].pop()),
            ("cycle", lambda g: by_role(g)["direct-dependency"]["segments"][0]["input_links"][0].update(
                record_uid=by_role(g)["direct-dependency"]["record_uid"])),
            ("wrong quantity", lambda g: by_role(g)["direct-dependency"]["segments"][0]["payload"].update(
                **{"bom-quantity": 3})),
            ("wrong calculation", lambda g: by_role(g)["direct-dependency"]["segments"][0].update(calculation_uid=OTHER_UID)),
            ("wrong ingest", lambda g: by_role(g)["supplier"]["segments"][0].update(ingest_uid=OTHER_UID)),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                group = deepcopy(self.baseline)
                mutate(group)
                self.reject(group)

    def test_sc06_sc07_sc08_segment_partition_coverage_and_gaps(self):
        group = deepcopy(self.baseline)
        supplier = by_role(group)["supplier"]
        first = supplier["segments"][0]
        second = deepcopy(first)
        first["effective_to"] = NOON
        second.update(segment_no=2, effective_from=NOON)
        supplier["segments"].append(second)
        evidence = by_role(group)["direct-dependency"]["segments"][0]
        link = deepcopy(next(l for l in evidence["input_links"] if l["role"] == "supplier"))
        link["segment_no"] = 2
        evidence["input_links"].append(link)
        seal(group)
        self.validator.validate(canonical(group))
        self.assertEqual(len(group["dataset"]["manifest"]["members"]), 7)
        for name, mutate in [
            ("gap", lambda g: by_role(g)["supplier"]["segments"][1].update(
                effective_from="2026-12-01T12:00:00.000001Z")),
            ("overlap", lambda g: by_role(g)["supplier"]["segments"][1].update(
                effective_from="2026-12-01T11:59:59Z")),
            ("duplicate segment", lambda g: by_role(g)["supplier"]["segments"][1].update(segment_no=1)),
            ("missing coverage link", lambda g: by_role(g)["direct-dependency"]["segments"][0]["input_links"].pop()),
        ]:
            with self.subTest(name=name):
                bad = deepcopy(group)
                mutate(bad)
                self.reject(bad)

    def test_sc10_strict_payload_types_and_unsupported_variants(self):
        for role, field, values in [
            ("requires", "bom-quantity", [True, 2.0, None, "2", 0, -1]),
            ("part", "sole-source", [1, "true", None]),
            ("direct-dependency", "is-synthetic", [False, 1]),
            ("direct-dependency", "schedule-impact-calculated", [True, 0]),
        ]:
            for value in values:
                with self.subTest(role=role, field=field, value=value):
                    group = deepcopy(self.baseline)
                    by_role(group)[role]["segments"][0]["payload"][field] = value
                    self.reject(group)
        for name, mutate in [
            ("format", lambda g: g.update(schema_version="99.0.0")),
            ("remote payload", lambda g: g["records"][0]["segments"][0].update(artifact_url="https://invalid.example")),
            ("delete", lambda g: g["records"][0]["segments"][0].update(operation="delete")),
            ("unknown evidence", lambda g: by_role(g)["direct-dependency"].update(evidence_kind="risk-score")),
            ("unapproved release", lambda g: g["release"]["document"]["governance"].update(status="draft")),
        ]:
            with self.subTest(name=name):
                group = deepcopy(self.baseline)
                mutate(group)
                self.reject(group)

    def test_sc01_ev01_strict_json_and_no_remote_schema_resolution(self):
        for encoded in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}',
                        b'{"x":1.0}', b'{"x":1e0}', b'[]', b'\xff', b'{"x":9007199254740992}'):
            with self.subTest(encoded=encoded):
                with self.assertRaises(records.OperationalError):
                    records.decode_json(encoded)
        for reference in ("https://invalid.example/schema", "file:///not-a-schema"):
            schema = deepcopy(self.schema)
            schema["properties"]["records"]["$ref"] = reference
            with self.subTest(reference=reference):
                with self.assertRaisesRegex(records.OperationalError, "contract-unsupported"):
                    records.OperationalValidator(schema, SCHEMA, validate_catalog)

    def assert_safe_public_error(self, encoded, code):
        with self.assertRaises(records.OperationalError) as caught:
            self.validator.validate(encoded)
        error = caught.exception
        self.assertIs(type(error), records.OperationalError)
        self.assertEqual(error.code, code)
        # Exact public representations exclude payloads and parser diagnostics.
        self.assertEqual(error.args, (code,))
        self.assertEqual(str(error), code)
        self.assertEqual(repr(error), f"OperationalError({code!r})")

    def test_sc01_public_validator_bounds_5000_digit_integer_tokens_and_bytes(self):
        baseline = canonical(self.baseline)
        self.assertLess(len(baseline), records.MAX_BYTES)
        self.assertEqual(
            self.validator.validate(baseline.ljust(records.MAX_BYTES, b" ")),
            self.baseline)
        self.assert_safe_public_error(
            baseline.ljust(records.MAX_BYTES + 1, b" "), "request-too-large")

        quantity = b'"bom-quantity":2'
        self.assertIn(quantity, baseline)
        for sign in (b"", b"-"):
            # Construct a JSON token, not a Python int subject to int/str limits.
            token = sign + b"1234567890" * 500
            encoded = baseline.replace(quantity, b'"bom-quantity":' + token, 1)
            self.assertLess(len(encoded), records.MAX_BYTES)
            for size, code in (
                    (len(encoded), "validation-failed"),
                    (records.MAX_BYTES, "validation-failed"),
                    (records.MAX_BYTES + 1, "request-too-large")):
                with self.subTest(sign=sign, byte_count=size):
                    self.assert_safe_public_error(encoded.ljust(size, b" "), code)

    def test_sc01_public_validator_preserves_strict_json_error_codes(self):
        for encoded, code in (
                (b'{"x":1,"x":2}', "duplicate-json-key"),
                (b'{"x":NaN}', "contract-unsupported"),
                (b'{"x":Infinity}', "contract-unsupported"),
                (b'{"x":-Infinity}', "contract-unsupported"),
                (b'{"x":1.0}', "contract-unsupported"),
                (b'{"x":1e0}', "contract-unsupported"),
                (b'{"x":9007199254740992}', "validation-failed"),
                (b'{"x":-9007199254740992}', "validation-failed"),
                (b'[]', "validation-failed"),
                (b'\xff', "validation-failed"),
                ('{"x":1}', "validation-failed"),
                (bytearray(b'{"x":1}'), "validation-failed"),
                (True, "validation-failed"),
                (None, "validation-failed")):
            with self.subTest(encoded=encoded):
                self.assert_safe_public_error(encoded, code)

    def test_i1_imports_have_no_io_network_driver_or_runtime_activation(self):
        script = """
import builtins, importlib, io, jsonschema, pathlib, socket, sqlite3, sys
from unittest.mock import patch
def deny(*args, **kwargs):
    raise AssertionError('I1 import attempted I/O or activation')
before = set(sys.modules)
with patch.object(builtins, 'open', deny), patch.object(io, 'open', deny), \\
     patch.object(pathlib.Path, 'read_text', deny), \\
     patch.object(socket, 'socket', deny), patch.object(socket, 'getaddrinfo', deny), \\
     patch.object(sqlite3, 'connect', deny):
    for name in ('operational_records', 'operational_history', 'operational_example'):
        importlib.import_module(name)
loaded = set(sys.modules) - before
for prefix in ('azure', 'openai', 'pyodbc', 'mssql', 'sqlalchemy', 'api',
               'local_api', 'publication', 'local_tools'):
    assert not any(n == prefix or n.startswith(prefix + '.') for n in loaded), prefix
print('pure imports')
"""
        result = subprocess.run(
            [sys.executable, "-B", "-c", script], cwd=ROOT, capture_output=True,
            text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "pure imports")


if __name__ == "__main__":
    unittest.main()
