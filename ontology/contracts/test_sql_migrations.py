"""Pure artifact/reader checks; SQL bytes are never executed."""

import ast
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

from test_sql_repository import SqlFixture
from test_operational_records import GENERATION, OTHER_UID, ROOT, canonical
from operational_records import OperationalError
from sql_contract import FORMAT, PHYSICAL_VERSION, require_operation
from sql_migrations import check_artifact, check_upgrade


class SqlMigrationTests(SqlFixture, unittest.TestCase):
    def test_ev01_ev02_ev03_retained_reader_upgrade_refuses_rewrite_drop_or_downgrade(self):
        self.populate()
        original = tuple(r["group_bytes"] for r in self.client.tables["GroupHistory"])
        options = dict(
            expected_generation=GENERATION, actual_generation=GENERATION,
            current_version=PHYSICAL_VERSION, target_version=PHYSICAL_VERSION,
            retained_before=(self.retained,), retained_after=(self.retained,),
            active_format_ids=(FORMAT,), historical_bytes_unchanged=True)
        assessment = check_upgrade(**options)
        self.assertFalse(assessment.writes_permitted)
        self.assertFalse(assessment.activation_permitted)
        self.assertFalse(assessment.historical_bytes_mutable)
        for delta, code in (
            ({"actual_generation": OTHER_UID}, "store-generation-conflict"),
            ({"target_version": "absent"}, "schema-incompatible"),
            ({"target_version": "i2-direct-dependency-2"}, "schema-incompatible"),
            ({"historical_bytes_unchanged": False}, "schema-incompatible"),
            ({"retained_after": ()}, "schema-incompatible"),
            ({"active_format_ids": ("unknown",)}, "schema-incompatible"),
            *[({"retained_after": (replace(self.retained, **{field: "f" * 64}),)},
               "schema-incompatible") for field in
              ("reader_hash", "canonicalizer_hash", "operational_schema_hash", "catalog_schema_hash")],
        ):
            with self.subTest(delta=delta):
                self.error(code, check_upgrade, **{**options, **delta})
                self.assertEqual(tuple(r["group_bytes"] for r in self.client.tables["GroupHistory"]),
                                 original)
        # Refuse the wrong trusted validator at dependency construction, too.
        with self.assertRaises(OperationalError):
            replace(self.dependencies, retained_format=replace(
                self.retained, operational_schema_hash="f" * 64))

    def test_ev02_artifact_tampering_and_activation_claims_fail_without_execution(self):
        directory = ROOT / "migrations"
        sql = (directory / "0001_i2_direct_dependency.sql").read_bytes()
        manifest_bytes = (directory / "0001_i2_direct_dependency.manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        assessment = check_artifact(sql_bytes=sql, manifest_bytes=manifest_bytes)
        self.assertEqual(assessment.artifact_sha256, hashlib.sha256(sql).hexdigest())
        self.assertFalse(assessment.execution_permitted)
        self.assertFalse(assessment.activation_permitted)
        for changed_sql in (sql + b"\n", sql.replace(b"CREATE TABLE", b"DROP TABLE", 1), b""):
            self.error("migration-artifact-invalid", check_artifact,
                       sql_bytes=changed_sql, manifest_bytes=manifest_bytes)
        for changes in ({"execution_permitted": True}, {"to_version": "absent"},
                        {"old_bytes_rewritten": True}, {"unexpected": True}):
            with self.subTest(changes=changes):
                self.error("migration-artifact-invalid", check_artifact, sql_bytes=sql,
                           manifest_bytes=canonical({**manifest, **changes}))
        # Static boundary assertions only, not claims about platform FK behavior.
        text = sql.decode("utf-8")
        statements = "\n".join(line for line in text.splitlines()
                               if not line.lstrip().startswith("--"))
        self.assertNotRegex(statements.upper(), r"\b(?:INSERT|MERGE|GRANT|EXECUTE)\b")
        self.assertIn("FOREIGN KEY (version_uid,head_revision)", text)
        self.assertIn("FOREIGN KEY (record_uid,head_revision)", text)
        self.assertIn("FOREIGN KEY (binding_uid,head_revision)", text)
        self.assertFalse(self.client.sessions)

    def test_i2_imports_and_default_entrypoints_have_no_sql_activation(self):
        script = """
import builtins, importlib, io, jsonschema, pathlib, socket, sqlite3, sys
from unittest.mock import patch
def deny(*args, **kwargs):
    raise AssertionError('I2 import attempted I/O or activation')
before = set(sys.modules)
with patch.object(builtins, 'open', deny), patch.object(io, 'open', deny), \\
     patch.object(pathlib.Path, 'read_text', deny), \\
     patch.object(socket, 'socket', deny), patch.object(socket, 'getaddrinfo', deny), \\
     patch.object(sqlite3, 'connect', deny):
    for name in ('adapters.sql_profile', 'sql_contract', 'sql_repository',
                 'sql_rehearsal', 'sql_migrations'):
        importlib.import_module(name)
loaded = set(sys.modules) - before
for prefix in ('azure', 'msal', 'pyodbc', 'mssql', 'sqlalchemy', 'api',
               'local_api', 'publication', 'delegated_sql'):
    assert not any(n == prefix or n.startswith(prefix + '.') for n in loaded), prefix
print('disabled imports')
"""
        result = subprocess.run([sys.executable, "-B", "-c", script],
                                cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "disabled imports")
        # Current default API/launcher source must remain unwired. No optional
        # HTTP dependencies or app/store construction needed for this check.
        for name in ("api/app.py", "local_api.py"):
            tree = ast.parse((ROOT / name).read_text())
            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imports.append(node.module or "")
            self.assertFalse(any(name.startswith(("sql_", "adapters.sql_profile"))
                                 for name in imports), name)

    def test_contract_supported_operations_and_explicit_refusals(self):
        for operation in ("append-direct-dependency-group", "inspect-direct-dependency",
                          "lookup-direct-dependency-receipt", "rehearse-synthetic-manifest"):
            require_operation(operation)
        for operation in ("execute-sql", "publish", "retire", "reassign", "unassign", "unbind",
                          "withdraw", "delete", "redact", "page-history", "latest",
                          "replay-request", "bootstrap", "activate-schema", "downgrade",
                          "recover", "unfence"):
            with self.subTest(operation=operation):
                self.error("contract-unsupported", require_operation, operation)
        # Unsupported mutation shapes must also fail at the real append API,
        # not merely when callers remember to ask the capability gate.
        for changes in ({"contract": "arbitrary-graph"}, {"payload_uri": "https://invalid.test"}):
            proposal = {**json.loads(self.scenario.baseline.proposal), **changes}
            before = len(self.client.tables)
            with self.assertRaises(OperationalError):
                self.append(replace(self.scenario.baseline, proposal=canonical(proposal)))
            self.assertEqual(len(self.client.tables), before)
            self.assertFalse(any(e[0] == "commit" for e in self.client.events))
