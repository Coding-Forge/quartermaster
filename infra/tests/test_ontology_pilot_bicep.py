"""Offline compiled pilot graph checks, not Government or identity qualification.

The expression model executes emitted ARM guards against synthetic inputs. It
rejects unknown syntax rather than substituting successful values. Resource
references are opaque synthetic identities: no Azure, SQL, SDK or credentials
are contacted, and compilation writes only to stdout.
"""

from copy import deepcopy
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib
import unittest

from test_authority_bicep import (
    DEPLOYMENT,
    ImageArmModel,
    RejectedInput,
    nested_templates,
    resource_values,
)


ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "infra/bicep/ontology-pilot"
WORKFLOW = ROOT / ".github/workflows/validate-ontology-cloud-pilot.yml"
SCOPE = (
    "/subscriptions/00000000-0000-0000-0000-000000000001"
    "/resourceGroups/synthetic-ontology-pilot"
)


class PilotArmModel(ImageArmModel):
    """Pilot extensions leave the existing authority regression model untouched."""

    def __init__(self, template, parameters, cloud="AzureUSGovernment", scope=SCOPE,
                 app_hostname=None, deployment_location="usgovvirginia"):
        self.app_hostname = app_hostname
        self.deployment_location = deployment_location
        super().__init__(template, parameters, cloud, scope)

    def constrain(self, value, schema):
        if "$ref" in schema:
            reference = schema["$ref"]
            if not reference.startswith("#/definitions/"):
                raise AssertionError("unsupported pilot schema reference")
            schema = {
                **self.template["definitions"][reference.removeprefix("#/definitions/")],
                **{key: item for key, item in schema.items() if key != "$ref"},
            }
        if schema.get("type") in ("secureString", "secureObject"):
            schema = {
                **schema,
                "type": {"secureString": "string", "secureObject": "object"}[schema["type"]],
            }
        # ARM string allowedValues is case insensitive; strict casing must be
        # enforced by the emitted guard, not accidentally by the test model.
        if isinstance(value, str) and "allowedValues" in schema:
            allowed = schema["allowedValues"]
            if any(isinstance(item, str) and item.lower() == value.lower() for item in allowed):
                schema = {**schema, "allowedValues": [value]}
        items = schema.get("items")
        additional = schema.get("additionalProperties")
        allowed_elements = schema.get("allowedValues") if isinstance(value, list) else None
        if allowed_elements is not None:
            if not all(isinstance(item, str) for item in allowed_elements):
                raise AssertionError("unsupported pilot array allowedValues type")
            schema = {key: item for key, item in schema.items() if key != "allowedValues"}
        result = super().constrain(
            value, {key: item for key, item in schema.items() if key != "items"},
        )
        if isinstance(value, list) and items is not None:
            for item in value:
                self.constrain(item, items)
        if allowed_elements is not None:
            for item in value:
                self.constrain(item, {"type": "string", "allowedValues": allowed_elements})
        if isinstance(value, dict) and isinstance(additional, dict):
            for name in value.keys() - schema.get("properties", {}).keys():
                self.constrain(value[name], additional)
        return result

    def subscription_resource_id(self, resource_type, name):
        if resource_type == "Microsoft.Authorization/roleDefinitions":
            return self.subscription_scope + "/providers/" + resource_type + "/" + name
        return super().subscription_resource_id(resource_type, name)

    def resource_id(self, resource_type, *names):
        if resource_type == "Microsoft.Resources/resourceGroups" and "/resourceGroups/" not in self.scope:
            if len(names) != 1:
                raise AssertionError("unsupported subscription resource-group ID")
            return self.subscription_resource_id(resource_type, names[0])
        if "/" not in resource_type and len(names) >= 3 and "/" in names[1]:
            group, actual_type, *actual_names = names
            parts = actual_type.split("/")
            if len(parts) != len(actual_names) + 1:
                raise AssertionError("unsupported explicit-scope resourceId overload")
            suffix = "/".join(part for pair in zip(parts[1:], actual_names) for part in pair)
            return (
                f"/subscriptions/{resource_type}/resourceGroups/{group}"
                f"/providers/{parts[0]}/{suffix}"
            )
        return super().resource_id(resource_type, *names)

    def evaluate(self, value, bindings=None):
        if isinstance(value, dict) and "copy" in value:
            result = super().evaluate(
                {key: item for key, item in value.items() if key != "copy"}, bindings,
            )
            for loop in value["copy"]:
                name = loop["name"]
                result[name] = [
                    self.evaluate(loop["input"], {
                        **(bindings or {}), "__copy__": {name: index},
                    })
                    for index in range(self.evaluate(loop["count"], bindings))
                ]
            return result
        return super().evaluate(value, bindings)

    def node(self, node, bindings):
        if node[0] == "call":
            function, arguments = node[1:]
            values = lambda: [self.node(item, bindings) for item in arguments]
            if function == "environment":
                return {
                    "name": self.cloud,
                    "suffixes": {
                        "acrLoginServer": ".azurecr.us",
                        "keyvaultDns": ".vault.usgovcloudapi.net",
                        "azureWebsites": ".azurewebsites.us",
                    },
                }
            if function == "deployment":
                return {
                    "name": "synthetic-offline-deployment",
                    "location": self.deployment_location,
                }
            if function == "resourcegroup" and "/resourceGroups/" not in self.scope:
                raise AssertionError("resourceGroup evaluated at subscription scope")
            if function == "guid":
                return hashlib.sha256("|".join(map(str, values())).encode()).hexdigest()[:36]
            if function == "copyindex":
                items = values()
                return bindings["__copy__"][items[0]] + (items[1] if len(items) > 1 else 0)
            if function == "concat":
                items = values()
                if all(isinstance(item, list) for item in items):
                    return [value for item in items for value in item]
            if function == "union":
                items = values()
                if all(isinstance(item, list) for item in items):
                    result = []
                    for sequence in items:
                        for item in sequence:
                            if item not in result:
                                result.append(item)
                    return result
            if function == "string":
                value, = values()
                if isinstance(value, (dict, list)):
                    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
            if function == "int":
                value, = values()
                try:
                    return int(value)
                except (ValueError, TypeError):
                    raise RejectedInput("arm-integer-conversion") from None
            if function == "extensionresourceid":
                scope, resource_type, *names = values()
                return scope + "/providers/" + resource_type + "/" + "/".join(names)
            if function == "map":
                items = self.node(arguments[0], bindings)
                name, body = self.node(arguments[1], bindings)
                return [self.node(body, {**bindings, name: item}) for item in items]
            if function == "reference":
                items = values()
                identity = items[0]
                if identity in self.children:
                    return super().node(node, bindings)
                resource = next(
                    (item for key, item in self.resources().items()
                     if identity in (key, self.evaluate(item["name"]))),
                    None,
                )
                if resource is None:
                    raise AssertionError("unmodeled resource reference")
                if resource["type"] == "Microsoft.Web/sites":
                    properties = {
                        "defaultHostName": (
                            self.app_hostname or self.evaluate(resource["name"]) + ".azurewebsites.us"
                        ),
                    }
                    return {
                        "identity": {"principalId": "00000000-0000-0000-0000-000000000002"},
                        "properties": properties,
                        **properties,
                    }
                if resource["type"] == "Microsoft.ContainerRegistry/registries":
                    properties = {
                        "loginServer": self.evaluate(resource["name"]) + ".azurecr.us",
                    }
                    return {"properties": properties, **properties}
                raise AssertionError("unsupported pilot reference resource type")
        return super().node(node, bindings)


def graph(model):
    """Expand actual condition-selected deployments, retaining evaluated scope."""
    for identity, resource in model.resources().items():
        if resource.get("existing", False):
            continue
        if resource["type"] == DEPLOYMENT:
            yield from graph(model.children[identity])
        else:
            yield model, resource


class OntologyPilotBicepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("bicep")
        if compiler is None:
            candidate = Path.home() / ".azure/bin/bicep"
            if candidate.is_file() and os.access(candidate, os.X_OK):
                compiler = str(candidate)
        if compiler is None:
            raise AssertionError("OFFLINE_BICEP_EXECUTABLE_MISSING")
        paths = sorted(PILOT.rglob("*.bicep"))
        expected = {
            "bootstrap.bicep", "main.bicep", "types.bicep",
            "modules/bootstrap-require-valid.bicep",
            "modules/registry-bootstrap.bicep",
            "modules/certificate-access.bicep",
            "modules/require-valid.bicep",
        }
        if {path.relative_to(PILOT).as_posix() for path in paths} != expected:
            raise AssertionError("unexpected pilot Bicep source inventory")
        cls.templates = {}
        for path in paths:
            result = subprocess.run(
                [compiler, "build", "--no-restore", "--stdout", str(path)],
                cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
            )
            if result.returncode:
                codes = sorted(set(re.findall(r"\bBCP\d+\b", result.stderr)))
                raise AssertionError(
                    f"offline compile failed: {path.relative_to(ROOT)} "
                    f"exit={result.returncode} codes={','.join(codes)}"
                )
            cls.templates[path.relative_to(PILOT).as_posix()] = json.loads(result.stdout)

    def parameters(self, **changes):
        document = json.loads((PILOT / "synthetic.parameters.json").read_text())
        values = {name: item["value"] for name, item in document["parameters"].items()}
        values.update(changes)
        return values

    def model(self, changes=None, cloud="AzureUSGovernment", app_hostname=None, omitted=()):
        parameters = self.parameters(**(changes or {}))
        for name in omitted:
            parameters.pop(name, None)
        return PilotArmModel(
            self.templates["main.bicep"], parameters, cloud, SCOPE,
            app_hostname=app_hostname,
        )

    def resource(self, resource_type, changes=None):
        resources = [
            owner.evaluate(item) for owner, item in graph(self.model(changes))
            if item["type"] == resource_type
        ]
        self.assertEqual(len(resources), 1, resource_type)
        return resources[0]

    def bootstrap_model(self, changes=None, cloud="AzureUSGovernment", scope=None,
                        deployment_location="usgovvirginia"):
        document = json.loads((PILOT / "synthetic.bootstrap.parameters.json").read_text())
        values = {name: item["value"] for name, item in document["parameters"].items()}
        values.update(changes or {})
        return PilotArmModel(
            self.templates["bootstrap.bicep"], values, cloud,
            scope or SCOPE.split("/resourceGroups/", 1)[0],
            deployment_location=deployment_location,
        )

    def test_bootstrap_graph_is_exactly_new_resource_group_and_basic_registry_only(self):
        declarations = self.templates["bootstrap.bicep"]["parameters"]
        self.assertEqual(set(declarations), {
            "deploymentScopeRef", "deploymentLocation", "resourceGroupName",
            "location", "registryName",
        })
        self.assertTrue(all("defaultValue" not in declaration for declaration in declarations.values()))
        model = self.bootstrap_model()
        resources = [(owner, owner.evaluate(item)) for owner, item in graph(model)]
        self.assertCountEqual([resource["type"] for _, resource in resources], [
            "Microsoft.Resources/resourceGroups", "Microsoft.ContainerRegistry/registries",
        ])
        for owner, resource in resources:
            self.assertNotIn("identity", resource)
            self.assertFalse(resource.get("existing", False))
            self.assertEqual(resource["location"], model.parameters["location"])
            if resource["type"] == "Microsoft.Resources/resourceGroups":
                self.assertEqual(owner.scope, model.subscription_scope)
                self.assertEqual(resource["name"], model.parameters["resourceGroupName"])
            else:
                self.assertEqual(
                    owner.scope, model.subscription_scope + "/resourceGroups/"
                    + model.parameters["resourceGroupName"],
                )
                self.assertEqual(resource["name"], model.parameters["registryName"])
                self.assertEqual(resource["sku"], {"name": "Basic"})
                self.assertIs(resource["properties"]["adminUserEnabled"], False)
                self.assertFalse(resource["properties"].get("anonymousPullEnabled", False))
        outputs = {
            name: model.evaluate(definition["value"])
            for name, definition in model.template.get("outputs", {}).items()
        }
        self.assertEqual(set(outputs), {"resourceGroupId", "registryId", "registryLoginServer"})
        self.assertEqual(
            outputs["resourceGroupId"],
            model.subscription_scope + "/resourceGroups/" + model.parameters["resourceGroupName"],
        )
        self.assertEqual(
            outputs["registryId"],
            outputs["resourceGroupId"] + "/providers/Microsoft.ContainerRegistry/registries/"
            + model.parameters["registryName"],
        )
        self.assertEqual(
            outputs["registryLoginServer"], model.parameters["registryName"] + ".azurecr.us",
        )
        for extra in ("runtimeSettings", "imageDigest", "imageRepository", "enabled", "startApp",
                      "ownerQualifiedTarget", "provisionImagePullAssignment",
                      "provisionCertificateReadAssignment", "tenantId", "sqlDatabase"):
            with self.subTest(extra=extra), self.assertRaises(RejectedInput):
                self.bootstrap_model({extra: "synthetic-not-an-input"})

    def test_bootstrap_rejects_invalid_cloud_scope_names_and_locations_before_group_creation(self):
        guard = self.templates["modules/bootstrap-require-valid.bicep"]
        declarations = guard["parameters"]
        self.assertTrue(declarations)
        self.assertFalse(list(resource_values(guard)))
        for name, declaration in declarations.items():
            self.assertEqual(declaration["allowedValues"], [True])
            self.assertNotIn("defaultValue", declaration)
            with self.subTest(guard=name), self.assertRaises(RejectedInput):
                PilotArmModel(
                    guard, {key: key != name for key in declarations},
                    scope=SCOPE.split("/resourceGroups/", 1)[0],
                )
        model = self.bootstrap_model()
        identities = model.resources()
        guards = {
            identity for identity, resource in identities.items()
            if resource["type"] == DEPLOYMENT
            and resource["properties"]["template"] == guard
        }
        self.assertEqual(len(guards), 1)

        def waits_for_guard(identity, seen=()):
            self.assertNotIn(identity, seen, "bootstrap dependency cycle")
            if identity in guards:
                return True
            return any(
                waits_for_guard(model.evaluate(dependency), (*seen, identity))
                for dependency in identities[identity].get("dependsOn", [])
                if model.evaluate(dependency) in identities
            )

        for identity in identities:
            self.assertTrue(waits_for_guard(identity), "bootstrap resource bypasses pre-RG guard")
        invalid = (
            {"deploymentScopeRef": SCOPE},
            {"deploymentScopeRef": SCOPE.split("/resourceGroups/", 1)[0] + "-other"},
            {"deploymentScopeRef": SCOPE.split("/resourceGroups/", 1)[0].replace(
                "/subscriptions/", "/Subscriptions/")},
            {"deploymentLocation": "eastus"},
            {"deploymentLocation": "USGOVVIRGINIA"},
            {"deploymentLocation": "usgovtexas"},
            {"location": "eastus"},
            {"location": "USGOVVIRGINIA"},
            {"registryName": "SyntheticRegistry"},
            {"registryName": "synthetic-registry"},
            {"registryName": "synthetic.registry"},
            {"registryName": "syn"},
            {"resourceGroupName": "synthetic/group"},
            {"resourceGroupName": "synthetic-group."},
            {"resourceGroupName": "synthetic-group\n"},
        )
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(RejectedInput):
                self.bootstrap_model(changes)
        for cloud in ("AzureCloud", "AzureChinaCloud", "azureusgovernment"):
            with self.subTest(cloud=cloud), self.assertRaises(RejectedInput):
                self.bootstrap_model(cloud=cloud)

    def test_bootstrap_and_direct_registry_follow_actual_subscription_and_group_scopes(self):
        second_subscription = "/subscriptions/00000000-0000-0000-0000-000000000009"
        model = self.bootstrap_model({
            "deploymentScopeRef": second_subscription,
            "deploymentLocation": "usgovarizona",
            "location": "usgovtexas",
        }, scope=second_subscription, deployment_location="usgovarizona")
        registry_owner, registry = next(
            (owner, owner.evaluate(resource)) for owner, resource in graph(model)
            if resource["type"] == "Microsoft.ContainerRegistry/registries"
        )
        self.assertEqual(
            registry_owner.scope,
            second_subscription + "/resourceGroups/" + model.parameters["resourceGroupName"],
        )
        self.assertEqual(registry["location"], "usgovtexas")
        with self.assertRaises(RejectedInput):
            self.bootstrap_model(scope=second_subscription)
        template = self.templates["modules/registry-bootstrap.bicep"]
        self.assertEqual(set(template["parameters"]), {"deploymentScopeRef", "location", "registryName"})
        parameters = {
            "deploymentScopeRef": registry_owner.scope,
            "location": "usgovtexas",
            "registryName": model.parameters["registryName"],
        }
        direct = PilotArmModel(template, parameters, scope=registry_owner.scope)
        self.assertEqual(
            [resource["type"] for _, resource in graph(direct)],
            ["Microsoft.ContainerRegistry/registries"],
        )
        guarded = {
            identity for identity, resource in direct.resources().items()
            if resource["type"] == DEPLOYMENT
            and resource["properties"]["template"] == self.templates["modules/require-valid.bicep"]
        }
        self.assertEqual(len(guarded), 1)
        registry_resource, = [
            resource for resource in direct.resources().values()
            if resource["type"] == "Microsoft.ContainerRegistry/registries"
        ]
        self.assertTrue(
            guarded.intersection(direct.evaluate(registry_resource.get("dependsOn", []))),
            "direct registry creation bypasses its resource-group input guard",
        )
        for changes in (
            {"deploymentScopeRef": SCOPE},
            {"registryName": "SYNTHETIC"},
            {"location": "USGOVTEXAS"},
            {"location": "eastus"},
        ):
            with self.subTest(changes=changes), self.assertRaises(RejectedInput):
                PilotArmModel(template, {**parameters, **changes}, scope=registry_owner.scope)

    def test_default_graph_is_disabled_and_contains_only_dedicated_support_resources(self):
        controls = (
            "enabled", "startApp", "ownerQualifiedTarget",
            "provisionImagePullAssignment", "provisionCertificateReadAssignment",
        )
        model = self.model(omitted=(*controls, "existingImagePullAssignmentId",
                                    "existingCertificateReadAssignmentId"))
        for name in controls:
            self.assertIs(model.parameters[name], False, name)
        self.assertEqual(model.parameters["existingImagePullAssignmentId"], "")
        self.assertEqual(model.parameters["existingCertificateReadAssignmentId"], "")
        types = [item["type"] for _, item in graph(model)]
        self.assertCountEqual(types, [
            "Microsoft.Web/serverfarms",
            "Microsoft.Web/sites",
            "Microsoft.Web/sites/config",
            "Microsoft.Web/sites/basicPublishingCredentialsPolicies",
            "Microsoft.Web/sites/basicPublishingCredentialsPolicies",
        ])
        self.assertFalse(self.resource("Microsoft.Web/sites")["properties"]["enabled"])
        registry, = [
            item for item in model.resources().values()
            if item["type"] == "Microsoft.ContainerRegistry/registries"
        ]
        self.assertIs(registry.get("existing"), True)
        self.assertEqual(model.evaluate(registry["name"]), model.parameters["registryName"])
        self.assertNotIn("properties", registry)
        for nested in nested_templates(self.templates["main.bicep"]):
            for resource in resource_values(nested):
                if resource["type"] == "Microsoft.ContainerRegistry/registries":
                    self.assertIs(resource.get("existing"), True, "main must never manage the registry")
        plan = self.resource("Microsoft.Web/serverfarms")
        self.assertEqual(plan["kind"], "linux")
        self.assertTrue(plan["properties"]["reserved"])

    def test_direct_certificate_module_defaults_to_no_grants_and_validates_its_own_scope(self):
        parameters = self.parameters()
        direct = {
            "deploymentScopeRef": SCOPE,
            "appName": parameters["appName"],
            "principalId": "00000000-0000-0000-0000-000000000002",
            "certificateVaultName": parameters["certificateVaultName"],
            "certificateSecretName": parameters["certificateSecretName"],
        }
        template = self.templates["modules/certificate-access.bicep"]
        model = PilotArmModel(template, direct, scope=SCOPE)
        self.assertIs(model.parameters["provisionCertificateReadAssignment"], False)
        self.assertEqual(list(graph(model)), [])
        enabled = PilotArmModel(template, {
            **direct, "provisionCertificateReadAssignment": True,
        }, scope=SCOPE)
        self.assertCountEqual([resource["type"] for _, resource in graph(enabled)], [
            "Microsoft.Authorization/roleDefinitions", "Microsoft.Authorization/roleAssignments",
        ])
        for changes in (
            {"deploymentScopeRef": SCOPE + "-other"},
            {"principalId": "0" * 36},
            {"principalId": "00000000-0000-0000-0000-00000000000G"},
        ):
            with self.subTest(changes=changes), self.assertRaises(RejectedInput):
                PilotArmModel(template, {**direct, **changes}, scope=SCOPE)
        main = self.model()
        for owner in (main, model):
            names = [
                namespace["namespace"] + "." + name
                for namespace in owner.template.get("functions", [])
                for name in namespace["members"]
                if name.lower() == "guidvalid"
            ]
            self.assertEqual(len(names), 1)
            for value in ("", "0", "a-b", "a-b-c-d", "a-b-c-d-e-f", "0" * 36,
                          "00000000-0000-0000-0000-", "00000000-0000-0000-0000-00000000000G"):
                with self.subTest(function=names[0], malformed=value):
                    self.assertIs(owner.evaluate(f"[{names[0]}('{value}')]"), False)

    def test_examples_are_synthetic_placeholders_not_deployment_or_identity_evidence(self):
        values = self.parameters()
        for field in ("registryName", "appName", "planName",
                      "certificateVaultName", "certificateVaultResourceGroupName",
                      "certificateSecretName"):
            self.assertTrue(values[field].startswith("synthetic"), field)
        settings = values["runtimeSettings"]
        self.assertTrue(settings["sql_server"].startswith("synthetic-"))
        self.assertTrue(settings["sql_database"].startswith("synthetic-"))
        self.assertIn("unqualified", settings["target_qualification_ref"])
        self.assertEqual(values["imageDigest"], "0" * 64)
        self.assertEqual(values["certificateSecretVersion"], "0" * 32)
        text = json.dumps(values)
        identifiers = re.findall(
            r"(?<![0-9a-f])[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?![0-9a-f])",
            text,
        )
        self.assertTrue(identifiers)
        self.assertTrue(all(identifier.startswith("00000000-0000-0000-0000-") for identifier in identifiers))
        self.assertNotRegex(text, r"-----BEGIN |AccountKey=|SharedAccessSignature=|Bearer ")

    def test_emitted_true_only_guards_reject_false_and_gate_every_resource(self):
        guard = self.templates["modules/require-valid.bicep"]
        declarations = guard["parameters"]
        self.assertGreaterEqual(len(declarations), 7)
        for name, schema in declarations.items():
            with self.subTest(guard=name):
                self.assertEqual(schema["allowedValues"], [True])
                self.assertNotIn("defaultValue", schema)
                with self.assertRaises(RejectedInput):
                    PilotArmModel(guard, {key: key != name for key in declarations})

        def verify(model, inherited=False):
            resources = model.resources()
            guards = {
                identity for identity, item in resources.items()
                if item["type"] == DEPLOYMENT
                and item["properties"]["template"] == guard
            }

            def gated(identity, seen=()):
                self.assertNotIn(identity, seen, "dependency cycle")
                if identity in guards:
                    return True
                dependencies = resources[identity].get("dependsOn", [])
                return any(
                    gated(model.evaluate(dependency), (*seen, identity))
                    for dependency in dependencies
                    if model.evaluate(dependency) in resources
                )

            for identity, resource in resources.items():
                if resource.get("existing", False):
                    continue
                with self.subTest(resource=identity):
                    admitted = inherited or gated(identity)
                    self.assertTrue(admitted, "resource can run before input validation")
                    if resource["type"] == DEPLOYMENT:
                        verify(model.children[identity], admitted)

        verify(self.model({
            "provisionImagePullAssignment": True,
            "provisionCertificateReadAssignment": True,
        }))

    def test_compiled_guards_reject_invalid_government_names_locations_and_digests(self):
        cases = {
            "wrong-scope": {"deploymentScopeRef": SCOPE + "-other"},
            "wrong-scope-case": {"deploymentScopeRef": SCOPE.replace("synthetic", "SYNTHETIC")},
            "commercial-region": {"location": "eastus"},
            "government-region-case": {"location": "USGOVVIRGINIA"},
            "registry-case": {"registryName": "SyntheticRegistry"},
            "registry-punctuation": {"registryName": "synthetic-registry"},
            "app-case": {"appName": "Synthetic-app"},
            "app-trailing-hyphen": {"appName": "synthetic-app-"},
            "plan-slash": {"planName": "synthetic/plan"},
            "vault-leading-digit": {"certificateVaultName": "0syntheticvault"},
            "certificate-unversioned": {"certificateSecretVersion": ""},
            "certificate-version-case": {"certificateSecretVersion": "A" * 32},
            "digest-nonhex": {"imageDigest": "g" * 64},
            "digest-case": {"imageDigest": "A" * 64},
            "digest-short": {"imageDigest": "a" * 63},
            "image-tag": {"imageRepository": "synthetic/pilot:latest"},
            "image-registry-injection": {"imageRepository": "https://other.azurecr.io/pilot"},
            "image-parent": {"imageRepository": "synthetic/../pilot"},
            "image-empty-segment": {"imageRepository": "synthetic//pilot"},
        }
        for label, changes in cases.items():
            with self.subTest(case=label), self.assertRaises(RejectedInput):
                self.model(changes)
        for cloud in ("AzureCloud", "AzureChinaCloud", "azureusgovernment"):
            with self.subTest(cloud=cloud), self.assertRaises(RejectedInput):
                self.model(cloud=cloud)

    def test_website_and_scm_are_independently_deny_by_default_with_no_publish_credentials(self):
        properties = self.resource("Microsoft.Web/sites")["properties"]
        self.assertTrue(properties["httpsOnly"])
        config = properties["siteConfig"]
        self.assertEqual(config["minTlsVersion"], "1.2")
        self.assertEqual(config["scmMinTlsVersion"], "1.2")
        self.assertEqual(config["ftpsState"], "Disabled")
        self.assertEqual(config["ipSecurityRestrictionsDefaultAction"], "Deny")
        self.assertEqual(config["scmIpSecurityRestrictionsDefaultAction"], "Deny")
        self.assertFalse(config["scmIpSecurityRestrictionsUseMain"])
        values = self.parameters()
        for key, parameter in (
            ("ipSecurityRestrictions", "websiteAllowedCidrs"),
            ("scmIpSecurityRestrictions", "scmAllowedCidrs"),
        ):
            self.assertEqual(
                [item["ipAddress"] for item in config[key]], values[parameter],
            )
            self.assertTrue(all(item["action"] == "Allow" for item in config[key]))
            self.assertTrue(all("headers" not in item and "tag" not in item for item in config[key]))
        for parameter in ("websiteAllowedCidrs", "scmAllowedCidrs"):
            for cidrs in ([], ["0.0.0.0/0"], ["203.0.113.1/33"], ["256.0.0.1/32"],
                          ["203.0.113.01/32"], ["AzureCloud"], ["*"], ["203.0.113.1/32\n"]):
                with self.subTest(parameter=parameter, cidrs=cidrs), self.assertRaises(RejectedInput):
                    self.model({parameter: cidrs})
        policies = [
            owner.evaluate(item) for owner, item in graph(self.model())
            if item["type"] == "Microsoft.Web/sites/basicPublishingCredentialsPolicies"
        ]
        self.assertEqual({item["name"].rsplit("/", 1)[-1] for item in policies}, {"ftp", "scm"})
        self.assertTrue(all(item["properties"]["allow"] is False for item in policies))

    def test_immutable_image_and_managed_identity_have_no_sql_identity_fallback(self):
        values = self.parameters()
        app = self.resource("Microsoft.Web/sites")
        config = app["properties"]["siteConfig"]
        self.assertEqual(
            config["linuxFxVersion"],
            f"DOCKER|{values['registryName']}.azurecr.us/"
            f"{values['imageRepository']}@sha256:{values['imageDigest']}",
        )
        self.assertEqual(app["identity"], {"type": "SystemAssigned"})
        self.assertTrue(config["acrUseManagedIdentityCreds"])
        self.assertNotIn("acrUserManagedIdentityID", config)
        self.assertNotIn("appSettings", config)
        settings = self.resource("Microsoft.Web/sites/config")["properties"]
        self.assertEqual(settings["WEBSITES_PORT"], "8000")
        self.assertEqual(settings["AZURE_AUTHORITY_HOST"], "https://login.microsoftonline.us/")
        self.assertEqual(settings["ONTOLOGY_PILOT_ENABLED"], "false")
        self.assertNotIn("AZURE_CLIENT_ID", settings)
        expected = {
            **values["runtimeSettings"],
            "enabled": False,
            "public_origin": f"https://{values['appName']}.azurewebsites.us",
            "certificate_secret_url":
                f"https://{values['certificateVaultName']}.vault.usgovcloudapi.net/secrets/"
                f"{values['certificateSecretName']}/{values['certificateSecretVersion']}",
            "sql_schema": "ontology_pilot_synthetic",
            "allowed_sql_targets": [[
                values["runtimeSettings"]["sql_server"], values["runtimeSettings"]["sql_database"],
            ]],
            "target_qualified": False,
        }
        self.assertEqual(json.loads(settings["ONTOLOGY_PILOT_CONFIG"]), expected)
        self.assertFalse(any(
            re.search(r"PASSWORD|CLIENT_SECRET|FABRIC.*IDENTITY|SQL.*IDENTITY|MOCK|DEMO_ACTOR", name)
            for name in settings
        ))

    def test_explicit_support_grants_are_minimal_secret_name_scoped_and_never_sql(self):
        changes = {
            "provisionImagePullAssignment": True,
            "provisionCertificateReadAssignment": True,
        }
        expanded = [
            (owner, owner.evaluate(item)) for owner, item in graph(self.model(changes))
        ]
        assignments = [(owner, item) for owner, item in expanded
                       if item["type"] == "Microsoft.Authorization/roleAssignments"]
        definitions = [(owner, item) for owner, item in expanded
                       if item["type"] == "Microsoft.Authorization/roleDefinitions"]
        self.assertEqual(len(assignments), 2)
        self.assertEqual(len(definitions), 1)
        owner, definition = definitions[0]
        self.assertEqual(definition["properties"]["type"], "CustomRole")
        self.assertEqual(definition["properties"]["assignableScopes"], [owner.scope])
        self.assertEqual(definition["properties"]["permissions"], [{
            "actions": [], "notActions": [],
            "dataActions": ["Microsoft.KeyVault/vaults/secrets/getSecret/action"],
            "notDataActions": [],
        }])
        values = self.parameters()
        secret_scope = (
            SCOPE.split("/resourceGroups/")[0]
            + "/resourceGroups/" + values["certificateVaultResourceGroupName"]
            + "/providers/Microsoft.KeyVault/vaults/" + values["certificateVaultName"]
            + "/secrets/" + values["certificateSecretName"]
        )
        scopes = {item["scope"] for _, item in assignments}
        self.assertEqual(scopes, {
            SCOPE + "/providers/Microsoft.ContainerRegistry/registries/" + values["registryName"],
            secret_scope,
        })
        self.assertTrue(any(
            item["properties"]["roleDefinitionId"].endswith(
                "/Microsoft.Authorization/roleDefinitions/7f951dda-4ed3-4680-a7ca-43fe172d538d",
            )
            for _, item in assignments
        ))
        self.assertEqual(
            {item["properties"]["principalId"] for _, item in assignments},
            {"00000000-0000-0000-0000-000000000002"},
        )
        allowed_types = {
            "Microsoft.Resources/deployments",
            "Microsoft.Resources/resourceGroups",
            "Microsoft.ContainerRegistry/registries",
            "Microsoft.Web/serverfarms",
            "Microsoft.Web/sites",
            "Microsoft.Web/sites/config",
            "Microsoft.Web/sites/basicPublishingCredentialsPolicies",
            "Microsoft.Authorization/roleAssignments",
            "Microsoft.Authorization/roleDefinitions",
        }
        for template in self.templates.values():
            for nested in nested_templates(template):
                for resource in resource_values(nested):
                    if resource.get("existing", False):
                        self.assertIn(resource["type"], {
                            "Microsoft.KeyVault/vaults", "Microsoft.KeyVault/vaults/secrets",
                            "Microsoft.ContainerRegistry/registries",
                        })
                        continue
                    self.assertIn(resource["type"], allowed_types)
        output_names = set(self.templates["main.bicep"].get("outputs", {}))
        self.assertLessEqual(output_names, {
            "appId", "planId", "registryId", "registryLoginServer",
            "runtimeIdentityId", "publicOrigin", "provisioningStatus",
        })
        output_values = self.model().evaluate({
            name: output["value"]
            for name, output in self.templates["main.bicep"].get("outputs", {}).items()
        })
        output_text = json.dumps(output_values)
        self.assertNotIn(values["certificateSecretVersion"], output_text)
        self.assertNotIn(json.dumps(values["runtimeSettings"]), output_text)
        self.assertEqual(
            output_values["runtimeIdentityId"], "00000000-0000-0000-0000-000000000002",
        )
        self.assertIn("NOT_QUALIFIED", output_values["provisioningStatus"])

    def test_startup_requires_explicit_qualified_configuration_and_support_grant_stage(self):
        cases = [
            {"enabled": True},
            {"startApp": True},
            {"enabled": True, "startApp": True, "ownerQualifiedTarget": True},
            {"enabled": True, "startApp": True, "ownerQualifiedTarget": True,
             "provisionImagePullAssignment": True},
            {"runtimeSettings": {}},
            {"existingImagePullAssignmentId": SCOPE + "/providers/Microsoft.Authorization/roleAssignments/"
             + "00000000-0000-0000-0000-000000000099"},
            {"existingCertificateReadAssignmentId": SCOPE + "/providers/Microsoft.KeyVault/vaults/"
             + "synthetic-vault/providers/Microsoft.Authorization/roleAssignments/"
             + "00000000-0000-0000-0000-000000000099"},
        ]
        for changes in cases:
            with self.subTest(parameters=sorted(changes)), self.assertRaises(RejectedInput):
                self.model(changes)
        with self.assertRaises(RejectedInput):
            self.model({
                "enabled": True, "startApp": True, "ownerQualifiedTarget": True,
                "provisionImagePullAssignment": True, "provisionCertificateReadAssignment": True,
            })

    def test_closed_configuration_rejects_missing_groups_commercial_sql_and_bypasses(self):
        baseline = self.parameters()["runtimeSettings"]
        replacements = {
            "tenant_id": ("not-a-tenant",),
            "api_client_id": (baseline["web_client_id"],),
            "spa_client_ids": ([], [baseline["api_client_id"]]),
            "trusted_proxy_cidrs": ([], ["0.0.0.0/0"], ["*"]),
            "sql_server": (
                "synthetic.database.windows.net",
                "synthetic.high-datawarehouse.fabric.microsoft.us",
                "synthetic.high-database.fabric.microsoft.us.evil.invalid",
                "synthetic.high-database.fabric.microsoft.us;Password=synthetic",
            ),
            "sql_database": ("", "synthetic;database"),
            "schema_sha256": ("", "A" * 64),
            "validator_sha256": ("not-a-hash",),
            "migration_sha256": ("0" * 63,),
            "admission_sha256": ("g" * 64,),
            "admission": ([], baseline["admission"][:1]),
            "target_qualification_ref": ("",),
        }
        for field in baseline:
            missing = deepcopy(baseline)
            del missing[field]
            with self.subTest(missing=field), self.assertRaises(RejectedInput):
                self.model({"runtimeSettings": missing})
        for field, values in replacements.items():
            for value in values:
                invalid = deepcopy(baseline)
                invalid[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(RejectedInput):
                    self.model({"runtimeSettings": invalid})
        for extra, value in (
            ("allow_mock_planning", True),
            ("allow_test_identities", True),
            ("sql_schema", "ontology_i2"),
            ("allowed_sql_targets", [["synthetic.database.windows.net", "other"]]),
            ("certificate_secret_url", "https://synthetic.vault.azure.net/secrets/certificate"),
        ):
            invalid = {**baseline, extra: value}
            with self.subTest(extra=extra), self.assertRaises(RejectedInput):
                self.model({"runtimeSettings": invalid})

    def test_external_origin_uses_validated_returned_government_hostname_not_a_guessed_name(self):
        returned_hostname = "synthetic-pilot-generated-123.usgovvirginia-01.azurewebsites.us"
        model = self.model(app_hostname=returned_hostname)
        settings = [
            owner.evaluate(item)["properties"]
            for owner, item in graph(model)
            if item["type"] == "Microsoft.Web/sites/config"
        ]
        self.assertEqual(len(settings), 1)
        configuration = json.loads(settings[0]["ONTOLOGY_PILOT_CONFIG"])
        self.assertEqual(configuration["public_origin"], "https://" + returned_hostname)
        for invalid in (
            "synthetic.azurewebsites.net",
            "synthetic.azurewebsites.us.evil.invalid",
            "SYNTHETIC.azurewebsites.us",
            "synthetic/other.azurewebsites.us",
            ".azurewebsites.us",
        ):
            with self.subTest(host=invalid), self.assertRaises(RejectedInput):
                self.model(app_hostname=invalid)

    def test_emitted_configuration_matches_current_backend_settings_and_environment_names(self):
        source = (ROOT / "ontology/pilot/settings.py").read_text()
        module = ast.parse(source)
        settings_class, = [
            node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "Settings"
        ]
        fields = {
            node.target.id for node in settings_class.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        settings = self.resource("Microsoft.Web/sites/config")["properties"]
        emitted = json.loads(settings["ONTOLOGY_PILOT_CONFIG"])
        self.assertEqual(set(emitted), fields)
        loader, = [
            node for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "load_settings"
        ]
        environment_names = {
            node.args[0].value
            for node in ast.walk(loader)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Attribute)
            and isinstance(node.func.value.value, ast.Name)
            and node.func.value.value.id == "os" and node.func.value.attr == "environ"
            and node.func.attr == "get" and node.args
            and isinstance(node.args[0], ast.Constant)
        }
        self.assertEqual(environment_names, {"ONTOLOGY_PILOT_ENABLED", "ONTOLOGY_PILOT_CONFIG"})
        self.assertLessEqual(environment_names, settings.keys())
        self.assertEqual(
            emitted["schema_sha256"],
            hashlib.sha256((ROOT / "ontology/contracts/catalog.schema.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(
            emitted["validator_sha256"],
            hashlib.sha256((ROOT / "ontology/contracts/validate.py").read_bytes()).hexdigest(),
        )

    def test_existing_assignment_references_permit_start_without_creating_or_adopting_grants(self):
        values = self.parameters()
        registry_scope = (
            SCOPE + "/providers/Microsoft.ContainerRegistry/registries/" + values["registryName"]
        )
        secret_scope = (
            SCOPE.split("/resourceGroups/")[0]
            + "/resourceGroups/" + values["certificateVaultResourceGroupName"]
            + "/providers/Microsoft.KeyVault/vaults/" + values["certificateVaultName"]
            + "/secrets/" + values["certificateSecretName"]
        )
        suffix = "/providers/Microsoft.Authorization/roleAssignments/00000000-0000-0000-0000-000000000099"
        changes = {
            "enabled": True, "startApp": True, "ownerQualifiedTarget": True,
            "existingImagePullAssignmentId": registry_scope + suffix,
            "existingCertificateReadAssignmentId": secret_scope + suffix,
        }
        model = self.model(changes)
        self.assertFalse(any(
            item["type"].startswith("Microsoft.Authorization/")
            for _, item in graph(model)
        ))
        self.assertTrue(self.resource("Microsoft.Web/sites", changes)["properties"]["enabled"])
        for flag in ("provisionImagePullAssignment", "provisionCertificateReadAssignment"):
            with self.subTest(flag=flag), self.assertRaises(RejectedInput):
                self.model({**changes, flag: True})
        for field in ("existingImagePullAssignmentId", "existingCertificateReadAssignmentId"):
            for invalid in (
                changes[field].replace("/resourceGroups/", "/resourceGroups/other-"),
                changes[field].replace("000000000099", "not-a-guidxx"),
                changes[field] + "/extra",
                changes[field] + "/",
                changes[field].rsplit("/", 1)[0] + "/intervening/"
                    + changes[field].rsplit("/", 1)[1],
                changes[field].replace("/providers/Microsoft.Authorization/",
                                       "/intervening/providers/Microsoft.Authorization/"),
                changes[field].replace("/resourceGroups/", "/resourcegroups/"),
            ):
                with self.subTest(field=field), self.assertRaises(RejectedInput):
                    self.model({**changes, field: invalid})

    def test_existing_hosted_and_authority_regression_artifacts_are_unchanged(self):
        baselines = {
            "infra/tests/test_authority_bicep.py": "e2fe6e2287bb3768f671666a8ec1cdbacee78ca4",
            "infra/bicep/main.bicep": "7f74df3246d5ddb6b4eedc523fd62d99d3d9c0d2",
        }
        for name, expected in baselines.items():
            with self.subTest(path=name):
                data = (ROOT / name).read_bytes()
                self.assertEqual(
                    hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest(),
                    expected,
                )


class OntologyPilotWorkflowTests(unittest.TestCase):
    def test_existing_ontology_workflow_adds_pilot_dependencies_and_contracts_once(self):
        source = (ROOT / ".github/workflows/validate-ontology.yml").read_text()
        old_steps = (
            "      - name: Install isolated local API and test dependencies\n"
            "        run: uv sync --project ontology --locked --extra api --group api-test\n"
            "      - name: Test management endpoints with in-process clients and no network\n"
            "        run: uv run --project ontology --locked --extra api --group api-test "
            "python -m unittest discover -s ontology/api -p 'test_*.py'\n"
        )
        new_steps = (
            "      - name: Install isolated local and pilot API test dependencies\n"
            "        run: uv sync --project ontology --locked --extra api --extra cloud-pilot --group api-test\n"
            "      - name: Test local and pilot management endpoints with no cloud access\n"
            "        run: uv run --project ontology --locked --extra api --extra cloud-pilot --group api-test "
            "python -m unittest discover -s ontology/api -p 'test_*.py'\n"
            "      - name: Test pilot packaging, operator and SQL contracts with no cloud access\n"
            "        run: uv run --project ontology --locked --extra api --extra cloud-pilot --group api-test "
            "python -m unittest discover -s ontology/contracts/cloud_pilot -p 'test_*.py'\n"
        )
        self.assertEqual(source.count(new_steps), 1)
        api_job = source.split("\n  api:\n", 1)[1].split("\n  web:\n", 1)[0]
        self.assertIn(new_steps, api_job)
        self.assertEqual(source.count("discover -s ontology/api -p 'test_*.py'"), 1)
        self.assertEqual(source.count("discover -s ontology/contracts/cloud_pilot -p 'test_*.py'"), 1)
        timeout = "  contracts:\n    runs-on: ubuntu-latest\n    timeout-minutes: 30\n"
        self.assertEqual(source.count(timeout), 1)
        restored = source.replace(new_steps, old_steps, 1).replace(
            timeout, timeout.replace("30", "15"), 1
        ).encode()
        self.assertEqual(
            hashlib.sha1(f"blob {len(restored)}\0".encode() + restored).hexdigest(),
            "6b823992acfd6eebb6fe455ed2f68211aed593b8",
            "unrelated existing workflow behavior changed",
        )
        manifest = tomllib.loads((ROOT / "ontology/pyproject.toml").read_text())
        dependencies = {
            re.split(r"[\[<>=!~;]", requirement, maxsplit=1)[0].lower()
            for requirement in manifest["project"]["dependencies"]
            + manifest["project"]["optional-dependencies"]["api"]
            + manifest["project"]["optional-dependencies"]["cloud-pilot"]
            + manifest["dependency-groups"]["api-test"]
        }
        self.assertLessEqual({
            "jsonschema", "fastapi", "httpx", "pydantic", "azure-identity",
            "azure-keyvault-secrets", "cryptography", "msal", "pyjwt", "pyodbc",
        }, dependencies)

    def test_workflow_is_offline_validation_only_without_credentials_or_deployment(self):
        source = WORKFLOW.read_text()
        self.assertRegex(source, r"(?m)^permissions:\n  contents: read\n")
        self.assertEqual(len(re.findall(r"(?m)^\s*permissions:", source)), 1)
        self.assertNotRegex(
            source,
            r"(?i)secrets[.:\[]|id-token|azure/login|azure/cli|environment:|"
            r"AZURE_(?:TENANT|SUBSCRIPTION|CLIENT)|--access-token|what-if|"
            r"deploymentScripts|az\s+(?:deployment|ad|role|webapp|acr|keyvault)",
        )
        self.assertEqual(
            re.findall(r"(?m)^\s+- uses: (\S+)\s*$", source),
            ["actions/checkout@v4", "actions/setup-python@v5",
             "actions/checkout@v4", "actions/setup-node@v4"],
        )
        self.assertEqual(
            re.findall(r"(?m)^  ([\w-]+):$", source.split("\njobs:\n", 1)[1]),
            ["infrastructure", "pilot-browser"],
        )
        browser = source.split("\n  pilot-browser:\n", 1)[1]
        self.assertRegex(browser, r"(?m)^    runs-on: ubuntu-latest$")
        self.assertRegex(browser, r"(?m)^          node-version: '24'$")
        self.assertRegex(browser, r"(?m)^          cache-dependency-path: ontology/web/package-lock.json$")
        self.assertNotRegex(source, r"(?m)^\s+(?:continue-on-error|if):")
        self.assertRegex(
            browser,
            r"(?m)^        working-directory: ontology/web\n"
            r"        run: npx --no-install playwright install --with-deps chromium$",
        )
        for path in ("ontology/web/**", "ontology/contracts/catalog.schema.json"):
            self.assertEqual(source.count(f"      - '{path}'"), 2, "PR and push must cover browser inputs")
        scripts = []
        lines = source.splitlines()
        for index, line in enumerate(lines):
            match = re.fullmatch(r"(\s*)run: (.+)", line)
            if match is None:
                continue
            indent, first = match.groups()
            if first == "|":
                block = []
                for following in lines[index + 1:]:
                    if following.strip() and len(following) - len(following.lstrip()) <= len(indent):
                        break
                    if following.strip():
                        block.append(following.strip())
                scripts.append(block)
            else:
                self.assertNotIn(first[:1], (">", "|"), "unsupported folded command")
                scripts.append([first])
        self.assertEqual(scripts, [
            [
                "set -euo pipefail",
                "az bicep install --version v0.46.1",
                'echo "$HOME/.azure/bin" >> "$GITHUB_PATH"',
            ],
            ["python3 -m unittest discover -s infra/tests -p 'test_ontology_pilot_bicep.py'"],
            [
                "set -euo pipefail",
                "while IFS= read -r -d '' template; do",
                'bicep lint --no-restore "$template"',
                "done < <(find infra/bicep/ontology-pilot -type f -name '*.bicep' -print0)",
                "git diff --check",
            ],
            ["npm --prefix ontology/web ci"],
            ["npx --no-install playwright install --with-deps chromium"],
            ["npm --prefix ontology/web run build:pilot"],
            ["npm --prefix ontology/web run test:pilot"],
            ["(cd ontology/web && npx --no-install playwright test --config tests/pilot/built.playwright.config.ts)"],
        ], "new workflow commands require independent offline-scope review")
        browser_commands = re.findall(r"(?m)^        run: (.+)$", browser)
        self.assertEqual(browser_commands, [script[0] for script in scripts[3:]])
        package = json.loads((ROOT / "ontology/web/package.json").read_text())
        self.assertEqual(
            package["scripts"]["test:pilot"],
            "playwright test --config tests/pilot/playwright.config.ts",
        )
        self.assertIn("--config vite.pilot.config.ts", package["scripts"]["build:pilot"])
        for filename, test_match, server in (
            ("playwright.config.ts", "workspace.spec.ts", "server.mjs"),
            ("built.playwright.config.ts", "built.spec.ts", "built-server.mjs"),
        ):
            config = (ROOT / "ontology/web/tests/pilot" / filename).read_text()
            self.assertIn(f'testMatch: "{test_match}"', config)
            self.assertIn(f'command: "node tests/pilot/{server}"', config)
            self.assertIn("reuseExistingServer: false", config)


if __name__ == "__main__":
    unittest.main()
