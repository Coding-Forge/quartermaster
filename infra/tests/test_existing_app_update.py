"""Offline control-plane mocks; no live capture, grants or deployment proof.

DOCKER selectors establish configured classic mode, not a running-code or empty
child-inventory attestation. These tests never manage container children.
"""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import unittest
from unittest.mock import patch
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "prepare_existing_app_update", ROOT / "infra/prepare_existing_app_update.py",
)
helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helper)

APP = "quartermaster-validation-c1cf2c"
RESOURCE = (
    "/subscriptions/00000000-0000-4000-8000-000000000001"
    "/resourceGroups/mock-validation/providers/Microsoft.Web/sites/" + APP
)
OLD_DIGEST = "fb4c3300f1fb3bff670ce2093dbf121da9a18e025159aa7169598180580e92cb"
OLD_IMAGE = "example.azurecr.us/quartermaster-api@sha256:" + OLD_DIGEST
NEW_IMAGE = "example.azurecr.us/quartermaster-api@sha256:" + "2" * 64
CATALOG_SHA = "4071dd1f6ea4106477f450eccb04ceed9ed340d7a3f97f26db184547305c503f"
ENABLED = "QUARTERMASTER_SOURCE_CATALOG_ENABLED"
CONFIG = "QUARTERMASTER_SOURCE_CATALOG_CONFIG"
NOW = "2026-12-18T16:00:00Z"
# Mock trusted configuration handles, not authenticated identity claims or grants.
SUBJECT = "00000000-0000-4000-8000-000000000002"


def writable_web_fixture():
    return {
        "linuxFxVersion": "DOCKER|" + OLD_IMAGE,
        "scmType": "None",
        "numberOfWorkers": 2,
        "alwaysOn": False,
        "healthCheckPath": None,
        "defaultDocuments": ["index.html", "hostingstart.html"],
        "cors": {"allowedOrigins": ["https://mock.invalid"], "supportCredentials": False},
        "ipSecurityRestrictions": [{
            "name": "mock-rule", "ipAddress": "192.0.2.0/24", "action": "Allow",
            "priority": 100, "headers": {"x-forwarded-host": ["b.mock.invalid", "a.mock.invalid"]},
        }],
        "virtualApplications": [{
            "virtualPath": "/", "physicalPath": "site/wwwroot", "preloadEnabled": False,
            "virtualDirectories": [{"virtualPath": "/mock", "physicalPath": "site/mock"}],
        }],
        "azureStorageAccounts": {"mockmount": {
            "type": "AzureFiles", "accountName": "mockstorage", "shareName": "mockshare",
            "accessKey": "mock-only-noncredential", "mountPath": "/mock", "protocol": "Smb",
        }},
        "push": {"kind": "mock", "properties": {"isPushEnabled": False}},
    }


def snapshot_fixture():
    web = writable_web_fixture()
    web["machineKey"] = {"validation": "HMACSHA256"}
    web["vnetName"] = ""
    web["azureStorageAccounts"]["mockmount"]["state"] = "Ok"
    web["push"].update({"id": "mock-push-id", "name": "mock-push", "type": "mock-push-type"})
    return {
        "format": "quartermaster-existing-app-snapshot-v1",
        "resource_id": RESOURCE,
        "api_version": "2023-12-01",
        "captured_at_utc": "2026-12-18T15:58:00Z",
        "complete": True,
        "site": {
            "id": RESOURCE, "name": APP, "type": "Microsoft.Web/sites",
            "kind": "app,linux,container", "location": "usgovvirginia",
            "properties": {"reserved": True, "httpsOnly": True},
        },
        "web": {
            "id": RESOURCE + "/config/web", "name": "web",
            "type": "Microsoft.Web/sites/config", "properties": web,
        },
        "appsettings": {
            "id": RESOURCE + "/config/appsettings", "name": "appsettings",
            "type": "Microsoft.Web/sites/config",
            "properties": {
                "MOCK_RETAINED_SETTING": "mock-config-Ω",
                "QUARTERMASTER_PROGRAM_POLICIES": json.dumps({SUBJECT: ["DEMO-PRG-001"]}),
                "QUARTERMASTER_DELEGATED_CHAT_ENABLED": "true",
                "QUARTERMASTER_EXPLORATION_MODEL_DEPLOYMENT": "mock-deployment",
                "QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL":
                    "https://mock-vault.vault.usgovcloudapi.net/secrets/mock-certificate-handle",
            },
        },
        "container_model": {
            "model": "classic", "linux_fx_version": "DOCKER|" + OLD_IMAGE,
            "sitecontainers": "unknown",
        },
    }


def snapshot_hash(snapshot):
    return hashlib.sha256(json.dumps(
        snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()


def request_fixture(baseline, current, operation="stage"):
    request = {
        "format": "quartermaster-existing-app-update-v1", "operation": operation,
        "baseline_sha256": snapshot_hash(baseline),
        "expected_current_sha256": snapshot_hash(current),
        "expires_at_utc": "2026-12-18T16:05:00Z",
    }
    if operation == "stage":
        request["desired_image"] = NEW_IMAGE
    elif operation == "activate":
        request["activation"] = activation_fixture()
    elif operation == "rollback":
        request["expected_stage_image"] = NEW_IMAGE
        request["expected_activation"] = None
    return request


def activation_fixture():
    registration = {
        "registration_id": "mock-reviewed-registration",
        "target": {
            "server": "mock-target.high-database.fabric.microsoft.us",
            "database": "mock-catalog", "endpoint_kind": "catalog_target",
        },
        "source": {
            "server": "mock-source.high-datawarehouse.fabric.microsoft.us",
            "database": "mock-source", "endpoint_kind": "source_warehouse",
        },
        "pin": {
            "artifact_id": "mock-catalog", "artifact_version": "1.0.0",
            "artifact_sha256": CATALOG_SHA, "source_registry_id": "mock-registry",
            "source_registry_revision": 1, "admission_revision": 1,
        },
        "source_id": "mock-source",
        "source_slice": {
            "object_schema": "dbo", "object_name": "qm_gold_exposure_evidence",
            "supplier_ids": ["MOCK-POLICY-SUPPLIER"],
            "program_ids": ["DEMO-PRG-001"], "snapshot": "2026-12-01",
        },
    }
    return {
        "config": {
            "registrations": [registration],
            "admissions": {SUBJECT: [registration["registration_id"]]},
        },
        "approved_subject_oid": SUBJECT,
        "expected_pin": deepcopy(registration["pin"]),
        "approved_bindings": {
            key: deepcopy(value) for key, value in registration.items() if key != "pin"
        },
    }


def recapture(snapshot, parameters):
    result = deepcopy(snapshot)
    result["captured_at_utc"] = "2026-12-18T15:59:00Z"
    result["web"]["properties"] = deepcopy(parameters["parameters"]["webConfiguration"]["value"])
    result["appsettings"]["properties"] = deepcopy(parameters["parameters"]["appSettings"]["value"])
    result["container_model"]["linux_fx_version"] = result["web"]["properties"]["linuxFxVersion"]
    return result


def replace_at(value, path, replacement):
    for key in path[:-1]:
        value = value[key]
    value[path[-1]] = replacement


class ExistingAppPreparationTests(unittest.TestCase):
    def test_closed_recursive_projection_and_classic_with_unknown_children(self):
        baseline = snapshot_fixture()
        original = deepcopy(baseline)
        admitted = helper.validate_snapshot(baseline)
        self.assertEqual(admitted, baseline)
        projected = helper.project_writable_web(baseline["web"])
        self.assertEqual(projected, writable_web_fixture())
        projected["defaultDocuments"].reverse()
        admitted["appsettings"]["properties"].clear()
        self.assertEqual(baseline, original)
        cases = [
            ("incomplete", ("complete",), False),
            ("wrong API", ("api_version",), "2024-01-01"),
            ("wrong target", ("site", "id"), RESOURCE + "-other"),
            ("unknown top-level", ("unclassified",), True),
            ("unknown web field", ("web", "properties", "unclassified"), True),
            ("unknown nested field",
             ("web", "properties", "ipSecurityRestrictions", 0, "unclassified"), True),
            ("unknown storage field",
             ("web", "properties", "azureStorageAccounts", "mockmount", "unclassified"), True),
            ("redacted storage key",
             ("web", "properties", "azureStorageAccounts", "mockmount", "accessKey"), "<redacted>"),
            ("missing storage key",
             ("web", "properties", "azureStorageAccounts", "mockmount", "accessKey"), None),
            ("create-only vnet", ("web", "properties", "vnetName"), "mock-existing-vnet"),
            ("settings are separate",
             ("web", "properties", "appSettings"), [{"name": "mock", "value": "mock"}]),
            ("nonstring settings", ("appsettings", "properties", "MOCK_RETAINED_SETTING"), None),
            ("contradictory model", ("container_model", "model"), "sidecar"),
            ("contradictory selector", ("container_model", "linux_fx_version"), "DOCKER|" + NEW_IMAGE),
            ("sidecar selector", ("web", "properties", "linuxFxVersion"), "SITECONTAINERS"),
            ("unknown selector", ("web", "properties", "linuxFxVersion"), ""),
        ]
        for label, path, replacement in cases:
            with self.subTest(case=label):
                candidate = deepcopy(baseline)
                replace_at(candidate, path, replacement)
                with self.assertRaises(helper.PreparationError):
                    helper.validate_snapshot(candidate)

    def test_stage_changes_only_image_and_disabled_flag_without_mutation(self):
        for original_flag in (None, "false"):
            with self.subTest(original_flag=original_flag):
                baseline = snapshot_fixture()
                if original_flag is not None:
                    baseline["appsettings"]["properties"][ENABLED] = original_flag
                current = deepcopy(baseline)
                request = request_fixture(baseline, current)
                inputs = deepcopy((baseline, current, request))
                result = helper.prepare_parameters(baseline, current, request, NOW)
                expected_web = writable_web_fixture()
                expected_web["linuxFxVersion"] = "DOCKER|" + NEW_IMAGE
                expected_settings = deepcopy(baseline["appsettings"]["properties"])
                expected_settings[ENABLED] = "false"
                self.assertEqual(result, {
                    "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
                    "contentVersion": "1.0.0.0",
                    "parameters": {
                        "webConfiguration": {"value": expected_web},
                        "appSettings": {"value": expected_settings},
                    },
                })
                self.assertNotIn(CONFIG, result["parameters"]["appSettings"]["value"])
                self.assertEqual((baseline, current, request), inputs)
                result["parameters"]["appSettings"]["value"].clear()
                self.assertEqual((baseline, current, request), inputs)

    def test_activation_exact_pin_and_rollback_restore_original_absence(self):
        for original_flag in (None, "false"):
            baseline = snapshot_fixture()
            if original_flag is not None:
                baseline["appsettings"]["properties"][ENABLED] = original_flag
            staged_parameters = helper.prepare_parameters(
                baseline, baseline, request_fixture(baseline, baseline), NOW,
            )
            staged = recapture(baseline, staged_parameters)
            activation = request_fixture(baseline, staged, "activate")
            active_parameters = helper.prepare_parameters(baseline, staged, activation, NOW)
            self.assertEqual(
                active_parameters["parameters"]["webConfiguration"],
                staged_parameters["parameters"]["webConfiguration"],
            )
            expected_settings = deepcopy(staged["appsettings"]["properties"])
            expected_settings[ENABLED] = "true"
            expected_settings[CONFIG] = json.dumps(
                activation["activation"]["config"], sort_keys=True,
                separators=(",", ":"), ensure_ascii=False,
            )
            self.assertEqual(active_parameters["parameters"]["appSettings"]["value"], expected_settings)
            active = recapture(baseline, active_parameters)
            for label, current in (("staged", staged), ("active", active)):
                with self.subTest(original_flag=original_flag, rollback_from=label):
                    rollback = request_fixture(baseline, current, "rollback")
                    if label == "active":
                        rollback["expected_activation"] = activation_fixture()
                    rolled_back = helper.prepare_parameters(
                        baseline, current, rollback, NOW,
                    )
                    self.assertEqual(
                        rolled_back["parameters"]["webConfiguration"]["value"],
                        writable_web_fixture(),
                    )
                    self.assertEqual(
                        rolled_back["parameters"]["appSettings"]["value"],
                        baseline["appsettings"]["properties"],
                    )
                    self.assertNotIn(CONFIG, rolled_back["parameters"]["appSettings"]["value"])
        baseline = snapshot_fixture()
        partial = deepcopy(baseline)
        partial["captured_at_utc"] = "2026-12-18T15:59:00Z"
        partial["appsettings"]["properties"][ENABLED] = "false"
        restored = helper.prepare_parameters(
            baseline, partial, request_fixture(baseline, partial, "rollback"), NOW,
        )
        self.assertEqual(restored["parameters"]["webConfiguration"]["value"], writable_web_fixture())
        self.assertEqual(
            restored["parameters"]["appSettings"]["value"], baseline["appsettings"]["properties"],
        )
        self.assertNotIn(ENABLED, restored["parameters"]["appSettings"]["value"])
        for path, replacement in (
            (("appsettings", "properties", "MOCK_RETAINED_SETTING"), "changed"),
            (("web", "properties", "numberOfWorkers"), 3),
            (("site", "properties", "httpsOnly"), False),
        ):
            with self.subTest(partial_stage_drift=path):
                current = deepcopy(partial)
                replace_at(current, path, replacement)
                with self.assertRaises(helper.PreparationError):
                    helper.prepare_parameters(
                        baseline, current, request_fixture(baseline, current, "rollback"), NOW,
                    )

    def test_hash_expiry_images_and_unrelated_drift_fail_closed(self):
        baseline = snapshot_fixture()
        baseline_cases = [
            ("enabled baseline", ("appsettings", "properties", ENABLED), "true"),
            ("preconfigured baseline", ("appsettings", "properties", CONFIG), "{}"),
        ]
        current_cases = [
            ("unrelated setting", ("appsettings", "properties", "MOCK_RETAINED_SETTING"), "changed"),
            ("null versus absent", ("web", "properties", "healthCheckPath"), ""),
            ("array order", ("web", "properties", "defaultDocuments"), ["hostingstart.html", "index.html"]),
            ("parent drift", ("site", "properties", "httpsOnly"), False),
            ("stale capture", ("captured_at_utc",), "2026-12-18T15:40:00Z"),
            ("future capture", ("captured_at_utc",), "2026-12-18T16:01:00Z"),
        ]
        request_cases = [
            ("baseline hash", "baseline_sha256", "0" * 64),
            ("current hash", "expected_current_sha256", "0" * 64),
            ("expired", "expires_at_utc", NOW),
            ("oversized window", "expires_at_utc", "2026-12-18T17:00:00Z"),
            ("mutable tag", "desired_image", "example.azurecr.us/quartermaster-api:latest"),
            ("commercial registry", "desired_image", NEW_IMAGE.replace(".azurecr.us", ".azurecr.io")),
            ("different repository", "desired_image", NEW_IMAGE.replace("quartermaster-api", "other-api")),
            ("same image", "desired_image", OLD_IMAGE),
            ("unknown request field", "unreviewed", True),
        ]
        for kind, cases in (("baseline", baseline_cases), ("current", current_cases), ("request", request_cases)):
            for label, path, replacement in cases:
                with self.subTest(case=label):
                    base, current = deepcopy(baseline), deepcopy(baseline)
                    if kind in ("baseline", "current"):
                        replace_at(base if kind == "baseline" else current, path, replacement)
                    request = request_fixture(base, current)
                    if kind == "request":
                        request[path] = replacement
                    with self.assertRaises(helper.PreparationError):
                        helper.prepare_parameters(base, current, request, NOW)

    def test_activation_and_rollback_reject_unreviewed_or_unrelated_changes(self):
        baseline = snapshot_fixture()
        staged = recapture(baseline, helper.prepare_parameters(
            baseline, baseline, request_fixture(baseline, baseline), NOW,
        ))
        activation = request_fixture(baseline, staged, "activate")
        cases = [
            ("pin mismatch", ("expected_pin", "admission_revision"), 2),
            ("unapproved subject", ("approved_subject_oid",), "00000000-0000-4000-8000-000000000003"),
            ("binding mismatch", ("approved_bindings", "source_id"), "mock-other-source"),
            ("extra activation field", ("unreviewed",), True),
            ("different catalog bytes",
             ("config", "registrations", 0, "pin", "artifact_sha256"), "3" * 64),
            ("extra admission",
             ("config", "admissions", "00000000-0000-4000-8000-000000000003"),
             ["mock-reviewed-registration"]),
        ]
        for label, path, replacement in cases:
            with self.subTest(case=label):
                candidate = deepcopy(activation)
                replace_at(candidate["activation"], path, replacement)
                with self.assertRaises(helper.PreparationError):
                    helper.prepare_parameters(baseline, staged, candidate, NOW)
        for operation in ("activate", "rollback"):
            for path, replacement in (
                (("appsettings", "properties", "MOCK_RETAINED_SETTING"), "changed"),
                (("web", "properties", "numberOfWorkers"), 3),
            ):
                with self.subTest(operation=operation, drift=path):
                    current = deepcopy(staged)
                    replace_at(current, path, replacement)
                    with self.assertRaises(helper.PreparationError):
                        helper.prepare_parameters(
                            baseline, current, request_fixture(baseline, current, operation), NOW,
                        )
        active = recapture(baseline, helper.prepare_parameters(
            baseline, staged, activation, NOW,
        ))
        for label in ("unknown pin", "unknown binding", "unknown registration", "unknown image"):
            with self.subTest(active_rollback=label):
                current = deepcopy(active)
                config = json.loads(current["appsettings"]["properties"][CONFIG])
                registration = config["registrations"][0]
                if label == "unknown pin":
                    registration["pin"]["admission_revision"] = 2
                elif label == "unknown binding":
                    registration["target"]["database"] = "mock-unreviewed-catalog"
                elif label == "unknown registration":
                    registration["registration_id"] = "mock-unreviewed-registration"
                    config["admissions"][SUBJECT] = ["mock-unreviewed-registration"]
                else:
                    selector = "DOCKER|" + NEW_IMAGE.replace("2" * 64, "3" * 64)
                    current["web"]["properties"]["linuxFxVersion"] = selector
                    current["container_model"]["linux_fx_version"] = selector
                current["appsettings"]["properties"][CONFIG] = json.dumps(
                    config, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                )
                rollback = request_fixture(baseline, current, "rollback")
                rollback["expected_activation"] = activation_fixture()
                with self.assertRaises(helper.PreparationError):
                    helper.prepare_parameters(baseline, current, rollback, NOW)
        rollback = request_fixture(baseline, active, "rollback")
        with self.assertRaises(helper.PreparationError):
            helper.prepare_parameters(baseline, active, rollback, NOW)

    def test_private_exclusive_writer_rejects_symlinks(self):
        scratch = ROOT / "ontology/.local" / ("existing-app-test-" + uuid4().hex)
        scratch.mkdir(mode=0o700, parents=True)
        self.addCleanup(shutil.rmtree, scratch)
        relative = scratch.relative_to(ROOT)
        baseline = snapshot_fixture()
        document = helper.prepare_parameters(
            baseline, baseline, request_fixture(baseline, baseline), NOW,
        )
        destination = relative / "private/parameters.local.json"
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            helper.write_parameters_exclusive(document, destination)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        output = ROOT / destination
        self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(output.parent.stat().st_mode), 0o700)
        self.assertEqual(json.loads(output.read_text(encoding="utf-8")), document)
        original = output.read_bytes()
        with self.assertRaises((helper.PreparationError, OSError)):
            helper.write_parameters_exclusive(document, destination)
        self.assertEqual(output.read_bytes(), original)
        (scratch / "directory-link").symlink_to(scratch / "private", target_is_directory=True)
        (scratch / "file-link.local.json").symlink_to(output)
        unsafe_directory = scratch / "permissive"
        unsafe_directory.mkdir(mode=0o755)
        unsafe_directory.chmod(0o755)
        for candidate in (
            relative / "directory-link/new.local.json",
            relative / "file-link.local.json",
            relative / "permissive/new.local.json",
            relative / "private/../escaped.local.json",
            output,
        ):
            with self.subTest(path=str(candidate)):
                with self.assertRaises((helper.PreparationError, OSError)):
                    helper.write_parameters_exclusive(document, candidate)
        self.assertEqual(output.read_bytes(), original)
        self.assertFalse((scratch / "private/new.local.json").exists())

    def test_actual_private_input_reads_and_cli_redaction(self):
        scratch = ROOT / "ontology/.local" / ("existing-app-input-test-" + uuid4().hex)
        scratch.mkdir(mode=0o700, parents=True)
        self.addCleanup(shutil.rmtree, scratch)
        relative = scratch.relative_to(ROOT)
        baseline = snapshot_fixture()
        fixtures = {
            "baseline": baseline, "current": baseline,
            "request": request_fixture(baseline, baseline),
        }
        inputs = {}
        for name, value in fixtures.items():
            path = scratch / (name + ".local.json")
            path.write_text(json.dumps(value), encoding="utf-8")
            path.chmod(0o600)
            inputs[name] = path.relative_to(ROOT)
        self.assertEqual(helper._read(inputs["baseline"]), baseline)
        permissive = scratch / "mock-sensitive-marker.local.json"
        permissive.write_text(json.dumps(baseline), encoding="utf-8")
        permissive.chmod(0o644)
        (scratch / "final-link.local.json").symlink_to(scratch / "baseline.local.json")
        (scratch / "ancestor-link").symlink_to(scratch, target_is_directory=True)
        for candidate in (
            permissive.relative_to(ROOT),
            relative / "final-link.local.json",
            relative / "ancestor-link/baseline.local.json",
        ):
            with self.subTest(input=str(candidate)):
                with self.assertRaises((helper.PreparationError, OSError)):
                    helper._read(candidate)
                stdout, stderr = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    status = helper.main([
                        "--baseline", str(candidate), "--current", str(inputs["current"]),
                        "--request", str(inputs["request"]),
                        "--output", str(relative / "failed.local.json"),
                    ])
                self.assertEqual(status, 1)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(stderr.getvalue(), "parameter_preparation_failed\n")
                self.assertFalse((scratch / "failed.local.json").exists())
        original_fstat = os.fstat

        def wrong_owner(descriptor):
            information = original_fstat(descriptor)
            if not stat.S_ISREG(information.st_mode):
                return information
            fields = list(information)
            fields[4] = os.getuid() + 1
            return os.stat_result(fields)

        with patch.object(helper.os, "fstat", side_effect=wrong_owner):
            with self.assertRaises((helper.PreparationError, OSError)):
                helper._read(inputs["baseline"])
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = helper.main([
                    "--baseline", str(inputs["baseline"]), "--current", str(inputs["current"]),
                    "--request", str(inputs["request"]),
                    "--output", str(relative / "failed.local.json"),
                ])
            self.assertEqual(status, 1)
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(stderr.getvalue(), "parameter_preparation_failed\n")
            self.assertFalse((scratch / "failed.local.json").exists())


class ExistingAppCompiledArmTests(unittest.TestCase):
    def test_only_secure_configuration_children_with_explicit_order(self):
        artifact = Path(os.environ.get(
            "EXISTING_APP_UPDATE_ARM_PATH",
            ROOT / "ontology/.local/existing-app-update.arm.json",
        ))
        self.assertTrue(
            artifact.is_file(),
            "Compile infra/bicep/existing-app-update.bicep into "
            "ontology/.local/existing-app-update.arm.json before running this "
            "suite, or set EXISTING_APP_UPDATE_ARM_PATH to the compiled artifact.",
        )
        template = json.loads(artifact.read_text(encoding="utf-8"))
        raw_resources = template["resources"]
        resources = (
            list(raw_resources.values())
            if isinstance(raw_resources, dict) else raw_resources
        )
        self.assertEqual(len(resources), 2)
        self.assertEqual(
            [resource["type"] for resource in resources],
            ["Microsoft.Web/sites/config"] * 2,
        )
        settings_name = "[format('{0}/{1}', '" + APP + "', 'appsettings')]"
        web_name = "[format('{0}/{1}', '" + APP + "', 'web')]"
        by_name = {resource["name"]: resource for resource in resources}
        self.assertEqual(set(by_name), {settings_name, web_name})
        self.assertEqual(by_name[web_name]["dependsOn"], [
            "[resourceId('Microsoft.Web/sites/config', '" + APP + "', 'appsettings')]",
        ])
        self.assertFalse(by_name[settings_name].get("dependsOn"))
        self.assertEqual(set(template["parameters"]), {"appSettings", "webConfiguration"})
        for name, parameter in (
            (settings_name, "appSettings"), (web_name, "webConfiguration"),
        ):
            resource = by_name[name]
            with self.subTest(child=resource["name"]):
                self.assertEqual(resource["apiVersion"], "2023-12-01")
                self.assertEqual(
                    resource["properties"], "[parameters('" + parameter + "')]",
                )
                declaration = template["parameters"][parameter]
                self.assertEqual(declaration["type"].lower(), "secureobject")
                self.assertNotIn("defaultValue", declaration)
        self.assertFalse(template.get("outputs"))
        self.assertNotRegex(
            json.dumps(template),
            r"(?i)\blist[a-z]*\s*\(|deploymentScripts|roleAssignments",
        )


if __name__ == "__main__":
    unittest.main()
