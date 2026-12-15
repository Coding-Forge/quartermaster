"""Offline compiled-ARM checks, not Azure deployment or Government qualification.

The small expression model deliberately rejects unsupported syntax/functions.
It models only the emitted parameter/guard expressions; it is not an ARM
validator. Resource IDs and unique names are symbolic graph identities, not
claims about Azure-generated IDs/names. Compilation uses stdout, not files.
"""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = ROOT / "infra/bicep/authority"
DEPLOYMENT = "Microsoft.Resources/deployments"
STORAGE = "Microsoft.Storage/storageAccounts"
WEB = "Microsoft.Web"
GUARDS = {
    "namesValid", "peerDistinct", "skuConsistent",
    "keyReferenceValid", "governmentCloud",
}


class RejectedInput(ValueError):
    """A modeled compiled parameter constraint rejected synthetic input."""


TOKEN = re.compile(r"\s*('(?:[^']|'')*'|-?\d+|[A-Za-z_][A-Za-z_0-9]*|[(),.\[\]])")


def parse(expression):
    """Parse ARM function calls and property/index access without Python eval."""
    tokens = []
    position = 0
    while position < len(expression):
        match = TOKEN.match(expression, position)
        if match is None:
            raise AssertionError("unsupported ARM expression syntax")
        tokens.append(match.group(1))
        position = match.end()
    cursor = 0

    def consume(expected=None):
        nonlocal cursor
        token = tokens[cursor]
        cursor += 1
        if expected is not None and token != expected:
            raise AssertionError("unexpected ARM expression token")
        return token

    def value():
        token = consume()
        if token.startswith("'"):
            node = ("literal", token[1:-1].replace("''", "'"))
        elif re.fullmatch(r"-?\d+", token):
            node = ("literal", int(token))
        elif token.lower() in ("true", "false", "null") and (
            cursor == len(tokens) or tokens[cursor] != "("
        ):
            node = ("literal", {"true": True, "false": False, "null": None}[token.lower()])
        else:
            consume("(")
            arguments = []
            if tokens[cursor] != ")":
                arguments.append(value())
                while tokens[cursor] == ",":
                    consume(",")
                    arguments.append(value())
            consume(")")
            node = ("call", token.lower(), arguments)
        while cursor < len(tokens) and tokens[cursor] in (".", "["):
            accessor = consume()
            if accessor == ".":
                node = ("index", node, ("literal", consume()))
            else:
                node = ("index", node, value())
                consume("]")
        return node

    result = value()
    if cursor != len(tokens):
        raise AssertionError("unconsumed ARM expression syntax")
    return result


class ArmModel:
    """Fail-closed subset needed by these compiled synthetic configurations."""

    def __init__(self, template, parameters, cloud="AzureUSGovernment"):
        self.template = template
        self.cloud = cloud
        self.parameters = {}
        self.variables = {}
        self.children = {}
        declarations = template.get("parameters", {})
        if parameters.keys() - declarations.keys():
            raise RejectedInput("unknown-parameter")
        for name, schema in declarations.items():
            if name in parameters:
                value = parameters[name]
            elif "defaultValue" in schema:
                value = schema["defaultValue"]
            elif schema.get("nullable", False):
                value = None
            else:
                raise RejectedInput("missing-parameter")
            self.constrain(value, schema)
            self.parameters[name] = value
        for identity, resource in self.resources().items():
            if resource["type"] == DEPLOYMENT:
                properties = resource["properties"]
                if "template" not in properties:
                    raise AssertionError("external template is not modeled")
                child = ArmModel(
                    properties["template"],
                    {key: self.evaluate(item["value"])
                     for key, item in properties.get("parameters", {}).items()},
                    cloud,
                )
                self.children[identity] = child

    def resources(self):
        emitted = self.template.get("resources", [])
        if isinstance(emitted, dict):
            return emitted
        return {
            self.resource_id(item["type"], self.evaluate(item["name"])): item
            for item in emitted
        }

    def constrain(self, value, schema):
        if "$ref" in schema:
            prefix = "#/definitions/"
            reference = schema["$ref"]
            if not reference.startswith(prefix):
                raise AssertionError("unsupported parameter schema reference")
            schema = {
                **self.template["definitions"][reference[len(prefix):]],
                **{key: item for key, item in schema.items() if key != "$ref"},
            }
        if value is None and schema.get("nullable", False):
            return
        expected = {"string": str, "bool": bool, "int": int, "object": dict, "array": list}
        if schema.get("type") not in expected:
            raise AssertionError("unsupported parameter schema type")
        if type(value) is not expected[schema["type"]]:
            raise RejectedInput("parameter-type")
        if "allowedValues" in schema and not any(
            type(value) is type(item) and value == item for item in schema["allowedValues"]
        ):
            raise RejectedInput("parameter-allowed-values")
        if isinstance(value, (str, list)):
            if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", float("inf")):
                raise RejectedInput("parameter-length")
        if isinstance(value, dict):
            properties = schema.get("properties", {})
            required = schema.get("required", list(properties))
            if set(required) - value.keys():
                raise RejectedInput("missing-object-property")
            if schema.get("additionalProperties") is False and value.keys() - properties.keys():
                raise RejectedInput("unknown-object-property")
            for name in value.keys() & properties.keys():
                self.constrain(value[name], properties[name])
        supported = {
            "type", "nullable", "defaultValue", "allowedValues", "minLength",
            "maxLength", "properties", "required", "additionalProperties", "metadata",
        }
        if schema.keys() - supported:
            raise AssertionError("unsupported parameter constraint")

    @staticmethod
    def resource_id(resource_type, *names):
        return "/symbolic/" + resource_type + "/" + "/".join(names)

    def evaluate(self, value, bindings=None):
        if isinstance(value, dict):
            return {key: self.evaluate(item, bindings) for key, item in value.items()}
        if isinstance(value, list):
            return [self.evaluate(item, bindings) for item in value]
        if isinstance(value, str) and value.startswith("[") and not value.startswith("[["):
            if not value.endswith("]"):
                raise AssertionError("unterminated ARM expression")
            return self.node(parse(value[1:-1]), bindings or {})
        return value

    def node(self, node, bindings):
        kind = node[0]
        if kind == "literal":
            return node[1]
        if kind == "index":
            return self.node(node[1], bindings)[self.node(node[2], bindings)]
        if kind != "call":
            raise AssertionError("unsupported ARM node")
        function, arguments = node[1:]
        get = lambda index: self.node(arguments[index], bindings)
        if function == "if":
            return get(1) if get(0) else get(2)
        if function == "and":
            return all([self.node(item, bindings) for item in arguments])
        if function == "or":
            return any([self.node(item, bindings) for item in arguments])
        if function == "coalesce":
            for item in arguments:
                result = self.node(item, bindings)
                if result is not None:
                    return result
            return None
        if function == "parameters":
            return self.parameters[get(0)]
        if function == "variables":
            name = get(0)
            if name not in self.variables:
                self.variables[name] = self.evaluate(self.template["variables"][name])
            return self.variables[name]
        if function == "lambda":
            return (get(0), arguments[1])
        if function == "lambdavariables":
            return bindings[get(0)]
        if function == "filter":
            items, (name, body) = get(0), get(1)
            return [item for item in items if self.node(body, {**bindings, name: item})]
        if function == "environment":
            return {"name": self.cloud}
        if function == "deployment":
            return {"name": "synthetic-offline-deployment"}
        if function == "reference":
            child = self.children[get(0)]
            return {"outputs": {
                name: {"value": child.evaluate(output["value"])}
                for name, output in child.template.get("outputs", {}).items()
            }}
        functions = {
            "equals": lambda a, b: type(a) is type(b) and a == b,
            "not": lambda a: not a,
            "empty": lambda a: a is None or len(a) == 0,
            "length": len,
            "contains": lambda a, b: b in a,
            "tolower": str.lower,
            "startswith": str.startswith,
            "endswith": str.endswith,
            "substring": lambda text, start, count: text[start:start + count],
            "take": lambda text, count: text[:count],
            "split": str.split,
            "range": lambda start, count: list(range(start, start + count)),
            "greaterorequals": lambda a, b: a >= b,
            "lessorequals": lambda a, b: a <= b,
            "greater": lambda a, b: a > b,
            "less": lambda a, b: a < b,
            "format": lambda text, *items: text.format(*items),
            "concat": lambda *items: "".join(items),
            "createarray": lambda *items: list(items),
            "createobject": lambda *items: dict(zip(items[::2], items[1::2])),
            "resourceid": self.resource_id,
            # Opaque, stable identity for dependency matching, not Azure's hash.
            "uniquestring": lambda *items: "symbolic-unique(" + ",".join(items) + ")",
            "null": lambda: None,
            "true": lambda: True,
            "false": lambda: False,
        }
        if function not in functions:
            raise AssertionError("unsupported ARM function: " + function)
        return functions[function](*(self.node(item, bindings) for item in arguments))


def example(role):
    path = ROOT / "infra/parameters" / ("authority." + role + ".example.json")
    return {name: item["value"] for name, item in json.loads(path.read_text())["parameters"].items()}


def nested_templates(template):
    yield template
    for resource in resource_values(template):
        if resource["type"] == DEPLOYMENT:
            yield from nested_templates(resource["properties"]["template"])


def resource_values(template):
    emitted = template.get("resources", [])
    return emitted.values() if isinstance(emitted, dict) else emitted


class AuthorityBicepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = sorted(AUTHORITY.rglob("*.bicep"))
        expected = {
            "head.bicep", "ledger.bicep", "witness.bicep",
            "modules/head.bicep", "modules/ledger.bicep",
            "modules/witness.bicep", "modules/require-valid.bicep",
        }
        if {path.relative_to(AUTHORITY).as_posix() for path in paths} != expected:
            raise AssertionError("unexpected authority template inventory")
        cls.templates = {}
        for path in [*paths, ROOT / "infra/bicep/main.bicep"]:
            result = subprocess.run(
                ["az", "bicep", "build", "--file", str(path), "--stdout"],
                cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
            )
            if result.returncode:
                codes = sorted(set(re.findall(r"\bBCP\d+\b", result.stderr)))
                raise AssertionError(
                    f"offline compile failed: {path.relative_to(ROOT)} "
                    f"exit={result.returncode} codes={','.join(codes)}"
                )
            if path.is_relative_to(AUTHORITY):
                cls.templates[path.relative_to(AUTHORITY).as_posix()] = json.loads(result.stdout)

    def model(self, role, parameters=None, direct=False, cloud="AzureUSGovernment"):
        path = ("modules/" if direct else "") + role + ".bicep"
        return ArmModel(self.templates[path], parameters if parameters is not None else example(role), cloud)

    def test_compiled_guard_rejects_false_and_resources_wait_for_it(self):
        guard = self.templates["modules/require-valid.bicep"]
        self.assertEqual(set(guard["parameters"]), GUARDS)
        for name, schema in guard["parameters"].items():
            with self.subTest(guard=name):
                self.assertEqual(schema["allowedValues"], [True])
                self.assertNotIn("defaultValue", schema)
                with self.assertRaises(RejectedInput):
                    ArmModel(guard, {key: key != name for key in GUARDS})
        for role in ("witness", "ledger", "head"):
            model = self.model(role, direct=True)
            identities = model.resources()
            guards = {
                key for key, item in identities.items()
                if item["type"] == DEPLOYMENT
                and set(item["properties"]["template"].get("parameters", {})) == GUARDS
            }
            self.assertEqual(len(guards), 1)

            def waits_for_guard(identity, seen):
                if identity in guards:
                    return True
                self.assertNotIn(identity, seen, "dependency cycle")
                dependencies = identities[identity].get("dependsOn", [])
                return any(
                    waits_for_guard(model.evaluate(dependency), seen | {identity})
                    for dependency in dependencies
                )

            for identity, resource in identities.items():
                if resource["type"] != DEPLOYMENT:
                    with self.subTest(role=role, resource=resource["type"]):
                        self.assertTrue(waits_for_guard(identity, set()))

    def test_valid_examples_and_reciprocal_distinct_accounts(self):
        ledger, head = example("ledger"), example("head")
        self.assertEqual(ledger["peerHeadAccountName"], head["accountName"])
        self.assertEqual(head["peerLedgerAccountName"], ledger["accountName"])
        self.assertNotEqual(ledger["accountName"], head["accountName"])
        for direct in (False, True):
            for role in ("witness", "ledger", "head"):
                with self.subTest(role=role, direct=direct):
                    self.model(role, direct=direct)
            self.model("witness", example("witness-key-reference"), direct=direct)

    def test_parameter_constraints_reject_names_regions_skus_and_same_peer(self):
        cases = {
            "ledger": [
                {"accountName": "UPPERCASE"}, {"accountName": "ab"},
                {"accountName": "a" * 25}, {"containerName": "-ledger"},
                {"containerName": "ledger--bad"}, {"containerName": "ledger_1"},
                {"containerName": "x" * 64}, {"peerHeadAccountName": "bad-peer"},
                {"peerHeadAccountName": example("ledger")["accountName"]},
                {"storageSkuName": "Standard_GRS"},
            ],
            "head": [
                {"peerLedgerAccountName": example("head")["accountName"]},
                {"accountName": "head-name"}, {"containerName": "head-"},
                {"storageSkuName": "Standard_RAGRS"},
            ],
            "witness": [
                {"appName": "-witness"}, {"appName": "bad.name"},
                {"planName": "plan-"}, {"appName": "a" * 61},
                {"planSkuName": "F1"}, {"planSkuTier": "Free"},
                {"planSkuName": "B1", "planSkuTier": "Standard"},
            ],
        }
        for role, changes in cases.items():
            for direct in (False, True):
                for index, change in enumerate([*changes, {"location": "eastus"}]):
                    with self.subTest(role=role, direct=direct, case=index):
                        with self.assertRaises(RejectedInput):
                            self.model(role, {**example(role), **change}, direct=direct)
                for missing in ("location", "accountName" if role != "witness" else "planSkuName"):
                    parameters = example(role)
                    del parameters[missing]
                    with self.subTest(role=role, direct=direct, missing=missing):
                        with self.assertRaises(RejectedInput):
                            self.model(role, parameters, direct=direct)
                with self.subTest(role=role, direct=direct, cloud="commercial"):
                    with self.assertRaises(RejectedInput):
                        self.model(role, direct=direct, cloud="AzureCloud")

    def test_optional_key_is_all_or_none_exact_government_public_reference(self):
        valid = example("witness-key-reference")
        selected = valid["keySelection"]
        uri = selected["keyVersionUri"]
        mutations = [
            {"keyVersionUri": uri.replace(".usgovcloudapi.net", ".azure.net")},
            {"keyVersionUri": uri.rsplit("/", 1)[0]},
            {"keyVersionUri": uri + "?credential=synthetic"},
            {"keyVersionUri": uri + "#synthetic"},
            {"keyVersionUri": uri.replace("https://", "https://synthetic@")},
            {"keyVersionUri": uri.replace("/keys/", ":443/keys/")},
            {"keyVersionUri": uri.replace("/keys/", "/secrets/")},
            {"keyVersionUri": uri.replace("/keys/", ".evil/keys/")},
            {"keyVersionUri": uri.rsplit("/", 1)[0] + "/" + "g" * 32},
            {"vaultResourceId": selected["vaultResourceId"] + "/"},
            {"vaultResourceId": selected["vaultResourceId"].rsplit("/", 1)[0] + "/different-vault"},
            {"publicVerificationSha256": "g" * 64},
            {"publicVerificationSha256": "a" * 63},
            {"publicVerificationReference": ""},
            {"publicVerificationReference": "https://synthetic:password@example.invalid/key"},
            {"publicVerificationReference": "urn:synthetic?credential=not-real"},
            {"unexpected": "synthetic"},
        ]
        for direct in (False, True):
            absent = example("witness")
            absent.pop("keySelection", None)
            for parameters in (absent, {**absent, "keySelection": None}, valid):
                self.model("witness", parameters, direct=direct)
            malformed = [{**selected, **change} for change in mutations]
            malformed.extend(
                {name: value for name, value in selected.items() if name != missing}
                for missing in selected
            )
            malformed.extend([{}, "synthetic", []])
            for index, selection in enumerate(malformed):
                with self.subTest(direct=direct, case=index):
                    with self.assertRaises(RejectedInput):
                        self.model("witness", {**valid, "keySelection": selection}, direct=direct)

    def test_compiled_graph_has_only_empty_provisioning_resources(self):
        allowed = {
            DEPLOYMENT: None,
            STORAGE: "2023-05-01",
            STORAGE + "/blobServices": "2023-05-01",
            STORAGE + "/blobServices/containers": "2023-05-01",
            WEB + "/serverfarms": "2023-12-01",
            WEB + "/sites": "2023-12-01",
            WEB + "/sites/basicPublishingCredentialsPolicies": "2023-12-01",
        }
        forbidden_properties = {
            "identity", "appSettings", "connectionStrings", "linuxFxVersion",
            "windowsFxVersion", "appCommandLine", "startupCommand",
            "virtualNetworkSubnetId", "keyVaultReferenceIdentity",
            "immutabilityPolicy", "immutabilityPeriodSinceCreationInDays",
            "legalHold", "legalHolds", "allowProtectedAppendWrites",
            "allowProtectedAppendWritesAll", "deleteRetentionPolicy",
            "containerDeleteRetentionPolicy", "restorePolicy",
            "objectReplicationPolicy", "managementPolicy", "geoReplicationStats",
        }

        def inspect(value):
            if isinstance(value, dict):
                self.assertFalse(forbidden_properties & value.keys())
                for item in value.values():
                    inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)
            elif isinstance(value, str) and value.startswith("["):
                self.assertNotRegex(
                    value.lower(),
                    r"\b(?:list[a-z]*|getsecret|deployment[s]?cript)\s*\(",
                )

        for path, template in self.templates.items():
            with self.subTest(path=path):
                inspect(template)
                for nested in nested_templates(template):
                    for resource in resource_values(nested):
                        self.assertIn(resource["type"], allowed)
                        self.assertNotIn("condition", resource)
                        self.assertNotIn("copy", resource)
                        if resource["type"] != DEPLOYMENT:
                            self.assertEqual(resource["apiVersion"], allowed[resource["type"]])
                            self.assertNotIn("resources", resource)
                if path.startswith("modules/") and path != "modules/require-valid.bicep":
                    types = [item["type"] for item in resource_values(template)]
                    expected = (
                        [DEPLOYMENT, WEB + "/serverfarms", WEB + "/sites",
                         WEB + "/sites/basicPublishingCredentialsPolicies",
                         WEB + "/sites/basicPublishingCredentialsPolicies"]
                        if path.endswith("witness.bicep") else
                        [DEPLOYMENT, STORAGE, STORAGE + "/blobServices",
                         STORAGE + "/blobServices/containers"]
                    )
                    self.assertCountEqual(types, expected)

    def test_witness_is_disabled_offline_without_runtime_or_stopped_claim(self):
        model = self.model("witness", direct=True)
        resources = list(resource_values(model.template))
        app = next(item for item in resources if item["type"] == WEB + "/sites")
        plan = next(item for item in resources if item["type"] == WEB + "/serverfarms")
        self.assertEqual(plan["kind"], "linux")
        self.assertEqual(model.evaluate(plan["sku"]), {"name": "S1", "tier": "Standard", "capacity": 1})
        self.assertEqual(plan["properties"], {"reserved": True})
        properties = model.evaluate(app["properties"])
        self.assertEqual(set(properties), {
            "enabled", "serverFarmId", "httpsOnly", "publicNetworkAccess",
            "clientAffinityEnabled", "siteConfig",
        })
        self.assertIs(properties["enabled"], False)
        self.assertIs(properties["httpsOnly"], True)
        self.assertIs(properties["clientAffinityEnabled"], False)
        self.assertEqual(properties["publicNetworkAccess"], "Disabled")
        self.assertEqual(properties["siteConfig"], {
            "alwaysOn": False, "ftpsState": "Disabled", "minTlsVersion": "1.2",
            "scmMinTlsVersion": "1.2", "ipSecurityRestrictionsDefaultAction": "Deny",
            "scmIpSecurityRestrictionsDefaultAction": "Deny",
            "scmIpSecurityRestrictionsUseMain": False, "ipSecurityRestrictions": [],
            "scmIpSecurityRestrictions": [],
            "cors": {"allowedOrigins": [], "supportCredentials": False},
        })
        policies = [item for item in resources if item["type"].endswith("/basicPublishingCredentialsPolicies")]
        self.assertEqual({model.evaluate(item["name"]).rsplit("/", 1)[-1] for item in policies}, {"ftp", "scm"})
        for policy in policies:
            self.assertEqual(policy["properties"], {"allow": False})

    def test_storage_is_deny_network_and_ledger_capability_is_not_retention(self):
        for role in ("ledger", "head"):
            with self.subTest(role=role):
                model = self.model(role, direct=True)
                resources = {item["type"]: item for item in resource_values(model.template)}
                account = resources[STORAGE]
                self.assertEqual(account["kind"], "StorageV2")
                properties = account["properties"]
                self.assertEqual(set(properties), {
                    "supportsHttpsTrafficOnly", "minimumTlsVersion", "allowSharedKeyAccess",
                    "allowBlobPublicAccess", "defaultToOAuthAuthentication", "publicNetworkAccess",
                    "networkAcls", "isHnsEnabled", "isNfsV3Enabled", "isSftpEnabled",
                    "allowCrossTenantReplication", "encryption",
                })
                for name in ("allowSharedKeyAccess", "allowBlobPublicAccess", "isHnsEnabled",
                             "isNfsV3Enabled", "isSftpEnabled", "allowCrossTenantReplication"):
                    self.assertIs(properties[name], False)
                self.assertIs(properties["supportsHttpsTrafficOnly"], True)
                self.assertIs(properties["defaultToOAuthAuthentication"], True)
                self.assertEqual(properties["minimumTlsVersion"], "TLS1_2")
                self.assertEqual(properties["publicNetworkAccess"], "Disabled")
                self.assertEqual(properties["networkAcls"], {
                    "defaultAction": "Deny", "bypass": "None", "ipRules": [],
                    "virtualNetworkRules": [], "resourceAccessRules": [],
                })
                self.assertEqual(properties["encryption"], {
                    "keySource": "Microsoft.Storage",
                    "services": {
                        "blob": {"enabled": True, "keyType": "Account"},
                        "file": {"enabled": True, "keyType": "Account"},
                    },
                })
                self.assertEqual(resources[STORAGE + "/blobServices"]["properties"], {
                    "isVersioningEnabled": role == "ledger", "cors": {"corsRules": []},
                })
                container = {"publicAccess": "None"}
                if role == "ledger":
                    container["immutableStorageWithVersioning"] = {"enabled": True}
                self.assertEqual(
                    resources[STORAGE + "/blobServices/containers"]["properties"], container,
                )

    def test_outputs_are_structural_public_references_and_explicit_blockers(self):
        common = {"provisioningStatus", "blockedPrerequisites"}
        storage = {"accountId", "containerId", "primaryBlobEndpointReference"}
        witness = {
            "appId", "planId", "primarySiteEndpointReference",
            "selectedKeyReference", "keySelectionStatus",
        }
        for direct in (False, True):
            for role in ("witness", "ledger", "head"):
                for parameters in ([example(role), example("witness-key-reference")]
                                   if role == "witness" else [example(role)]):
                    with self.subTest(role=role, direct=direct, key=bool(parameters.get("keySelection"))):
                        model = self.model(role, parameters, direct=direct)
                        outputs = model.template["outputs"]
                        self.assertEqual(set(outputs), common | (witness if role == "witness" else storage))
                        values = {name: model.evaluate(item["value"]) for name, item in outputs.items()}
                        self.assertEqual(values["provisioningStatus"], "PROVISIONING_ONLY_NOT_QUALIFIED")
                        blockers = values["blockedPrerequisites"]
                        self.assertTrue(blockers)
                        self.assertTrue(all(re.fullmatch(r"[A-Z][A-Z0-9_]+", item) for item in blockers))
                        self.assertTrue(any("NETWORK" in item for item in blockers))
                        self.assertTrue(any("AF3" in item for item in blockers))
                        if role == "witness":
                            selected = parameters.get("keySelection")
                            self.assertEqual(values["selectedKeyReference"], selected or {})
                            self.assertEqual(
                                values["keySelectionStatus"],
                                "BLOCKED_KEY_SELECTION_UNQUALIFIED" if selected else "BLOCKED_KEY_SELECTION_MISSING",
                            )
                            self.assertEqual(
                                values["primarySiteEndpointReference"],
                                "https://" + parameters["appName"].lower() + ".azurewebsites.us",
                            )
                        else:
                            self.assertEqual(
                                values["primaryBlobEndpointReference"],
                                "https://" + parameters["accountName"] + ".blob.core.usgovcloudapi.net/",
                            )
                        for name in set(values) & {"accountId", "containerId", "appId", "planId"}:
                            self.assertTrue(values[name].startswith("/symbolic/"))
                        self.assertNotRegex(
                            json.dumps(values).lower(),
                            r"accountkey=|sharedaccesssignature=|[?&]sig=|bearer |-----begin",
                        )

    def test_hosted_artifacts_remain_at_independently_recorded_baseline(self):
        expected = {
            "infra/bicep/main.bicep": "7f74df3246d5ddb6b4eedc523fd62d99d3d9c0d2",
            "infra/parameters/customer.example.json": "916a62978af86d6667d7a4f82f2c24d50e6ed6c3",
        }
        for path, digest in expected.items():
            with self.subTest(path=path):
                content = (ROOT / path).read_bytes()
                blob = b"blob " + str(len(content)).encode("ascii") + b"\0" + content
                self.assertEqual(hashlib.sha1(blob).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
