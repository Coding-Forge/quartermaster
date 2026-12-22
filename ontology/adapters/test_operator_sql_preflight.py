"""Independent offline admission, transport and bounded SQL probe tests."""

from asyncio import CancelledError
from concurrent.futures import CancelledError as FutureCancelledError
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters import operator_sql_preflight as preflight
from adapters import operator_source_binding as source_binding
from adapters.sql_profile import GovernmentDatabaseProfile
from operational_records import OperationalError


HOST = "synthetic.high-database.fabric.microsoft.us"
DATABASE = "SyntheticDatabase"
TENANT = "aaaaaaaa-1111-4111-8111-111111111111"
SUBSCRIPTION = "bbbbbbbb-2222-4222-8222-222222222222"
OTHER = "cccccccc-3333-4333-8333-333333333333"
TOKEN = "synthetic.token-only"
SECRET = "synthetic-sensitive-driver-diagnostic"
SOURCE_HOST = "synthetic-source.high-datawarehouse.fabric.microsoft.us"
SOURCE_DATABASE = "ingots"
SOURCE_ID = "saleslt-mirror"
SOURCE_PROFILE = {
    "host": SOURCE_HOST, "database": SOURCE_DATABASE, "source_id": SOURCE_ID,
    "authority": "https://login.microsoftonline.us",
    "scope": "https://database.usgovcloudapi.net/.default",
    "encrypt": True, "trust_server_certificate": False, "hostname_validation": True,
}
PROFILE = {
    "host": HOST, "database": DATABASE,
    "authority": "https://login.microsoftonline.us",
    "scope": "https://database.usgovcloudapi.net/.default",
    "encrypt": True, "trust_server_certificate": False, "hostname_validation": True,
}
CONFIG = {
    "profile": PROFILE,
    "allowlist": [{"host": HOST, "database": DATABASE}],
    "expected_tenant_id": TENANT, "expected_subscription_id": SUBSCRIPTION,
}
ACCOUNT = {
    "environmentName": "AzureUSGovernment", "tenantId": TENANT,
    "id": SUBSCRIPTION, "user": {"type": "user", "name": SECRET},
}
TOKEN_RESPONSE = {
    "tenant": TENANT, "subscription": SUBSCRIPTION,
    "tokenType": "Bearer", "accessToken": TOKEN,
}
PROJECTIONS = (
    ("connected",), ("database_matches",),
    ("table_count", "view_count", "procedure_count", "view_definition"),
)
# Independent SQL oracle: do not derive expected statements from the implementation.
EXPECTED_SQL = (
    "SELECT CAST(1 AS int) AS connected",
    "SELECT CAST(CASE WHEN DB_NAME() = ? THEN 1 ELSE 0 END AS int) AS database_matches",
    "SELECT "
    "(SELECT COUNT_BIG(*) FROM sys.tables WHERE is_ms_shipped = 0) AS table_count, "
    "(SELECT COUNT_BIG(*) FROM sys.views WHERE is_ms_shipped = 0) AS view_count, "
    "(SELECT COUNT_BIG(*) FROM sys.procedures WHERE is_ms_shipped = 0) AS procedure_count, "
    "HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS view_definition",
)


def encoded(value):
    return json.dumps(value).encode("utf-8")


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.network = self.enterContext(patch(
            "socket.socket.connect", side_effect=AssertionError("offline tests"),
        ))
        self.popen = self.enterContext(patch(
            "subprocess.Popen", side_effect=AssertionError("no live Azure CLI"),
        ))
        self.subprocess_run = self.enterContext(patch(
            "subprocess.run", side_effect=AssertionError("no live Azure CLI"),
        ))
        self.driver = Mock()
        self.enterContext(patch.dict(sys.modules, {"pyodbc": self.driver}))

    def tearDown(self):
        self.network.assert_not_called()
        self.subprocess_run.assert_not_called()


class OperatorConfigTests(OfflineTests):
    def setUp(self):
        super().setUp()
        directory = self.enterContext(TemporaryDirectory())
        self.root = Path(directory) / "ontology"
        self.local = self.root / ".local"
        self.local.mkdir(parents=True)
        self.path = self.local / "synthetic.json"
        # _read_config pins its root from __file__; never access the real .local.
        self.enterContext(patch.object(
            preflight, "__file__", str(self.root / "adapters/operator_sql_preflight.py"),
        ))

    def write(self, data=None, *, raw=None, mode=0o600):
        # Replace our own temporary fixture even after a read-only-mode case.
        self.path.unlink(missing_ok=True)
        self.path.write_bytes(encoded(CONFIG if data is None else data) if raw is None else raw)
        self.path.chmod(mode)
        return str(self.path)

    def assert_rejected(self, path, code="config-invalid"):
        with self.assertRaises(preflight.PreflightError) as caught:
            preflight.load_config(path)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)
        self.popen.assert_not_called()
        self.driver.connect.assert_not_called()

    def test_valid_config_reuses_profile_and_exact_immutable_allowlist(self):
        result = preflight.load_config(self.write())
        self.assertIsInstance(result.profile, GovernmentDatabaseProfile)
        self.assertEqual(result.profile, GovernmentDatabaseProfile(**PROFILE))
        self.assertEqual(result.allowlist, frozenset({(HOST, DATABASE)}))
        self.assertEqual(result.expected_tenant_id, TENANT)
        self.assertEqual(result.expected_subscription_id, SUBSCRIPTION)
        self.assertEqual(repr(result), "OperatorConfig(<protected>)")

    def test_config_size_boundary_and_owner_only_modes(self):
        raw = encoded(CONFIG)
        for mode in (0o400, 0o600):
            with self.subTest(mode=oct(mode)):
                self.assertEqual(preflight.load_config(self.write(
                    raw=raw + b" " * (16384 - len(raw)), mode=mode,
                )).profile.database, DATABASE)
        for raw, mode in ((b"", 0o600), (raw + b" " * (16385 - len(raw)), 0o600),
                          (encoded(CONFIG), 0o640), (encoded(CONFIG), 0o604)):
            with self.subTest(size=len(raw), mode=oct(mode)):
                self.assert_rejected(self.write(raw=raw, mode=mode))

    def test_reject_outside_local_directory_nonregular_hardlink_and_symlinks(self):
        self.write()
        outside = self.root / "outside.json"
        outside.write_bytes(encoded(CONFIG))
        outside.chmod(0o600)
        self.assert_rejected(str(outside))
        self.assert_rejected(str(self.root.parent / "outside.json"))
        self.assert_rejected(str(self.local))
        self.assert_rejected(str(self.path.with_name("missing.json")))
        link = self.local / "file-link.json"
        link.symlink_to(self.path)
        self.assert_rejected(str(link))
        nested = self.local / "nested"
        nested.mkdir()
        inner = nested / "config.json"
        inner.write_bytes(encoded(CONFIG))
        inner.chmod(0o600)
        directory_link = self.local / "directory-link"
        directory_link.symlink_to(nested, target_is_directory=True)
        self.assert_rejected(str(directory_link / "config.json"))
        hardlink = self.local / "hardlink.json"
        os.link(self.path, hardlink)
        self.assert_rejected(str(self.path))
        hardlink.unlink()
        fifo = self.local / "fifo"
        os.mkfifo(fifo, 0o600)
        self.assert_rejected(str(fifo))
        # A symlink at .local itself must also fail.
        moved = self.root / "moved"
        self.local.rename(moved)
        self.local.symlink_to(moved, target_is_directory=True)
        self.assert_rejected(str(self.path))

    def test_reject_nonowner_and_files_changed_during_read(self):
        self.write()
        original = preflight.os.fstat

        def foreign_owner(fd):
            result = original(fd)
            return Mock(st_mode=result.st_mode, st_uid=os.geteuid() + 1,
                        st_nlink=1, st_size=result.st_size)

        with patch.object(preflight.os, "fstat", side_effect=foreign_owner):
            self.assert_rejected(str(self.path))
        snapshots = []

        def changed(fd):
            result = original(fd)
            snapshots.append(result)
            return Mock(st_mode=result.st_mode, st_uid=result.st_uid,
                        st_nlink=1, st_size=result.st_size,
                        st_mtime_ns=result.st_mtime_ns + len(snapshots),
                        st_ctime_ns=result.st_ctime_ns)

        with patch.object(preflight.os, "fstat", side_effect=changed):
            self.assert_rejected(str(self.path))

    def test_reject_duplicate_json_fields_at_every_level_and_invalid_encoding(self):
        raw = encoded(CONFIG)
        for invalid in (
            b'{"profile":null,' + raw[1:],
            raw.replace(b'"host":', b'"host":"duplicate",' + b'"host":', 1),
            raw.replace(b'"allowlist": [', b'"allowlist": [{"host":"x","host":"y","database":"z"},', 1),
            b"[]", b"null", b"\xff", b"{", raw + b" trailing",
            raw.replace(b"true", b"NaN", 1),
        ):
            with self.subTest(raw=invalid[:50]):
                self.assert_rejected(self.write(raw=invalid))

    def test_reject_schema_types_unknown_fields_and_noncanonical_uuids(self):
        variants = []
        for key in CONFIG:
            missing = deepcopy(CONFIG)
            del missing[key]
            variants.append(missing)
        variants += [dict(CONFIG, extra=SECRET), dict(CONFIG, profile=[])]
        for key, value in PROFILE.items():
            invalid = deepcopy(CONFIG)
            invalid["profile"][key] = 1 if type(value) is bool else None
            variants.append(invalid)
        invalid = deepcopy(CONFIG)
        invalid["profile"]["extra"] = SECRET
        variants.append(invalid)
        for allowlist in (
            None, {}, [], [CONFIG["allowlist"][0]] * 2,
            [{"host": HOST}], [{"host": HOST, "database": 1}],
            [{"host": HOST, "database": DATABASE, "extra": SECRET}],
            [[HOST, DATABASE]], [{"host": f"synthetic{i}.high-database.fabric.microsoft.us",
                                 "database": DATABASE} for i in range(9)],
        ):
            variants.append(dict(CONFIG, allowlist=allowlist))
        for key in ("expected_tenant_id", "expected_subscription_id"):
            for value in (None, 1, True, "", OTHER.upper(), OTHER.replace("-", ""),
                          "{" + OTHER + "}", "not-a-uuid"):
                variants.append(dict(CONFIG, **{key: value}))
        for data in variants:
            with self.subTest(data=data):
                self.assert_rejected(self.write(data))

    def test_profile_requires_exact_pair_government_tls_and_validates_every_allowlist_entry(self):
        variants = []
        for key, value in (
            ("host", "synthetic.database.windows.net"), ("host", HOST.upper()),
            ("database", "Synthetic;Injected=1"), ("authority", "https://login.microsoftonline.com"),
            ("scope", "https://database.windows.net/.default"),
            ("encrypt", False), ("trust_server_certificate", True),
            ("hostname_validation", False),
        ):
            data = deepcopy(CONFIG)
            data["profile"][key] = value
            variants.append(data)
        variants.append(dict(CONFIG, allowlist=[{"host": HOST, "database": "OtherDatabase"}]))
        for invalid_entry in (
            {"host": "synthetic.database.windows.net", "database": DATABASE},
            {"host": HOST, "database": "Invalid;Database"},
        ):
            variants.append(dict(CONFIG, allowlist=CONFIG["allowlist"] + [invalid_entry]))
        for data in variants:
            with self.subTest(data=data):
                self.assert_rejected(self.write(data), "profile-denied")


class SourceConfigTests(OfflineTests):
    """Source-only loader tests use an isolated synthetic ontology/.local tree."""

    def setUp(self):
        super().setUp()
        directory = self.enterContext(TemporaryDirectory())
        self.root = Path(directory) / "ontology"
        self.local = self.root / ".local"
        self.local.mkdir(parents=True)
        self.path = self.local / "synthetic-source.json"
        self.enterContext(patch.object(
            preflight, "__file__", str(self.root / "adapters/operator_sql_preflight.py"),
        ))

    @staticmethod
    def source_config():
        return {
            "source_profile": dict(SOURCE_PROFILE),
            "source_allowlist": [{
                "host": SOURCE_HOST, "database": SOURCE_DATABASE, "source_id": SOURCE_ID,
            }],
            "expected_tenant_id": TENANT,
            "expected_subscription_id": SUBSCRIPTION,
        }

    def write(self, data=None, *, raw=None, mode=0o600):
        self.path.unlink(missing_ok=True)
        self.path.write_bytes(encoded(self.source_config() if data is None else data)
                              if raw is None else raw)
        self.path.chmod(mode)
        return str(self.path)

    def assert_source_rejected(self, path, code="SOURCE_ENDPOINT_BINDING_INVALID"):
        with self.assertRaises(source_binding.SourceBindingError) as caught:
            source_binding.load_source_config(path)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)
        self.popen.assert_not_called()
        self.driver.connect.assert_not_called()

    def test_exact_source_binding_is_accepted_and_protected_from_repr(self):
        binding = source_binding.load_source_config(self.write())
        self.assertIs(type(binding), source_binding.SourceOperatorBinding)
        self.assertIs(type(binding.profile), source_binding.SourceDatabaseProfile)
        self.assertEqual(binding.profile.host, SOURCE_HOST)
        self.assertEqual(binding.profile.database, "ingots")
        self.assertEqual(binding.profile.source_id, "saleslt-mirror")
        self.assertEqual(binding.allowlist, frozenset({
            (SOURCE_HOST, "ingots", "saleslt-mirror"),
        }))
        self.assertEqual(binding.expected_tenant_id, TENANT)
        self.assertEqual(binding.expected_subscription_id, SUBSCRIPTION)
        self.assertEqual(repr(binding), "SourceOperatorBinding(<protected>)")
        self.assertNotIn(SOURCE_HOST, repr(binding))
        self.assertNotIn(TENANT, repr(binding))
        self.assertNotIn(SUBSCRIPTION, repr(binding))

    def test_source_host_validator_accepts_one_label_and_rejects_noncanonical_hosts(self):
        valid = source_binding.SourceDatabaseProfile(**SOURCE_PROFILE)
        valid.validate(frozenset({(SOURCE_HOST, "ingots", "saleslt-mirror")}))

        invalid_hosts = (
            "one.two.high-datawarehouse.fabric.microsoft.us",
            "synthetic-source.high-datawarehouse.fabric.microsoft.us.evil.test",
            "synthetic-source.evil-high-datawarehouse.fabric.microsoft.us",
            "SYNTHETIC-SOURCE.high-datawarehouse.fabric.microsoft.us",
            "synthetic-source.high-datawarehouse.fabric.microsoft.us.",
            "synthetic-source.high-datawarehouse.fabric.microsoft.us:1433",
            "user@synthetic-source.high-datawarehouse.fabric.microsoft.us",
            "https://synthetic-source.high-datawarehouse.fabric.microsoft.us",
            "synthetic-source.high-database.fabric.microsoft.us",
            " synthetic-source.high-datawarehouse.fabric.microsoft.us",
            "synthetic-source.high-datawarehouse.fabric.microsoft.us ",
            "synthetic-source.high-datawarehouse.fabric.microsoft.us\n",
            "synthetic source.high-datawarehouse.fabric.microsoft.us",
            "-synthetic.high-datawarehouse.fabric.microsoft.us",
            "synthetic-.high-datawarehouse.fabric.microsoft.us",
            "synthetic_source.high-datawarehouse.fabric.microsoft.us",
            "synthetic..high-datawarehouse.fabric.microsoft.us",
            "x" * 64 + ".high-datawarehouse.fabric.microsoft.us",
            "x" + chr(1) + ".high-datawarehouse.fabric.microsoft.us",
        )
        for host in invalid_hosts:
            with self.subTest(host=repr(host)):
                profile = source_binding.SourceDatabaseProfile(**{
                    **SOURCE_PROFILE, "host": host,
                })
                allowlist = frozenset({(host, "ingots", "saleslt-mirror")})
                with self.assertRaises(ValueError):
                    profile.validate(allowlist)

    def test_source_binding_requires_exact_host_database_source_id_authority_and_tls(self):
        base = self.source_config()
        variants = []
        for field, value in (
            ("host", "other-source.high-datawarehouse.fabric.microsoft.us"),
            ("database", "otherdb"), ("source_id", "other-source"),
            ("authority", "https://login.microsoftonline.com"),
            ("scope", "https://database.windows.net/.default"),
            ("encrypt", False), ("trust_server_certificate", True),
            ("hostname_validation", False),
        ):
            data = deepcopy(base)
            data["source_profile"][field] = value
            variants.append(data)
        for field, value in (
            ("host", "other-source.high-datawarehouse.fabric.microsoft.us"),
            ("database", "otherdb"), ("source_id", "other-source"),
        ):
            data = deepcopy(base)
            data["source_allowlist"][0][field] = value
            variants.append(data)
        for data in variants:
            with self.subTest(profile=data["source_profile"],
                              allowlist=data["source_allowlist"]):
                self.assert_source_rejected(self.write(data))

    def test_source_config_rejects_duplicate_malformed_unknown_and_wrongly_typed_json(self):
        raw = encoded(self.source_config())
        bad_inputs = (
            b'{"source_profile":null,' + raw[1:],
            raw.replace(b'"host":', b'"host":"duplicate",' + b'"host":', 1),
            raw.replace(
                b'"source_allowlist": [',
                b'"source_allowlist":[{"host":"x","host":"y","database":"ingots",'
                b'"source_id":"saleslt-mirror"}],',
                1,
            ),
            raw + b" trailing", b"\xff", b"{", b"[]", b"null",
            raw.replace(b"true", b"NaN", 1),
        )
        for invalid in bad_inputs:
            with self.subTest(raw=invalid[:64]):
                self.assert_source_rejected(self.write(raw=invalid))

        for mutate in (
            lambda value: value.update(extra=SECRET),
            lambda value: value["source_profile"].update(extra=SECRET),
            lambda value: value["source_allowlist"][0].update(extra=SECRET),
            lambda value: value["source_profile"].update(host=1),
            lambda value: value.update(expected_tenant_id=OTHER.upper()),
            lambda value: value.update(expected_subscription_id=True),
            lambda value: value.update(source_allowlist=[
                value["source_allowlist"][0], value["source_allowlist"][0],
            ]),
            lambda value: value.update(source_allowlist=[{
                "host": SOURCE_HOST, "database": "otherdb", "source_id": SOURCE_ID,
            }]),
        ):
            data = deepcopy(self.source_config())
            mutate(data)
            with self.subTest(data=data):
                self.assert_source_rejected(self.write(data))

        with self.assertRaises(source_binding.SourceBindingError) as absent:
            source_binding.load_source_config(self.write({
                **self.source_config(), "source_allowlist": [],
            }))
        self.assertEqual(absent.exception.code, "SOURCE_ENDPOINT_BINDING_ABSENT")

    def test_source_and_target_profiles_do_not_cross_admit(self):
        source_data = self.write()
        with self.assertRaises(preflight.PreflightError) as target_load:
            preflight.load_config(source_data)
        self.assertEqual(target_load.exception.code, "config-invalid")
        target_cli = Mock(side_effect=AssertionError("CLI must not run for source config"))
        target_connector = Mock(side_effect=AssertionError("ODBC must not connect"))
        target_result = preflight.run_preflight(
            allow_operator_preflight=True, config_path=source_data,
            cli_runner=target_cli, connector=target_connector,
        )
        self.assertFalse(target_result.success)
        self.assertEqual(target_result.code, "config-invalid")
        target_cli.assert_not_called()
        target_connector.assert_not_called()

        target_data = {
            "profile": dict(PROFILE),
            "allowlist": [{"host": HOST, "database": DATABASE}],
            "expected_tenant_id": TENANT,
            "expected_subscription_id": SUBSCRIPTION,
        }
        target_path = self.write(target_data)
        with self.assertRaises(source_binding.SourceBindingError) as source_load:
            source_binding.load_source_config(target_path)
        self.assertEqual(source_load.exception.code, "SOURCE_ENDPOINT_BINDING_ABSENT")

        # The target policy remains high-database-only; it must not inherit the
        # source-only high-datawarehouse admission rule.
        source_host_profile = GovernmentDatabaseProfile(
            host=SOURCE_HOST, database="ingots",
            authority="https://login.microsoftonline.us",
            scope="https://database.usgovcloudapi.net/.default",
            encrypt=True, trust_server_certificate=False, hostname_validation=True,
        )
        with self.assertRaises(OperationalError) as caught:
            source_host_profile.validate(frozenset({(SOURCE_HOST, "ingots")}))
        self.assertEqual(caught.exception.code, "profile-denied")

    def test_source_loader_absence_is_distinct_and_never_uses_cli_or_odbc(self):
        with self.assertRaises(source_binding.SourceBindingError) as absent:
            source_binding.load_source_config(None)
        self.assertEqual(absent.exception.code, "SOURCE_ENDPOINT_BINDING_ABSENT")
        self.popen.assert_not_called()
        self.driver.connect.assert_not_called()

    def test_source_loader_rejects_high_database_even_with_matching_allowlist(self):
        data = self.source_config()
        data["source_profile"]["host"] = HOST
        data["source_allowlist"][0]["host"] = HOST
        self.assert_source_rejected(self.write(data))

    def test_target_preflight_rejects_high_datawarehouse_in_target_shape(self):
        data = deepcopy(CONFIG)
        data["profile"]["host"] = SOURCE_HOST
        data["profile"]["database"] = SOURCE_DATABASE
        data["allowlist"] = [{"host": SOURCE_HOST, "database": SOURCE_DATABASE}]
        cli = Mock(side_effect=AssertionError("CLI must not run"))
        connector = Mock(side_effect=AssertionError("ODBC must not connect"))
        result = preflight.run_preflight(
            allow_operator_preflight=True, config_path=self.write(data),
            cli_runner=cli, connector=connector,
        )
        self.assertFalse(result.success)
        self.assertEqual(result.code, "profile-denied")
        cli.assert_not_called()
        connector.assert_not_called()


class OperatorExecutionTests(OfflineTests):
    def setUp(self):
        super().setUp()
        self.config = preflight.OperatorConfig(
            GovernmentDatabaseProfile(**PROFILE), frozenset({(HOST, DATABASE)}),
            TENANT, SUBSCRIPTION,
        )
        self.load = self.enterContext(patch.object(preflight, "load_config", return_value=self.config))
        self.runner = Mock(side_effect=[encoded(ACCOUNT), encoded(TOKEN_RESPONSE)])
        self.connection = Mock()
        self.cursor = self.connection.cursor.return_value
        self.connector = Mock(return_value=self.connection)
        self.rows()

    def rows(self, *, rows=None, projections=PROJECTIONS, nextsets=None):
        self.cursor.reset_mock()
        self.cursor.configure_mock(**{
            "execute.side_effect": None,
            "fetchmany.side_effect": [[row] for row in (
                [(1,), (1,), (0, 2, 2**63 - 1, None)] if rows is None else rows
            )],
            "nextset.side_effect": [None] * 3 if nextsets is None else nextsets,
        })
        descriptions = iter(projections)

        def execute(sql, parameters):
            projection = next(descriptions)
            self.cursor.description = None if projection is None else [(name,) for name in projection]
            return self.cursor

        self.cursor.execute.side_effect = execute

    def run_probe(self, **kwargs):
        arguments = {
            "allow_operator_preflight": True, "config_path": "/synthetic/config.json",
            "cli_runner": self.runner, "connector": self.connector,
        }
        return preflight.run_preflight(**(arguments | kwargs))

    def assert_safe(self, result, code, completed=()):
        self.assertFalse(result.success)
        self.assertEqual(result.code, code)
        self.assertEqual(result.completed_probes, completed)
        serialized = result.to_json()
        self.assertLessEqual(len(serialized.encode("ascii")), 4096)
        for secret in (HOST, DATABASE, TENANT, SUBSCRIPTION, TOKEN, SECRET, "/synthetic/config"):
            self.assertNotIn(secret, serialized)
        self.assertEqual(json.loads(serialized)["code"], code)

    def test_default_off_does_not_inspect_any_inputs_or_dependencies(self):
        for flag in (False, None, 0, 1, "true", [], object()):
            with self.subTest(flag=flag):
                self.assert_safe(self.run_probe(
                    allow_operator_preflight=flag, config_path=object(),
                ), "disabled")
        self.assert_safe(preflight.run_preflight(), "disabled")
        self.load.assert_not_called()
        self.runner.assert_not_called()
        self.connector.assert_not_called()
        self.popen.assert_not_called()
        self.driver.connect.assert_not_called()

    def test_missing_or_invalid_config_prevents_identity_and_connection(self):
        for path in (None, Path("/synthetic/config.json"), 1):
            with self.subTest(path=path):
                self.assert_safe(self.run_probe(config_path=path), "config-invalid")
        self.load.assert_not_called()
        self.load.side_effect = preflight.PreflightError("profile-denied")
        self.assert_safe(self.run_probe(), "profile-denied")
        self.runner.assert_not_called()
        self.connector.assert_not_called()

    def test_success_uses_only_three_fixed_parameterized_bounded_probes(self):
        result = self.run_probe()
        self.assertTrue(result.success)
        self.assertIsNone(result.code)
        self.assertEqual(result.completed_probes, (
            "connectivity", "database-match", "metadata-summary",
        ))
        self.assertEqual(self.cursor.execute.call_args_list, [
            call(EXPECTED_SQL[0], ()), call(EXPECTED_SQL[1], (DATABASE,)),
            call(EXPECTED_SQL[2], ()),
        ])
        self.assertEqual(self.cursor.fetchmany.call_args_list, [call(2)] * 3)
        self.assertEqual(self.cursor.nextset.call_count, 3)
        self.cursor.fetchall.assert_not_called()
        self.assertEqual(self.connection.timeout, 5)
        self.connector.assert_called_once_with(self.config.profile, TOKEN)
        self.connection.cursor.assert_called_once_with()
        self.cursor.close.assert_called_once_with()
        self.connection.close.assert_called_once_with()
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_not_called()
        payload = json.loads(result.to_json())
        self.assertEqual(set(payload), {
            "success", "code", "completed_probes", "connected", "database_matches",
            "table_count", "view_count", "procedure_count", "view_definition", "caveats",
        })
        self.assertEqual((payload["table_count"], payload["view_count"], payload["procedure_count"]),
                         (0, 2, 2**63 - 1))
        self.assertIs(payload["connected"], True)
        self.assertIs(payload["database_matches"], True)
        self.assertIsNone(payload["view_definition"])
        self.assertEqual(payload["caveats"], [
            "Metadata visibility is permission-filtered.",
            "Probes are not an atomic snapshot.",
            "Operator connectivity/metadata only; not hosted OBO or emptiness qualification.",
        ])
        for secret in (HOST, DATABASE, TENANT, TOKEN, SECRET):
            self.assertNotIn(secret, result.to_json())

    def test_permission_none_zero_one_are_not_confused_with_counts(self):
        for permission, expected in ((None, None), (0, False), (1, True)):
            with self.subTest(permission=permission):
                self.rows(rows=[(1,), (1,), (0, 0, 0, permission)])
                self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
                result = self.run_probe()
                self.assertTrue(result.success)
                self.assertIs(result.view_definition, expected)

    def test_exact_cli_user_government_context_and_token_commands(self):
        self.assertTrue(self.run_probe().success)
        self.assertEqual(self.runner.call_args_list, [
            call(("az", "account", "show", "--output", "json", "--only-show-errors")),
            call((
                "az", "account", "get-access-token",
                "--resource", "https://database.usgovcloudapi.net/",
                "--subscription", SUBSCRIPTION, "--output", "json", "--only-show-errors",
            )),
        ])
        self.popen.assert_not_called()

    def test_token_command_is_compatible_with_mutually_exclusive_cli_context_options(self):
        def compatible_cli(argv):
            if argv[:3] == ("az", "account", "show"):
                return encoded(ACCOUNT)
            self.assertEqual(argv[:3], ("az", "account", "get-access-token"))
            # Azure CLI rejects these together before acquiring a token. Model
            # that constraint offline instead of accepting any token argv.
            if "--tenant" in argv and "--subscription" in argv:
                raise ValueError("specify either tenant or subscription, not both")
            return encoded(TOKEN_RESPONSE)

        runner = Mock(side_effect=compatible_cli)
        result = self.run_probe(cli_runner=runner)
        self.assertTrue(result.success, result.code)
        self.assertEqual(runner.call_count, 2)
        self.connector.assert_called_once_with(self.config.profile, TOKEN)
        self.popen.assert_not_called()

    def test_identity_rejects_nonuser_public_cloud_and_nonexact_context(self):
        variants = [
            dict(ACCOUNT, environmentName="AzureCloud"),
            dict(ACCOUNT, environmentName="azureusgovernment"),
            dict(ACCOUNT, tenantId=OTHER), dict(ACCOUNT, tenantId=TENANT.upper()),
            dict(ACCOUNT, id=OTHER), dict(ACCOUNT, id=SUBSCRIPTION.replace("-", "")),
            dict(ACCOUNT, user={"type": "servicePrincipal"}),
            dict(ACCOUNT, user={"type": "User"}), dict(ACCOUNT, user=None),
            dict(ACCOUNT, user={}),
        ]
        raw_variants = [encoded(value) for value in variants] + [
            b'{"id":"duplicate",' + encoded(ACCOUNT)[1:], b"[]", b"\xff", b"{",
            b"x" * (65536 + 1), "not bytes", None,
        ]
        for raw in raw_variants:
            with self.subTest(raw=str(raw)[:80]):
                self.runner.reset_mock(side_effect=True)
                self.runner.side_effect = [raw]
                self.assert_safe(self.run_probe(), "identity-context-denied")
                self.runner.assert_called_once()
        self.connector.assert_not_called()

    def test_token_response_strict_context_type_syntax_size_and_redaction(self):
        variants = []
        for key, values in (
            ("tenant", (OTHER, TENANT.upper(), None)),
            ("subscription", (OTHER, SUBSCRIPTION.replace("-", ""))),
            ("tokenType", ("bearer", "Basic", None)),
            ("accessToken", ("", "x" * 32769, "secret with spaces", "x\n", "é", "x=y", 1, None)),
        ):
            variants.extend(dict(TOKEN_RESPONSE, **{key: value}) for value in values)
        raw_variants = [encoded(value) for value in variants] + [
            b'{"accessToken":"duplicate",' + encoded(TOKEN_RESPONSE)[1:],
            b"null", b"x" * 65537, "not bytes",
        ]
        for raw in raw_variants:
            with self.subTest(raw=str(raw)[:80]):
                self.runner.reset_mock(side_effect=True)
                self.runner.side_effect = [encoded(ACCOUNT), raw]
                self.assert_safe(self.run_probe(), "token-unavailable")
                self.assertEqual(self.runner.call_count, 2)
        self.connector.assert_not_called()

    def test_maximum_token_length_is_accepted(self):
        self.runner.side_effect = [
            encoded(ACCOUNT), encoded(dict(TOKEN_RESPONSE, accessToken="x" * 32768)),
        ]
        self.assertTrue(self.run_probe().success)
        self.assertEqual(self.connector.call_args.args[1], "x" * 32768)

    def test_identity_errors_are_redacted_no_retry_and_no_sql(self):
        for token_stage in (False, True):
            for exc, code in (
                (RuntimeError(SECRET), "token-unavailable" if token_stage else "identity-context-denied"),
                (TimeoutError(SECRET), "timeout"),
                (subprocess.TimeoutExpired(SECRET, 10), "timeout"),
                (KeyboardInterrupt(SECRET), "cancelled"),
                (CancelledError(SECRET), "cancelled"),
                (FutureCancelledError(SECRET), "cancelled"),
            ):
                with self.subTest(
                    token_stage=token_stage,
                    exception=f"{type(exc).__module__}.{type(exc).__name__}",
                ):
                    self.runner.reset_mock(side_effect=True)
                    self.runner.side_effect = ([encoded(ACCOUNT), exc] if token_stage else [exc])
                    self.assert_safe(self.run_probe(), code)
                    self.assertEqual(self.runner.call_count, 2 if token_stage else 1)
        self.connector.assert_not_called()

    def test_none_and_false_result_set_terminators_allow_all_three_probes(self):
        for terminator in (None, False):
            with self.subTest(terminator=terminator):
                self.rows(nextsets=[terminator] * 3)
                self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
                result = self.run_probe()
                self.assertTrue(result.success)
                self.assertIsNone(result.code)
                self.assertEqual(result.completed_probes, (
                    "connectivity", "database-match", "metadata-summary",
                ))
                self.assertEqual(self.cursor.execute.call_count, 3)
                self.cursor.close.assert_called_once_with()
                self.assertEqual(self.connection.close.call_count, self.connector.call_count)
                self.connection.commit.assert_not_called()
                self.connection.rollback.assert_not_called()

    def test_projection_row_cardinality_width_and_extra_result_sets_are_rejected(self):
        for stage in range(3):
            completed = ("connectivity", "database-match")[:stage]
            for bad_projection in (None, (), ("unexpected",), PROJECTIONS[stage][::-1] + ("extra",)):
                with self.subTest(stage=stage, projection=bad_projection):
                    projections = list(PROJECTIONS)
                    projections[stage] = bad_projection
                    self.rows(projections=projections)
                    self.assert_probe_invalid(completed)
            valid_rows = [(1,), (1,), (0, 0, 0, None)]
            for bad_rows in ([], [valid_rows[stage]] * 2, [()], [(1,) * (len(PROJECTIONS[stage]) + 1)]):
                with self.subTest(stage=stage, rows=bad_rows):
                    self.rows()
                    batches = [[row] for row in valid_rows]
                    batches[stage] = bad_rows
                    self.cursor.fetchmany.side_effect = batches
                    self.assert_probe_invalid(completed)
            for extra in (True, 0, 1, "", []):
                with self.subTest(stage=stage, extra_set=extra):
                    sets = [None] * 3
                    sets[stage] = extra
                    self.rows(nextsets=sets)
                    self.assert_probe_invalid(completed)

    def assert_probe_invalid(self, completed):
        self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
        self.assert_safe(self.run_probe(), "result-invalid", completed)
        self.assertEqual(self.cursor.execute.call_count, len(completed) + 1)
        self.cursor.close.assert_called_once_with()
        # connection is reused between subtests, but always closed each time.
        self.assertEqual(self.connection.close.call_count, self.connector.call_count)

    def test_connectivity_and_database_bit_types_and_mismatch_stop_before_metadata(self):
        for stage in (0, 1):
            for value in (True, False, None, "1", 1.0, -1, 2, 0):
                with self.subTest(stage=stage, value=value):
                    rows = [(1,), (1,), (0, 0, 0, None)]
                    rows[stage] = (value,)
                    self.rows(rows=rows)
                    self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
                    code = "target-mismatch" if stage == 1 and type(value) is int and value == 0 else "result-invalid"
                    self.assert_safe(self.run_probe(), code, ("connectivity",)[:stage])
                    self.assertEqual(self.cursor.execute.call_count, stage + 1)

    def test_metadata_counts_and_permission_reject_coercion_negative_overflow(self):
        for index in range(4):
            invalid = (True, False, -1, 2**63, 1.0, "1", None) if index < 3 else (
                True, False, -1, 2, 1.0, "1",
            )
            for value in invalid:
                with self.subTest(index=index, value=value):
                    metadata = [0, 0, 0, None]
                    metadata[index] = value
                    self.rows(rows=[(1,), (1,), tuple(metadata)])
                    self.assert_probe_invalid(("connectivity", "database-match"))

    def test_connect_failure_timeouts_and_cancellation_have_no_retry(self):
        for exc, code in (
            (RuntimeError(SECRET), "connect-failed"),
            (Exception("HYT00", SECRET), "timeout"), (Exception("HYT01", SECRET), "timeout"),
            (TimeoutError(SECRET), "timeout"), (KeyboardInterrupt(SECRET), "cancelled"),
            (CancelledError(SECRET), "cancelled"), (FutureCancelledError(SECRET), "cancelled"),
            (preflight.PreflightError("dependency-unavailable"), "dependency-unavailable"),
        ):
            with self.subTest(exception=type(exc).__name__):
                self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
                self.connector.reset_mock(side_effect=True)
                self.connector.side_effect = exc
                self.assert_safe(self.run_probe(), code)
                self.connector.assert_called_once()
        self.connection.cursor.assert_not_called()
        self.connection.close.assert_not_called()

    def test_probe_errors_cancellation_and_timeout_close_both_without_transaction(self):
        for stage in range(3):
            for exc, code in (
                (RuntimeError(SECRET), "probe-failed"),
                (Exception("HYT00", SECRET), "timeout"), (TimeoutError(SECRET), "timeout"),
                (KeyboardInterrupt(SECRET), "cancelled"),
                (CancelledError(SECRET), "cancelled"), (FutureCancelledError(SECRET), "cancelled"),
            ):
                with self.subTest(stage=stage, exception=type(exc).__name__):
                    self.rows()
                    self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
                    execute = self.cursor.execute.side_effect
                    count = 0

                    def failing_execute(sql, parameters):
                        nonlocal count
                        current = count
                        count += 1
                        if current == stage:
                            raise exc
                        return execute(sql, parameters)

                    self.cursor.execute.side_effect = failing_execute
                    self.assert_safe(self.run_probe(), code, ("connectivity", "database-match")[:stage])
                    self.cursor.close.assert_called_once_with()
                    self.assertEqual(self.connection.close.call_count, self.connector.call_count)
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_not_called()

    def test_cursor_acquisition_failure_still_closes_connection(self):
        self.connection.cursor.side_effect = RuntimeError(SECRET)
        self.assert_safe(self.run_probe(), "probe-failed")
        self.connection.close.assert_called_once_with()
        self.cursor.close.assert_not_called()

    def test_cleanup_failure_attempts_both_and_preserves_original_error(self):
        for cursor_error, connection_error in (
            (RuntimeError(SECRET), None), (None, CancelledError(SECRET)),
            (KeyboardInterrupt(SECRET), RuntimeError(SECRET)),
        ):
            for prior_error in (False, True):
                with self.subTest(cursor_error=type(cursor_error).__name__, prior_error=prior_error):
                    self.rows()
                    self.runner.side_effect = [encoded(ACCOUNT), encoded(TOKEN_RESPONSE)]
                    self.cursor.close.side_effect = cursor_error
                    self.connection.close.side_effect = connection_error
                    if prior_error:
                        self.cursor.execute.side_effect = RuntimeError(SECRET)
                    result = self.run_probe()
                    self.assert_safe(
                        result, "probe-failed" if prior_error else "cleanup-failed",
                        () if prior_error else ("connectivity", "database-match", "metadata-summary"),
                    )
                    self.cursor.close.assert_called_once_with()
                    self.assertEqual(self.connection.close.call_count, self.connector.call_count)

    def test_default_implementations_are_used_only_after_admission(self):
        with patch.object(preflight, "run_azure_cli", self.runner), patch.object(
            preflight, "connect_odbc", self.connector,
        ):
            self.assertTrue(self.run_probe(cli_runner=None, connector=None).success)
        self.assertEqual(self.runner.call_count, 2)
        self.connector.assert_called_once()

    def test_serialization_is_bounded_and_unknown_error_codes_are_closed(self):
        self.assertEqual(preflight.PreflightError(SECRET).code, "result-invalid")
        with self.assertRaises(preflight.PreflightError) as caught:
            replace(preflight.PreflightResult(False, "disabled"),
                    completed_probes=("x" * 4096,)).to_json()
        self.assertEqual(caught.exception.code, "result-invalid")


class OperatorOdbcTests(OfflineTests):
    def test_driver18_fixed_tls_token_packing_timeout_autocommit_no_pooling(self):
        self.driver.drivers.return_value = ["ODBC Driver 18 for SQL Server"]
        connection = preflight.connect_odbc(GovernmentDatabaseProfile(**PROFILE), TOKEN)
        self.assertIs(connection, self.driver.connect.return_value)
        self.assertIs(self.driver.pooling, False)
        token_bytes = TOKEN.encode("utf-16-le")
        self.driver.connect.assert_called_once_with(
            "Driver={ODBC Driver 18 for SQL Server};"
            f"Server=tcp:{HOST},1433;Database={DATABASE};"
            "Encrypt=yes;TrustServerCertificate=no;ConnectRetryCount=0;",
            attrs_before={1256: struct.pack("<I", len(token_bytes)) + token_bytes},
            timeout=10, autocommit=True,
        )
        self.driver.drivers.assert_called_once_with()

    def test_missing_driver_or_import_failure_is_dependency_unavailable(self):
        for available in ([], ["ODBC Driver 17 for SQL Server"]):
            with self.subTest(available=available):
                self.driver.drivers.return_value = available
                with self.assertRaises(preflight.PreflightError) as caught:
                    preflight.connect_odbc(GovernmentDatabaseProfile(**PROFILE), TOKEN)
                self.assertEqual(caught.exception.code, "dependency-unavailable")
        self.driver.drivers.side_effect = RuntimeError(SECRET)
        with self.assertRaises(preflight.PreflightError) as caught:
            preflight.connect_odbc(GovernmentDatabaseProfile(**PROFILE), TOKEN)
        self.assertEqual(str(caught.exception), "dependency-unavailable")
        with patch.dict(sys.modules, {"pyodbc": None}):
            with self.assertRaises(preflight.PreflightError) as caught:
                preflight.connect_odbc(GovernmentDatabaseProfile(**PROFILE), TOKEN)
            self.assertEqual(str(caught.exception), "dependency-unavailable")
        self.driver.connect.assert_not_called()


class OperatorCliCaptureTests(OfflineTests):
    def setUp(self):
        super().setUp()
        self.process = self.popen.return_value
        self.popen.side_effect = None
        self.process.wait.return_value = 0
        self.process.poll.return_value = 0
        self.selector = Mock()
        selector_type = self.enterContext(patch.object(preflight.selectors, "DefaultSelector"))
        selector_type.return_value.__enter__.return_value = self.selector
        self.selector.get_map.side_effect = [True, True, False]
        self.selector.select.return_value = [(Mock(), 1)]
        self.read = self.enterContext(patch.object(preflight.os, "read", side_effect=[b"{}", b""]))
        self.clock = self.enterContext(patch.object(preflight.time, "monotonic", return_value=100))
        self.argv = ("az", "account", "show", "--output", "json", "--only-show-errors")

    def test_bounded_subprocess_capture_no_shell_stderr_or_stdin_and_deadlines(self):
        self.assertEqual(preflight.run_azure_cli(self.argv), b"{}")
        self.popen.assert_called_once_with(
            self.argv, shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        self.assertEqual(self.selector.select.call_args_list, [call(10), call(10)])
        self.assertEqual(self.process.wait.call_args_list, [call(timeout=10), call(timeout=10)])
        self.assertEqual(self.read.call_args_list, [
            call(self.process.stdout.fileno(), 8192),
            call(self.process.stdout.fileno(), 8192),
        ])
        self.selector.unregister.assert_called_once_with(self.process.stdout)
        self.process.stdout.close.assert_called_once_with()
        self.process.kill.assert_not_called()

    def test_exact_output_limit_is_accepted_and_reads_are_bounded(self):
        self.read.side_effect = [b"x" * 8192] * 8 + [b""]
        self.selector.get_map.side_effect = [True] * 9 + [False]
        self.assertEqual(len(preflight.run_azure_cli(self.argv)), 65536)
        self.assertEqual(self.read.call_args.args[1], 1)
        self.process.stdout.close.assert_called_once_with()

    def test_overflow_timeout_nonzero_and_cancellation_kill_reap_close(self):
        for failure in ("overflow", "select-timeout", "deadline", "nonzero", "cancelled"):
            with self.subTest(failure=failure):
                self.process.reset_mock()
                self.process.poll.return_value = None
                self.process.wait.return_value = 0
                self.selector.get_map.side_effect = [True] * 10 + [False]
                self.selector.select.side_effect = None
                self.selector.select.return_value = [(Mock(), 1)]
                self.clock.side_effect = None
                self.clock.return_value = 100
                self.read.side_effect = [b"{}", b""]
                expected = ValueError
                if failure == "overflow":
                    self.read.side_effect = [b"x" * 8192] * 8 + [b"x"]
                elif failure == "select-timeout":
                    self.selector.select.return_value = []
                    expected = TimeoutError
                elif failure == "deadline":
                    self.clock.side_effect = [100, 111]
                    expected = TimeoutError
                elif failure == "nonzero":
                    self.selector.get_map.side_effect = [True, True, False]
                    self.process.wait.return_value = 1
                else:
                    self.selector.select.side_effect = CancelledError(SECRET)
                    expected = CancelledError
                with self.assertRaises(expected):
                    preflight.run_azure_cli(self.argv)
                self.process.kill.assert_called_once_with()
                self.assertEqual(self.process.wait.call_args, call(timeout=10))
                self.process.stdout.close.assert_called_once_with()
        self.assertEqual(self.popen.call_count, 5)


if __name__ == "__main__":
    unittest.main()
