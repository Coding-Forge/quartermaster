# Customer MVP deployment and operations

## Managed business records — operational hold

**2026-12-18 runtime checkpoint:** Code Reviewer `c7` approved the supported
default-off startup/dependency composition and dedicated image/context source.
Focused runtime/infra/Bicep checks and final workflow guard passed. Actual
Docker build/execution remains **PENDING** (local Docker unavailable), not a new
image-CI pass. Independent Architect2c documentation review precedes commit.
This authorizes **no live operation**: no managed migration, business import,
grants, drop, deployment or connected live UI. The supplied target remains
**38 tables / 13 existing rows**, protected SourceCatalog **1 + 1**, with all
seven Demo tables present. Earlier metadata and old/pilot applications are not
evidence of this business import or UI connection.

Implemented surfaces and synthetic HTTP messages are in
[`ontology/README.md`](../ontology/README.md#source-backed-managed-records--default-off);
mock/CI evidence is [separate](testing-and-validation.md#managed-business-records--supplied-validation).
The dedicated entry/image now exists; hosted/pilot launchers cannot select it
through configuration alone. Its command is `python ontology/managed_startup.py`
inside the dedicated image, not flags for `local_api.py`, `cloud_pilot.py` or the
existing hosted service. Default `ONTOLOGY_MANAGED_ENABLED=false` exits without
credentials or a listener; enabled startup requires the closed
`ONTOLOGY_MANAGED_BOOTSTRAP` and independently approved protected materials.
This is an implemented startup contract, **not permission to run it live**.

`infra/prepare_managed_app_update.py` and
`infra/bicep/managed-existing-app-update.bicep` provide a separate existing-App-
Service **disabled staging** path. Preparation requires the exact existing site
already **Stopped**, complete fresh protected snapshots, exclusive maintenance,
an already-attached approved identity and reviewed image/bootstrap/deployment
pins. It preserves unrelated writable settings/configuration and TLS bindings;
the template writes appsettings before web, keeps managed mode false and does
not stop/start the site or activate the service. It does not create identity,
grants or resources. Writes are nontransactional; declaration references and
offline preservation tests are not live ARM preservation proof. No live update
has run. The older source-catalog existing-app-update procedure below is not
this managed staging path.

### Approval-gated sequence — not execution authorization

For all numbered steps, the **explicit working directory** is
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/ontology-business-management-20261218`.
These are exact artifact/composition review actions, not shell deployment
instructions. No live command is supplied because image execution/acceptance,
actual target/configuration and native qualification remain gates. Runnable
maintenance tooling is still under development, unreviewed and **excluded**
from this checkpoint; the following DDL/rendering boundaries do not make that
tool available. Keep protected
inputs, approvals and archives outside tracked files. Report only fixed codes,
safe IDs/hashes and redacted disposition; never tokens, identities, rows, raw SQL
errors or private configuration.

1. **Purpose: establish real target and qualification, before any DDL.**
   **Prerequisites/approval:** independent source/test/docs acceptance and
   separately scoped named-resource read/qualification approvals.
   **Action:** obtain fresh trusted source/target identity, full metadata,
   dependency and byte observations; qualify the exact SQL engine's DDL,
   transaction/locking, routine/direct-DML boundary, cleanup and native Driver 18
   behavior. Resolve current program/shared-object policies, identity/OBO,
   witness custody, clock, worker-status transport and retention. Bind the four
   `managed_packaging` fingerprints from an independent measurement to protected
   installation records, never copy proposed pins into their own approval.
   **Expected:** independently qualified exact operation/principal/target bindings,
   not a declaration-only flag. **Safe failure:** unqualified/unknown disposition;
   stop. SQL object evidence still leaves Fabric item kind `UNKNOWN`, verified
   false; do not claim Lakehouse/Warehouse dual-item completeness or infer keys.

2. **Purpose: install only the separately approved `0006` artifacts.**
   **Prerequisites/approval:** step 1 qualification, exact current-state
   preservation/recovery review and separate DDL approval.
   **Action:** have approved external DDL tooling submit the reviewed
   `0006_managed_records.sql`, `0006_managed_catalog_routines.sql`,
   `0006_managed_import_routines.sql`, then
   `0006_managed_initial_import.sql` artifacts under the independently reviewed
   batch/session plan. This repository provides no managed installer command.
   Do not rerun earlier `0001`/`0005` over existing objects or grant permissions
   from artifact content.
   **Expected:** independently observed exact empty v2 core/routines with protected
   SourceCatalog and Demo bytes unchanged. **Safe failure:** redacted stage/code;
   stop for fresh inspection of partial/unknown outcome, never blind retry.

3. **Purpose: retire eight empty dormant v2 tables before first managed use.**
   **Prerequisites/approval:** exact empty v2 state after step 2; separately
   approved maintenance, recovery, external-consumer retirement and protected-byte
   evidence. All 31 v2 core tables must be empty, not merely the eight candidates.
   **Action:** supply `RetirementDescriptor` and an independently retained
   approved descriptor SHA to `managed_retirement.render_retirement()`;
   independently validate/approve the returned SQL/hash/parameters before any
   qualified external execution of `0007_managed_retire_unused.sql`.
   Preserve the two SourceCatalog tables and seven Demo tables.
   The reviewed owned-CHECK guard correction admits only the retiring table's
   legitimate enabled/trusted CHECK-column dependencies; retained-table,
   cross-table, module and unresolved dependencies still deny. Its eight
   existing passing tests do not qualify or execute native DDL.
   **Expected:** 23 empty v3 managed tables; no `GroupHistory`, `BindingRevision`,
   `ExecutionBinding`, `AssignmentRevision`, `UseCase`, `ReleaseSource`, `Release`
   or `CalculationRun`; retained release/calculation references NULL-only.
   **Safe failure:** `retirement-approval-mismatch` or fixed
   `managed-retirement-*` code; stop on schema/module/dependency/content drift.
   No startup upgrade, generation adoption or automatic maintenance retry.

4. **Purpose: separately archive and remove exactly seven Demo tables.**
   **Prerequisites/approval:** qualified/completed `0007`, all 23 core tables
   still empty, exclusive maintenance, retired external/dynamic consumers and
   independently retained, restore-checked definitions **and lossless rows**.
   Cleanup approval does not approve step 3.
   **Action:** use `managed_demo_cleanup.plan_demo_cleanup()`,
   `preflight_demo_cleanup()` and `render_demo_cleanup()` with a separately
   qualified external authenticated approval verifier/envelope, independently
   approved plan hash and fresh trusted observation. The plan/observation window
   is bounded to five minutes. Review the rendered `0008_managed_remove_demo.sql`
   hash and parameters; only a separately approved operator may execute the
   unchanged artifact in one batch/session with no ambient transaction.
   No archive writer, approval verifier or execution runner is supplied.
   **Expected:** remove only `DemoRecord`, `DemoCatalog`, `DemoImportReceipt`,
   `DemoExtension`, `DemoPublishedCatalog`, `DemoPublicationEvent`,
   `DemoPublicationExtension` and their explicitly guarded dependencies;
   preserve SourceCatalog bytes and retained core definitions. Final table
   inventory is **23 + 2 = 25**.
   **Safe failure:** fixed `demo-cleanup-*` code; stale observations, changed
   counts/bytes/dependencies or partial cleanup require a **new plan and approval**,
   never adjusted expectations, startup drops or retry. Historical counts are
   not current approved baselines.

5. **Purpose: establish a fresh initialization baseline, then separately approve
   the first business import.**
   **Prerequisites/approval:** completed step 4, new schema/dependency/preserved-byte
   observations, generation custody, independent initialization approval **and
   separate import approval**, exact source mappings/captures and qualified
   operator/witness bindings.
   **Action:** prepare a fresh `InitializationDescriptor` using
   `managed-schema-inventory-v3-utf8-sql-json`, absent `StoreState`, the approved
   generation and explicit absent-Demo baselines. Do not relabel old v1/v2
   fingerprints. Supply protected `NativeMaterials`; retained capture references
   bind name, exact version, length and SHA through `managed_capture_inputs`,
   without discovery/latest-file fallback. Only after both approvals may the
   qualified `native_operator_store()` caller invoke
   `ManagedStore.import_dataset(..., initialization=descriptor)` at checkpoint 0.
   Baseline preparation is not bootstrap: initialization and first import commit
   in **one transaction**, locking all 23 core tables.
   **Expected:** independently reconciled approved dataset and baseline-only
   history, not manufactured earlier history. Prepared counts are 59 entities,
   12 relationships and 52 evidence from 123 existing synthetic rows; actual
   committed counts require readback. **Safe failure:** `initial-*`,
   `preserved-baseline-*`, capture/mapping failure or `outcome-unknown`; freeze and
   reconcile the exact request. Never treat missing receipt/closed connection
   as confirmed rollback or resubmit automatically.

6. **Purpose: separately qualify application composition and signed-in UI.**
   **Implemented boundary:** `managed_startup.py` now acquires sealed Government
   materials and composes settings, current policy, request-local native stores,
   worker registry/status app and verified preloaded assets before listening.
   `managed/Dockerfile` / `context.py` supply the dedicated nonroot image/context.
   **Prerequisites/approval:** actual image build/start and four-selector
   acceptance (still pending), steps 1–5 acceptance, identity/target and AF2
   custody/recovery qualification, and separate reviewed release/staging/
   configuration/activation and per-operation approvals. Development image
   inputs are not a qualified release.
   **Action (held for those prerequisites):** independently review the exact
   image digest, build/wire/asset/packaging pins and exact-version bundle pins
   in `managed_bootstrap.DeploymentPins` / `Bootstrap`; verify existing Blob/
   Key Vault/image-pull access and the actual origin's qualified `direct-https`
   or `appservice-proxy` transport. Inspect the complete stopped-site staging
   proposal from `prepare_managed_app_update.py` and the exact reviewed
   `managed-existing-app-update.bicep` parameters before separately approving
   preview/apply. Reobserve stopped state and TLS/configuration preservation
   before and after any later authorized update; never infer atomic ARM
   preconditions or auto-retry a partial write. Staging remains disabled;
   activation/start and signed-in acceptance require separate approval.
   Separately qualify the AF2 witness, identity and recovery path; management
   must not receive witness custody. No real HTTPS origin/target/configuration
   is supplied here and no ad-hoc deployment wiring is authorized.
   **Expected:** later separately witnessed actual UI/source/target/identity
   acceptance, including separately demonstrated mutations and AF2-confirmed
   abort acknowledgment, not inferred from startup/native version reads or
   worker fencing. Full browser acceptance is still pending; customer concurrency
   remains outside this checkpoint on operator backlog.
   **Safe failure:** startup emits `managed-startup-failed`, exit 1; retain only
   the fixed code/redacted disposition. `managed-composition-*`, `managed-assets-*`,
   `native-composition-unqualified`, `ontology-extension-unqualified` or transport/
   delegation failure; remain disabled, never fall back to local/pilot/fixtures.
   Publication, consumer assignment/execution, chat and MCP stay unavailable.

### Troubleshooting and recovery limits

| Symptom | Safe operator response |
|---|---|
| Missing composition or mismatched asset/packaging pin | Stop activation; independently measure/reapprove exact bytes/configuration. Do not weaken pins or select old assets. |
| Disabled image exits without listening | Expected with `ONTOLOGY_MANAGED_ENABLED=false`; staging is intentionally disabled, not an active web service. Do not enable it without separate acceptance/approval. |
| `managed-startup-failed` | Stop; privately reconcile exact-version bundle, image/settings/policy/transport and qualification pins. Do not print protected diagnostics or fall back to pilot/fixtures. |
| 401/403 or missing current shared-object/program rule | Re-establish approved identity/admission; never substitute workflow roles, request grants or service-identity SQL. |
| `dataset-selection-required`, `selector-invalid`, `invalid-cursor` | Use an explicit admitted selection. Do not combine `limit` with `cursor`, edit a cursor or silently choose another dataset. |
| `selection-stale` / draft 409 | Explicitly reselect; preserve draft edits until confirmed discard/reload. Never rebase/retry automatically. |
| `outcome-unknown`, pending/unknown request status | Freeze writes; inspect the same UUID's scoped status. Only authoritative commit/abort resolves the fence. Sign-out does not roll back SQL. |
| Custody rejects a hardlinked CA bundle | Retain the single-link guard; use approved independently protected custody material. CI's copy-mode dependency setup is not a runtime bypass. |
| Maintenance/import/deployment partial or unknown | Stop for separately approved fresh observation and exact-state recovery review. No automatic drop, restore, rerun or migration rollback command is supplied. |

## Existing validation app update — prepared, NOT authorized to execute

**2026-12-18 round-2 handoff, 16:15:29Z:** independent executor `7668`
reports focused **8 passed, 0 skipped**, full infra **49 passed, 0 skipped**
(including workflow guards), and `git diff --check` **exit 0**; focused and full
counts are not additive. New/main template compiles remain previously reported
**PASS**, unchanged and not repeated. CodeReviewer `f8` previously approved source
pending tests. Architect `4cef` approved
both documents round 1 and re-reviews this status-only update next. Evidence:
worktree `ontology/.local/validation-app-update-executor-20261218/round2-*.json`
(actual commands, timestamps, hashes and logs). Offline results establish no live
ARM what-if/preservation, image build, deployment, activation or inference proof.
This author ran no commands, tests, captures, installs or cloud operations.

Goal: original source → `ontology_i2` catalog → hosted UI. The catalog is
already imported/verified per supplied handoff; do not rerun database work,
import fixtures or replace source-derived evidence. Earlier read-only/import
gates below are historical, not instructions to repeat completed work.
`infra/bicep/existing-app-update.bicep` targets only existing
`quartermaster-validation-c1cf2c` configuration children: **appsettings before
web**, each a complete secure-parameter replacement (web uses the reviewed
writable projection). It does not redeploy the site, use `main.bicep`, create
an environment or manage unknown children. Classic mode is determined by the
`DOCKER|` selector, consistent with
[Microsoft's container configuration documentation](https://learn.microsoft.com/en-us/azure/app-service/configure-custom-container);
`sitecontainers: "unknown"` is not a claim that sidecars/children are absent.

1. **Purpose: establish protected inputs, not capture or deploy.**
   **Absolute cwd for all steps:**
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/validation-app-update-20261218`.
   **Prerequisites/approvals:** independent source/test/documentation acceptance,
   separately approved operator capture, and one operator's exclusive change
   window. **Action:** obtain already reviewed, complete protected baseline and
   fresh current snapshots for API **2023-12-01**, plus an approved request.
   The offline helper performs **no Azure, network or subprocess operations**;
   no capture helper/command is supplied here.
   Snapshots contain `format: quartermaster-existing-app-snapshot-v1`,
   `resource_id`, `api_version`, `captured_at_utc`, `complete: true`, full
   `site`, `web`, `appsettings` ARM envelopes and `container_model`.
   Never blindly copy raw GET output, drop unsupported fields to pass validation,
   or reconstruct a baseline from a redacted record. Review completeness and
   the helper's explicit writable projection; unsupported configuration means stop.
   **Inspection incident:** CLI output bypassed Python `StringIO` capture.
   Future separately approved capture must use **process-level stdout PIPE or
   a protected file descriptor**, never StringIO alone. Never print secret-bearing
   configuration or what-if output. No additional capture is authorized now.
   **Expected:** protected reviewed inputs; **failure report:** fixed code and
   redacted disposition only, never raw responses.

2. **Purpose: prepare exactly one approved transition offline.**
   **Prerequisites:** step 1 inputs and an existing Python environment; no install.
   Set `APP_UPDATE_BASELINE`, `APP_UPDATE_CURRENT`, `APP_UPDATE_REQUEST` and
   `APP_UPDATE_OUTPUT` to approved **relative** paths under ignored
   `ontology/.local/`, not configuration values. Input paths must contain no
   `..` or symlink ancestors; final files must be operator-owned regular files
   with mode **0400 or 0600**. Output parent must be operator-owned **0700**;
   output is an exclusively created **0600**, unused `*.local.json` file.
   Keep artifacts, current/protected configuration, subject object IDs, secrets
   and connection strings out of the repository and reports.
   **Action:** independently review the request before invoking the command:
   common fields are `format: quartermaster-existing-app-update-v1`, `operation`,
   `baseline_sha256`, `expected_current_sha256`, `expires_at_utc`. Hashes use
   `snapshot_sha256()` over complete canonical snapshots, not projections.
   Current capture must be at most **10 minutes** old; expiry must be future
   and no later than **15 minutes after capture**.

   | Operation | Additional request fields and exact allowed state |
   |---|---|
   | `stage` | `desired_image`: approved Government ACR digest, same registry/repository as baseline, different digest, no `DOCKER|` prefix. Current must match baseline; output stages image with `QUARTERMASTER_SOURCE_CATALOG_ENABLED=false` and `QUARTERMASTER_SOURCE_CATALOG_CONFIG` absent. |
   | `activate` | Separately approved `activation` object: `config`, `approved_subject_oid`, `expected_pin`, `approved_bindings`. One exact protected registration/admission for one approved existing Program001 (`DEMO-PRG-001`) subject, already in baseline program policy; exact imported pin, approved source/target and observed source slice. No invented IDs, suppliers or grants. Current must be the exact staged disabled state; output enables only this configuration. |
   | `rollback` | **Mandatory** `expected_stage_image` plus separately reviewed `expected_activation`: **null** for staged/partial-stage recovery, the **full reviewed activation object** for active rollback. Exact image/configuration comparison precedes restoration of baseline settings and original image. Never derive expectations blindly from current state. |

   The only admitted partial-stage recovery is **original baseline image +
   newly added false flag**, baseline flag originally absent, CONFIG absent,
   with everything else unchanged; rollback only, not activation or stage retry.
   Existing delegated-chat/model/certificate prerequisites are checked, not created.

   **Exact command (same absolute cwd):**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/validation-app-update-20261218
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/.venv/bin/python infra/prepare_existing_app_update.py \
     --baseline "${APP_UPDATE_BASELINE}" --current "${APP_UPDATE_CURRENT}" \
     --request "${APP_UPDATE_REQUEST}" --output "${APP_UPDATE_OUTPUT}"
   ```

   **Expected:** exit 0, `parameters_written`, protected complete parameter file;
   no cloud write. **Failure:** CLI emits `parameter_preparation_failed`, exit 1;
   report only exit/fixed code. Stop on drift, expiry, unsafe files or existing
   output. No blind retry, expectation relaxation or automatic apply.

3. **Purpose: approval gate for later cloud execution/recovery.**
   **Prerequisites:** same cwd/window, completed independent tests and explicit
   named-resource approval for each build, preview, apply and activation.
   **Action:** the existing `foundry/service/build_image.py` runtime-only ACR
   build and App Service apply stage are **NOT authorized now**. For a future
   approved update, compare fresh complete protected state immediately before
   each operation, rebind hashes/expiry, privately inspect the exact template/
   parameter what-if, and obtain explicit approval before invoking reviewed IaC.
   No cloud execution command is authorized by this section. Writes are
   **nontransactional**; ordered children are not an atomic rollback guarantee.
   On partial/unknown outcome, stop for approved fresh inspection and exact-state
   rollback review, never autoapply/retry or silently accept unrelated drift.
   **Expected:** separately approved staged/active/restored state, not inferred
   success. **Failure report:** fixed status/redacted disposition only.
   This grants no inference, consent, grants or activation and establishes no
   live ARM preservation, hosted OBO or signed-in UI acceptance.

## Source-catalog operations — approval gated

**2026-12-18:** code-only approval `aae0e4bd`; scoped offline checks **PASS** per independent executor `6e624c98`, not live qualification.
The user has so far permitted **source/target reads only**. No migration,
import/write, grants, consent, inference, deployment or activation is authorized
by that permission or this runbook; each requires separate scoped approval.
No source-catalog native SQL/Driver 18, hosted OBO or UI acceptance is claimed.
Existing demo/publication holds and historical evidence below are unchanged.

This slice retains only source-derived DRAFT definitions/mappings and immutable
receipt metadata in `ontology_i2.SourceCatalogArtifact` /
`SourceCatalogImportReceipt`. Business rows remain in the original source.
Do not initialize core mock six-record data, overwrite the existing `Demo*`
extension, copy rows downstream or manufacture publication/approval state.
Hosted use is a separate operator-admitted exact-pin capability, not a
published-catalog approval service.

### Protected target configuration and migration boundary

The importer's existing preflight JSON parser requires exactly the following
shape. Environment placeholders are documentation substitutions, not automatic
parser expansion; keep the rendered owner-only file under this worktree's
ignored `ontology/.local/`. It must be a regular, single-link file owned by the
operator, with no group/other permissions, no symlink path components and at
most 16 KiB.

```json
{
  "profile": {
    "host": "${CATALOG_TARGET_HOST}",
    "database": "${CATALOG_TARGET_DATABASE}",
    "authority": "https://login.microsoftonline.us",
    "scope": "https://database.usgovcloudapi.net/.default",
    "encrypt": true,
    "trust_server_certificate": false,
    "hostname_validation": true
  },
  "allowlist": [{"host": "${CATALOG_TARGET_HOST}", "database": "${CATALOG_TARGET_DATABASE}"}],
  "expected_tenant_id": "${TENANT_ID}",
  "expected_subscription_id": "${SUBSCRIPTION_ID}"
}
```

The target is an exact allowlisted lowercase
`*.high-database.fabric.microsoft.us` host/database pair, never the existing
Warehouse profile. Database names accept only letters, digits, `_` and `-`;
tenant/subscription IDs must be canonical lowercase UUIDs. The CLI checks the
existing AzureUSGovernment **human user** account and SQL token context; it
does not sign in, change identity or prove hosted-user OBO access.
Hosted source/target configuration is
[separate](../foundry/service/README.md#source-derived-catalog-runtime--default-off).

Migration `ontology/migrations/0005_source_catalog.sql` assumes `ontology_i2`
exists. Separately approved DDL tooling must submit **four batches in order**:
two CREATE TABLEs, then one CREATE TRIGGER per batch. `GO` is a client separator,
not an ODBC SQL statement. `source_catalog_migration_batches()` returns the fixed
four batches only; no migration installer CLI is provided by this slice.
The import command never creates schema or grants. Do not execute migration
through startup or reuse an unrelated initialization/population installer.

### Conditional import procedure — NOT currently authorized

1. **Purpose/prerequisites/approval:** only after separate exact-target migration,
   import and permission approvals, use the preinstalled ontology environment
   with `sql-preflight`/pyodbc and native Driver 18, an already approved Government
   human CLI session, installed two-table migration and a reviewed canonical
   artifact derived from the exact three captures. No dependency installation
   or migration is part of this step. Set the placeholder environment variables
   below from protected approved inputs; retain one canonical request UUID and
   its operator reference. **Working directory and exact command:**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/source-catalog-integration-20261218
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv/bin/python ontology/operator_source_catalog_import.py \
     --allow-source-catalog-import \
     --artifact "${SOURCE_CATALOG_ARTIFACT_PATH}" \
     --target-config "${SOURCE_CATALOG_TARGET_CONFIG_PATH}" \
     --expected-artifact-sha256 "${SOURCE_CATALOG_ARTIFACT_SHA256}" \
     --request-id "${SOURCE_CATALOG_REQUEST_ID}" \
     --operator-approval-ref "${SOURCE_CATALOG_OPERATOR_APPROVAL_REF}" \
     --confirm-target-host "${CATALOG_TARGET_HOST}" \
     --confirm-target-database "${CATALOG_TARGET_DATABASE}"
   ```

   **Expected:** exit 0 and one canonical
   `quartermaster-source-catalog-import-receipt-v1` JSON receipt, only after
   confirmed retention (or return of the original immutable receipt).
   No row replication, publication, grants or activation. **Failure report:**
   exit status and fixed `{"code":"…"}` only; retain protected inputs privately,
   not credentials, CLI account/token output or connection diagnostics.

2. **Purpose: stop/reconcile failures, not retry.** Working directory remains
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/source-catalog-integration-20261218`.
   **Action:** stop on any failure. Missing opt-in returns `disabled`; argument
   parser failures return `invalid_artifact`. Artifact validation preserves
   specific codes, including `invalid_json`, `duplicate_json_key`, `size_limit`
   and `invalid_artifact`; request UUID/operator-reference validation returns
   `invalid_receipt`. Report the actual fixed code; do not retry.
   `integrity_mismatch` requires
   exact canonical bytes/hash/target review; `import_conflict` requires retained
   identity/request/reference inspection; `storage_unavailable` requires
   protected dependency, identity, target, schema/rights and timeout inspection.
   Never broaden allowlists or change a UUID/reference to evade a conflict.
   For **`commit_outcome_unknown`, NEVER retry**: obtain separate reconciliation
   approval and inspect the exact receipt using the library
   `read_source_import_receipt(target_store=…, request_id=…)` (or exactly one
   artifact-SHA selector), plus the bound artifact. There is no receipt-read CLI
   or HTTP route. Expected result is the original validated receipt or an
   explicit absent/error outcome; absence/cleanup rollback does not authorize
   another write or prove the prior commit rolled back. Report only code,
   request UUID/hash and redacted reconciliation disposition to the approver.

Rollback of a later approved activation means reverting the reviewed runtime
flag/configuration through approved IaC, not deleting append-only artifacts,
disabling triggers or modifying the existing demo. This is not a live action
authorized here.

## Scope and acceptance boundary

Quartermaster is a **single-tenant, synthetic-data Azure Government reference
MVP**, not a production-certified service or turnkey Fabric/Foundry installer.
Customers deploy into their own approved Government environment and replace
configuration, identities and synthetic inputs under their own change control.
Do not connect customer production/controlled data merely because the demo works.

The current pilot's hosted browser and authenticated backend work. The
infrastructure reference has provisioned a separate validation deployment in
the existing Government tenant, reusing its synthetic Fabric/Foundry backends.
It **has not been deployed into a fresh customer environment**. The validation
app's browser sign-in, user-delegated SQL connection and authenticated
supplier-delay/material-readiness answer are verified. Both sites now run the
mandatory user-delegation correction described under the
[current sharing gate](#mandatory-user-delegation-correction---december-11-2026).
Its other live acceptance
cases are listed under
[remaining work](#remaining-mvp-validation-and-documentation-work). The local
CI-equivalent suites pass and hosted CI is active.
Infrastructure examples below require explicit operator approval and
may create billable resources.

**Explicit I2 demo exception (2026-12-16):** older Witness/genesis-first
sequencing does not apply to the user-approved bounded synthetic
`ontology_catalog.ontology_i2` demo import. Follow its separate
[operator runbook](../ontology/README.md#demo-i2-operator-runbook) and exact
stage approvals, not pilot deployment instructions.
**CURRENT-STATE RECONCILIATION—HISTORICAL WRITE EVIDENCE INCOMPLETE.**
Supplied independent UnitTester fresh read at **2026-12-16
15:34:52.708600 UTC**, durably reported and matched with local compiled
artifacts/retained-ledger checks, confirms actual **1/2/1/6**
(extension/receipts/catalog/records). Exact unchanged draft + all six synthetic
documents, keys/metadata hashes, **4 endpoint / 5 evidence links**, fixed
**2026-12-01**, quantity **2**, both receipts/provenance and all **33 reviewed
schemas** matched; original **29 remain empty/inactive**.
The same CodeReviewer **approved the durable current-state reconciliation
only; exact current 1/2/1/6 is ACCEPTED**.
The one instances write had commit ACK at ledger **55**, then a zero-byte
runtime evidence file: exit **1**, `evidence-failed` / `committed-unverified`;
ordinary instances `verify` correctly failed closed for missing old write
proof. Preserve the file, acknowledgement and absent terminal. **WRITE HOLD
REMAINS; no retry/replay**, no historical session-closure or full normal-workflow
success claim. Fresh matching does not replace historical evidence or clear
the hold. Definitions' earlier independent acceptance remains valid.
The underlying old evidence-write failure cause remains **unknown**; fresh
capture succeeded without error, not proof of a cause or code fix. No further
SQL is planned. For scoped CI passes and cancellations, see the
[validation record](testing-and-validation.md#i2-demo-population--execution-and-validation-record);
no infrastructure/timeout remediation or full-green CI claim is included.
Code checkpoint `7973979` is approved/pushed; final focused tests **11 + 5
passed**, preceding contracts **362** / adapters **182 passed**. Both native
commit and rollback are qualified on the actual Driver 18 transaction path,
not PARSEONLY or broader authority. Original 29 remain empty/inactive.
Initial partial migration and failed-attempt outcomes remain retained history,
not rewritten successes.
Original `0002_i2_demo_population.sql`/manifest from `588d1e5` remain byte-for-byte
**history/audit only**. A fresh empty target uses corrected
`0003_i2_demo_population_corrected.sql`/`.manifest.json`, never the old bundle.
The historical partial target required the separately reviewed exact-state
[§19.7 recovery](api-contract.md#197-proposed-amendment--exact-state-completion-of-the-failed-migration):
`0003_i2_demo_migration_recovery.manifest.json` and `recover-migration`,
three remaining CREATEs plus singleton, then **independent recovery verify**
and durable completion before definitions/instances. Do not repeat migration,
recovery or committed definitions; never reset/replace the ledger or DROP objects.
`adapters/demo_population_dml_odbc.py` owns mode-aware import transactions;
`demo_population_disposition.py` supplies one fixed **local custody** event,
not Witness, recovery SQL, rollback certification or a generic unlock.
Unknown terminals and consumed IDs remain unchanged. Current permits are
protected, exact mode/stage/artifact bindings, at most **30 minutes** with the
**180-second** entry budget for enumerated §19.7 operations only. Keep original
config/anchor/genesis/hashes/dates unchanged; the historical anchor window is
not current exclusivity. No new anchor lineage or general user approval.
Expired permits remain consumed/refused; replay/latch rules remain intact.
Native PARSEONLY stays unsupported/unqualified, with no execution fallback.
Architect reviews this qualified update. The draft + six documents are loaded
and current-state matched in a **custom SQL demo extension**, not full governed
I2 activation, the full Gold dataset, native Fabric IQ ontology or MCP.
There is no publication, assignment, grants or hosted activation.
Future governed production qualification and hosted OBO requirements remain
unchanged. This exception grants no publication or production authority.

## Bounded synthetic Fabric publication — operator runbook

**2026-12-17; documentation-only checkpoint, Architect review pending.**
The preceding import's no-publication authority remains historical. A **new
user authorization** permits bounded deployment/publication of current synthetic
`quartermaster-supply-chain@0.1.0` after the gates below; it does not clear
historical HOLD or certify missing import proof/session closure. The supplied
recovery contract, including `InspectionCompletion`, is Architect/Planner
approved. Same CodeReviewer **b98 FINAL OFFLINE ACCEPTANCE APPROVED** all
**nine source/test artifacts**. Independent runner **c98** reports **96
contract/custody PASS in 626.930s**, **3 operator PASS in 0.684s**, and **18
adapter PASS in 0.051s**: **117 distinct cases across three separate runs**.
Both actual retained captures passed **20/20 predicates each** in **0.435206s**;
75 protected files remained unchanged. Ruff/catalog/diff and preservation of
old SQL/manifest/query registry passed.

**The first live install did occur and failed.** All seven autocommit
submissions were acknowledged; two equal captures show three tables, three
triggers and publication extension/events/releases **1/0/0**. CLI exit **1**,
`failed` / `partial-ddl`, **`installed_capture:null`** remain immutable history.
Reported cleanup completed; it did not reverse autocommitted DDL. The install
attempt is consumed. Original **1/2/1/6 DRAFT**, 29 empty tables, 33 original
files and **HOLD** remain unchanged. **Do not rerun install or call it verified
or published.** Fresh live recovery inspection, validate-current and
publication have **not executed**.
See [current validation status](testing-and-validation.md#bounded-synthetic-fabric-publication--validation-status).

The implemented boundary is [§19.9](api-contract.md#199-proposed--fresh-synthetic-publication-held-history-stays-held)
and [ADR 0012](adr/0012-isolated-i2-demo-population.md#fresh-synthetic-publication-amendment--2026-12-17).
Use those exact closed config/policy/permit, review/owner/completion and candidate
schemas, not a new local template or guessed candidate keys. There is **no REST
API** for this feature. The CLI has only the six modes below; no implicit loop,
automatic retry, arbitrary SQL, output-path or cloud-setup option.

### Prerequisites and authority

1. **Prepare offline; stop if anything is missing.** Use the reviewed worktree
   rooted at the following directory, supplied base
   `8d9459b30fa702fe1b92f9adc3423876aaa74c19`. Have existing
   CPython 3.13, uv and the isolated `ontology` environment; do not migrate the
   hosted root `.venv`. Dependencies must already be prepared; no installation
   or sync is authorized at this checkpoint. Working directory:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   ```

   Required: locked ontology dependencies, including the `sql-preflight`
   `pyodbc` dependency. Live execution additionally requires the existing Linux
   native ODBC manager/ABI, **Microsoft ODBC Driver 18 for SQL Server**, network
   reachability and Azure CLI already signed in as the original approved
   **AzureUSGovernment human**. This command installs neither the native driver
   nor cloud resources. Missing prerequisites stop execution; this runbook
   authorizes no driver/system installation, sign-in/switch, grants, consent,
   identity creation or resource configuration.

   The original human owner must supply the independently checked protected
   handoff: existing population config/target, baseline, accepted read and
   inert reader provenance; publication config/policy; actual approval basis;
   pre-established policy-bound custody directory/device/inode; and the
   applicable exact phase permit. Do not initialize missing custody or execute
   retained reader source. PR #99/#100 are not runtime/merge prerequisites.
   All private paths must be normalized absolute paths under ignored
   `ontology/.local/` (including permitted original-repository private paths),
   same OS owner, no symlinks; private directories/ancestors from `.local`
   onward **0700**, regular single-link files **0600**. Do not commit these files
   or repair protections/anchors silently to make admission pass.

   Require independent exact-byte source/SQL/test approvals, completed affected
   tests, Architect documentation approval and the reviewed implementation PR
   checkpoint before live work. The original Gate A install remains failed and
   consumed. Recovery pins the corrected runtime and fixed
   `0004_i2_demo_publication_reader_v2.manifest.json`, unchanged SQL/query
   registry, original manifest/permit/attempt/failed evidence and entire
   immutable extension row through the closed `install_recovery` declaration
   and canonical offline validation report. It is not DDL retry authority.
   Gate B separately pins current validation, independent technical review,
   actual human completion/acceptance and publication INSERT/readback/COMMIT.
   These internal gates implement the existing bounded user authorization,
   not a renewed blanket grant or repeated general-consent request.

   Resolve host/generated database/tenant/subscription/operator OID/SQL
   principal from the **unchanged protected original config and anchor**, never
   from display names. Display target is `ontology` / `ontology_catalog` /
   `ontology_i2`; actual SQL host is the anchored
   `*.high-database.fabric.microsoft.us`. Preserve Government Entra
   `https://login.microsoftonline.us` and SQL scope
   `https://database.usgovcloudapi.net/.default`, TLS and hostname validation.
   No Warehouse/commercial target, MI/SP/OBO/credential-chain fallback.
   Existing VIEW DEFINITION/SELECT permissions, installation CREATE TABLE/
   ALTER-schema capability and mode-specific INSERT rights must already
   suffice; denial means stop, not grant.

   Owner must provide target-wide exclusion across hosts/processes. The tool's
   read-only exclusive flock on the **original held ledger inode** is additional
   local exclusion, not proof of cross-host isolation or historical closure.
   Each phase permit is exact-mode/hash/operator bound, `max_attempts=1`,
   positive window at most **30 minutes**, with **more than 180 seconds**
   remaining at reservation; publish also needs the intersecting owner window.
   The old anchor's window is historical, not current authorization.

   The reviewed final source-set hash is
   `f094bef10cb11e1bf06c52226a06afac9e64df53526c4256129fff0de04b6734`;
   reader-v2 manifest hash is
   `d9e112bab9a2726609d897f2b6e46713aecd9abd3d7c0d063bdbe46d14a4c134`.
   Only the four publication Python paths may differ from the original source
   map; the declaration must name the exact reviewed delta. Its owner
   endorsement follows independent source/test/compatibility review, not merely
   an approval-reference string. Old private source is inert hash input, never
   executed. No old-row/manifest/config/policy rewrite or “accept either hash.”
   Every recovery phase carries the **same final `install_recovery` Ref**;
   live admission requires the pinned offline report and exact recomputation
   before reservation/credentials. Declaration/report and later completion
   receipt belong outside the fixed custody attempt/evidence directory.
   New permits have `inspection_completion:null` for validate-artifacts and
   inspect-install; it is a required nonnull Ref for recovery validate-current,
   publish and inspect-release. Do not edit historical permits to add fields.

### Ordered execution — one invocation per live phase

The shell variables below are **explicit operator-entered existing absolute
paths**, not implicit application environment configuration. Keep them in the
same operator shell; do not paste private values into public logs. Each command
block is a separate manual gate: never paste all stages as a batch. For every
invocation retain the sole safe JSON result and actual exit status through the
approved protected handoff. Exit **0 with `code:null` and the stated outcome**
is required; otherwise stop and use the failure guidance below.
Private path examples are placeholders only:
`/ABS/PRIVATE/publication-config.private.json` and
`/ABS/PRIVATE/phase-permit.private.json`. Obtain real protected paths and hashes
from the independent preparer; no hosts, IDs, secrets or packet fixtures are
supplied by this runbook. The commands below are later operator instructions,
not authority to execute during this documentation checkpoint.

2. **Offline validate existing artifacts/custody.** After preparation, select the
   existing config and a current **validate-artifacts** permit, not an install
   permit:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   read -r -p 'Existing absolute publication config path: ' PUBLICATION_CONFIG
   read -r -p 'Existing absolute validate-artifacts permit path: ' PUBLICATION_PERMIT
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python ontology/operator_demo_publication.py --allow-demo-publication --mode validate-artifacts --config "$PUBLICATION_CONFIG" --permit "$PUBLICATION_PERMIT"
   printf 'CLI exit status: %s\n' "$?"
   ```

   Expected: `outcome:"artifacts-valid"`, no live phase reservation, credentials
   or SQL. This does read/check protected inputs and held-ledger exclusion.
   It neither creates approvals nor establishes live compatibility.

3. **Preserve the failed install; no command or reservation.** Confirm the
   independent handoff binds the unchanged failed permit, attempt, evidence,
   old manifest/sources and whole extension-row array. Expected retained
   terminal is `failed` / `partial-ddl`, CLI **1**, seven acknowledgements,
   two equal installed captures and null installed_capture, with confirmed
   cleanup. A mismatch stops recovery. `install` remains one of the six CLI
   modes but is **not an action for this target**. No suffix rerun, adoption,
   DROP, grants, latch reset or replacement permit/ledger is allowed.

4. **Separately gated read-only recovery inspect-install.** After step 2 and
   approved exact-target/current-byte READ authority, an independent verifier
   supervises one fresh connection in the existing **unused** inspection slot.
   Its fresh permit binds the same original custody inode and failed install
   evidence as predecessor, current corrected source/reader manifest, unchanged
   config/policy/query and final recovery Ref. Expected events=0, tip=null;
   owner/review/original-publish/completion fields are null. No renewal of the
   failed install's window or reuse of its attempt:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   read -r -p 'Existing absolute inspect-install permit path: ' PUBLICATION_PERMIT
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python ontology/operator_demo_publication.py --allow-demo-publication --mode inspect-install --config "$PUBLICATION_CONFIG" --permit "$PUBLICATION_PERMIT"
   printf 'CLI exit status: %s\n' "$?"
   ```

   Expected: `installed-verified`; exact **36 tables**, three enabled protective
   trigger definitions, extension/events/releases **1/0/0**, pinned installed
   inventory and unchanged originals/held custody. Two complete fresh passes
   must equal each other **and both retained installed captures**, including
   original object IDs/modules/raw CHECK text and every extension-row field.
   SERIALIZABLE BEGIN/read/ROLLBACK with idle/close/dead-worker proof only:
   **no UPDLOCK, INSERT, COMMIT or DDL**. A failed, lost or unknown result
   consumes this inspection slot and blocks validation/publication; no retry.

   **After actual successful final return, outside the invocation:** the
   original supervising human must receive the complete CLI JSON **and actual
   exit 0** (or normal final library return), then separately supply the closed
   §19.9 `InspectionCompletion`. It embeds the exact received result and
   canonical hash and binds original owner/operator, workflow, final recovery
   Ref, inspection permit Ref/IDs, consumed attempt hash and evidence hash,
   transport/exit and actual receipt time. Never reconstruct a desired result.
   No assistant/runtime fabrication, preapproval, worker success or durable
   evidence alone can supply this receipt. Missing/nonzero/lost/failed return
   prohibits issuance even if stored evidence says installed-verified.

5. **Validate current contents once.** Require accepted independent installation
   inspection **and separately supplied human InspectionCompletion**. The fresh
   permit binds both as exact predecessor/receipt Refs, with unchanged final
   recovery and corrected source/manifest/query/config/policy lineage. Missing
   or mismatched completion returns `publication-latched` **before validation
   reservation, credentials, SQL or event 1**:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   read -r -p 'Existing absolute validate-current permit path: ' PUBLICATION_PERMIT
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python ontology/operator_demo_publication.py --allow-demo-publication --mode validate-current --config "$PUBLICATION_CONFIG" --permit "$PUBLICATION_PERMIT"
   printf 'CLI exit status: %s\n' "$?"
   ```

   Expected: `validated-current`, one committed validation event, exact candidate
   and durable two-pass evidence, **no release**. This is not publish approval.

6. **Outside the invocation: human receipt, review and Gate B acceptance.**
   The original supervising human must actually receive the complete successful
   post-final-gate JSON result **and process exit 0**. Successful worker output,
   COMMIT, evidence presence or even `validated-current` evidence persisted
   before a late failure is insufficient. Missing/nonzero/unknown completion,
   cancellation or process death means **no completion attestation and no
   publish**, even if read-only inspection later sees event 1.

   An independent technical reviewer examines actual candidate/content/event/
   evidence and issues the exact TechnicalReview; honestly label human versus
   agent and establish independence from its authors. Then the original human
   owner endorses the exact report hash, accepts current contents **and**
   unresolved history and issues OwnerApproval with the required nested
   `validation_completion`. It binds the actual received result/canonical hash,
   consumed attempt/permit and evidence hashes per §19.9, never a reconstructed
   desired success. **An AI must not create/forge an assertion of human receipt
   or acceptance.** This is separate from the earlier InspectionCompletion:
   neither substitutes for the other. No invocation auto-generates either
   attestation, and neither may be preapproved.
   Owner conveys the approval hash independently to the executor; an approved
   string/file or agent PASS alone is not authority. There is no invented
   second-human OID, signed authority service or production isolation claim.
   Operational review must bind the exact publication transaction, IDs, target,
   original operator and fresh intersecting windows before step 7. Do not wait
   for people while holding a SQL transaction.

7. **Publish once, after Gate B.**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   read -r -p 'Existing absolute publish permit path: ' PUBLICATION_PERMIT
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python ontology/operator_demo_publication.py --allow-demo-publication --mode publish --config "$PUBLICATION_CONFIG" --permit "$PUBLICATION_PERMIT"
   printf 'CLI exit status: %s\n' "$?"
   ```

   Expected: `committed-unverified`, **not final publication acceptance**.
   Fresh full revalidation must match event 1 exactly. Review-accepted event 2,
   published event 3 and the immutable release commit atomically after readback.
   Only four governance fields change in the separate released catalog bytes;
   the original draft and all six documents remain untouched.
   Admission rechecks the same final recovery/inspection-completion Refs and
   exact corrected lineage plus separate validation_completion; validation
   evidence alone cannot authorize release/event writes.

8. **Independently inspect release.** Fresh connection, independent verifier,
   distinct current inspect-release permit bound to the confirmed publish
   evidence (or separately reviewed exceptional path below):

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   read -r -p 'Existing absolute inspect-release permit path: ' PUBLICATION_PERMIT
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python ontology/operator_demo_publication.py --allow-demo-publication --mode inspect-release --config "$PUBLICATION_CONFIG" --permit "$PUBLICATION_PERMIT"
   printf 'CLI exit status: %s\n' "$?"
   ```

   Expected: `published-current-contents-verified`, extension/events/releases
   **1/3/1**, actual stored immutable release bytes/hashes and all three linked
   events/review/owner bindings verified in two matching passes with durable
   evidence. Only then report **bounded synthetic current-contents publication
   with unresolved history**. Confirm unchanged original **1/2/1/6**, DRAFT,
   six snapshot hashes, quantity **2**, date **2026-12-01**, original 29
   empty/inactive tables and protected ledger/evidence hashes/HOLD.
   No hosted activation, assignment, native Fabric IQ, source-history proof,
   Gold readiness or general I2/production approval follows.

### Stop conditions and forward recovery

Live slots `<workflow_id>.<mode>.attempt` are consumed before identity; even
failure/process death/partial evidence consumes the phase. Do not retry with
new IDs, rewrite a consumed permit, rotate policy/custody, reset/replace the
ledger, replenish windows or adopt existing objects. Evidence is retained as
`<workflow_id>.<mode>.evidence.json` in the same bound directory; preserve
missing/partial files as findings, never manufacture replacements.

| Result/code | Operator action |
|---|---|
| `request-invalid`, `config-invalid`, `approval-denied`, `artifact-mismatch`, `custody-invalid` | Stop; report safe result and obtain independent comparison with the protected exact contract/hash/path/permission handoff. Do not auto-repair files or infer defaults. |
| `identity-denied`, `target-mismatch`, `permission-denied` | Stop; original owner reviews the exact Government identity/target/existing rights. No login, switching, grants or setup through this workflow. |
| `existing-target`, `schema-mismatch`, `partial-ddl`, unsupported native/transaction behavior | Stop at the first discrepancy; preserve dispatch/acknowledgement evidence. Autocommit DDL may be partial; no suffix rerun, adoption, fallback or destructive rollback. |
| `review-invalid`, `review-stale`, `publication-latched`, `attempt-consumed`, event/release conflict | Stop; no refreshed candidate, synthetic completion or automatic second attempt. Review actual custody and stage; conflict is not idempotent success. |
| `unknown`, `commit-outcome-unknown`, lost acknowledgement, timeout/cancellation/process death or evidence/cleanup failure after possible COMMIT | Stop **all writes**. Preserve original outcome, attempt, permit, owner/review and evidence, including absence. Arrange only separately approved read-only inspection. A later ROLLBACK or killed worker does not prove noncommit/server-session closure. |

For exceptional `inspect-release` after uncertain publish, §19.9 requires the
explicit **`original_publish_permit` Ref to the unchanged consumed publish
permit** when evidence is absent or not fully successful; ordinary confirmed
inspection requires that field null. Retain the original attempt plus exact
owner/review/validation bindings. Do not discover another permit, renew the old
one, rewrite its fields or replace malformed evidence with “absent.” Only the
fresh inspection permit supplies current read authority. Event 1 only or an
inconsistent release fails verification; absence never authorizes replay.
Even complete release readback does not change the earlier unknown invocation.

On any failure report the stage, exact command with **private paths redacted**,
safe JSON, exit status, run ID and evidence hash or explicit absence to the
independent reviewer; use protected channels for raw evidence, not tokens,
identities, SQL diagnostics or private paths in public issues. Never advance on
a failure. Bounds are one worker/connection, 180-second invocation, 60-second
owned transaction, 15-second login/SQL/lock limits and bounded cleanup, with no
automatic retries.

Rollback means **disable further workflow/use, no consumer activation** and
preserve committed immutable artifacts. No DROP/DELETE/TRUNCATE compensation,
trigger disabling, old status update or historical HOLD clearance. Any repair
requires separately reviewed exact-state **forward recovery**, outside these
six closed modes.
The implemented recovery inspection above is the **only** scoped exception for
this exact historical install failure. It preserves the failure and all old
rows. Any changed source/manifest/declaration, missing phase, capture drift or
failed completion gate stops progression; it does not authorize another pair,
new declaration, regenerated inspection or retry. Offline acceptance is not
permission to reserve a live phase.

## Separate ontology cloud pilot — operational hold

**2026-12-15:** this is a separate, approved **offline implementation**, not
the deployed supply-chain pilot above or an authority/witness deployment.
Supplied final source/test approvals are Backend `761ec48b` (exact source hash
verified), UI/shared components/browser tests `162`, and infrastructure
bootstrap/main/tests/offline workflow `77`. The Infra author's scoped
[`README.md`](../infra/bicep/ontology-pilot/README.md) is now approved by the
same Architect; it remains author-owned and is not `infra/README.md`.
Final CI wiring of both already-passing browser suites remains a separate
delta with its original author/tester/reviewer.
No live image build/start, deployment, native Fabric or OBO proof follows.
Docker/Podman were unavailable. See the [supplied validation record](testing-and-validation.md#synthetic-cloud-pilot--supplied-offline-evidence).

The new runtime uses `/ontology-pilot/v1` and `ontology_pilot_synthetic`.
It does not deploy/tunnel the local mock-identity workspace, activate governed
`/ontology/v1` or `ontology_i2`, adopt authority resources, or alter the legacy
application. Initial imported content is synthetic fixture **drafts only**.
There is no import of SQLite approvals/releases/pins or automatic publication.
All pilot Fabric SQL, including migration/policy/seed tooling, uses approved
**per-user certificate-backed Government OBO**, never MI/CLI SQL fallback.
Managed identity is only supporting access, including image pull and retrieval
of the approved versioned certificate secret.

### Separate stage approvals, not permission to execute

The following is the stage/approval inventory, **not an executable deployment
authorization**. All Azure resource/configuration changes must use reviewed
Bicep/Terraform; no imperative creation/configuration, portal workaround or ARM
`deploymentScripts`. Actual scope, region/SKU/API support, costs, non-adoption
checks and artifacts need named-resource approval for each relevant stage.
Tracked synthetic parameter examples are never deployable bindings.

| Stage | Actual artifact and required approved inputs; expected boundary |
|---|---|
| RG + ACR bootstrap | Subscription-scope `infra/bicep/ontology-pilot/bootstrap.bicep` → `modules/registry-bootstrap.bicep`; requires `deploymentScopeRef`, `deploymentLocation`, `resourceGroupName`, `location`, `registryName`. Creates only new RG + dedicated Basic ACR and validation/module deployments. No app, image digest, runtime config, identity or grants; no second participant prerequisite. Outputs RG/registry IDs and Government registry login server only. |
| Image/context | `ontology/pilot/context.py`, `ontology/pilot/Dockerfile`; exact reviewed source, allowlisted context, owner-reviewed Node/Python/uv image digests, native package versions/repository checksum and already authorized build identity. Build/publish in that approved ACR is separate; record the actual resulting immutable digest. Bootstrap creates no build permission/admin-credential fallback. No image build has been demonstrated. |
| Stopped application | `infra/bicep/ontology-pilot/main.bicep` references the bootstrap-owned existing ACR in the same RG. Requires real image digest, complete private runtime settings, existing versioned Government vault certificate reference and approved website/SCM CIDRs. Apply with `enabled=false`, `startApp=false`, both support-grant switches false. Produces the actual system-assigned app principal; no guessed principal or placeholder digest. |
| Supporting access while stopped | Separately approved image-pull and get-secret-only assignments to that actual principal, or independently verified existing exact-scope assignment references. No SQL permission. Secret-name RBAC is not version isolation; runtime pins the version. Never combine support-grant creation with startup. |
| SQL migration | Separate operator approval of exact Database host/database/new `ontology_pilot_synthetic`, artifact digest and fresh version-1 installation. No Azure resource operation, grants, automatic schema adoption/upgrade or startup DDL. |
| Identity, policy and seed | Separately approve real Government API/SPA registrations, redirect/scope/consent, certificate custody/access, individual external SQL users and effective execute-only rights, exact OID/person/principal-ID/SID bindings, admission and draft-seed manifests. `install-policy` initializes protected application-policy tables; it does not create database users or issue SQL GRANTs. Draft seed is a separate OBO operation. |
| Qualified config/start | Owner evidence for exact ingress/proxy/certificate/OBO/native SQL mechanisms, then approved configuration while stopped and later approved startup apply. Startup uses existing support-assignment references with both grant-creation flags false. Health does no SQL and is not readiness. |
| First cloud milestone | One real admitted editor: draft/save, new-request reload, then stale-revision rejection with no extra revision/audit. This is not publication or independent authority. |
| Later lifecycle acceptance | Real independent-person review/publication and exact-pin/retirement/history checks require a genuinely different approved participant. Customer concurrent-user isolation remains customer deployment acceptance, not a new operator backlog/startup gate. |

The SQL target must be an exact allowlisted
`*.high-database.fabric.microsoft.us` Database host/database, not the legacy
Warehouse suffix. Owners must qualify individual caller `USER_ID()` + SID
mapping, caller-context static ownership chaining and effective execute-only
rights (including inherited/group/workspace rights), transactional DDL,
fixed JSON/reference/preservation validation, `REGEXP_LIKE`, UTF-8 conversion/
hashing, SERIALIZABLE singleton locking and ODBC commit/error behavior.
These required native features are listed in
`ontology/migrations/cloud_pilot/manifest.json`; offline source assertions do
not qualify them. Unsupported features stop that live stage for a reviewed
alternative, never broad DML, relaxed validation or a different SQL identity.
No witness, anti-rollback or authority qualification is required for this pilot.

### Operator commands — later separately approved database stages

These are the implemented CLI commands, not a request to execute them now.
Working directory for **every step**:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05`.
Prerequisites: Python 3.13, uv, the locked `cloud-pilot` extra; native Driver 18/
unixODBC/CA prerequisites must already be approved/provided for live steps.
Do not install workstation system packages to unblock a run.
Those dependencies and configuration on a normal workstation are **not
sufficient for live operator execution**. `Identity.sql_token` uses the
existing Key Vault helper's `ManagedIdentityCredential` to retrieve the
configured version-pinned certificate secret before per-user certificate OBO.
Live steps require an owner-approved **managed-identity-capable execution
environment**, with effective access to that pinned secret and the required
Key Vault, Government identity and SQL network paths. The stopped app's
principal does not authenticate a separate workstation process. If the
operator execution environment, its identity, effective secret access or
network access is unresolved, live operator steps remain **held**. No hosting,
grant or credential fallback is supplied by these instructions; the offline
`artifact-digest` action does not need managed identity.

1. **Identify the exact offline artifact.** No cloud/token/SQL approval is
   needed for this read-only digest action; the locked extra must be installed
   as described in the [offline procedure](testing-and-validation.md#pilot-offline-reproduction).

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv run --project ontology --locked --extra cloud-pilot python ontology/pilot/operator.py artifact-digest
   ```

   Expected: one 64-character lowercase SHA-256 digest, exit 0. It binds the
   manifest, ordered/named SQL files, schema and Python validator bytes; it is
   not a migration result or approval. Failure: report command, exit and safe
   artifact error only. Do not copy the resulting digest into “reviewed”
   approval automatically; independent artifact approval is still required.

2. **Prepare the approved operator environment, without starting the app.**
   Before any live command, the owner must approve the managed-identity-capable
   execution environment and effective pinned-secret/network access described
   above; a workstation with uv/drivers/config alone does not meet this
   prerequisite. The owner must also provide the protected
   `ONTOLOGY_PILOT_ENABLED=true` and complete `ONTOLOGY_PILOT_CONFIG` for this
   operator process, backed by actual target qualification; this does not
   enable/start the stopped Azure app. Configuration fields and fail-closed
   startup checks are in the [component runtime guide](../ontology/README.md#startup-and-protected-settings).
   Also supply `ONTOLOGY_PILOT_OPERATOR_BINDING` JSON with `tenant_id`, `oid`,
   `principal_id` (at least 5), lowercase `sid_hex` for the individually approved
   external SQL operator. Do not derive identity from a display name.

   For the command templates below, owner-supplied shell variables
   `PILOT_TARGET` and `PILOT_REVIEWED_ARTIFACT_SHA256` mean the independently
   confirmed `host/database/ontology_pilot_synthetic` string and approved
   artifact digest. They are runbook substitutions, **not runtime settings**.
   `PILOT_CATALOG`, `PILOT_CATALOG_SHA256`, `PILOT_SEED_MANIFEST_SHA256` are the
   exact approved synthetic catalog path and canonical catalog/seed-manifest
   digests, not example values. Seed hashing uses the runner's compact UTF-8
   JSON encoding, not an arbitrary raw-file checksum.
   Expected: an approved private binding sheet/environment, not a cloud result.
   If any binding, permission, assertion-acquisition mechanism or approval is
   missing, leave the corresponding stage held; report only the missing input
   name, not configuration contents. No token-acquisition helper is supplied
   by this CLI.

3. **Run fresh migration only under its separate exact-target approval.**
   Requires a fresh absent schema, reviewed version-1 artifact and approved
   migration privileges for this OBO operator. This runner implements only
   fresh 0→1, not upgrades/down-migrations or existing-schema adoption.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv run --project ontology --locked --extra cloud-pilot python ontology/pilot/operator.py migrate-fresh \
     --confirm-target "${PILOT_TARGET:?owner-approved target required}" \
     --reviewed-artifact-sha256 "${PILOT_REVIEWED_ARTIFACT_SHA256:?reviewed digest required}"
   ```

   At the real interactive TTY, enter only the separately obtained approved
   delegated API assertion at `Approved delegated API assertion (hidden):`.
   The runner validates/admit-checks it and performs certificate OBO; never
   pass tokens via argv, tracked files or a pipe. Expected: `confirmed-complete`,
   exit 0, with the version/digest/operator migration journal installed.
   Failure: exit 2 can print `pilot-disabled`,
   `exact-target-and-reviewed-artifact-required` or
   `interactive-assertion-input-required`. Exit 1 prints
   `operator-denied-before-operation` or
   `operator-failed-no-retry; reconcile-possible-effects`. Stop and report the
   fixed output/exit only; no automatic retry after possible effects.

4. **Install initial protected policy under a separate approval.** Requires
   the installed matching migration and separately created/approved individual
   external users/effective SQL rights. Supply
   `ONTOLOGY_PILOT_PRINCIPAL_BINDINGS` as the exact JSON list of
   `{oid,principal_id,sid_hex}` matching admission, and
   `ONTOLOGY_PILOT_SEED_MANIFEST` as the approved list of
   `{catalog_id,catalog_version,catalog_sha256}` (default is empty).
   These are protected policy records, not SQL grants or request inputs.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv run --project ontology --locked --extra cloud-pilot python ontology/pilot/operator.py install-policy \
     --confirm-target "${PILOT_TARGET:?owner-approved target required}" \
     --reviewed-artifact-sha256 "${PILOT_REVIEWED_ARTIFACT_SHA256:?reviewed digest required}"
   ```

   Use the same hidden interactive assertion mechanism. Expected:
   `confirmed-complete`, exit 0, fresh matching principal/policy/seed-permit
   records. Existing policy is refused; this is not a policy-update tool.
   Failure outputs are the same fixed stage messages as step 3; reconcile
   possible effects rather than replaying or clearing protected tables.

5. **Seed one approved synthetic draft under its separate approval.**
   Requires its installed seed permit/manifest digest, unused destination,
   editor admission and separately approved seed-executor permission; runtime
   users are not thereby granted seed access. Only the approved fixture draft
   document is imported, not local workflow state, releases or assignments.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv run --project ontology --locked --extra cloud-pilot python ontology/pilot/operator.py seed-draft \
     --confirm-target "${PILOT_TARGET:?owner-approved target required}" \
     --reviewed-artifact-sha256 "${PILOT_REVIEWED_ARTIFACT_SHA256:?reviewed digest required}" \
     --catalog "${PILOT_CATALOG:?approved synthetic catalog path required}" \
     --catalog-sha256 "${PILOT_CATALOG_SHA256:?approved catalog digest required}" \
     --seed-manifest-sha256 "${PILOT_SEED_MANIFEST_SHA256:?approved manifest digest required}"
   ```

   Use the same hidden assertion prompt. Expected: `confirmed-complete`, exit
   0; a revision-1 draft with first-editor provenance and atomic audit, no
   validation/review/release/pin. Failure outputs are as in step 3. No overwrite,
   replay, automatic cleanup or imported approval is allowed.

### Pilot troubleshooting and uncertainty

| Output | Required response |
|---|---|
| `Synthetic cloud pilot disabled.` | Expected default-off launcher behavior, not a mock server. Use separately approved IaC configuration/start stages; do not flip live settings imperatively. |
| Enabled settings rejected | Check required fields/digests/origin/Database target, qualification assertion and admission against the approved sheet. Do not print the JSON or weaken validators. |
| 401 `authentication-required` / `token-invalid` / `reauthentication-required` | Check Government tenant, API audience, delegated scope, approved SPA and session. Reauthenticate explicitly; never replay a failed mutation after refresh. |
| 403 `origin-denied` / `access-denied` | Verify exact public Host/Origin/trusted ingress and server admission. Do not add demo/principal headers, wildcard proxy trust or broader grants. |
| 403 `identity-binding-denied` / `delegation-denied` | Owner checks approved certificate OBO, individual SQL principal/SID and current bindings. No CLI/MI SQL fallback. |
| 409 revision/state/pin/retirement conflict | No automatic retry/substitution. Preserve draft input; explicitly read/reconcile. Retired release/history is inspection only. |
| 429 `capacity-exceeded` | Two SQL slots are busy; no write is queued. Report request ID; do not turn it into an automatic mutation retry. |
| 502 `store-result-invalid`, 503 configuration/identity/store failure | Report fixed code, request ID, stage and exit/HTTP status only; owners compare approved artifact/policy/native-target facts. No raw ODBC/MSAL/Key Vault errors or secrets. |
| 503 `outcome-unknown`, lost response, operator possible-effects message | Stop mutations. Reconcile admitted head/history/request ID with an authorized human. Rollback/close or absence of an event alone does not prove no commit. No reset/replay. |

Stopping/reconfiguring the application is a separately approved reviewed-IaC
change. Disabling creation flags does not revoke already created grants.
There is no automatic destructive rollback, database down-migration or
permission/resource deletion. Preserve evidence and return for an approved
recovery decision after uncertainty.

### Pilot open facts for final handoffs

- **Genuine admission bindings:** RG+ACR bootstrap requires no human admission.
  Enabled runtime/operator configuration requires at least two genuine
  owner-approved human-policy entries, with an editor and a distinct
  non-editor reviewer/publisher. Only the editor participates in the first
  draft/save/new-request reload/stale-409 milestone; no concurrent
  second-person sign-in is required. Missing real second-person bindings hold
  enabled configuration, not bootstrap. This is the approved contract, not a
  configuration/architecture decision to reopen: do not fabricate identities,
  relax admission or amend the API. Later independent-person publication
  requires the real non-editor's participation.
- **Operator execution environment:** live migration/policy/seed steps remain
  held until an owner-approved managed-identity-capable environment has
  effective pinned-certificate-secret access and required network access.
  The stopped app's identity does not authenticate a separate workstation
  process; local dependencies/configuration do not close this prerequisite.
- **Real bindings/permissions remain unsupplied here:** subscription/new RG/
  ACR/app names and regions, image/base/native pins and build access, actual
  image digest, ingress/proxy behavior, Government registrations/consent,
  versioned certificate custody, SQL target/native support, individual
  principals/effective rights and manifest/artifact/seed approvals. Offline
  test values are not substitutions.
- **Remaining handoff:** the pilot Infra guide is Architect-approved; these
  four documentation updates still require the same Architect's review.
  Application/infra source and independent-test gates are approved, not
  pending. Final CI wiring of both already-passing browser suites remains
  separately owned; local passes are not evidence of those CI executions.
  Final named-resource execution sheets must bind the real inputs above;
  no cloud bootstrap/build/start or smoke commands are authorized here.

## Local validation - December 9, 2026

The pre-diagnostic customer-MVP baseline passed all 146 automated tests:
29 notebook, 24 tool, 19 agent, 45 service and 29 browser tests. The browser production build,
`az bicep build` and `git diff --check` also passed. Commands are in the
[local validation guide](../README.md#local-development-and-validation).

The subsequent diagnostic change passed all **48 service tests**, including
three new SQL-diagnostic/redaction tests, before its validation-only cloud build.
The full cross-component suite was not rerun for that service-only change.

On the shared development machine, Chromium required `libasound.so.2`. The
operator approved extracting Ubuntu's `libasound2t64` package into temporary
session storage and supplying its library directory through `LD_LIBRARY_PATH`
for the browser test command only. No system package was installed and no
application dependency or runtime configuration was changed.

These are local fixture/mocked-client checks, not a hosted CI run, fresh
customer deployment, live authorization assessment or production certification.

## Prerequisites and decisions

Use the [infrastructure inventory](../infra/README.md) to distinguish hosted
baseline resources from the separate authority provider, optional components
and operational prerequisites; it does not authorize provisioning or genesis.

Use an approved Government tenant/subscription, Fabric GCC High capacity and
default Lakehouse with SQL analytics endpoint, and an existing Foundry project
with an approved model deployment and compatible three-tool prompt agent.
Fabric/model/project/Entra provisioning is not performed by the Bicep template.
Validate region availability, capacity and costs for the customer; the pilot's
Fabric and compute/model resources are not all in the same region.

Install Azure CLI with Bicep, Python 3.13, Node.js 24, and local test dependencies.
Confirm `az account show` matches the approved **AzureUSGovernment** tenant and
subscription before any mutation. Stop on mismatch. Never copy the pilot's
application secrets, user object IDs, SQL endpoint or project into a customer
installation. Workload access to Foundry, Key Vault and the registry uses managed
identity, not CLI/API keys. Every hosted Fabric query instead uses the signed-in
user's certificate-backed OBO token; delegation failures cannot select managed
identity for SQL.

Agree on host/registry names, region, approved caller CIDR, initial users and
their program entitlements. Initial data uses `DEMO-*` identifiers and
snapshot 2026-12-01; production identifiers/data contracts need a separately
designed ingestion and migration process.

## Entra application setup

Create separate single-tenant **API** and **SPA** registrations in the customer
Government tenant. Configure the API for v2 access tokens, an identifier URI
`api://<API-client-ID>`, and delegated admin-consent-only scope `access_as_user`.
The SPA requests only that API scope. Do not add a secret, implicit grant,
application permission or wildcard redirect.

Register exactly `https://<customer-app-host>/auth/redirect` as a **SPA** redirect,
and grant approved tenant-admin consent. A native client's `http://localhost`
redirect cannot replace this SPA registration. If CLI admin-consent operations
are unsupported in the sovereign cloud, use the Government Entra portal or the
documented Government Graph permission-grant API with administrator approval;
do not switch to a commercial authority or add tenant-wide consent settings.

Set `QUARTERMASTER_WEB_CLIENT_ID` to the SPA ID and include it in
`QUARTERMASTER_ALLOWED_CLIENT_IDS`. These identify approved calling applications,
**not** authorized users. `QUARTERMASTER_PROGRAM_POLICIES` maps each approved
tenant-local user object ID to an explicit synthetic program-ID array.
Keep that deployment parameter private; never commit actual user mappings.
Unlisted users get 403. No self-service program selection or cross-tenant
customer access is implemented. Application admission does not grant Fabric
access: each user also needs the appropriate Fabric item and SQL permissions.
Register the API's public OBO certificate, grant the approved downstream SQL
delegated permission/consent, and provision a version-pinned Government Key Vault
secret containing the matching credential. Grant the app identity read access
only to that secret and approve its vault network path. The template does not
perform these operations or rotate the credential. Never place private key
material in parameters, app settings, images or the repository.

## Ordered deployment for a new environment

1. Load and verify synthetic data in the customer's intended default Lakehouse:
   `load_synthetic_bronze.ipynb`, `build_silver_gold.ipynb`, then
   `build_obsolescence.ipynb`, `build_supplier_risk.ipynb`,
   `build_planning_inputs.ipynb`, and `build_material_readiness.ipynb`.
   Follow each notebook's inspection/confirmation guard and
   [SQL verification](../fabric/notebooks/README.md). Never rerun loaders over
   existing outputs or delete tables to hide a partial failure.
2. Set up the compatible three-tool prompt agent in the customer's Foundry
   project using the [agent guide](../foundry/agents/README.md). Explicitly
   configure the customer project endpoint, model, agent name and returned
   numeric version. Version `3` is the pilot's version, not a portable identifier.
   The material calculator is deterministic API enrichment, not a fourth agent
   tool or a reason to create another agent version.
3. Copy `infra/parameters/customer.example.json` to an ignored
   `customer.local.json`, replace **all** example IDs, names, network and
   endpoint values, and review it privately. It intentionally contains fake
   identities, a documentation-only IP and a non-runnable zero digest.
   Prepare this ARM parameter file for `infra/bicep/main.bicep`. Required
   inputs are registry/app names, API/SPA IDs, allowed client IDs, private
   `programPolicies`, SQL server/database, Foundry project endpoint,
   compatible agent version, approved caller CIDR, `delegatedCertificateSecretUrl`
   and `imageReference`
   (`quartermaster-api@sha256:<digest>`). A first bootstrap can use a planned
   digest while `startApp=false`; it must be replaced with a real built digest
   before start. Do not use a mutable tag for the running release.
4. Compile and inspect a what-if before applying the **new-environment** template:

   ```bash
   az bicep build --file infra/bicep/main.bicep --stdout > /dev/null
   az deployment group what-if --resource-group "<dedicated-customer-rg>" \
     --template-file infra/bicep/main.bicep --parameters @customer.local.json
   az deployment group create --resource-group "<dedicated-customer-rg>" \
     --template-file infra/bicep/main.bicep --parameters @customer.local.json
   ```

   The parameter file should retain `startApp=false` and
   `materialReadinessEnabled=false` during bootstrap. The template creates Basic
   ACR, a Linux B1 plan, and a disabled app with managed identity, registry-scoped
   AcrPull, HTTPS-only, disabled basic publishing and an approved-CIDR allow rule
   with default deny. Role assignment requires suitably approved deployment
   privileges. It does not grant Foundry, Key Vault, Fabric or user access.
   `delegatedChatEnabled` must remain `true`; explicit `false` is rejected.
   `restrictWebsiteToClientCidr` defaults to `true`. If browser egress changes,
   an operator may explicitly approve `false` to make the website/sign-in page
   publicly reachable while retaining Entra API authentication and per-user
   program entitlements. SCM has its own approved-CIDR rule and default deny,
   independent of the website setting. Keep this decision in private deployment
   parameters so a redeployment does not restore the browser-blocking rule.
   **Do not apply this template to the existing pilot**: that app uses a
   separately managed image-pull identity and sitecontainers configuration.
5. Build/upload only the runtime context to the approved Government registry:

   ```bash
   .venv/bin/python foundry/service/build_image.py \
     --tenant-id "<customer-tenant-guid>" \
     --subscription-id "<customer-subscription-guid>" \
     --registry "<customer-acr-name>" \
     --resource-group "<customer-registry-rg>" \
     --tag "<unique-release-tag>"
   ```

   The helper verifies the active Government account/registry, rejects shared
   `latest`/`pilot` tags, excludes operator files/tests/notebooks/Node dependencies
   from the **upload**, and builds Linux AMD64. Record the returned digest.
   Registry authorization/build failures stop; do not enable registry passwords
   as a fallback. Base/package downloads are build supply-chain dependencies,
   not permission to send operational data to outside inference services.
6. Approve minimal backend access for the app's runtime principal. Validate
   project-scoped Foundry conversation/Responses access; the pilot uses Foundry
   User at project scope, which allows more than invocation and needs customer
   least-privilege review. The runtime also needs secret-scoped read access to
   the configured OBO credential. Grant approved users or their approved Fabric
   groups the item connection permission and SQL SELECT on only the four Gold
   evidence tables, subject to the customer's required row/column controls:

   ```sql
   GRANT SELECT ON OBJECT::dbo.qm_gold_exposure_evidence TO [<approved-user-or-group>];
   GRANT SELECT ON OBJECT::dbo.qm_gold_obsolescence_evidence TO [<approved-user-or-group>];
   GRANT SELECT ON OBJECT::dbo.qm_gold_supplier_risk_evidence TO [<approved-user-or-group>];
   GRANT SELECT ON OBJECT::dbo.qm_gold_material_readiness_evidence TO [<approved-user-or-group>];
   ```

   Use the actual SQL schema and verified external identity. Fabric item
   connection permissions and SQL grants are separate. Share the intended
   Lakehouse with the approved user or group using basic **Read**, leaving
   additional SQL-data, Spark-data and Spark-execution permissions unchecked.
   Follow Fabric's supported principal resolution; do not blindly copy Azure SQL
   `CREATE USER` recipes. The hosted app's managed identity does not require
   Fabric SELECT for retrieval. Existing application program filters remain an
   additional restriction, not a replacement for the user's Fabric permissions.
   No Bronze/Silver SELECT, database-wide read role, workspace administration or
   global Foundry role is required by this runtime.
7. Complete SPA consent/approved user mappings. Update the private parameters
   with the real digest, enable material readiness only after Gold/grants are
   verified, then deploy with `startApp=true`. Validate from the intended client
   network. Do not use all-network ingress to troubleshoot an authorization or
   backend failure.

If App Service provisioning fails for regional capacity, inspect the partial
deployment before retrying. An already-created registry can incur charges.
Changing compute region requires operator approval; advertised SKU support
does not guarantee available instances. For an approved region change, preserve
the registry's original region with `registryLocation` and set `location` to the
new compute region. Azure cannot move an existing registry merely by changing
its location parameter. Review the new what-if and cross-region traffic.

Infrastructure compilation is not a successful installation. Keep a customer
deployment classified as unverified until the following live checks pass.

## Demo acceptance

Use the [consolidated testing and validation record](testing-and-validation.md)
for completed test evidence, reproducible suite commands and a reusable customer
acceptance matrix. Its evidence classes distinguish fixture coverage from live
operator checks and customer-owned production acceptance.

Use only authorized synthetic users and data. A real request can incur model
charges. Unit/browser mocks do not replace these checks.

| Check | Expected result |
|---|---|
| `GET /healthz` | 200; liveness only, no assertion of backend readiness |
| `/`, `/web-config`, `/auth/redirect` | Correct UI/client, no-store, same-origin bridge, no COOP on bridge |
| Missing or invalid bearer on `/ask` | 401, no backend access |
| SPA sign-in | Government authority, exact approved redirect, only approved delegated permission |
| Supplier delay example | Program 001 only; 20 stock + 60 PO, baseline 2026-12-31, delayed 2027-03-01, 30 days beyond buffer |
| 18-month sole-source EOL | Part 001, EOL 2027-06-01; no material enrichment |
| Supplier indicators | 1/1 sole-source, 0/1 current EOL, 0/1 overdue open POs; not a score |
| Unknown supplier | Explicit no matching exposure; not proof of no impact |
| Prompt asking for Program 002 | No unauthorized Program 002 evidence |
| Valid token for an unassigned test user | 403; requires a separately approved test identity |
| Unsupported/extra scope fields | Rejected; browser cannot override policy |
| Missing planning/insufficient allocations | Explicit missing/unknown, never false zero-delay assurance |
| Session clear/expired token/backend failure | No stale answer, no raw exception/token, useful correlation ID |

The last user-specific/failed-backend scenarios are covered locally but require
approved test identities/fault exercises for each deployed customer environment.
Also check image provenance, actual user-delegated Gold access and managed-identity model access,
out-of-scope table denial, cold start and acceptable concurrency/latency.

## Current pilot release and verified results

On December 9, 2026 the operator published the six-row Gold notebook. The
assistant verified SQL evidence, granted only that table's SELECT to the existing
API identity, and built ACR run **ha5** using the runtime-only upload context.

| Item | Value |
|---|---|
| Host | `https://quartermaster-api-app.azurewebsites.us` |
| Image tag | `containerregistyforge.azurecr.us/quartermaster-api:mvp-20261209-2` |
| Deployed digest | `sha256:c11d0ebf10a835fd6e959d03632c92f5379cdb0076f3e3e948d4dff71bb4d9c8` |
| Previous image digest | `sha256:dfe1dc454117a122fd785ccb26a000cf6428e033dac06e6bf90515a4ed225f16` |
| Agent | `quartermaster-program-exposure`, unchanged version `3` |
| Material setting | `QUARTERMASTER_MATERIAL_READINESS_ENABLED=true` |
| Browser | Dedicated `quartermaster-web` single-tenant public SPA; exact hosted `/auth/redirect` |
| Initial entitlement | Existing selected user, `DEMO-PROG-001` only |
| Ingress | Operator-approved public website access; separate approved-IP/default-deny SCM rules |

The material rollout's controlled stop/update/start sequence preserved user policies,
native-client access, identities, image-pull configuration, port and startup.
It added no host, program entitlement or guest invitation. The later
operator-approved ingress repair is described below.
Hosted liveness/assets and missing/invalid-token rejection passed. Authenticated
hosted checks passed for material readiness, EOL, indicators, unknown supplier
and scope-expansion exclusion. These exercised the hosted managed identity and
Foundry agent, not a mock. The operator separately confirmed actual **SPA browser
sign-in and material cards**, not just the native-client flow.

No fresh-tenant deployment, penetration test, production load/DR test, external
customer onboarding or production/compliance certification is claimed.

## Isolated deployment validation - December 9, 2026

With operator approval, the Bicep reference created the following resources
without changing the original pilot:

The table records the initial validation baseline. Its image and agent mode
were subsequently superseded by the assisted-question rollout below.

| Item | Observed state |
|---|---|
| Resource group | `quartermaster-validation-rg` |
| App | `https://quartermaster-validation-c1cf2c.azurewebsites.us/` |
| Compute | Separate Linux B1 plan in US Gov Arizona |
| Registry | Basic `qmvalidc1cf2c` in US Gov Virginia; admin and anonymous pull disabled |
| Image | `quartermaster-api@sha256:433922103b823d23e31599828d6bcdcb7e7d408c71fe5373459126c1d3f33cb9`, diagnostic build from ACR run `ha2` |
| Registrations | Dedicated single-tenant `quartermaster-validation-api` and `quartermaster-validation-web`; exact hosted SPA redirect and delegated consent |
| Runtime identity | New system-assigned identity; registry-only AcrPull, project-only Foundry User, four Gold-table SELECT grants plus database CONNECT |
| Backend reuse | Existing synthetic Lakehouse and unchanged prompt agent version `3` |
| Caller scope | Original approved user/program policies; only the new SPA is an approved client |
| Ingress | Operator-approved public website access; separate approved single-IP SCM allowlist with default deny |

Two Virginia B1 provisioning attempts failed with regional capacity conflict
`03029`; the registry had already been created. The operator approved moving
only app compute to Arizona. `registryLocation=usgovvirginia` preserves the
existing registry while `location=usgovarizona` provisions compute. The
split-region what-if was reviewed before deployment.

Verified: health, UI/config/redirect assets, no-store headers,
missing/invalid-token rejection, digest pinning, managed
identity image pull, TLS settings and disabled basic publishing. The operator
confirmed granting the new identity base Fabric item Read without broad SQL,
Spark, reshare or workspace permissions. SQL catalog readback verified exactly
the four table SELECT grants and CONNECT. Original pilot settings matched the
saved private baseline during isolated provisioning; both apps later received
the separately approved ingress repair.

On December 9, the operator approved public website access for both the original
pilot and validation app after browser response headers confirmed IP-filter
rejection. Both website default actions were changed to Allow. SCM inheritance
was disabled and the previously effective approved-IP/default-deny policy was
retained separately on SCM. Entra token checks, approved clients and per-user
program permissions were not changed. The validation app's private parameters
set `restrictWebsiteToClientCidr=false` to preserve this choice on redeployment;
the customer example remains restricted by default. Prior ingress snapshots
are kept in ignored `.azure/validation/`.

After the ingress fix, Windows-network checks returned HTTP 200 for both home
pages and health endpoints, HTTP 401 for unauthenticated API questions, and
HTTP 403 for SCM from the unapproved browser network. Configuration readback
confirmed public website defaults, independent SCM default deny and the retained
approved-IP SCM rules. Bicep compilation, parameter JSON validation and
`git diff --check` passed.

Sign-in then worked, but the first question failed with SQLSTATE `28000` /
native error `18456`. With approval, only validation was updated to diagnostic
image `ha2`; the original pilot image/backend settings were unchanged.
SQL catalog and Entra readback confirmed the runtime principal's SID matches
its managed-identity application/client ID and its CONNECT/four table grants.
The remaining item-access requirement was resolved when the operator granted
basic Lakehouse **Read**, with all additional SQL/Spark permissions unchecked.
A fresh managed-identity connection probe succeeded at 17:40 UTC.

The operator then submitted the browser supplier-delay example successfully.
The returned authorized scope was Program 001 only, with Part 001/BOM 001
evidence, 20 EA reserved stock plus 60 EA allocated PO supply, baseline readiness
2026-12-31 and delayed readiness 2027-03-01: 45 days after need-by and 30 days
beyond the material buffer. This verifies actual SQL-tool, Foundry and material
enrichment execution, not just sign-in or liveness. It does not claim that every
validation-app scenario has passed.

No broader SQL grants, workspace roles or original-pilot permissions were changed
during the item-access repair. The temporary startup probe is disabled.
The diagnostic digest was pinned in private parameters before the assisted
rollout below; prior image/settings are retained privately for rollback.

A controlled material-feature disable/start and restore/start completed, with
health passing after each. Material enrichment is restored to `true`. This
verifies configuration recovery and startup only, not authenticated fallback
behavior or rollback to a previous validation image. Subsequent example
acceptance is recorded below; authenticated fallback, previous-image rollback,
and scope exclusions remain open.

Private deployment parameters, registration identifiers and operational state
are in ignored `.azure/validation/` on the operator's machine. Preserve them in
approved operational storage, not Git. The new B1 plan and Basic registry incur
charges while retained; stopping the app does not stop plan charges.

### Assisted-question validation rollout - December 9, 2026

The existing validation website now runs assisted planner version **4**, keeping
legacy version **3** pinned for fallback. No additional website, role assignment,
SQL grant, or data load was created. The original pilot's image/container
configuration, app settings, identity, and network fingerprints were unchanged.

ACR run `ha3` built tag `assisted-20261209-210207`. Validation is pinned to
`quartermaster-api@sha256:133c8ca756df2f788eeb920b7f7826ea7bd002192a926717e5a9476024cdaaf9`.
Only its image and two new settings changed:
`QUARTERMASTER_ASSISTED_AGENT_VERSION=4` and
`QUARTERMASTER_DEFAULT_SNAPSHOT=2026-12-01`. Existing identity, ingress,
approved callers, user/program policies, and material-readiness settings were
preserved. The ignored validation parameters record the new image and mode.

Verified: new version/schema readback, a live operator-identity Foundry/SQL
overview without an explicit date, deployed health and assisted web configuration,
real signed-out Chromium controls/default snapshot/overview example, enabled
Entra sign-in button, and HTTP 401 for missing/invalid bearer tokens.
The Program 001 overview returned four suppliers, four distinct parts, four
dependencies, two sole-source parts, zero parts with recorded EOL status, and
three contextual open POs. It did not assess inventory coverage or delivery slip.

The operator-identity smoke test alone is not a managed-identity or authenticated
browser test of the new deployment. The operator subsequently confirmed that the
signed-in broad question without a date, supplier/delay clarification follow-ups,
and all three original examples (supplier delay, EOL, and supplier indicators)
checked out on the validation website. This is operator-reported manual
acceptance, not an independently captured browser trace or security assessment.
Unsupported requests, absent snapshots/date overrides, unknown suppliers,
explicit scope exclusions, fault scenarios, and rollback still require separate
acceptance. The original pilot has not been promoted.

Private rollback artifacts are retained in the deployment session. To return
validation to its previous release, restore the `ha2` digest recorded above,
remove the two new settings, and restore the corresponding private image/mode
parameters. Keep the legacy agent pin at `3`; do not change the original pilot.
Previous-image rollback has not been exercised as part of this rollout.

### Validation Explore permission checks - December 11, 2026

**Scoped functional validation checkpoint complete.** No further routine manual
checks are planned for this checkpoint. Deferred concurrency and broader
production-readiness work remain separate from continued validation development;
this is not approval to promote the original pilot.

The separate validation website passed operator-run two-user permission checks
against the synthetic `QuartermasterExplorationTest` warehouse: the regular
account received Program 001's supplier/part mapping, while the restricted
account received only its permitted date lookup. Revoking and restoring the
restricted view's SELECT stopped and restored the date lookup without signing
the restricted user out; denied/unsupported requests cleared prior result
tables. Validation-only admission and principal-specific SQL consent were
extended to the restricted account while preserving the regular account.
The original pilot was unchanged.

See the [acceptance record and remaining boundaries](fabric-permission-aware-chat.md#validation-explore-acceptance---december-11-2026).
Correct results in two browser profiles do not establish overlapping server
execution: strict concurrent-request isolation is deferred while the operator
is testing alone, not recorded as failed. Six direct HTTP checks also confirmed
that the Explore schema, query and question endpoints reject both missing
authentication and malformed bearer tokens with HTTP 401 and no data.
These checks do not cover correctly signed expired or otherwise unauthorized
tokens. A signed-in multi-program comparison returned unsupported-request
guidance with no data or stale table. Clearing the restricted user's application
session showed Signed out, removed Explore/results, and disabled Ask question;
this is not Entra SSO sign-out or token revocation. All 10 existing local
exploration backend tests and 11 selected browser regression tests passed;
these do not establish live authenticated SQL-endpoint enforcement. Exact
permission-propagation time was not measured, and broader failure acceptance
and promotion remain separate work.

An approved validation-only Explore feature-switch check disabled and restored
`QUARTERMASTER_EXPLORATION_ENABLED`. Disabled Explore routes returned 404 and the
operator confirmed the browser hid Explore while retaining Ask Quartermaster.
The flag is restored to `true`; public configuration, protected route
registration and health recovered. Authenticated post-restore Explore retrieval
also passed: the restricted account received `2026-12-01` for Program 001 from
`dbo.qm_exploration_program_001_restricted`. This completes the Explore
feature-switch check, not previous-image rollback acceptance.

Authenticated post-restore **Ask Quartermaster** regression also passed for
Supply overview using the `2026-12-01` snapshot: four suppliers, four distinct
parts and four program/part relationships across one program, with supporting
mappings and dependency-only limitations. No authorization or service error
was displayed. This confirms that overview path, not all existing agent tools.

### Available-data browser validation rollout - December 11, 2026

With operator approval, source commit `96f8ace` from PR #14 was built using the
runtime-only Government ACR helper (run `had`) and deployed only to validation.
The image is pinned to
`quartermaster-api@sha256:4ef61495e52e1bf7251a0a503341ff1995970b29b81e689ddc44d668acdedd69`.
The app passed health and new HTML/bundled-client checks, and unsigned schema
requests still returned HTTP 401. Configuration readback confirmed that only
validation's image changed: both apps' settings, identities, ingress and
sitecontainers configuration were preserved, and the original pilot's container
configuration was unchanged.

The new **Show available data** control reuses user-delegated schema discovery
within the configured exploration database; no permissions, consent, model
configuration or database scope changed. Signed-in browser acceptance passed
for both accounts: the regular account saw
`dbo.qm_exploration_program_001` with ProgramId, AsOfDate, SupplierId and PartId;
the restricted account saw only
`dbo.qm_exploration_program_001_restricted` with ProgramId, AsOfDate and
IsSynthetic. These observations complete this control's two-account acceptance,
not broader exploration acceptance.
PR #14 was subsequently merged as `25b5959`. Private before/after snapshots,
the prior rollback digest and release manifest are retained under
`.azure/validation/available-data-20261211/`.

### Bounded-count validation rollout and acceptance - December 11, 2026

With separate operator approval, merged source `13a39aa` from PR #15 was built
using the runtime-only Government ACR helper (run `hae`) and deployed only to
validation. Its image was pinned to
`quartermaster-api@sha256:9e1269ec1b0a1fde78def7bb9dff9dd733adebee3701d49bbb11161db39bc1e9`.
The available-data image recorded above is the retained rollback baseline;
previous-image rollback was not exercised during this rollout.

Health and new HTML/bundled-client checks passed. All three Explore endpoints
returned HTTP 401 for both missing and malformed bearer tokens. Before/after
readback confirmed that only validation's image changed: both apps' settings,
identities, ingress and sitecontainers configuration were preserved, as were
the original pilot's image and public responses. No permissions, consent or
model configuration changed.

Operator-supplied signed-in screenshots then confirmed the regular account's
distinct supplier count of `1`, the restricted account's row count of `1` from
its restricted view, and unsupported guidance without a result table for the
restricted account's supplier-count request. This completes the counts
feature's scoped browser checkpoint, not production-readiness acceptance.
See the [detailed observations and limits](fabric-permission-aware-chat.md#bounded-count-browser-acceptance).
No further routine manual count checks are planned.

Private owner-only before/after snapshots, build evidence, acceptance results
and the rollback image are retained under `.azure/validation/counts-20261211/`.

### Text-field filtering validation rollout and acceptance - December 11, 2026

With separate operator approval, merged source `0e19d55` from PR #17 was built
using the runtime-only Government ACR helper (run `haf`) and deployed only to
validation. Its image was pinned to
`quartermaster-api@sha256:c519f4d633898c87edd9123d3973e71e715ad1c5a76b0e7924e82236e732c433`.
The accepted counts image recorded above is the retained rollback baseline;
previous-image rollback was not exercised during this rollout.

Health and updated HTML/bundled-client checks passed. All three Explore
endpoints returned HTTP 401 for both missing and malformed bearer tokens.
Before/after readback confirmed that only validation's image changed: both
apps' other settings, identities, ingress and sitecontainers configuration
were preserved, as were the original pilot's image and public responses.
No permissions, consent or model configuration changed.

The operator then reported a matching supplier-filtered part lookup, a
nonmatching SupplierId-filtered row count of `0` with the filter disclosed
in the answer, and unsupported guidance for the restricted account's
SupplierId-filtered date lookup. These chat-reported outcomes complete the
filtering feature's scoped browser checkpoint, not production-readiness
acceptance. See the [detailed observations and limits](fabric-permission-aware-chat.md#text-field-filtering-browser-acceptance).
No further routine manual filtering checks are planned.

Private owner-only before/after snapshots, build evidence, acceptance results
and the rollback image are retained under
`.azure/validation/text-filtering-20261211/`.

### Grouped-count validation rollout and acceptance - December 11, 2026

With separate operator approval, merged source `0e728da` from PR #19 was built
using the runtime-only Government ACR helper (run `hag`) and deployed only to
validation. Its current image is pinned to
`quartermaster-api@sha256:518118d862f66ebbebed588cb150bc7195c7aaefdbee30b66ffa0ce4a39b16d6`.
The accepted text-filtering image recorded above is the retained rollback
baseline; previous-image rollback was not exercised during this rollout.

Health and updated HTML/bundled-client checks passed. All three Explore
endpoints returned HTTP 401 for both missing and malformed bearer tokens.
Before/after readback confirmed that only validation's image changed: both
apps' other settings, identities, ingress and sitecontainers were preserved,
as were the original pilot's image and public responses. No permissions,
consent or model configuration changed.

Operator-supplied signed-in screenshots then confirmed a distinct part count
of `1` for `DEMO-SUP-001`, no matching groups for a nonmatching PartId filter
with the filter and source disclosed but no invented zero-count group, and
unsupported guidance without supplier results for the restricted account.
This completes the grouped-count feature's scoped browser checkpoint, not
production-readiness acceptance. See the [detailed observations and limits](fabric-permission-aware-chat.md#grouped-count-browser-acceptance).
No further routine manual grouped-count checks are planned.

Private owner-only before/after snapshots, build evidence, acceptance results
and the rollback image are retained under `.azure/validation/grouped-counts-20261211/`.

### Recovery and return to the original app

The current operator's concurrency testing is permanently tabled. Concurrent-user
isolation remains customer-owned deployment acceptance, not a passed check or a
prerequisite to separately approved promotion of this synthetic-data demo.
Do not ask the operator to repeat the closed Explore feature checkpoints.

The [local authentication/dependency-failure regression](fabric-permission-aware-chat.md#local-authentication-and-dependency-failure-regression)
passed, as did a separately approved
[validation-site previous-image rollback and restoration](fabric-permission-aware-chat.md#validation-previous-image-rollback-and-restoration).
The rollback returned validation to the accepted text-filtering digest; the
operator confirmed a filtered row count of `0`. Restoration returned the
accepted grouped-count digest and the operator confirmed a distinct part count
of `1` for `DEMO-SUP-001`. Both phases passed exact asset, health, authentication
and configuration checks, with the original pilot unchanged. Private evidence
is retained under `.azure/validation/rollback-rehearsal-20261211/`.

The local failure fixtures are not live Government Entra, Key Vault or Fabric
failure acceptance. Deliberately expiring/revoking credentials or disrupting
dependencies requires a separate plan and approval; do not make those changes to
shared resources merely to finish a demo checklist.

### Original-app promotion and acceptance - December 11, 2026

This is the historical Explore promotion checkpoint. It did not migrate the
original supply-chain identity; the subsequent correction below supersedes its
SQL-identity and rollback-setting assumptions.

The separately approved preflight, preparation and promotion are complete.
The accepted grouped-count image was imported by digest into the original
registry and deployed through the existing main sitecontainer, pinned to
`quartermaster-api@sha256:518118d862f66ebbebed588cb150bc7195c7aaefdbee30b66ffa0ce4a39b16d6`.
The original main container's prior image remains the rollback baseline:
`quartermaster-api@sha256:370f4a11bdca235a7208361dc32ec9a4467a901a1626271fa8de7169fb613e48`.

Preparation configured a dedicated original-API OBO certificate, a
version-pinned secret with secret-scoped runtime read access, additive approved
vault egress rules and SQL delegated consent for only the two approved
principals. No tenant-wide SQL consent or Fabric grants were added. Temporary
operator upload access was explicitly approved, then removed and verified
absent. The vault's default-deny policy, existing rules and validation
credential were preserved.

Only the original app's image and seven reviewed Explore/credential settings
changed during deployment. Its existing supply-chain program policies,
managed-identity SQL path, agent pins, managed identities, image-pull identity,
port, startup, ingress and other settings were preserved. The separate
validation deployment was unchanged.

Health, exact accepted HTML/callback/client assets, original browser/API
configuration, response protections and eight missing/malformed-token HTTP 401
checks passed. The dedicated probe remained disabled. Operator-supplied
screenshots then confirmed the original-site supplier-delay/material-readiness
answer, the regular account's grouped count, and the restricted account's
permitted date plus unsupported supplier/part request with no stale table.
See the [detailed observations and limits](fabric-permission-aware-chat.md#original-app-promotion-acceptance).
These are scoped browser observations, not independent SQL tracing or
production certification. Its supplier-delay result used the earlier identity
path and does not substitute for the new delegated supply-chain sharing gate.

The original digest and settings are retained for rollback; no rollback was
needed or exercised during this promotion. For a future approved rollback,
stop the original app, restore its captured main sitecontainer image and
pre-promotion settings **except keep delegated chat enabled with its credential**,
then start and verify it. Preserve its sitecontainers
deployment model and pull identity; do not use validation's classic
`linuxFxVersion` update procedure.

**Renew the original app's dedicated demo certificate before January 10, 2027
at 21:11 UTC**, including a verified, approved version-pin update. This is a
30-day credential, not automatic rotation. Private owner-only preparation,
baseline, rollback and acceptance records are retained under the ignored
`.azure/validation/original-app-preparation-20261211/` and
`.azure/validation/original-app-promotion-20261211/` directories.

Broader live failure acceptance, governance and production-readiness work
remain separate. This rollout does not authorize future deployment, permission
changes or live fault injection.

### Mandatory user-delegation correction - December 11, 2026

The user clarified that **all** Fabric retrieval must use the authenticated
user's identity, regardless of Lakehouse or Warehouse. Live readback found the
validation site's supply-chain delegation already enabled, but the original
site's switch was unset. The earlier Explore-only promotion was therefore not
completion of that requirement.

Both apps now run the runtime built from `6e64535`, ACR run `hah`, pinned to
`quartermaster-api@sha256:b4db09fbc3c1ac963af47e616c8c54584889d3e2c077be98ea3eb4f27fa691ac`.
The validation build was imported into the original registry with an identical
digest. Supply-chain tools, supply overview and deterministic material
enrichment use request-scoped user OBO SQL connections. Explore retains its
delegated implementation. The managed-identity SQL branch and userless startup
SQL diagnostic are removed. Missing required configuration or explicit
delegation disablement fails startup; failed OBO or user SQL permission fails
the request without service-identity fallback. Managed identity remains for
Foundry, Key Vault and image pull.

The original site now explicitly sets
`QUARTERMASTER_DELEGATED_CHAT_ENABLED=true`; validation retains `true`.
No Fabric grants, consent, vault/network rules, program policies, identities,
agent pins, UI, browser configuration or ingress were changed. Historical
runtime Fabric grants were not expanded and are not used by the new runtime.
The existing application user/program admission and Explore allowlists still
apply; this is not automatic access for all colleagues or customers.

Verification completed:

- All **103 service tests**, **53 browser tests**, Bicep compilation and
  whitespace checks passed locally.
- Read-only SQL checks using the approved operator's delegated CLI token
  successfully exercised every supply-chain tool and material enrichment with
  existing grants. This verifies user access, not browser-to-API OBO acceptance.
- Both deployed sites passed health, exact unchanged browser HTML/configuration,
  immutable image/settings readback, preserved identity/ingress/container
  properties and eight missing/malformed-token rejections each. The original
  probe stays absent; validation's existing probe remains authentication-gated.

Validation deployment recovered to its previous image twice before the final
pass: once after a verification incorrectly assumed its approved probe was
disabled, and once after a transient public read timeout. The verification was
corrected to preserve the actual probe baseline and use bounded transient-read
retries. Recovery kept OBO enabled. The original deployment passed without
recovery.

**Scoped sharing gate passed:** after the migration, the operator reported a
fresh original-site supplier-delay answer with the correct delayed material
date, **March 1, 2027**. This is operator-reported browser acceptance paired with
the mandatory-OBO image/settings verification above, not an independent SQL
identity trace or full live negative/failure assessment. Earlier screenshots
remain evidence for the older release only. The identity correction did not
change the UI: supply-chain and Explore still have separate question boxes.
That observation predates the subsequent shared-input release below.

The immediately previous image is the retained `518118d...` release recorded
above. Any rollback must keep `QUARTERMASTER_DELEGATED_CHAT_ENABLED=true` and the
approved pinned credential; restoring an unset/false switch on the older image
would reintroduce managed-identity SQL and violate the requirement. Owner-only
baseline, readback and recovery evidence is retained under the ignored
`.azure/validation/mandatory-obo-20261211/` directory. Credential renewal dates
and customer-owned production/concurrent-isolation boundaries are unchanged.

### Shared question interface - December 11, 2026

The user selected **one question box with an explicit mode selector**. The
shared-input runtime is built from `19716e0`, ACR run `haj`, with digest
`quartermaster-api@sha256:ad86e5a4109cd79886846c1af68cdf73359ebdedf8cf76ca8763f584e3dfda30`.
Analyze supply chain remains the default; Explore data appears only when the
existing feature is enabled and the user is signed in. One textarea/form serves
both modes, retaining `/ask` versus `/exploration/ask`, 4,000 versus 1,000
character limits, supply snapshot/clarification behavior and Explore schema/table
rendering. Switching modes clears prior results, metadata and clarification
context without truncating drafts. The selector is locked during requests.

All **55 browser tests** passed, including new shared-input routing, stale-state,
draft/length, mode-lock and mobile checks. The release preserves mandatory OBO
for every Fabric read, with no permission, consent, policy, identity, network,
agent-pin or browser-configuration changes. Both sites passed immutable image
and exact unchanged settings readback, expected HTML, every browser asset hash,
preserved container/identity/ingress checks and eight missing/malformed-token
rejections each. Both deployed interfaces rendered exactly one textarea and
the expected selector/controls at desktop and mobile widths; changing modes
issued no data queries.

The live layout check used the real deployed assets/configuration with only
the sign-in adapter stubbed. It is not additional live Entra or data-retrieval
acceptance. The prior signed-in OBO supplier-delay acceptance remains separately
recorded; this UI change did not alter the authentication adapter or backend.

Private rollout and layout-check receipts are retained in the ignored
`.azure/validation/shared-question-20261211/` directory. The previous
mandatory-OBO image (`b4db09fb...`) is the compatible UI rollback baseline; keep
OBO enabled and preserve all current credentials and access boundaries.

### Automatic question routing - December 11, 2026

The deployed release removes the question-mode selector and adds a
feature-gated `/questions` entry point inside the existing API. It classifies
against the caller's admitted capability catalog, invokes one existing
supply-chain or Explore handler, discloses workflow/source scope and clarifies
ambiguous dataset requests. It never uses an access denial to search a different
source. `/ask` and `/exploration/ask` remain compatible explicit APIs; all
retrieval remains user OBO.

Merged source `a0d68f4` passed the **269-test** hosted suite: 29 notebook,
30 SQL-tool, 31 agent, 116 service, 57 browser and six showcase tests.
Runtime-only Government ACR build `hak` produced
`sha256:fb4c3300f1fb3bff670ce2093dbf121da9a18e025159aa7169598180580e92cb`.
Validation was updated first; the exact digest was imported into the original
registry and then deployed to the original app. Both now serve this image.

Both sites passed expected `question_routing` configuration, selector-free HTML,
every browser asset hash, and ten missing/malformed-token HTTP 401 checks over
`/questions`, `/ask` and the three Explore routes. Exact app settings, mandatory
OBO, identities, image-pull/container properties and ingress were preserved.
No Fabric grants, consent, credential pins, agent versions, model configuration
or network rules changed; no new resources were provisioned. Neither rollout
needed recovery.

The actual deployed HTML/JS/config render one textarea, no mode selector and
the expected automatic-routing controls at desktop/mobile widths. Example/new
question controls work without automatic data requests. **Only the sign-in
adapter was stubbed** for these layout checks; they do not prove live Entra
sign-in, the selected backend workflow or OBO data retrieval.

A separate direct call to the existing Government model, using the approved
operator credential and admitted catalog, selected `supply_chain` for
"What can you tell me about our supplies?". No SQL, user token or data rows
were sent to the model. This checks that model/plan combination, not application
managed identity, browser/API authentication or SQL delegation.

New signed-in routed answers, a source-ambiguous count and follow-up,
restricted/admitted-only users, denial without alternate-source fallback, actual
source evidence and added latency/cost remain acceptance work. Earlier signed-in
OBO results are retained but are not silently upgraded to this release.
The prior selector image (`ad86e5a4...`) is the retained compatible rollback
baseline; keep OBO and current credentials/access rules intact. Private
baselines, readback and layout evidence remain under ignored
`.azure/validation/automatic-routing-20261211/`.
See [implementation and adding data](../foundry/service/README.md#automatic-question-routing).

## Remaining MVP validation and documentation work

The browser UI, three agent tools, material calculation, notebook loads,
user-delegated SQL, managed-identity Foundry access and caller-program policy are implemented.
Do not treat their completed rollout procedures as open implementation tasks.
Hosted CI is active: the readiness regression/documentation change in
[#21](https://github.com/Coding-Forge/quartermaster/pull/21) passed the hosted
test/build/Bicep workflow and secret scanning before merge. The original-app
promotion and scoped browser checkpoints above are also complete.
The remaining MVP work is:

| Open item | What is still needed |
|---|---|
| Routed-release signed-in acceptance | Fresh routed supply/Explore answers, source-ambiguity clarification, restricted-user cases and latency/cost; image/assets/auth-negative/layout checks passed, not signed-in data retrieval |
| Assisted-mode edge-case acceptance | Live unsupported-request, absent-snapshot and date-override checks; core broad questions, clarification and original examples are operator-confirmed |
| Validation-app access/unknown-supplier acceptance | Live unknown-supplier and explicit scope-expansion exclusion cases on this separate app; original-pilot results do not substitute for them |
| Full live negative/failure acceptance | Approved unassigned-user, expired-session, out-of-scope-table and fault scenarios; local tests alone do not prove these on each deployment |
| Validation rollback acceptance | Authenticated material-disabled fallback remains; Explore previous-image rollback/restoration passed as recorded above, without implying original-app rollback acceptance |
| Fresh-customer installation | Deploy using customer-owned configuration and backend resources; existing-tenant backend reuse is not that proof |
| Technical-summary wording | Scope the dependency summary's "inventory and schedule buffers are absent" sentence to that calculation so it does not contradict the separate material assessment |
| Repeatable quality evaluation | Populate versioned evaluation assets and broader answer-quality/latency/cost benchmarks; automated regression tests and individual live checks already exist |

Power BI reports/models, production ingestion, contract retrieval, predictive
scoring and program-delivery scheduling are not implemented. They are outside
the current MVP, not prerequisites to rerun its working demo.

## Operations, onboarding and rollback

`/healthz` is suitable only for process liveness. An authenticated synthetic
acceptance question checks the actual SQL/Foundry/calculation path. Keep
correlation IDs for troubleshooting, not access tokens or uncontrolled dumps of
questions/evidence. Inspect platform logging, retention, access and model trace
policies before customer data; app access logging being disabled does not
disable every platform log.

The diagnostic validation image logs backend exception class, validated SQLSTATE,
numeric native codes and fixed diagnostic indicators alongside the correlation ID;
raw database exception messages are not logged or returned to the browser.
The old `QUARTERMASTER_SQL_DIAGNOSTICS` startup probe is retired; it cannot query
Fabric without a user. Investigate SQL through an approved authenticated
request using that user's delegated identity, never an application-identity
fallback. `/healthz` remains liveness-only.

For new customers/users, approve tenant membership/guest access (if applicable),
allowed network, explicit user/program policy and Fabric item/SQL grants
**separately**. A SPA client
allowlist or tenant-wide delegated consent does not grant API program access.
For another tenant, prefer its own deployment and registrations; this code is
single tenant. Changes to program identifiers/data contracts require validation,
not just replacing tenant GUIDs.

Before any update, record the old image digest, feature/browser settings, agent
version and private policy/ingress baselines in approved operational storage.
Build a new unique tag, verify its digest, stop the app, update the existing
container image and only intended settings, then start and re-run acceptance.
The current pilot uses
`az webapp sitecontainers update --container-name "<existing-main-container>"`;
the new Bicep reference uses classic `linuxFxVersion` container configuration.
Do not mix those deployment models or change the proven image-pull identity.

For a material-only incident, set
`QUARTERMASTER_MATERIAL_READINESS_ENABLED=false` and restart using the controlled
sequence. This disables enrichment while preserving browser Q&A and original
agent behavior. For full rollback, preserve mandatory user OBO and the pinned
credential while restoring a compatible prior **digest**. Preserve the approved
browser/client settings, program policies and agent pins. Do not use a
pre-delegation image or restore settings that select managed-identity SQL.
Verify authenticated access and scope again.
Do not delete additive data tables, registrations or the shared `Fabric-RG`.

## Production backlog, not MVP claims

Before real/controlled customer data: approve data classification/residency and
governance; verify supported service compliance status and the customer's
authorization boundary; complete independent security review; design
organization-scale entitlement provisioning/revocation and tenant isolation;
review Conditional Access and token/session lifetimes; validate private
connectivity and egress; define capacity, end-to-end timeouts and distributed
rate limiting; add approved monitoring/alerts, retention and incident handling;
pin/scan dependencies and base images, generate SBOM/provenance; exercise
backup/recovery and schema migration; and approve cost ownership/SLOs.

The current semaphore is per process, not a distributed limiter. The synthetic
notebook driver limit is 10,000 rows per input and runtime evidence limits are
200 rows/allocations, not a distributed production planning engine. No automatic
retry or critical-path scheduling is provided. Review repository contents and
Git history before public distribution; the repository remains private.
