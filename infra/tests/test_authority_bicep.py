"""Offline compiled-ARM checks, not Azure deployment or Government qualification.

The small expression model deliberately rejects unsupported syntax/functions.
It models only the emitted parameter/guard expressions; it is not an ARM
validator. Resource IDs use explicit synthetic scopes and unique names are opaque
graph identities, not observed Azure resources. Compilation uses stdout only.
Legacy equals modeling is case-sensitive, unlike ARM string equality; it is
not proof of case-sensitive VM rejection. ImageArmModel separately models ARM
string equality and derives subscription context from its actual scope.
"""

import base64
import binascii
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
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


SCOPE = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/synthetic-witness"
SUBSCRIPTION = SCOPE.split("/resourceGroups/")[0]
IMAGE_PATHS = {
    "witness-image.bicep", "modules/witness-image.bicep",
    "modules/witness-image-subscription-require-valid.bicep",
    "modules/witness-image-require-valid.bicep",
}
IMAGE_GUARDS = {
    "governmentCloud", "scopeValid", "namesValid", "sourceImageValid", "identifierValid",
}


def image_parameters(direct=False):
    values = {
        "deploymentScopeRef": SCOPE if direct else SUBSCRIPTION,
        "location": "usgovvirginia",
        "stagingDiskName": "Synthetic-os_",
        "galleryName": "Synthetic.Gallery",
        "imageDefinitionName": "Synthetic-Linux",
        "sourceImageVersion": "24.04.202612110",
        "galleryIdentifier": {
            "publisher": "Synthetic.Publisher", "offer": "synthetic-offer", "sku": "demo_1",
        },
    }
    if not direct:
        values["resourceGroupName"] = SCOPE.rsplit("/", 1)[-1]
    return values


def ssh_field(value):
    return struct.pack(">I", len(value)) + value


def synthetic_key(bits=3072, fill=0xA5):
    """Public wire bytes only: not generated primes, a keypair or a usable key."""
    modulus = b"\0" + bytes([0x80 | (fill & 0x7F)]) + bytes([fill]) * (bits // 8 - 1)
    wire = b"".join(map(ssh_field, (b"ssh-rsa", b"\x01\0\x01", modulus)))
    return "ssh-rsa " + base64.b64encode(wire).decode("ascii")


def decoded_key_bits(value):
    """Independent RFC 4253 decoder; never imports or mirrors the Bicep guard."""
    if not isinstance(value, str) or not value.isascii() or len(value) > 1024:
        raise RejectedInput("ssh-text")
    if re.fullmatch(r"ssh-rsa [A-Za-z0-9+/]+={0,2}", value, flags=re.ASCII) is None:
        raise RejectedInput("ssh-text")
    token = value[8:]
    try:
        wire = base64.b64decode(token, validate=True)
    except (ValueError, binascii.Error):
        raise RejectedInput("ssh-base64") from None
    if base64.b64encode(wire).decode("ascii") != token:
        raise RejectedInput("ssh-canonical")
    offset, fields = 0, []
    for _ in range(3):
        if offset + 4 > len(wire):
            raise RejectedInput("ssh-length")
        length = struct.unpack_from(">I", wire, offset)[0]
        offset += 4
        if length > len(wire) - offset:
            raise RejectedInput("ssh-length")
        fields.append(wire[offset:offset + length])
        offset += length
    if offset != len(wire) or fields[0] != b"ssh-rsa":
        raise RejectedInput("ssh-fields")
    integers = []
    for field in fields[1:]:
        if not field or field[0] & 0x80:
            raise RejectedInput("ssh-positive")
        if field[0] == 0 and (len(field) == 1 or not field[1] & 0x80):
            raise RejectedInput("ssh-minimal")
        integers.append(int.from_bytes(field, "big"))
    if integers[0] != 65537 or integers[1].bit_length() not in (3072, 4096):
        raise RejectedInput("ssh-size-exponent")
    return integers[1].bit_length()


def malformed_keys(bits):
    valid = synthetic_key(bits)
    wire = base64.b64decode(valid[8:])
    modulus = wire[22:]

    def encoded(fields, extra=b""):
        return "ssh-rsa " + base64.b64encode(b"".join(map(ssh_field, fields)) + extra).decode("ascii")

    fields = [b"ssh-rsa", b"\x01\0\x01", modulus]
    cases = {
        "algorithm": encoded([b"ssh-dss", *fields[1:]]),
        "exponent": encoded([fields[0], b"\x03", modulus]),
        "exponent-empty": encoded([fields[0], b"", modulus]),
        "exponent-zero": encoded([fields[0], b"\0", modulus]),
        "exponent-negative": encoded([fields[0], b"\x80", modulus]),
        "exponent-nonminimal": encoded([fields[0], b"\0\x01\0\x01", modulus]),
        "modulus-zero": encoded([*fields[:2], b"\0"]),
        "modulus-empty": encoded([*fields[:2], b""]),
        "modulus-negative": encoded([*fields[:2], modulus[1:]]),
        "modulus-nonminimal": encoded([*fields[:2], b"\0" + modulus]),
        "modulus-short-high-bit": encoded([*fields[:2], b"\x7f" + modulus[2:]]),
        "modulus-extra-byte": encoded([*fields[:2], modulus + b"\x01"]),
        "modulus-2048": synthetic_key(2048),
        "trailing": encoded(fields, b"\0"),
        "truncated": "ssh-rsa " + base64.b64encode(wire[:-1]).decode("ascii"),
        "length-overflow": "ssh-rsa " + base64.b64encode(b"\xff" * 4 + wire[4:]).decode("ascii"),
        "length-underflow": "ssh-rsa " + base64.b64encode(struct.pack(">I", 6) + wire[4:]).decode("ascii"),
        "length-modulus": "ssh-rsa " + base64.b64encode(wire[:18] + struct.pack(">I", len(modulus) - 1) + modulus).decode("ascii"),
        "missing-padding": valid.rstrip("="),
        "extra-padding": valid + "=",
        "alphabet": valid[:45] + "_" + valid[46:],
        "comment": valid + " synthetic",
        "options": 'no-pty ' + valid,
        "newline": valid + "\n",
        "tab": valid.replace(" ", "\t", 1),
        "two-spaces": valid.replace(" ", "  ", 1),
        "multiple": valid + "\n" + valid,
        "non-ascii": valid + "\u00a0",
        "certificate": valid.replace("ssh-rsa ", "ssh-rsa-cert-v01@openssh.com ", 1),
        "oversized": "ssh-rsa " + "A" * 1024,
        "empty": "",
        "marker-case": valid.replace("ssh-rsa ", "SSH-RSA ", 1),
    }
    # Alter only unused pad bits: permissive decoders return identical bytes.
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    index = len(valid.rstrip("=")) - 1
    cases["pad-bits"] = valid[:index] + alphabet[alphabet.index(valid[index]) | 1] + valid[index + 1:]
    for index, character in enumerate(valid[8:38], 8):
        if character.isalpha():
            cases["fixed-header-case-" + str(index)] = valid[:index] + character.swapcase() + valid[index + 1:]
    return cases


def witness_parameters(network="Dedicated", state="NewBlank", address="Dynamic", bits=3072):
    profile = {
        "diskSizeGB": 64, "storageAccountType": "StandardSSD_LRS",
        "caching": "None", "deleteOption": "Detach",
    }
    values = {
        "deploymentScopeRef": SCOPE,
        "location": "usgovvirginia",
        "vmName": "synthetic-witness", "nicName": "synthetic-nic",
        "nsgName": "synthetic-nsg", "osDiskName": "synthetic-os",
        "linuxImageVersionRef": SCOPE + "/providers/Microsoft.Compute/galleries/synthetic/images/linux/versions/1.2.3",
        "imageOsState": "Generalized", "vmSize": "Standard_D2s_v5",
        "osDiskProfile": dict(profile),
        "adminUsername": "synthetic_ops", "computerName": "synthetic-guest",
        "adminSshPublicKey": synthetic_key(bits),
        "networkMode": network, "privateAddressMode": address,
        "stateAttachmentMode": state, "stateDiskProfile": dict(profile), "stateLun": 0,
    }
    for name in (
        "custodyReviewRef", "nativeProfileReviewRef", "administrationReviewRef",
        "denialPolicyReviewRef", "managementPathReviewRef", "egressDependencyReviewRef",
        "protectedMountHandoffRef", "dnsTlsApprovalRef", "externalDependencyReviewRef",
    ):
        values[name] = "urn:synthetic-review:" + name
    if network == "Dedicated":
        values.update(networkName="synthetic-vnet", subnetName="synthetic-subnet",
                      addressSpace="10.37.0.0/16", subnetPrefix="10.37.2.0/24")
    else:
        values["networkRef"] = SCOPE + "/providers/Microsoft.Network/virtualNetworks/synthetic-vnet"
        values["subnetRef"] = values["networkRef"] + "/subnets/synthetic-subnet"
    if state == "NewBlank":
        values["stateDiskName"] = "synthetic-state"
    else:
        values["stateDiskRef"] = SCOPE + "/providers/Microsoft.Compute/disks/synthetic-state"
    if address == "Static":
        values["privateAddress"] = "10.37.2.10"
        values["subnetPrefix"] = "10.37.2.0/24"
    return values


TOKEN = re.compile(r"\s*('(?:[^']|'')*'|-?\d+|[A-Za-z_][A-Za-z_0-9]*|[(),.\[\]])")


@lru_cache(maxsize=4096)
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
            while cursor < len(tokens) and tokens[cursor] == ".":
                consume(".")
                token += "." + consume()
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

    def __init__(self, template, parameters, cloud="AzureUSGovernment", scope=SCOPE):
        self.template = template
        self.cloud = cloud
        self.scope = scope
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
                child = type(self)(
                    properties["template"],
                    {key: self.evaluate(item["value"])
                     for key, item in properties.get("parameters", {}).items()},
                    cloud,
                    self.child_scope(resource),
                )
                self.children[identity] = child

    def child_scope(self, resource):
        return (
            SUBSCRIPTION + "/resourceGroups/" + self.evaluate(resource["resourceGroup"])
            if "resourceGroup" in resource else self.scope
        )

    def resources(self):
        emitted = self.template.get("resources", [])
        if isinstance(emitted, dict):
            return {key: item for key, item in emitted.items()
                    if self.evaluate(item.get("condition", True))}
        return {
            self.resource_id(item["type"], self.evaluate(item["name"])): item
            for item in emitted
            if self.evaluate(item.get("condition", True))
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
        if type(value) is int:
            if value < schema.get("minValue", float("-inf")) or value > schema.get("maxValue", float("inf")):
                raise RejectedInput("parameter-range")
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
            "maxLength", "minValue", "maxValue", "properties", "required",
            "additionalProperties", "metadata",
        }
        if schema.keys() - supported:
            raise AssertionError("unsupported parameter constraint")

    def resource_id(self, resource_type, *names):
        parts = resource_type.split("/")
        names = tuple(segment for name in names for segment in name.split("/"))
        if len(parts) != len(names) + 1:
            raise AssertionError("unsupported ARM resourceId overload")
        suffix = "/".join(part for pair in zip(parts[1:], names) for part in pair)
        return self.scope + "/providers/" + parts[0] + "/" + suffix

    @staticmethod
    def subscription_resource_id(resource_type, name):
        if resource_type != "Microsoft.Resources/resourceGroups":
            raise AssertionError("unsupported subscriptionResourceId resource type")
        return SUBSCRIPTION + "/resourceGroups/" + name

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
            return bindings.get("__parameters__", self.parameters)[get(0)]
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
        if "." in function:
            namespace, member = function.split(".", 1)
            for group in self.template.get("functions", []):
                if group["namespace"].lower() == namespace:
                    declarations = {name.lower(): item for name, item in group["members"].items()}
                    definition = declarations[member]
                    names = [item["name"] for item in definition["parameters"]]
                    if len(names) != len(arguments):
                        raise AssertionError("ARM UDF argument count")
                    values = [self.node(item, bindings) for item in arguments]
                    return self.evaluate(definition["output"]["value"], {"__parameters__": dict(zip(names, values))})
            raise AssertionError("unknown ARM UDF")
        if function == "environment":
            return {"name": self.cloud}
        if function == "resourcegroup":
            return {"id": self.scope, "name": self.scope.rsplit("/", 1)[-1],
                    "location": "synthetic-government-region"}
        if function == "subscription":
            return {"id": SUBSCRIPTION, "subscriptionId": SUBSCRIPTION.split("/")[2]}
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
            "startswith": lambda a, b: a.lower().startswith(b.lower()),
            "endswith": lambda a, b: a.lower().endswith(b.lower()),
            "substring": self.substring,
            "take": lambda text, count: text[:max(0, count)],
            "split": str.split,
            "range": lambda start, count: list(range(start, start + count)),
            "greaterorequals": lambda a, b: a >= b,
            "lessorequals": lambda a, b: a <= b,
            "greater": lambda a, b: a > b,
            "less": lambda a, b: a < b,
            "add": lambda a, b: a + b,
            "sub": lambda a, b: a - b,
            "mul": lambda a, b: a * b,
            "div": lambda a, b: int(a / b),
            "mod": lambda a, b: a % b,
            "int": int,
            "json": json.loads,
            "string": lambda a: str(a).lower() if isinstance(a, bool) else str(a),
            "replace": str.replace,
            "indexof": lambda a, b: a.lower().find(b.lower()),
            "last": lambda a: a[-1:] if isinstance(a, str) else a[-1],
            "first": lambda a: a[:1] if isinstance(a, str) else a[0],
            "skip": lambda a, count: a[max(0, count):],
            "join": lambda items, delimiter: delimiter.join(items),
            "union": lambda *items: {key: value for item in items for key, value in item.items()},
            "format": lambda text, *items: text.format(*items),
            "concat": lambda *items: "".join(items),
            "createarray": lambda *items: list(items),
            "createobject": lambda *items: dict(zip(items[::2], items[1::2])),
            "resourceid": self.resource_id,
            "subscriptionresourceid": self.subscription_resource_id,
            # Opaque, stable identity for dependency matching, not Azure's hash.
            "uniquestring": lambda *items: "symbolic-unique(" + ",".join(items) + ")",
            "null": lambda: None,
            "true": lambda: True,
            "false": lambda: False,
        }
        if function not in functions:
            raise AssertionError("unsupported ARM function: " + function)
        return functions[function](*(self.node(item, bindings) for item in arguments))

    @staticmethod
    def substring(text, start, count=None):
        if start < 0 or start > len(text) or (count is not None and (count < 0 or start + count > len(text))):
            raise RejectedInput("arm-substring-range")
        return text[start:] if count is None else text[start:start + count]


class ImageArmModel(ArmModel):
    """Image-only ARM semantics, without changing historical VM evaluation."""

    def __init__(self, template, parameters, cloud="AzureUSGovernment", scope=SCOPE):
        if re.fullmatch(
            r"/subscriptions/[0-9a-fA-F-]{36}(?:/resourceGroups/[^/]+)?", scope,
        ) is None:
            raise AssertionError("unsupported image evaluation scope")
        self.subscription_scope = scope.split("/resourceGroups/", 1)[0]
        super().__init__(template, parameters, cloud, scope)

    def child_scope(self, resource):
        return (
            self.subscription_scope + "/resourceGroups/" + self.evaluate(resource["resourceGroup"])
            if "resourceGroup" in resource else self.scope
        )

    def subscription_resource_id(self, resource_type, name):
        if resource_type != "Microsoft.Resources/resourceGroups":
            raise AssertionError("unsupported subscriptionResourceId resource type")
        return self.subscription_scope + "/resourceGroups/" + name

    def node(self, node, bindings):
        if node[0] == "call":
            function, arguments = node[1:]
            if function == "subscription":
                return {
                    "id": self.subscription_scope,
                    "subscriptionId": self.subscription_scope.split("/")[2],
                }
            if function == "equals":
                left, right = (self.node(argument, bindings) for argument in arguments)
                return type(left) is type(right) and (
                    left.lower() == right.lower() if isinstance(left, str) else left == right
                )
        return super().node(node, bindings)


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
        required = {
            "head.bicep", "ledger.bicep", "witness.bicep",
            "modules/head.bicep", "modules/ledger.bicep",
            "modules/witness.bicep", "modules/require-valid.bicep",
            "modules/witness-require-valid.bicep",
        } | IMAGE_PATHS
        optional = {
            "modules/witness-network.bicep", "modules/witness-storage.bicep",
        }
        actual = {path.relative_to(AUTHORITY).as_posix() for path in paths}
        if not required <= actual or actual - required - optional:
            raise AssertionError("unexpected authority template inventory")
        compiler = shutil.which("bicep")
        if compiler is None:
            candidate = Path.home() / ".azure/bin/bicep"
            compiler = str(candidate) if candidate.is_file() and os.access(candidate, os.X_OK) else None
        if compiler is None:
            raise AssertionError("OFFLINE_BICEP_EXECUTABLE_MISSING")
        cls.templates = {}
        for path in [*paths, ROOT / "infra/bicep/main.bicep"]:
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
        for role in ("ledger", "head"):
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
            for role in ("ledger", "head"):
                with self.subTest(role=role, direct=direct):
                    self.model(role, direct=direct)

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
            if path in IMAGE_PATHS:
                continue  # The separate image graph has its own exact allowlist.
            if "witness" in path:
                continue  # The replacement VM graph is asserted separately below.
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

    def test_vm_surface_is_finite_required_and_has_no_bypass_parameters(self):
        finite = {
            "deploymentScopeRef", "custodyReviewRef", "location", "vmName", "nicName",
            "nsgName", "osDiskName", "linuxImageVersionRef", "imageOsState",
            "nativeProfileReviewRef", "vmSize", "osDiskProfile", "adminUsername",
            "adminSshPublicKey", "computerName", "administrationReviewRef", "networkMode",
            "networkRef", "subnetRef", "networkName", "subnetName", "addressSpace",
            "subnetPrefix", "privateAddressMode", "privateAddress", "denialPolicyReviewRef",
            "managementPathReviewRef", "egressDependencyReviewRef", "stateAttachmentMode",
            "stateDiskRef", "stateDiskName", "stateDiskProfile", "stateLun",
            "protectedMountHandoffRef", "dnsTlsApprovalRef", "externalDependencyReviewRef",
        }
        optional = {
            "networkRef", "subnetRef", "networkName", "subnetName", "addressSpace",
            "subnetPrefix", "privateAddress", "stateDiskRef", "stateDiskName",
        }
        for direct in (False, True):
            template = self.templates[("modules/" if direct else "") + "witness.bicep"]
            self.assertEqual(set(template["parameters"]), finite)
            for name in finite - optional:
                with self.subTest(direct=direct, field=name):
                    self.assertNotIn("defaultValue", template["parameters"][name])
                    self.assertFalse(template["parameters"][name].get("nullable", False))
                    values = witness_parameters()
                    del values[name]
                    with self.assertRaises(RejectedInput):
                        self.model("witness", values, direct=direct)
            for name in ("osProfile", "adminPassword", "customData", "validated",
                         "keySelection", "identity", "publicKeys", "imageReference"):
                with self.subTest(direct=direct, forbidden=name):
                    with self.assertRaises(RejectedInput):
                        self.model("witness", {**witness_parameters(), name: {}}, direct=direct)
            with self.assertRaises(RejectedInput):
                self.model("witness", witness_parameters(), direct=direct, cloud="AzureCloud")

    def test_vm_guard_matches_independent_decoded_public_wire_cases(self):
        for bits in (3072, 4096):
            for fill in (0x80, 0xA5, 0xFF):
                key = synthetic_key(bits, fill)
                self.assertEqual(decoded_key_bits(key), bits)
                for direct in (False, True):
                    with self.subTest(bits=bits, pattern=fill, direct=direct):
                        self.model("witness", {**witness_parameters(), "adminSshPublicKey": key}, direct=direct)
            for label, key in malformed_keys(bits).items():
                with self.subTest(bits=bits, case=label):
                    with self.assertRaises(RejectedInput):
                        decoded_key_bits(key)
                for direct in (False, True):
                    with self.subTest(bits=bits, case=label, direct=direct):
                        with self.assertRaises(RejectedInput):
                            self.model("witness", {**witness_parameters(), "adminSshPublicKey": key}, direct=direct)
        # Mutate every length-header byte, not only the textual algorithm prefix.
        original = base64.b64decode(synthetic_key()[8:])
        for offset in (*range(4), *range(11, 15), *range(18, 22)):
            wire = bytearray(original)
            wire[offset] ^= 1
            key = "ssh-rsa " + base64.b64encode(wire).decode("ascii")
            for direct in (False, True):
                with self.subTest(header_byte=offset, direct=direct):
                    with self.assertRaises(RejectedInput):
                        decoded_key_bits(key)
                    with self.assertRaises(RejectedInput):
                        self.model("witness", {**witness_parameters(), "adminSshPublicKey": key}, direct=direct)

    def test_vm_account_hostname_review_reference_and_image_rejections(self):
        reserved = (
            "administrator admin user user1 test user2 test1 user3 admin1 a actuser "
            "adm admin2 aspnet backup console david guest john owner root server sql "
            "support support_388945a0 sys test2 test3 user4 user5"
        ).split()
        cases = {
            "adminUsername": [*reserved, "", "Auser", "_ops", "0ops", "ops-x",
                              "ops ", "ops\n", "a" * 33, "ops\u00e9", "../ops"],
            "computerName": ["", "Guest", "0guest", "-guest", "guest-", "guest.name",
                             "guest_name", "a" * 64, "guest\n", "guest\u00e9"],
            "administrationReviewRef": ["", "-review", " review", "review\n",
                                        "review?x", "review#x", "review\u00e9", "a" * 257],
            "imageOsState": ["Specialized", "generalized", "", None],
            "linuxImageVersionRef": [
                witness_parameters()["linuxImageVersionRef"].replace("1.2.3", "latest"),
                witness_parameters()["linuxImageVersionRef"].rsplit("/", 2)[0],
                witness_parameters()["linuxImageVersionRef"] + "?synthetic",
            ],
        }
        for direct in (False, True):
            for field, values in cases.items():
                for index, value in enumerate(values):
                    with self.subTest(direct=direct, field=field, case=index):
                        with self.assertRaises(RejectedInput):
                            self.model("witness", {**witness_parameters(), field: value}, direct=direct)
            for field, valid in (
                ("adminUsername", ("b", "b" * 32, "b_1")),
                ("computerName", ("b", "b" * 63, "b-1")),
                ("administrationReviewRef", ("A", "A" * 256, "A._:/-09")),
            ):
                for index, value in enumerate(valid):
                    with self.subTest(direct=direct, field=field, boundary=index):
                        self.model("witness", {**witness_parameters(), field: value}, direct=direct)

    def test_vm_modes_scope_disk_and_private_address_mutations(self):
        scope_other = SCOPE.replace("synthetic-witness", "synthetic-other")
        base = witness_parameters()
        changes = [
            {"deploymentScopeRef": scope_other},
            {"deploymentScopeRef": SCOPE + "/"},
            {"deploymentScopeRef": SCOPE.replace("000000000001", "000000000002")},
            {"location": "eastus"}, {"location": "USGovVirginia"},
            {"vmSize": "standard_D2s_v5"}, {"vmName": "-invalid"},
            {"nicName": "invalid/"}, {"nsgName": "invalid?"},
            {"networkMode": "Public"}, {"privateAddressMode": "Automatic"},
            {"stateAttachmentMode": "Clone"}, {"stateLun": -1}, {"stateLun": 64},
            {"stateLun": True}, {"stateDiskName": base["osDiskName"]},
            {"networkRef": SCOPE + "/providers/Microsoft.Network/virtualNetworks/synthetic"},
            {"stateDiskRef": SCOPE + "/providers/Microsoft.Compute/disks/synthetic"},
            {"privateAddress": "10.37.2.10"},
            {"subnetPrefix": "10.38.0.0/24"}, {"subnetPrefix": "10.37.2.4/24"},
            {"addressSpace": "0.0.0.0/0"}, {"addressSpace": "10.37.0.0/33"},
            {"addressSpace": "10.037.0.0/16"}, {"addressSpace": "256.0.0.0/16"},
        ]
        for profile in ("osDiskProfile", "stateDiskProfile"):
            for update in ({"diskSizeGB": 0}, {"storageAccountType": "Unknown"},
                           {"caching": "Unknown"}, {"createOption": "Attach"},
                           {"diffDiskSettings": {"option": "Local"}}, {"unexpected": True}):
                changes.append({profile: {**base[profile], **update}})
        changes.extend([
            {"osDiskProfile": {**base["osDiskProfile"], "diskSizeGB": 4096}},
            {"stateDiskProfile": {**base["stateDiskProfile"], "diskSizeGB": 32768}},
            {"stateDiskProfile": {**base["stateDiskProfile"], "deleteOption": "Delete"}},
        ])
        for name in ("custodyReviewRef", "nativeProfileReviewRef", "denialPolicyReviewRef",
                     "managementPathReviewRef", "egressDependencyReviewRef",
                     "protectedMountHandoffRef", "dnsTlsApprovalRef", "externalDependencyReviewRef"):
            changes.append({name: ""})
        for direct in (False, True):
            for index, change in enumerate(changes):
                with self.subTest(direct=direct, case=index):
                    with self.assertRaises(RejectedInput):
                        self.model("witness", {**base, **change}, direct=direct)
            reference = witness_parameters(network="Reference", state="ExistingReference")
            for index, change in enumerate((
                {"networkName": "synthetic"}, {"subnetName": "synthetic"},
                {"addressSpace": "10.37.0.0/16"}, {"subnetPrefix": "10.37.2.0/24"},
                {"stateDiskName": "synthetic"},
                {"networkRef": reference["networkRef"].replace(SCOPE, scope_other)},
                {"subnetRef": reference["subnetRef"].replace("synthetic-vnet", "other-vnet")},
                {"stateDiskRef": reference["stateDiskRef"].replace(SCOPE, scope_other)},
                {"stateDiskRef": SCOPE + "/providers/Microsoft.Compute/disks/" + base["osDiskName"]},
            )):
                with self.subTest(direct=direct, reference_case=index):
                    with self.assertRaises(RejectedInput):
                        self.model("witness", {**reference, **change}, direct=direct)
            for mode_values, required in (
                (base, ("networkName", "subnetName", "addressSpace", "subnetPrefix", "stateDiskName")),
                (reference, ("networkRef", "subnetRef", "stateDiskRef")),
                (witness_parameters(address="Static"), ("privateAddress",)),
            ):
                for field in required:
                    missing = {name: value for name, value in mode_values.items() if name != field}
                    with self.subTest(direct=direct, missing_mode_selection=field):
                        with self.assertRaises(RejectedInput):
                            self.model("witness", missing, direct=direct)
            for topology in ("Dedicated", "Reference"):
                static = witness_parameters(network=topology, address="Static")
                for index, address in enumerate(("", "8.8.8.8", "10.37.3.10", "10.37.2.0",
                                                 "10.37.2.255", "10.37.2.1", "10.37.2.2",
                                                 "10.37.2.3", "10.37.2.04")):
                    with self.subTest(direct=direct, topology=topology, static_case=index):
                        with self.assertRaises(RejectedInput):
                            self.model("witness", {**static, "privateAddress": address}, direct=direct)
                for index, prefix in enumerate(("", "10.37.2.1/24", "10.037.2.0/24",
                                               "10.37.2.0/30", "10.0.0.0/7",
                                               "172.0.0.0/11", "192.168.0.0/15",
                                               "8.0.0.0/8", "10.37.2.0/33")):
                    with self.subTest(direct=direct, topology=topology, prefix_case=index):
                        with self.assertRaises(RejectedInput):
                            self.model("witness", {**static, "subnetPrefix": prefix}, direct=direct)
                for address in ("10.37.2.4", "10.37.2.254"):
                    self.model("witness", {**static, "privateAddress": address}, direct=direct)
                without_prefix = {name: value for name, value in static.items() if name != "subnetPrefix"}
                with self.assertRaises(RejectedInput):
                    self.model("witness", without_prefix, direct=direct)

    def test_vm_generalized_os_profile_private_denial_and_preserved_state_all_modes(self):
        compute = "Microsoft.Compute/"
        network_type = "Microsoft.Network/"
        for topology in ("Dedicated", "Reference"):
            for state in ("NewBlank", "ExistingReference"):
                for allocation in ("Dynamic", "Static"):
                    for direct in (False, True):
                        with self.subTest(topology=topology, state=state, allocation=allocation, direct=direct):
                            parameters = witness_parameters(topology, state, allocation)
                            model = self.model("witness", parameters, direct=direct)
                            if not direct:
                                children = [child for child in model.children.values()
                                            if any(r["type"] == compute + "virtualMachines"
                                                   for r in child.resources().values())]
                                self.assertEqual(len(children), 1)
                                model = children[0]
                            resources = list(model.resources().values())
                            expected = [DEPLOYMENT, compute + "virtualMachines",
                                        network_type + "networkInterfaces", network_type + "networkSecurityGroups"]
                            if topology == "Dedicated":
                                expected.append(network_type + "virtualNetworks")
                            if state == "NewBlank":
                                expected.append(compute + "disks")
                            self.assertCountEqual([r["type"] for r in resources], expected)
                            by_type = {r["type"]: r for r in resources}
                            for resource in resources:
                                if resource["type"] != DEPLOYMENT:
                                    self.assertEqual(model.evaluate(resource["location"]), parameters["location"])
                            vm = model.evaluate(by_type[compute + "virtualMachines"])
                            props = vm["properties"]
                            self.assertEqual(set(props), {"hardwareProfile", "storageProfile",
                                                          "osProfile", "networkProfile", "diagnosticsProfile"})
                            self.assertEqual(props["diagnosticsProfile"], {"bootDiagnostics": {"enabled": False}})
                            profile = props["osProfile"]
                            self.assertEqual(set(profile), {"adminUsername", "computerName", "linuxConfiguration", "allowExtensionOperations"})
                            self.assertIs(profile["allowExtensionOperations"], False)
                            self.assertTrue(profile["adminUsername"] == parameters["adminUsername"], "VM_ACCOUNT_MAPPING")
                            self.assertTrue(profile["computerName"] == parameters["computerName"], "VM_COMPUTER_MAPPING")
                            linux = profile["linuxConfiguration"]
                            self.assertEqual(set(linux), {"disablePasswordAuthentication", "ssh", "provisionVMAgent"})
                            self.assertIs(linux["provisionVMAgent"], False)
                            self.assertIs(linux["disablePasswordAuthentication"], True)
                            self.assertEqual(set(linux["ssh"]), {"publicKeys"})
                            keys = linux["ssh"]["publicKeys"]
                            self.assertEqual(len(keys), 1)
                            self.assertEqual(set(keys[0]), {"path", "keyData"})
                            self.assertTrue(keys[0]["keyData"] == parameters["adminSshPublicKey"], "VM_EXACT_KEY_MAPPING")
                            self.assertTrue(keys[0]["path"] == "/home/" + parameters["adminUsername"] + "/.ssh/authorized_keys", "VM_DERIVED_KEY_PATH")
                            storage = props["storageProfile"]
                            self.assertEqual(storage["imageReference"], {"id": parameters["linuxImageVersionRef"]})
                            self.assertEqual(storage["osDisk"]["createOption"], "FromImage")
                            self.assertEqual(storage["osDisk"]["osType"], "Linux")
                            self.assertEqual(storage["osDisk"]["name"], parameters["osDiskName"])
                            self.assertEqual(storage["osDisk"]["diskSizeGB"], parameters["osDiskProfile"]["diskSizeGB"])
                            self.assertEqual(storage["osDisk"]["caching"], parameters["osDiskProfile"]["caching"])
                            self.assertEqual(storage["osDisk"]["deleteOption"], parameters["osDiskProfile"]["deleteOption"])
                            self.assertEqual(storage["osDisk"]["managedDisk"],
                                             {"storageAccountType": parameters["osDiskProfile"]["storageAccountType"]})
                            self.assertEqual(len(storage["dataDisks"]), 1)
                            disk = storage["dataDisks"][0]
                            self.assertEqual(disk["createOption"], "Attach")
                            self.assertEqual(disk["deleteOption"], "Detach")
                            self.assertEqual(disk["lun"], parameters["stateLun"])
                            expected_state_id = (
                                model.resource_id(compute + "disks", parameters["stateDiskName"])
                                if state == "NewBlank" else parameters["stateDiskRef"]
                            )
                            self.assertEqual(disk["managedDisk"]["id"], expected_state_id)
                            self.assertEqual(props["networkProfile"], {"networkInterfaces": [{
                                "id": model.resource_id(network_type + "networkInterfaces", parameters["nicName"]),
                                "properties": {"primary": True, "deleteOption": "Detach"},
                            }]})
                            self.assertNotEqual(disk["managedDisk"]["id"], storage["osDisk"].get("managedDisk", {}).get("id"))
                            if state == "NewBlank":
                                blank = model.evaluate(by_type[compute + "disks"])
                                self.assertEqual(blank["properties"]["creationData"], {"createOption": "Empty"})
                                self.assertNotEqual(blank["name"], storage["osDisk"]["name"])
                                self.assertEqual(blank["properties"]["maxShares"], 1)
                                self.assertEqual(blank["properties"]["networkAccessPolicy"], "DenyAll")
                                self.assertEqual(blank["properties"]["publicNetworkAccess"], "Disabled")
                            nic = model.evaluate(by_type[network_type + "networkInterfaces"])
                            ip_configs = nic["properties"]["ipConfigurations"]
                            self.assertIs(nic["properties"]["enableIPForwarding"], False)
                            self.assertIs(nic["properties"]["enableAcceleratedNetworking"], False)
                            self.assertEqual(len(ip_configs), 1)
                            ip = ip_configs[0]["properties"]
                            expected_subnet = (
                                model.resource_id(network_type + "virtualNetworks/subnets",
                                                  parameters["networkName"], parameters["subnetName"])
                                if topology == "Dedicated" else parameters["subnetRef"]
                            )
                            self.assertEqual(ip["subnet"], {"id": expected_subnet})
                            self.assertEqual(ip["privateIPAllocationMethod"], allocation)
                            if allocation == "Static":
                                self.assertEqual(ip["privateIPAddress"], parameters["privateAddress"])
                            else:
                                self.assertNotIn("privateIPAddress", ip)
                            rules = model.evaluate(by_type[network_type + "networkSecurityGroups"])["properties"]["securityRules"]
                            self.assertEqual(len(rules), 2)
                            self.assertEqual({r["properties"]["direction"] for r in rules}, {"Inbound", "Outbound"})
                            for rule in rules:
                                r = rule["properties"]
                                self.assertEqual(set(r), {"access", "direction", "priority", "protocol",
                                                          "sourcePortRange", "destinationPortRange",
                                                          "sourceAddressPrefix", "destinationAddressPrefix"})
                                self.assertEqual(r["access"], "Deny")
                                self.assertGreaterEqual(r["priority"], 100)
                                self.assertLessEqual(r["priority"], 4096)
                                for field in ("protocol", "sourcePortRange", "destinationPortRange",
                                              "sourceAddressPrefix", "destinationAddressPrefix"):
                                    self.assertEqual(r[field], "*")
                            self.assertEqual(nic["properties"]["networkSecurityGroup"]["id"],
                                             model.resource_id(network_type + "networkSecurityGroups", parameters["nsgName"]))

    def test_vm_every_resource_waits_for_computed_true_only_guard(self):
        guard = self.templates["modules/witness-require-valid.bicep"]
        self.assertFalse(list(resource_values(guard)))
        self.assertTrue(guard["parameters"])
        for name, schema in guard["parameters"].items():
            self.assertEqual(schema["type"], "bool")
            self.assertEqual(schema["allowedValues"], [True])
            self.assertNotIn("defaultValue", schema)
            with self.subTest(guard=name):
                with self.assertRaises(RejectedInput):
                    ArmModel(guard, {key: key != name for key in guard["parameters"]})
        for topology in ("Dedicated", "Reference"):
            for state in ("NewBlank", "ExistingReference"):
                model = self.model("witness", witness_parameters(topology, state), direct=True)
                identities = model.resources()
                guards = {key for key, resource in identities.items()
                          if resource["type"] == DEPLOYMENT
                          and resource["properties"]["template"].get("parameters") == guard["parameters"]}
                self.assertEqual(len(guards), 1)
                guard_resource = identities[next(iter(guards))]
                forwarded = guard_resource["properties"]["parameters"]
                self.assertEqual(set(forwarded), set(guard["parameters"]))
                self.assertTrue(all(isinstance(item["value"], str) and item["value"].startswith("[")
                                    for item in forwarded.values()), "GUARD_MUST_BE_COMPUTED")

                def reaches_guard(identity, seen):
                    if identity in guards:
                        return True
                    self.assertNotIn(identity, seen, "dependency cycle")
                    return any(reaches_guard(model.evaluate(dep), seen | {identity})
                               for dep in identities[identity].get("dependsOn", [])
                               if model.evaluate(dep) in identities)

                for identity, resource in identities.items():
                    if resource["type"] != DEPLOYMENT:
                        self.assertTrue(reaches_guard(identity, set()), "VM_RESOURCE_GUARD_DEPENDENCY")

    def test_vm_graph_has_no_credentials_bootstrap_grants_or_public_management(self):
        allowed = {
            DEPLOYMENT: None, "Microsoft.Compute/virtualMachines": "2024-03-01",
            "Microsoft.Compute/disks": "2023-10-02",
            "Microsoft.Network/networkInterfaces": "2024-05-01",
            "Microsoft.Network/networkSecurityGroups": "2024-05-01",
            "Microsoft.Network/virtualNetworks": "2024-05-01",
        }
        forbidden = {
            "identity", "adminPassword", "secrets", "customData", "userData",
            "extensionProfile", "extensionsTimeBudget", "licenseType",
            "diffDiskSettings", "windowsConfiguration", "publicIPAddress",
            "publicIPAddresses", "natGateway", "virtualNetworkPeerings", "dnsSettings",
            "applicationSecurityGroups", "loadBalancerBackendAddressPools",
            "loadBalancerInboundNatRules", "sourceImage", "sourceResourceId",
            "image", "diskAccessId", "diskEncryptionSet", "encryptionSettingsCollection",
        }

        def inspect(value):
            if isinstance(value, dict):
                self.assertFalse(forbidden & value.keys(), "VM_FORBIDDEN_PROPERTY")
                for item in value.values():
                    inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)
            elif isinstance(value, str) and value.startswith("["):
                self.assertNotRegex(value.lower(), r"\b(?:list[a-z]*|getsecret|reference)\s*\(")

        for path, template in self.templates.items():
            if path in IMAGE_PATHS:
                continue  # Image-only resources are checked independently.
            if "witness" not in path:
                continue
            # Entry outputs legitimately reference its local nested module.
            inspect({key: value for key, value in template.items() if key != "outputs"})
            for nested in nested_templates(template):
                for resource in resource_values(nested):
                    self.assertIn(resource["type"], allowed)
                    self.assertNotIn("copy", resource)
                    if resource["type"] != DEPLOYMENT:
                        self.assertEqual(resource["apiVersion"], allowed[resource["type"]])
                        self.assertNotIn("resources", resource)

    def test_vm_outputs_are_only_structural_ids_and_fixed_blockers(self):
        expected = {"vmId", "nicId", "nsgId", "osDiskId", "stateDiskId",
                    "provisioningStatus", "blockedPrerequisites"}
        for direct in (False, True):
            for topology in ("Dedicated", "Reference"):
                for state in ("NewBlank", "ExistingReference"):
                    parameters = witness_parameters(topology, state)
                    model = self.model("witness", parameters, direct=direct)
                    self.assertEqual(set(model.template["outputs"]), expected)
                    values = {name: model.evaluate(item["value"])
                              for name, item in model.template["outputs"].items()}
                    self.assertEqual(values["provisioningStatus"], "DECLARATIVE_VM_SHELL_ONLY_NOT_QUALIFIED")
                    blockers = values["blockedPrerequisites"]
                    self.assertTrue(blockers)
                    self.assertTrue(all(re.fullmatch(r"[A-Z][A-Z0-9_]+", item) for item in blockers))
                    self.assertTrue(any("NETWORK" in item for item in blockers))
                    self.assertTrue(any("AF3" in item for item in blockers))
                    for name in expected - {"provisioningStatus", "blockedPrerequisites"}:
                        self.assertTrue(values[name].startswith(("/symbolic/", "/subscriptions/")))
                    serialized = json.dumps(values)
                    for sensitive in (parameters["adminUsername"], parameters["adminSshPublicKey"],
                                      "/home/" + parameters["adminUsername"] + "/.ssh/authorized_keys"):
                        self.assertFalse(sensitive in serialized, "VM_OUTPUT_ADMIN_DISCLOSURE")

    def test_outputs_are_structural_public_references_and_explicit_blockers(self):
        common = {"provisioningStatus", "blockedPrerequisites"}
        storage = {"accountId", "containerId", "primaryBlobEndpointReference"}
        for direct in (False, True):
            for role in ("ledger", "head"):
                for parameters in [example(role)]:
                    with self.subTest(role=role, direct=direct, key=bool(parameters.get("keySelection"))):
                        model = self.model(role, parameters, direct=direct)
                        outputs = model.template["outputs"]
                        self.assertEqual(set(outputs), common | storage)
                        values = {name: model.evaluate(item["value"]) for name, item in outputs.items()}
                        self.assertEqual(values["provisioningStatus"], "PROVISIONING_ONLY_NOT_QUALIFIED")
                        blockers = values["blockedPrerequisites"]
                        self.assertTrue(blockers)
                        self.assertTrue(all(re.fullmatch(r"[A-Z][A-Z0-9_]+", item) for item in blockers))
                        self.assertTrue(any("NETWORK" in item for item in blockers))
                        self.assertTrue(any("AF3" in item for item in blockers))
                        self.assertEqual(
                            values["primaryBlobEndpointReference"],
                            "https://" + parameters["accountName"] + ".blob.core.usgovcloudapi.net/",
                        )
                        for name in set(values) & {"accountId", "containerId", "appId", "planId"}:
                            self.assertTrue(values[name].startswith(SCOPE + "/providers/"))
                        self.assertNotRegex(
                            json.dumps(values).lower(),
                            r"accountkey=|sharedaccesssignature=|[?&]sig=|bearer |-----begin",
                        )

    def image_model(self, direct=False, changes=None, cloud="AzureUSGovernment", scope=None):
        path = ("modules/" if direct else "") + "witness-image.bicep"
        return ImageArmModel(
            self.templates[path], {**image_parameters(direct), **(changes or {})},
            cloud, scope if scope is not None else SCOPE if direct else SUBSCRIPTION,
        )

    def test_image_finite_required_inputs_and_exact_guard_contract(self):
        for direct in (False, True):
            valid = image_parameters(direct)
            template = self.templates[("modules/" if direct else "") + "witness-image.bicep"]
            self.assertEqual(set(template["parameters"]), set(valid))
            for name, schema in template["parameters"].items():
                with self.subTest(direct=direct, missing=name):
                    self.assertNotIn("defaultValue", schema)
                    self.assertFalse(schema.get("nullable", False))
                    with self.assertRaises(RejectedInput):
                        ImageArmModel(
                            template, {key: value for key, value in valid.items() if key != name},
                            scope=SCOPE if direct else SUBSCRIPTION,
                        )
                    with self.assertRaises(RejectedInput):
                        self.image_model(direct, {name: None})
            for name in ("approved", "metadataVerified", "diskSizeGB", "identity",
                         "sourceImageId", "galleryVersion", "sharingProfile", "tags"):
                with self.subTest(direct=direct, extra=name):
                    with self.assertRaises(RejectedInput):
                        self.image_model(direct, {name: True})
        for path in IMAGE_PATHS - {"witness-image.bicep", "modules/witness-image.bicep"}:
            guard = self.templates[path]
            self.assertEqual(list(resource_values(guard)), [])
            self.assertEqual(set(guard["parameters"]), IMAGE_GUARDS)
            ImageArmModel(guard, dict.fromkeys(IMAGE_GUARDS, True))
            for name, schema in guard["parameters"].items():
                with self.subTest(guard=path, false_check=name):
                    self.assertEqual(schema["allowedValues"], [True])
                    self.assertNotIn("defaultValue", schema)
                    with self.assertRaises(RejectedInput):
                        ImageArmModel(guard, {key: key != name for key in IMAGE_GUARDS})

    def test_image_case_guards_use_array_membership_not_arm_string_equality(self):
        def inspect(model):
            self.assertIsInstance(model, ImageArmModel)
            for identity, child in model.children.items():
                inspect(child)
                if set(child.template.get("parameters", {})) != IMAGE_GUARDS:
                    continue
                checks = model.resources()[identity]["properties"]["parameters"]
                original_cloud = model.cloud
                model.cloud = original_cloud.lower()
                self.assertIs(model.evaluate(
                    "[equals('AzureUSGovernment', environment().name)]",
                ), True)
                self.assertIs(model.evaluate(checks["governmentCloud"]["value"]), False)
                model.cloud = original_cloud
                original_scope = model.parameters["deploymentScopeRef"]
                model.parameters["deploymentScopeRef"] = original_scope.upper()
                actual_scope = (
                    "subscription().id" if "resourceGroupName" in model.parameters
                    else "resourceGroup().id"
                )
                self.assertIs(model.evaluate(
                    "[equals(parameters('deploymentScopeRef'), " + actual_scope + ")]",
                ), True)
                self.assertIs(model.evaluate(checks["scopeValid"]["value"]), False)
                model.parameters["deploymentScopeRef"] = original_scope

        for direct in (False, True):
            with self.subTest(direct=direct):
                inspect(self.image_model(direct))

    def test_image_source_and_output_bindings_follow_actual_second_subscription(self):
        subscription = "/subscriptions/00000000-0000-0000-0000-000000000002"
        resource_group = subscription + "/resourceGroups/synthetic-second-witness"
        values = image_parameters(True)
        base = resource_group + "/providers/Microsoft.Compute/"
        definition_id = (
            base + "galleries/" + values["galleryName"] + "/images/" + values["imageDefinitionName"]
        )
        expected_outputs = {
            "resourceGroupId": resource_group,
            "stagingDiskId": base + "disks/" + values["stagingDiskName"],
            "galleryId": base + "galleries/" + values["galleryName"],
            "imageDefinitionId": definition_id,
            "imageVersionId": definition_id + "/versions/0.1.0",
            "provisioningStatus": "DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED",
        }
        for direct in (False, True):
            actual_scope = resource_group if direct else subscription
            changes = {"deploymentScopeRef": actual_scope}
            if not direct:
                changes["resourceGroupName"] = "synthetic-second-witness"
            with self.subTest(direct=direct):
                root = self.image_model(direct, changes, scope=actual_scope)
                model = root if direct else next(
                    child for child in root.children.values()
                    if "stagingDiskName" in child.parameters
                )
                self.assertEqual(model.scope, resource_group)
                self.assertEqual(model.parameters["deploymentScopeRef"], resource_group)
                self.assertTrue(all(child.scope == resource_group for child in model.children.values()))
                if not direct:
                    self.assertTrue(all(
                        child.scope == subscription for child in root.children.values()
                        if set(child.parameters) == IMAGE_GUARDS
                    ))
                disk = next(item for item in model.resources().values()
                            if item["type"] == "Microsoft.Compute/disks")
                self.assertEqual(
                    model.evaluate(disk["properties"]["creationData"]["imageReference"]["id"]),
                    subscription + "/providers/Microsoft.Compute/locations/usgovvirginia"
                    "/publishers/Canonical/artifacttypes/vmimage/offers/ubuntu-24_04-lts"
                    "/skus/server/versions/24.04.202612110",
                )
                self.assertEqual({
                    name: root.evaluate(output["value"])
                    for name, output in root.template["outputs"].items()
                }, expected_outputs)
                with self.assertRaises(RejectedInput):
                    self.image_model(
                        direct, {**changes, "deploymentScopeRef": image_parameters(direct)["deploymentScopeRef"]},
                        scope=actual_scope,
                    )
                with self.assertRaises(RejectedInput):
                    self.image_model(direct, changes)

    def test_image_entry_and_direct_reject_invalid_selectors_scope_and_names(self):
        mutations = {
            "sourceImageVersion": ["latest", "LATEST", "24.04", "24.04.202612111",
                                   "24.04.202612110 ", "/24.04.202612110", ""],
            "deploymentScopeRef": ["", SUBSCRIPTION + "/", SCOPE + "/",
                                   SCOPE.replace("000000000001", "000000000002"),
                                   SCOPE.replace("resourceGroups", "resourcegroups")],
            "location": ["eastus", "USGovVirginia", "usgovVirginia", "usgov", "usgov-virginia",
                         "usgovvirginia ", "usgov\u00e9", "usgov" + "a" * 60],
            "stagingDiskName": ["", "_disk", ".disk", "-disk", "disk-", "disk.",
                                "disk/", "disk ", "disk\n", "d\u00e9", "d" * 81],
            "galleryName": ["", "_gallery", ".gallery", "-gallery", "gallery_",
                            "gallery.", "gallery-", "gallery/", "gallery\n", "g" * 81],
            "imageDefinitionName": ["", "_image", "image_", "image.", "image-",
                                    "image/", "image ", "i\u00e9", "i" * 81],
        }
        for direct in (False, True):
            for name, values in mutations.items():
                if name == "deploymentScopeRef":
                    valid_scope = image_parameters(direct)[name]
                    values = [*values, valid_scope.upper(),
                              valid_scope.replace("000000000001", "000000000002")]
                    values = [value for value in values if value != valid_scope]
                    values.append(SUBSCRIPTION if direct else SCOPE)
                for index, value in enumerate(values):
                    with self.subTest(direct=direct, field=name, invalid=index):
                        with self.assertRaises(RejectedInput):
                            self.image_model(direct, {name: value})
            for cloud in ("AzureCloud", "AzureChinaCloud", "azureusgovernment", "AzureUSGovernment "):
                with self.subTest(direct=direct, cloud=cloud):
                    with self.assertRaises(RejectedInput):
                        self.image_model(direct, cloud=cloud)
            identifier = image_parameters(direct)["galleryIdentifier"]
            for name in identifier:
                for value in ("", "a" * 129, "white space", "bad/", "bad\n", "\u00e9", None):
                    with self.subTest(direct=direct, identifier=name, invalid=value):
                        with self.assertRaises(RejectedInput):
                            self.image_model(direct, {"galleryIdentifier": {**identifier, name: value}})
                with self.assertRaises(RejectedInput):
                    self.image_model(direct, {"galleryIdentifier": {
                        key: value for key, value in identifier.items() if key != name
                    }})
            with self.assertRaises(RejectedInput):
                self.image_model(direct, {"galleryIdentifier": {**identifier, "source": "other"}})
        for value in ("", "r" * 91, "ends.", "bad/", "bad ", "bad\n", "bad\u00e9"):
            with self.subTest(resourceGroupName=value):
                with self.assertRaises(RejectedInput):
                    self.image_model(changes={"resourceGroupName": value})

    def test_image_valid_boundaries_preserve_exact_inputs_and_scope_context(self):
        for direct in (False, True):
            for name, values in {
                "location": ("usgov1", "usdodcentral", "usgov" + "a" * 59),
                "stagingDiskName": ("A", "A_", "A" + ".-_" * 26 + "_"),
                "galleryName": ("A", "A._-0", "A" * 80),
                "imageDefinitionName": ("0", "A._-0", "A" * 80),
                "galleryIdentifier": ({"publisher": "._-", "offer": "a" * 128, "sku": "A_0-."},),
            }.items():
                for value in values:
                    with self.subTest(direct=direct, field=name, valid=value):
                        model = self.image_model(direct, {name: value})
                        self.assertEqual(model.parameters[name], value)
        for name in ("R", "R._()-", "R" * 90):
            model = self.image_model(changes={"resourceGroupName": name})
            children = [child for child in model.children.values()
                        if any(item["type"] == "Microsoft.Compute/disks"
                               for item in child.resources().values())]
            self.assertEqual(len(children), 1)
            self.assertEqual(children[0].parameters["deploymentScopeRef"],
                             SUBSCRIPTION + "/resourceGroups/" + name)
            self.assertEqual(children[0].scope, SUBSCRIPTION + "/resourceGroups/" + name)
            self.assertEqual(model.evaluate(model.template["outputs"]["resourceGroupId"]["value"]),
                             children[0].scope)
            self.assertEqual(model.evaluate(model.template["outputs"]["stagingDiskId"]["value"]),
                             children[0].scope + "/providers/Microsoft.Compute/disks/"
                             + image_parameters()["stagingDiskName"])
        # A caller's declaration cannot select the actual direct-module scope.
        with self.assertRaises(RejectedInput):
            ImageArmModel(self.templates["modules/witness-image.bicep"], image_parameters(True),
                          scope=SCOPE + "-other")

    def test_image_compiled_graph_native_disk_private_gallery_and_version_binding(self):
        disk_type = "Microsoft.Compute/disks"
        gallery_type = "Microsoft.Compute/galleries"
        definition_type = gallery_type + "/images"
        version_type = definition_type + "/versions"
        apis = {
            "Microsoft.Resources/resourceGroups": "2022-09-01",
            disk_type: "2023-10-02", gallery_type: "2023-07-03",
            definition_type: "2023-07-03", version_type: "2023-07-03",
        }
        for direct in (False, True):
            for location in ("usgovvirginia", "usdodcentral"):
                with self.subTest(direct=direct, location=location):
                    parameters = {
                        **image_parameters(direct), "location": location,
                        "stagingDiskName": "disk-" + location,
                        "galleryName": "gallery-" + location,
                        "imageDefinitionName": "definition-" + location,
                        "galleryIdentifier": {"publisher": "Other.Publisher",
                                              "offer": location, "sku": "demo-2"},
                    }
                    model = self.image_model(direct, parameters)
                    root = model
                    if not direct:
                        rgs = [item for item in model.resources().values()
                               if item["type"] == "Microsoft.Resources/resourceGroups"]
                        self.assertEqual(len(rgs), 1)
                        self.assertEqual(model.evaluate(rgs[0]["location"]), location)
                        model = next(child for child in model.children.values()
                                     if any(item["type"] == disk_type for item in child.resources().values()))
                    resources = {item["type"]: model.evaluate(item)
                                 for item in model.resources().values() if item["type"] != DEPLOYMENT}
                    self.assertEqual(set(resources), {disk_type, gallery_type, definition_type, version_type})
                    for kind, resource in resources.items():
                        self.assertEqual(resource["apiVersion"], apis[kind])
                        self.assertEqual(resource["location"], location)
                    disk = resources[disk_type]
                    self.assertEqual(disk["name"], parameters["stagingDiskName"])
                    self.assertEqual(disk["sku"], {"name": "Standard_LRS"})
                    self.assertEqual(disk["properties"], {
                        "creationData": {
                            "createOption": "FromImage",
                            "imageReference": {"id": SUBSCRIPTION
                                + "/providers/Microsoft.Compute/locations/" + location
                                + "/publishers/Canonical/artifacttypes/vmimage/offers/ubuntu-24_04-lts"
                                  "/skus/server/versions/24.04.202612110"},
                        },
                        "networkAccessPolicy": "DenyAll", "publicNetworkAccess": "Disabled",
                    })
                    self.assertEqual(resources[gallery_type]["properties"], {})
                    self.assertEqual(resources[gallery_type]["name"], parameters["galleryName"])
                    definition = resources[definition_type]
                    expected_name = parameters["galleryName"] + "/" + parameters["imageDefinitionName"]
                    self.assertEqual(definition["name"], expected_name)
                    self.assertEqual(definition["properties"], {
                        "identifier": parameters["galleryIdentifier"],
                        "osType": "Linux", "osState": "Generalized", "architecture": "x64",
                        "hyperVGeneration": "V2",
                        "features": [{"name": "SecurityType", "value": "TrustedLaunchSupported"}],
                    })
                    version = resources[version_type]
                    self.assertEqual(version["name"], expected_name + "/0.1.0")
                    disk_id = model.resource_id(disk_type, disk["name"])
                    self.assertEqual(version["properties"], {
                        "storageProfile": {"osDiskImage": {"source": {"id": disk_id}}},
                        "publishingProfile": {
                            "replicationMode": "Full", "excludeFromLatest": True,
                            "targetRegions": [{"name": location, "regionalReplicaCount": 1,
                                               "storageAccountType": "Standard_LRS"}],
                        },
                    })
                    outputs = {key: root.evaluate(value["value"])
                               for key, value in root.template["outputs"].items()}
                    self.assertEqual(outputs, {
                        "resourceGroupId": SCOPE, "stagingDiskId": disk_id,
                        "galleryId": model.resource_id(gallery_type, resources[gallery_type]["name"]),
                        "imageDefinitionId": model.resource_id(definition_type, expected_name),
                        "imageVersionId": model.resource_id(version_type, expected_name + "/0.1.0"),
                        "provisioningStatus": "DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED",
                    })
                    if not direct:
                        self.assertEqual(rgs[0]["apiVersion"], apis["Microsoft.Resources/resourceGroups"])

    def test_image_expanded_graph_is_exact_and_all_creation_waits_for_guards(self):
        allowed = {
            DEPLOYMENT, "Microsoft.Resources/resourceGroups", "Microsoft.Compute/disks",
            "Microsoft.Compute/galleries", "Microsoft.Compute/galleries/images",
            "Microsoft.Compute/galleries/images/versions",
        }
        forbidden = {
            "identity", "sharingProfile", "purchasePlan", "diskSizeGB", "dataDiskImages",
            "dataDisks", "managedBy", "diskAccessId", "sourceUri", "sourceResourceId",
            "osProfile", "customData", "userData", "adminPassword", "secrets",
            "scriptContent", "commandToExecute", "endOfLifeDate", "scheduledEventsProfile",
        }

        def inspect(value):
            if isinstance(value, dict):
                self.assertFalse(forbidden & value.keys(), "IMAGE_FORBIDDEN_PROPERTY")
                for item in value.values():
                    inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)
            elif isinstance(value, str) and value.startswith("["):
                self.assertNotRegex(value.lower(), r"\b(?:list[a-z]*|getsecret)\s*\(")

        for path in IMAGE_PATHS:
            template = self.templates[path]
            inspect(template)
            graph = [item for nested in nested_templates(template)
                     for item in resource_values(nested)]
            for resource in graph:
                self.assertIn(resource["type"], allowed)
                self.assertNotIn("condition", resource)
                self.assertNotIn("copy", resource)
                if resource["type"] == DEPLOYMENT:
                    self.assertEqual(resource["properties"]["mode"], "Incremental")
                    self.assertIn("template", resource["properties"])
                    self.assertNotIn("templateLink", resource["properties"])
                else:
                    self.assertNotIn("resources", resource)
            non_deployments = [item["type"] for item in graph if item["type"] != DEPLOYMENT]
            expected = [] if "require-valid" in path else sorted(allowed - {DEPLOYMENT})
            if path == "modules/witness-image.bicep":
                expected.remove("Microsoft.Resources/resourceGroups")
            self.assertCountEqual(non_deployments, expected)

        for direct in (False, True):
            root = self.image_model(direct)
            models = [root]
            if not direct:
                models.extend(child for child in root.children.values()
                              if any(item["type"] == "Microsoft.Compute/disks"
                                     for item in child.resources().values()))
            for model in models:
                resources = model.resources()
                guards = {key for key, item in resources.items()
                          if item["type"] == DEPLOYMENT
                          and set(item["properties"]["template"].get("parameters", {})) == IMAGE_GUARDS}
                self.assertEqual(len(guards), 1)

                def reaches(identity, target, seen=frozenset()):
                    if identity == target:
                        return True
                    self.assertNotIn(identity, seen, "dependency cycle")
                    return any(reaches(model.evaluate(dep), target, seen | {identity})
                               for dep in resources[identity].get("dependsOn", []))

                for identity, resource in resources.items():
                    if identity not in guards:
                        self.assertTrue(reaches(identity, next(iter(guards))))
                by_type = {item["type"]: key for key, item in resources.items()}
                if "Microsoft.Compute/disks" in by_type:
                    version = by_type["Microsoft.Compute/galleries/images/versions"]
                    self.assertTrue(reaches(version, by_type["Microsoft.Compute/disks"]))
                    self.assertTrue(reaches(version, by_type["Microsoft.Compute/galleries/images"]))
                    self.assertTrue(reaches(by_type["Microsoft.Compute/galleries/images"],
                                            by_type["Microsoft.Compute/galleries"]))
                else:
                    module = next(key for key, item in resources.items()
                                  if item["type"] == DEPLOYMENT and key not in guards)
                    self.assertTrue(reaches(module, by_type["Microsoft.Resources/resourceGroups"]))

    def test_hosted_artifacts_remain_at_independently_recorded_baseline(self):
        expected = {
            "infra/bicep/main.bicep": "7f74df3246d5ddb6b4eedc523fd62d99d3d9c0d2",
            "infra/parameters/customer.example.json": "916a62978af86d6667d7a4f82f2c24d50e6ed6c3",
            "infra/bicep/authority/ledger.bicep": "518fa20d1c2d3c671eabb5a55548385ab9dc7f70",
            "infra/bicep/authority/head.bicep": "18fcd8f55a2803947f139d72c56eaff9d2a2b393",
            "infra/bicep/authority/modules/ledger.bicep": "d5500beefd18da0f59a14bbcbf4c7ff0ca436520",
            "infra/bicep/authority/modules/head.bicep": "1bd75631d9c280343f53ac95686de76742f5ce50",
            "infra/bicep/authority/modules/require-valid.bicep": "3793afdbc6140699de8122edce45acdfcdd5097f",
            "infra/parameters/authority.ledger.example.json": "d8b4f51b21c58038285637b0acead3b23494676b",
            "infra/parameters/authority.head.example.json": "ad8abbb176d56566e5e25a105ec26de905206c1e",
            "infra/parameters/authority.witness.example.json": "32cbc380607aec11ab9648697f106bd321659cb8",
            "infra/parameters/authority.witness-key-reference.example.json": "7b39152a6e7a8688dc59056671310b2215fc48a0",
        }
        for path, digest in expected.items():
            with self.subTest(path=path):
                content = (ROOT / path).read_bytes()
                blob = b"blob " + str(len(content)).encode("ascii") + b"\0" + content
                self.assertEqual(hashlib.sha1(blob).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
