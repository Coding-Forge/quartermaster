import os
from pathlib import Path
import shlex
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from build_image import ROOT, build, create_context


class ImageBuildTests(unittest.TestCase):
    def test_context_contains_runtime_but_no_operator_files_or_test_artifacts(self):
        with TemporaryDirectory() as directory:
            target = Path(directory)
            create_context(ROOT, target)
            self.assertTrue((target / "foundry/service/web/src/material.js").is_file())
            self.assertTrue((target / "foundry/tools/material_readiness.py").is_file())
            self.assertTrue((target / "foundry/service/delegated_probe.py").is_file())
            self.assertTrue((target / "foundry/service/delegated_identity.py").is_file())
            self.assertTrue((target / "foundry/service/delegated_chat.py").is_file())
            self.assertEqual(
                (target / "images/quartermaster-icon.png").read_bytes(),
                (ROOT / "images/quartermaster-icon.png").read_bytes(),
            )
            self.assertTrue((target / "images/quartermaster-favicon/quartermaster-favicon-32.png").is_file())
            self.assertFalse((target / ".git").exists())
            self.assertFalse((target / "foundry/service/web/node_modules").exists())
            self.assertFalse((target / "foundry/service/local_web.py").exists())
            self.assertFalse((target / "foundry/service/delegated_sql_poc.py").exists())
            self.assertFalse((target / "fabric").exists())
            self.assertFalse(list(target.rglob("test_*.py")))
            for line in (target / "foundry/service/Dockerfile").read_text().splitlines():
                if line.startswith("COPY ") and not line.startswith("COPY --from="):
                    for source in shlex.split(line)[1:-1]:
                        self.assertTrue((target / source).exists(), f"Missing Docker COPY source: {source}")

    def test_context_rejects_symlinked_runtime_source(self):
        with TemporaryDirectory() as directory:
            source, destination = Path(directory) / "source", Path(directory) / "destination"
            source.mkdir()
            (source / ".dockerignore").symlink_to(ROOT / ".dockerignore")
            with self.assertRaisesRegex(ValueError, "symlinks"):
                create_context(source, destination)

    def test_restrictive_umask_keeps_runtime_sources_readable_by_container_user(self):
        with TemporaryDirectory() as directory:
            target = Path(directory)
            previous = os.umask(0o077)
            try:
                create_context(ROOT, target)
            finally:
                os.umask(previous)
            for path in target.rglob("*"):
                mode = path.stat().st_mode
                self.assertTrue(mode & stat.S_IROTH, str(path))
                if path.is_dir():
                    self.assertTrue(mode & stat.S_IXOTH, str(path))
                self.assertFalse(mode & (stat.S_IWGRP | stat.S_IWOTH), str(path))

    @patch("build_image.subprocess.run")
    @patch("build_image.az_json")
    def test_wrong_cloud_and_registry_fail_before_upload(self, az, run):
        arguments = {
            "tenant_id": "11111111-1111-4111-8111-111111111111",
            "subscription_id": "22222222-2222-4222-8222-222222222222",
            "registry": "qmexample", "resource_group": "example-rg", "tag": "mvp-001",
        }
        az.return_value = {"environmentName": "AzureCloud"}
        with self.assertRaisesRegex(ValueError, "Government"):
            build(**arguments)
        az.side_effect = [
            {"environmentName": "AzureUSGovernment", "tenantId": arguments["tenant_id"], "id": arguments["subscription_id"]},
            {"loginServer": "qmexample.azurecr.io", "adminUserEnabled": False},
        ]
        with self.assertRaisesRegex(ValueError, "Government registry"):
            build(**arguments)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
