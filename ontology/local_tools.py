"""Fixture-only governed tool contracts; no MCP transport, model or live discovery."""

from copy import deepcopy

from jsonschema import Draft202012Validator

from contracts.validate import SCHEMA
from local_catalog import CatalogAccess, LocalCatalog
from offline_demo import dependency_plan, supplier_dependencies
from publication import WorkflowConflict


def _object(properties):
    return {
        "type": "object", "properties": properties,
        "required": list(properties), "additionalProperties": False,
    }


_ID = {"type": "string", "pattern": SCHEMA["$defs"]["id"]["pattern"], "maxLength": 128}
_ASSIGNMENT = _object({
    "use_case_id": _ID, "revision": {"type": "integer", "minimum": 1},
    "catalog_id": _ID,
    "catalog_version": {"type": "string", "pattern": SCHEMA["properties"]["catalog_version"]["pattern"]},
})
TOOL_SCHEMAS = {
    "discover_sources": _object({}),
    "get_semantic_context": _object({"source_id": _ID}),
    "execute_query_plan": _object({
        "operation": {"const": "supplier_dependencies"},
        "source_id": _ID,
        "supplier_id": {"type": "string", "pattern": "^DEMO-SUP-[0-9]{3,8}$"},
        "expected_assignment": _ASSIGNMENT,
    }),
}
_VALIDATORS = {name: Draft202012Validator(schema) for name, schema in TOOL_SCHEMAS.items()}
_FIXTURE_OBJECT = ("quartermaster-gold", "dbo", "qm_gold_exposure_evidence")
_DESCRIPTIONS = {
    "discover_sources": "List admitted sources in the use case's current pin, not live Fabric inventory.",
    "get_semantic_context": "Read admitted source definitions and mappings from the current published pin.",
    "execute_query_plan": "Execute a bounded fixture dependency plan only if its reviewed pin still matches.",
}


def tool_definitions():
    return {
        "mode": "offline-fixture",
        "tools": [
            {"name": name, "description": _DESCRIPTIONS[name], "input_schema": deepcopy(schema)}
            for name, schema in TOOL_SCHEMAS.items()
        ],
        "limitations": "Local Python/HTTP contracts only; not MCP, live discovery or authentication.",
    }


def call_tool(store, actor, evidence, access, *, use_case_id, name, arguments):
    validator = _VALIDATORS.get(name)
    if validator is None or not validator.is_valid(arguments):
        raise ValueError("Unsupported local tool or invalid arguments; use the advertised tool schema.")
    if not isinstance(access, CatalogAccess):
        raise PermissionError("No offline tool access is configured for this test actor.")
    resolved = store.resolve_assignment(actor, use_case_id)
    document = resolved["catalog"]
    reader = LocalCatalog.from_published_document(document)
    assignment = {
        "use_case_id": resolved["use_case_id"], "revision": resolved["assignment_revision"],
        "catalog_id": document["catalog_id"], "catalog_version": document["catalog_version"],
    }
    if document["governance"]["metadata_policy_ref"] not in access.metadata_policy_refs:
        raise PermissionError("Catalog metadata is not admitted for this fixture caller.")
    if name == "discover_sources":
        sources = []
        for source in document["sources"]:
            if source["id"] not in access.source_ids:
                continue
            context = reader.describe_source(access, source["id"])
            operations = []
            try:
                plan = dependency_plan(context)
                if tuple(plan["object"][key] for key in ("source_id", "object_schema", "object_name")) == _FIXTURE_OBJECT:
                    operations.append("supplier_dependencies")
            except ValueError:
                pass
            sources.append({
                "source_id": source["id"], "description": source["description"],
                "snapshot": source["snapshot"], "supported_operations": operations,
            })
        return {"mode": "offline-fixture", "assignment": assignment, "sources": sources}
    context = reader.describe_source(access, arguments["source_id"])
    if name == "get_semantic_context":
        return {"mode": "offline-fixture", "assignment": assignment, "context": context}
    if arguments["expected_assignment"] != assignment:
        raise WorkflowConflict("The ontology pin changed; discover and review a new plan before execution.")
    plan = dependency_plan(context)
    if tuple(plan["object"][key] for key in ("source_id", "object_schema", "object_name")) != _FIXTURE_OBJECT:
        raise ValueError("The plan does not target the registered fixture evidence object.")
    result = supplier_dependencies(
        reader, evidence, access, source_id=arguments["source_id"], supplier_id=arguments["supplier_id"],
    )
    return {**result, "assignment": assignment}
