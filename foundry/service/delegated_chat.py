"""Default-off delegated SQL identity path for /ask using a pinned Government Key Vault certificate."""

from dataclasses import dataclass, field
import os
import re

from delegated_identity import canonical_guid


@dataclass(frozen=True)
class HostedChatSettings:
    tenant_id: str
    api_client_id: str
    sql_server: str
    sql_database: str
    certificate_secret_url: str = field(repr=False)

    def __post_init__(self):
        for name in ("tenant_id", "api_client_id"):
            object.__setattr__(self, name, canonical_guid(getattr(self, name)))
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


def settings_from_environment(tenant_id, api_client_id):
    enabled = os.environ.get("QUARTERMASTER_DELEGATED_CHAT_ENABLED", "false")
    if enabled not in ("true", "false"):
        raise ValueError("QUARTERMASTER_DELEGATED_CHAT_ENABLED must be true or false.")
    if enabled == "false":
        return None
    return HostedChatSettings(
        tenant_id=tenant_id,
        api_client_id=os.environ.get("QUARTERMASTER_DELEGATED_CHAT_API_CLIENT_ID", api_client_id),
        sql_server=os.environ["QUARTERMASTER_SQL_SERVER"],
        sql_database=os.environ["QUARTERMASTER_SQL_DATABASE"],
        certificate_secret_url=os.environ["QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL"],
    )
