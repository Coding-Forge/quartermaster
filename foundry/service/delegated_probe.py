"""Default-off hosted identity probe with a version-pinned Government Key Vault credential."""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from azure.identity import ManagedIdentityCredential
from azure.keyvault.secrets import SecretClient

from delegated_identity import (
    CredentialUnavailable, canonical_guid, exchange_token, parse_certificate_credential,
    query_identity_and_evidence,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from exposure import connect_with_token


@dataclass(frozen=True)
class HostedProbeSettings:
    tenant_id: str
    api_client_id: str
    allowed_client_ids: tuple
    allowed_user_ids: tuple = field(repr=False)
    sql_server: str
    sql_database: str
    certificate_secret_url: str = field(repr=False)

    def __post_init__(self):
        for name in ("tenant_id", "api_client_id"):
            object.__setattr__(self, name, canonical_guid(getattr(self, name)))
        for name in ("allowed_client_ids", "allowed_user_ids"):
            values = getattr(self, name)
            if not isinstance(values, tuple) or not 1 <= len(values) <= 50:
                raise ValueError("Explicit nonempty probe client/user allowlists are required.")
            object.__setattr__(self, name, tuple(canonical_guid(value) for value in values))
        if self.api_client_id in self.allowed_client_ids:
            raise ValueError("Use separate probe API and caller registrations.")
        if not isinstance(self.sql_server, str) or not re.fullmatch(
            r"[A-Za-z0-9-]+\.high-datawarehouse\.fabric\.microsoft\.us", self.sql_server,
            re.IGNORECASE,
        ):
            raise ValueError("Expected a GCC High SQL endpoint.")
        if (
            not isinstance(self.sql_database, str) or not 1 <= len(self.sql_database.strip()) <= 128
            or any(ord(char) < 32 for char in self.sql_database)
        ):
            raise ValueError("Configure one SQL database.")
        if not isinstance(self.certificate_secret_url, str) or not re.fullmatch(
            r"https://[a-z0-9][a-z0-9-]{1,22}[a-z0-9]\.vault\.usgovcloudapi\.net"
            r"/secrets/[A-Za-z0-9-]{1,127}/[a-fA-F0-9]{32}",
            self.certificate_secret_url,
        ):
            raise ValueError("Pin a versioned Azure Government Key Vault secret URL.")


def settings_from_environment(tenant_id):
    enabled = os.environ.get("QUARTERMASTER_DELEGATED_PROBE_ENABLED", "false")
    if enabled not in ("true", "false"):
        raise ValueError("QUARTERMASTER_DELEGATED_PROBE_ENABLED must be true or false.")
    if enabled == "false":
        return None

    def allowlist(name):
        values = json.loads(os.environ[name])
        if not isinstance(values, list):
            raise ValueError("Probe allowlists must be JSON arrays.")
        return tuple(values)

    return HostedProbeSettings(
        tenant_id=tenant_id,
        api_client_id=os.environ["QUARTERMASTER_DELEGATED_API_CLIENT_ID"],
        allowed_client_ids=allowlist("QUARTERMASTER_DELEGATED_ALLOWED_CLIENT_IDS"),
        allowed_user_ids=allowlist("QUARTERMASTER_DELEGATED_ALLOWED_USER_IDS"),
        sql_server=os.environ["QUARTERMASTER_SQL_SERVER"],
        sql_database=os.environ["QUARTERMASTER_SQL_DATABASE"],
        certificate_secret_url=os.environ["QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL"],
    )


def vault_certificate_credential(settings):
    url = urlsplit(settings.certificate_secret_url)
    _, _, name, version = url.path.split("/")
    with ManagedIdentityCredential() as identity, SecretClient(
        vault_url=f"{url.scheme}://{url.netloc}", credential=identity,
        retry_total=0, connection_timeout=10, read_timeout=20, logging_enable=False,
    ) as vault:
        bundle = vault.get_secret(name, version).value
    if not isinstance(bundle, str) or not 1 <= len(bundle) <= 65536:
        raise CredentialUnavailable("Invalid certificate bundle.")
    certificates = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", bundle, re.S)
    keys = re.findall(
        r"-----BEGIN (?:RSA )?PRIVATE KEY-----.*?-----END (?:RSA )?PRIVATE KEY-----", bundle, re.S,
    )
    if len(certificates) != 1 or len(keys) != 1:
        raise CredentialUnavailable("A single PEM certificate and unencrypted private key are required.")
    try:
        return parse_certificate_credential(keys[0], certificates[0].encode())
    except (ValueError, TypeError):
        raise CredentialUnavailable("Certificate validation failed.") from None


def run_hosted_probe(settings, caller, *, restricted_view=False):
    credential = vault_certificate_credential(settings)
    sql_token = exchange_token(caller, settings, credential)
    connection = connect_with_token(
        sql_token, server=settings.sql_server, database=settings.sql_database,
    )
    result = query_identity_and_evidence(connection, restricted_view=restricted_view)
    return {
        "validated_caller_object_id": caller.object_id,
        "authentication": "Government Entra certificate-backed OBO; no service-identity fallback",
        **result,
    }
