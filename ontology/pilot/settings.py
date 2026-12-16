"""Protected, explicit pilot configuration; environment selects no alternate modes."""

import hashlib
import ipaddress
import json
import os
from types import MappingProxyType
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from pilot.contracts import (
    Guid, Hash, Id, Role, SCHEMA_HASH, Strict, VALIDATOR_HASH, decode_json, json_bytes,
)


class Admission(Strict):
    tenant_id: Guid
    oid: Guid
    person_ref: Id
    catalogs: dict[Id, list[Role]]
    use_case_ids: list[Id] = Field(max_length=50)

    @model_validator(mode="after")
    def consistent(self):
        if not 1 <= len(self.catalogs) <= 50:
            raise ValueError("admission-invalid")
        if len(set(self.use_case_ids)) != len(self.use_case_ids):
            raise ValueError("admission-invalid")
        if any(not roles or len(set(roles)) != len(roles) for roles in self.catalogs.values()):
            raise ValueError("admission-invalid")
        return self


class Settings(Strict):
    enabled: bool = False
    public_origin: str
    trusted_proxy_cidrs: list[str] = Field(max_length=20)
    tenant_id: Guid
    api_client_id: Guid
    spa_client_ids: list[Guid] = Field(min_length=1, max_length=50)
    web_client_id: Guid
    certificate_secret_url: str = Field(repr=False)
    sql_server: str
    sql_database: str
    sql_schema: str
    allowed_sql_targets: list[tuple[str, str]] = Field(min_length=1, max_length=10)
    schema_sha256: Hash
    validator_sha256: Hash
    migration_sha256: Hash
    admission_sha256: Hash
    admission: list[Admission] = Field(min_length=2, max_length=50, repr=False)
    target_qualified: bool
    target_qualification_ref: Id

    @model_validator(mode="after")
    def protected_configuration(self):
        import re

        origin = urlsplit(self.public_origin)
        if (origin.scheme != "https" or not origin.hostname or origin.username or origin.password
                or origin.path or origin.query or origin.fragment
                or self.public_origin != f"https://{origin.netloc}"
                or origin.netloc.lower() != origin.netloc):
            raise ValueError("origin-invalid")
        for cidr in self.trusted_proxy_cidrs:
            if ipaddress.ip_network(cidr, strict=True).prefixlen == 0:
                raise ValueError("wildcard-proxy-trust-denied")
        if (self.api_client_id in self.spa_client_ids
                or self.web_client_id not in self.spa_client_ids
                or len(set(self.spa_client_ids)) != len(self.spa_client_ids)):
            raise ValueError("registrations-invalid")
        if not re.fullmatch(
            r"https://[a-z0-9][a-z0-9-]{1,22}[a-z0-9]\.vault\.usgovcloudapi\.net"
            r"/secrets/[A-Za-z0-9-]{1,127}/[a-fA-F0-9]{32}", self.certificate_secret_url,
        ):
            raise ValueError("certificate-reference-invalid")
        if (not re.fullmatch(r"[a-z0-9-]+\.high-database\.fabric\.microsoft\.us", self.sql_server)
                or (self.sql_server, self.sql_database) not in self.allowed_sql_targets
                or not 1 <= len(self.sql_database) <= 128
                or any(ord(c) < 32 or c in "{};" for c in self.sql_database)
                or self.sql_schema != "ontology_pilot_synthetic"):
            raise ValueError("sql-target-invalid")
        if self.schema_sha256 != SCHEMA_HASH or self.validator_sha256 != VALIDATOR_HASH:
            raise ValueError("schema-validator-mismatch")
        if not self.target_qualified:
            raise ValueError("target-not-qualified")
        subjects = {(a.tenant_id, a.oid) for a in self.admission}
        people = {a.person_ref for a in self.admission}
        if (len(subjects) != len(self.admission) or len(people) < 2
                or any(a.tenant_id != self.tenant_id for a in self.admission)):
            raise ValueError("humans-invalid")
        if len({c for a in self.admission for c in a.catalogs}) > 50:
            raise ValueError("catalog-bound-invalid")
        if len({u for a in self.admission for u in a.use_case_ids}) > 50:
            raise ValueError("use-case-bound-invalid")
        if not any(
            e.person_ref != r.person_ref and e.oid != r.oid
            and "editor" in roles
            and {"reviewer", "publisher"}.issubset(r.catalogs.get(c, []))
            for e in self.admission for c, roles in e.catalogs.items() for r in self.admission
        ):
            raise ValueError("two-human-workflow-required")
        digest = hashlib.sha256(json_bytes([a.model_dump() for a in self.admission])).hexdigest()
        if digest != self.admission_sha256:
            raise ValueError("admission-digest-mismatch")
        return self

    def subject(self, oid: str) -> Admission | None:
        # Return a fresh immutable model snapshot; no caller can mutate the protected source.
        for entry in self.admission:
            if entry.oid == oid:
                return Admission.model_validate_json(entry.model_dump_json())
        return None


def load_settings() -> Settings | None:
    enabled = os.environ.get("ONTOLOGY_PILOT_ENABLED", "false")
    if enabled not in ("true", "false"):
        raise ValueError("pilot-enabled-invalid")
    if enabled == "false":
        return None
    raw = os.environ.get("ONTOLOGY_PILOT_CONFIG", "").encode()
    config = decode_json(raw)
    if not isinstance(config, dict) or config.get("enabled") is not True:
        raise ValueError("pilot-config-required")
    # JSON arrays become tuple pairs only here, not in HTTP envelopes.
    targets = config.get("allowed_sql_targets")
    if isinstance(targets, list):
        config["allowed_sql_targets"] = [
            tuple(pair) if isinstance(pair, list) else pair for pair in targets
        ]
    return Settings.model_validate(config)
