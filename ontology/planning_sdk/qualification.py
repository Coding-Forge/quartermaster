"""Local compatibility records, not signed approvals or permission for live inference."""

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform

from jsonschema import Draft202012Validator, FormatChecker

from async_planning import (
    MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, MAX_PLANNER_INPUT_BYTES, MAX_PLANNER_OUTPUT_BYTES,
    MAX_QUESTION_CHARACTERS, PlanningLimits, _INSTRUCTIONS, _INSTRUCTIONS_VERSION, wire_schema,
)
from contracts.validate import unique_json_keys
from planning_acceptance import AcceptanceError, corpus_reference, load_corpus
from planning_sdk.adapter import (
    GOVERNMENT_AUTHORITY, GOVERNMENT_SCOPE, PROJECT_API_VERSION, RESPONSES_API_VERSION, PlannerSettings,
)


_ROOT = Path(__file__).resolve().parents[1]
_MAX_MANIFEST_BYTES = 64 * 1024
_PACKAGES = (
    "azure-ai-projects", "azure-identity", "azure-core", "openai", "httpx", "httpx2", "aiohttp", "jsonschema",
)
_FILES = (
    "async_planning.py", "local_planning.py", "local_tools.py", "local_catalog.py", "offline_demo.py", "publication.py",
    "contracts/validate.py", "contracts/catalog.schema.json", "planning_sdk/adapter.py",
    "planning_sdk/planning.py", "planning_sdk/qualification.py", "pyproject.toml", "uv.lock",
    "planning_acceptance.py", "contracts/planning-acceptance.schema.json",
    "contracts/fixtures/planning-acceptance.corpus.json",
    "planning_sdk/qualification_run.py", "planning_sdk/run_ledger.py",
)
_REFERENCE = {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"}


def _record(properties):
    return {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False,
    }


_TARGET_SCHEMA = _record({key: _REFERENCE for key in (
    "model_name", "model_version", "deployment_type", "region", "upgrade_policy",
    "credential_profile_ref", "token_counter_ref",
)})
_TIMESTAMP = {"type": "string", "format": "date-time", "pattern": r"Z$"}
_MANIFEST_SCHEMA = _record({
    "schema_version": {"const": "1.0.0"},
    "scope": {"const": "local-mocked-sdk-only"},
    "status": {"enum": ["draft", "mock-verified"]},
    "profile": {"type": "object"},
    "review": {"oneOf": [
        {"type": "null"},
        _record({
            "reviewed_at": _TIMESTAMP, "expires_at": _TIMESTAMP,
            "test_report_ref": _REFERENCE, "synthetic_corpus_ref": _REFERENCE,
            "boundary_review_ref": _REFERENCE,
        }),
    ]},
})
_TARGET_VALIDATOR = Draft202012Validator(_TARGET_SCHEMA)
_MANIFEST_VALIDATOR = Draft202012Validator(_MANIFEST_SCHEMA, format_checker=FormatChecker())


class QualificationError(ValueError):
    pass


def _utc_now():
    return datetime.now(timezone.utc)


def _json(value):
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeError):
        raise QualificationError("The qualification record must contain finite JSON only.") from None
    if len(encoded) > _MAX_MANIFEST_BYTES:
        raise QualificationError("The qualification record exceeds its local size limit.")
    return encoded


def qualification_profile(settings, target, *, limits=None):
    """Snapshot local compatibility and separately supplied target declarations; never query Azure."""
    if not isinstance(settings, PlannerSettings) or not settings.enabled:
        raise QualificationError("Explicit enabled Government settings are required for a compatibility profile.")
    _json(target)
    if not _TARGET_VALIDATOR.is_valid(target):
        raise QualificationError("A complete trusted target declaration with nonsecret references is required.")
    limits = PlanningLimits() if limits is None else limits
    if not isinstance(limits, PlanningLimits):
        raise QualificationError("Explicit bounded planning limits are required.")
    try:
        packages = {name: version(name) for name in _PACKAGES}
        files = {name: hashlib.sha256((_ROOT / name).read_bytes()).hexdigest() for name in _FILES}
        acceptance_corpus_ref = corpus_reference(load_corpus())
    except (OSError, PackageNotFoundError, AcceptanceError):
        raise QualificationError("The local planning implementation or SDK dependency snapshot is unavailable.") from None
    return {
        "settings": {
            "project_endpoint": settings.project_endpoint, "deployment": settings.deployment,
            "auth_mode": settings.auth_mode, "authority": GOVERNMENT_AUTHORITY, "scope": GOVERNMENT_SCOPE,
            "project_api_version": PROJECT_API_VERSION, "responses_api_version": RESPONSES_API_VERSION,
        },
        "target": deepcopy(target),
        "acceptance_corpus_ref": acceptance_corpus_ref,
        "runtime": {"python": platform.python_version(), "packages": packages},
        "contracts": {
            "instructions_version": _INSTRUCTIONS_VERSION,
            "instructions_sha256": hashlib.sha256(_INSTRUCTIONS.encode("utf-8")).hexdigest(),
            "wire_sha256": hashlib.sha256(_json({
                stage: wire_schema(stage) for stage in ("select_source", "plan")
            })).hexdigest(),
            "files_sha256": files,
        },
        "limits": {
            **asdict(limits), "max_planner_calls": 2, "max_metadata_tool_calls": 2,
            "max_question_characters": MAX_QUESTION_CHARACTERS, "max_input_bytes": MAX_PLANNER_INPUT_BYTES,
            "max_output_bytes": MAX_PLANNER_OUTPUT_BYTES, "max_input_tokens": MAX_INPUT_TOKENS,
            "max_output_tokens": MAX_OUTPUT_TOKENS,
        },
    }


def draft_qualification_manifest(settings, target, *, limits=None):
    """Build an unapproved in-memory record; no file writes or automatic verification."""
    return {
        "schema_version": "1.0.0", "scope": "local-mocked-sdk-only", "status": "draft",
        "profile": qualification_profile(settings, target, limits=limits), "review": None,
    }


def load_qualification_manifest(path):
    """Read only the caller's explicit local JSON path; return untrusted data for validation."""
    try:
        with Path(path).open("rb") as stream:
            encoded = stream.read(_MAX_MANIFEST_BYTES + 1)
        if len(encoded) > _MAX_MANIFEST_BYTES:
            raise ValueError
        document = json.loads(encoded, object_pairs_hook=unique_json_keys)
        _json(document)
        return document
    except (OSError, ValueError, TypeError, RecursionError, UnicodeError):
        raise QualificationError("Invalid or unavailable local qualification JSON.") from None


def validate_qualification(manifest, settings, target, *, limits=None, now=None):
    """Fail closed on stale/incompatible mock evidence; this never establishes live authorization."""
    _json(manifest)
    if not _MANIFEST_VALIDATOR.is_valid(manifest):
        raise QualificationError("Invalid local qualification record.")
    if manifest["status"] != "mock-verified" or manifest["review"] is None:
        raise QualificationError("A reviewed mock-verified record is required; drafts cannot pass.")
    now = _utc_now() if now is None else now
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise QualificationError("An explicit timezone-aware validation time is required.")
    review = manifest["review"]
    reviewed_at = datetime.fromisoformat(review["reviewed_at"])
    expires_at = datetime.fromisoformat(review["expires_at"])
    if not reviewed_at <= now < expires_at:
        raise QualificationError("The local qualification review is future-dated or expired.")
    expected = qualification_profile(settings, target, limits=limits)
    if review["synthetic_corpus_ref"] != expected["acceptance_corpus_ref"]:
        raise QualificationError("The mock review must reference the exact proposed acceptance corpus.")
    if _json(manifest["profile"]) != _json(expected):
        raise QualificationError("The planning target, implementation, dependencies or limits changed; requalification is required.")
