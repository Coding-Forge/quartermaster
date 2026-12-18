"""Closed managed-only protected settings, never pilot governance."""

import re
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from managed_contracts import Guid, Hash, Strict


class CursorSettings(Strict):
    key_id: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,32}$")]
    secret_url: str
    reference_sha256: Hash


class TransportSettings(Strict):
    profile: Literal["direct-https", "appservice-proxy"]
    trusted_proxy_cidrs: Annotated[list[str], Field(max_length=20)]
    qualification_reference: Annotated[str, Field(min_length=1, max_length=1024)]
    qualification_sha256: Hash
    tls_secret_url: str | None
    tls_certificate_sha256: Hash | None


class Settings(Strict):
    format: Literal["ontology-managed-settings-v1"]
    generation: str
    public_origin: str
    tenant_id: Guid
    api_client_id: Guid
    spa_client_ids: Annotated[list[Guid], Field(min_length=1, max_length=50)]
    web_client_id: Guid
    witness_client_id: Guid
    certificate_secret_url: str
    certificate_sha256: Hash
    certificate_reference_sha256: Hash
    cursor: CursorSettings
    transport: TransportSettings
    sql_host: str
    sql_database: str
    allowed_sql_targets: Annotated[list[tuple[str, str]], Field(min_length=1, max_length=8)]
    witness_origin: str
    witness_scope: str
    allowed_witness_origins: Annotated[list[str], Field(min_length=1, max_length=8)]
    binding_hash: Hash
    qualification_sha256: Hash
    asset_manifest_sha256: Hash
    asset_build_id: str
    contract_fingerprint: Hash

    @model_validator(mode="after")
    def checked(self):
        import ipaddress
        import hashlib

        origin = urlsplit(self.public_origin)
        if (origin.scheme != "https" or not origin.hostname or origin.username or origin.password
                or origin.path or origin.query or origin.fragment
                or self.public_origin != "https://" + origin.netloc
                or origin.netloc != origin.netloc.lower()
                or origin.port not in (None, 443)):
            raise ValueError("managed-settings-invalid")
        for cidr in self.transport.trusted_proxy_cidrs:
            if ipaddress.ip_network(cidr, strict=True).prefixlen == 0:
                raise ValueError("managed-settings-invalid")
        proxy = self.transport.profile == "appservice-proxy"
        if (proxy != bool(self.transport.trusted_proxy_cidrs)
                or proxy != (self.transport.tls_secret_url is None)
                or proxy != (self.transport.tls_certificate_sha256 is None)):
            raise ValueError("managed-settings-invalid")
        for reference in (self.certificate_secret_url, self.cursor.secret_url,
                          *(() if proxy else (self.transport.tls_secret_url,))):
            if not re.fullmatch(
                r"https://[a-z0-9][a-z0-9-]{1,22}[a-z0-9]\.vault\.usgovcloudapi\.net"
                r"/secrets/[A-Za-z0-9-]{1,127}/[a-fA-F0-9]{32}", reference):
                raise ValueError("managed-settings-invalid")
        if (hashlib.sha256(self.certificate_secret_url.encode()).hexdigest()
                != self.certificate_reference_sha256
                or hashlib.sha256(self.cursor.secret_url.encode()).hexdigest()
                != self.cursor.reference_sha256
                or self.api_client_id in self.spa_client_ids
                or self.witness_client_id in self.spa_client_ids
                or self.web_client_id not in self.spa_client_ids
                or len(set(self.spa_client_ids)) != len(self.spa_client_ids)):
            raise ValueError("managed-settings-invalid")
        return self
