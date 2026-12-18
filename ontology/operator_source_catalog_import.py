"""Explicit opt-in operator import; never runs on application startup.

Requires preinstalled sql-preflight optional dependencies and separately approved
target schema/permissions/user identity. This command does NOT install migration
0005, grant permissions, create approvals, publish or activate anything.
"""

import argparse
from collections.abc import Callable
import json
import os
import stat
import sys
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from source_catalog_import import SourceCatalogImportReceipt


def run_import(
    *, enabled: bool = False, artifact_path: str, target_config_path: str,
    expected_artifact_sha256: str, request_id: str, operator_approval_ref: str,
    confirm_target_host: str, confirm_target_database: str,
    cli_runner: Callable[[tuple[str, ...]], bytes] | None = None,
    connector: Callable[[Any, str], Any] | None = None,
) -> "SourceCatalogImportReceipt":
    """Return SourceCatalogImportReceipt after exact binding and confirmed import.

    cli_runner/connector are explicit injection seams; defaults reuse the
    existing Government preflight account/token checks and target connector.
    No identity change, token refresh loop, transaction retry or DDL is offered.
    """
    from source_catalog_import import (
        MAX_ARTIFACT_BYTES, OperatorApproval, import_source_artifact,
    )
    from source_catalog_contract import (
        SourceCatalogError, _approval_ref, require,
        validate_artifact_sha256, validate_import_request_id, validate_source_artifact,
    )

    require(enabled is True, "storage_unavailable")
    store = None
    try:
        validate_artifact_sha256(expected_artifact_sha256)
        validate_import_request_id(request_id)
        _approval_ref(operator_approval_ref, "invalid_receipt")
        # Bound local artifact acquisition before any identity/driver activity.
        descriptor = os.open(
            artifact_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
        )
        try:
            information = os.fstat(descriptor)
            require(stat.S_ISREG(information.st_mode)
                    and 0 < information.st_size <= MAX_ARTIFACT_BYTES, "size_limit")
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                raw = stream.read(MAX_ARTIFACT_BYTES + 1)
        finally:
            os.close(descriptor)
        artifact = validate_source_artifact(raw)
        require(raw == artifact.canonical_bytes
                and artifact.artifact_sha256 == expected_artifact_sha256, "integrity_mismatch")
        from adapters.operator_sql_preflight import _identity, load_config, run_azure_cli
        from adapters.source_catalog_odbc import SourceCatalogOdbcStore

        config = load_config(target_config_path)
        require(config.profile.host == confirm_target_host
                and config.profile.database == confirm_target_database, "integrity_mismatch")
        runner = run_azure_cli if cli_runner is None else cli_runner
        store = SourceCatalogOdbcStore(
            config, enabled=True, token_provider=lambda: _identity(config, runner),
            connector=connector,
        )
        return import_source_artifact(
            artifact, request_id=request_id,
            operator_approval=OperatorApproval(operator_approval_ref, expected_artifact_sha256),
            target_store=store,
        )
    except BaseException as error:
        if store is not None and store.commit_attempted:
            raise SourceCatalogError("commit_outcome_unknown") from None
        if isinstance(error, SourceCatalogError):
            raise
        raise SourceCatalogError("storage_unavailable") from None


class _RedactedParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if "--allow-source-catalog-import" not in arguments:
        print('{"code":"disabled"}')
        return 1
    parser = _RedactedParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--allow-source-catalog-import", action="store_true")
    names = (
        "artifact", "target-config", "expected-artifact-sha256", "request-id",
        "operator-approval-ref", "confirm-target-host", "confirm-target-database",
    )
    for name in names:
        parser.add_argument("--" + name, required=True)
    try:
        for name in ("allow-source-catalog-import", *names):
            flag = "--" + name
            if sum(value == flag or value.startswith(flag + "=") for value in arguments) > 1:
                raise ValueError
        args = parser.parse_args(arguments)
    except (ValueError, argparse.ArgumentError):
        print('{"code":"invalid_artifact"}')
        return 1
    # Dependencies are imported only after explicit opt-in and argument parsing.
    try:
        receipt = run_import(
            enabled=args.allow_source_catalog_import,
            artifact_path=args.artifact, target_config_path=args.target_config,
            expected_artifact_sha256=args.expected_artifact_sha256,
            request_id=args.request_id, operator_approval_ref=args.operator_approval_ref,
            confirm_target_host=args.confirm_target_host,
            confirm_target_database=args.confirm_target_database,
        )
        print(receipt.canonical_bytes.decode("utf-8"))
        return 0
    except BaseException as error:
        # Import/resource errors are also redacted; never echo paths, SQL,
        # connector diagnostics, CLI account responses or tokens.
        contract = sys.modules.get("source_catalog_contract")
        code = (error.code if contract is not None
                and isinstance(error, contract.SourceCatalogError) else "storage_unavailable")
        print(json.dumps({"code": code}, separators=(",", ":")))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
