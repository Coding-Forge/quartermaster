"""Offline packaging source contracts, not an image/native-feature qualification."""

from pathlib import Path
import re
import shlex
import unittest


ROOT = Path(__file__).resolve().parents[3]
DOCKERFILE = ROOT / "ontology/pilot/Dockerfile"


def docker_instructions(text):
    """Join Docker line continuations, retaining stage and COPY boundaries."""
    logical = ""
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        logical += line.strip()
        if logical.endswith("\\"):
            logical = logical[:-1] + " "
            continue
        yield logical
        logical = ""
    if logical:
        yield logical


class PilotContainerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DOCKERFILE.read_text()
        cls.instructions = list(docker_instructions(cls.text))

    def test_isolated_locked_build_does_not_import_hosted_requirements(self):
        # Images are owner-supplied digest-pinned build arguments, with executable
        # major/minor checks rather than mutable node:24/python:3.13 defaults.
        self.assertIn('process.versions.node.split', self.text)
        self.assertIn("sys.version_info[:2] == (3, 13)", self.text)
        for name in ("NODE_IMAGE", "PYTHON_IMAGE", "UV_IMAGE"):
            self.assertIn(f'case "${name}" in *@sha256:*)', self.text)
        self.assertIn("--locked", self.text)
        self.assertIn("cloud-pilot", self.text)
        self.assertRegex(self.text, r"\bnpm\s+ci\b")
        self.assertIn("build:pilot", self.text)
        self.assertNotIn("foundry/service/requirements", self.text)
        self.assertNotRegex(self.text, r"(?i)\bpip\s+install\s+-r\s+requirements")

    def test_runtime_has_native_driver_tls_nonroot_health_and_explicit_launcher(self):
        self.assertIn("msodbcsql18", self.text)
        self.assertIn("unixodbc", self.text.lower())
        self.assertIn("ca-certificates", self.text)
        stages = [i for i, line in enumerate(self.instructions)
                  if line.upper().startswith("FROM ")]
        self.assertGreaterEqual(len(stages), 2)
        runtime = self.instructions[stages[-1]:]
        users = [shlex.split(line)[1] for line in runtime if line.upper().startswith("USER ")]
        self.assertTrue(users, "Final runtime stage must select a nonroot user")
        self.assertNotIn(users[-1].split(":")[0], ("root", "0"))
        self.assertTrue(any("cloud_pilot.py" in line for line in runtime
                            if line.upper().startswith(("CMD ", "ENTRYPOINT "))))
        self.assertIn("ONTOLOGY_PILOT_ENABLED=false", self.text)
        # Public health/no-SQL behavior is exercised through the HTTP factory,
        # not inferred from whether Docker chooses to add HEALTHCHECK metadata.

    def test_no_whole_repository_or_credential_paths_are_copied_into_image(self):
        for line in self.instructions:
            if not line.upper().startswith(("COPY ", "ADD ")):
                continue
            with self.subTest(instruction=line):
                if line.upper().startswith("ADD "):
                    self.assertIn(
                        "https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb",
                        line,
                    )
                    self.assertIn('sha256sum -c -', self.text)
                    self.assertIn("MS_REPOSITORY_DEB_SHA256", self.text)
                    continue
                tokens = shlex.split(line)[1:]
                tokens = [token for token in tokens if not token.startswith("--")]
                self.assertGreaterEqual(len(tokens), 2)
                for source in tokens[:-1]:
                    self.assertNotIn(source.rstrip("/"), (".", "ontology", "foundry"))
                    self.assertNotRegex(
                        source,
                        r"(?:^|/)(?:\.local|\.git|node_modules|fixtures|tests|"
                        r"planning_sdk|authority_foundation)(?:/|$)",
                    )
                    self.assertNotRegex(source, r"(?i)\.(?:pem|pfx|p12|key|local\.json)$")
                self.assertNotIn("web/dist/", line, "Only the isolated pilot assets belong here")


if __name__ == "__main__":
    unittest.main()
