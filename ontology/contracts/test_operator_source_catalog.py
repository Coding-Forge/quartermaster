"""Offline contract tests for the explicit local operator source reader.

The CLI and ODBC boundary are injected fakes. No live identity, endpoint,
database, or on-disk ontology/.local content is used by these tests.
"""

import contextlib
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters import operator_sql_preflight as preflight
from adapters import operator_source_binding as source_binding
from adapters.sql_profile import GovernmentDatabaseProfile
import operator_source_catalog as reader
import source_catalog_importer as importer


TABLES = (
    "Address", "Customer", "CustomerAddress", "Product", "ProductCategory",
    "ProductDescription", "ProductModelProductDescription",
    "SalesOrderDetail", "SalesOrderHeader",
)
TENANT_ID = "aaaaaaaa-1111-4111-8111-111111111111"
SUBSCRIPTION_ID = "bbbbbbbb-2222-4222-8222-222222222222"
TOKEN = "synthetic-memory-only-token"
OPAQUE_HOST = (
    "opaque-" + hashlib.sha256(b"non-endpoint synthetic binding").hexdigest()[:16]
    + ".high-datawarehouse.fabric.microsoft.us"
)


def valid_binding():
    profile = source_binding.SourceDatabaseProfile(
        host=OPAQUE_HOST,
        database="ingots",
        source_id="saleslt-mirror",
        authority="https://login.microsoftonline.us",
        scope="https://database.usgovcloudapi.net/.default",
        encrypt=True,
        trust_server_certificate=False,
        hostname_validation=True,
    )
    return source_binding.SourceOperatorBinding(
        profile=profile,
        allowlist=frozenset({(OPAQUE_HOST, "ingots", "saleslt-mirror")}),
        expected_tenant_id=TENANT_ID,
        expected_subscription_id=SUBSCRIPTION_ID,
    )


def _column_rows():
    rows = []
    for table in TABLES:
        names = {
            "Address": ("Id", "RegionId", "AddressCode"),
            "CustomerAddress": ("Id", "AddressId", "AddressRegionId"),
        }.get(table, ("Id",))
        rows.extend(
            (table, ordinal, name, "int", 0, 4, 10, 0, None)
            for ordinal, name in enumerate(names, start=1)
        )
    return tuple(rows)


def _key_rows(*, omit=False, zero_primary_keys=False):
    if omit:
        return ()
    rows = []
    for table in TABLES:
        if not zero_primary_keys:
            columns = ("Id", "RegionId") if table == "Address" else ("Id",)
            rows.extend(
                (table, 1, "PK_" + table, 1, ordinal, column, 0, 0)
                for ordinal, column in enumerate(columns, start=1)
            )
    rows.append(("Address", 2, "UQ_AddressCode", 0, 1, "AddressCode", 0, 0))
    return tuple(rows)


def _foreign_key_rows(*, omit=False, zero_primary_keys=False):
    if omit:
        return ()
    if zero_primary_keys:
        return ()
    return (
        ("CustomerAddress", "FK_CustomerAddress_Address", 1, "AddressId",
         "SalesLT", "Address", "PK_Address", 1, "Id", 0, 0),
        ("CustomerAddress", "FK_CustomerAddress_Address", 2, "AddressRegionId",
         "SalesLT", "Address", "PK_Address", 1, "RegionId", 0, 0),
    )


class FakeCursor:
    def __init__(self, *, options=None):
        self.options = options or {}
        self.executed = []
        self.current = ()
        self.offset = 0
        self.closed = False
        self.count_results = []

    def execute(self, sql):
        self.executed.append(sql)
        options = self.options
        if sql == reader._DATABASE_SQL:
            database = "anotherdb" if options.get("database_mismatch") else "ingots"
            self.current = ((database.encode("utf-16-le"),),)
        elif sql == reader._COUNTS_SQL:
            rows = []
            for table in TABLES:
                if options.get("zero_primary_keys"):
                    keys = 1 if table == "Address" else 0
                else:
                    keys = 2 if table == "Address" else 1
                foreign_keys = (
                    1 if table == "CustomerAddress"
                    and not options.get("zero_primary_keys") else 0
                )
                rows.append((table, keys, foreign_keys, 0))
            if options.get("missing_count"):
                rows.pop()
            if options.get("outside_fk"):
                rows[0] = (rows[0][0], rows[0][1], rows[0][2], 1)
            if options.get("change_second_count") and self.count_results:
                table, keys, foreign_keys, outside = rows[0]
                rows[0] = (table, keys + 1, foreign_keys, outside)
            self.current = tuple(rows)
            self.count_results.append(self.current)
        elif sql == importer._VISIBILITY_SQL:
            self.current = ((0 if options.get("visibility_denied") else 1,),)
        elif sql == importer._INVENTORY_SQL:
            names = TABLES[:-1] if options.get("missing_object") else TABLES
            object_type = options.get("inventory_type", "U")
            self.current = tuple((name, object_type) for name in names)
        elif sql == importer._COLUMNS_SQL:
            self.current = _column_rows()
        elif sql == importer._KEYS_SQL:
            self.current = _key_rows(
                omit=options.get("missing_keys", False),
                zero_primary_keys=options.get("zero_primary_keys", False),
            )
        elif sql == importer._EXCLUDED_KEYS_SQL:
            self.current = options.get("excluded_keys", ())
        elif sql == reader._LOCAL_EXCLUDED_FK_SQL:
            self.current = options.get("excluded_foreign_keys", ())
        elif sql == reader._LOCAL_FK_SQL:
            self.current = _foreign_key_rows(
                omit=options.get("missing_foreign_keys", False),
                zero_primary_keys=options.get("zero_primary_keys", False),
            )
        else:
            raise AssertionError("unapproved fake SQL statement")
        if options.get("read_error_sql") == sql:
            raise OSError("synthetic catalog read failure")
        if options.get("overflow_sql") == sql:
            self.current = tuple(self.current) + (("overflow",),)
        self.offset = 0
        return self

    def fetchmany(self, size):
        batch = self.current[self.offset:self.offset + size]
        self.offset += len(batch)
        return batch

    def nextset(self):
        return None

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.timeout = None
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeRun:
    def __init__(self, *, cloud="AzureUSGovernment", account=None, token_response=None):
        self.cloud = cloud
        self.account = account or {
            "environmentName": "AzureUSGovernment",
            "tenantId": TENANT_ID,
            "id": SUBSCRIPTION_ID,
            "user": {"type": "user"},
        }
        self.token_response = token_response or {
            "tenant": TENANT_ID,
            "subscription": SUBSCRIPTION_ID,
            "tokenType": "Bearer",
            "accessToken": TOKEN,
        }
        self.calls = []

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[:3] == ("az", "cloud", "show"):
            return json.dumps({"name": self.cloud}).encode()
        if argv[:3] == ("az", "account", "show"):
            return json.dumps(self.account).encode()
        if argv[:3] == ("az", "account", "get-access-token"):
            return json.dumps(self.token_response).encode()
        raise AssertionError("unexpected CLI operation")


class OperatorSourceCaptureTests(unittest.TestCase):
    def run_capture(self, *, options=None, cloud="AzureUSGovernment", binding=None):
        cursor = FakeCursor(options=options)
        connection = FakeConnection(cursor)
        cli = FakeRun(cloud=cloud)
        connector_calls = []

        def connector(profile, token):
            connector_calls.append((profile, token))
            return connection

        result = reader.capture(
            enabled=True,
            binding=valid_binding() if binding is None else binding,
            cli_runner=cli,
            connector=connector,
        )
        return result, cursor, connection, cli, connector_calls

    def assert_reader_error(self, code, **kwargs):
        with self.assertRaises(reader.OperatorSourceError) as caught:
            self.run_capture(**kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_default_off_and_missing_binding_fail_before_cli_or_odbc(self):
        cli = Mock(side_effect=AssertionError("CLI must not run"))
        connector = Mock(side_effect=AssertionError("ODBC must not connect"))
        with self.assertRaises(reader.OperatorSourceError) as disabled:
            reader.capture(cli_runner=cli, connector=connector)
        self.assertEqual(disabled.exception.code, "SOURCE_READER_DISABLED")
        with self.assertRaises(reader.OperatorSourceError) as absent:
            reader.capture(enabled=True, cli_runner=cli, connector=connector)
        self.assertEqual(absent.exception.code, "SOURCE_ENDPOINT_BINDING_ABSENT")
        cli.assert_not_called()
        connector.assert_not_called()

    def test_nonstandard_profiles_fail_before_cli_or_odbc(self):
        base = valid_binding()

        class ProfileSubclass(source_binding.SourceDatabaseProfile):
            pass

        duck_validate = Mock()
        profiles = (
            SimpleNamespace(**vars(base.profile), validate=duck_validate),
            ProfileSubclass(**{
                "host": base.profile.host, "database": base.profile.database,
                "source_id": base.profile.source_id,
                "authority": base.profile.authority, "scope": base.profile.scope,
                "encrypt": base.profile.encrypt,
                "trust_server_certificate": base.profile.trust_server_certificate,
                "hostname_validation": base.profile.hostname_validation,
            }),
        )
        for profile in profiles:
            with self.subTest(profile_type=type(profile).__name__):
                binding = source_binding.SourceOperatorBinding(
                    profile, base.allowlist, TENANT_ID, SUBSCRIPTION_ID,
                )
                cli = Mock(side_effect=AssertionError("CLI must not run"))
                connector = Mock(side_effect=AssertionError("ODBC must not connect"))
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    reader.capture(
                        enabled=True, binding=binding, cli_runner=cli,
                        connector=connector,
                    )
                self.assertEqual(caught.exception.code, "SOURCE_ENDPOINT_BINDING_INVALID")
                self.assertEqual(str(caught.exception), "SOURCE_ENDPOINT_BINDING_INVALID")
                cli.assert_not_called()
                connector.assert_not_called()
                duck_validate.assert_not_called()

    def test_binding_is_exact_immutable_allowlist_and_ingots_only(self):
        base = valid_binding()
        bad_bindings = (
            source_binding.SourceOperatorBinding(
                base.profile, frozenset({
                    (OPAQUE_HOST, "ingots", "saleslt-mirror"),
                    ("opaque-other.high-datawarehouse.fabric.microsoft.us",
                     "ingots", "saleslt-mirror"),
                }), TENANT_ID, SUBSCRIPTION_ID,
            ),
            source_binding.SourceOperatorBinding(
                base.profile, frozenset({(OPAQUE_HOST, "another-db", "saleslt-mirror")}),
                TENANT_ID, SUBSCRIPTION_ID,
            ),
            source_binding.SourceOperatorBinding(
                source_binding.SourceDatabaseProfile(
                    host=OPAQUE_HOST, database="otherdb", source_id="saleslt-mirror",
                    authority="https://login.microsoftonline.us",
                    scope="https://database.usgovcloudapi.net/.default",
                    encrypt=True, trust_server_certificate=False,
                    hostname_validation=True,
                ),
                frozenset({(OPAQUE_HOST, "otherdb", "saleslt-mirror")}),
                TENANT_ID, SUBSCRIPTION_ID,
            ),
        )
        for binding in bad_bindings:
            with self.subTest(binding=repr(binding)):
                cli = Mock()
                connector = Mock()
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    reader.capture(
                        enabled=True, binding=binding, cli_runner=cli,
                        connector=connector,
                    )
                self.assertEqual(caught.exception.code, "SOURCE_ENDPOINT_BINDING_INVALID")
                cli.assert_not_called()
                connector.assert_not_called()

    def test_mismatched_or_unsafe_source_binding_never_reaches_identity_or_odbc(self):
        base = valid_binding()
        high_database = "synthetic.high-database.fabric.microsoft.us"
        variants = {
            "host mismatch": replace(
                base, allowlist=frozenset({
                    ("other.high-datawarehouse.fabric.microsoft.us", "ingots", "saleslt-mirror"),
                }),
            ),
            "matching target host": replace(
                base, profile=replace(base.profile, host=high_database),
                allowlist=frozenset({(high_database, "ingots", "saleslt-mirror")}),
            ),
            "certificate bypass": replace(
                base, profile=replace(base.profile, trust_server_certificate=True),
            ),
            "hostname validation disabled": replace(
                base, profile=replace(base.profile, hostname_validation=False),
            ),
        }
        for description, binding in variants.items():
            with self.subTest(description=description):
                cli = Mock()
                connector = Mock()
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    reader.capture(
                        enabled=True, binding=binding, cli_runner=cli, connector=connector,
                    )
                self.assertEqual(caught.exception.code, "SOURCE_ENDPOINT_BINDING_INVALID")
                cli.assert_not_called()
                connector.assert_not_called()

    def test_non_government_cloud_fails_before_identity_or_odbc(self):
        cli = FakeRun(cloud="AzureCloud")
        connector = Mock()
        with self.assertRaises(reader.OperatorSourceError) as caught:
            reader.capture(
                enabled=True, binding=valid_binding(), cli_runner=cli,
                connector=connector,
            )
        self.assertEqual(caught.exception.code, "SOURCE_GOVERNMENT_CLOUD_REQUIRED")
        self.assertEqual(len(cli.calls), 1)
        connector.assert_not_called()

    def test_exact_government_user_tenant_and_subscription_context_precedes_odbc(self):
        wrong_account_contexts = (
            {"environmentName": "AzureCloud"},
            {"tenantId": "cccccccc-3333-4333-8333-333333333333"},
            {"id": "dddddddd-4444-4444-8444-444444444444"},
            {"user": {"type": "servicePrincipal"}},
        )
        for changes in wrong_account_contexts:
            account = {
                "environmentName": "AzureUSGovernment",
                "tenantId": TENANT_ID,
                "id": SUBSCRIPTION_ID,
                "user": {"type": "user"},
            }
            account.update(changes)
            with self.subTest(account=account):
                cli = FakeRun(account=account)
                connector = Mock(side_effect=AssertionError("ODBC must not connect"))
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    reader.capture(
                        enabled=True, binding=valid_binding(), cli_runner=cli,
                        connector=connector,
                    )
                self.assertEqual(caught.exception.code, "SOURCE_CAPTURE_FAILED")
                self.assertEqual(len(cli.calls), 2)  # cloud and account; no token request
                connector.assert_not_called()

        for field, value in (
            ("tenant", "cccccccc-3333-4333-8333-333333333333"),
            ("subscription", "dddddddd-4444-4444-8444-444444444444"),
        ):
            token_response = {
                "tenant": TENANT_ID, "subscription": SUBSCRIPTION_ID,
                "tokenType": "Bearer", "accessToken": TOKEN,
            }
            token_response[field] = value
            with self.subTest(token_context=token_response):
                cli = FakeRun(token_response=token_response)
                connector = Mock(side_effect=AssertionError("ODBC must not connect"))
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    reader.capture(
                        enabled=True, binding=valid_binding(), cli_runner=cli,
                        connector=connector,
                    )
                self.assertEqual(caught.exception.code, "SOURCE_CAPTURE_FAILED")
                self.assertEqual(len(cli.calls), 3)
                connector.assert_not_called()

    def test_target_binding_cannot_enter_source_capture(self):
        target_profile = GovernmentDatabaseProfile(
            host="synthetic.high-database.fabric.microsoft.us",
            database="SyntheticDatabase",
            authority="https://login.microsoftonline.us",
            scope="https://database.usgovcloudapi.net/.default",
            encrypt=True, trust_server_certificate=False, hostname_validation=True,
        )
        target_binding = preflight.OperatorConfig(
            profile=target_profile,
            allowlist=frozenset({(target_profile.host, target_profile.database)}),
            expected_tenant_id=TENANT_ID,
            expected_subscription_id=SUBSCRIPTION_ID,
        )
        cli = Mock(side_effect=AssertionError("CLI must not run for target binding"))
        connector = Mock(side_effect=AssertionError("ODBC must not connect"))
        with self.assertRaises(reader.OperatorSourceError) as caught:
            reader.capture(
                enabled=True, binding=target_binding, cli_runner=cli,
                connector=connector,
            )
        self.assertEqual(caught.exception.code, "SOURCE_ENDPOINT_BINDING_INVALID")
        cli.assert_not_called()
        connector.assert_not_called()

    def test_success_captures_only_fixed_metadata_and_sanitized_provenance(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
            patch.object(reader.os, "open", side_effect=AssertionError(
                "capture must not write files",
            )),
        ):
            result, cursor, connection, cli, connector_calls = self.run_capture()

        document = json.loads(result.document)
        objects = {item["object_name"]: item for item in document["objects"]}
        self.assertEqual(document["completeness"], "complete")
        self.assertEqual(set(objects), set(TABLES))
        self.assertEqual(document["capture_method"], "protected-system-catalog-read")
        self.assertEqual(objects["Address"]["primary_keys"][0]["columns"],
                         ["Id", "RegionId"])
        self.assertEqual(objects["Address"]["unique_keys"][0]["columns"],
                         ["AddressCode"])
        foreign = objects["CustomerAddress"]["foreign_keys"][0]
        self.assertEqual(foreign["source_columns"], ["AddressId", "AddressRegionId"])
        self.assertEqual(foreign["target_columns"], ["Id", "RegionId"])
        self.assertEqual(foreign["target_object_ref"], objects["Address"]["object_ref"])
        self.assertEqual(
            foreign["target_constraint_ref"]["value"],
            objects["Address"]["primary_keys"][0]["constraint_ref"]["value"],
        )
        self.assertFalse(any(
            name.casefold() in {"passwordhash", "passwordsalt"}
            for item in document["objects"] for name in
            [column["name"] for column in item["columns"]]
        ))

        expected_queries = set(reader._QUERIES.values())
        self.assertEqual(len(reader._QUERIES), 9)
        self.assertEqual(set(reader._QUERIES), {
            importer._VISIBILITY_SQL, importer._INVENTORY_SQL,
            importer._COLUMNS_SQL, importer._KEYS_SQL,
            importer._EXCLUDED_KEYS_SQL, importer._EXCLUDED_FOREIGN_KEYS_SQL,
            importer._FOREIGN_KEYS_SQL, reader._DATABASE_SQL, reader._COUNTS_SQL,
        })
        self.assertEqual(set(reader._QUERIES.values()), {
            importer._VISIBILITY_SQL, importer._INVENTORY_SQL,
            importer._COLUMNS_SQL, importer._KEYS_SQL,
            importer._EXCLUDED_KEYS_SQL, reader._LOCAL_EXCLUDED_FK_SQL,
            reader._LOCAL_FK_SQL, reader._DATABASE_SQL, reader._COUNTS_SQL,
        })
        self.assertEqual(len(cursor.executed), len(expected_queries) + 1)
        self.assertEqual(set(cursor.executed), expected_queries)
        self.assertEqual(cursor.executed.count(reader._COUNTS_SQL), 2)
        for sql in cursor.executed:
            self.assertNotIn("SELECT *", sql.upper())
            self.assertTrue(
                "sys." in sql.lower() or "db_name()" in sql.lower(),
                "reader SQL should be limited to fixed system catalogs/database identity",
            )
        columns_query = next(sql for sql in cursor.executed if "sys.columns" in sql)
        keys_query = next(sql for sql in cursor.executed if "i.is_primary_key" in sql)
        for excluded_name in ("PasswordHash", "PasswordSalt"):
            self.assertIn(excluded_name, columns_query)
            self.assertIn(excluded_name, keys_query)
        self.assertEqual(len(cli.calls), 3)
        self.assertEqual(
            cli.calls[0],
            ("az", "cloud", "show", "--output", "json", "--only-show-errors"),
        )
        self.assertEqual(connector_calls, [(valid_binding().profile, TOKEN)])
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)
        self.assertEqual(connection.timeout, 5)

        self.assertEqual(result.source_alias, "saleslt-mirror")
        self.assertEqual(result.source_fingerprint,
                         hashlib.sha256(b"saleslt-mirror").hexdigest())
        self.assertEqual(result.capture_sha256, hashlib.sha256(result.document).hexdigest())
        self.assertEqual(result.query_sha256, hashlib.sha256(
            "\n".join(sorted(reader._QUERIES.values())).encode("utf-8")
        ).hexdigest())
        exposed = (
            result.document.decode("utf-8") + repr(result) + stdout.getvalue()
            + stderr.getvalue()
        )
        for protected in (TOKEN, OPAQUE_HOST, TENANT_ID, SUBSCRIPTION_ID):
            self.assertNotIn(protected, exposed)

    def test_all_nine_objects_accept_complete_zero_primary_key_inventory(self):
        result, _, _, _, _ = self.run_capture(options={"zero_primary_keys": True})
        document = json.loads(result.document)
        objects = {item["object_name"]: item for item in document["objects"]}

        self.assertEqual(document["completeness"], "complete")
        self.assertEqual(set(objects), set(TABLES))
        for name, item in objects.items():
            with self.subTest(object_name=name):
                self.assertEqual(item["primary_keys"], [])
                self.assertEqual(item["primary_key_capture_state"], "complete")
                self.assertEqual(item["unique_key_capture_state"], "complete")
                self.assertEqual(item["foreign_key_capture_state"], "complete")
                self.assertEqual(item["completeness"], "complete")

    def test_pk_free_table_may_have_a_declared_unique_key(self):
        result, _, _, _, _ = self.run_capture(options={"zero_primary_keys": True})
        document = json.loads(result.document)
        address = next(
            item for item in document["objects"] if item["object_name"] == "Address"
        )

        self.assertEqual(address["primary_keys"], [])
        self.assertEqual(address["primary_key_capture_state"], "complete")
        self.assertEqual(len(address["unique_keys"]), 1)
        self.assertEqual(address["unique_keys"][0]["columns"], ["AddressCode"])
        self.assertEqual(address["unique_keys"][0]["declaration_state"], "declared")

    def test_composite_primary_key_and_foreign_key_success_remains(self):
        result, _, _, _, _ = self.run_capture()
        document = json.loads(result.document)
        objects = {item["object_name"]: item for item in document["objects"]}
        address = objects["Address"]
        customer_address = objects["CustomerAddress"]

        self.assertEqual(address["primary_keys"][0]["columns"], ["Id", "RegionId"])
        foreign = customer_address["foreign_keys"][0]
        self.assertEqual(foreign["source_columns"], ["AddressId", "AddressRegionId"])
        self.assertEqual(foreign["target_columns"], ["Id", "RegionId"])
        self.assertEqual(foreign["target_object_ref"], address["object_ref"])
        self.assertEqual(
            foreign["target_constraint_ref"],
            address["primary_keys"][0]["constraint_ref"],
        )

    def test_noncomplete_capture_and_constraint_states_fail_closed(self):
        original_capture = reader._capture_saleslt_metadata

        def capture_with_change(change):
            def mutate(*args, **kwargs):
                document = json.loads(original_capture(*args, **kwargs))
                change(document)
                return importer.canonical_json_bytes(document)
            return mutate

        mutations = (
            ("partial object completeness", lambda document: document["objects"][0].update(
                completeness="partial",
            )),
            ("partial primary-key state", lambda document: document["objects"][0].update(
                primary_key_capture_state="partial",
            )),
            ("unknown unique-key state", lambda document: document["objects"][0].update(
                unique_key_capture_state="unknown",
            )),
            ("unknown foreign-key state", lambda document: document["objects"][0].update(
                foreign_key_capture_state="unknown",
            )),
            ("partial capture completeness", lambda document: document.update(
                completeness="partial",
            )),
        )
        for description, change in mutations:
            with self.subTest(description=description), patch.object(
                reader, "_capture_saleslt_metadata", side_effect=capture_with_change(change),
            ):
                self.assert_reader_error("SOURCE_CATALOG_INCOMPLETE")

    def test_more_than_one_primary_key_fails_closed(self):
        original_capture = reader._capture_saleslt_metadata

        def duplicate_primary_key(*args, **kwargs):
            document = json.loads(original_capture(*args, **kwargs))
            address = next(
                item for item in document["objects"]
                if item["object_name"] == "Address"
            )
            address["primary_keys"].append(address["unique_keys"].pop())
            return importer.canonical_json_bytes(document)

        with patch.object(
            reader, "_capture_saleslt_metadata", side_effect=duplicate_primary_key,
        ):
            self.assert_reader_error("SOURCE_CATALOG_INCOMPLETE")

    def test_reader_refuses_arbitrary_queries_values_and_limits(self):
        cursor = Mock()
        session = reader._Session(cursor)
        for sql, values, limit in (
            ("SELECT * FROM SalesLT.Customer", (), 10),
            (reader._DATABASE_SQL + " -- widened", (), 1),
            (reader._DATABASE_SQL, ("ingots",), 1),
            (reader._DATABASE_SQL, (), True),
            (reader._DATABASE_SQL, (), 0),
        ):
            with self.subTest(sql=sql[:30], values=values, limit=limit):
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    session.fetch(sql, values, max_rows=limit)
                self.assertEqual(caught.exception.code, "SOURCE_QUERY_DENIED")
        cursor.execute.assert_not_called()

    def test_database_mismatch_and_visibility_or_missing_facts_fail_closed(self):
        for options, code in (
            ({"database_mismatch": True}, "SOURCE_DATABASE_MISMATCH"),
            ({"visibility_denied": True}, "SOURCE_CATALOG_VISIBILITY_UNQUALIFIED"),
            ({"missing_object": True}, "SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW"),
            ({"missing_count": True}, "SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW"),
            ({"missing_keys": True}, "SOURCE_CATALOG_INCOMPLETE"),
            ({"missing_foreign_keys": True}, "SOURCE_CATALOG_INCOMPLETE"),
            ({"excluded_keys": (("Address", 1),)}, "SOURCE_CATALOG_INCOMPLETE"),
            ({"excluded_foreign_keys": (("CustomerAddress", 1),)},
             "SOURCE_CATALOG_INCOMPLETE"),
            ({"outside_fk": True}, "SOURCE_FOREIGN_KEY_TARGET_OUTSIDE_SCOPE"),
            ({"overflow_sql": reader._DATABASE_SQL},
             "SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW"),
            ({"overflow_sql": reader._COUNTS_SQL},
             "SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW"),
            ({"read_error_sql": importer._COLUMNS_SQL},
             "SOURCE_CATALOG_QUERY_FAILED"),
        ):
            with self.subTest(options=options):
                cli = FakeRun()
                connector_calls = []
                cursor = FakeCursor(options=options)
                connection = FakeConnection(cursor)
                with self.assertRaises(reader.OperatorSourceError) as caught:
                    reader.capture(
                        enabled=True, binding=valid_binding(), cli_runner=cli,
                        connector=lambda profile, token: (
                            connector_calls.append((profile, token)) or connection
                        ),
                    )
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn(TOKEN, str(caught.exception))
                self.assertEqual(len(connector_calls), 1)
                self.assertTrue(connection.rolled_back)
                self.assertTrue(connection.closed)

    def test_live_capture_accepts_padded_user_inventory_type_and_rejects_non_user_types(self):
        result, _, _, _, _ = self.run_capture(options={"inventory_type": "U "})
        document = json.loads(result.document)
        self.assertEqual(document["completeness"], "complete")
        self.assertEqual(
            {item["object_name"] for item in document["objects"]}, set(TABLES),
        )

        for object_type in ("V ", "S "):
            with self.subTest(object_type=object_type):
                self.assert_reader_error(
                    "SOURCE_CATALOG_SCOPE_MISMATCH",
                    options={"inventory_type": object_type},
                )

    def test_changed_catalog_counts_fail_closed_and_cleanup(self):
        cursor = FakeCursor(options={"change_second_count": True})
        connection = FakeConnection(cursor)
        cli = FakeRun()
        connector = Mock(return_value=connection)
        with self.assertRaises(reader.OperatorSourceError) as caught:
            reader.capture(
                enabled=True, binding=valid_binding(), cli_runner=cli,
                connector=connector,
            )
        self.assertEqual(caught.exception.code, "SOURCE_CATALOG_CHANGED")
        self.assertEqual(str(caught.exception), "SOURCE_CATALOG_CHANGED")
        self.assertEqual(len(cursor.count_results), 2)
        before, after = cursor.count_results
        self.assertEqual(after[0], (before[0][0], before[0][1] + 1,
                                    before[0][2], before[0][3]))
        self.assertEqual(after[1:], before[1:])
        count_positions = [
            index for index, sql in enumerate(cursor.executed)
            if sql == reader._COUNTS_SQL
        ]
        self.assertEqual(len(count_positions), 2)
        self.assertIn(
            importer._COLUMNS_SQL,
            cursor.executed[count_positions[0] + 1:count_positions[1]],
        )
        connector.assert_called_once_with(valid_binding().profile, TOKEN)
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)

    def test_cli_token_is_never_returned_or_logged_and_cli_is_not_obo(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            result, _, _, cli, connector_calls = self.run_capture()
        self.assertEqual(connector_calls[0][1], TOKEN)
        self.assertEqual(
            cli.calls[2][:3], ("az", "account", "get-access-token"),
        )
        self.assertNotIn("obo", " ".join(cli.calls[2]).lower())
        for exposed in (
            result.document.decode("utf-8"), repr(result),
            stdout.getvalue(), stderr.getvalue(),
        ):
            self.assertNotIn(TOKEN, exposed)
            self.assertNotIn(TENANT_ID, exposed)
            self.assertNotIn(SUBSCRIPTION_ID, exposed)

    def test_unexpected_connector_diagnostic_is_replaced_with_fixed_code(self):
        secret_diagnostic = "private fake diagnostic " + TOKEN
        cli = FakeRun()
        with self.assertRaises(reader.OperatorSourceError) as caught:
            reader.capture(
                enabled=True, binding=valid_binding(), cli_runner=cli,
                connector=Mock(side_effect=RuntimeError(secret_diagnostic)),
            )
        self.assertEqual(caught.exception.code, "SOURCE_CAPTURE_FAILED")
        self.assertNotIn(secret_diagnostic, str(caught.exception))
        self.assertNotIn(TOKEN, str(caught.exception))


class OperatorCaptureStorageTests(unittest.TestCase):
    """Exercise storage policy through fake file-descriptor collaborators only."""

    CAPTURE_ID = "12345678-1234-4234-8234-123456789abc"

    def synthetic_result(self):
        document = json.dumps({"capture_id": self.CAPTURE_ID}).encode()
        return reader.LocalCapture(
            document=document,
            source_alias="saleslt-mirror",
            source_fingerprint="a" * 64,
            capture_sha256=hashlib.sha256(document).hexdigest(),
            query_sha256="b" * 64,
        )

    def patch_fake_fs(self, *, mode=None, fail_write_at=None):
        calls = []
        writes = []
        unlinks = []
        fd_sequence = iter((10, 11, 12, 13))

        class FakePath:
            def __init__(self, value):
                self.value = value

            def absolute(self):
                return self

            @property
            def parent(self):
                return self

        def fake_open(path, flags, *args, **kwargs):
            calls.append((path, flags, args, kwargs))
            return next(fd_sequence)

        def fake_write(fd, data):
            writes.append((fd, bytes(data)))
            if fail_write_at == len(writes):
                raise OSError("synthetic write failure")
            return len(data)

        file_mode = stat.S_IFDIR | (0o700 if mode is None else mode)
        stack = contextlib.ExitStack()
        stack.enter_context(patch.object(reader, "Path", FakePath))
        stack.enter_context(patch.object(reader.os, "open", side_effect=fake_open))
        stack.enter_context(patch.object(
            reader.os, "fstat",
            return_value=SimpleNamespace(st_uid=os.geteuid(), st_mode=file_mode),
        ))
        stack.enter_context(patch.object(reader.os, "write", side_effect=fake_write))
        stack.enter_context(patch.object(reader.os, "unlink", side_effect=lambda *a, **k:
                                         unlinks.append((a, k))))
        stack.enter_context(patch.object(reader.os, "fsync"))
        stack.enter_context(patch.object(reader.os, "close"))
        return stack, calls, writes, unlinks

    def test_private_ignored_destination_uses_exclusive_nofollow_restricted_files(self):
        stack, calls, writes, _ = self.patch_fake_fs()
        with stack:
            returned = reader._store_capture(self.synthetic_result())
        self.assertEqual(returned, self.CAPTURE_ID)
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[1][0], ".local")
        self.assertTrue(calls[0][1] & os.O_NOFOLLOW)
        self.assertTrue(calls[1][1] & os.O_NOFOLLOW)
        self.assertEqual([entry[0] for entry in calls[2:]], [
            f"source-capture-{self.CAPTURE_ID}.json",
            f"source-capture-{self.CAPTURE_ID}.evidence.json",
        ])
        for _, flags, args, kwargs in calls[2:]:
            self.assertEqual(flags & (os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW),
                             os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW)
            self.assertEqual(args, (0o600,))
            self.assertEqual(kwargs, {"dir_fd": 11})
        self.assertTrue(all(b"TOKEN" not in data for _, data in writes))
        evidence = b"".join(data for fd, data in writes if fd == 13)
        self.assertIn(b'"fact_origin":"source-observed"', evidence)
        self.assertIn(b'"source_alias":"saleslt-mirror"', evidence)
        for forbidden in (OPAQUE_HOST.encode(), TENANT_ID.encode(),
                          SUBSCRIPTION_ID.encode(), TOKEN.encode()):
            self.assertNotIn(forbidden, evidence)

    def test_storage_rejects_non_private_directory_and_removes_partial_output(self):
        stack, calls, _, unlinks = self.patch_fake_fs(mode=0o755)
        with stack:
            with self.assertRaises(reader.OperatorSourceError) as caught:
                reader._store_capture(self.synthetic_result())
        self.assertEqual(caught.exception.code, "SOURCE_CAPTURE_STORAGE_FAILED")
        self.assertEqual(len(calls), 2)
        self.assertEqual(unlinks, [])

        stack, calls, _, unlinks = self.patch_fake_fs(fail_write_at=2)
        with stack:
            with self.assertRaises(reader.OperatorSourceError) as caught:
                reader._store_capture(self.synthetic_result())
        self.assertEqual(caught.exception.code, "SOURCE_CAPTURE_STORAGE_FAILED")
        self.assertEqual(len(calls), 4)
        self.assertEqual(
            [args[0] for args, _ in unlinks],
            [f"source-capture-{self.CAPTURE_ID}.json",
             f"source-capture-{self.CAPTURE_ID}.evidence.json"],
        )


if __name__ == "__main__":
    unittest.main()
