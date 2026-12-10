from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import jwt

import delegated_sql_poc as poc


TENANT = "11111111-1111-4111-8111-111111111111"
API = "22222222-2222-4222-8222-222222222222"
CLIENT = "33333333-3333-4333-8333-333333333333"
USER = "44444444-4444-4444-8444-444444444444"
OTHER = "55555555-5555-4555-8555-555555555555"


class DelegatedSqlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.settings = poc.Settings(
            TENANT, API, CLIENT, (USER,),
            "synthetic.high-datawarehouse.fabric.microsoft.us", "synthetic",
            Path("certificate.pem"), Path("key.pem"),
        )
        self.keys = Mock()
        self.keys.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        pooling = patch.object(poc.pyodbc, "pooling", poc.pyodbc.pooling)
        pooling.start()
        self.addCleanup(pooling.stop)

    def token(self, *, key=None, **changes):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": API, "tid": TENANT, "oid": USER, "azp": CLIENT,
            "scp": "access_as_user", "ver": "2.0",
            "iat": now - 60, "nbf": now - 60, "exp": now + 3600,
        } | changes
        return jwt.encode(claims, key or self.key, algorithm="RS256")

    @patch("delegated_sql_poc.msal.ConfidentialClientApplication")
    def test_only_validated_approved_delegated_callers_can_be_exchanged(self, factory):
        valid = self.token()
        caller = poc.validate_assertion(valid, self.settings, self.keys)
        self.assertEqual(caller.object_id, USER)
        self.assertNotIn(valid, repr(caller))
        invalid = [
            self.token(aud=OTHER), self.token(azp=OTHER), self.token(tid=OTHER),
            self.token(iss=f"https://login.microsoftonline.com/{TENANT}/v2.0"),
            self.token(exp=1), self.token(scp="unrelated"), self.token(ver="1.0"),
            self.token(oid=OTHER), self.token(oid="invalid"), self.token(scp=None),
            self.token(aud=[API]), self.token(key=self.other_key),
            "", "x" * 16385,
        ]
        for token in invalid:
            with self.subTest(token_length=len(token)), self.assertRaises(poc.ProbeError):
                poc.validate_assertion(token, self.settings, self.keys)
        factory.assert_not_called()

    @patch("delegated_sql_poc.msal.ConfidentialClientApplication")
    def test_obo_has_fixed_government_scope_and_isolated_cache_per_user(self, factory):
        factory.return_value.acquire_token_on_behalf_of.return_value = {
            "access_token": "sql-token", "token_type": "Bearer",
        }
        credential = {"private_key": "private-key", "thumbprint": "synthetic"}
        for user in (USER, OTHER):
            self.assertEqual(
                poc.exchange_token(poc.Caller(user, f"assertion-{user}"), self.settings, credential),
                "sql-token",
            )
        self.assertEqual(factory.call_count, 2)
        first, second = factory.call_args_list
        self.assertEqual(first.args, (API,))
        self.assertEqual(first.kwargs["authority"], f"https://login.microsoftonline.us/{TENANT}")
        self.assertEqual(first.kwargs["client_credential"], credential)
        self.assertIsNot(first.kwargs["token_cache"], second.kwargs["token_cache"])
        self.assertEqual(factory.return_value.acquire_token_on_behalf_of.call_args.kwargs, {
            "user_assertion": f"assertion-{OTHER}", "scopes": [poc.SQL_SCOPE],
        })

    @patch("delegated_sql_poc.read_sql_identity_and_evidence")
    @patch("delegated_sql_poc.msal.ConfidentialClientApplication")
    @patch("delegated_sql_poc.validate_assertion")
    @patch("delegated_sql_poc.acquire_access_token", return_value="incoming-token")
    @patch("delegated_sql_poc.certificate_credential", return_value={})
    def test_delegation_failures_never_reach_sql_or_leak_tokens(self, cert, acquire, validate, factory, sql):
        validate.return_value = poc.Caller(USER, "incoming-token")
        for result in (
            {"error": "invalid_grant", "error_description": "sensitive-detail incoming-token"},
            {"error": "invalid_client", "error_description": "private-key"},
            {"access_token": "", "token_type": "Bearer"},
            {"access_token": "sql-token", "token_type": "unexpected"},
        ):
            factory.return_value.acquire_token_on_behalf_of.return_value = result
            with self.subTest(result=result), redirect_stdout(StringIO()):
                with self.assertRaises(poc.ProbeError) as caught:
                    poc.run_probe(self.settings)
            self.assertNotIn("sensitive-detail", str(caught.exception))
            self.assertNotIn("incoming-token", str(caught.exception))
            self.assertNotIn("private-key", str(caught.exception))
        sql.assert_not_called()

    @patch("delegated_sql_poc.exchange_token")
    @patch("delegated_sql_poc.acquire_access_token", return_value="invalid-token")
    @patch("delegated_sql_poc.certificate_credential", return_value={})
    def test_invalid_incoming_assertion_never_reaches_obo(self, cert, acquire, exchange):
        with redirect_stdout(StringIO()), self.assertRaises(poc.ProbeError):
            poc.run_probe(self.settings)
        exchange.assert_not_called()

    @patch("delegated_sql_poc.read_sql_identity_and_evidence")
    @patch("delegated_sql_poc.exchange_token", return_value="sql-token")
    @patch("delegated_sql_poc.validate_assertion")
    @patch("delegated_sql_poc.acquire_access_token", return_value="incoming-token")
    @patch("delegated_sql_poc.certificate_credential", return_value={})
    def test_sql_failure_reports_no_fallback_without_backend_details(self, cert, acquire, validate, exchange, sql):
        validate.return_value = poc.Caller(USER, "incoming-token")
        for error, expected in (
            (RuntimeError("sql-token incoming-token sensitive-endpoint"), "Delegated SQL probe failed."),
            (poc.pyodbc.Error("28000", "sql-token incoming-token sensitive-endpoint (18456)"), "sqlstate=28000, native_codes=18456"),
            (poc.pyodbc.Error("sql-token", "incoming-token sensitive-endpoint"), "sqlstate=unknown, native_codes=none"),
        ):
            sql.side_effect = error
            output = StringIO()
            with self.subTest(error_type=type(error).__name__), patch.dict(poc.os.environ), redirect_stdout(output):
                with self.assertRaises(poc.ProbeError) as caught:
                    poc.run_probe(self.settings)
            self.assertIn(expected, str(caught.exception))
            self.assertIn("no identity fallback", str(caught.exception))
            for secret in ("sql-token", "incoming-token", "sensitive-endpoint"):
                self.assertNotIn(secret, output.getvalue() + str(caught.exception))
        self.assertEqual(sql.call_count, 3)
        sql.assert_called_with("sql-token", restricted_view=False)
        acquire.assert_called_with(TENANT, CLIENT, API)

    @patch("delegated_sql_poc.connect_with_token")
    def test_fixed_queries_use_only_user_token_and_close_every_connection(self, connect):
        connections = [Mock(), Mock()]
        connect.side_effect = connections
        for index, connection in enumerate(connections):
            cursor = connection.cursor.return_value
            cursor.fetchone.return_value = (f"synthetic-login-{index}", f"synthetic-user-{index}")
            cursor.fetchmany.return_value = [("DEMO-PROG-001", 4)]
            result = poc.read_sql_identity_and_evidence(f"sql-token-{index}")
            self.assertEqual(result["synthetic_program_counts"], [
                {"program_id": "DEMO-PROG-001", "evidence_rows": 4},
            ])
            self.assertEqual(cursor.execute.call_args_list, [
                unittest.mock.call(poc.IDENTITY_QUERY),
                unittest.mock.call(poc.EVIDENCE_QUERY, poc.SNAPSHOT),
            ])
            self.assertFalse(poc.pyodbc.pooling)
            self.assertEqual(connection.timeout, 15)
            cursor.close.assert_called_once()
            connection.close.assert_called_once()
        self.assertEqual(connect.call_args_list, [
            unittest.mock.call("sql-token-0"), unittest.mock.call("sql-token-1"),
        ])

    @patch("delegated_sql_poc.connect_with_token")
    def test_query_errors_and_invalid_evidence_close_resources(self, connect):
        connection = connect.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = ("synthetic-login", "synthetic-user")
        for rows in ([("DEMO-PROG-001", 1)] * 11, [("not-synthetic", 1)], [("DEMO-PROG-001", -1)]):
            cursor.fetchmany.return_value = rows
            with self.subTest(rows=rows), self.assertRaises(poc.ProbeError):
                poc.read_sql_identity_and_evidence("sql-token")
        cursor.execute.side_effect = RuntimeError("sensitive SQL details")
        with self.assertRaises(RuntimeError):
            poc.read_sql_identity_and_evidence("sql-token")
        self.assertEqual(connection.close.call_count, 4)
        self.assertEqual(cursor.close.call_count, 4)

    @patch("delegated_sql_poc.connect_with_token")
    def test_restricted_view_requires_program_001_and_real_table_permission_denial(self, connect):
        connection = connect.return_value
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = ("synthetic-user", "synthetic-user")
        cursor.fetchmany.return_value = [("DEMO-PROG-001", 4)]
        for code in (229, 373):
            cursor.execute.side_effect = [
                None, None, poc.pyodbc.Error("42000", f"sensitive table detail ({code})"),
            ]
            result = poc.read_sql_identity_and_evidence("sql-token", restricted_view=True)
            self.assertEqual(result["direct_table_access"], "denied")
            self.assertEqual(result["source"], "dbo.qm_poc_program_001_exposure")
        for failure in (None, poc.pyodbc.Error("08S01", "network failure (373)"), poc.pyodbc.Error("HYT00", "timeout")):
            cursor.execute.side_effect = [None, None, failure]
            with self.subTest(failure_type=type(failure).__name__), self.assertRaises((poc.ProbeError, poc.pyodbc.Error)):
                poc.read_sql_identity_and_evidence("sql-token", restricted_view=True)
        cursor.execute.side_effect = None
        for rows in ([], [("DEMO-PROG-002", 4)], [("DEMO-PROG-001", 0)]):
            cursor.fetchmany.return_value = rows
            with self.subTest(rows=rows), self.assertRaises(poc.ProbeError):
                poc.read_sql_identity_and_evidence("sql-token", restricted_view=True)
        self.assertEqual(connection.close.call_count, 8)
        self.assertEqual(cursor.close.call_count, 8)

    def test_certificate_requires_owner_only_matching_unexpired_key(self):
        with TemporaryDirectory() as directory:
            directory = Path(directory)
            key_path = directory / "key.pem"
            cert_path = directory / "certificate.pem"
            key_path.write_bytes(self.key.private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ))
            key_path.chmod(0o600)
            subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-probe")])
            now = datetime.now(timezone.utc)
            def write_certificate(key, start, end):
                cert = (
                    x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                    .public_key(key.public_key()).serial_number(x509.random_serial_number())
                    .not_valid_before(start).not_valid_after(end).sign(self.key, hashes.SHA256())
                )
                cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            write_certificate(self.key, now - timedelta(minutes=1), now + timedelta(days=1))
            settings = replace(self.settings, certificate_path=cert_path, private_key_path=key_path)
            self.assertIn("private_key", poc.certificate_credential(settings))
            key_path.chmod(0o644)
            with self.assertRaises(poc.ProbeError):
                poc.certificate_credential(settings)
            key_path.chmod(0o600)
            for key, start, end in (
                (self.other_key, now - timedelta(minutes=1), now + timedelta(days=1)),
                (self.key, now - timedelta(days=2), now - timedelta(days=1)),
            ):
                write_certificate(key, start, end)
                with self.assertRaises(poc.ProbeError):
                    poc.certificate_credential(settings)

    @patch("delegated_sql_poc.Settings.load")
    @patch("delegated_sql_poc.run_probe", side_effect=poc.ProbeError("Delegated SQL probe failed."))
    def test_cli_errors_are_sanitized_and_nonzero(self, run, load):
        output, errors = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = poc.main(["--config", "synthetic.local.json"])
        self.assertEqual(code, 1)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(errors.getvalue(), "Delegated SQL probe failed.\n")

    def test_private_configuration_resolves_key_paths_and_rejects_non_government_targets(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "probe.local.json"
            data = {
                "tenant_id": TENANT, "api_client_id": API, "native_client_id": CLIENT,
                "allowed_user_ids": [USER],
                "sql_server": self.settings.sql_server, "sql_database": "synthetic",
                "certificate_path": "certificate.pem", "private_key_path": "key.pem",
            }
            config.write_text(json.dumps(data))
            loaded = poc.Settings.load(config)
            self.assertEqual(loaded.private_key_path, config.parent / "key.pem")
            for updates in (
                {"sql_server": "commercial.database.windows.net"},
                {"allowed_user_ids": []}, {"native_client_id": API},
            ):
                with self.subTest(updates=updates), self.assertRaises(ValueError):
                    replace(self.settings, **updates)


if __name__ == "__main__":
    unittest.main()
