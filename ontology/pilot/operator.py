"""Explicit operator migration/policy/draft-seed runner; never imported by the API.

No Azure provisioning, permission grants, consent, SQL fallback or automatic retry.
Token input is interactive getpass only, never argv/files. This tool is authored
for later separately approved execution; it performs no work merely on import.
"""

import argparse
from getpass import getpass
import hashlib
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "foundry/service"))
sys.path.insert(0, str(ROOT.parent / "foundry/tools"))

from pilot.contracts import (
    Guid, Hash, Id, Version, SCHEMA_BYTES, SCHEMA_HASH, Strict, VALIDATOR_HASH,
    catalog_document, decode_json, json_bytes,
)
from pilot.identity import Identity
from pilot.settings import load_settings
from pilot.store import Session, Store, connect
from pydantic import Field, TypeAdapter

MIGRATIONS = ROOT / "migrations/cloud_pilot"
FILES = ("0001_schema.sql", "0002_validation.sql", "0003_routines.sql")


class Principal(Strict):
    oid: Guid
    principal_id: int = Field(ge=5)
    sid_hex: str = Field(pattern=r"^(?:[0-9a-f]{2}){1,85}$")


class OperatorBinding(Principal):
    tenant_id: Guid


class SeedPermit(Strict):
    catalog_id: Id
    catalog_version: Version
    catalog_sha256: Hash


def artifacts():
    """Content address fixed order/names and bytes, not a mutable directory glob."""
    manifest = (MIGRATIONS / "manifest.json").read_bytes()
    parsed = decode_json(manifest)
    if parsed["files"] != list(FILES) or parsed["version"] != 1 or parsed["previous_version"] != 0:
        raise ValueError("migration-manifest-invalid")
    material = bytearray(manifest)
    scripts = []
    for name in FILES:
        path = MIGRATIONS / name
        if path.is_symlink():
            raise ValueError("migration-symlink-denied")
        raw = path.read_bytes()
        material.extend(name.encode() + b"\x00" + raw)
        scripts.append(raw.decode("utf-8"))
    material.extend(SCHEMA_BYTES)
    material.extend((ROOT / "contracts/validate.py").read_bytes())
    return hashlib.sha256(material).hexdigest(), hashlib.sha256(manifest).hexdigest(), scripts


def fixed_query(connection, sql, *args):
    cursor = connection.cursor()
    try:
        cursor.execute(sql, *args)
        if cursor.description:
            rows = cursor.fetchmany(102)
            if len(rows) > 101 or cursor.nextset():
                raise ValueError("operator-result-invalid")
            return rows
        while cursor.nextset():
            if cursor.description:
                raise ValueError("operator-result-invalid")
        return []
    finally:
        cursor.close()


def check_operator(connection, caller, settings):
    binding = OperatorBinding.model_validate(decode_json(
        os.environ.get("ONTOLOGY_PILOT_OPERATOR_BINDING", "").encode(),
    ))
    if binding.tenant_id != settings.tenant_id or binding.oid != caller.object_id:
        raise ValueError("operator-binding-denied")
    rows = fixed_query(connection, "SELECT principal_id,sid,type FROM sys.database_principals WHERE principal_id=USER_ID()")
    if (len(rows) != 1 or rows[0][0] != binding.principal_id
            or bytes(rows[0][1]).hex() != binding.sid_hex or rows[0][2] != "E"):
        raise ValueError("operator-binding-denied")
    return binding


def migrate(connection, binding, digest, manifest_digest, scripts):
    # A single explicit fresh version is implemented. No guessed upgrade, schema
    # adoption, reset, down migration, overwrite, grants or retry path exists.
    rows = fixed_query(connection, "SELECT SCHEMA_ID(N'ontology_pilot_synthetic')")
    if rows != [(None,)] and not (len(rows) == 1 and rows[0][0] is None):
        raise ValueError("destination-exists")
    connection.autocommit = False
    try:
        for script in scripts:
            for batch in re.split(r"(?m)^\s*GO\s*$", script):
                if batch.strip():
                    fixed_query(connection, batch)
        fixed_query(connection,
            "INSERT ontology_pilot_synthetic.SchemaMigration "
            "(version,artifact_digest,manifest_digest,schema_digest,validator_digest,schema_document,"
            "applied_at,operator_principal_id,operator_sid) VALUES(1,?,?,?,?,?,SYSUTCDATETIME(),?,?)",
            bytes.fromhex(digest), bytes.fromhex(manifest_digest), bytes.fromhex(SCHEMA_HASH),
            bytes.fromhex(VALIDATOR_HASH), SCHEMA_BYTES.decode(), binding.principal_id, bytes.fromhex(binding.sid_hex))
        connection.commit()
    except Exception:
        # A failure during COMMIT may be ambiguous. No automatic replay.
        connection.rollback()
        raise
    finally:
        connection.autocommit = True


def install_policy(connection, settings, binding):
    """Fresh policy only, with separately approved exact principal/SID bindings.

    Protected policy maintenance must use this lock and preserve existing
    person bindings. This initial-version runner deliberately has no update,
    role-change, overwrite, principal creation or GRANT operation.
    """
    mappings = TypeAdapter(list[Principal]).validate_python(decode_json(
        os.environ.get("ONTOLOGY_PILOT_PRINCIPAL_BINDINGS", "").encode(),
    ), strict=True)
    if (len(mappings) != len(settings.admission) or len({p.oid for p in mappings}) != len(mappings)
            or len({p.principal_id for p in mappings}) != len(mappings)
            or len({p.sid_hex for p in mappings}) != len(mappings)
            or {p.oid for p in mappings} != {a.oid for a in settings.admission}):
        raise ValueError("principal-bindings-invalid")
    seeds = TypeAdapter(list[SeedPermit]).validate_python(decode_json(
        os.environ.get("ONTOLOGY_PILOT_SEED_MANIFEST", "[]").encode(),
    ), strict=True)
    if len(seeds) > 50 or len({(s.catalog_id, s.catalog_version) for s in seeds}) != len(seeds):
        raise ValueError("seed-manifest-invalid")
    seed_manifest_digest = hashlib.sha256(json_bytes([s.model_dump() for s in seeds])).digest()
    connection.autocommit = False
    try:
        fixed_query(connection, "SET XACT_ABORT ON; SET LOCK_TIMEOUT 15000; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
        lock = fixed_query(connection, "SELECT singleton FROM ontology_pilot_synthetic.StoreLock WITH(UPDLOCK,HOLDLOCK)")
        if len(lock) != 1 or lock[0][0] != 1:
            raise ValueError("store-lock-invalid")
        installed = fixed_query(connection,
            "SELECT version,artifact_digest,schema_digest,validator_digest FROM ontology_pilot_synthetic.SchemaMigration")
        if (len(installed) != 1 or installed[0][0] != 1
                or bytes(installed[0][1]).hex() != settings.migration_sha256
                or bytes(installed[0][2]).hex() != SCHEMA_HASH or bytes(installed[0][3]).hex() != VALIDATOR_HASH):
            raise ValueError("migration-mismatch")
        existing = fixed_query(connection,
            "SELECT (SELECT COUNT(*) FROM ontology_pilot_synthetic.PolicyState),"
            "(SELECT COUNT(*) FROM ontology_pilot_synthetic.PrincipalBinding),"
            "(SELECT COUNT(*) FROM ontology_pilot_synthetic.CatalogGrant),"
            "(SELECT COUNT(*) FROM ontology_pilot_synthetic.UseCaseGrant),"
            "(SELECT COUNT(*) FROM ontology_pilot_synthetic.SeedPermit)")
        if tuple(existing[0]) != (0, 0, 0, 0, 0):
            raise ValueError("policy-already-initialized")
        for mapping in mappings:
            principal = fixed_query(connection, "SELECT sid,type FROM sys.database_principals WHERE principal_id=?", mapping.principal_id)
            if (len(principal) != 1 or bytes(principal[0][0]).hex() != mapping.sid_hex or principal[0][1] != "E"):
                raise ValueError("principal-binding-denied")
            admission = settings.subject(mapping.oid)
            fixed_query(connection, "INSERT ontology_pilot_synthetic.PrincipalBinding VALUES(?,?,?,?,?,1)",
                        mapping.principal_id, bytes.fromhex(mapping.sid_hex), settings.tenant_id, mapping.oid, admission.person_ref)
            for catalog_id, roles in admission.catalogs.items():
                for role in roles:
                    fixed_query(connection, "INSERT ontology_pilot_synthetic.CatalogGrant VALUES(?,?,?)",
                                mapping.principal_id, catalog_id, role)
            for use_case_id in admission.use_case_ids:
                fixed_query(connection, "INSERT ontology_pilot_synthetic.UseCaseGrant VALUES(?,?)",
                            mapping.principal_id, use_case_id)
        fixed_query(connection, "INSERT ontology_pilot_synthetic.PolicyState VALUES(1,?,1)",
                    bytes.fromhex(settings.admission_sha256))
        for seed in seeds:
            if not any("editor" in a.catalogs.get(seed.catalog_id, []) for a in settings.admission):
                raise ValueError("seed-scope-invalid")
            fixed_query(connection, "INSERT ontology_pilot_synthetic.SeedPermit VALUES(?,?,?,?)",
                        seed.catalog_id, seed.catalog_version, bytes.fromhex(seed.catalog_sha256), seed_manifest_digest)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.autocommit = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("artifact-digest", "migrate-fresh", "install-policy", "seed-draft"))
    parser.add_argument("--confirm-target", help="Exact configured host/database/ontology_pilot_synthetic")
    parser.add_argument("--reviewed-artifact-sha256")
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--catalog-sha256")
    parser.add_argument("--seed-manifest-sha256")
    args = parser.parse_args()
    digest, manifest_digest, scripts = artifacts()
    if args.action == "artifact-digest":
        print(digest)
        return
    settings = load_settings()
    if settings is None:
        parser.exit(2, "pilot-disabled\n")
    if (args.confirm_target != f"{settings.sql_server}/{settings.sql_database}/{settings.sql_schema}"
            or args.reviewed_artifact_sha256 != digest or settings.migration_sha256 != digest):
        parser.exit(2, "exact-target-and-reviewed-artifact-required\n")
    if not sys.stdin.isatty():
        parser.exit(2, "interactive-assertion-input-required\n")
    connection = None
    stage = "admission"
    try:
        identity = Identity(settings)
        caller, admission = identity.authenticate("Bearer " + getpass("Approved delegated API assertion (hidden): "))
        stage = "delegation"
        token = identity.sql_token(caller)
        connection = connect(token, settings)
        token = None
        connection.timeout = 15
        binding = check_operator(connection, caller, settings)
        stage = "possible-effects"
        if args.action == "migrate-fresh":
            migrate(connection, binding, digest, manifest_digest, scripts)
        elif args.action == "install-policy":
            install_policy(connection, settings, binding)
        else:
            if args.catalog is None or args.catalog.is_symlink():
                raise ValueError()
            catalog = catalog_document(decode_json(args.catalog.read_bytes(), 786432))
            raw = json_bytes(catalog)
            expected = hashlib.sha256(raw).hexdigest()
            if args.catalog_sha256 != expected:
                raise ValueError()
            session = Session(connection, settings, admission)
            subject = session.call("read_subject", {})
            if (subject.oid != caller.object_id or subject.tenant_id != settings.tenant_id
                    or subject.person_ref != admission.person_ref or subject.policy_digest != settings.admission_sha256
                    or subject.migration_sha256 != digest):
                raise ValueError()
            session.call("seed_draft", {
                "catalog_id": catalog["catalog_id"], "catalog": catalog,
                "catalog_sha256": expected, "manifest_sha256": args.seed_manifest_sha256,
            }, str(uuid4()))
        print("confirmed-complete")
    except Exception:
        parser.exit(1, "operator-failed-no-retry; reconcile-possible-effects\n"
                    if stage == "possible-effects" else "operator-denied-before-operation\n")
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    main()
