"""Offline parameter preparation, not deployment or authenticated approval.

Inputs are protected, independently reviewed captures and change requests. Hashes
bind those inputs; they do not prove their origin, completeness or authorization.
The operator must hold a single-writer window, recapture immediately before each
operation, and inspect the exact IaC preview. There is no atomic ETag guarantee.

Writable projection source:
Azure/azure-rest-api-specs, Microsoft.Web/AppService/stable/2023-12-01,
CommonDefinitions.json (SiteConfig and its referenced definitions).
"""

import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from uuid import UUID


SNAPSHOT_FORMAT = "quartermaster-existing-app-snapshot-v1"
REQUEST_FORMAT = "quartermaster-existing-app-update-v1"
API_VERSION = "2023-12-01"
APP_NAME = "quartermaster-validation-c1cf2c"
ENABLED = "QUARTERMASTER_SOURCE_CATALOG_ENABLED"
CONFIG = "QUARTERMASTER_SOURCE_CATALOG_CONFIG"
IMPORTED_ARTIFACT_SHA256 = "4071dd1f6ea4106477f450eccb04ceed9ed340d7a3f97f26db184547305c503f"
MAX_BYTES = 4 * 1024 * 1024
CURRENT_MAX_AGE = timedelta(minutes=10)
REQUEST_MAX_WINDOW = timedelta(minutes=15)
_HASH = re.compile(r"[0-9a-f]{64}")
_IMAGE = re.compile(
    r"(?P<registry>[a-z0-9]{5,50}\.azurecr\.us)/"
    r"(?P<repository>[a-z0-9]+(?:[._/-][a-z0-9]+)*)@sha256:(?P<digest>[0-9a-f]{64})"
)
_RESOURCE = re.compile(
    r"/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[A-Za-z0-9._()-]+/"
    r"providers/Microsoft\.Web/sites/" + APP_NAME
)


class PreparationError(ValueError):
    """Fixed redacted failure code; input values never appear in errors."""


def _require(condition, code="invalid_input"):
    if not condition:
        raise PreparationError(code)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _tree(value, depth=0, budget=None):
    if budget is None:
        budget = [100000]
    budget[0] -= 1
    _require(depth <= 40 and budget[0] >= 0, "input_limit")
    if type(value) is dict:
        for key, child in value.items():
            _require(type(key) is str)
            _tree(key, depth + 1, budget)
            _tree(child, depth + 1, budget)
    elif type(value) is list:
        for child in value:
            _tree(child, depth + 1, budget)
    elif type(value) is str:
        _require(len(value) <= MAX_BYTES, "input_limit")
        _require(not any(0xD800 <= ord(char) <= 0xDFFF for char in value))
        _require(not re.search(
            r"(?i)(<redacted>|\[redacted\]|<hidden>|\[hidden\]|\*{3,}|"
            r"\$\{[^}]*\}|<[^>]*(?:placeholder|secret|value)[^>]*>)", value,
        ), "redacted_or_placeholder_input")
    elif type(value) is float:
        _require(math.isfinite(value))
    else:
        _require(value is None or type(value) in (bool, int))


def canonical_json_bytes(value):
    """Sorted compact UTF-8, no newline; arrays and null/absence stay distinct."""
    try:
        _tree(value)
        raw = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
        _require(0 < len(raw) <= MAX_BYTES, "input_limit")
        return raw
    except (TypeError, OverflowError, UnicodeError, RecursionError):
        raise PreparationError("invalid_json") from None


def decode_json(raw):
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "input_limit")
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_pairs,
            parse_constant=lambda _: _require(False, "invalid_json"),
        )
        canonical_json_bytes(value)
        return value
    except (ValueError, UnicodeError, RecursionError):
        raise PreparationError("invalid_json") from None


def snapshot_sha256(snapshot):
    """Detached hash of the complete snapshot, with no embedded hash member."""
    return hashlib.sha256(canonical_json_bytes(snapshot)).hexdigest()


def _fields(value, required, optional=()):
    _require(type(value) is dict)
    _require(set(required) <= set(value) <= set(required) | set(optional), "unsupported_fields")


def _utc(value):
    _require(type(value) is str and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value,
    ) is not None, "invalid_time")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise PreparationError("invalid_time") from None


def _now(value):
    if type(value) is str:
        return _utc(value)
    _require(isinstance(value, datetime) and value.tzinfo is not None, "invalid_time")
    _require(value.utcoffset() == timedelta(0), "invalid_time")
    return value.astimezone(timezone.utc)


# Object fields are closed. ("map", schema) is only for API-declared named
# dictionaries, never an escape hatch for unknown configuration properties.
S = "string"
B = "boolean"
I = "integer"
N = "number"


def _object(strings="", booleans="", integers="", **nested):
    return {
        **dict.fromkeys(strings.split(), S), **dict.fromkeys(booleans.split(), B),
        **dict.fromkeys(integers.split(), I), **nested,
    }


_NAME_VALUE = _object("name value")
_DIRECTORY = _object("virtualPath physicalPath")
_SLOW = _object("timeTaken path timeInterval", integers="count")
_REQUESTS = _object("timeInterval", integers="count")
_IP = _object(
    "ipAddress subnetMask vnetSubnetResourceId action tag name",
    integers="vnetTrafficTag subnetTrafficTag priority",
    headers=("map", [S]),
)
_STORAGE = _object("type accountName shareName accessKey mountPath protocol state")
_PUSH = _object(
    "id name kind type",
    properties=_object(
        "tagWhitelistJson tagsRequiringAuth dynamicTagsJson", booleans="isPushEnabled",
    ),
)
_WEB = _object(
    """netFrameworkVersion phpVersion pythonVersion nodeVersion powerShellVersion
    linuxFxVersion windowsFxVersion requestTracingExpirationTime remoteDebuggingVersion
    acrUserManagedIdentityID publishingUsername documentRoot scmType javaVersion javaContainer
    javaContainerVersion appCommandLine managedPipelineMode loadBalancing tracingOptions
    vnetName autoSwapSlotName keyVaultReferenceIdentity ipSecurityRestrictionsDefaultAction
    scmIpSecurityRestrictionsDefaultAction minTlsVersion minTlsCipherSuite scmMinTlsVersion
    ftpsState healthCheckPath websiteTimeZone publicNetworkAccess""",
    """requestTracingEnabled remoteDebuggingEnabled httpLoggingEnabled acrUseManagedIdentityCreds
    detailedErrorLoggingEnabled use32BitWorkerProcess webSocketsEnabled alwaysOn autoHealEnabled
    vnetRouteAllEnabled localMySqlEnabled scmIpSecurityRestrictionsUseMain http20Enabled
    functionsRuntimeScaleMonitoringEnabled""",
    """numberOfWorkers logsDirectorySizeLimit vnetPrivatePortsCount managedServiceIdentityId
    xManagedServiceIdentityId preWarmedInstanceCount functionAppScaleLimit elasticWebAppScaleLimit
    minimumElasticInstanceCount""",
    defaultDocuments=[S], appSettings=[_NAME_VALUE], metadata=[_NAME_VALUE],
    connectionStrings=[_object("name connectionString type")],
    machineKey=_object("validation validationKey decryption decryptionKey"),
    handlerMappings=[_object("extension scriptProcessor arguments")],
    virtualApplications=[_object(
        "virtualPath physicalPath", booleans="preloadEnabled", virtualDirectories=[_DIRECTORY],
    )],
    experiments=_object(rampUpRules=[_object(
        "actionHostName changeDecisionCallbackUrl name", integers="changeIntervalInMinutes",
        reroutePercentage=N, changeStep=N, minReroutePercentage=N, maxReroutePercentage=N,
    )]),
    limits=_object(integers="maxMemoryInMb maxDiskSizeInMb", maxPercentageCpu=N),
    autoHealRules=_object(
        triggers=_object(
            integers="privateBytesInKB", requests=_REQUESTS,
            statusCodes=[_object("timeInterval path", integers="status subStatus win32Status count")],
            slowRequests=_SLOW, slowRequestsWithPath=[_SLOW],
            statusCodesRange=[_object("statusCodes path", integers="count", timeInterval=S)],
        ),
        actions=_object(
            "actionType minProcessExecutionTime", customAction=_object("exe parameters"),
        ),
    ),
    cors=_object(booleans="supportCredentials", allowedOrigins=[S]),
    push=_PUSH, apiDefinition=_object("url"), apiManagementConfig=_object("id"),
    ipSecurityRestrictions=[_IP], scmIpSecurityRestrictions=[_IP],
    azureStorageAccounts=("map", _STORAGE),
)

_SITE_PROPERTIES = _object(
    """state repositorySiteName usageState availabilityState serverFarmId lastModifiedTimeUtc
    workloadProfileName targetSwapSlot clientCertMode clientCertExclusionPaths
    customDomainVerificationId outboundIpAddresses possibleOutboundIpAddresses suspendedTill
    resourceGroup defaultHostName redundancyMode inProgressOperationId publicNetworkAccess
    keyVaultReferenceIdentity virtualNetworkSubnetId managedEnvironmentId""",
    """enabled reserved isXenon hyperV vnetRouteAllEnabled vnetImagePullEnabled
    vnetContentShareEnabled vnetBackupRestoreEnabled scmSiteAlsoStopped clientAffinityEnabled
    clientCertEnabled endToEndEncryptionEnabled hostNamesDisabled isDefaultContainer httpsOnly
    storageAccountRequired""",
    "containerSize dailyMemoryTimeQuota maxNumberOfWorkers",
    hostNames=[S], enabledHostNames=[S], trafficManagerHostNames=[S],
    hostNameSslStates=[_object(
        "name sslState virtualIP thumbprint hostType", booleans="toUpdate",
    )],
    siteConfig=_WEB,
    dnsConfiguration=_object(
        integers="dnsRetryAttemptCount dnsRetryAttemptTimeout dnsMaxCacheTimeout",
        dnsServers=[S], dnsAltServer=S,
    ),
    hostingEnvironmentProfile=_object("id name type"),
    slotSwapStatus=_object("timestamp sourceSlotName destinationSlotName"),
    functionAppConfig=None, daprConfig=None, resourceConfig=None, cloningInfo=None,
)
_SITE = _object(
    "id name kind location type", tags=("map", S),
    identity=_object(
        "type tenantId principalId",
        userAssignedIdentities=("map", _object("principalId clientId")),
    ),
    extendedLocation=_object("name type"),
    properties=_SITE_PROPERTIES,
)


def _typed(value, schema):
    if value is None:
        return
    if type(schema) is dict:
        _require(type(value) is dict and set(value) <= set(schema), "unsupported_fields")
        for key, child in value.items():
            _typed(child, schema[key])
    elif type(schema) is list:
        _require(type(value) is list)
        for child in value:
            _typed(child, schema[0])
    elif type(schema) is tuple:
        _require(type(value) is dict)
        for key, child in value.items():
            _require(type(key) is str and bool(key))
            _typed(child, schema[1])
    else:
        checks = {
            S: type(value) is str, B: type(value) is bool,
            I: type(value) is int,
            N: type(value) in (int, float),
        }
        _require(checks.get(schema, False), "invalid_field_type")


def _envelope(response, suffix, resource_id=None):
    _fields(response, ("id", "name", "type", "properties"), ("kind",))
    _typed(response, _object("id name type kind", properties=("map", S))
           if suffix == "appsettings" else _object("id name type kind", properties=_WEB))
    _require(type(response["properties"]) is dict)
    _require(type(response["id"]) is str and response["id"].endswith("/config/" + suffix))
    _require(response["name"] == APP_NAME + "/" + suffix or response["name"] == suffix)
    _require(response["type"].lower() == "microsoft.web/sites/config")
    if resource_id is not None:
        _require(response["id"] == resource_id + "/config/" + suffix, "target_mismatch")


def project_writable_web(webresponse):
    """Return a detached closed writable SiteConfig; unknown fields fail closed."""
    canonical_json_bytes(webresponse)
    _envelope(webresponse, "web")
    source = webresponse["properties"]
    _require("linuxFxVersion" in source and type(source["linuxFxVersion"]) is str)
    _require(source.get("vnetName") in (None, ""), "unsupported_create_only_field")
    # These are API-separate secret collections, not a second settings source.
    for field in ("appSettings", "connectionStrings"):
        _require(source.get(field) in (None, []), "unsupported_embedded_secrets")
    result = deepcopy(source)
    result.pop("machineKey", None)
    result.pop("vnetName", None)
    if type(result.get("azureStorageAccounts")) is dict:
        for account in result["azureStorageAccounts"].values():
            _require(type(account) is dict, "incomplete_storage_configuration")
            account.pop("state", None)
            _require(type(account.get("accessKey")) is str and bool(account["accessKey"]),
                     "incomplete_storage_configuration")
    if type(result.get("push")) is dict:
        for field in ("id", "name", "type"):
            result["push"].pop(field, None)
    return result


def _image(value):
    _require(type(value) is str, "invalid_image")
    match = _IMAGE.fullmatch(value)
    _require(match is not None, "invalid_image")
    return match


def _classic(snapshot):
    model = snapshot["container_model"]
    _fields(model, ("model", "linux_fx_version", "sitecontainers"))
    _require(model["model"] == "classic", "unsupported_container_model")
    # The configured selector, not child inventory, determines classic mode.
    # Unknown sitecontainer children are neither interpreted nor managed.
    _require(model["sitecontainers"] == "unknown", "unsupported_inventory_assertion")
    linux = snapshot["web"]["properties"]["linuxFxVersion"]
    _require(linux.startswith("DOCKER|"), "unsupported_container_model")
    _require(model["linux_fx_version"] == linux, "ambiguous_container_model")
    _image(linux.removeprefix("DOCKER|"))
    properties = snapshot["site"]["properties"]
    _require(properties.get("reserved") is True, "unsupported_container_model")
    kind = snapshot["site"].get("kind", "")
    _require(type(kind) is str and "linux" in kind.split(",") and "container" in kind.split(","),
             "unsupported_container_model")
    embedded = properties.get("siteConfig")
    if type(embedded) is dict and embedded.get("linuxFxVersion") not in (None, ""):
        _require(embedded["linuxFxVersion"] == linux, "ambiguous_container_model")


def validate_snapshot(snapshot):
    """Validate a complete classic capture and return an independent JSON copy.

    Required keys: format, resource_id, api_version, captured_at_utc, complete,
    site, web, appsettings, container_model. Child responses are full ARM
    envelopes; container_model is {model: "classic", linux_fx_version: the exact
    web selector, sitecontainers: "unknown"}. Child enumeration is not required.
    """
    canonical_json_bytes(snapshot)
    _fields(snapshot, (
        "format", "resource_id", "api_version", "captured_at_utc", "complete",
        "site", "web", "appsettings", "container_model",
    ))
    _require(snapshot["format"] == SNAPSHOT_FORMAT and snapshot["api_version"] == API_VERSION)
    _require(snapshot["complete"] is True, "incomplete_snapshot")
    resource_id = snapshot["resource_id"]
    _require(type(resource_id) is str and _RESOURCE.fullmatch(resource_id) is not None,
             "target_mismatch")
    subscription = resource_id.split("/")[2]
    try:
        _require(str(UUID(subscription)) == subscription.lower(), "target_mismatch")
    except ValueError:
        raise PreparationError("target_mismatch") from None
    _utc(snapshot["captured_at_utc"])
    site = snapshot["site"]
    _typed(site, _SITE)
    _fields(site, ("id", "name", "type", "kind", "location", "properties"),
            ("tags", "identity", "extendedLocation"))
    _require(site["id"] == resource_id and site["name"] == APP_NAME
             and site["type"].lower() == "microsoft.web/sites", "target_mismatch")
    _require(type(site["properties"]) is dict and bool(site["location"]), "incomplete_snapshot")
    _envelope(snapshot["web"], "web", resource_id)
    _envelope(snapshot["appsettings"], "appsettings", resource_id)
    settings = snapshot["appsettings"]["properties"]
    _require(bool(settings) and all(type(value) is str for value in settings.values()),
             "incomplete_settings")
    _require(all(re.fullmatch(r"[A-Za-z0-9_.:-]+", key) is not None for key in settings),
             "invalid_setting_name")
    _require(len({key.casefold() for key in settings}) == len(settings), "ambiguous_settings")
    project_writable_web(snapshot["web"])
    _classic(snapshot)
    return deepcopy(snapshot)


def _guid(value):
    try:
        _require(type(value) is str and str(UUID(value)) == value)
    except (ValueError, AttributeError):
        raise PreparationError("invalid_guid") from None


def _text(value, pattern=r"[a-z][a-z0-9._-]{0,127}"):
    _require(type(value) is str and re.fullmatch(pattern, value) is not None)


def _activation(activation, baseline_settings):
    """One trusted reviewed registration; never derive grants from a question."""
    _fields(activation, ("config", "approved_subject_oid", "expected_pin", "approved_bindings"))
    subject = activation["approved_subject_oid"]
    _guid(subject)
    config = activation["config"]
    _fields(config, ("registrations", "admissions"))
    _require(type(config["registrations"]) is list and len(config["registrations"]) == 1)
    registration = config["registrations"][0]
    _fields(registration, (
        "registration_id", "target", "source", "pin", "source_id", "source_slice",
    ))
    _text(registration["registration_id"])
    _text(registration["source_id"])
    _require(config["admissions"] == {subject: [registration["registration_id"]]},
             "activation_admission_mismatch")
    for name, kind, suffix in (
        ("target", "catalog_target", "high-database"),
        ("source", "source_warehouse", "high-datawarehouse"),
    ):
        profile = registration[name]
        _fields(profile, ("server", "database", "endpoint_kind"))
        _text(profile["server"], r"[A-Za-z0-9-]+\." + suffix + r"\.fabric\.microsoft\.us")
        _require(type(profile["database"]) is str and 1 <= len(profile["database"]) <= 128
                 and profile["database"] == profile["database"].strip()
                 and not any(ord(char) < 32 for char in profile["database"]))
        _require(profile["endpoint_kind"] == kind)
    bindings = activation["approved_bindings"]
    _fields(bindings, ("registration_id", "target", "source", "source_id", "source_slice"))
    _require(bindings == {key: registration[key] for key in bindings}, "activation_binding_mismatch")
    pin = registration["pin"]
    _fields(pin, (
        "artifact_id", "artifact_version", "artifact_sha256", "source_registry_id",
        "source_registry_revision", "admission_revision",
    ))
    _text(pin["artifact_id"])
    _text(pin["source_registry_id"])
    _text(pin["artifact_version"], r"[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?")
    _require(pin["artifact_sha256"] == IMPORTED_ARTIFACT_SHA256, "activation_pin_mismatch")
    _require(type(pin["source_registry_revision"]) is int and pin["source_registry_revision"] == 1)
    _require(type(pin["admission_revision"]) is int and pin["admission_revision"] >= 1)
    _require(pin == activation["expected_pin"], "activation_pin_mismatch")
    source_slice = registration["source_slice"]
    _fields(source_slice, ("object_schema", "object_name", "supplier_ids", "program_ids", "snapshot"))
    _require(source_slice["object_schema"] == "dbo"
             and source_slice["object_name"] == "qm_gold_exposure_evidence"
             and source_slice["snapshot"] == "2026-12-01")
    _require(source_slice["program_ids"] == ["DEMO-PRG-001"], "activation_program_mismatch")
    suppliers = source_slice["supplier_ids"]
    _require(type(suppliers) is list and 1 <= len(suppliers) <= 200
             and all(type(value) is str for value in suppliers))
    _require(len(set(suppliers)) == len(suppliers))
    for supplier in suppliers:
        _text(supplier, r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
    try:
        policies = decode_json(baseline_settings["QUARTERMASTER_PROGRAM_POLICIES"].encode("utf-8"))
    except KeyError:
        raise PreparationError("missing_existing_program_policy") from None
    _require(type(policies) is dict and type(policies.get(subject)) is list
             and "DEMO-PRG-001" in policies[subject], "activation_program_mismatch")
    _require(baseline_settings.get("QUARTERMASTER_DELEGATED_CHAT_ENABLED") == "true"
             and bool(baseline_settings.get("QUARTERMASTER_EXPLORATION_MODEL_DEPLOYMENT"))
             and bool(baseline_settings.get("QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL")),
             "missing_activation_prerequisite")
    return canonical_json_bytes(config).decode("utf-8")


_SITE_MUTABLE = frozenset(
    """enabled serverFarmId reserved isXenon hyperV vnetRouteAllEnabled vnetImagePullEnabled
    vnetContentShareEnabled vnetBackupRestoreEnabled workloadProfileName scmSiteAlsoStopped
    hostingEnvironmentProfile clientAffinityEnabled clientCertEnabled clientCertMode
    clientCertExclusionPaths endToEndEncryptionEnabled hostNamesDisabled containerSize
    dailyMemoryTimeQuota httpsOnly redundancyMode publicNetworkAccess storageAccountRequired
    keyVaultReferenceIdentity virtualNetworkSubnetId managedEnvironmentId dnsConfiguration""".split()
)


def _site_guard(snapshot):
    site = snapshot["site"]
    return {
        "envelope": {key: deepcopy(value) for key, value in site.items()
                     if key != "properties"},
        "properties": {key: deepcopy(value) for key, value in site["properties"].items()
                       if key in _SITE_MUTABLE},
    }


def prepare_parameters(baseline, current, request, now_utc):
    """Return complete ARM parameters for stage, activate or rollback.

    Common request: format, operation, baseline_sha256, expected_current_sha256,
    expires_at_utc. Stage adds desired_image (no DOCKER| prefix). Activate adds
    activation={config, approved_subject_oid, expected_pin, approved_bindings}.
    Rollback adds expected_stage_image and expected_activation (null for staged
    or partial-stage rollback, otherwise a separately reviewed activation object
    with the same shape as activate). Hashes cover complete snapshots, not
    projections.
    """
    baseline = validate_snapshot(baseline)
    current = validate_snapshot(current)
    canonical_json_bytes(request)
    _require(type(request) is dict)
    operation = request.get("operation")
    extras = {
        "stage": ("desired_image",),
        "activate": ("activation",),
        "rollback": ("expected_stage_image", "expected_activation"),
    }
    _require(type(operation) is str and operation in extras, "invalid_operation")
    _fields(request, (
        "format", "operation", "baseline_sha256", "expected_current_sha256", "expires_at_utc",
    ) + extras[operation])
    _require(request["format"] == REQUEST_FORMAT)
    for field, snapshot in (("baseline_sha256", baseline), ("expected_current_sha256", current)):
        _require(type(request[field]) is str and _HASH.fullmatch(request[field]) is not None)
        _require(request[field] == snapshot_sha256(snapshot), "snapshot_hash_mismatch")
    now = _now(now_utc)
    captured = _utc(current["captured_at_utc"])
    original = _utc(baseline["captured_at_utc"])
    expiry = _utc(request["expires_at_utc"])
    _require(original <= captured <= now and now - captured <= CURRENT_MAX_AGE, "stale_snapshot")
    _require(now < expiry <= captured + REQUEST_MAX_WINDOW, "expired_request")
    _require(baseline["resource_id"] == current["resource_id"], "target_mismatch")
    _require(_site_guard(baseline) == _site_guard(current), "unrelated_site_drift")
    base_web = project_writable_web(baseline["web"])
    current_web = project_writable_web(current["web"])
    base_settings = baseline["appsettings"]["properties"]
    current_settings = current["appsettings"]["properties"]
    _require(base_settings.get(ENABLED) in (None, "false") and CONFIG not in base_settings,
             "baseline_not_disabled")
    original_image = _image(base_web["linuxFxVersion"].removeprefix("DOCKER|"))
    settings = deepcopy(base_settings)
    web = deepcopy(base_web)
    if operation == "stage":
        _require(current_web == base_web and current_settings == base_settings, "unrelated_drift")
        desired = _image(request["desired_image"])
        _require(desired.group("registry") == original_image.group("registry")
                 and desired.group("repository") == original_image.group("repository")
                 and desired.group("digest") != original_image.group("digest"), "invalid_image_change")
        web["linuxFxVersion"] = "DOCKER|" + request["desired_image"]
        settings[ENABLED] = "false"
    else:
        current_image = current_web["linuxFxVersion"].removeprefix("DOCKER|")
        staged_image = _image(
            request["expected_stage_image"] if operation == "rollback" else current_image,
        )
        _require(staged_image.group("registry") == original_image.group("registry")
                 and staged_image.group("repository") == original_image.group("repository")
                 and staged_image.group("digest") != original_image.group("digest"), "unexpected_current_image")
        staged_web = deepcopy(base_web)
        staged_web["linuxFxVersion"] = "DOCKER|" + staged_image.group(0)
        partial_stage = (
            operation == "rollback"
            and ENABLED not in base_settings
            and current_web == base_web
            and current_settings == {**base_settings, ENABLED: "false"}
            and request["expected_activation"] is None
        )
        _require(current_web == staged_web or partial_stage, "unrelated_web_drift")
        allowed_settings = deepcopy(base_settings)
        if operation == "activate":
            allowed_settings[ENABLED] = "false"
            _require(current_settings == allowed_settings, "not_staged_or_settings_drift")
            config = _activation(request["activation"], base_settings)
            settings = deepcopy(allowed_settings)
            settings[ENABLED] = "true"
            settings[CONFIG] = config
            web = current_web
        else:
            allowed_settings[ENABLED] = current_settings.get(ENABLED)
            _require(allowed_settings[ENABLED] in ("false", "true"), "unexpected_current_settings")
            if allowed_settings[ENABLED] == "true":
                _require(type(current_settings.get(CONFIG)) is str, "unexpected_current_settings")
                expected_config = _activation(request["expected_activation"], base_settings)
                _require(current_settings[CONFIG] == expected_config, "unexpected_active_configuration")
                allowed_settings[CONFIG] = expected_config
            else:
                _require(request["expected_activation"] is None, "unexpected_activation_expectation")
            _require(current_settings == allowed_settings, "unrelated_settings_drift")
    return {
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            "webConfiguration": {"value": web},
            "appSettings": {"value": settings},
        },
    }


def _open_directory(path):
    """Walk relative paths using dirfds, without following any symlink."""
    path = Path(path)
    _require(not path.is_absolute() and ".." not in path.parts, "unsafe_output_path")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(".", flags)
    try:
        for component in path.parts:
            if component == ".":
                continue
            try:
                os.mkdir(component, 0o700, dir_fd=descriptor)
            except FileExistsError:
                pass
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        info = os.fstat(descriptor)
        _require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
                 "unsafe_output_directory")
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def write_parameters_exclusive(document, destination):
    """Create one private .local.json parameter file, never overwrite or print it."""
    _fields(document, ("$schema", "contentVersion", "parameters"))
    _fields(document["parameters"], ("webConfiguration", "appSettings"))
    for name in document["parameters"]:
        _fields(document["parameters"][name], ("value",))
        _require(type(document["parameters"][name]["value"]) is dict)
    raw = canonical_json_bytes(document) + b"\n"
    destination = Path(destination)
    _require(not destination.is_absolute() and ".." not in destination.parts
             and destination.name.endswith(".local.json"), "unsafe_output_path")
    directory = _open_directory(destination.parent)
    descriptor = None
    created = False
    try:
        descriptor = os.open(
            destination.name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600, dir_fd=directory,
        )
        created = True
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = None
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(directory)
    except BaseException:
        if descriptor is not None:
            os.close(descriptor)
        if created:
            os.unlink(destination.name, dir_fd=directory)
        raise
    finally:
        os.close(directory)


def _read(path):
    path = Path(path)
    _require(not path.is_absolute() and ".." not in path.parts
             and path.name not in ("", ".", ".."), "unsafe_input_path")
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(".", directory_flags)
    descriptor = None
    try:
        for component in path.parent.parts:
            if component == ".":
                continue
            child = os.open(component, directory_flags, dir_fd=directory)
            os.close(directory)
            directory = child
        descriptor = os.open(
            path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory,
        )
        info = os.fstat(descriptor)
        _require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) in (0o400, 0o600)
            and info.st_size <= MAX_BYTES,
            "invalid_input_file",
        )
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            return decode_json(stream.read(MAX_BYTES + 1))
    finally:
        if descriptor is not None:
            os.close(descriptor)
        os.close(directory)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--current", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        document = prepare_parameters(
            _read(args.baseline), _read(args.current), _read(args.request),
            datetime.now(timezone.utc),
        )
        write_parameters_exclusive(document, args.output)
    except (PreparationError, OSError, TypeError, ValueError, KeyError, RecursionError):
        print("parameter_preparation_failed", file=sys.stderr)
        return 1
    print("parameters_written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
