"""Offline synthetic contracts; no Azure calls, compilation or deployment proof."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime, timezone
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

from test_existing_app_update import (
    NEW_IMAGE, NOW, RESOURCE as ORIGINAL_PILOT, replace_at, snapshot_fixture,
    writable_web_fixture,
)


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "prepare_managed_app_update", ROOT / "infra/prepare_managed_app_update.py",
)
helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helper)
runtime = helper.runtime
RESOURCE = ORIGINAL_PILOT.rsplit("/", 1)[0] + "/synthetic-managed-existing"
CLIENT_ID = "00000000-0000-4000-8000-000000000008"
IDENTITY = (
    RESOURCE.split("/providers/")[0]
    + "/providers/Microsoft.ManagedIdentity/userAssignedIdentities/mock-existing"
)
MARKER = "mock-sensitive-settings-marker"


def managed_snapshot():
    snapshot = snapshot_fixture()
    snapshot["format"] = helper.SNAPSHOT_FORMAT
    snapshot["resource_id"] = RESOURCE
    snapshot["site"].update(id=RESOURCE, name=RESOURCE.rsplit("/", 1)[1])
    snapshot["site"]["properties"].update(state="Stopped", enabled=True)
    snapshot["site"]["identity"] = {
        "type": "UserAssigned",
        "userAssignedIdentities": {IDENTITY: {"clientId": CLIENT_ID}},
    }
    for suffix in ("web", "appsettings"):
        snapshot[suffix]["id"] = RESOURCE + "/config/" + suffix
    snapshot["appsettings"]["properties"]["MOCK_PRIVATE_SETTING"] = MARKER
    return snapshot


def release_request(baseline, current):
    bootstrap = {
        "format": runtime.FORMAT,
        "bundle_url": "https://mockbundle.blob.core.usgovcloudapi.net/releases/bundle.tar",
        "bundle_version": "synthetic-immutable-version-001",
        "bundle_sha256": "3" * 64,
        "bundle_length": 4096,
        "managed_identity_client_id": CLIENT_ID,
        "allowed_storage_accounts": ["mockbundle"],
        "connect_timeout_seconds": 5,
        "transfer_timeout_seconds": 20,
        "max_clock_error_ms": 100,
        "clock_refresh_seconds": 30,
    }
    return {
        "format": helper.REQUEST_FORMAT,
        "operation": "stage",
        "approved_resource_id": RESOURCE,
        "baseline_sha256": helper.snapshot_sha256(baseline),
        "expected_current_sha256": helper.snapshot_sha256(current),
        "expires_at_utc": "2026-12-18T16:05:00Z",
        "bootstrap": bootstrap,
        "deployment": {
            "format": runtime.DEPLOYMENT_FORMAT,
            "image_reference": NEW_IMAGE,
            "startup_command": list(runtime.STARTUP_COMMAND),
            "workdir": runtime.IMAGE_WORKDIR,
            "uid": runtime.MANAGED_UID,
            "gid": runtime.MANAGED_GID,
            "container_port": runtime.CONTAINER_PORT,
            "generation": "synthetic-managed-001",
            "build_id": "mock-reviewed-build",
            "contract_fingerprint": "4" * 64,
            "asset_manifest_sha256": "5" * 64,
            "bundle_sha256": bootstrap["bundle_sha256"],
            "bundle_length": bootstrap["bundle_length"],
            "packaging_fingerprints": {
                name: "6" * 64 for name in runtime.PACKAGING_PIN_NAMES
            },
        },
        "operational_prerequisites": {
            "exclusive_maintenance": "mock-owner-exclusive-window",
            "existing_bundle_access": "mock-source-bundle-read-not-witness-custody",
            "existing_key_vault_access": "mock-existing-versioned-secret-read",
            "existing_acr_pull_access": "mock-existing-registry-pull",
            "retained_capture_authority": "mock-independent-capture-review",
            "clock_source_qualification": "mock-clock-review",
            "origin_proxy_qualification": "mock-origin-proxy-review",
            "managed_image_release": "mock-independent-image-review",
        },
    }


def recapture(snapshot, *, parameters=None):
    result = deepcopy(snapshot)
    result["captured_at_utc"] = "2026-12-18T15:59:30Z"
    if parameters is not None:
        values = parameters["parameters"]
        result["web"]["properties"] = deepcopy(values["webConfiguration"]["value"])
        result["appsettings"]["properties"] = deepcopy(values["appSettings"]["value"])
        result["container_model"]["linux_fx_version"] = result["web"]["properties"]["linuxFxVersion"]
    return result


class ManagedExistingAppTests(unittest.TestCase):
    def setUp(self):
        previous = Path.cwd()
        os.chdir(ROOT)
        self.addCleanup(os.chdir, previous)
        self.baseline = managed_snapshot()
        self.current = deepcopy(self.baseline)
        self.current["captured_at_utc"] = "2026-12-18T15:59:00Z"
        self.request = release_request(self.baseline, self.current)

    def prepare(self, baseline=None, current=None, request=None):
        return helper.prepare_parameters(
            self.baseline if baseline is None else baseline,
            self.current if current is None else current,
            self.request if request is None else request,
            NOW,
        )

    def scratch(self):
        path = Path("ontology/.local") / ("managed-infra-test-" + uuid4().hex)
        path.mkdir(mode=0o700, parents=True)
        self.addCleanup(shutil.rmtree, path)
        return path

    def test_exact_existing_target_preserves_unrelated_configuration_using_runtime_contract(self):
        originals = deepcopy((self.baseline, self.current, self.request))
        with patch.object(runtime.Bootstrap, "parse", wraps=runtime.Bootstrap.parse) as bootstrap:
            with patch.object(
                runtime.DeploymentPins, "parse", wraps=runtime.DeploymentPins.parse,
            ) as deployment:
                document = self.prepare()
        bootstrap.assert_called_once_with(helper.canonical_json_bytes(self.request["bootstrap"]))
        deployment.assert_called_once()
        self.assertEqual(deployment.call_args.args, (
            helper.canonical_json_bytes(self.request["deployment"]),
        ))
        self.assertEqual(
            deployment.call_args.kwargs["bootstrap"].managed_identity_client_id, CLIENT_ID,
        )
        values = document["parameters"]
        self.assertEqual(set(values), {"appName", "webConfiguration", "appSettings"})
        self.assertEqual(values["appName"]["value"], "synthetic-managed-existing")
        self.assertNotEqual(values["appName"]["value"], ORIGINAL_PILOT.rsplit("/", 1)[1])
        expected_web = writable_web_fixture()
        expected_web.update(
            linuxFxVersion="DOCKER|" + NEW_IMAGE,
            appCommandLine=" ".join(runtime.STARTUP_COMMAND),
        )
        self.assertEqual(values["webConfiguration"]["value"], expected_web)
        expected_settings = deepcopy(self.baseline["appsettings"]["properties"])
        expected_settings.update({
            runtime.ENABLED_SETTING: "false",
            runtime.BOOTSTRAP_SETTING:
                helper.canonical_json_bytes(self.request["bootstrap"]).decode("utf-8"),
            "WEBSITES_PORT": str(runtime.CONTAINER_PORT),
        })
        self.assertEqual(values["appSettings"]["value"], expected_settings)
        self.assertIsNone(runtime.from_environment(values["appSettings"]["value"]))
        self.assertEqual((self.baseline, self.current, self.request), originals)
        values["webConfiguration"]["value"]["cors"]["allowedOrigins"].clear()
        self.assertEqual((self.baseline, self.current, self.request), originals)

    def test_disabled_is_not_stopped_and_unsupported_captures_never_stage(self):
        cases = [
            (("site", "properties", "state"), "Running"),
            (("site", "properties", "state"), None),
            (("site", "properties", "state"), "Unknown"),
            (("site", "properties", "reserved"), False),
            (("site", "kind"), "app,windows,container"),
            (("site", "id"), ORIGINAL_PILOT),
            (("container_model", "model"), "sidecar"),
            (("container_model", "sitecontainers"), []),
            (("web", "properties", "windowsFxVersion"), "DOCKER|mock"),
            (("web", "properties", "linuxFxVersion"), "SITECONTAINERS"),
            (("web", "properties", "unclassified"), True),
            (("complete",), False),
            (("site", "identity", "type"), "SystemAssigned"),
            (("site", "identity", "userAssignedIdentities"), {}),
            (("site", "identity", "userAssignedIdentities", IDENTITY, "clientId"),
             "00000000-0000-4000-8000-000000000009"),
        ]
        for path, replacement in cases:
            with self.subTest(path=path, replacement=replacement):
                baseline, current = deepcopy(self.baseline), deepcopy(self.current)
                for snapshot in (baseline, current):
                    replace_at(snapshot, path, replacement)
                    snapshot["site"]["properties"].update(enabled=False, scmSiteAlsoStopped=True)
                    snapshot["appsettings"]["properties"][runtime.ENABLED_SETTING] = "false"
                with self.assertRaises(helper.PreparationError):
                    self.prepare(baseline, current, release_request(baseline, current))
        current = deepcopy(self.current)
        del current["site"]["properties"]["state"]
        with self.assertRaises(helper.PreparationError):
            self.prepare(current=current, request=release_request(self.baseline, current))
        baseline, current = deepcopy(self.baseline), deepcopy(self.current)
        for snapshot in (baseline, current):
            snapshot["appsettings"]["properties"][runtime.ENABLED_SETTING] = "true"
        with self.assertRaises(helper.PreparationError):
            self.prepare(baseline, current, release_request(baseline, current))

    def test_immutable_gov_release_and_existing_attachment_are_not_replaceable_by_request(self):
        cases = [
            (("deployment", "image_reference"), NEW_IMAGE.replace(".azurecr.us", ".azurecr.io")),
            (("deployment", "image_reference"), NEW_IMAGE.replace("example.", "different.")),
            (("deployment", "image_reference"), "example.azurecr.us/quartermaster-api:latest"),
            (("deployment", "startup_command"), ["python", "unreviewed.py"]),
            (("deployment", "bundle_sha256"), "7" * 64),
            (("deployment", "bundle_length"), 4097),
            (("bootstrap", "bundle_url"),
             "https://mockbundle.blob.core.windows.net/releases/bundle.tar"),
            (("bootstrap", "bundle_url"),
             "https://mockbundle.blob.core.usgovcloudapi.net/releases/bundle.tar?sig=mock"),
            (("bootstrap", "allowed_storage_accounts"), ["notapproved"]),
            (("bootstrap", "bundle_version"), ""),
            (("bootstrap", "bundle_sha256"), "not-a-digest"),
            (("bootstrap", "bundle_length"), True),
            (("bootstrap", "managed_identity_client_id"),
             "00000000-0000-4000-8000-000000000009"),
            (("bootstrap", "sql_managed_identity"), True),
            (("operation",), "activate"),
            (("approved_resource_id",), ORIGINAL_PILOT),
        ]
        for path, replacement in cases:
            with self.subTest(path=path):
                request = deepcopy(self.request)
                replace_at(request, path, replacement)
                with self.assertRaises(helper.PreparationError):
                    self.prepare(request=request)
        request = deepcopy(self.request)
        del request["operational_prerequisites"]["existing_bundle_access"]
        request["operational_prerequisites"]["witness_custody"] = "not-source-bundle-access"
        with self.assertRaises(helper.PreparationError):
            self.prepare(request=request)
        baseline, current = deepcopy(self.baseline), deepcopy(self.current)
        for snapshot in (baseline, current):
            snapshot["site"]["identity"]["userAssignedIdentities"][IDENTITY + "-duplicate"] = {
                "clientId": CLIENT_ID,
            }
        with self.assertRaises(helper.PreparationError):
            self.prepare(baseline, current, release_request(baseline, current))

    def test_rehashed_drift_expiry_and_uncertain_captures_fail_closed(self):
        for path, replacement in (
            (("appsettings", "properties", "MOCK_PRIVATE_SETTING"), "unapproved-drift"),
            (("web", "properties", "numberOfWorkers"), 3),
            (("site", "properties", "httpsOnly"), False),
            (("site", "identity", "userAssignedIdentities", IDENTITY, "principalId"), CLIENT_ID),
            (("captured_at_utc",), "2026-12-18T15:49:59Z"),
            (("captured_at_utc",), "2026-12-18T16:00:01Z"),
        ):
            with self.subTest(path=path):
                current = deepcopy(self.current)
                replace_at(current, path, replacement)
                with self.assertRaises(helper.PreparationError):
                    self.prepare(current=current, request=release_request(self.baseline, current))
        for path, replacement in (
            (("expires_at_utc",), NOW),
            (("expires_at_utc",), "2026-12-18T16:15:00Z"),
            (("baseline_sha256",), "0" * 64),
            (("expected_current_sha256",), "0" * 64),
            (("operational_prerequisites", "exclusive_maintenance"), ""),
        ):
            with self.subTest(path=path):
                request = deepcopy(self.request)
                replace_at(request, path, replacement)
                with self.assertRaises(helper.PreparationError):
                    self.prepare(request=request)

    def test_independent_before_and_after_readbacks_require_stopped_exact_configuration(self):
        parameters = self.prepare()
        before = recapture(self.current)
        after = recapture(self.current, parameters=parameters)
        for after_apply, capture in ((False, before), (True, after)):
            with self.subTest(after_apply=after_apply):
                self.assertTrue(helper.verify_readback(
                    self.baseline, self.current, self.request, capture, NOW,
                    after_apply=after_apply,
                ))
            for path, replacement in (
                (("captured_at_utc",), self.current["captured_at_utc"]),
                (("captured_at_utc",), "2026-12-18T16:00:01Z"),
                (("site", "properties", "state"), "Running"),
                (("resource_id",), ORIGINAL_PILOT),
                (("appsettings", "properties", "MOCK_PRIVATE_SETTING"), "drift"),
                (("appsettings", "properties", runtime.ENABLED_SETTING), "true"),
                (("appsettings", "properties", runtime.BOOTSTRAP_SETTING), "{}"),
                (("appsettings", "properties", "WEBSITES_PORT"), "8080"),
                (("web", "properties", "appCommandLine"), "python unreviewed.py"),
                (("site", "identity", "userAssignedIdentities"), {}),
            ):
                with self.subTest(after_apply=after_apply, path=path):
                    bad = deepcopy(capture)
                    replace_at(bad, path, replacement)
                    with self.assertRaises(helper.PreparationError):
                        helper.verify_readback(
                            self.baseline, self.current, self.request, bad, NOW,
                            after_apply=after_apply,
                        )
        wrong_image = deepcopy(after)
        selector = "DOCKER|" + NEW_IMAGE.replace("2" * 64, "9" * 64)
        wrong_image["web"]["properties"]["linuxFxVersion"] = selector
        wrong_image["container_model"]["linux_fx_version"] = selector
        with self.assertRaises(helper.PreparationError):
            helper.verify_readback(
                self.baseline, self.current, self.request, wrong_image, NOW, after_apply=True,
            )
        with self.assertRaises(helper.PreparationError):
            helper.verify_readback(
                self.baseline, self.current, self.request, after,
                "2026-12-18T16:05:00Z", after_apply=True,
            )

    def _assert_tls_binding_readback_rejects_drift(self, *, after_apply):
        baseline, current = deepcopy(self.baseline), deepcopy(self.current)
        for snapshot in (baseline, current):
            snapshot["site"]["properties"]["hostNameSslStates"] = [{
                "name": "synthetic-managed-existing.azurewebsites.us",
                "sslState": "SniEnabled",
                "thumbprint": "a" * 40,
                "hostType": "Standard",
            }]
        request = release_request(baseline, current)
        parameters = self.prepare(baseline, current, request)
        capture = recapture(current, parameters=parameters if after_apply else None)
        self.assertTrue(helper.verify_readback(
            baseline, current, request, capture, NOW, after_apply=after_apply,
        ))
        for field, replacement in (("thumbprint", "b" * 40), ("sslState", "Disabled")):
            with self.subTest(field=field):
                drifted = deepcopy(capture)
                drifted["site"]["properties"]["hostNameSslStates"][0][field] = replacement
                with self.assertRaises(helper.PreparationError):
                    helper.verify_readback(
                        baseline, current, request, drifted, NOW, after_apply=after_apply,
                    )

    def test_before_apply_readback_rejects_tls_binding_drift_with_unchanged_web_and_settings(self):
        self._assert_tls_binding_readback_rejects_drift(after_apply=False)

    def test_after_apply_readback_rejects_tls_binding_drift_with_unchanged_web_and_settings(self):
        self._assert_tls_binding_readback_rejects_drift(after_apply=True)

    def test_concrete_protected_cli_handoff_runs_both_readback_paths_and_redacts_failures(self):
        scratch = self.scratch()
        paths = {name: scratch / (name + ".local.json") for name in (
            "baseline", "current", "request", "parameters", "handoff",
        )}
        for name, value in (
            ("baseline", self.baseline), ("current", self.current), ("request", self.request),
        ):
            helper.write_document_exclusive(value, paths[name])

        def invoke(arguments):
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch.object(helper, "datetime") as clock:
                clock.now.return_value = datetime(2026, 12, 18, 16, tzinfo=timezone.utc)
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    status = helper.main(arguments)
            self.assertNotIn(MARKER, stdout.getvalue() + stderr.getvalue())
            self.assertNotIn(self.request["bootstrap"]["bundle_url"],
                             stdout.getvalue() + stderr.getvalue())
            return status, stdout.getvalue(), stderr.getvalue()

        arguments = [
            "--baseline", str(paths["baseline"]), "--current", str(paths["current"]),
            "--request", str(paths["request"]), "--output", str(paths["parameters"]),
            "--handoff", str(paths["handoff"]),
        ]
        self.assertEqual(invoke(arguments), (0, "managed_parameters_and_handoff_written\n", ""))
        parameters = helper._read(paths["parameters"])
        handoff = helper._read(paths["handoff"])
        self.assertEqual(handoff["approved_resource_id"], RESOURCE)
        self.assertEqual(handoff["deployment_scope"], {
            "subscription_id": RESOURCE.split("/")[2],
            "resource_group": "mock-validation",
            "app_name": "synthetic-managed-existing",
        })
        self.assertEqual(handoff["working_directory"], str(ROOT))
        self.assertEqual(handoff["template"], "infra/bicep/managed-existing-app-update.bicep")
        self.assertEqual(
            [(read["method"], read["resource_path"]) for read in handoff["capture_reads"]],
            [("GET", RESOURCE), ("GET", RESOURCE + "/config/web"),
             ("POST", RESOURCE + "/config/appsettings/list")],
        )
        self.assertEqual(handoff["parameters_sha256"], hashlib.sha256(
            helper.canonical_json_bytes(parameters),
        ).hexdigest())
        self.assertEqual(handoff["before_configuration_sha256"],
                         helper.configuration_sha256(self.current))
        self.assertEqual(handoff["deployment"], self.request["deployment"])
        self.assertEqual(handoff["bootstrap"], self.request["bootstrap"])
        self.assertEqual(handoff["operational_prerequisites"],
                         self.request["operational_prerequisites"])
        commands = handoff["offline_verification_commands"]
        for phase in ("verify-before", "verify-after"):
            command = commands[phase]
            self.assertEqual(command[1:4], [
                "infra/prepare_managed_app_update.py", "--phase", phase,
            ])
            readback_path = Path(command[command.index("--readback") + 1])
            capture = recapture(
                self.current, parameters=parameters if phase == "verify-after" else None,
            )
            helper.write_document_exclusive(capture, readback_path)
            self.assertEqual(invoke(command[2:]), (0, "managed_readback_verified\n", ""))
            if phase == "verify-after":
                self.assertEqual(handoff["installed_configuration_sha256"],
                                 helper.configuration_sha256(capture))
        tampered = deepcopy(parameters)
        tampered["parameters"]["appSettings"]["value"]["MOCK_PRIVATE_SETTING"] = "changed"
        paths["parameters"].write_bytes(helper.canonical_json_bytes(tampered))
        self.assertEqual(invoke(commands["verify-before"][2:]), (
            1, "", "managed_preparation_failed_stop_progression\n",
        ))
        for name in ("parameters", "handoff"):
            self.assertEqual(stat.S_IMODE(paths[name].stat().st_mode), 0o600)

    def test_sensitive_files_are_private_exclusive_and_never_follow_links(self):
        scratch = self.scratch()
        destination = scratch / "protected/parameters.local.json"
        document = self.prepare()
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            helper.write_document_exclusive(document, destination)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertEqual(helper._read(destination), document)
        self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(destination.parent.stat().st_mode), 0o700)
        original = destination.read_bytes()
        (scratch / "directory-link").symlink_to(
            (ROOT / destination.parent), target_is_directory=True,
        )
        (scratch / "file-link.local.json").symlink_to(ROOT / destination)
        insecure = scratch / "insecure"
        insecure.mkdir(mode=0o755)
        insecure.chmod(0o755)
        for candidate in (
            destination,
            scratch / "directory-link/new.local.json",
            scratch / "file-link.local.json",
            insecure / "new.local.json",
            scratch / "protected/../escape.local.json",
            ROOT / scratch / "absolute.local.json",
            scratch / "not-ignored.json",
        ):
            with self.subTest(output=str(candidate)):
                with self.assertRaises((helper.PreparationError, OSError)):
                    helper.write_document_exclusive(document, candidate)
        self.assertEqual(destination.read_bytes(), original)
        self.assertFalse((destination.parent / "new.local.json").exists())
        insecure_file = scratch / "insecure.local.json"
        insecure_file.write_bytes(original)
        insecure_file.chmod(0o644)
        for candidate in (
            insecure_file, scratch / "file-link.local.json",
            scratch / "directory-link/parameters.local.json",
            ROOT / destination, scratch / "protected/../insecure.local.json",
        ):
            with self.subTest(input=str(candidate)):
                with self.assertRaises((helper.PreparationError, OSError)):
                    helper._read(candidate)


class ManagedExistingAppCompiledArmTests(unittest.TestCase):
    def test_only_approved_existing_site_writable_configuration_is_deployed(self):
        artifact = Path(os.environ.get(
            "MANAGED_EXISTING_APP_UPDATE_ARM_PATH",
            ROOT / "ontology/.local/managed-existing-app-update.arm.json",
        ))
        self.assertTrue(
            artifact.is_file(),
            "Executor prerequisite: compile infra/bicep/managed-existing-app-update.bicep "
            "to ontology/.local/managed-existing-app-update.arm.json, or set "
            "MANAGED_EXISTING_APP_UPDATE_ARM_PATH to that compiled template.",
        )
        template = json.loads(artifact.read_text(encoding="utf-8"))
        raw_resources = template["resources"]
        resources = list(raw_resources.values()) if isinstance(raw_resources, dict) else raw_resources
        self.assertEqual(len(resources), 2)
        self.assertEqual(
            {resource["type"] for resource in resources}, {"Microsoft.Web/sites/config"},
        )
        self.assertEqual(set(template["parameters"]), {
            "appName", "appSettings", "webConfiguration",
        })
        for name in ("appSettings", "webConfiguration"):
            self.assertEqual(template["parameters"][name]["type"].lower(), "secureobject")
            self.assertNotIn("defaultValue", template["parameters"][name])
        self.assertNotIn("defaultValue", template["parameters"]["appName"])
        by_child = {}
        for resource in resources:
            self.assertEqual(resource["apiVersion"], "2023-12-01")
            self.assertEqual(set(resource) - {"dependsOn"}, {
                "type", "apiVersion", "name", "properties",
            })
            name = resource["name"]
            self.assertIn("parameters('appName')", name)
            child = "appsettings" if "'appsettings'" in name else "web"
            self.assertIn("'" + child + "'", name)
            by_child[child] = resource
        self.assertEqual(set(by_child), {"appsettings", "web"})
        self.assertEqual(by_child["web"]["properties"], "[parameters('webConfiguration')]")
        self.assertEqual(
            by_child["appsettings"]["properties"],
            "[union(parameters('appSettings'), createObject('ONTOLOGY_MANAGED_ENABLED', 'false'))]",
        )
        self.assertFalse(by_child["appsettings"].get("dependsOn"))
        self.assertEqual(by_child["web"]["dependsOn"], [
            "[resourceId('Microsoft.Web/sites/config', parameters('appName'), 'appsettings')]",
        ])
        self.assertFalse(template.get("outputs"))
        self.assertNotRegex(
            json.dumps(template),
            r"(?i)\blist[a-z]*\s*\(|deploymentScripts|roleAssignments|"
            r"Microsoft\.ManagedIdentity|Microsoft\.ContainerRegistry",
        )


if __name__ == "__main__":
    unittest.main()
