"""Public, stdlib-only platform contract shared with offline infrastructure.

Platform settings are ONLY ONTOLOGY_MANAGED_ENABLED and
ONTOLOGY_MANAGED_BOOTSTRAP. The latter is a JSON object matching Bootstrap.
It contains no secrets. Missing enablement means disabled; disabled startup
does not parse the bootstrap, acquire credentials or open a listener.

The selected client_id MUST identify an already-attached user-assigned MI.
Infrastructure independently verifies attachment and existing access; this
contract neither provisions nor treats the Storage audience as authorization.
"""

from dataclasses import dataclass
import json
import re
from urllib.parse import urlsplit
from uuid import UUID


FORMAT = "ontology-managed-bootstrap-v1"
ENABLED_SETTING = "ONTOLOGY_MANAGED_ENABLED"
BOOTSTRAP_SETTING = "ONTOLOGY_MANAGED_BOOTSTRAP"
STORAGE_SCOPE = "https://storage.azure.com/.default"
MAX_BUNDLE_BYTES = 32 * 1024 * 1024
MAX_ARTIFACT_BYTES = 8 * 1024 * 1024
MAX_ARTIFACTS = 256
MANAGED_UID = 10001
MANAGED_GID = 10001
STARTUP_COMMAND = ("python", "ontology/managed_startup.py")
IMAGE_WORKDIR = "/app"
CONTAINER_PORT = 8000
FACTORY_ID = "ontology.api.managed_app.create_app"
ASSET_DIRECTORY = "ontology/web/dist-managed"
IMAGE_METADATA_PATH = "ontology/managed/image-release.json"
BUILD_ID_ARGUMENT = "ONTOLOGY_MANAGED_BUILD_ID"
CONTRACT_ARGUMENT = "ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT"
DEPLOYMENT_FORMAT = "ontology-managed-deployment-v1"
PACKAGING_PIN_NAMES = (
    "extension_reader_fingerprint", "coordinator_fingerprint",
    "target_verifier_fingerprint", "native_transport_fingerprint",
)


class BootstrapError(ValueError):
    """Fixed safe code, never a resource identifier or submitted value."""

    def __init__(self, code="managed-bootstrap-invalid"):
        super().__init__(code)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BootstrapError()
        result[key] = value
    return result


def strict_json(raw: bytes, limit: int):
    if type(raw) is not bytes or not 0 < len(raw) <= limit:
        raise BootstrapError()
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(BootstrapError()))
    except (UnicodeError, ValueError, RecursionError):
        raise BootstrapError() from None


@dataclass(frozen=True)
class Bootstrap:
    format: str
    bundle_url: str
    bundle_version: str
    bundle_sha256: str
    bundle_length: int
    managed_identity_client_id: str
    allowed_storage_accounts: tuple[str, ...]
    connect_timeout_seconds: int
    transfer_timeout_seconds: int
    max_clock_error_ms: int
    clock_refresh_seconds: int

    @classmethod
    def parse(cls, raw: bytes):
        value = strict_json(raw, 16384)
        if type(value) is not dict or set(value) != set(cls.__dataclass_fields__):
            raise BootstrapError()
        for key in ("format", "bundle_url", "bundle_version", "bundle_sha256",
                    "managed_identity_client_id"):
            if type(value[key]) is not str:
                raise BootstrapError()
        accounts = value["allowed_storage_accounts"]
        if (type(accounts) is not list or not 1 <= len(accounts) <= 8
                or any(type(a) is not str or re.fullmatch(r"[a-z0-9]{3,24}", a) is None
                       for a in accounts) or len(set(accounts)) != len(accounts)):
            raise BootstrapError()
        bounds = {"bundle_length": (1, MAX_BUNDLE_BYTES),
                  "connect_timeout_seconds": (1, 10), "transfer_timeout_seconds": (1, 30),
                  "max_clock_error_ms": (1, 1000), "clock_refresh_seconds": (1, 60)}
        for key, (low, high) in bounds.items():
            if type(value[key]) is not int or not low <= value[key] <= high:
                raise BootstrapError()
        try:
            parsed = urlsplit(value["bundle_url"])
            identity = str(UUID(value["managed_identity_client_id"]))
            valid = (parsed.scheme == "https" and parsed.port in (None, 443)
                     and parsed.netloc == parsed.hostname
                     and parsed.hostname in {a + ".blob.core.usgovcloudapi.net" for a in accounts}
                     and parsed.path.startswith("/") and len(parsed.path.split("/")) >= 3
                     and not parsed.query and not parsed.fragment
                     and not parsed.username and not parsed.password
                     and "\\" not in value["bundle_url"]
                     and not any(ord(c) < 33 for c in value["bundle_url"]))
        except ValueError:
            raise BootstrapError() from None
        if (not valid or identity != value["managed_identity_client_id"]
                or value["format"] != FORMAT
                or re.fullmatch(r"[0-9a-f]{64}", value["bundle_sha256"]) is None
                or not 1 <= len(value["bundle_version"]) <= 128
                or any(ord(c) < 33 or ord(c) > 126 for c in value["bundle_version"])):
            raise BootstrapError()
        value["allowed_storage_accounts"] = tuple(accounts)
        return cls(**value)


def from_environment(environment):
    enabled = environment.get(ENABLED_SETTING, "false")
    if enabled not in ("true", "false"):
        raise BootstrapError()
    if enabled == "false":
        return None
    raw = environment.get(BOOTSTRAP_SETTING)
    if type(raw) is not str:
        raise BootstrapError()
    return Bootstrap.parse(raw.encode("utf-8"))


@dataclass(frozen=True)
class DeploymentPins:
    """Nonsecret reviewed release input to existing-site preparation.

    The image digest is EXTERNAL: an image cannot embed its own digest. The
    bundle's settings/packaging artifacts must carry the same public build,
    contract, asset, generation and packaging pins. Infrastructure preserves
    this approved record with its preview/readback; it must not infer approval
    by measuring a proposal. These are not additional application env settings.
    """

    format: str
    image_reference: str
    startup_command: tuple[str, ...]
    workdir: str
    uid: int
    gid: int
    container_port: int
    generation: str
    build_id: str
    contract_fingerprint: str
    asset_manifest_sha256: str
    bundle_sha256: str
    bundle_length: int
    packaging_fingerprints: dict[str, str]

    @classmethod
    def parse(cls, raw: bytes, *, bootstrap: Bootstrap):
        value = strict_json(raw, 16384)
        if type(value) is not dict or set(value) != set(cls.__dataclass_fields__):
            raise BootstrapError("managed-deployment-invalid")
        for field in ("format", "image_reference", "workdir", "generation", "build_id",
                      "contract_fingerprint", "asset_manifest_sha256", "bundle_sha256"):
            if type(value[field]) is not str:
                raise BootstrapError("managed-deployment-invalid")
        if (value["format"] != DEPLOYMENT_FORMAT
                or re.fullmatch(
                    r"[a-z0-9]{5,50}\.azurecr\.us/[a-z0-9]+(?:[._/-][a-z0-9]+)*"
                    r"@sha256:[0-9a-f]{64}", value["image_reference"]) is None
                or value["startup_command"] != list(STARTUP_COMMAND)
                or value["workdir"] != IMAGE_WORKDIR
                or any(type(value[k]) is not int or value[k] != expected for k, expected in (
                    ("uid", MANAGED_UID), ("gid", MANAGED_GID), ("container_port", CONTAINER_PORT)))
                or re.fullmatch(r"[a-z0-9-]{1,128}", value["generation"]) is None
                or re.fullmatch(r"[A-Za-z0-9._-]{1,128}", value["build_id"]) is None
                or any(re.fullmatch(r"[0-9a-f]{64}", value[k]) is None for k in (
                    "contract_fingerprint", "asset_manifest_sha256", "bundle_sha256"))
                or value["bundle_sha256"] != bootstrap.bundle_sha256
                or type(value["bundle_length"]) is not int
                or value["bundle_length"] != bootstrap.bundle_length):
            raise BootstrapError("managed-deployment-invalid")
        pins = value["packaging_fingerprints"]
        if (type(pins) is not dict or set(pins) != set(PACKAGING_PIN_NAMES)
                or any(type(v) is not str or re.fullmatch(r"[0-9a-f]{64}", v) is None
                       for v in pins.values())):
            raise BootstrapError("managed-deployment-invalid")
        value["startup_command"] = tuple(value["startup_command"])
        return cls(**value)
