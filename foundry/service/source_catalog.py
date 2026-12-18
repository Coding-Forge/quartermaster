"""Default-off hosted source-catalog identity and model boundaries.

The target database profile is deliberately separate from Warehouse validation.
No environment credentials, target inference or service-identity SQL path exists.
"""

from contextlib import contextmanager
from dataclasses import dataclass
import os
import re
import struct
from types import MappingProxyType
from typing import Callable, Literal, Protocol
from uuid import UUID

import pyodbc
from pydantic import BaseModel, ConfigDict, Field, StrictStr

from delegated_identity import Caller, exchange_token
from delegated_probe import vault_certificate_credential
from delegated_identity import canonical_guid
from source_catalog_contract import (
    MAX_ANSWER_BYTES, MAX_ARTIFACT_BYTES, OBJECT_NAME, OBJECT_SCHEMA, SourceCatalogError, SourceCatalogPin,
    canonical_json_bytes, match_source_pin, source_answer_provenance, validate_source_answer,
    validate_source_artifact, validate_source_pin,
)
from source_dependencies import (
    DependencySlice, SourceAdmissionError, SourceEvidenceError, SourceStaleError,
    read_dependencies,
)


@dataclass(frozen=True)
class DiscoveredSource:
    """Minimized admitted metadata, supplied only by the protected reader."""

    registration_id: str
    title: str
    source_scope: str
    description: str


@dataclass(frozen=True)
class SourceInspection:
    context: dict
    expected_pin: object


class SourceCatalogSession(Protocol):
    """Request-local injection seam; implementations must check admission and pins."""

    def discover_sources(self) -> tuple[DiscoveredSource, ...]: ...

    def get_source_context(self, registration_id: str) -> SourceInspection: ...

    def check_current(self, registration_id: str, expected_pin: object) -> None: ...

    def supplier_dependencies(
        self, registration_id: str, *, operation: Literal["supplier_dependencies"],
        supplier_id: str, expected_pin: object,
    ) -> dict: ...

    def close(self) -> None: ...


class SourceRequestError(ValueError):
    pass


class SourceCatalogRouting(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow: Literal["source_catalog"]
    source_scope: StrictStr = Field(min_length=1, max_length=256)


class SourceCatalogQuestionResponse(BaseModel):
    """HTTP envelope only; shared validate_source_answer owns tool-result validation."""

    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    status: Literal["answered", "no_matching_authorized_evidence"]
    answer: StrictStr = Field(min_length=1, max_length=16000)
    routing: SourceCatalogRouting
    tool_result: dict


@dataclass(frozen=True)
class SourceSqlProfile:
    server: str
    database: str
    endpoint_kind: Literal["catalog_target", "source_warehouse"]

    def __post_init__(self):
        suffixes = {
            "catalog_target": "high-database",
            "source_warehouse": "high-datawarehouse",
        }
        suffix = suffixes.get(self.endpoint_kind)
        if (
            suffix is None or not isinstance(self.server, str)
            or not re.fullmatch(
                r"[A-Za-z0-9-]+\." + suffix + r"\.fabric\.microsoft\.us", self.server,
            )
        ):
            raise ValueError("An explicit Government SQL profile is required.")
        if (
            not isinstance(self.database, str) or not 1 <= len(self.database) <= 128
            or self.database != self.database.strip()
            or any(ord(char) < 32 for char in self.database)
        ):
            raise ValueError("An explicit SQL database is required.")


@dataclass(frozen=True)
class SourceRegistration:
    registration_id: str
    target: SourceSqlProfile
    source: SourceSqlProfile
    pin: SourceCatalogPin
    source_id: str
    source_slice: DependencySlice

    def __post_init__(self):
        if (
            not isinstance(self.registration_id, str)
            or not re.fullmatch(r"[a-z][a-z0-9._-]{0,127}", self.registration_id)
            or not isinstance(self.target, SourceSqlProfile)
            or self.target.endpoint_kind != "catalog_target"
            or not isinstance(self.source, SourceSqlProfile)
            or self.source.endpoint_kind != "source_warehouse"
            or not isinstance(self.pin, SourceCatalogPin)
            or not isinstance(self.source_id, str) or not 1 <= len(self.source_id) <= 128
            or not isinstance(self.source_slice, DependencySlice)
            or self.source_slice.object_schema != OBJECT_SCHEMA
            or self.source_slice.object_name != OBJECT_NAME
        ):
            raise ValueError("An exact protected source registration is required.")


@dataclass(frozen=True)
class SourceCatalogConfiguration:
    registrations: tuple[SourceRegistration, ...]
    admissions: object

    def __post_init__(self):
        if (
            not isinstance(self.registrations, tuple) or not 1 <= len(self.registrations) <= 200
            or any(not isinstance(item, SourceRegistration) for item in self.registrations)
            or len({item.registration_id for item in self.registrations}) != len(self.registrations)
            or not isinstance(self.admissions, dict) or not self.admissions
        ):
            raise ValueError("Explicit protected registrations and caller admissions are required.")
        known = {item.registration_id for item in self.registrations}
        admissions = {}
        for object_id, registrations in self.admissions.items():
            subject = canonical_guid(object_id)
            if (
                not isinstance(registrations, (list, tuple)) or not registrations
                or any(not isinstance(item, str) or item not in known for item in registrations)
                or len(set(registrations)) != len(registrations)
            ):
                raise ValueError("Caller admission must name exact protected registrations.")
            admissions[subject] = tuple(registrations)
        object.__setattr__(self, "admissions", MappingProxyType(admissions))

    def admitted(self, object_id):
        allowed = self.admissions.get(object_id, ())
        return tuple(item for item in self.registrations if item.registration_id in allowed)


def configuration_from_environment():
    """Explicit trusted metadata configuration; no source/target or credential defaults."""
    from source_catalog_contract import decode_source_json

    raw = os.environ.get("QUARTERMASTER_SOURCE_CATALOG_CONFIG")
    if not isinstance(raw, str) or not raw:
        raise ValueError("QUARTERMASTER_SOURCE_CATALOG_CONFIG is required when enabled.")
    value = decode_source_json(raw.encode("utf-8"))
    if not isinstance(value, dict) or set(value) != {"registrations", "admissions"}:
        raise ValueError("Invalid source catalog configuration.")
    registrations = []
    if not isinstance(value["registrations"], list):
        raise ValueError("Explicit source registrations are required.")
    for item in value["registrations"]:
        if not isinstance(item, dict) or set(item) != {
            "registration_id", "target", "source", "pin", "source_id", "source_slice",
        }:
            raise ValueError("Invalid source registration.")
        if not isinstance(item["source_slice"], dict) or set(item["source_slice"]) != {
            "object_schema", "object_name", "supplier_ids", "program_ids", "snapshot",
        } or any(
            not isinstance(item["source_slice"][field], list)
            for field in ("supplier_ids", "program_ids")
        ):
            raise ValueError("Invalid source slice.")
        registrations.append(SourceRegistration(
            registration_id=item["registration_id"],
            target=SourceSqlProfile(**item["target"]),
            source=SourceSqlProfile(**item["source"]),
            pin=validate_source_pin(canonical_json_bytes(item["pin"])),
            source_id=item["source_id"],
            source_slice=DependencySlice(
                object_schema=item["source_slice"]["object_schema"],
                object_name=item["source_slice"]["object_name"],
                supplier_ids=tuple(item["source_slice"]["supplier_ids"]),
                program_ids=tuple(item["source_slice"]["program_ids"]),
                snapshot=item["source_slice"]["snapshot"],
            ),
        ))
    return SourceCatalogConfiguration(tuple(registrations), value["admissions"])


class AdmittedSourceArtifactReader:
    """Separate source-derived draft reader, never a published-catalog bypass."""

    def __init__(self, read_artifact: Callable):
        self.read_artifact = read_artifact

    def read(self, connection, registration: SourceRegistration):
        raw = self.read_artifact(connection, registration.pin)
        artifact = validate_source_artifact(raw)
        try:
            match_source_pin(artifact, registration.pin)
        except SourceCatalogError:
            raise SourceStaleError("source_catalog_stale") from None
        if raw != artifact.canonical_bytes:
            raise SourceEvidenceError("noncanonical_source_artifact")
        source = artifact.catalog["sources"][0]
        if (
            source["id"] != registration.source_id
            or source["snapshot"]["value"] != registration.source_slice.snapshot
        ):
            raise SourceEvidenceError("invalid_source_binding")
        return artifact


def read_target_artifact(connection, pin: SourceCatalogPin):
    """Exact 0005_source_catalog.sql columns; no old mock/published store reads."""
    columns = ("artifact_id", "artifact_version", "artifact_sha256", "canonical_bytes")
    connection.timeout = 15
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT TOP (2) [artifact_id], [artifact_version], [artifact_sha256], [canonical_bytes]"
            " FROM [ontology_i2].[SourceCatalogArtifact]"
            " WHERE [artifact_id] = ? AND [artifact_version] = ?",
            pin.artifact_id, pin.artifact_version,
        )
        if cursor.description is None or tuple(item[0] for item in cursor.description) != columns:
            raise SourceEvidenceError("invalid_source_artifact_record")
        rows = cursor.fetchmany(2)
    finally:
        cursor.close()
    if len(rows) != 1:
        raise SourceStaleError("source_catalog_stale")
    row = rows[0]
    if len(row) != 4:
        raise SourceEvidenceError("invalid_source_artifact_record")
    if tuple(row[:3]) != (pin.artifact_id, pin.artifact_version, pin.artifact_sha256):
        raise SourceStaleError("source_catalog_stale")
    if type(row[3]) is not bytes or not 1 <= len(row[3]) <= MAX_ARTIFACT_BYTES:
        raise SourceEvidenceError("invalid_source_artifact_record")
    return row[3]


class AdmittedSourceSession:
    """No caches across requests; all target and source reads use caller OBO."""

    def __init__(
        self, settings, caller, *, configuration_provider, artifact_reader,
        connection_factory=None,
    ):
        self.settings = settings
        self.caller = caller
        self.configuration_provider = configuration_provider
        self.configuration = configuration_provider()
        if not isinstance(self.configuration, SourceCatalogConfiguration):
            raise SourceAdmissionError("source_not_admitted")
        self.reader = artifact_reader
        self.connection_factory = connection_factory or delegated_source_connection
        self.offered = {}
        self.inspected = {}
        self.closed = False

    def _registration(self, registration_id):
        if self.closed:
            raise SourceAdmissionError("source_not_admitted")
        admitted = {
            item.registration_id: item
            for item in self.configuration.admitted(self.caller.object_id)
        }
        policy = self.settings.program_policies.get(self.caller.object_id)
        if (
            registration_id not in admitted or policy is None
            or not set(policy.allowed_program_ids).intersection(admitted[registration_id].source_slice.program_ids)
        ):
            raise SourceAdmissionError("source_not_admitted")
        return admitted[registration_id]

    def _read(self, registration):
        with self.connection_factory(
            self.caller, self.settings.delegated_chat, registration.target,
        ) as connection:
            return self.reader.read(connection, registration)

    def check_current(self, registration_id, expected_pin):
        registration = self._registration(registration_id)
        current = self.configuration_provider()
        if (
            not isinstance(current, SourceCatalogConfiguration)
            or current != self.configuration or registration.pin != expected_pin
        ):
            raise SourceStaleError("source_catalog_stale")
        artifact = self._read(registration)
        if (
            artifact.artifact_sha256 != expected_pin.artifact_sha256
            or self.configuration_provider() != self.configuration
        ):
            raise SourceStaleError("source_catalog_stale")

    def discover_sources(self):
        discovered = []
        for item in self.configuration.admitted(self.caller.object_id):
            try:
                registration = self._registration(item.registration_id)
            except SourceAdmissionError:
                continue
            self.check_current(registration.registration_id, registration.pin)
            artifact = self._read(registration)
            self.offered[registration.registration_id] = registration.pin
            catalog = artifact.catalog
            discovered.append(DiscoveredSource(
                registration.registration_id, catalog["name"][:128],
                (
                    f"Admitted source {registration.source_id}: "
                    f"{registration.source_slice.object_schema}.{registration.source_slice.object_name}"
                )[:256],
                ("Supported operation: supplier_dependencies. " + catalog["description"])[:2000],
            ))
        for registration_id, pin in self.offered.items():
            self.check_current(registration_id, pin)
        return tuple(discovered)

    def get_source_context(self, registration_id):
        registration = self._registration(registration_id)
        if self.offered.get(registration_id) != registration.pin:
            raise SourceAdmissionError("source_not_offered")
        self.check_current(registration_id, registration.pin)
        artifact = self._read(registration)
        catalog = artifact.catalog
        context = {
            "catalog_id": catalog["catalog_id"], "catalog_version": catalog["catalog_version"],
            "name": catalog["name"], "description": catalog["description"],
            "operations": ["supplier_dependencies"],
            "source": {
                field: catalog["sources"][0][field]
                for field in ("id", "description", "snapshot", "dataset_version", "calculation_version")
            },
            "entity_types": [
                {field: item[field] for field in ("id", "name", "description", "grain", "key", "properties")}
                for item in catalog["entity_types"]
            ],
            "relationship_types": [
                {field: item[field] for field in ("id", "name", "description", "properties", "cardinality")}
                for item in catalog["relationship_types"]
            ],
        }
        self.inspected[registration_id] = registration.pin
        self.check_current(registration_id, registration.pin)
        return SourceInspection(context, registration.pin)

    def supplier_dependencies(self, registration_id, *, operation, supplier_id, expected_pin):
        registration = self._registration(registration_id)
        if (
            operation != "supplier_dependencies" or self.offered.get(registration_id) != expected_pin
            or self.inspected.get(registration_id) != expected_pin
        ):
            raise SourceAdmissionError("source_not_inspected")

        def check_current():
            self.check_current(registration_id, expected_pin)

        check_current()
        artifact = self._read(registration)
        policy = self.settings.program_policies[self.caller.object_id]
        with self.connection_factory(
            self.caller, self.settings.delegated_chat, registration.source,
        ) as connection:
            result = read_dependencies(
                connection, registration.source_slice, supplier_id=supplier_id,
                allowed_program_ids=policy.allowed_program_ids, check_current=check_current,
            )
        result["provenance"] = source_answer_provenance(artifact, expected_pin)
        answer = validate_source_answer(
            canonical_json_bytes(result, max_bytes=MAX_ANSWER_BYTES),
            artifact=artifact, pin=expected_pin,
        )
        check_current()
        return answer.to_dict()

    def close(self):
        self.closed = True
        self.offered.clear()
        self.inspected.clear()


def enabled_from_environment():
    value = os.environ.get("QUARTERMASTER_SOURCE_CATALOG_ENABLED", "false")
    if value not in ("true", "false"):
        raise ValueError("QUARTERMASTER_SOURCE_CATALOG_ENABLED must be true or false.")
    return value == "true"


def create_source_catalog_session(settings, caller):
    return AdmittedSourceSession(
        settings, caller, configuration_provider=configuration_from_environment,
        artifact_reader=AdmittedSourceArtifactReader(read_target_artifact),
    )


@contextmanager
def delegated_source_connection(
    caller: Caller, chat_settings, profile: SourceSqlProfile, *,
    certificate_loader=vault_certificate_credential, token_exchange=exchange_token,
    connector=pyodbc.connect,
):
    """Use only the already validated caller's certificate-backed Government OBO.

    Profile selection must be performed by the protected registry, never by the
    request, catalog descriptions or model. The same boundary supports the exact
    target and source profiles without changing existing Warehouse helpers.
    """
    if not isinstance(caller, Caller) or chat_settings is None or not isinstance(profile, SourceSqlProfile):
        raise ValueError("Validated caller, delegated configuration and exact SQL profile required.")
    secret = certificate_loader(chat_settings)
    access_token = token_exchange(caller, chat_settings, secret)
    if not isinstance(access_token, str) or not access_token:
        raise ValueError("Delegated SQL token acquisition failed.")
    token = access_token.encode("utf-16-le")

    def escape(value):
        return "{" + value.replace("}", "}}") + "}"

    connection = connector(
        "DRIVER={ODBC Driver 18 for SQL Server};SERVER=" + escape("tcp:" + profile.server + ",1433")
        + ";DATABASE=" + escape(profile.database)
        + ";Encrypt=yes;TrustServerCertificate=no;Connection Timeout=15;",
        attrs_before={1256: struct.pack("<I", len(token)) + token},
        autocommit=True,
    )
    try:
        connection.timeout = 15
        yield connection
    finally:
        connection.close()


def source_model_call(settings, instructions, payload, schema):
    """One bounded metadata-only response, no tools/history/retries."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import ManagedIdentityCredential, get_bearer_token_provider
    from program_exposure import GOVERNMENT_SCOPE
    from source_questions import SourcePlanError

    if (
        not isinstance(payload, str) or len(payload.encode("utf-8")) > 24000
        or settings.exploration_model_deployment is None
    ):
        raise SourcePlanError("source_model_unavailable")
    with ManagedIdentityCredential() as credential, AIProjectClient(
        endpoint=settings.project_endpoint, credential=credential,
        credential_scopes=[GOVERNMENT_SCOPE], retry_total=0,
        connection_timeout=15, read_timeout=30,
    ) as project, project.get_openai_client(
        api_key=get_bearer_token_provider(credential, GOVERNMENT_SCOPE),
        timeout=30, max_retries=0,
    ) as client:
        response = client.responses.create(
            model=settings.exploration_model_deployment,
            instructions=instructions, input=payload,
            text={"format": {
                "type": "json_schema", "name": "source_dependency_plan",
                "schema": schema, "strict": True,
            }},
            max_output_tokens=1024, tool_choice="none", store=False,
        )
    if (
        response.status != "completed"
        or not all(item.type in ("message", "reasoning") for item in response.output)
    ):
        raise SourcePlanError("invalid_source_plan")
    return response.output_text


def run_catalog_question(
    settings, caller, body, *, session_factory, model_call=None, router=None,
    supply_chain=None, exploration=None,
):
    """Discover, route, inspect and plan with at most two model requests.

    Session construction is an explicit trusted dependency, not a model-selected
    plugin. The reader/executor must validate the shared artifact contract.
    """
    from question_routing import Capability, GUIDANCE, RoutingPlanError, available_capabilities, route_question
    from source_dependencies import render_dependency_answer
    from source_questions import InspectedSourcePlan, SourcePlanError, plan_source_question

    router = router or route_question
    model_call = model_call or (lambda instructions, payload, schema: source_model_call(
        settings, instructions, payload, schema,
    ))
    context = [turn.model_dump() for turn in body.clarification_context]
    session = session_factory(settings, caller)
    try:
        discovered = session.discover_sources()
        if not isinstance(discovered, tuple) or len(discovered) > 200:
            raise SourcePlanError("invalid_source_discovery")
        registrations = {}
        capabilities = list(available_capabilities(settings, caller.object_id))
        for source in discovered:
            if (
                not isinstance(source, DiscoveredSource)
                or source.registration_id in registrations
                or not re.fullmatch(r"[a-z][a-z0-9._-]{0,127}", source.registration_id)
                or any(
                    not isinstance(value, str) or not value.strip() or len(value) > maximum
                    for value, maximum in (
                        (source.title, 128), (source.source_scope, 256), (source.description, 2000),
                    )
                )
            ):
                raise SourcePlanError("invalid_source_discovery")
            registrations[source.registration_id] = source
            capabilities.append(Capability(
                "source_catalog:" + source.registration_id,
                source.title, source.source_scope, source.description,
            ))
        if not capabilities:
            from source_dependencies import SourceAdmissionError
            raise SourceAdmissionError("source_not_admitted")
        route = router(settings, body.question, context, tuple(capabilities))
        permitted = {capability.route: capability for capability in capabilities}
        if route in GUIDANCE:
            if route == "clarify_source" and len(permitted) < 2:
                raise RoutingPlanError()
            return {
                "status": "unsupported" if route == "unsupported" else "clarification",
                "answer": (
                    "Which available data source do you mean? Please specify the source and subject."
                    if route != "unsupported"
                    else "The requested operation is not supported by the admitted data sources."
                ),
                "tool_result": None, "routing": {"workflow": route, "source_scope": None},
            }
        if route not in permitted:
            raise RoutingPlanError()
        if route in ("supply_chain", "exploration"):
            executor = supply_chain if route == "supply_chain" else exploration
            if executor is None:
                raise RoutingPlanError()
            result = executor()
            return {**result, "routing": {
                "workflow": route, "source_scope": permitted[route].source_scope,
            }}
        registration_id = route.removeprefix("source_catalog:")
        if registration_id not in registrations:
            raise RoutingPlanError()
        inspection = session.get_source_context(registration_id)
        if not isinstance(inspection, SourceInspection):
            raise SourcePlanError("invalid_source_context")
        if (
            body.snapshot_date is not None
            and body.snapshot_date != inspection.context["source"]["snapshot"]["value"]
        ):
            raise SourceRequestError("source_snapshot_not_admitted")

        def check_current():
            session.check_current(registration_id, inspection.expected_pin)

        plan = plan_source_question(
            model_call, question=body.question, clarification_context=context,
            offered_registration_ids=tuple(registrations), registration_id=registration_id,
            inspected_context=inspection.context, expected_pin=inspection.expected_pin,
            check_current=check_current,
        )
        routing = {
            "workflow": "source_catalog",
            "source_scope": registrations[registration_id].source_scope,
        }
        if not isinstance(plan, InspectedSourcePlan):
            check_current()
            return {**plan, "routing": routing}
        check_current()
        evidence = session.supplier_dependencies(
            registration_id, operation="supplier_dependencies",
            supplier_id=plan.supplier_id, expected_pin=plan.expected_pin,
        )
        evidence = validate_source_answer(
            canonical_json_bytes(evidence, max_bytes=MAX_ANSWER_BYTES),
        ).to_dict()
        if (
            evidence["provenance"]["pin"] != inspection.expected_pin.to_dict()
            or evidence["supplier_id"] != plan.supplier_id
        ):
            raise SourceEvidenceError("invalid_source_result")
        check_current()
        return {
            "status": evidence["status"], "answer": render_dependency_answer(evidence),
            "tool_result": evidence, "routing": routing,
        }
    finally:
        session.close()
