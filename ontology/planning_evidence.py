"""Prepare unapproved local logical inputs, never a planner request or execution authority.

The CLI config envelope is exactly:
  {"schema_version":"1.0.0","mode":"offline-local-input-preparation",
   "expected_assignment":{"use_case_id":str,"revision":int,
                          "catalog_id":str,"catalog_version":str},
   "source_id":str,"expected_snapshot":"2026-12-01",
   "actor":{"principal_id":str,"roles":[str],"catalog_ids":[str],"use_case_ids":[str]},
   "access":{"metadata_policy_refs":[str],"source_ids":[str],"program_ids":[str]}}
All fields are required; unknown fields, duplicate keys and nonfinite numbers
are forbidden. Policies are operator-supplied mocks, not authentication.

Release hash domain ``ontology-published-canonical-document-v1`` means SHA-256
of the entire resolved catalog (including governance), canonically serialized
as below, not SQLite bytes. Projection digests have the same serialization and
SHA-256 semantics as qualification_run.input_fingerprint, without importing it.
Paths/ancestors are trusted owner-controlled local configuration and must remain
stable during preparation. The reservation prevents cooperative store writers,
not filesystem-owner tampering. An exported bundle cannot track revocation.
"""

from copy import deepcopy
from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile

from jsonschema import Draft202012Validator

from async_planning import project_planner_input
from contracts.validate import unique_json_keys, validate_catalog
from local_catalog import CatalogAccess
from local_tools import TOOL_SCHEMAS, call_tool
from planning_acceptance import AcceptanceError, corpus_reference, load_corpus
from planning_sdk.run_ledger import SMOKE_CASE_IDS
from publication import WorkflowActor, WorkflowConflict, resolve_assignment_on_connection


MAX_JSON_BYTES = 1024 * 1024
EXPECTED_SNAPSHOT = "2026-12-01"
RELEASE_HASH_DOMAIN = "ontology-published-canonical-document-v1"
_REPO = Path(__file__).resolve().parent.parent
_LOCAL = _REPO / "ontology" / ".local"
_SMOKE_IDS = ("known-supplier", "unknown-fixture-supplier", "metadata-without-program-access")
_MESSAGES = {
    "invalid-config": "Invalid or unavailable local preparation configuration.",
    "admission-denied": "Workflow, metadata or the required source is not admitted.",
    "pin-conflict": "The exact active synthetic publication pin is unavailable or changed.",
    "store-unavailable": "The existing local publication store is unavailable or invalid.",
    "invalid-destination": "An existing permitted local output directory is required.",
    "prelink-failure": "Local input preparation failed before output publication; no output was linked.",
    "postlink-durability": "Local output durability could not be confirmed; a complete output may exist.",
}
_WARNINGS = [
    "Free text is unsanitized; inspect it locally before any disclosure.",
    "Operator-supplied identities and policies are local mocks only, not authentication.",
    "Human acceptance and external-disclosure approval remain pending.",
    "Logical inputs are not the final SDK request; SDK-profile evidence remains pending.",
    "This bundle grants no live inference, evidence execution or publication authority.",
]


class PreparationError(ValueError):
    """Only fixed codes/messages are safe for operator-facing diagnostics."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(_MESSAGES[code])


@dataclass(frozen=True)
class PreparationConfig:
    expected_assignment: dict
    source_id: str
    expected_snapshot: str
    actor: WorkflowActor
    access: CatalogAccess


@dataclass(frozen=True)
class PreparationReceipt:
    """Safe local handle and counts only; no questions, projections or policy."""

    local_ref: str
    sha256: str
    case_count: int
    projection_count: int
    byte_count: int


def _object(properties):
    return {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False,
    }


_STRINGS = {"type": "array", "uniqueItems": True, "items": {"type": "string"}}
_ASSIGNMENT = TOOL_SCHEMAS["execute_query_plan"]["properties"]["expected_assignment"]
_SOURCE = TOOL_SCHEMAS["get_semantic_context"]["properties"]["source_id"]
_CONFIG_VALIDATOR = Draft202012Validator(_object({
    "schema_version": {"const": "1.0.0"},
    "mode": {"const": "offline-local-input-preparation"},
    "expected_assignment": _ASSIGNMENT,
    "source_id": _SOURCE,
    "expected_snapshot": {"const": EXPECTED_SNAPSHOT},
    "actor": _object({
        "principal_id": {"type": "string"}, "roles": _STRINGS,
        "catalog_ids": _STRINGS, "use_case_ids": _STRINGS,
    }),
    "access": _object({
        "metadata_policy_refs": _STRINGS, "source_ids": _STRINGS, "program_ids": _STRINGS,
    }),
}))


def _canonical(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False,
    ).encode("utf-8")


def _nonfinite(value):
    raise ValueError("Nonfinite JSON is not supported.")


def load_preparation_config(path: str | Path) -> PreparationConfig:
    """Read at most 1 MiB of strict JSON; grant nothing beyond the explicit mock policy."""
    try:
        with Path(path).open("rb") as stream:
            encoded = stream.read(MAX_JSON_BYTES + 1)
        if len(encoded) > MAX_JSON_BYTES:
            raise ValueError
        value = json.loads(encoded, object_pairs_hook=unique_json_keys, parse_constant=_nonfinite)
        if not _CONFIG_VALIDATOR.is_valid(value):
            raise ValueError
        actor = WorkflowActor(
            principal_id=value["actor"]["principal_id"],
            **{key: frozenset(value["actor"][key]) for key in ("roles", "catalog_ids", "use_case_ids")},
        )
        access = CatalogAccess(**{key: frozenset(items) for key, items in value["access"].items()})
        _validate_inputs(
            value["expected_assignment"], value["source_id"], value["expected_snapshot"], actor, access,
        )
        return PreparationConfig(
            deepcopy(value["expected_assignment"]), value["source_id"],
            value["expected_snapshot"], actor, access,
        )
    except (OSError, ValueError, TypeError, RecursionError, UnicodeError) as error:
        raise PreparationError("invalid-config") from error


def _validate_inputs(assignment, source_id, snapshot, actor, access):
    if (
        not Draft202012Validator(_ASSIGNMENT).is_valid(assignment)
        or type(assignment["revision"]) is not int
        or not Draft202012Validator(_SOURCE).is_valid(source_id)
        or snapshot != EXPECTED_SNAPSHOT
        or not isinstance(actor, WorkflowActor)
        or not isinstance(access, CatalogAccess)
    ):
        raise PreparationError("invalid-config")


def _destination(path: str | Path) -> Path:
    try:
        destination = Path(path).resolve(strict=True)
        # A symlinked .local must not exempt another checkout directory.
        local = _LOCAL.resolve()
        if (
            not destination.is_dir()
            or destination.is_relative_to(_REPO)
            and not (local == _LOCAL and destination.is_relative_to(local))
        ):
            raise PreparationError("invalid-destination")
        return destination
    except (OSError, ValueError, RuntimeError) as error:
        raise PreparationError("invalid-destination") from error


def _store_path(path: str | Path) -> Path:
    try:
        resolved = Path(path).resolve(strict=True)
        if not stat.S_ISREG(resolved.stat().st_mode):
            raise PreparationError("store-unavailable")
        return resolved
    except (OSError, ValueError, RuntimeError) as error:
        raise PreparationError("store-unavailable") from error


def _corpus():
    try:
        corpus = load_corpus()
        if (
            corpus["scope"] != "local-mocked-sdk-only" or corpus["review_status"] != "proposed"
            or tuple(SMOKE_CASE_IDS) != _SMOKE_IDS
        ):
            raise PreparationError("prelink-failure")
        indexed = {case["id"]: case for case in corpus["cases"]}
        cases = [indexed[case_id] for case_id in SMOKE_CASE_IDS]
        for case in cases:
            expected = case["expected"]
            if (
                expected["outcome"] != "planned" or expected["sdk_calls"] != 2
                or expected["metadata_tools"] != ["discover_sources", "get_semantic_context"]
                or expected["plan"]["operation"] != "supplier_dependencies"
            ):
                raise PreparationError("prelink-failure")
        return corpus_reference(corpus), cases
    except (AcceptanceError, KeyError, TypeError) as error:
        raise PreparationError("prelink-failure") from error


class _ConnectionReader:
    """Nonowning tool reader: every resolution uses the reserved caller connection."""

    def __init__(self, connection, expected_assignment):
        self.connection = connection
        self.expected_assignment = expected_assignment
        self.release_sha256 = None

    def resolve_assignment(self, actor, use_case_id):
        try:
            resolved = resolve_assignment_on_connection(self.connection, actor, use_case_id)
            document = validate_catalog(resolved["catalog"])
            assignment = {
                "use_case_id": resolved["use_case_id"], "revision": resolved["assignment_revision"],
                "catalog_id": document["catalog_id"], "catalog_version": document["catalog_version"],
            }
            if (
                assignment != self.expected_assignment
                or document["governance"]["status"] != "published"
                or document["is_synthetic"] is not True
            ):
                raise PreparationError("pin-conflict")
            digest = hashlib.sha256(_canonical(document)).hexdigest()
            if self.release_sha256 is not None and digest != self.release_sha256:
                raise PreparationError("pin-conflict")
            self.release_sha256 = digest
            return resolved
        except PermissionError as error:
            raise PreparationError("admission-denied") from error
        except WorkflowConflict as error:
            raise PreparationError("pin-conflict") from error
        except PreparationError:
            raise
        except (ValueError, KeyError, IndexError, TypeError, RecursionError, UnicodeError) as error:
            raise PreparationError("store-unavailable") from error


def _tool(reader, actor, access, assignment, name, arguments):
    try:
        response = call_tool(
            reader, actor, None, access, use_case_id=assignment["use_case_id"],
            name=name, arguments=arguments,
        )
        if response["assignment"] != assignment:
            raise PreparationError("pin-conflict")
        reader.resolve_assignment(actor, assignment["use_case_id"])
        return response
    except PermissionError as error:
        raise PreparationError("admission-denied") from error
    except PreparationError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        raise PreparationError("prelink-failure") from error


def _case_inputs(reader, actor, access, assignment, source_id, snapshot, cases):
    records = []
    for case in cases:
        if case["expected"]["plan"]["source_id"] != source_id:
            raise PreparationError("invalid-config")
        case_access = (
            replace(access, program_ids=frozenset())
            if case["id"] == "metadata-without-program-access" else access
        )
        discovery = _tool(reader, actor, case_access, assignment, "discover_sources", {})
        # Deliberately identical filtering and ordering to the shared async core.
        candidates = [
            source for source in discovery["sources"]
            if "supplier_dependencies" in source["supported_operations"]
        ]
        if (
            len(candidates) != 1 or candidates[0]["source_id"] != source_id
            or candidates[0]["snapshot"]["value"] != snapshot
        ):
            raise PreparationError("admission-denied")
        context = _tool(
            reader, actor, case_access, assignment, "get_semantic_context", {"source_id": source_id},
        )["context"]
        if context["source"]["id"] != source_id or context["source"]["snapshot"]["value"] != snapshot:
            raise PreparationError("pin-conflict")
        inputs = (
            ("select_source", {"question": case["question"], "sources": candidates}),
            ("plan", {
                "question": case["question"], "selected_source_id": source_id, "semantic_context": context,
            }),
        )
        stages = {}
        for stage, data in inputs:
            projection = project_planner_input(stage, data)
            stages[stage] = {
                "projection": projection, "sha256": hashlib.sha256(_canonical(projection)).hexdigest(),
            }
        records.append({"case_id": case["id"], **stages})
    return records


def prepare_planning_evidence(
    *, store: str | Path, actor: WorkflowActor, access: CatalogAccess,
    expected_assignment: dict, source_id: str, expected_snapshot: str, output_dir: str | Path,
) -> PreparationReceipt:
    """Persist exactly six unapproved projections, holding one SQLite reservation through export.

    The output directory must already exist outside the checkout or under actual
    ontology/.local/. A content-addressed filename is single-use, even for equal
    bytes. A postlink-durability error may leave a complete final artifact; it is
    never removed, replaced or retried here.
    """
    _validate_inputs(expected_assignment, source_id, expected_snapshot, actor, access)
    assignment = deepcopy(expected_assignment)
    destination, database = _destination(output_dir), _store_path(store)
    connection = None
    directory_fd = staging_fd = None
    staging_path = None
    linked = False
    try:
        try:
            # as_uri escapes ?, #, %, spaces and non-ASCII path characters.
            connection = sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=5)
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN IMMEDIATE")
            reader = _ConnectionReader(connection, assignment)
            reader.resolve_assignment(actor, assignment["use_case_id"])
            corpus_ref, cases = _corpus()
            records = _case_inputs(
                reader, actor, access, assignment, source_id, expected_snapshot, cases,
            )
            bundle = {
                "schema_version": "1.0.0", "mode": "offline-local-input-preparation",
                "status": "UNAPPROVED", "scope": "offline-local-input-review",
                "human_acceptance": "pending", "external_disclosure": "pending", "sdk_profile": "pending",
                "expected_assignment": assignment,
                "release": {"hash_domain": RELEASE_HASH_DOMAIN, "sha256": reader.release_sha256},
                "corpus_ref": corpus_ref, "source_id": source_id, "snapshot": expected_snapshot,
                "cases": records, "warnings": _WARNINGS,
            }
            encoded = _canonical(bundle)
            if len(encoded) > MAX_JSON_BYTES:
                raise PreparationError("prelink-failure")
            digest = hashlib.sha256(encoded).hexdigest()
            filename = f"planning-inputs-{digest}.json"
            receipt = PreparationReceipt(filename, digest, 3, 6, len(encoded))
            directory_fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
            staging_fd, temporary = tempfile.mkstemp(prefix=".planning-inputs-", suffix=".tmp", dir=destination)
            staging_path = Path(temporary)
            os.fchmod(staging_fd, 0o600)
            remaining = memoryview(encoded)
            while remaining:
                written = os.write(staging_fd, remaining)
                if written <= 0:
                    raise PreparationError("prelink-failure")
                remaining = remaining[written:]
            os.fsync(staging_fd)
            os.close(staging_fd)
            staging_fd = None
            reader.resolve_assignment(actor, assignment["use_case_id"])
            final_corpus_ref, _ = _corpus()
            if final_corpus_ref != corpus_ref:
                raise PreparationError("prelink-failure")
            os.link(staging_path, destination / filename)
            linked = True
            staging_path.unlink()
            staging_path = None
            os.fsync(directory_fd)
        finally:
            # Nested finally blocks still release all owned resources if cleanup fails.
            try:
                if staging_fd is not None:
                    os.close(staging_fd)
            finally:
                try:
                    if staging_path is not None:
                        staging_path.unlink()
                finally:
                    try:
                        if directory_fd is not None:
                            os.close(directory_fd)
                    finally:
                        if connection is not None:
                            try:
                                connection.rollback()
                            finally:
                                connection.close()
    except PreparationError as error:
        if linked:
            raise PreparationError("postlink-durability") from error
        raise
    except sqlite3.Error as error:
        raise PreparationError("postlink-durability" if linked else "store-unavailable") from error
    except (OSError, ValueError, TypeError, KeyError, RecursionError, UnicodeError) as error:
        raise PreparationError("postlink-durability" if linked else "prelink-failure") from error
    return receipt
