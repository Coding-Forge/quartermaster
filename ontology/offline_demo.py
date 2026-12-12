"""One deterministic dependency question using local fixtures, never a live agent."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from contracts.validate import unique_json_keys
from local_catalog import FixtureAccess, LocalCatalog


ROOT = Path(__file__).resolve().parent
MAX_EVIDENCE_ROWS = 200
LIMITATIONS = [
    "Offline synthetic fixture proof with mocked permissions, not real authentication or live Fabric access.",
    "No matches may mean an unknown supplier, missing snapshot or no permitted dependency; not no global impact.",
    "Recorded direct dependencies do not establish material readiness or program delivery slip.",
]


def object_identity(binding):
    return tuple(binding[key] for key in ("source_id", "object_schema", "object_name"))


def dependency_plan(context):
    entities = {item["id"]: item for item in context["entity_types"]}
    relationships = {item["id"]: item for item in context["relationship_types"]}
    try:
        supplier, part, program = (entities[key] for key in ("supplier", "part", "program"))
        supplies, requires = (relationships[key] for key in ("supplies", "requires"))
        if (
            supplies["source"]["entity_type_id"] != "supplier"
            or supplies["target"]["entity_type_id"] != "part"
            or requires["source"]["entity_type_id"] != "program"
            or requires["target"]["entity_type_id"] != "part"
        ):
            raise ValueError("Incompatible dependency relationship direction.")
        definitions = [supplier, part, program, supplies, requires]
        if len({object_identity(item["binding"]) for item in definitions}) != 1:
            raise ValueError("The offline proof supports a single evidence object, not joins.")
        columns = {}
        for name, entity in (("supplier", supplier), ("part", part), ("program", program)):
            if len(entity["key"]) != 1:
                raise ValueError("The offline proof requires single-property entity keys.")
            key = entity["key"][0]
            prop = next(item for item in entity["properties"] if item["id"] == key)
            if prop["data_type"] != "string":
                raise ValueError("The offline proof requires string identifiers.")
            columns[name] = entity["binding"]["property_columns"][key]
        for endpoint, entity in (
            (supplies["source"], supplier), (supplies["target"], part),
            (requires["source"], program), (requires["target"], part),
        ):
            key = entity["key"][0]
            if endpoint["key_columns"][key] != entity["binding"]["property_columns"][key]:
                raise ValueError("Endpoint columns do not match the same-row entity bindings.")
        columns["bom"] = requires["binding"]["property_columns"]["bom-id"]
        if len(set(columns.values())) != len(columns):
            raise ValueError("Dependency identities require distinct columns.")
        if context["source"]["calculation_version"] != "direct-dependency-v1":
            raise ValueError("Unsupported dependency calculation contract.")
        if any(
            prop["data_type"] not in ("string", "integer", "boolean")
            for item in definitions for prop in item["properties"]
        ):
            raise ValueError("Unsupported property type for this offline proof.")
        return {
            "catalog": {key: context[key] for key in (
                "catalog_id", "catalog_version", "schema_version", "status",
                "development_draft", "metadata_policy_ref",
            )},
            "source": context["source"],
            "object": requires["binding"],
            "columns": columns,
            "definitions": definitions,
        }
    except (KeyError, StopIteration):
        raise ValueError("Catalog is missing definitions required for the dependency proof.") from None


class FixtureEvidence:
    def __init__(self, path):
        self._data = json.loads(Path(path).read_text(), object_pairs_hook=unique_json_keys)

    def read(self, plan, access, supplier_id):
        data = self._data
        if (
            not isinstance(data, dict) or set(data) != {"source_id", "object_schema", "object_name", "rows"}
            or not isinstance(data["rows"], list) or any(not isinstance(row, dict) for row in data["rows"])
        ):
            raise ValueError("Invalid offline evidence fixture.")
        columns, source = plan["columns"], plan["source"]
        if any(not isinstance(row.get(columns["program"]), str) for row in data["rows"]):
            raise ValueError("Offline evidence requires a program identifier on every row.")
        rows = [
            row for row in data["rows"]
            if row.get(columns["supplier"]) == supplier_id
            and row.get(columns["program"]) in access.program_ids
            and row.get(source["snapshot"]["column"]) == source["snapshot"]["value"]
        ]
        return deepcopy({**data, "rows": rows[:MAX_EVIDENCE_ROWS + 1]})


def checked_projection(definition, row):
    projected = {}
    types = {"string": str, "integer": int, "boolean": bool}
    for prop in definition["properties"]:
        column = definition["binding"]["property_columns"][prop["id"]]
        if column not in row:
            raise ValueError("Evidence is missing a mapped property.")
        value = row[column]
        if value is None:
            if not prop["nullable"]:
                raise ValueError("Evidence contains a null required property.")
        elif type(value) is not types[prop["data_type"]]:
            raise ValueError("Evidence property type does not match the catalog.")
        projected[prop["id"]] = value
    return projected


def supplier_dependencies(catalog, evidence_source, access, *, source_id, supplier_id):
    if not isinstance(supplier_id, str) or not re.fullmatch(r"DEMO-SUP-[0-9]{3,8}", supplier_id):
        raise ValueError("A synthetic supplier identifier is required.")
    context = catalog.describe_source(access, source_id)
    if not access.program_ids:
        raise PermissionError("No program access is configured for this fixture caller.")
    plan = dependency_plan(context)
    data = evidence_source.read(plan, access, supplier_id)
    if (
        not isinstance(data, dict)
        or any(data.get(key) != plan["object"][key] for key in ("source_id", "object_schema", "object_name"))
        or not isinstance(data.get("rows"), list)
        or len(data["rows"]) > MAX_EVIDENCE_ROWS
    ):
        raise ValueError("Evidence object or row bound does not match the approved plan.")
    columns, source = plan["columns"], plan["source"]
    programs, evidence, identities = {}, {}, {}
    for row in data["rows"]:
        if (
            not isinstance(row, dict)
            or row.get(columns["supplier"]) != supplier_id
            or not isinstance(row.get(columns["program"]), str)
            or row.get(columns["program"]) not in access.program_ids
            or row.get(source["snapshot"]["column"]) != source["snapshot"]["value"]
            or row.get("DatasetVersion") != source["dataset_version"]
            or row.get("CalculationVersion") != source["calculation_version"]
            or row.get("IsSynthetic") is not True
            or row.get("ScheduleImpactCalculated") is not False
        ):
            raise ValueError("Evidence violates caller scope, snapshot or calculation/classification.")
        ids = {key: row.get(column) for key, column in columns.items()}
        for key, prefix in (("supplier", "SUP"), ("part", "PART"), ("program", "PROG"), ("bom", "BOM")):
            if not isinstance(ids[key], str) or not re.fullmatch(rf"DEMO-{prefix}-[0-9]{{3,8}}", ids[key]):
                raise ValueError("Evidence contains an invalid synthetic identifier.")
        for definition in plan["definitions"]:
            projected = checked_projection(definition, row)
            if definition["id"] == "requires" and "bom-quantity" in projected:
                quantity = projected["bom-quantity"]
                if type(quantity) is not int or quantity <= 0:
                    raise ValueError("Direct BOM dependency quantity must be positive.")
            if "key" in definition:
                key = (definition["id"], *(projected[prop] for prop in definition["key"]))
            elif definition["id"] == "supplies":
                key = ("supplies", ids["supplier"], ids["part"])
            else:
                key = ("requires", ids["program"], ids["part"])
            if key in identities and identities[key] != projected:
                raise ValueError("Conflicting facts for an entity or relationship.")
            identities[key] = projected
        record = {"supplier_id": ids["supplier"], "program_id": ids["program"], "part_id": ids["part"]}
        if ids["bom"] in evidence and evidence[ids["bom"]] != record:
            raise ValueError("A BOM identifier refers to conflicting dependencies.")
        evidence[ids["bom"]] = record
        programs.setdefault(ids["program"], set()).add(ids["part"])
    return {
        "mode": "offline-fixture",
        "question": f"Which programs depend on {supplier_id}?",
        "status": "answered" if programs else "no_matching_authorized_evidence",
        "answer": (
            "Recorded authorized program dependencies: " + ", ".join(sorted(programs)) + "."
            if programs else "No matching evidence in the requested authorized snapshot; this is not proof of no global impact."
        ),
        "catalog": {key: context[key] for key in (
            "catalog_id", "catalog_version", "schema_version", "status", "development_draft",
        )},
        "source": {
            **{key: plan["object"][key] for key in ("source_id", "object_schema", "object_name")},
            "snapshot": source["snapshot"], "dataset_version": source["dataset_version"],
            "calculation_version": source["calculation_version"],
        },
        "supplier_id": supplier_id,
        "authorized_program_scope": sorted(access.program_ids),
        "programs": [
            {"program_id": program, "part_ids": sorted(parts)}
            for program, parts in sorted(programs.items())
        ],
        "evidence": [{"bom_id": bom, **record} for bom, record in sorted(evidence.items())],
        "schedule_impact_calculated": False,
        "limitations": LIMITATIONS.copy(),
    }


def assigned_supplier_dependencies(store, actor, evidence_source, access, *, use_case_id, supplier_id):
    resolved = store.resolve_assignment(actor, use_case_id)
    document = resolved["catalog"]
    result = supplier_dependencies(
        LocalCatalog.from_published_document(document), evidence_source, access,
        source_id="quartermaster-gold", supplier_id=supplier_id,
    )
    return {
        **result,
        "assignment": {
            "use_case_id": resolved["use_case_id"], "revision": resolved["assignment_revision"],
            "catalog_id": document["catalog_id"], "catalog_version": document["catalog_version"],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "contracts/fixtures/supply-chain.catalog.json")
    parser.add_argument("--evidence", type=Path, default=ROOT / "examples/supply-chain.evidence.json")
    parser.add_argument("--supplier-id", default="DEMO-SUP-001")
    parser.add_argument("--allow-draft", action="store_true", help="Consume a draft only for this offline development proof.")
    args = parser.parse_args()
    access = FixtureAccess(
        frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
        frozenset({"DEMO-PROG-001"}),
    )
    try:
        result = supplier_dependencies(
            LocalCatalog(args.catalog, allow_draft=args.allow_draft),
            FixtureEvidence(args.evidence), access,
            source_id="quartermaster-gold", supplier_id=args.supplier_id,
        )
    except (OSError, ValueError, PermissionError) as error:
        parser.exit(1, f"Offline proof failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
