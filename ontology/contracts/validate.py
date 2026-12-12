"""Validate local catalog definitions without connecting to Fabric or Foundry."""

import argparse
from datetime import datetime
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError


ROOT = Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT / "catalog.schema.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def unique_records(records, label):
    indexed = {}
    for record in records:
        identity = record["id"]
        if identity in indexed:
            raise ValueError(f"Duplicate {label} ID: {identity}")
        indexed[identity] = record
    return indexed


def validate_catalog(catalog):
    try:
        VALIDATOR.validate(catalog)
    except ValidationError as error:
        location = ".".join(str(part) for part in error.absolute_path) or "catalog"
        raise ValueError(f"{location}: {error.message}") from None

    sources = unique_records(catalog["sources"], "source")
    entities = unique_records(catalog["entity_types"], "entity type")
    unique_records(catalog["relationship_types"], "relationship type")

    for record in [*catalog["entity_types"], *catalog["relationship_types"]]:
        properties = unique_records(record["properties"], f"{record['id']} property")
        binding = record["binding"]
        if binding["source_id"] not in sources:
            raise ValueError(f"{record['id']}: unknown source ID")
        if set(binding["property_columns"]) != set(properties):
            raise ValueError(f"{record['id']}: property mappings must match declared properties")

    for entity in entities.values():
        properties = {prop["id"]: prop for prop in entity["properties"]}
        for key in entity["key"]:
            if key not in properties or properties[key]["nullable"]:
                raise ValueError(f"{entity['id']}: keys must reference non-nullable properties")

    for relationship in catalog["relationship_types"]:
        for direction in ("source", "target"):
            endpoint = relationship[direction]
            entity = entities.get(endpoint["entity_type_id"])
            if entity is None:
                raise ValueError(f"{relationship['id']}: unknown {direction} entity type")
            if set(endpoint["key_columns"]) != set(entity["key"]):
                raise ValueError(f"{relationship['id']}: {direction} must map the complete entity key")
            if entity["binding"]["source_id"] != relationship["binding"]["source_id"]:
                raise ValueError(f"{relationship['id']}: cross-source relationships are not supported")

    governance = catalog["governance"]
    reviewed_at, published_at = governance["reviewed_at"], governance["published_at"]
    if (governance["reviewed_by"] is None) != (reviewed_at is None):
        raise ValueError("Review identity and timestamp must be supplied together")
    if governance["status"] == "draft" and published_at is not None:
        raise ValueError("A draft cannot have a publication timestamp")
    if reviewed_at is not None and published_at is not None:
        if datetime.fromisoformat(reviewed_at) > datetime.fromisoformat(published_at):
            raise ValueError("Publication cannot precede review")
    return catalog


def unique_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_catalog(path):
    catalog = json.loads(Path(path).read_text(), object_pairs_hook=unique_json_keys)
    return validate_catalog(catalog)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", nargs="?", type=Path, default=ROOT / "fixtures" / "supply-chain.catalog.json")
    args = parser.parse_args()
    try:
        catalog = load_catalog(args.catalog)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Catalog validation failed: {error}\n")
    print(f"Valid {catalog['governance']['status']} catalog: {catalog['catalog_id']} {catalog['catalog_version']}")


if __name__ == "__main__":
    main()
