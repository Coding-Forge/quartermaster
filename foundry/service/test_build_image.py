from pathlib import Path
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
            self.assertFalse((target / ".git").exists())
            self.assertFalse((target / "foundry/service/web/node_modules").exists())
            self.assertFalse((target / "foundry/service/local_web.py").exists())
            self.assertFalse((target / "fabric").exists())
            self.assertFalse(list(target.rglob("test_*.py")))

    def test_context_rejects_symlinked_runtime_source(self):
        with TemporaryDirectory() as directory:
            source, destination = Path(directory) / "source", Path(directory) / "destination"
            source.mkdir()
            (source / ".dockerignore").symlink_to(ROOT / ".dockerignore")
            with self.assertRaisesRegex(ValueError, "symlinks"):
                create_context(source, destination)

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
