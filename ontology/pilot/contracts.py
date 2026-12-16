"""Strict transport contracts. Catalog grammar remains contracts/validate.py."""

import hashlib
import json
import math
import re
from pathlib import Path
from datetime import datetime
from typing import Annotated, Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from contracts.validate import validate_catalog

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_BYTES = (ROOT / "contracts/catalog.schema.json").read_bytes()
SCHEMA = json.loads(SCHEMA_BYTES)
SCHEMA_HASH = hashlib.sha256(SCHEMA_BYTES).hexdigest()
VALIDATOR_HASH = hashlib.sha256((ROOT / "contracts/validate.py").read_bytes()).hexdigest()
MAX_REVISION = 9007199254740991
Id = Annotated[str, StringConstraints(pattern=SCHEMA["$defs"]["id"]["pattern"], max_length=128)]
Version = Annotated[str, StringConstraints(pattern=SCHEMA["properties"]["catalog_version"]["pattern"], max_length=128)]
Text = Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r"\S")]
Hash = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Revision = Annotated[int, Field(ge=1, le=MAX_REVISION)]
AssignmentRevision = Annotated[int, Field(ge=0, le=MAX_REVISION)]
Role = Literal["editor", "reviewer", "publisher"]
State = Literal["draft", "validated", "reviewed", "published", "retired"]
Action = Literal["seed-draft", "copy-draft", "save-draft", "validate", "review", "publish", "retire", "assign", "unassign"]
Guid = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")]
def utc_timestamp(value: str) -> str:
    datetime.fromisoformat(value)
    return value


UTC = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z$"), AfterValidator(utc_timestamp)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class PilotError(Exception):
    def __init__(self, status: int, code: str, outcome: str = "not-applicable"):
        self.status, self.code, self.outcome = status, code, outcome
        super().__init__(code)


def json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def decode_json(raw: bytes, maximum: int = 1048576) -> Any:
    if len(raw) > maximum:
        raise PilotError(413, "request-too-large")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError()
            result[key] = value
        return result

    def inspect(value, depth=0):
        if depth > 32:
            raise ValueError()
        if isinstance(value, str):
            value.encode("utf-8", errors="strict")
        elif isinstance(value, float) and not math.isfinite(value):
            raise ValueError()
        elif isinstance(value, dict):
            for key, item in value.items():
                inspect(key, depth + 1)
                inspect(item, depth + 1)
        elif isinstance(value, list):
            for item in value:
                inspect(item, depth + 1)

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        inspect(value)
        return value
    except (ValueError, UnicodeError, RecursionError):
        raise PilotError(400, "request-invalid") from None


def catalog_document(value: dict) -> dict:
    try:
        decode_json(json_bytes(value), 786432)
        validate_catalog(value)
        if len(value["catalog_version"]) > 128:
            raise ValueError()
    except (ValueError, TypeError, KeyError, PilotError):
        raise ValueError("catalog-invalid") from None
    return value


class ReleasePin(Strict):
    catalog_id: Id
    catalog_version: Version
    release_id: Guid
    published_revision: Revision
    release_sha256: Hash


class Validation(Strict):
    document_sha256: Hash
    schema_sha256: Hash


class Review(Strict):
    reviewer_ref: Id
    reviewed_at: UTC
    document_sha256: Hash


class VersionSummary(Strict):
    catalog_id: Id
    catalog_version: Version
    revision: Revision
    state: State
    document_sha256: Hash
    release: ReleasePin | None


class VersionRecord(VersionSummary):
    catalog: dict[str, Any]
    validation: Validation | None
    review: Review | None

    _catalog = field_validator("catalog")(catalog_document)

    @model_validator(mode="after")
    def workflow_bindings(self):
        if (self.catalog["catalog_id"] != self.catalog_id
                or self.catalog["catalog_version"] != self.catalog_version):
            raise ValueError("record-binding-invalid")
        governance = self.catalog["governance"]
        released = self.state in ("published", "retired")
        if released != (self.release is not None):
            raise ValueError("release-binding-invalid")
        if not released and (governance["status"] != "draft" or any(
            governance[k] is not None for k in ("reviewed_by", "reviewed_at", "published_at")
        )):
            raise ValueError("draft-binding-invalid")
        if (self.validation is not None) != (self.state != "draft"):
            raise ValueError("validation-binding-invalid")
        if (self.review is not None) != (self.state in ("reviewed", "published", "retired")):
            raise ValueError("review-binding-invalid")
        if self.validation is not None:
            if self.validation.schema_sha256 != SCHEMA_HASH:
                raise ValueError("schema-binding-invalid")
            if not released and self.validation.document_sha256 != self.document_sha256:
                raise ValueError("validation-binding-invalid")
        if self.review is not None and self.validation is not None:
            if self.review.document_sha256 != self.validation.document_sha256:
                raise ValueError("review-binding-invalid")
        if self.release is not None:
            if (self.release.catalog_id != self.catalog_id
                    or self.release.catalog_version != self.catalog_version
                    or self.release.published_revision > self.revision
                    or self.release.release_sha256 != self.document_sha256
                    or governance["status"] != "published"
                    or self.review is None
                    or governance["reviewed_by"] != self.review.reviewer_ref
                    or governance["reviewed_at"] != self.review.reviewed_at):
                raise ValueError("release-binding-invalid")
        return self


class Assignment(Strict):
    use_case_id: Id
    revision: AssignmentRevision
    target: ReleasePin | None
    target_state: Literal["published", "retired"] | None


class Event(Strict):
    revision: Revision
    action: Action
    request_id: Guid
    actor_ref: Id
    occurred_at: UTC
    document_sha256: Hash | None
    previous_target: ReleasePin | None
    target: ReleasePin | None


T = TypeVar("T")


class Page(Strict, Generic[T]):
    items: list[T]
    next_after: str | int | None


class CopyDraft(Strict):
    source_catalog_id: Id
    source_version: Version
    expected_source_revision: Revision
    catalog_version: Version
    name: Text
    description: Text
    change_summary: Text


class SaveDraft(Strict):
    expected_revision: Revision
    catalog: dict[str, Any]

    _catalog = field_validator("catalog")(catalog_document)


class Transition(Strict):
    expected_revision: Revision


class Assign(Strict):
    expected_revision: AssignmentRevision
    target: ReleasePin


class Unassign(Strict):
    expected_revision: AssignmentRevision


class Subject(Strict):
    tenant_id: Guid
    oid: Guid
    person_ref: Id
    policy_digest: Hash
    schema_sha256: Hash
    validator_sha256: Hash
    migration_sha256: Hash


class CatalogName(Strict):
    catalog_id: Id
    name: Text


class Resolution(Strict):
    assignment_revision: Revision
    target: ReleasePin
