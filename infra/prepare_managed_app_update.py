"""Offline preparation for an explicitly approved, already-Stopped existing app.

This tool never contacts Azure, stops/starts a site or authenticates an approval.
Captures and approvals must be independently acquired and reviewed. An exclusive
maintenance window is mandatory: a fresh readback is not an atomic ARM
precondition. Full settings and parameters are sensitive even though the
runtime-owned bootstrap itself is nonsecret.
"""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import sys
from uuid import UUID


_INFRA = Path(__file__).resolve().parent
sys.path.insert(0, str(_INFRA))
import prepare_existing_app_update as preservation

sys.path.insert(0, str(_INFRA.parent / "ontology"))
import managed_bootstrap as runtime


PreparationError = preservation.PreparationError
canonical_json_bytes = preservation.canonical_json_bytes
decode_json = preservation.decode_json
snapshot_sha256 = preservation.snapshot_sha256
_require = preservation._require
_fields = preservation._fields
API_VERSION = preservation.API_VERSION
SNAPSHOT_FORMAT = "quartermaster-managed-existing-app-snapshot-v1"
REQUEST_FORMAT = "quartermaster-managed-existing-app-update-v1"
HANDOFF_FORMAT = "quartermaster-managed-existing-app-handoff-v1"
PREREQUISITES = (
    "exclusive_maintenance", "existing_bundle_access", "existing_key_vault_access",
    "existing_acr_pull_access", "retained_capture_authority", "clock_source_qualification",
    "origin_proxy_qualification", "managed_image_release",
)
_RESOURCE = re.compile(
    r"/subscriptions/(?P<subscription>[0-9a-f-]{36})/"
    r"resourceGroups/(?P<group>[A-Za-z0-9._()-]+)/"
    r"providers/Microsoft\.Web/sites/(?P<name>[A-Za-z0-9][A-Za-z0-9-]{0,59})"
)
_IDENTITY = re.compile(
    r"/subscriptions/[0-9a-f-]{36}/resourceGroups/[A-Za-z0-9._()-]+/"
    r"providers/Microsoft\.ManagedIdentity/userAssignedIdentities/[A-Za-z0-9_-]+"
)


def _envelope(response, suffix, resource_id, name):
    _fields(response, ("id", "name", "type", "properties"), ("kind",))
    schema = (
        preservation._object("id name type kind", properties=("map", preservation.S))
        if suffix == "appsettings" else
        preservation._object("id name type kind", properties=preservation._WEB)
    )
    preservation._typed(response, schema)
    _require(type(response["properties"]) is dict, "incomplete_snapshot")
    _require(
        response["id"] == resource_id + "/config/" + suffix
        and response["name"] in (suffix, name + "/" + suffix)
        and response["type"].lower() == "microsoft.web/sites/config",
        "target_mismatch",
    )


def project_writable_web(webresponse):
    """Closed API-2023-12-01 writable projection; never forward read-only fields."""
    canonical_json_bytes(webresponse)
    _fields(webresponse, ("id", "name", "type", "properties"), ("kind",))
    source = webresponse["properties"]
    preservation._typed(source, preservation._WEB)
    _require(type(source) is dict and type(source.get("linuxFxVersion")) is str)
    _require(source.get("vnetName") in (None, ""), "unsupported_create_only_field")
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


def validate_snapshot(snapshot):
    """Complete exact-site ARM capture, including explicit classic selector.

    Uses the merged preservation capture shape, with this module's format.
    sitecontainers is "unknown": the DOCKER selector proves classic topology;
    unrelated children are not adopted or updated.
    """
    canonical_json_bytes(snapshot)
    _fields(snapshot, (
        "format", "resource_id", "api_version", "captured_at_utc", "complete",
        "site", "web", "appsettings", "container_model",
    ))
    _require(snapshot["format"] == SNAPSHOT_FORMAT and snapshot["api_version"] == API_VERSION)
    _require(snapshot["complete"] is True, "incomplete_snapshot")
    resource_id = snapshot["resource_id"]
    match = _RESOURCE.fullmatch(resource_id) if type(resource_id) is str else None
    _require(match is not None, "target_mismatch")
    _require(str(UUID(match["subscription"])) == match["subscription"], "target_mismatch")
    name = match["name"]
    preservation._utc(snapshot["captured_at_utc"])
    site = snapshot["site"]
    preservation._typed(site, preservation._SITE)
    _fields(site, ("id", "name", "type", "kind", "location", "properties"),
            ("tags", "identity", "extendedLocation"))
    _require(site["id"] == resource_id and site["name"] == name
             and site["type"].lower() == "microsoft.web/sites", "target_mismatch")
    _require(type(site["properties"]) is dict and bool(site["location"]), "incomplete_snapshot")
    _require(site["properties"].get("state") == "Stopped", "site_not_stopped")
    _envelope(snapshot["web"], "web", resource_id, name)
    _envelope(snapshot["appsettings"], "appsettings", resource_id, name)
    settings = snapshot["appsettings"]["properties"]
    _require(all(type(value) is str for value in settings.values()), "incomplete_settings")
    _require(all(re.fullmatch(r"[A-Za-z0-9_.:-]+", key) is not None for key in settings),
             "invalid_setting_name")
    _require(len({key.casefold() for key in settings}) == len(settings), "ambiguous_settings")
    web = project_writable_web(snapshot["web"])
    _require(web.get("windowsFxVersion") in (None, ""), "unsupported_container_model")
    preservation._classic(snapshot)
    return deepcopy(snapshot)


def _attached_identity(snapshot, client_id):
    identity = snapshot["site"].get("identity")
    _require(type(identity) is dict
             and identity.get("type") in ("UserAssigned", "SystemAssigned, UserAssigned"),
             "existing_user_assigned_identity_required")
    attached = identity.get("userAssignedIdentities")
    _require(type(attached) is dict and bool(attached), "existing_user_assigned_identity_required")
    matches = [
        resource_id for resource_id, value in attached.items()
        if _IDENTITY.fullmatch(resource_id) and type(value) is dict
        and value.get("clientId") == client_id
    ]
    _require(len(matches) == 1, "existing_user_assigned_identity_required")
    return matches[0]


def _fresh(snapshot, now):
    captured = preservation._utc(snapshot["captured_at_utc"])
    _require(captured <= now and now - captured <= preservation.CURRENT_MAX_AGE,
             "stale_snapshot")
    return captured


def _configuration(snapshot):
    """Include identity and all preserved writable state, not capture timestamps."""
    site = preservation._site_guard(snapshot)
    if "hostNameSslStates" in snapshot["site"]["properties"]:
        site["properties"]["hostNameSslStates"] = deepcopy(
            snapshot["site"]["properties"]["hostNameSslStates"],
        )
    return {
        "resource_id": snapshot["resource_id"],
        "site": site,
        "web": project_writable_web(snapshot["web"]),
        "appsettings": deepcopy(snapshot["appsettings"]["properties"]),
        "container_model": deepcopy(snapshot["container_model"]),
    }


def configuration_sha256(snapshot):
    """Fingerprint identity/topology/configuration without volatile GET metadata."""
    return hashlib.sha256(canonical_json_bytes(_configuration(snapshot))).hexdigest()


def _validated_inputs(baseline, current, request, now_utc):
    baseline = validate_snapshot(baseline)
    current = validate_snapshot(current)
    canonical_json_bytes(request)
    _fields(request, (
        "format", "operation", "approved_resource_id", "baseline_sha256",
        "expected_current_sha256", "expires_at_utc", "bootstrap", "deployment",
        "operational_prerequisites",
    ))
    _require(request["format"] == REQUEST_FORMAT and request["operation"] == "stage",
             "unsupported_operation")
    _require(request["approved_resource_id"] == baseline["resource_id"]
             == current["resource_id"], "target_mismatch")
    for field, snapshot in (("baseline_sha256", baseline), ("expected_current_sha256", current)):
        _require(type(request[field]) is str
                 and preservation._HASH.fullmatch(request[field]) is not None)
        _require(request[field] == snapshot_sha256(snapshot), "snapshot_hash_mismatch")
    now = preservation._now(now_utc)
    captured = _fresh(current, now)
    original = preservation._utc(baseline["captured_at_utc"])
    expiry = preservation._utc(request["expires_at_utc"])
    _require(original <= captured, "stale_snapshot")
    _require(now < expiry <= captured + preservation.REQUEST_MAX_WINDOW, "expired_request")
    _require(_configuration(baseline) == _configuration(current), "unrelated_drift")
    prerequisites = request["operational_prerequisites"]
    _fields(prerequisites, PREREQUISITES)
    _require(all(type(reference) is str and 1 <= len(reference) <= 1024
                 and reference == reference.strip()
                 and not any(ord(char) < 32 or ord(char) == 127 for char in reference)
                 for reference in prerequisites.values()), "missing_operational_prerequisite")
    try:
        bootstrap = runtime.Bootstrap.parse(canonical_json_bytes(request["bootstrap"]))
        deployment = runtime.DeploymentPins.parse(
            canonical_json_bytes(request["deployment"]), bootstrap=bootstrap,
        )
    except runtime.BootstrapError:
        raise PreparationError("invalid_managed_release") from None
    _attached_identity(current, bootstrap.managed_identity_client_id)
    settings = baseline["appsettings"]["properties"]
    _require(settings.get(runtime.ENABLED_SETTING) in (None, "false"), "baseline_not_disabled")
    changed_settings = (runtime.ENABLED_SETTING, runtime.BOOTSTRAP_SETTING, "WEBSITES_PORT")
    _require(not any(key.casefold() == expected.casefold() and key != expected
                     for key in settings for expected in changed_settings), "ambiguous_settings")
    original_image = preservation._image(
        baseline["web"]["properties"]["linuxFxVersion"].removeprefix("DOCKER|"),
    )
    desired_image = preservation._image(deployment.image_reference)
    _require(original_image["registry"] == desired_image["registry"],
             "existing_registry_required")
    return baseline, current, request, bootstrap, deployment, now


def prepare_parameters(baseline, current, request, now_utc):
    """Return deployable ARM parameters for disabled managed-image staging only.

    Request fields are closed: format, operation="stage", approved_resource_id,
    baseline_sha256, expected_current_sha256, expires_at_utc, bootstrap,
    deployment, operational_prerequisites. bootstrap and deployment are EXACT
    managed_bootstrap.Bootstrap/DeploymentPins JSON objects. The prerequisites
    object contains one independently reviewed reference for each PREREQUISITES
    key; those references are declarations, not authenticated approvals.

    Origin/proxy, policy and qualification bytes are bound by the approved bundle
    digest/length. Build/contract/asset/packaging pins are retained in the handoff,
    never translated into unsupported runtime environment settings. Runtime
    validates the bundle's settings and packaging against the actual image.
    """
    baseline, current, request, bootstrap, deployment, now = _validated_inputs(
        baseline, current, request, now_utc,
    )
    settings = deepcopy(baseline["appsettings"]["properties"])
    settings[runtime.ENABLED_SETTING] = "false"
    settings[runtime.BOOTSTRAP_SETTING] = canonical_json_bytes(request["bootstrap"]).decode("utf-8")
    settings["WEBSITES_PORT"] = str(runtime.CONTAINER_PORT)
    web = project_writable_web(baseline["web"])
    web["linuxFxVersion"] = "DOCKER|" + deployment.image_reference
    web["appCommandLine"] = " ".join(runtime.STARTUP_COMMAND)
    return {
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            "appName": {"value": current["site"]["name"]},
            "webConfiguration": {"value": web},
            "appSettings": {"value": settings},
        },
    }


def _installed_configuration(current, parameters):
    expected = _configuration(current)
    expected["web"] = deepcopy(parameters["parameters"]["webConfiguration"]["value"])
    expected["appsettings"] = deepcopy(parameters["parameters"]["appSettings"]["value"])
    expected["container_model"]["linux_fx_version"] = expected["web"]["linuxFxVersion"]
    return expected


def verify_readback(baseline, current, request, readback, now_utc, *, after_apply=False):
    """Offline independent recapture check; success is NOT permission to start.

    The operator must acquire this capture immediately before the exact reviewed
    IaC apply (or immediately afterward) in the same exclusive maintenance
    window. No capture hash establishes origin or atomicity.
    """
    parameters = prepare_parameters(baseline, current, request, now_utc)
    current = validate_snapshot(current)
    readback = validate_snapshot(readback)
    now = preservation._now(now_utc)
    captured = _fresh(readback, now)
    _require(captured > preservation._utc(current["captured_at_utc"]),
             "independent_recapture_required")
    expected = _installed_configuration(current, parameters) if after_apply else _configuration(current)
    _require(_configuration(readback) == expected, "readback_drift")
    bootstrap = runtime.Bootstrap.parse(canonical_json_bytes(request["bootstrap"]))
    _attached_identity(readback, bootstrap.managed_identity_client_id)
    if after_apply:
        _require(readback["appsettings"]["properties"].get(runtime.ENABLED_SETTING) == "false",
                 "managed_not_disabled")
    return True


def prepare_handoff(baseline, current, request, now_utc):
    """Protected concrete operational checks; no embedded Azure execution hooks."""
    parameters = prepare_parameters(baseline, current, request, now_utc)
    current = validate_snapshot(current)
    match = _RESOURCE.fullmatch(current["resource_id"])
    expected = _installed_configuration(current, parameters)
    return {
        "format": HANDOFF_FORMAT,
        "prepared_at_utc": preservation._now(now_utc).isoformat().replace("+00:00", "Z"),
        "expires_at_utc": request["expires_at_utc"],
        "approved_resource_id": current["resource_id"],
        "api_version": API_VERSION,
        "container_model": "classic",
        "deployment_scope": {"subscription_id": match["subscription"],
                             "resource_group": match["group"], "app_name": match["name"]},
        "template": "infra/bicep/managed-existing-app-update.bicep",
        "capture_reads": [
            {"method": "GET", "resource_path": current["resource_id"], "api_version": API_VERSION},
            {"method": "GET", "resource_path": current["resource_id"] + "/config/web",
             "api_version": API_VERSION},
            {"method": "POST", "resource_path": current["resource_id"] + "/config/appsettings/list",
             "api_version": API_VERSION, "purpose": "read complete settings; protect response"},
        ],
        "before_configuration_sha256": configuration_sha256(current),
        "installed_configuration_sha256": hashlib.sha256(canonical_json_bytes(expected)).hexdigest(),
        "parameters_sha256": hashlib.sha256(canonical_json_bytes(parameters)).hexdigest(),
        "deployment": deepcopy(request["deployment"]),
        "bootstrap": deepcopy(request["bootstrap"]),
        "operational_prerequisites": deepcopy(request["operational_prerequisites"]),
        "checks": [
            "Obtain separate named-resource approval for captures, preview and exact IaC apply. "
            "Hold an owner-controlled exclusive maintenance window through final readback.",
            "The exact approved site must already be Stopped. If Running, obtain separately "
            "approved Stop first; this integration never issues Stop or Start. enabled=false "
            "and scmSiteAlsoStopped are not evidence of Stopped.",
            "Independently capture the exact site GET, config/web GET and complete appsettings "
            "list response using API 2023-12-01; retain unredacted input only in protected "
            "ignored .local.json files. Confirm the classic DOCKER selector and attached "
            "user-assigned client ID. Unknown, incomplete or redacted captures fail closed.",
            "Verify existing immutable Blob-version and versioned Key Vault access for that "
            "UAMI, existing Government ACR digest/pull access, independently approved managed "
            "image build/contract/assets/packaging, origin/proxy qualification, retained-capture "
            "authority and qualified clock endpoint/semantics/error bounds. Availability is "
            "not retention proof. Do not provision resources, attach identities or grant access.",
            "The origin/proxy qualification must cover the exact bundle's public_origin and "
            "appservice-proxy profile, the existing target's proxy/header semantics and trusted "
            "CIDRs. This classic App Service preparation does not install direct-TLS ingress "
            "or relax witness direct TLS. The selected management UAMI has no implied witness "
            "custody/signing/Blob-authority or Fabric SQL permission.",
            "Independently review the complete generated parameters and protected IaC preview "
            "in the exact deployment scope. Permit only this site's writable web configuration "
            "and complete appsettings replacement, including the approved immutable image, "
            "fixed managed startup, WEBSITES_PORT and two runtime-owned settings. No other "
            "resource, identity, network, grant or original-pilot change is authorized.",
            "Immediately before apply, independently recapture the exact site in the same "
            "exclusive maintenance window. Run this tool with --phase verify-before and "
            "--readback pointing to that capture and --parameters pointing to the reviewed "
            "parameter file, using the SAME baseline/current/request. "
            "Require Stopped, exact identity/topology/configuration fingerprint and approved "
            "image digest. Recheck the reviewed parameters_sha256 and unexpired approval. "
            "Readback is not an atomic precondition; stop on intervening drift or uncertainty.",
            "Only a separately approved executor may invoke the exact reviewed Bicep and "
            "parameter bytes against deployment_scope. Do not log raw settings, parameters "
            "or secret-bearing preview content; no live invocation is performed by this tool.",
            "Immediately after apply, independently recapture and run --phase verify-after "
            "with the SAME baseline/current/request, --parameters and new --readback. Require still Stopped, "
            "ONTOLOGY_MANAGED_ENABLED=false, exact installed bootstrap/port/startup/image and "
            "all preserved identity/configuration. On partial apply, drift, timeout, unknown "
            "outcome or failure, stop progression; never retry, roll back, start or enable "
            "automatically. Retain protected evidence for independent review.",
            "Keep the site Stopped and managed-disabled. Any later Start/enable sequence "
            "requires separate owner approval and qualification. This offline handoff "
            "does not establish cloud delivery, live access or UI connectivity.",
        ],
    }


def _protected_path(path):
    path = Path(path)
    _require(not path.is_absolute() and ".." not in path.parts
             and path.name.endswith(".local.json"), "unsafe_local_path")
    return path


def _read(path):
    return preservation._read(_protected_path(path))


def write_document_exclusive(document, destination):
    """Write sensitive output to a private, ignored local file, without replacement."""
    raw = canonical_json_bytes(document) + b"\n"
    destination = _protected_path(destination)
    directory = preservation._open_directory(destination.parent)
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("prepare", "verify-before", "verify-after"),
                        default="prepare")
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--current", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--output", help="New protected ARM parameters .local.json (prepare only)")
    parser.add_argument("--handoff", help="New protected operational handoff .local.json (prepare only)")
    parser.add_argument("--readback", help="Independent Stopped-site capture (verification only)")
    parser.add_argument("--parameters", help="Exact reviewed ARM parameters (verification only)")
    args = parser.parse_args(argv)
    try:
        _require(Path.cwd() == _INFRA.parent, "repository_root_required")
        baseline, current, request = _read(args.baseline), _read(args.current), _read(args.request)
        now = datetime.now(timezone.utc)
        if args.phase == "prepare":
            _require(args.output is not None and args.handoff is not None
                     and args.readback is None and args.parameters is None, "invalid_phase_arguments")
            _require(_protected_path(args.output) != _protected_path(args.handoff),
                     "output_path_collision")
            parameters = prepare_parameters(baseline, current, request, now)
            handoff = prepare_handoff(baseline, current, request, now)
            handoff["working_directory"] = str(_INFRA.parent)
            handoff["offline_verification_commands"] = {}
            for phase, name in (("verify-before", "managed-before-apply.local.json"),
                                ("verify-after", "managed-after-apply.local.json")):
                handoff["offline_verification_commands"][phase] = [
                    sys.executable, "infra/prepare_managed_app_update.py", "--phase", phase,
                    "--baseline", args.baseline, "--current", args.current,
                    "--request", args.request, "--parameters", args.output,
                    "--readback", str(_protected_path(args.handoff).parent / name),
                ]
            write_document_exclusive(parameters, args.output)
            write_document_exclusive(handoff, args.handoff)
            print("managed_parameters_and_handoff_written")
        else:
            _require(args.readback is not None and args.parameters is not None
                     and args.output is None and args.handoff is None, "invalid_phase_arguments")
            _require(_read(args.parameters) == prepare_parameters(baseline, current, request, now),
                     "reviewed_parameters_mismatch")
            verify_readback(
                baseline, current, request, _read(args.readback), now,
                after_apply=args.phase == "verify-after",
            )
            print("managed_readback_verified")
    except (PreparationError, runtime.BootstrapError, OSError, TypeError, ValueError,
            KeyError, AttributeError, RecursionError):
        print("managed_preparation_failed_stop_progression", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
