"""Exercise the actual allowlist builder and import copied runtime in isolation."""

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("pilot_context_under_test", ROOT / "ontology/pilot/context.py")
context = importlib.util.module_from_spec(spec)
spec.loader.exec_module(context)


class PilotContextTests(unittest.TestCase):
    def test_actual_context_excludes_operator_credentials_tests_and_unallowlisted_python(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "runtime"
            context.build_context(ROOT, target)
            actual = {str(path.relative_to(target)) for path in target.rglob("*") if path.is_file()}
            for name in (
                "ontology/cloud_pilot.py", "ontology/contracts/catalog.schema.json",
                "ontology/contracts/validate.py", "ontology/api/cloud_pilot/__init__.py",
                "foundry/service/delegated_identity.py",
                "foundry/service/delegated_probe.py", "foundry/tools/exposure.py",
            ):
                self.assertIn(name, actual)
            python_files = {name for name in actual if name.endswith(".py")}
            self.assertEqual(python_files, {name for name in context.RUNTIME_FILES if name.endswith(".py")})
            for name in actual:
                parts = Path(name).parts
                self.assertFalse(set(parts) & {
                    ".git", ".local", ".venv", "node_modules", "fixtures",
                    "tests", "__tests__", "planning_sdk", "authority_foundation",
                }, name)
                self.assertNotIn(Path(name).suffix, {".pem", ".key", ".pfx", ".p12"}, name)
                self.assertFalse(Path(name).name.startswith("test_"), name)
                self.assertFalse(name.endswith(".local.json"), name)
            self.assertNotIn("ontology/pilot/operator.py", actual)
            self.assertFalse(any(name.startswith("ontology/migrations/") for name in actual))
            self.assertNotIn("foundry/service/requirements.txt", actual)

    def test_copied_runtime_import_closure_needs_no_repository_or_hosted_requirements(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "runtime"
            context.build_context(ROOT, target)
            script = """
import pathlib, platform, socket, subprocess, sys
from unittest.mock import patch
root = pathlib.Path(sys.argv[1])
sys.path[:0] = [str(root/'ontology'), str(root/'foundry/service'), str(root/'foundry/tools')]
def deny(*a, **k):
    raise AssertionError('external I/O during copied-runtime import')
with patch.object(platform, 'platform', return_value='synthetic-offline-test-platform'), \\
     patch.object(socket.socket, 'connect', deny), patch.object(socket, 'getaddrinfo', deny), \\
     patch.object(subprocess, 'run', deny), patch.object(subprocess, 'Popen', deny):
    import cloud_pilot
    import api.cloud_pilot
    import pilot.identity
    import pilot.store
for name in ('cloud_pilot', 'api.cloud_pilot', 'pilot.identity', 'pilot.store',
             'delegated_identity', 'delegated_probe', 'exposure'):
    path = pathlib.Path(sys.modules[name].__file__).resolve()
    assert root in path.parents, (name, str(path))
for name in ('hosted', 'publication', 'local_api', 'local_tools', 'planning_sdk',
             'sql_repository', 'authority_foundation'):
    assert name not in sys.modules, name
print('isolated pilot runtime import closure')
"""
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", script, str(target)],
                cwd=directory, text=True, capture_output=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "isolated pilot runtime import closure")

    def test_symlink_or_missing_source_fails_before_context_is_created(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            root.mkdir()
            name = context.RUNTIME_FILES[0]
            source = root / name
            source.parent.mkdir(parents=True)
            source.symlink_to(ROOT / name)
            target = Path(directory) / "context"
            with patch.object(context.subprocess, "check_output", return_value=""):
                with self.assertRaises(ValueError):
                    context.build_context(root, target)
            self.assertFalse(target.exists())
            source.unlink()
            with patch.object(context.subprocess, "check_output", return_value=""):
                with self.assertRaises(ValueError):
                    context.build_context(root, target)
            self.assertFalse(target.exists())

    def test_context_cannot_overwrite_existing_directory_or_write_inside_checkout(self):
        with TemporaryDirectory() as directory:
            existing = Path(directory) / "existing"
            existing.mkdir()
            sentinel = existing / "keep.txt"
            sentinel.write_text("synthetic sentinel")
            with self.assertRaises(ValueError):
                context.build_context(ROOT, existing)
            self.assertEqual(sentinel.read_text(), "synthetic sentinel")
            with self.assertRaises(ValueError):
                context.build_context(ROOT, ROOT / "ontology/forbidden-test-context")

    def test_operator_context_is_separate_and_contains_fixed_migrations_not_web(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "operator"
            context.build_context(ROOT, target, operator=True)
            self.assertTrue((target / "ontology/pilot/operator.py").is_file())
            self.assertTrue((target / "ontology/migrations/cloud_pilot/0003_routines.sql").is_file())
            self.assertFalse((target / "ontology/web").exists())

    def test_restrictive_operator_umask_does_not_make_nonroot_runtime_sources_unreadable(self):
        # Docker COPY preserves file modes; final USER 10001 must read these
        # public source/schema files even when the context builder uses umask 077.
        with TemporaryDirectory() as directory:
            target = Path(directory) / "runtime"
            previous = os.umask(0o077)
            try:
                context.build_context(ROOT, target)
            finally:
                os.umask(previous)
            unreadable = [
                name for name in context.RUNTIME_FILES
                if not ((target / name).stat().st_mode & stat.S_IROTH)
            ]
            self.assertEqual(unreadable, [], "Nonroot runtime cannot read root-owned copied files")
            for path in (target, *target.rglob("*")):
                with self.subTest(path=str(path.relative_to(target))):
                    mode = stat.S_IMODE(path.stat().st_mode)
                    self.assertEqual(mode, 0o755 if path.is_dir() else 0o644)
                    self.assertFalse(mode & (stat.S_IWGRP | stat.S_IWOTH))


if __name__ == "__main__":
    unittest.main()
