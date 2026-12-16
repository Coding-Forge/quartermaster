"""Explicit symlink-rejecting pilot image/operator contexts, never an image build.

Run from any directory with --checkout naming the worktree and --destination
an unused directory outside it. All input paths are public tracked sources.
No .local, credentials, fixtures, tests, legacy app or arbitrary recursive COPY.
"""

import argparse
from pathlib import Path
import shutil
import subprocess

RUNTIME_FILES = (
    "ontology/pyproject.toml", "ontology/uv.lock", "ontology/cloud_pilot.py",
    "ontology/pilot/__init__.py", "ontology/pilot/contracts.py",
    "ontology/pilot/settings.py", "ontology/pilot/identity.py", "ontology/pilot/store.py",
    "ontology/api/cloud_pilot/__init__.py", "ontology/contracts/validate.py",
    "ontology/contracts/catalog.schema.json", "ontology/pilot/Dockerfile",
    "foundry/service/delegated_identity.py",
    # delegated_probe imports exposure; include the explicit stdlib-only sibling
    # closure without ever calling its Warehouse connector or CLI entry points.
    "foundry/service/delegated_probe.py", "foundry/tools/exposure.py",
)
WEB_FILES = (
    "ontology/web/package.json", "ontology/web/package-lock.json",
    "ontology/web/pilot/index.html", "ontology/web/pilot/auth/redirect.html",
    "ontology/web/vite.pilot.config.ts", "ontology/web/tsconfig.json",
)
OPERATOR_FILES = (
    "ontology/pilot/operator.py",
    "ontology/migrations/cloud_pilot/manifest.json",
    "ontology/migrations/cloud_pilot/0001_schema.sql",
    "ontology/migrations/cloud_pilot/0002_validation.sql",
    "ontology/migrations/cloud_pilot/0003_routines.sql",
)


def build_context(checkout: Path, destination: Path, operator: bool = False):
    if any(path.is_symlink() for path in (checkout, *checkout.parents, destination, *destination.parents)):
        raise ValueError("context-symlink-denied")
    root = checkout.resolve(strict=True)
    if checkout.is_symlink() or destination.exists() or destination.is_symlink():
        raise ValueError("context-path-denied")
    target = destination.resolve()
    if target == root or root in target.parents:
        raise ValueError("context-must-be-outside-checkout")
    # Web source is included only by tracked path enumeration, never by walking
    # node_modules, dist, .local or untracked files. Runtime COPY is narrower.
    tracked = set(subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"], text=True,
    ).split("\x00"))
    files = list(RUNTIME_FILES)
    if operator:
        files += list(OPERATOR_FILES)
    else:
        files += list(WEB_FILES)
        files += sorted(name for name in tracked if name.startswith(("ontology/web/src/", "ontology/web/pilot/"))
                        and Path(name).suffix in (".ts", ".tsx", ".css")
                        and not any(part in ("tests", "__tests__", "fixtures") for part in Path(name).parts)
                        and not name.endswith((".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")))
    # Validate the entire allowlist before making any output directory.
    for name in files:
        source = root / name
        if not source.is_file() or source.is_symlink():
            raise ValueError("allowlisted-source-missing-or-symlink")
        if any(parent.is_symlink() for parent in source.parents if parent != root.parent):
            raise ValueError("context-symlink-denied")
        if root not in source.resolve().parents:
            raise ValueError("context-escape-denied")
    target.mkdir(parents=True, exist_ok=False)
    # This context contains only the validated public-source allowlist. Do not
    # inherit the operator's umask: Docker preserves these source modes when
    # copying files for the nonroot runtime. Never chmod outside the context.
    target.chmod(0o755)
    directories = {target}
    for name in files:
        parent = (target / name).parent
        while parent != target:
            directories.add(parent)
            parent = parent.parent
    for directory in sorted(directories - {target}, key=lambda path: len(path.parts)):
        directory.mkdir(exist_ok=False)
        directory.chmod(0o755)
    for name in files:
        output = target / name
        shutil.copyfile(root / name, output)
        output.chmod(0o644)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--operator", action="store_true")
    args = parser.parse_args()
    build_context(args.checkout, args.destination, args.operator)


if __name__ == "__main__":
    main()
