from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from async_planning import PlanningLimits
from planning_sdk.adapter import PlannerSettings
from planning_sdk import qualification
from planning_sdk.qualification import (
    QualificationError, draft_qualification_manifest, load_qualification_manifest, validate_qualification,
)


_ENDPOINT = "https://synthetic-foundry.services.ai.azure.us/api/projects/synthetic-project"
TARGET = {
    "model_name": "synthetic-model", "model_version": "synthetic-version-1",
    "deployment_type": "synthetic-government-type", "region": "synthetic-government-region",
    "upgrade_policy": "synthetic-fixed-policy", "credential_profile_ref": "synthetic-credential-profile",
    "token_counter_ref": "synthetic-counter-v1",
}


def mock_qualification(settings, *, limits=None, now=None):
    now = datetime.now(timezone.utc) if now is None else now
    document = draft_qualification_manifest(settings, TARGET, limits=limits)
    document.update(status="mock-verified", review={
        "reviewed_at": (now - timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": (now + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        "test_report_ref": "synthetic-mocked-tests",
        "synthetic_corpus_ref": document["profile"]["acceptance_corpus_ref"],
        "boundary_review_ref": "synthetic-local-only-review",
    })
    return document


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("CLI is forbidden")))
        self.now = datetime(2030, 1, 2, tzinfo=timezone.utc)
        self.settings = PlannerSettings(
            enabled=True, project_endpoint=_ENDPOINT, deployment="synthetic-planner",
            auth_mode="government-developer", approved_project_endpoints=frozenset({_ENDPOINT}),
        )
        self.manifest = mock_qualification(self.settings, now=self.now)

    def validate(self, document=None, **changes):
        return validate_qualification(
            self.manifest if document is None else document,
            changes.pop("settings", self.settings), changes.pop("target", TARGET),
            **({"now": self.now} | changes),
        )

    def test_explicit_json_round_trip_does_not_promote_a_draft_or_mutate_the_record(self):
        draft = draft_qualification_manifest(self.settings, TARGET)
        with self.assertRaises(QualificationError):
            self.validate(draft)
        before = deepcopy(self.manifest)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-qualification.json"
            path.write_text(json.dumps(self.manifest), encoding="utf-8")
            loaded = load_qualification_manifest(path)
            self.validate(loaded)
            self.assertEqual(loaded, before)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), before)
        self.assertEqual(self.manifest, before)
        self.assertEqual(draft["status"], "draft")
        self.assertIsNone(draft["review"])

    def test_missing_unknown_live_claims_and_incomplete_mock_evidence_are_rejected(self):
        invalid = [None, [], {}, {**self.manifest, "approved": True}]
        for field in self.manifest:
            document = deepcopy(self.manifest)
            del document[field]
            invalid.append(document)
        for field, value in (
            ("status", "live-qualified"), ("scope", "live-inference"), ("schema_version", "2.0.0"), ("review", None),
        ):
            invalid.append({**self.manifest, field: value})
        for field in self.manifest["review"]:
            document = deepcopy(self.manifest)
            del document["review"][field]
            invalid.append(document)
        for reference in ("", " ", "synthetic-reference\n", "https://example.invalid/approval?secret=value"):
            document = deepcopy(self.manifest)
            document["review"]["test_report_ref"] = reference
            invalid.append(document)
        document = deepcopy(self.manifest)
        document["review"]["approver"] = "not-a-supported-field"
        invalid.append(document)
        for document in invalid:
            with self.subTest(document=document), self.assertRaises(QualificationError):
                validate_qualification(document, self.settings, TARGET, now=self.now)

    def test_configuration_target_and_limits_changes_require_a_new_record(self):
        other_endpoint = _ENDPOINT.replace("synthetic-project", "other-project")
        for settings in (
            replace(self.settings, deployment="other-model-alias"),
            replace(self.settings, auth_mode="managed-identity"),
            replace(self.settings, project_endpoint=other_endpoint, approved_project_endpoints=frozenset({other_endpoint})),
        ):
            with self.subTest(settings=settings), self.assertRaises(QualificationError):
                self.validate(settings=settings)
        for field in TARGET:
            with self.subTest(target_field=field), self.assertRaises(QualificationError):
                self.validate(target={**TARGET, field: "changed-declaration"})
        for limits in (
            PlanningLimits(connect_seconds=1), PlanningLimits(read_seconds=2), PlanningLimits(overall_seconds=3),
        ):
            with self.subTest(limits=limits), self.assertRaises(QualificationError):
                self.validate(limits=limits)
        forged = deepcopy(self.manifest)
        forged["profile"]["limits"]["max_input_tokens"] += 1
        with self.assertRaises(QualificationError):
            self.validate(forged)
        forged = deepcopy(self.manifest)
        forged["profile"]["unexpected"] = True
        with self.assertRaises(QualificationError):
            self.validate(forged)

    def test_dependency_prompt_wire_and_implementation_drift_invalidate_the_record(self):
        original_read = Path.read_bytes
        for change in (
            patch("planning_sdk.qualification.version", return_value="changed-sdk-version"),
            patch("planning_sdk.qualification._INSTRUCTIONS", "Changed prompt"),
            patch("planning_sdk.qualification._INSTRUCTIONS_VERSION", "changed-wire-version"),
            patch("planning_sdk.qualification.wire_schema", return_value={"type": "string"}),
            patch("planning_sdk.qualification.PROJECT_API_VERSION", "changed-project-api"),
            patch("planning_sdk.qualification.RESPONSES_API_VERSION", "changed-responses-api"),
            patch("planning_sdk.qualification.corpus_reference", return_value="changed-corpus-reference"),
            patch.object(Path, "read_bytes", lambda path: original_read(path) + b"\n# changed"),
        ):
            with self.subTest(change=change), change, self.assertRaises(QualificationError):
                self.validate()
        document = deepcopy(self.manifest)
        document["review"]["synthetic_corpus_ref"] = "unbound-corpus-label"
        with self.assertRaises(QualificationError):
            self.validate(document)
        with patch("planning_sdk.qualification.version", side_effect=qualification.PackageNotFoundError):
            with self.assertRaises(QualificationError):
                self.validate()
        with patch.object(Path, "read_bytes", side_effect=OSError("sensitive path")):
            with self.assertRaises(QualificationError) as caught:
                self.validate()
            self.assertNotIn("sensitive", str(caught.exception))

    def test_review_clock_rejects_future_expired_invalid_and_naive_times(self):
        for now in (
            self.now - timedelta(days=2), self.now + timedelta(days=1), self.now + timedelta(days=2),
            self.now.replace(tzinfo=None), "not-a-clock",
        ):
            with self.subTest(now=now), self.assertRaises(QualificationError):
                self.validate(now=now)
        for timestamp in ("not-a-date", "2030-01-03T00:00:00", "2030-99-99T00:00:00Z"):
            document = deepcopy(self.manifest)
            document["review"]["expires_at"] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaises(QualificationError):
                self.validate(document)
        document = deepcopy(self.manifest)
        document["review"]["expires_at"] = document["review"]["reviewed_at"]
        with self.assertRaises(QualificationError):
            self.validate(document)

    def test_explicit_loader_rejects_duplicates_nonfinite_oversized_and_unavailable_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-qualification.json"
            for encoded in (
                b'{"status":"draft","status":"mock-verified"}',
                b'{"secret":NaN}', b'{"secret":Infinity}', b'{"secret":',
                b"x" * (64 * 1024 + 1), b'"\xff"',
            ):
                path.write_bytes(encoded)
                with self.subTest(encoded=encoded[:30]), self.assertRaises(QualificationError) as caught:
                    load_qualification_manifest(path)
                self.assertNotIn("secret", str(caught.exception))
            with self.assertRaises(QualificationError):
                load_qualification_manifest(Path(directory) / "missing.json")
        for target in (None, {}, {**TARGET, "tenant_secret": "not-supported"}):
            with self.subTest(target=target), self.assertRaises(QualificationError):
                draft_qualification_manifest(self.settings, target)


if __name__ == "__main__":
    unittest.main()
