"""Real /questions -> admitted reader -> bounded SQL boundary, mocked transports only."""

from contextlib import contextmanager
import asyncio
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
import json
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
import pyodbc

from delegated_identity import Caller
from exploration import ExplorationSettings
from hosted import Settings, create_app
from source_catalog import (
    AdmittedSourceArtifactReader, AdmittedSourceSession, SourceCatalogConfiguration,
    SourceRegistration, SourceSqlProfile, delegated_source_connection, read_target_artifact,
)
from source_catalog_contract import validate_source_artifact
from source_dependencies import DependencySlice, FIELDS, SourceAdmissionError
from test_hosted import AUDIENCE, CLIENT, OTHER, TENANT, USER
from test_source_catalog_contract import mock_pin, source_artifact_document
from test_source_dependencies import captured_description, captured_fact, captured_row


class HostedSourceCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.row = captured_row()
        self.artifact = validate_source_artifact(json.dumps(source_artifact_document()).encode())
        self.pin = replace(mock_pin(), artifact_sha256=self.artifact.artifact_sha256)
        # All registrations, endpoint profiles, OIDs and pins are MOCK trust/config,
        # not claims that these targets/users/permissions have been observed live.
        self.registration = SourceRegistration(
            "mock-registration",
            SourceSqlProfile("mock-target.high-database.fabric.microsoft.us", "mock-target", "catalog_target"),
            SourceSqlProfile("mock-source.high-datawarehouse.fabric.microsoft.us", "mock-source", "source_warehouse"),
            self.pin, "mock-source",
            DependencySlice("dbo", "qm_gold_exposure_evidence", (self.row["SupplierId"],),
                            (self.row["ProgramId"],), self.row["AsOfDate"].isoformat()),
        )
        self.configuration = SourceCatalogConfiguration(
            (self.registration,), {USER: ("mock-registration",)},
        )
        self.settings = Settings(
            TENANT, AUDIENCE, (CLIENT,),
            {USER: [self.row["ProgramId"]], OTHER: [self.row["ProgramId"]]},
            web_client_id=CLIENT, source_catalog_enabled=True,
        )
        self.keys = Mock()
        self.keys.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        self.target_cursor = Mock()
        self.target_cursor.description = [(field,) for field in (
            "artifact_id", "artifact_version", "artifact_sha256", "canonical_bytes",
        )]
        self.target_cursor.fetchmany.return_value = [(
            self.artifact.artifact_id, self.artifact.artifact_version,
            self.artifact.artifact_sha256, self.artifact.canonical_bytes,
        )]
        self.source_cursor = Mock()
        self.source_cursor.description = captured_description()
        self.source_cursor.fetchmany.return_value = [tuple(self.row[field] for field in FIELDS)]
        self.target = Mock()
        self.target.cursor.return_value = self.target_cursor
        self.source = Mock()
        self.source.cursor.return_value = self.source_cursor
        self.connections = []
        self.sessions = []

        @contextmanager
        def connection_factory(caller, chat, profile):
            self.connections.append((caller, chat, profile))
            yield self.target if profile.endpoint_kind == "catalog_target" else self.source

        def factory(settings, caller):
            session = AdmittedSourceSession(
                settings, caller, configuration_provider=lambda: self.configuration,
                artifact_reader=AdmittedSourceArtifactReader(read_target_artifact),
                connection_factory=connection_factory,
            )
            self.sessions.append(session)
            return session

        self.factory = Mock(side_effect=factory)
        self.router = Mock(return_value="source_catalog:mock-registration")
        self.model = Mock(return_value=json.dumps({
            "outcome": "plan", "registration_id": "mock-registration",
            "operation": "supplier_dependencies", "supplier_id": self.row["SupplierId"],
            "message": None,
        }))
        self.legacy = Mock(side_effect=AssertionError("Source denial must not fall back to Gold."))
        self.explore_patch = patch("hosted.explore_question", side_effect=AssertionError("No Explore fallback."))
        self.explore = self.explore_patch.start()
        self.addCleanup(self.explore_patch.stop)
        self.app = create_app(
            self.settings, signing_keys=self.keys, answer_question=self.legacy,
            source_catalog_factory=self.factory, source_model=self.model, question_router=self.router,
        )
        self.client = TestClient(self.app)

    def headers(self, subject=USER):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0", "aud": AUDIENCE,
            "tid": TENANT, "oid": subject, "azp": CLIENT, "scp": "access_as_user",
            "ver": "2.0", "iat": now - 60, "nbf": now - 60, "exp": now + 3600,
        }
        return {"Authorization": "Bearer " + jwt.encode(claims, self.key, algorithm="RS256")}

    def post(self, **fields):
        return self.client.post("/questions", headers=self.headers(), json={
            "question": f"Show recorded dependencies for {self.row['SupplierId']}.", **fields,
        })

    def test_default_off_preserves_legacy_ask_and_never_opens_source_registry(self):
        legacy = Mock(return_value={"answer": "Legacy mock handler response", "tool_result": None})
        app = create_app(
            replace(
                self.settings, source_catalog_enabled=False,
                program_policies={
                    subject: policy.allowed_program_ids
                    for subject, policy in self.settings.program_policies.items()
                },
            ),
            signing_keys=self.keys, answer_question=legacy,
            source_catalog_factory=self.factory, source_model=self.model, question_router=self.router,
        )
        client = TestClient(app)
        self.assertNotIn("question_routing", client.get("/web-config").json())
        self.assertEqual(client.post("/questions", headers=self.headers(), json={
            "question": "Recorded dependencies",
        }).status_code, 404)
        self.assertEqual(client.post("/ask", headers=self.headers(), json={
            "question": "Legacy question",
        }).status_code, 200)
        legacy.assert_called_once()
        self.factory.assert_not_called()
        self.model.assert_not_called()

    def test_authenticated_on_path_checks_real_target_pin_and_source_facts_with_same_caller(self):
        def blocking_key_lookup(_token):
            # Synchronous signing-key lookup must run in a worker, not the ASGI loop.
            with self.assertRaises(RuntimeError):
                asyncio.get_running_loop()
            return SimpleNamespace(key=self.key.public_key())

        self.keys.get_signing_key_from_jwt.side_effect = blocking_key_lookup
        headers = self.headers()
        response = self.client.post("/questions", headers=headers, json={
            "question": f"Show recorded dependencies for {self.row['SupplierId']}.",
        })
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["routing"]["workflow"], "source_catalog")
        self.assertEqual(result["tool_result"]["facts"], [captured_fact()])
        self.assertEqual(result["tool_result"]["provenance"]["pin"], self.pin.to_dict())
        self.assertEqual(result["tool_result"]["provenance"]["catalog_status"], "draft")
        self.assertIs(result["tool_result"]["schedule_impact_calculated"], False)
        self.assertEqual(
            {profile.endpoint_kind for _, _, profile in self.connections},
            {"catalog_target", "source_warehouse"},
        )
        for caller, _, _ in self.connections:
            self.assertEqual(caller.object_id, USER)
            self.assertEqual(caller.assertion, headers["Authorization"].removeprefix("Bearer "))
        self.source_cursor.execute.assert_called_once()
        self.source_cursor.fetchmany.assert_called_once_with(201)
        target_statement, *target_parameters = self.target_cursor.execute.call_args.args
        self.assertIn("[ontology_i2].[SourceCatalogArtifact]", target_statement)
        self.assertIn("[artifact_id] = ? AND [artifact_version] = ?", target_statement)
        self.assertEqual(target_parameters, [self.pin.artifact_id, self.pin.artifact_version])
        self.model.assert_called_once()
        _, payload, _ = self.model.call_args.args
        self.assertNotIn(headers["Authorization"].removeprefix("Bearer "), payload)
        self.assertNotIn("high-database", payload)
        self.assertNotIn("high-datawarehouse", payload)
        self.assertNotIn("bom_quantity", json.loads(payload)["source_context"])
        self.assertTrue(all(session.closed for session in self.sessions))
        self.legacy.assert_not_called()
        self.explore.assert_not_called()

    def test_authentication_program_policy_and_oid_registry_admission_cannot_be_overridden(self):
        self.assertEqual(self.client.post("/questions", json={"question": "Dependencies"}).status_code, 401)
        self.factory.assert_not_called()
        for extra in (
            {"oid": USER}, {"pin": self.pin.to_dict()}, {"sql": "mock SQL not executable"},
            {"source_registry_id": "mock-source-registry"},
        ):
            with self.subTest(extra=extra):
                self.assertEqual(self.post(**extra).status_code, 422)
        self.factory.assert_not_called()
        # Same program policy, different validated OID: no inherited source admission.
        session = AdmittedSourceSession(
            self.settings, Caller(OTHER, "mock-assertion"),
            configuration_provider=lambda: self.configuration,
            artifact_reader=Mock(),
            connection_factory=Mock(side_effect=AssertionError("Unadmitted SQL access.")),
        )
        self.assertEqual(session.discover_sources(), ())
        with self.assertRaises(SourceAdmissionError):
            session.get_source_context(self.registration.registration_id)
        session.close()
        self.model.assert_not_called()
        self.assertEqual(self.connections, [])

    def test_admission_change_or_missing_exact_artifact_after_planning_withholds_answer_without_retry(self):
        for revoke in ("admission", "artifact"):
            with self.subTest(revoke=revoke):
                original_configuration = self.configuration
                original_rows = self.target_cursor.fetchmany.return_value
                self.connections.clear()
                self.model.reset_mock(side_effect=True)
                plan = self.model.return_value

                def change_after_plan(*args):
                    if revoke == "admission":
                        self.configuration = SourceCatalogConfiguration(
                            (self.registration,), {OTHER: ("mock-registration",)},
                        )
                    else:
                        self.target_cursor.fetchmany.return_value = []
                    return plan

                self.model.side_effect = change_after_plan
                response = self.post()
                self.assertEqual(response.status_code, 409)
                self.assertNotIn("tool_result", response.json())
                self.assertNotIn(self.row["BOMId"], response.text)
                self.assertEqual(self.model.call_count, 1)
                self.assertFalse(any(
                    profile.endpoint_kind == "source_warehouse" for _, _, profile in self.connections
                ))
                self.assertTrue(self.sessions[-1].closed)
                self.configuration = original_configuration
                self.target_cursor.fetchmany.return_value = original_rows
        self.legacy.assert_not_called()
        self.explore.assert_not_called()

    def test_source_denial_and_actual_row_replay_overflow_do_not_retry_or_fall_back(self):
        self.source_cursor.execute.side_effect = pyodbc.Error("42000", "mock denied (229)")
        denied = self.post()
        self.assertEqual(denied.status_code, 403)
        self.assertNotIn("mock denied", denied.text)
        self.source_cursor.execute.assert_called_once()
        self.source_cursor.execute.reset_mock(side_effect=True)
        # Replay of identical captured row, not newly generated operational rows.
        self.source_cursor.fetchmany.return_value *= 201
        overflow = self.post()
        self.assertGreaterEqual(overflow.status_code, 400)
        self.assertNotIn("tool_result", overflow.json())
        self.source_cursor.execute.assert_called_once()
        self.assertTrue(all(session.closed for session in self.sessions))
        self.legacy.assert_not_called()
        self.explore.assert_not_called()

    def test_both_government_profiles_use_only_caller_certificate_obo_and_cleanup(self):
        caller = Caller(USER, "mock-user-assertion")
        chat = object()
        certificate = object()
        loader = Mock(return_value=certificate)
        exchange = Mock(return_value="mock-delegated-sql-token")
        connector = Mock()
        for profile in (self.registration.target, self.registration.source):
            with self.subTest(kind=profile.endpoint_kind):
                connector.reset_mock()
                connection = connector.return_value
                with delegated_source_connection(
                    caller, chat, profile, certificate_loader=loader,
                    token_exchange=exchange, connector=connector,
                ) as returned:
                    self.assertIs(returned, connection)
                exchange.assert_called_with(caller, chat, certificate)
                sql_connection_string = connector.call_args.args[0]
                self.assertIn(profile.server, sql_connection_string)
                self.assertIn("Encrypt=yes;TrustServerCertificate=no", sql_connection_string)
                self.assertNotIn(caller.assertion, sql_connection_string)
                token = "mock-delegated-sql-token".encode("utf-16-le")
                self.assertEqual(connector.call_args.kwargs["attrs_before"], {
                    1256: struct.pack("<I", len(token)) + token,
                })
                connector.assert_called_once()
        connector.reset_mock()
        exchange.side_effect = RuntimeError("mock OBO denied")
        with self.assertRaises(RuntimeError):
            with delegated_source_connection(
                caller, chat, self.registration.source, certificate_loader=loader,
                token_exchange=exchange, connector=connector,
            ):
                self.fail("Denied OBO must not return a SQL connection.")
        connector.assert_not_called()
        with self.assertRaises(ValueError):
            SourceSqlProfile(self.registration.source.server, "mock", "catalog_target")

    def test_source_guidance_and_catalogenabled_legacy_explore_preserve_null_tool_result(self):
        for outcome, expected in (("clarify", "clarification"), ("unsupported", "unsupported")):
            with self.subTest(outcome=outcome):
                self.model.return_value = json.dumps({
                    "outcome": outcome, "registration_id": None, "operation": None,
                    "supplier_id": None, "message": "Mock model guidance, not checked evidence.",
                })
                response = self.post()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["status"], expected)
                self.assertEqual(response.json()["routing"]["workflow"], "source_catalog")
                self.assertIsNone(response.json()["tool_result"])
        self.source_cursor.execute.assert_not_called()
        # Explicit MOCK Explore settings/outcomes; no operational records are invented.
        exploration = ExplorationSettings(
            TENANT, AUDIENCE, "mock-explore.high-datawarehouse.fabric.microsoft.us", "mock-explore",
            "https://mock.vault.usgovcloudapi.net/secrets/certificate/" + "a" * 32,
            (USER,), ("mock_view",),
        )
        self.router.return_value = "exploration"
        settings = replace(
            self.settings, exploration=exploration, exploration_model_deployment="mock-model",
            program_policies={
                subject: policy.allowed_program_ids
                for subject, policy in self.settings.program_policies.items()
            },
        )
        client = TestClient(create_app(
            settings, signing_keys=self.keys, answer_question=self.legacy,
            source_catalog_factory=self.factory, source_model=self.model, question_router=self.router,
        ))
        self.explore.side_effect = None
        self.model.reset_mock()
        for status in ("answered", "clarification"):
            self.explore.return_value = {
                "status": status, "answer": "Mock collaborator outcome, not a source observation.",
                "evidence": None,
            }
            response = client.post("/questions", headers=self.headers(), json={
                "question": "Show recorded fields.",
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["routing"]["workflow"], "exploration")
            self.assertIn("tool_result", response.json())
            self.assertIsNone(response.json()["tool_result"])
        self.model.assert_not_called()
        self.source_cursor.execute.assert_not_called()
        self.legacy.assert_not_called()


if __name__ == "__main__":
    unittest.main()
