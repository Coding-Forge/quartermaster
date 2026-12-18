"""Build a Government ACR image from an explicit runtime-only upload context."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from uuid import UUID


ROOT = Path(__file__).resolve().parents[2]
FILES = (
    ".dockerignore", "foundry/service/Dockerfile",
    "foundry/tools/requirements.txt", "foundry/tools/exposure.py",
    "foundry/tools/obsolescence.py", "foundry/tools/supplier_risk.py",
    "foundry/tools/material_readiness.py",
    "foundry/tools/supply_overview.py",
    "foundry/tools/source_dependencies.py",
    "foundry/tools/source_catalog_contract.py",
    "ontology/contracts/validate.py",
    "ontology/contracts/catalog.schema.json",
    "foundry/agents/requirements.txt", "foundry/agents/program_exposure.py",
    "foundry/agents/assisted_questions.py",
    "foundry/agents/source_questions.py",
    "foundry/prompts/program-exposure-agent.system.md",
    "foundry/prompts/program-exposure-obsolescence-agent.system.md",
    "foundry/prompts/program-exposure-risk-agent.system.md",
    "foundry/prompts/assisted-questions.system.md",
    "foundry/service/requirements.txt", "foundry/service/hosted.py",
    "foundry/service/delegated_identity.py", "foundry/service/delegated_probe.py",
    "foundry/service/delegated_chat.py",
    "foundry/service/exploration.py",
    "foundry/service/exploration_questions.py",
    "foundry/service/question_routing.py",
    "foundry/service/source_catalog.py",
    "foundry/service/web/package.json", "foundry/service/web/package-lock.json",
    "foundry/service/web/build.mjs",
    "images/quartermaster-icon.png",
    "images/quartermaster-favicon/quartermaster-favicon.ico",
    "images/quartermaster-favicon/quartermaster-favicon-16.png",
    "images/quartermaster-favicon/quartermaster-favicon-32.png",
    "images/quartermaster-favicon/quartermaster-favicon-48.png",
    "images/quartermaster-favicon/quartermaster-favicon-180.png",
    "images/quartermaster-favicon/quartermaster-favicon-192.png",
    "images/quartermaster-favicon/quartermaster-favicon-512.png",
)


def create_context(source, destination):
    source = source.resolve()
    files = [source / name for name in FILES]
    files += sorted((source / "foundry/service/web/src").rglob("*"))
    for path in files:
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("Build context must not contain symlinks.")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("Required runtime build source is missing.")
        relative = path.relative_to(source)
        if any(part.startswith(".") for part in relative.parts) and relative != Path(".dockerignore"):
            raise ValueError("Unexpected hidden source in runtime context.")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        target.chmod(0o644)
    for path in destination.rglob("*"):
        if path.is_dir():
            path.chmod(0o755)


def az_json(*arguments):
    return json.loads(subprocess.check_output(
        ["az", *arguments, "--only-show-errors", "-o", "json"], timeout=60,
    ))


def build(*, tenant_id, subscription_id, registry, resource_group, tag):
    tenant_id, subscription_id = str(UUID(tenant_id)), str(UUID(subscription_id))
    if not re.fullmatch(r"[a-z0-9]{5,50}", registry) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", tag):
        raise ValueError("Invalid registry name or image tag.")
    if tag.lower() in ("latest", "pilot"):
        raise ValueError("Use a unique release tag, not a shared mutable tag.")
    account = az_json("account", "show")
    if (account.get("environmentName") != "AzureUSGovernment"
            or account.get("tenantId", "").lower() != tenant_id
            or account.get("id", "").lower() != subscription_id):
        raise ValueError("Active CLI account must match the specified Government tenant and subscription.")
    target = az_json(
        "acr", "show", "--name", registry, "--resource-group", resource_group,
        "--subscription", subscription_id,
    )
    if target.get("loginServer") != registry + ".azurecr.us" or target.get("adminUserEnabled") is not False:
        raise ValueError("Expected a Government registry with admin credentials disabled.")
    with TemporaryDirectory(prefix="quartermaster-build-") as directory:
        create_context(ROOT, Path(directory))
        subprocess.run([
            "az", "acr", "build", "--registry", registry, "--resource-group", resource_group,
            "--subscription", subscription_id, "--file", "foundry/service/Dockerfile",
            "--platform", "linux/amd64", "--image", f"quartermaster-api:{tag}",
            "--no-logs", "--query", "{runId:runId,status:status,outputImages:outputImages}", directory,
        ], check=True, timeout=1800)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tenant-id", "subscription-id", "registry", "resource-group", "tag"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        build(**vars(args))
    except (ValueError, subprocess.SubprocessError, OSError):
        parser.exit(1, "Build failed. Check target configuration and the ACR run status; no automatic retry.\n")


if __name__ == "__main__":
    main()
