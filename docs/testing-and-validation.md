# Testing and validation record and customer test guide

## Managed business records — supplied validation

**2026-12-18 runtime checkpoint, supplied handoff:** Code Reviewer `c7`
**APPROVED** the supported startup/bootstrap/settings/materials/policy/runtime,
dedicated image/context and related source. Focused runtime/infra/Bicep checks
and the final workflow guard passed. Architect2c independently reviews this
documentation before commit. **Actual Docker build/execution is PENDING**:
Docker was unavailable locally. No new PR number or new all-workflow/image-CI
pass is asserted.
The documentation author ran **no tests, builds, installs, SQL or deployment**
and performed no documentation self-review.

### Current runtime evidence and image acceptance gap

The default-off supported entry and concrete Government Blob acquisition are
implemented, including the Blob transfer's total deadline across DNS/TLS/headers/
body, non-joining DNS daemon lifecycle, sealed materials, current policy and
checkpoint forwarding to policy **and witness** for continuation admission.
Assets are verified and preloaded before a listener can start. Focused offline
tests passed; they do not prove the built container's environment or live services.
The existing-App-Service staging helper/template also has passing offline
preservation/Bicep checks, including TLS-binding preservation and disabled mode;
no live update or live ARM-preservation acceptance followed.

The reviewed `managed-image` job in `.github/workflows/validate-ontology.yml`
adds actual Linux amd64 image build and production-command checks, then four
**explicit** selectors:

| Reviewed image selector (execution still pending) | Bounded intended coverage |
|---|---|
| `test_managed_materials_image.py` | Nonroot sealed materials and disabled startup in the built image. |
| `test_managed_supported_startup_image.py` | Actual enabled entry/runtime, JWT admission, native catalog-version read, pinned assets and real TLS sockets under direct/proxy profiles, with external services/ODBC/witness doubled. |
| `test_managed_startup_rejection_image.py` | Production-image startup rejection. |
| `test_managed_registered_worker_image.py` | Registered-worker termination/fencing, not AF2-confirmed abort acknowledgment. |

This image CI is needed because host-side mocks and Vite/browser fixtures cannot
establish that the allowlisted context, Driver 18/system libraries, locked Python
runtime, generated assets, UID/GID, sealed descriptors, TLS and production entry
work together **inside the built image**. The reviewed development image-input
pins are not release approval/live qualification; direct package pins do not
freeze rolling APT indexes/transitive dependencies.
Source review and workflow-guard PASS do not mean these Docker selectors ran.
Positive startup/native-version/assets/TLS and registered-worker fencing coverage
must not be described as successful managed mutations, confirmed abort
acknowledgment or full browser acceptance. Those remain separate acceptance work.
Customer concurrency is outside this checkpoint on operator backlog.

The `0007` legitimate owned-CHECK guard correction is reviewed; **eight existing
tests passed**. It still rejects retained/cross-table/module/unresolved
dependencies and supplies no native DDL qualification/execution.
Runnable maintenance tooling being implemented separately is **unreviewed and
excluded**, not an available operator tool.

### Earlier factory checkpoint — historical supplied results

The earlier managed-factory checkpoint (draft PR #107) had six passing ontology
jobs. The table below records that earlier evidence, **not a pass of the new
managed-image job or updated runtime workflow**.

| Supplied execution selection | Reported result |
|---|---|
| Managed Python | **105 passed** |
| Managed authority | **12 passed** |
| Managed HTTP | **27 passed** |
| Base contracts | **500 OK, 1 skipped** (runner summary, not 501 passes) |
| Managed browser | **22 passed** |
| Legacy authority-foundation selection | **281 passed** |
| Authoritative authority CI selection | **145 passed**, copy-mode setup |
| Ontology workflow | **6 jobs passed**: contracts, api, web, delegated-sql, authority-foundation, planning-sdk |

These are named selections/checkpoints, **not additive unique-test totals**.
The authoritative authority CI result is 145, not the legacy 281 selection.
Optional managed tests now live under `ontology/contracts/managed/` **without
`__init__.py`**, keeping base discovery isolated from optional dependencies.
Managed authority tests remain in
`ontology/contracts/authority_foundation/`. CI's optional managed selector uses
`--extra api --extra cloud-pilot --group api-test`. The managed build/browser
run sequentially **after legacy browser checks**, not concurrently.

Runtime custody rejects hardlinked CA bundles. Authority CI installs with
`--link-mode copy` and passed without bypassing that guard. This is a dependency
materialization correction, not looser custody acceptance.

### What the source-derived fixtures establish

The portable source recipe is now
`ontology/contracts/managed/test_managed_portable_support.py`; the approved
fixture bytes are unchanged. It derives portable test projections from the two
approved fixtures, preserving **123 original typed synthetic rows across 16
configured SQL objects (71 Silver, 52 Gold)** and the four native Supplier
`RiskScore` binary64 values. New projection hashes identify projections, not
original private captures or fresh SQL observations.
Private captures and duplicate hash inventories are not reproduced here.

Supplied verification and authored preparation are separate: preparation yields
**59 entities, 12 relationships, 52 evidence**, fixed **2026-12-01**, without Gold
recalculation or invented downstream rows. This is **not an executed target
import/readback**. Fabric item kind is still **UNKNOWN**, verification false;
no complete Warehouse/Lakehouse dual-item claim follows. The one-row Explore
view remains excluded for unresolved classification/lineage/keys, no
`PartId = PartNumber` is inferred, and eight scalar-array evidence references
remain unresolved as managed links. Existing protected SourceCatalog metadata
does not prove a business import.

Mocks/CI establish contract, failure-path, packaging and browser behavior against
injected collaborators. They do **not** qualify native SQL/Driver 18,
transactional DDL, real locking/cancellation/cleanup, identity/OBO, current
program/shared-object admission, witness/genesis/custody, archive restoration,
actual live UI target/configuration or per-operation approvals.
No SQL/migration/import/drop/deployment ran for this feature; no live URL or
signed-in managed UI acceptance is claimed. Old/pilot app deployment and
historical SQL evidence do not transfer. Chat/MCP remain future only.
The supplied target remains **38 tables / 13 existing rows**, including protected
SourceCatalog **1 + 1** and all seven Demo tables. No business import, migration,
grants or connected live UI followed the runtime checkpoint. Identity, target,
AF2 custody/recovery and initialization/import qualification remain separate
operator/live gates.

### Prepared offline checks — not run by the documentation author

These numbered steps are for an independently authorized executor only, **not
authorization to rerun now**. Explicit working directory for each step is
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/ontology-business-management-20261218`.
Prerequisites: accepted source/tests, separate offline-execution approval,
existing Python 3.13/uv and Node.js 24 environments, locked optional dependencies
and installed Chromium; no install/sync is requested here. Use mocked/network-
blocked collaborators only. Preserve local/pilot paths and do not start a live
runner.

1. **Purpose: isolated Python/API/authority regressions.**
   **Prerequisites/approval:** the above, including both authority extras already
   materialized in approved copy mode. **Exact commands:**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/ontology-business-management-20261218
   uv run --no-sync --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
   uv run --no-sync --project ontology --locked --extra api --extra cloud-pilot --group api-test python -m unittest discover -s ontology/contracts/managed -p 'test_*.py'
   uv run --no-sync --project ontology --locked --extra api --extra cloud-pilot --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'
   uv run --no-sync --project ontology --locked --extra authority-foundation --extra authority-runtime python -m unittest discover -v -s ontology/contracts/authority_foundation -p 'test_*.py'
   ```

   Selectors/extras follow `.github/workflows/validate-ontology.yml`; `--no-sync`
   requires the pre-existing qualified test environment and prevents dependency
   installation in this prepared procedure.
   **Expected:** each command exits 0 with its own reported counts/skips;
   broader API/authority discovery is not identical to the focused handoff
   counts. **Safe failure output:** command, exit, test IDs/counts/skips and fixed
   sanitized assertion codes only. Stop for independent correction; do not
   bypass custody or add private captures to make tests pass.

2. **Purpose: legacy regression followed by the separate pinned managed build
   and mocked browser suite.**
   **Prerequisites/approval:** the above, exclusive loopback port 8772, existing
   optional API/cloud-pilot dependencies and an independently selected fresh
   `APPROVED_MANAGED_BUILD_ID` (1–128 letters/digits/period/underscore/hyphen).
   No existing server may be reused. **Exact commands:**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/ontology-business-management-20261218
   npm --prefix ontology/web test
   export ONTOLOGY_MANAGED_BUILD_ID="${APPROVED_MANAGED_BUILD_ID:?supply a fresh reviewed build ID}"
   ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT=$(PYTHONPATH=ontology uv run --no-sync --project ontology --locked --extra api --extra cloud-pilot python -B -c 'from api.managed_app import wire_fingerprint; print(wire_fingerprint())')
   export ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT
   npm --prefix ontology/web run build:managed
   (cd ontology/web && npx playwright test --config tests/managed/playwright.config.ts)
   uv run --no-sync --project ontology --locked python -B -c 'import hashlib; from pathlib import Path; print(hashlib.sha256(Path("ontology/web/dist-managed/managed-build.json").read_bytes()).hexdigest())'
   ```

   Run sequentially, stopping at the first failed command; managed Playwright
   owns its mock HTTPS server on 8772 after legacy releases that port.
   **Expected:** legacy tests, managed typecheck/build and managed browser tests
   exit 0; `web/dist-managed/managed-build.json` binds that build ID, fresh backend
   wire fingerprint and asset hashes. Last command prints the current manifest
   SHA-256 for **independent** custody review, not self-approval. Factory
   configuration must bind these exact values; never reuse a stale published
   hash. The build is not deployment.
   **Safe failure output:** failing command/exit, redacted build code or test IDs/
   counts; never tokens, private source bytes or configuration. Stop on pin
   mismatch, occupied port or missing dependencies; no fallback to pilot assets.

Operational sequencing remains **0006 → exact empty-v2 0007 → separately
approved/archive/recovery-qualified seven-Demo cleanup → fresh initialization
baseline → separately approved first import**. Initialization and that first
import share one guarded transaction; tests execute none of these live stages.
See the [operational hold and stop conditions](customer-deployment.md#managed-business-records--operational-hold).

## Existing-app update — independent round-2 regression results

**2026-12-18 supplied round-2 handoff, 16:15:29Z:** independent executor `7668`
reports focused **8 passed, 0 skipped** and full infra **49 passed, 0 skipped**,
including workflow guards; these selections are not additive. Executor
`git diff --check` exited **0**. Evidence is retained in this worktree at
`ontology/.local/validation-app-update-executor-20261218/round2-*.json`,
with actual commands, timestamps, hashes and logs.
`existing-app-update.bicep` and `main.bicep` compiles remain previously reported
**PASS**, unchanged and not repeated. CodeReviewer `f8` previously approved
source pending tests. Architect `4cef`
approved both documents round 1 and re-reviews this status-only update next.
These results are offline only: no live ARM what-if/preservation, image build,
deployment, activation or inference proof follows.
The documentation author ran no validation, commands, installs or captures.
See the [bounded update runbook](customer-deployment.md#existing-validation-app-update--prepared-not-authorized-to-execute).

1. **Purpose:** prepare local compile/infra regression checks for the independent
   executor, not a cloud deployment. **Prerequisites/approval:** accepted source
   and corrected tests, approved offline execution, existing Azure CLI/Bicep and
   Python dependencies; no installs, cloud credentials or live calls. Ensure
   ignored `ontology/.local/` exists and the compiled-output path below is
   approved for use. **Absolute cwd and exact commands:**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/validation-app-update-20261218
   az bicep build --file infra/bicep/existing-app-update.bicep --outfile ontology/.local/existing-app-update.arm.json
   env EXISTING_APP_UPDATE_ARM_PATH=ontology/.local/existing-app-update.arm.json /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/.venv/bin/python -m unittest discover -s infra/tests -p 'test_*.py'
   ```

   These commands follow `.github/workflows/validate.yml`. **Expected:** local
   compile and tests exit 0; actual round-2 counts are recorded above.
   This remains a prepared procedure, not authorization to repeat execution.
   **Failure report:**
   command, exit, test names/counts/skips and sanitized assertion/fixed codes;
   no protected snapshots/configuration or raw CLI/what-if output. Stop for
   independent correction/review. Offline success cannot prove live ARM
   preservation, hosted per-user OBO or signed-in UI behavior.

## Source-catalog integration — validation record

**2026-12-18 handoff:** CodeReviewer `aae0e4bd` approved code only. Independent
executor `6e624c98` subsequently reported **offline validation complete** after
the original test author's API fixture correction. Architect `bb4a431c`
re-reviews this documentation update next. The documentation author ran no tests,
builds, installs or live operations and performed no documentation self-review.

| Independent execution | Reported result |
|---|---|
| Importer `test_source_catalog_import.py`, capture opt-in unset | **5 portable PASS, 1 optional replay SKIP** |
| Explicit local capture replay, `-k exact_capture_builder` | **1 PASS**, separate from portable coverage |
| Bridge `test_source_catalog_odbc.py` | **8 PASS** |
| Tools `test_source_*.py` | **8 PASS** |
| Agent `test_source_questions.py` | **4 PASS** |
| API `test_source_catalog.py`, final corrected-fixture run | **7 PASS** |
| Existing Python regressions: `test_question_routing.py`, `test_hosted*.py`, `test_build_image.py` in one combined runner | **56 PASS** |
| UI build and new `tests/source-catalog.spec.js` | **Build PASS; 5 browser PASS** |
| Existing `tests/ui.spec.js` loading, hidden Explore controls, automatic routing and invalid-route evidence-clearing selection | **4 browser PASS** |
| Executor's `git diff --check`, including post-symlink-cleanup repeat | **PASS** |

These disjoint selections total **88 portable Python passes and 9 browser
passes**, plus **1 separately opted-in local replay pass**. The portable
importer run skips that replay. Earlier importer runs, the initial API run
(5 pass/2 fixture errors), the corrected API rerun and repeated whitespace
checks are not additive coverage. The original author corrected test settings;
runtime policy validation was preserved.

Evidence: executor session file
`52ad2b7a-a94e-4c83-a859-87e692b1bf13/files/source-catalog-validation-results.txt`
records exact commands, environment, timings, initial failures and final results.
Its companion sanitized logs are `source-catalog-validation-ontology.log`,
`source-catalog-validation-hosted-focused.log`,
`source-catalog-validation-playwright-focused.log`,
`source-catalog-validation-api-regressions.log` and
`source-catalog-validation-playwright-regressions.log`. These are retained
executor evidence, not repository CI or deployment logs. Ontology execution
used `uv run --offline --no-sync --project ontology --locked` with the original
ontology environment; hosted execution used the original root `.venv`.
The executor reported restoring the shared hosted `jsonschema` dependency
before execution and removing only executor-created dependency symlinks after
testing. This documentation update performs no environment changes.

The new portable fixture
`ontology/contracts/fixtures/source-derived-observation.json` curates actual
observed eleven-column field/type values and original capture timestamps/hashes.
It does not turn a mock registry/pin into deployed metadata or prove global keys.
The exact three-capture builder replay is separately opted in; private capture
contents must not be copied into docs or replaced with generated business rows.
Core CI does not require the private files.

### Prepared offline checks — for the independent executor

1. **Purpose:** check the import contract/operator bridge separately from hosted
   tools, planning and HTTP integration. **Prerequisites/approval:** approved
   source checkpoint, existing Python 3.13 environments and dependencies; mock/
   network-blocked collaborators only. No installs, sync, builds or live calls.
   Use the original repository's **ontology** venv for isolated suites and its
   **root** venv for hosted suites; do not merge environments. **Absolute cwd
   and exact commands:**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/source-catalog-integration-20261218
   env -u QUARTERMASTER_TEST_SOURCE_CAPTURES /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv/bin/python -m unittest discover -s ontology/contracts -p 'test_source_catalog_import.py'
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv/bin/python -m unittest discover -s ontology/adapters -p 'test_source_catalog_odbc.py'
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/.venv/bin/python -m unittest discover -s foundry/tools -p 'test_source_catalog_contract.py'
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/.venv/bin/python -m unittest discover -s foundry/tools -p 'test_source_dependencies.py'
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/.venv/bin/python -m unittest discover -s foundry/agents -p 'test_source_questions.py'
   /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/.venv/bin/python -m unittest discover -s foundry/service -p 'test_source_catalog.py'
   ```

   **Expected:** each suite exits 0; the first explicitly skips private-capture
   replay, while portable cases use the checked-in observation. **Failure
   report:** command, exit status, test names/counts/skips and redacted assertion
   output; do not report private captures, rows, credentials or native errors.

2. **Purpose:** optionally replay only the three original SHA-bound captures
   offline. **Prerequisites/approval:** step 1 environment plus permission to
   read the retained capture directory; set `SOURCE_CAPTURE_DIRECTORY` to its
   approved absolute path. No source/target SQL or inference is involved.
   **Absolute cwd and exact command:**

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/source-catalog-integration-20261218
   QUARTERMASTER_TEST_SOURCE_CAPTURES="${SOURCE_CAPTURE_DIRECTORY}" /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv/bin/python -m unittest discover -s ontology/contracts -p 'test_source_catalog_import.py' -k test_exact_capture_builder_derives_definitions_and_rejects_replaced_capture_bytes
   ```

   **Expected:** the replay executes, not skips, and exits 0 only for the exact
   retained filenames/bytes. **Failure report:** exit status and redacted test/
   mismatch code; missing or changed captures mean stop, never generate a
   replacement, reserialize captures or choose another directory automatically.

The authored `foundry/service/web/tests/source-catalog.spec.js` exercises the
hosted renderer using mocked authentication/HTTP and the curated observation.
The independent executor reports its build and five browser cases passed,
plus four selected existing browser regressions. Neither mocked Python nor
browser success proves native Driver 18
cancellation/deadlines, transactions/locking/commit cleanup, actual DDL/grants,
hosted per-user OBO to both stores, model quality or signed-in UI acceptance.
Those source-catalog qualifications remain **UNQUALIFIED**. The runtime remains
default off; no live deployment or signed-in live UI acceptance follows.
Historical native
transaction/deployment results elsewhere in this document do not transfer to
this new bridge. All migration/import/grants/consent/inference/deployment/
activation require separate approval; current permission is source/target
reads only.

**Recorded:** December 11, 2026, US Eastern time. Some linked CI logs are dated
December 12 in UTC.

This document compiles the recorded Quartermaster tests and provides a customer
testing baseline. It covers the synthetic-data Azure Government / Fabric GCC
High reference application, not a production certification, penetration test,
or proof that a new customer deployment works.

**Recorded deployed architecture:** every hosted Fabric read uses the signed-in user's
certificate-backed on-behalf-of (OBO) identity. This includes supply-chain tools,
supply overview, material enrichment and Explore. Managed identity accesses
Foundry, Key Vault and the registry, never Fabric SQL. Application admission,
program policies and Explore view allowlists remain additional restrictions.
The browser has **one question box with automatic routing and no mode selector**.
The API selects an admitted workflow; the security identity remains the user.

**Routing release:** the 269-test CI suite passed before the new image was
deployed to validation and original. Image/configuration, exact assets, ten
negative-authentication checks per site and selector-free layout passed. Layout
used only an auth-adapter stub. A separate operator-credential model call chose
the expected supply route, not proof of application-MI/API/OBO execution. Fresh
signed-in routed answers, ambiguous-source follow-ups and broader classification
quality remain acceptance work. Earlier selector and OBO observations below
remain historical, not proof that every scenario passed on this image. See
[routing and extension guidance](../foundry/service/README.md#automatic-question-routing).
The [13 focused routing cases](../foundry/service/test_question_routing.py)
cover admitted catalogs, token/admission rejection, source clarification,
context/literal preservation, query bounds, invalid plans, denial without
fallback, legacy contracts and a no-tools structured model request. The browser
suite exercises both renderers through the unified endpoint, without a picker.

## Bounded synthetic Fabric publication — validation status

**2026-12-17; supplied handoff, not documentation-author execution.**
Architect/Planner approved the §19.9 recovery and `InspectionCompletion`
contract. Same CodeReviewer **b98 FINAL OFFLINE ACCEPTANCE APPROVED** all
**nine source/test artifacts**. The scoped runtime is four existing Python
files plus the new reader-v2 manifest; the old SQL/manifest remain unchanged.
Independent runner **c98** reports:

| Separate run | Actual result |
|---|---|
| Publication contract/custody | **96 PASS, 626.930s** |
| Operator | **3 PASS, 0.684s** |
| Adapter | **18 PASS, 0.051s** |

These are **117 distinct cases across three separate runs**, not a combined
117-case execution or a coverage-percentage claim. Both **actual retained
installed captures** passed all **20/20 predicates each**, with the complete
retained validation taking **0.435206s**. Reported **75 protected files
unchanged**, **Ruff/catalog/diff PASS**, and **old SQL/manifest/query preservation
PASS**. No private packet is reproduced here.

The final offline result binds:

| Artifact | SHA-256 |
|---|---|
| Corrected source set | `f094bef10cb11e1bf06c52226a06afac9e64df53526c4256129fff0de04b6734` |
| `0004_i2_demo_publication_reader_v2.manifest.json` | `d9e112bab9a2726609d897f2b6e46713aecd9abd3d7c0d063bdbe46d14a4c134` |

**Actual first-install history, not success:** all seven autocommit submissions
were acknowledged; two equal captures show three tables, three triggers and
publication extension/events/releases **1/0/0**. CLI nevertheless exited **1**,
`failed` / `partial-ddl`, with **`installed_capture:null`**. The attempt remains
consumed. Cleanup reported rollback/idle/closed/dead worker with worker exit 0;
that is not CLI success or reversal of autocommitted DDL. Original **1/2/1/6
DRAFT**, 29 empty tables and 33 original files remain unchanged.

Offline proof validates retained observations using the corrected finite
prefix-`NOT LIKE` parser and explicit old→new compatibility bindings. It does
not rewrite the failed terminal, establish a fresh `installed-verified`
inspection, qualify validation/publication or clear **HOLD**. Fresh live
recovery inspection, validate-current and publication have **not executed**.
No tests, commands, permits, reservations or live operations were executed
to author these docs. Independent Architect documentation review is pending.

### Reproduce offline checks

1. **Purpose/prerequisites:** independently rerun affected mock suites and
   catalog/regression checks using existing CPython 3.13, uv and the isolated
   ontology project, after approved source/contract handoff. Dependency
   environment must already contain the locked dependencies; do not install or
   sync in this checkpoint. Identity/network/native collaborators must remain
   mocked/blocked. These are instructions for a separately assigned independent
   runner, not authorization or documentation-author execution:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   ```

2. **Focused checks:** from that same explicit root:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   uv run --offline --no-sync --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_demo_publication*.py'
   uv run --offline --no-sync --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_operator_demo_publication.py'
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python -m unittest discover -s ontology/adapters -p 'test_demo_publication_odbc.py'
   ```

3. **Catalog and affected-layer regressions:** same root; these are instructions,
   not a claim that the current final bytes passed these full suites:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/publication-parser-recovery-20261217
   uv run --offline --no-sync --project ontology --locked python ontology/contracts/validate.py
   uv run --offline --no-sync --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
   uv run --offline --no-sync --project ontology --locked --extra sql-preflight python -m unittest discover -s ontology/adapters -p 'test_*.py'
   git diff --check
   ```

4. **Expected/reporting:** all selected checks pass without live identity/SQL
   access. Record exact commands, final artifact hashes, counts/durations and
   sanitized failures for CodeReviewer; stop on failures/missing prerequisites.
   No UI changed, so no publication-feature Playwright claim is made.

5. **Retained-capture library contract (no new CLI):** from the recovery root
   in steps 1–3, the independent runner uses the existing reviewed Python
   environment and explicit protected config/validate-artifacts permit snapshots
   with `install_recovery`. Under original held-ledger exclusion, use existing
   `demo_publication_custody.load_inputs(config_path, permit_path,
   "validate-artifacts")` and `PublicationCustody` admission/rechecks, then call
   pure `demo_publication.validate_retained_install(inputs) -> RecoveryValidation`.
   The helper itself performs no I/O, credentials, native loading or SQL.
   Actual private paths must come from the independent preparer as absolute
   paths such as `/ABS/PRIVATE/publication-config.private.json`, never guessed
   worktree-relative packet paths. Retain the complete canonical report through
   the protected handoff, outside the fixed attempt/evidence directory.
   Expected: `retained-captures-valid`, `code:null`, both complete capture
   hashes, **20 predicates/20 validated each**, all nine fixed report checks,
   both pre-install captures and exact whole-extension/source/SQL bindings.
   Report exceptions or mismatched counts/hashes and stop; no grammar expansion,
   skipped predicate, report fabrication or live fallback. A final live permit
   requires the independently reviewed report's Ref in the owner-endorsed final
   declaration; live admission recomputes it to exact canonical equality.

Mocks test finite publication/custody/native contracts, not fresh Fabric
behavior, real identity rights, production authorization, human receipt or
cross-host exclusion. Retained actual captures add offline compatibility
evidence, not a new live read. Use the existing six modes, prerequisites and approval sequence
in the [operator runbook](customer-deployment.md#bounded-synthetic-fabric-publication--operator-runbook).
Normative schemas remain [§19.9](api-contract.md#199-proposed--fresh-synthetic-publication-held-history-stays-held),
including post-return human completion and consumed-permit inspection amendments.

### Live acceptance is a separate record

Record each actual safe result/exit status/run/evidence hash independently:
The consumed failed install is never rerun. Fresh recovery `inspect-install` →
**actual human post-final-return receipt and separate InspectionCompletion** →
separately permitted `validate-current` → **actual
external human receipt of post-final-gate success** → independent technical
review/owner acceptance and Gate B `publish` → fresh independent
`inspect-release`. Successful-looking durable validation evidence alone
cannot establish invocation completion or authorize owner attestation.
Agents/runtime cannot fabricate either completion, preapprove it or substitute
durable evidence for human observation. Missing/mismatched inspection completion
must block validation before reservation/credentials/event 1. Later permits
retain the same recovery and inspection-completion Refs and corrected lineage.

Only actual `published-current-contents-verified` readback with durable evidence
establishes the bounded release: new extension/events/release **1/3/1**, exact
stored immutable bytes and six-record snapshot hashes; unchanged original
**1/2/1/6**, draft, quantity **2**, fixed **2026-12-01**, original **29 empty/
inactive tables**, held ledger/evidence hashes and HOLD. Publication does not
certify historical import/session closure or activate consumers/native Fabric
IQ/general I2. Unknown commit/finalization remains unknown: consume the phase,
stop writes and use only separately approved read-only inspection of the
original permit/custody. Never rewrite evidence or claim a retry/rollback
restored the historical workflow.

## Isolated read-only demo consumer — offline validation

### Repository delivery reconciliation — 2026-12-17

The supplied verified record confirms
[PR #96](https://github.com/Coding-Forge/quartermaster/pull/96) merged
**2026-12-17 02:42:24 UTC**, head
`713dcca7497cc23a7caa109fc7b38b94fbd44110`, merge
`39018236c39ce1fa36c00ed0c6d48e4206a4186b`, preceded by
[PR #95](https://github.com/Coding-Forge/quartermaster/pull/95), merged as
`ea1d5ee`. Pending repository-publication status is superseded; retained
checkpoint histories below are unchanged. PR #96 had **9 successful checks**
and `authority-foundation` **CANCELLED**, not passed. GitHub recorded
**no reviews**. Its body reports independent source/test/docs approvals;
this is reported approval evidence, not a GitHub-recorded review, and does
not establish any missing approval. **Current independent Architect review
of this documentation continuation is pending.**

Repository delivery is **not ontology publication or live qualification**.
It does not change the supplied **22 adapter / 33 contract / 10 cleanup**
results, failed live receipt acquisition with unproven cause, or the
unexecuted live binary correction below. Accepted synthetic **1/2/1/6**
current state and **WRITE HOLD** remain. The next operation requires separate
**exact-target/operator/current-byte READ approval**, not another import.

### Latest supplied checkpoint — binary-descriptor correction

**2026-12-16; supplied results, not documentation-author execution.**
Same Code Reviewer **193e3a57 APPROVED final source/tests**, including the
contract-test follow-up, per the final hand-off; this supersedes the plan's
pending-review status, not its retained intermediate history.
The only three source changes are exact binary discriminators **-4 → -3**
in the adapter query registry, `ReadSession._cell` and dependent
`demo_read.py::_typed_capture`. All five binary columns now require
**SQL_VARBINARY (-3)**, while retrieval remains **SQL_C_BINARY (-2)**.
SQL_LONGVARBINARY (-4), SQL_BINARY (-2) and other descriptors fail closed.
Caps remain `raw_bytes=65536`, `canonical_bytes=65536`,
`manifest_bytes=131072`, `record_bytes=8192`, `key_bytes=2048`.
SQL/projections, one-call retrieval, exact metadata checks, canonical binary
validation and all nonbinary, admission, custody and lifecycle behavior
remain unchanged.

The earlier precapture of `@@TRANCOUNT` as `int` and `XACT_STATE()` as
`smallint` before the DMV SELECT remains, matching §19.8. It preserves all five
columns/order/types: `transaction_count` INTEGER (4), `transaction_state`
SMALLINT (5), `lock_timeout_ms` INTEGER (4), `implicit_transactions`
INTEGER (4), `isolation_level` SMALLINT (5). Strict idle **0/0**, active
**1/1**, postrollback **0/0**, timeout **15000**, implicit **0**, isolation
**4**, autocommit ON, BEGIN/ROLLBACK/cleanup and fail-closed decoding and
extra-result checks remain unchanged. Idle **0/1** is rejected before BEGIN.

Three older attempts were rejected with retained row fingerprints matching
**count=0/state=1**; **no live reader result was accepted**. Self-observing
query timing is a **hypothesis, not a proven engine cause**. The earlier
14-test fake-native reproduction supported comparator/native decoding only.
Neither it nor the latest mocks establish a successful live read.

The later correctly staged precapture attempt (`bd9b5377`) passed
BEGIN/active-state checks but failed `payload-invalid` in
`rows:DemoImportReceipt`. ROLLBACK, idle confirmation, close and worker exit
**0** were reported. This supersedes earlier “precapture not run live”
wording, but is **not successful receipt acquisition or dependency acceptance**.
No failing column/descriptor was retained; the cause remains unproven.
Microsoft's legacy SQL Server Native Client
[Data Type Usage](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-results/data-type-usage)
and [SQLDescribeCol](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-api/sqldescribecol)
documentation maps `varbinary(max)` to SQL_VARBINARY. It supports the exact
mapping correction, not an observed Driver 18 descriptor or a proven cause.
**The current binary correction has not been executed live.**

| Latest supplied offline check | Actual result |
|---|---|
| `ontology/adapters/test_demo_read_odbc.py` | **22 PASS in 0.510s** |
| `ontology/contracts/test_demo_read.py` | **33 PASS in 15.216s** |
| Two cleanup methods repeated five times each | **10 PASS in 14.849s** |
| Ruff, four scoped Python files | **PASS** |
| Diff whitespace check | **PASS** |
| Same independent Code Reviewer 193e3a57 | **APPROVED final source/tests**, bound to the final reviewed bytes |

Retained intermediate results: **22 adapter PASS**, but **32 contract tests
with 10 failures and 2 errors**. Backend corrected the missing dependent
typed-capture discriminator; Unit Tester corrected a new-test empty baseline
fixture and lint. A prior flaky cleanup assertion observed callback-completion
order instead of dispatch; test-only synchronous dispatch observation and
controlled callback timings now cover both orders. **Production cleanup is
unchanged.** These corrected issues are history, not the final result above.
Regressions include independently scripted literal descriptors, all five
binary fields and bounds, receipt decoding, strict state checks and cleanup.
Counts are focused network-blocked mock runs, not full-suite or live
qualification. Later edits require affected revalidation and independent review.

Current source fingerprints changed despite unchanged SQL: require fresh
binding to final source/query fingerprints; **old permits are not reusable**.
Preserve historical evidence and consumed admissions
unchanged. **WRITE HOLD persists.** No new live retry/execution, dependency,
UI/API or migration qualification is authorized or claimed. This correction
has not been run live; independent Architect documentation review is pending.
Any separately authorized live execution must use only a **directly staged
archive of the exact reviewed bytes under the enclosing `ontology/.local/`**,
not the nested Git worktree. Offline worktree validation is not live staging
or execution approval.

### Retained initial offline checkpoint

The following supplied results and “not run” wording describe the earlier
checkpoint, before the rejected attempts and later corrections above.

**2026-12-16 supplied handoff; not documentation-author execution.**
The isolated default-off `ontology/demo_read.py`,
`ontology/adapters/demo_read_odbc.py` and `ontology/operator_demo_read.py`
implement the current-state reader specified by
[§19.8](api-contract.md#198-proposed--isolated-current-state-read-only-demo-consumer)
and ADR 0012's read-consumer amendment. Their retained proposal/review labels
are historical specification text, not live execution evidence.
Supplied Code Reviewer **41cacfaf APPROVED** the Backend-authored source and
independently UnitTester-authored tests with **no findings, offline only**.
This documentation requires independent accuracy review by the same Architect
**73954cfd**; the documentation author has not self-reviewed it.

**Live SQL read not run or qualified. All clients and SQL were mocked.**
Earlier population transaction qualifications and accepted current-state
reconciliation below remain separate historical evidence: they do not
qualify this new reader's actual native transaction, identity, driver, SQL
visibility, timing, blocking, rollback or server-side closure.

| Supplied check | Result | Scope / limit |
|---|---|---|
| Independent consumer contract/library/CLI suite | **27 PASS** | Synthetic captured rows, strict input/admission, default-off behavior, supervised acquisition-to-result validation and failure paths; not live SQL |
| Independent consumer adapter suite | **11 PASS** | Fixed SQL registry/fingerprint, native-shaped decoding/bounds/state-machine tests with mocked native calls; not Driver 18 execution |
| Coupled regression checks | **10 + 5 PASS** | Separate supplied regression observations, not additive proof of one full-suite run |
| Earlier regression groups | **71 + 21 + 20 + 32 passed** | Earlier supplied results, not current all-component/CI qualification |
| Source and test Ruff checks | **PASS** | Supplied static checks only |
| Catalog schema validation / whitespace | **Valid / PASS** | Supplied offline checks, not physical SQL/schema observation |
| Final import-only source edit | **Inert imports, source fingerprint and SQL-derived end-to-end 3 smokes PASS** | Mock SQL acquisition through result; final-source checks do not authorize a live invocation |

The independent evidence supports the bounded offline implementation:
disabled/import/argument gates; protected strict config, baseline and
single-use read admission; fixed SELECT/control dispatch and typed/binary
bounds; two-pass comparison; SQL-returned draft/record/hash/key/link checks;
row-derived quantity/result; drift/failure/cleanup/evidence handling; and
preservation of held history and existing reader refusals. Mock rows and
artifact expectations do not establish actual cloud permissions or
generalized dependency/natural-language quality.

The [numbered README runbook](../ontology/README.md#numbered-operator-runbook-offline-checks-versus-gated-live-read)
provides explicit cwd, preprovisioned dependencies, exact offline commands,
expected exit codes/counts, separate future live-read gates and redacted
failure reporting. Its offline checks select actual files
`ontology/contracts/test_demo_read.py` and
`ontology/adapters/test_demo_read_odbc.py`; no UI/API changes or tests are
claimed. Linux/Python **3.13** and the locked isolated ontology project are
required; a future approved native read additionally requires pre-existing
Driver **18**/unixODBC/trust/connectivity and the exact already signed-in
Government human operator with approved SQL visibility/SELECT rights.
Mock checks do not require native-driver/cloud access.

### Separate live READ acceptance gate — pending, not authorized

1. **Complete independent documentation review.** From the runbook's explicit
   checkout, Architect 73954cfd checks the docs against approved source/contract
   and supplied test evidence. Expected result is an independent disposition,
   not a documentation-author test/self-review or live approval. Report safe
   file/section findings only.
2. **Require new exact read approval and immutable private inputs.** Target
   owner and independent reconciliation reviewer must endorse actual
   config/baseline hashes against already accepted reconciliation, final
   source/helper and query fingerprints (including precapture and the final
   binary-descriptor correction),
   exact target/operator/principal, query scope, ≤30-minute window,
   exclusion and evidence destination. Require the full 180-second entry
   budget. Historical write permits/target dates are not read admission;
   no runnable admission, rights or private values are supplied in these
   docs. Missing prerequisites means stop with **no new live SQL read**,
   not permission to probe/provision.
3. **Only a separately authorized operator may perform the one read.** Use
   the README's exact command structure from the directly staged reviewed archive
   under `ontology/.local/`, **not the nested Git worktree**, and not the
   population CLI, generic SQL or hosted endpoints. Expected acceptance,
   if actually observed, is `consumed-current-state-only`, exit 0,
   SQL-derived snapshot `2026-12-01`/quantity 2/counts 1/2/1/6, durable
   separate evidence and confirmed rollback/idle/cleanup/worker death.
   An independent reviewer must validate private provenance, both passes
   and unchanged historical ledger. Record actual UTC window, safe
   aggregate outcome and independent disposition only after observation.
4. **On any failure, stop and retain evidence.** Report command with private
   paths replaced, exit status and fixed outcome/code; keep run/evidence
   identifiers/hashes in the approved private channel. Never publish raw
   evidence, credentials, endpoints, principal IDs or diagnostics.
   No reset/refund/retry, reconnection, isolation fallback or history repair.
   Missing durable evidence or ambiguous closure is non-success even if
   SQL rows match; worker death alone does not establish server closure.

Even a future accepted read would prove **one synthetic current-state
dependency only**, not historical write verification or continuing
currentness. Accepted earlier state remains **1 extension / 2 receipts /
1 unchanged draft / 6 records**, 33 matching schemas and original 29
unchanged/empty/inactive. Instances' zero-byte historical proof, absent
terminal, unknown cause and unproven historical session closure remain;
ordinary instances `verify` still fails closed and **WRITE HOLD persists**.
New attempt/evidence files do not modify that custody. Witness stays deferred.
No hosted/UI/HTTP/model/IQ/MCP/full governed I2 activation, publication,
schedule-impact, Gold-readiness or source-history claim follows.

The following dated population record is retained as history; its “no further
SQL is planned” wording describes that earlier checkpoint, not approval of a
new live read. Planner owns plan-status updates separately.

## I2 demo population — execution and validation record

**2026-12-16 supplied handoff, not documentation-author execution.** Code
checkpoint **`7973979` approved and pushed**. Final focused suites:
**11 + 5 passed**; preceding full suites: **contracts 362 / adapters 182
passed**. These are scoped supplied results, not an all-tests-passed claim
for every component or evidence of hosted execution.

The new `adapters/demo_population_dml_odbc.py` owns mode-aware transactions:
autocommit controls and pre-query entry **0/0**, manual-mode locking and owned
active **1/1**, connection commit/rollback, then autocommit closure checks
**0/0** only after the completion call returns. Both native **commit and
rollback were qualified on the actual Driver 18 path**. This does not qualify
native PARSEONLY, which remains unsupported/unqualified with no execution
fallback, or establish broader governed authority.

`demo_population_disposition.py` implements one fixed pre-dispatch **local
custody** event, not Witness, SQL recovery or generic unlock. It preserves
the prior unknown/rollback-unconfirmed terminal, consumed IDs and failed
verification outcome. Independent original-source/complete-trace review,
client closure and unchanged-state evidence—not unchanged counts alone—are
required before the exact same-ledger disposition. Native qualification is
separate evidence, not proof that the old run rolled back.

### CURRENT-STATE RECONCILIATION—HISTORICAL WRITE EVIDENCE INCOMPLETE

Supplied independent **UnitTester fresh read at 2026-12-16
15:34:52.708600 UTC** has a durable report. Fresh observations plus local
compiled-artifact and retained-ledger checks matched:

- Actual counts **1 extension / 2 import receipts / 1 unchanged draft catalog /
  6 synthetic documents**.
- Exact draft and all six documents, keys, metadata hashes, **4 endpoint
  links**, **5 evidence links**, snapshot **2026-12-01**, quantity **2**.
- Both receipts and provenance, all **33 reviewed table schemas**, and all
  **29 original tables empty/inactive**.

Thus the draft + six-document **custom SQL demo extension is loaded and
current-state matched**. This is not full governed I2 activation, the full
Gold dataset, native Fabric IQ ontology or MCP. No publication, assignment,
grants or hosted activation followed. The **same CodeReviewer APPROVED the
actual durable CURRENT-STATE RECONCILIATION ONLY**: exact current data
**1/2/1/6 is ACCEPTED**, including all six records/bytes/hashes,
4 endpoint/5 evidence links, snapshot/quantity, both receipts and ledger
provenance, 33 reviewed schemas and original-29 empty-table checks.

**Historical write proof remains incomplete; WRITE HOLD REMAINS.** The one
instances write has a commit acknowledgement at ledger sequence **55**, but
runtime evidence persistence failed with a **zero-byte file**: exit **1**,
`evidence-failed` / `committed-unverified`. Ordinary instances `verify`
**correctly failed closed** for missing old write proof. Preserve that file,
the acknowledgement, absent terminal and all custody; no retry/replay,
invented terminal, reconstructed historical write evidence or historical
session-closure claim. The fresh read proves current contents only—not full
normal-workflow success, durable historical write proof or a cleared write
block. Definitions' earlier independent acceptance at **1/1/1/0**, including
exact draft bytes/provenance/receipt/schema and original-29 checks, remains valid.
The underlying cause of the old evidence-write failure remains **unknown**.
Fresh capture worked without error; no speculative cause or code-fix claim
follows. No further SQL is planned.

**Supplied CI status — source PR #92, head `0320be8`:** **8 checks passed**;
`authority-foundation` and `ontologyweb` were **CANCELLED**, not proven test
failures. Authority was in mocked tests near its configured five-minute
timeout: timeout is strongly indicated, not proven. Web was installing
browser/system dependencies **before UI tests**, near its ten-minute timeout;
this is not evidence that UI tests ran or failed. These cancellations do not
establish a green full CI run. No infrastructure or timeout fix is in scope.

**Retained history:** initial migration stopped at SQL slice 2 after
**1 acknowledgement**, `partial-ddl` / `partial-applied`. Independent readback
reported exactly **30 tables**: only `DemoExtension` added, exact schema and
empty; `DemoImportReceipt`, `DemoCatalog` and `DemoRecord` absent; original
**29 unchanged and empty** at that checkpoint.
The identified source defect is unquoted reserved `checkpoint`; no exact
server diagnostic was retained, so this is not a claim about its returned text.
Full raw observations of that initial partial-state read were not durably
retained; the recovery contract requires fresh complete durable capture.
Private identifiers, raw errors and private evidence references remain omitted.

Original `0002_i2_demo_population.sql` and `.manifest.json` are retained
byte-for-byte from `588d1e5` for **history/audit only**. Corrected fresh migration:
`0003_i2_demo_population_corrected.sql` and `.manifest.json`. The historical
exact partial state instead required `0003_i2_demo_migration_recovery.manifest.json`
and `recover-migration` under the supplied cross-approved
[§19.7](api-contract.md#197-proposed-amendment--exact-state-completion-of-the-failed-migration).
Composite provenance preserves the originally acknowledged slice 1 plus
corrected slices 2–5, never a successful replay of the failed attempt. Do not
replay migration/recovery or the now-committed definitions import.

The preceding recovery docs and `catalog-demo.drawio` XML were **Architect
APPROVED**. Supplied independent UnitTester **actual visual validation PASS
for both revision-1 pages**, using official draw.io **26.0.16 Graph/mxCodec
SVG export + local Chromium PNG rendering**. Page 1's lower purple connector
label no longer overlaps the Future Governed Authority body; no new
clipping/edge issues were found. Page 2 is byte-identical to its prior accepted
version. Publication diagram SHA-256:
`f0854935644aaf422105b46ecad6c8017487f1e081d82d4e69709286ad910f7d`.
Render servers/browser were stopped; no SQL/cloud operations occurred.
This is presentation validation only: historical write evidence remains
incomplete and the write hold is unchanged. This checkpoint update requires
the same Architect's review; it has not been self-reviewed.

| Checkpoint | Current disposition | Required later evidence / expected state, not observed |
|---|---|---|
| Offline source/tests | Approved/pushed `7973979`; final focused 11 + 5 passed; preceding contracts 362 / adapters 182 passed | Scoped supplied results; no blanket claim or hosted/runtime qualification |
| Native transactions | Both commit and rollback qualified on actual Driver 18 path | Retain private qualification evidence; PARSEONLY remains unsupported/unqualified |
| Initial migration | Partial at slice 2 after 1 acknowledgement; only exact empty DemoExtension added | Failed attempt and original bytes retained, never relabelled successful |
| Exact-state recovery and custody history | Reviewed mechanisms retained; target has progressed to committed definitions | Final accepted evidence summary must preserve composite provenance, recovery-completion and fixed pre-dispatch-disposition; neither rewrites a failed terminal |
| Definitions + separate verify | Independently ACCEPTED, 1/1/1/0 | Exact unchanged draft bytes/provenance/receipt/schema and original 29 empty confirmed; 1 source, 3 entity types, 2 relationship types, 6 properties |
| Instances write + ordinary verify | Commit ACK at ledger 55; zero-byte evidence file, absent terminal retained; exit 1, evidence-failed / committed-unverified; ordinary verify failed closed for missing old proof | Historical write/session-closure evidence incomplete; no replay or normal-workflow-success claim; write hold remains |
| Independent current-state reconciliation | Fresh durable UnitTester report at 15:34:52.708600 UTC, matched with local compiled artifacts and retained ledger checks; same CodeReviewer APPROVED current-state reconciliation only; exact current 1/2/1/6 ACCEPTED | Exact draft + all 6 documents, keys/metadata hashes, 4 endpoint/5 evidence links, fixed snapshot/quantity, both receipts/ledger provenance, all 33 reviewed schemas, original 29 empty; historical proof incomplete and write hold unchanged |
| Rendered diagram validation | Independent UnitTester actual visual PASS, both revision-1 pages | Official draw.io 26.0.16 Graph/mxCodec SVG + local Chromium PNG; page 1 overlap fixed without new clipping/edge issues; page 2 byte-identical to prior accepted version; presentation only, not write-proof/hold disposition |

Use the numbered [operator runbook](../ontology/README.md#demo-i2-operator-runbook)
for the exact working directory, existing shared environment/`sql-preflight`
dependencies, protected config/permit/ledger prerequisites, stage approvals,
commands, expected output and failure reporting. This is not permission to
replay completed or uncertain stages. Never reset/replace the ledger or DROP
objects; fixed custody events are not general retry permissions. Instances
must not be replayed after the acknowledged commit/evidence failure. The fresh
current-state reconciliation does not replace missing historical evidence or
clear the hold; further reads still need separate exact approval. An evidence/
serializer fix alone cannot certify this attempt's history.
Original config/anchor/genesis/hashes/dates remain unchanged; only
enumerated §19.7 operations use fresh protected current permits of at most
30 minutes, preserving the 180-second entry budget and all replay/latch rules.
The original anchor window remains historical, not current exclusivity.
No tests, installs, cloud
operations or documentation self-review were performed by this author.

**Later update points:** preserve the supplied current-state-only approval and
qualified reconciliation label,
zero-byte historical evidence, absent terminal and write hold; a matching read
must never overwrite those historical facts. Any later hold disposition needs
its own reviewed authority, not a documentation relabel. Record safe
aggregate counts, UTC execution window, fixed outcomes, artifact snapshot and
independent reviewer disposition; keep actual run/evidence IDs, hashes tied to
private evidence, principal/target identifiers and raw observations private.
Mirror accepted stage labels/counts in the README demo section; have the
diagram's owner update its stage labels separately, and preserve the supplied
revision-1 visual PASS; later diagram revisions require their own independent
rendered validation. Definitions-only verification remains
**partial**, never “demo populated.” Unknown/partial/committed-unverified
outcomes must retain those labels and their recovery hold, not become PASS.

No Witness prerequisite applies to this explicit user-approved isolated demo.
This is a custom SQL catalog, not native Fabric IQ ontology or MCP. The bounded
payload is one unchanged draft plus six synthetic documents fixed at
**2026-12-01**; it is not publication, assignment, grants or hosted activation.
The supplied bounded current-state reconciliation does not establish governed
authority/publication, hosted authorization, full Gold coverage or production
qualification. Those remain separate future work.

## Synthetic cloud pilot — supplied offline evidence

**2026-12-15 update; supplied independent execution/review records, not
documentation-author runs.** Backend source/Python tests are **APPROVED by
`761ec48b`**, exact source hash verified. UI source/shared components/browser
tests are **APPROVED by `162`**. Bootstrap/main/infrastructure tests/offline
workflow are **APPROVED by `77`**. All application/infrastructure source/test
gates for the supplied checkpoint are closed. The Infra author's scoped
`infra/bicep/ontology-pilot/README.md` is now approved by the same Architect;
these four documentation updates still require that Architect's review.
Final CI wiring of both already-passing browser suites is a separately owned
pending delta, not a reason to relabel the supplied local tests as pending
or to claim those browser suites have already executed in CI.

This is the separate `/ontology-pilot/v1` / `ontology_pilot_synthetic` backend
and pilot browser, not governed `/ontology/v1`, `ontology_i2`, the local
test-identity workspace, authority/witness runtime or legacy hosted websites.
Their historical evidence below is not evidence that the new pilot is deployed.

| Supplied final evidence | Result | What it establishes / limit |
|---|---|---|
| Pilot API/identity/ODBC adapter tests | **32 PASS** | Network-blocked HTTP/JWT/admission/OBO ordering and RPC/result/fault contracts with mocked cloud/native boundaries, not real OBO or SQL |
| Pilot contracts, final run | **26 PASS, 0 skipped** | SQL/lifecycle source contracts, operator guards, context and Dockerfile assertions; not SQL execution or an image build |
| Earlier API regression run | **146 PASS** | Earlier supplied isolated API baseline; not a new final all-component run |
| Earlier catalog regression run | **291 PASS** | Earlier supplied catalog baseline; separate from pilot contract discovery |
| Final pilot browser | **34 PASS, 0 skipped; 17.268 s** | Behavioral/fault-injection browser coverage; test server substitutes MSAL, API responses are synthetic |
| Actual dist / bundled MSAL / CSP | **4 PASS, 0 skipped; 3.076 s** | Real built pilot assets/MSAL and strict CSP/redirect bridge under ephemeral loopback HTTPS; not Government sign-in/OBO |
| Pilot build/typecheck | **PASS; 0.784 s** | `build:pilot` TypeScript/Vite check/build; not container/native/runtime proof |
| Fresh bootstrap/main infrastructure tests | **18 PASS, 0 skipped; 16.754 s** | Compiled ARM/synthetic scope/input/stage graph checks, not provisioning |
| Infrastructure compilation/lint | **7 compile + 7 lint clean; 12.02 s** | Offline template checks only |
| Actual Backend settings loader, socket-blocked | **PASS; 3.46 s** | Synthetic emitted configuration accepted by real loader without network, not actual bindings/people/permissions |

All four reported UI failures were fixed before the supplied final browser
results and final source/test approval. Do not retain earlier failing/pending
review labels as current dispositions. Counts above are separate observations,
not additive proof of a combined final run.

**Docker and Podman were unavailable.** No image build/start was performed;
there is no actual image digest, native Driver 18/Fabric execution, certificate
OBO, effective SQL least-privilege, cloud transaction/race or deployment proof.
The final 26-test zero-skip result does **not** close those missing execution
classes. Source inspection of transactions/permissions is not a native SQL
engine, and a passing mock is not owner qualification.

### Pilot offline reproduction

These are optional **offline** reproduction procedures, not executions by this
documentation author or approval for live calls. For every step use the
worktree root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05`.
Prerequisites: Python 3.13, uv, Node.js 24 as applicable; dependency downloads
must be permitted. No tenant credentials, SQL target, PIM, cloud consent,
grants, resource changes or system-package installation is required.

1. **Synchronize the isolated Python dependencies.** The actual `cloud-pilot`
   extra and `ontology/uv.lock` are authoritative; do not alter the root
   `.venv`/legacy requirements.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv sync --project ontology --locked --extra cloud-pilot --extra api --group api-test
   ```

   Expected: locked environment sync, exit 0. If it fails, report command,
   dependency/tool error and exit; do not add credentials, native packages or
   cloud access to unblock the tests.

2. **Run the independent pilot API and contract suites.** Requires step 1;
   network/token/ODBC effects are blocked or mocked.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv run --project ontology --locked --extra cloud-pilot --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_cloud_pilot_*.py'
   uv run --project ontology --locked --extra cloud-pilot --extra api --group api-test python -m unittest discover -s ontology/contracts/cloud_pilot -p 'test_*.py'
   ```

   Expected on the approved snapshot: 32 and 26 tests respectively, `OK`; final
   contracts have zero skips. If a command fails or skips, report the exact
   command, test names/fixed failures, count/skips and exit; do not silently
   substitute live identity/SQL or count a skip as passed native coverage.

3. **Reproduce the separate isolated regressions.** Requires step 1. These
   commands identify the earlier supplied 146 API / 291 catalog evidence
   classes; discovery now includes new matching tests, so current counts may
   differ and must be recorded rather than relabelled as those earlier runs.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   uv run --project ontology --locked --extra cloud-pilot --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'
   uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
   ```

   Expected: `OK` for each suite. Report current counts/skips, command, failed
   names and exit on failure. These do not replace separate optional-provider
   suites, live acceptance or legacy hosted-app regression evidence.

4. **Install browser dependencies and build the actual pilot assets.**
   Requires Node.js 24; `npm ci` uses the component lockfile. No deployment
   approval is implied.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   npm --prefix ontology/web ci
   npm --prefix ontology/web run build:pilot
   ```

   Expected: successful typecheck/Vite build to ignored `ontology/web/dist-pilot/`,
   exit 0. Failure: report command, compiler/bundler error and exit. Do not edit
   generated assets or substitute the local `dist/` build.

5. **Install the isolated Chromium browser, if absent.** Requires step 4 and
   approved dependency downloads; existing platform libraries must suffice.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05/ontology/web
   npx playwright install chromium
   ```

   Expected: browser available, exit 0. If platform libraries/downloads fail,
   report the exact missing library/tool error and exit; coordinate with the
   environment owner rather than installing system packages.

6. **Run pilot behavioral browser checks.** Requires steps 4–5 and free
   loopback port 18773. Playwright owns the synthetic server; never reuse an
   existing server or run this concurrently with step 7.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05
   npm --prefix ontology/web run test:pilot
   ```

   Expected on the approved snapshot: 34 passes, zero skips, exit 0.
   Failure: report command, failed test/locator, count/skips and exit, with
   synthetic artifacts only. This test-only MSAL substitution is not a
   production mock switch or real authentication proof.

7. **Check actual built assets/MSAL/CSP separately.** Requires steps 4–5,
   `openssl` already available for ephemeral loopback TLS, and free port
   18773 after step 6 exits. No real certificates, accounts or credentials.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05/ontology/web
   npx playwright test --config tests/pilot/built.playwright.config.ts
   ```

   Expected on the approved snapshot: four passes, zero skips, exit 0.
   Failure: report command, failed test/CSP or bridge error, counts/skips and
   exit. The fixture's self-signed loopback TLS exception is test-local;
   never disable live TLS verification or broaden production CSP to pass.

Infrastructure reproduction remains with the separately owned
[`validate-ontology-cloud-pilot.yml`](../.github/workflows/validate-ontology-cloud-pilot.yml)
and [Infra runbook](../infra/bicep/ontology-pilot/README.md); both its source/tests
and that pilot-specific README's Architect review are approved.
None of these offline procedures starts the pilot or invokes an image builder,
cloud deployment, migration, seed or SQL grant.

### Pilot live acceptance scope — not completed evidence

The first cloud milestone is a real admitted **editor's** synthetic draft
save, new-request reload of the persisted revision, and stale-revision
rejection without an extra revision/audit. No second person's participation
or publication is part of that first milestone; no concurrent second-person
sign-in is required. RG+ACR bootstrap requires no human admission. Enabled
runtime/operator configuration nevertheless requires at least two genuine,
owner-approved human-policy entries: an editor and a distinct non-editor
reviewer/publisher. Actual independent-person review/publication is a later
bounded acceptance step requiring that non-editor's participation; mocks
cannot supply that person.

Missing real second-person bindings hold enabled configuration, not bootstrap.
There is no open admission architecture decision: do not fabricate identities,
relax settings, amend the API or report a one-entry runtime as accepted.
Concurrent-user isolation
remains **customer deployment acceptance**, not an additional operator
qualification prerequisite. Native target/identity qualification and each
named-resource/migration/policy/draft-seed approval remain separate from test
success. Exact live execution awaits real approved bindings and permissions;
no fake URL, assertion, user grant or cloud result is supplied here.

## 1. How to interpret the evidence

### Proposed ontology SQL acceptance (S6; not execution evidence)

The separate [Fabric SQL ontology validation strategy and acceptance matrix](architecture/fabric-sql-ontology-validation.md)
maps proposed schema/history/security/migration requirements to synthetic
scenarios, expected results, test levels and accountable owners. It includes
existing local regression commands, not a new SQL test runner or passed results.
The corrected design remains a dependency pending independent review; all real
SQL access requires separate explicit approval. Customer concurrent-user
isolation testing is outside this backlog; local transaction concurrency
correctness remains a design requirement. This proposal does not change the
historical hosted evidence below or close any human/live gate.

| Evidence class | What it establishes | What it does not establish |
|---|---|---|
| Automated, local or hosted CI | Repeatable behavior of code, fixture data and mocked cloud/identity clients; browser rendering and request contracts | Live Entra authentication, Fabric grants or dependency availability |
| Live, automated deployment checks | Actual HTTP responses, image/configuration readback, assets and preserved deployment boundaries | A successful signed-in data query just because health is up |
| Live, operator SQL checks | Reported SQL identity and permitted/denied access under the selected account | That a browser request used the same identity unless separately verified |
| Live, direct operator model check | The configured model accepted the bounded routing request and selected the expected route for one question | Application managed identity, API authentication, OBO retrieval, other questions or broad routing quality |
| Live, operator browser checks | Observed question/answer behavior for the reported site, account and release | An independent token/SQL trace or concurrent-request isolation |
| Live assets with an auth adapter stub | Actual deployed UI/assets/configuration render correctly | Live sign-in or authenticated data retrieval |
| Retained, proposed or customer-owned | A recovery baseline or a scenario still needing customer execution | A passed test |

Screenshots and chat reports are identified as operator evidence, not silently
upgraded to automated or independently traced results. Some original-site
screenshot crops did not independently display the hostname or account.
Successful sign-in is not proof of data authorization. An application-policy
403 is not proof that Fabric rejected a query; the application may stop it
before SQL.

### Source-catalog importer offline validation

The supplied implementation handoff reports independent approval of the
metadata importer and passing offline suites: **15 tests** in
`ontology/contracts/test_source_catalog_import_e2e.py` and **18 tests** in
`ontology/contracts/test_source_catalog_import_intent.py`. These are historical
handoff counts, not the current suite sizes. The end-to-end suite uses
synthetic captures and injected fake providers/SQL collaborators.
The end-to-end tests also guard common Python socket and process-launch APIs,
and fail if those guards are called, even if an exception is caught. These
guards are test safeguards, not a sandbox: native drivers and arbitrary
injected collaborators are not proven unable to perform external I/O.
It covers the integrated readiness validator, fixed-scope SalesLT metadata
reader behavior, semantic-manifest and exact-binding checks, closed authority
and target gates, modeled append/readback/replay/unknown-outcome behavior, and
migration artifact/checksum and DDL-denial cases. These results establish
offline contract behavior only; they do not qualify a live source or target SQL
provider or demonstrate target population. The documentation-only follow-up
did not rerun tests.

The migration manifest for
[`0003_source_catalog_import.sql`](../ontology/migrations/0003_source_catalog_import.sql)
states `execution_permitted: false` and `activation_permitted: false`.
The runner enforces that denial even when the caller opts in and supplies a
capable operator object. According to the execution records for this
implementation, no live source or target reads, DDL or writes were performed for
this importer. The code/tests do not establish external target state. Supplied
target counts and protected-byte snapshots remain **UNVERIFIED**;
`CatalogVersion=0` is not a target binding. No
`CatalogVersion`, generation or head bootstrap, `SourceCatalog*` mutation,
business-data/value import, Demo drop, or catalog population has occurred.
There is no importer API endpoint or UI behavior.

To reproduce the offline suites, use the repository root. These commands do
not contact a source or target or execute the migration:

```bash
cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_source_catalog_import_e2e.py'
uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_source_catalog_import_intent.py'
```

Expected: `OK` for both suites. Passing them does not establish a qualified
Government source/target OBO or ODBC path, exact existing target/catalog/
version/generation/head binding, semantic authorization, authority genesis or
provider qualification, live SQL transaction/recovery behavior, or populated
`ontology_i2`. See the [component implementation notes](../ontology/README.md#reviewed-end-to-end-source-catalog-metadata-importer)
for the implemented-versus-gated boundary.

### Local operator Government SQL source reader — offline evidence only

The newly reviewed local source reader is default-off and operator-only. Its
dedicated `source_profile` and exact one-entry `source_allowlist` are separate
from the target `GovernmentDatabaseProfile` and target SQL preflight; target
configuration and preflight scope are unchanged. The source profile admits
only one lowercase ASCII DNS label beneath the Government high-datawarehouse
suffix, database `ingots`, source ID `saleslt-mirror`, the exact Government
authority and SQL scope, and encryption with certificate and hostname
validation. Its private config also requires expected tenant and subscription
UUIDs; do not disclose those values or the endpoint.

The local CLI requires explicit operator opt-in and an already approved
Government user session. Its token remains in memory only. It uses nine fixed
SQL statement templates for the nine allowlisted `SalesLT` objects. On
successful capture, ten statements execute because aggregate counts run before
and after; one template verifies the database name and is not a system-catalog
query. The reader does not retrieve business rows, values, samples or
credential columns. Source-observed metadata is distinct from supplied
key/foreign-key facts, and provenance is sanitized. Any resulting capture and
evidence sidecar are stored only in ignored, restrictive `ontology/.local/`.
This is not hosted OBO, hosted authority, target binding/writing, import
enablement, or a target write path. It performs no DDL, DML, catalog import or
Demo cleanup.

The Unit Tester handoff reports **14 source-configuration tests**, **355 full
ontology contract tests**, and **38 adapter-preflight tests**. These are
offline, fake-based results only—not live Government source qualification,
connection evidence, or proof of a successful capture. The source-capture
command was attempted after code review and returned
`SOURCE_ENDPOINT_BINDING_ABSENT` before CLI token acquisition, ODBC, metadata
queries or capture. No source metadata was read and no capture was created.

From the repository root, the standard full ontology-contract command is:

```bash
cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_*.py'
```

The reported test counts do not establish an approved live source binding,
qualified Government identity/ODBC access, live source metadata, or a
successful capture. For the operator configuration shape, exact capture
command, approval prerequisites and troubleshooting boundaries, see the
[local source-reader runbook](../ontology/README.md#local-operator-government-sql-source-reader).

### Release and evidence baseline

| Item | Recorded baseline |
|---|---|
| Latest complete CI baseline used here | Merged commit `a0d68f4`, [successful run 48915939132](https://github.com/Coding-Forge/quartermaster/actions/runs/48915939132) |
| Hosted runtime source | `a0d68f4`, runtime-only Government ACR build `hak` |
| Current automatic-routing image digest | `sha256:fb4c3300f1fb3bff670ce2093dbf121da9a18e025159aa7169598180580e92cb` |
| Previous selector image / retained rollback | `sha256:ad86e5a4109cd79886846c1af68cdf73359ebdedf8cf76ca8763f584e3dfda30` |
| Earlier mandatory-OBO image | `sha256:b4db09fbc3c1ac963af47e616c8c54584889d3e2c077be98ea3eb4f27fa691ac` |
| Environments | Original application and separate validation application, reusing existing synthetic backends |
| Supply-chain data | Curated Gold evidence through the Lakehouse SQL analytics endpoint |
| Explore data | Isolated synthetic `QuartermasterExplorationTest` Warehouse; regular and restricted Program 001 views |
| Documentation/source change record | [PR #22](https://github.com/Coding-Forge/quartermaster/pull/22) and [routing PR #24](https://github.com/Coding-Forge/quartermaster/pull/24); deployment was performed separately after merge |

Older managed-identity SQL checks below are historical. The original Explore
promotion initially preserved that supply-chain identity; it was **not**
completion of the all-path OBO requirement. The later mandatory-OBO correction
and its separate acceptance supersede that assumption.

### Empty authority resource provisioning — 2026-12-15

**Historical App Service resource observation, not current VM-shell evidence.**
The later offline VM source replacement did not create, migrate, adopt, stop
or remove these resources. Its preserved App Service parameter examples and
deployment instructions are not valid inputs/procedures for current VM source.

**User-authorized resource creation succeeded; independent post-state verdict:
PASS for provisioning state only** (report completed
2026-12-15T14:48:23.777736+00:00). The Azure CLI operator pinned 14 artifacts,
created three resource groups and completed three root deployments. Architect
review approved the creation evidence contingent on independent post-state
inspection. A different observer then directly inspected ARM state; this does
not claim a different human or Azure principal.

Observed in `usgovarizona`: one dedicated Linux S1/Standard plan and disabled
witness shell; two distinct `StorageV2` / `Standard_LRS` accounts with private
containers. Public networking remains disabled with default-deny rules and no
allow exceptions; no runtime connectivity was enabled. Ledger versioning and
creation-time version-level immutability capability are enabled, **not retention
protection**; the head remains mutable and nonversioned. **Disabled is not
stopped.**

The observer reports zero deviations and 12 explicit not-verifiable limitations.
These are management field/graph observations, not test scenarios or AF3
acceptance. Restricted evidence references (ignored local files, not public
attachments): `.azure/authority/precheck-phase1.local.json`,
`.azure/authority/creation-phase2.local.json` and
`.azure/authority/postcheck-phase3.local.json`. The historical nine-test offline
result below is separate; no tests were rerun for this documentation checkpoint.

No grants, retention policies/locks/holds, key or credential operations, Blob
writes, runtime deployment, SQL journal or identity setup, genesis or ontology
operations were performed. ARM `Succeeded` and matching management state do not
prove Blob emptiness, effective grants, independent custody, complete currentness/
nonrollback, qualified clock/latch, data-plane/API behavior or production
readiness. Operator provisioning is not future per-human OBO SQL execution.
Government support was observed only for the exact executed resource operations,
not general regional/service availability. **The provider is not deployed or
qualified.** Remaining live actions still require separate approval under
[ADR 0007](adr/0007-authority-provisioning-only-bicep.md) and the
[AF3 gates](plan.md#historical-checkpoint-offline-af3-qualification-plan--not-qualified).

## 2. Automated test compilation

### Authority Bicep provisioning-only checkpoint

**Historical App Service checkpoint — 2026-12-15.** Independent
Code Reviewer static approval covers the authority implementation, CI and
synthetic examples. The independent tester reports
`python3 -m unittest discover -s infra/tests -p 'test_*.py'` passed **9 tests in
24.052 seconds**. The suite compiled all seven authority templates plus hosted
`main.bicep` using Azure CLI/Bicep 0.46.1. `git diff --check` also passed.
No cloud operations occurred. This checkpoint is separate from the historical
hosted and AF2 results below; it does not revise, sum or reuse them as
infrastructure qualification.

The [infrastructure guide](../infra/README.md#authority-bicep-provisioning-only)
now distinguishes the current VM witness from historical App Service inputs/
existing-vault handoff and unchanged ledger/head interfaces. The
[reviewed design](adr/0007-authority-provisioning-only-bicep.md) and
[current plan](plan.md) retain the separate approval and AF3 gates.
Hosted `infra/bicep/main.bicep` and
`infra/parameters/customer.example.json` remain unchanged.

#### Offline candidate-image checkpoint — 2026-12-15

**Supplied independent evidence, not executed by this documentation author.**
The tester reports
`.venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'`
passed **22 tests, zero skips, in 64.119s**, using Python **3.13.11** and
Bicep **0.46.1 (545b338e2c)**. This run contains **15 legacy plus seven image
tests**, not 22 new tests or results additive to prior infrastructure runs.
It compiled **13 inputs: 12 authority templates plus unchanged hosted main**,
using the existing local compiler's `build --no-restore --stdout` with ARM
captured in memory. All four new image Bicep sources passed
`lint --no-restore`, no diagnostics; `git diff --check` was clean.
The supplied Code Reviewer verdict is **APPROVED** for those four sources
and test-file Git blob `e2fe6e2287bb3768f671666a8ec1cdbacee78ca4`.
Documentation review is separate and pending. No generated
`validation-results.json` is claimed.

The new files are `infra/bicep/authority/witness-image.bicep`,
`infra/bicep/authority/modules/witness-image.bicep`,
`infra/bicep/authority/modules/witness-image-require-valid.bicep` and
`infra/bicep/authority/modules/witness-image-subscription-require-valid.bicep`.
Seven image tests cover the finite required/sealed interface, computed guards
and ordering, exact cloud/scope/source-version/name rejection, valid lexical
boundaries, source/output bindings across a second synthetic subscription,
fixed native disk/default-private gallery/definition/version properties, exact
expanded resource inventory and absence of forbidden operations. Both wrapped
and direct-module paths are exercised; the existing hosted fingerprint check
remains. No existing resource template or historical example was changed.

**Model limits:** the image-only `ImageArmModel` models ARM's case-insensitive
string equality and derives subscription context from actual modeled scope;
image guards use case-sensitive array membership for exact bindings.
The older VM evaluator's `equals` remains case-sensitive, unlike ARM string
equality. Thus legacy passes do **not** prove case-sensitive VM rejection;
correcting/qualifying that historical model/source contract is outside this
image approval. Both evaluators are bounded offline subsets, not the ARM
engine, live parameter validation or a claim that every possible input works.

No cloud reads, what-if, deployment/adoption, VM boot, image-byte/native-profile
or runtime qualification occurred in this checkpoint. Compilation/model/lint
results establish neither effective privacy/custody nor capacity, Government
API/source availability, safe immutable-property reconciliation or unchanged
live resources. All retained-resource costs and [external preservation
gates](../infra/README.md#candidate-image-only-finite-interface-and-retained-resources)
remain. No app/runtime suite, CI execution or live result is implied.

##### Numbered candidate-image offline reproduction

These are instructions for a separately assigned validator, not execution by
this documentation author. For every step use working directory
`/path/to/quartermaster` (the checkout containing the reviewed image sources).
Prerequisites: independent source/test approval, existing root `.venv` with
Python 3.13, Git and an already installed/cached Bicep compiler. No login,
downloads/restore, private inputs or cloud approval/operations are needed.
Missing prerequisites block, not skip-to-pass.

1. **Compile and test once**, from `/path/to/quartermaster`:

   ```bash
   cd /path/to/quartermaster
   .venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'
   ```

   Expect exit 0, `OK`, 22 tests and zero skips, including all 13 compilation
   inputs. On failure report failing test IDs, safe relative paths/diagnostic
   codes and exit status; no real bindings or raw private exception payloads.
2. **Lint the four new sources**, from `/path/to/quartermaster`, with the
   existing compiler (use `bicep` instead if resolved from PATH):

   ```bash
   cd /path/to/quartermaster
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/witness-image.bicep
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/modules/witness-image.bicep
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/modules/witness-image-require-valid.bicep
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/modules/witness-image-subscription-require-valid.bicep
   ```

   Expect exit 0/no diagnostics for each. Report missing/unsupported tooling
   as blocked, otherwise safe path, diagnostic code and failing exit status.
3. **Check whitespace**, from `/path/to/quartermaster`, using existing Git:

   ```bash
   cd /path/to/quartermaster
   git diff --check
   ```

   Expect exit 0/no output. Report safe relative path/line and exit status on
   failure; preserve unrelated changes. Do not apply IaC, change tooling,
   commit or publish as part of this offline procedure.

#### Earlier offline Linux VM-shell checkpoint — 2026-12-15

**Supplied independent result, not executed by this documentation author:**
infra test author/executor `9137` reports
`.venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'`
passed **15 tests in 49.164s, zero skips**, on Python **3.13.11** with
Bicep **0.46.1**. Eight authority templates plus hosted main compiled offline.
`lint --no-restore` on all three changed Bicep files returned exit **0** with
**no diagnostics**; whitespace was clean. Code Reviewer `ea35` returned final
**APPROVED**, no findings, for all three IaC files and tests. This documentation
is submitted for independent Architect `9ded3737` review, not self-approved.

Current source is `infra/bicep/authority/witness.bicep`,
`infra/bicep/authority/modules/witness.bicep` and the new resource-free
`infra/bicep/authority/modules/witness-require-valid.bicep`. Ledger/head,
their shared `require-valid.bicep`, historical witness examples and hosted
main remain unchanged. Both preserved App Service witness examples
(`authority.witness.example.json`, `authority.witness-key-reference.example.json`)
and old App Service deployment instructions are **historical, not VM inputs
or procedures**. No new VM parameter example or live command is supplied.

That checkpoint's suite resolves only an already installed local `bicep` executable
from PATH or the existing `$HOME/.azure/bin/bicep`; compilation uses
`build --no-restore --stdout` and captured in-memory JSON. It does not use
Azure CLI auto-install/restore. The required inventory is three entry points,
three resource modules and two guards; optional network/storage decomposition
modules were not added. The limited ARM-expression model fails closed on
unsupported syntax; it is **not the ARM engine**.

Checks cover both wrapped/direct-module signatures, computed true-only guard
dependencies, exact Government/resource-group scope, sealed disk profiles,
required/wrong-mode/unknown inputs and forbidden resources/payloads. VM cases
cover generalized image/mandatory OS profile/`FromImage`, exact account and
computer-name constraints, unchanged single-key mapping and derived path,
password-authentication denial and canonical RSA wire-layout equivalence
against an independently authored standard-library decoder, including malformed
lengths, mpints, padding/pad bits and trailing data. All four Dedicated/Reference
× Dynamic/Static network combinations and both state-disk modes are exercised,
including static usable-address bounds and Reference/Static prefix declarations.
Assertions retain deny-all network posture, separate preserved state, structural
outputs/fixed blockers and ledger/head/hosted regression fingerprints.
The existing credential-free CI wiring is not a reported CI result; no timeout
or CI change is part of this checkpoint.

These **15 infrastructure tests** are neither additional hostname cases nor
a runtime rerun. Keep them separate from the prior **11 focused hostname tests**
and historical **123-test/two-corrected-test** records
[below](#authority-witness-runtime--offline-handoff-reconciliation), and from
the historical nine-test infrastructure result. None is additive qualification.

#### Historical VM-shell offline procedure (15-test snapshot)

These are the earlier 15-test snapshot's offline instructions; for the current
22-test image checkpoint use the candidate-image procedure above.
These are offline-only instructions for a separately assigned validator,
**not actions or results of this documentation checkpoint**. Every step runs
from the explicit repository root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Prerequisites: independently approved source/tests, existing root `.venv`
Python 3.13, Git, and a local Bicep compiler with required type data already
installed/cached for offline use. Missing tooling/cache blocks this procedure;
do not install, restore, log in, inspect protected inputs or make cloud calls.
No cloud, deployment, private-input or live-operation approval is granted or
required for these offline-only commands.

1. **Compile and exercise synthetic graph/input checks once.** From the
   explicit repository root above, with those existing offline prerequisites:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   .venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'
   ```

   Expect 15 tests, exit zero, `OK`, zero skips. The suite itself compiles eight
   authority templates plus hosted main; no duplicate build is needed.
   Missing tooling is blocked, not a skip-to-pass. Report failing test IDs,
   safe repository paths, fixed diagnostic codes and exit status, never actual
   account/key/parameter values. Do not fetch tooling or increase timeouts.
2. **Lint only the changed witness files, without restore.** From that same
   explicit repository root, if the existing local Bicep supports lint:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/witness.bicep
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/modules/witness.bicep
   "$HOME/.azure/bin/bicep" lint --no-restore infra/bicep/authority/modules/witness-require-valid.bicep
   ```

   If the compiler was resolved from PATH instead, use `bicep` in place of
   `"$HOME/.azure/bin/bicep"`. Expect exit zero/no diagnostics for each file.
   Report unsupported/missing tooling as blocked; otherwise report safe path,
   diagnostic code and each failing exit status. No upgrades or installation.
3. **Check whitespace without changing files.** From that repository root,
   with Git installed:

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   git diff --check
   ```

   Expect exit zero and no whitespace errors. Report repository-relative
   path/line diagnostics and exit status. Preserve unrelated work; do not
   stage, clean up, commit or deploy as part of this procedure.

Even a successful offline run establishes neither Government API/SKU/image
availability nor actual ARM acceptance, real subnet configuration/address
availability, approved administrator/private-key custody, image sanitization,
platform-channel denial or actual isolation. Reference/Static prefix checks
validate only a declaration; the network owner must later verify an exact
actual configured-prefix match, no address conflicts and inherited controls.
There is no full-runtime-suite or real Government target qualification here.
The VM shell supplies no production trust adapter, qualified system time,
durable cross-host/death/clone/restore exclusion, independent quarantine,
retained genesis, native/CA profile, AF3, writer integration or ontology population.

Neither does this result establish historical stopped App Service state,
inherited locked protection, complete non-rollback Blob inventory, conditional-write behavior,
exact-key rights, OBO/custody, qualified clock or durable startup safety.
`enabled=false` requests disabled/offline behavior, **not a declarative stop
guarantee**. Ledger version-level immutability capability at creation is an
irreversible choice, **not locked retention**; no objects may precede separately
approved and verified inherited locked protection. Operational stop/verification,
networks, protection, permissions, Fabric/Entra/Key Vault ceremonies, runtime
packaging/launch, Government AF3 qualification and clean final genesis remain
separate, unperformed gates. This slice authorizes none of them.

### Independent authority foundation implementation (AF2)

The separate `ontology/authority_foundation/` component implements the approved
provider protocol, real SQL/Blob/Key Vault transports and a default-off API
factory. `journal.sql` is an unexecuted artifact for a separate journal
database. Nothing in this checkpoint installs that artifact, establishes
provider genesis or populates the existing 29 ontology tables.

The optional `authority-foundation` extra has a dedicated CI job. Its isolated
test root is `ontology/contracts/authority_foundation/`, not the source
directory or base-contract discovery:

```bash
uv run --project ontology --locked --extra authority-foundation python -m unittest discover -s ontology/contracts/authority_foundation -p 'test_*.py'
```

Independent Unit Tester-authored tests exercise canonical event/checkpoint/
snapshot roundtrips, genesis/check/policy/own-receipt flows, current-policy
admission, complete-history tampering, commit/abort evidence, mutation/window
bounds, self-revocation and transport guards with synthetic keys and mocked
cloud/identity/native operations. Focused regressions cover late SQL connection
disposal and pre-reservation quarantine, plus bounded ASGI delivery with no
partial-response retry.

Independent Unit Tester validation passed **63 tests in 130.872 seconds**.
Subsequent narrow validation passed **4 tests in 5.608 seconds** for canonical
account/key separation and the happy flow, then **9 tests in 40.965 seconds**
for five-key separation, representation-only SQL timestamp tampering,
self-revocation delivery failure/cancellation/timeout and normal flows.
These runs overlap; they are not summed as unique coverage. The final dedicated
suite discovers **73 tests** and runs in CI. Base-contract discovery still
collects its own 291 tests without the optional suite.

Compilation, documentation-backed initializer-contract validation and staged
whitespace checks passed. No live result is implied by these local checks.
Independent Code Reviewer approval covers the frozen source, SQL artifact,
tests, optional dependencies, CI and documentation, with no remaining findings.

Storage's explicitly pinned `https://storage.azure.com/.default` audience is
the documented shared resource for sovereign clouds; requests still use
Government Entra and exact Government Blob endpoints. That public reference
is not qualification of a particular account, role or immutable inventory.

Actual delegated-principal/transaction behavior, immutable-at-creation and
complete non-rollback inventory, clock/custody and durable single-instance/
restart controls remain qualification gates. No live token acquisition, SQL
connection, resource inspection, provisioning, grant, migration, catalog load
or activation was performed. Existing schema-creation evidence below is
separate and is not reused as authority for this provider.

### Authority witness runtime — offline handoff reconciliation

**2026-12-15; synthetic/offline only; this documentation update awaits Architect
review.** Prior source-alignment documentation (Docs Writer `f7922814`) was
Architect approved (`e4e82161`). Existing independent source/builder/dependency/CI
offline-only approval is unchanged. The final corrected-test Code Reviewer
verdict is now **APPROVED**, with no material findings. This is not launch
readiness or a new full-suite pass.

#### Retained versus subsequent test evidence

| Evidence | Observed/reported result | Boundary |
|---|---|---|
| Retained `full-layer-before-review-test-isolation-fixes.log` | **123 tests in 377.317s, OK** | Historical full-layer run before two test-only corrections; not rerun by the final validator. |
| Recovered original session `2cfa0fbd-6d49-4ef2-bf21-a1b0edf09f7a` (`events.jsonl`) | Corrected targeted run: **2 PASS**, 2026-12-15 **16:17:23Z** | Session provenance, not a retained post-correction full-layer log. |
| Subsequent independent runtime validator, reported in handoff | Exact two-test selector: exit **0**, **2 passed in 4.399s** | Corrected cases only; no full-layer rerun. |
| Final corrected-test Code Reviewer, reported in handoff | **APPROVED**; same **2 tests passed in 5.080s**; diff check **PASS** | No material findings. Redundant broad run stopped; no new full-suite result. |

The two corrected cases in
`ontology/contracts/authority_foundation/test_runtime.py` are:

- `RuntimeLifespanTests.test_tls_untrusted_chain_fails_before_external_authorization`
  (reviewed lines 938–954): replace only the CA trust anchor, preserving a valid
  leaf/key/SAN/fingerprint so rejection isolates certificate-chain trust.
- `RuntimeArchiveTests.test_profile_cannot_substitute_unlocked_wheel_or_smuggle_private_path`
  (reviewed lines 1240–1250): restore the valid wheel hash before adding the
  unknown field, so the second rejection isolates the closed profile schema.

These are test-only isolation corrections, not production behavior changes.
The overlapping targeted runs are not summed with each other or the historical
123 tests. There is no retained or reported completed full-layer run against the
corrected tests.

The subsequent independent validator also reports
`uv lock --project ontology --check --offline` exit **0** (**66 packages**),
`git --no-pager diff --check` exit **0**, and `uname -m` = **aarch64**.
That validation performed no edits, evidence writes, install/sync, cloud calls
or service launch. The reported whitespace checks precede this documentation
reconciliation; they are not checks of these new edits. This documentation
author did not execute builds/tests or independently reproduce these results.

#### Existing synthetic artifact evidence and unresolved gates

Safe retained evidence remains under ignored
`ontology/.local/authority-runtime-test-release/`: the historical log above,
`independent-evidence.json`, `synthetic-unqualified-runtime-profile.json` and
the five siblings in `release/`. The retained build execution used
`runpy.run_path` under the test guard with unchanged builder CLI arguments.
The manifest records `constructed-launch-blocked`, `evidence: synthetic`,
`native_reconciliation: not-performed-by-builder` and content-addressed worktree
identity, not a merged SHA. Retained archive SHA-256:
`aa6dca44e611de97f9a971b902a25bfde98b576c5d4e0a790361e32ee22b51cc`.
These are existing records, not newly generated or rehashed artifacts.
**`validation-results.json` does not exist; none was created, nor was any
replacement evidence artifact.**

The actual retained test host was Linux **aarch64 / CPython 3.13.11**.
The synthetic profile asserts an x86-64 target; that is not an observed target
inventory. Outside-checkout extraction exercised real imports, configuration,
assembly, TLS setup and enabled lifespan, with external trust, public CA path
and server substituted and network/native/token/listener operations forbidden.
It proves neither a direct-TLS handshake nor effective HTTPX/ODBC trust.

Still unqualified: the observed Linux x86-64/CPython target profile, approved
selected wheel cache, unixODBC/Driver 18 and complete native closure versions/
hashes, and approved effective CA trust. Still blocked: production trust adapter,
current build/root/approval/key custody, qualified system UTC, durable cross-host/
process-death launch exclusion and idle ingress quarantine, direct-TLS/exact-Host/
hosting compatibility, AF3 qualification and clean final genesis. Synthetic
construction and corrected-test approval establish neither a package-complete
release nor deployment, authorized operation or closure of any launch gate.
The [runtime guide](authority-runtime.md) describes the implemented refusal
boundary; [operational approvals](customer-deployment.md) remain separate.
Historical AF2, provisioning and hosted evidence are unchanged and not reused
as qualification for this runtime.

### Fabric schema initialization evidence

**2026-12-15 UTC; directly observed, merged source `63c0ef6` (PR #73).**
The user explicitly approved one live schema-only attempt and confirmed active
PIM plus a coordinated 60-minute window without competing schema writers.
Local installed-manager/driver-registration checks passed in **0.014 s**.
Fresh read/DDL permits bound the revised query fingerprint and unchanged
target/operator/artifacts to **`03:49:43Z`–`04:49:43Z`**. Historical identity
provenance was checked against its own old registry/custody, not treated as fresh
query authority; no new Graph lookup or account switching.

| Observation | Result |
|---|---|
| Single invocation | `04:02:06Z`–`04:02:23Z` |
| Attempt | `0f55e6f4-1dd3-4c4a-9ef1-e9f0528a0648` |
| Tool exit/disposition | `0` / `CREATED_UNVERIFIED`, `code: null` |
| Confirmed DDL prefix | **38/38**, no in-flight statement |
| Capture / client closure | Complete / confirmed |
| Ordered custody | 105 intents; 58 query captures; 9 controls; 38 DDL completions |
| Exact private attempt files | 212 |
| Total custody bytes, including consumption records | 77,580 of 8,388,608 |
| Subsequent independent offline disposition | **VERIFIED_INERT_SHELL** |

Offline custody reconciliation checked canonical capture/frame bytes, complete
ordered filenames, source/candidate/config/query/statement-map/permit hashes,
both durable consumed-permit authorizations, timestamps and the final receipt.
All matched. No extra result set, unhandled diagnostic or missing completion
was reported. The full revised batch completed this one approved attempt; that
does not establish the original mismatch's cause or general target behavior.

The authored `ontology_i2` schema and its 29 tables were created and all
verification was captured. Independent Code Reviewer reconciliation against
the pinned SQL, manifest and SI2 source-semantics contract completed with
**no unresolved mismatch or missing metadata evidence**. Its approved
recommendation, combined with the separate custody reconciliation, establishes
**VERIFIED_INERT_SHELL** for this captured attempt; the original tool receipt
remains `CREATED_UNVERIFIED` and is not rewritten.

| Independently reconciled metadata | Result |
|---|---|
| Authored objects | 155: 29 tables, 29 PKs, 7 UQs, 37 CHECKs, 53 FKs |
| Ordered columns | 160; types, lengths, precision/scale, collations, nullability and projected flags matched |
| Indexes / ordered key entries | 41 / 79; 36 constraint-backed, 5 explicit, both filtered predicates matched |
| CHECKs | 37 equivalent expression trees; enabled/trusted, no replication exceptions |
| FKs / ordered endpoint pairs | 53 / 81; exact referenced keys, enabled/trusted, immediate NO ACTION |
| Ownership | Exact dbo schema owner; all authored objects inherit ownership |
| Extra user objects / DDL triggers / explicit permissions | 0 / 0 / 0 |
| Engine-internal rows | 51, unchanged in all three captures |
| Q1 and Q14 | All three occurrences satisfy their exact contracts |
| Empty tables | 29/29 integer-zero results, including FormatRegistry and StoreState |

The reviewer used read-only standard-library artifact/scalar, structural/index,
CHECK syntax-tree and FK/key-reference comparisons. All artifact pins and 38
statement-slice hashes matched. CHECK comparison preserved precedence, NULL
predicates and exact literals, not whitespace-stripped hashes.
Specifically reviewed representations included parentheses, equivalent IN/OR
expansion and numeric decimal rendering. `CK_I2_FormatBytes` is attached to its
sole referenced column in metadata although authored at table level; exact
name/table/column/predicate/enforcement matched with no row-predicate or NULL
semantic change. Initial review-script assumptions about catalog rendering and
identifier casing were corrected, not repository files or server definitions.

The reviewer also approved the new documentation summaries before this final
disposition was recorded. No installation, file mutation or live client was
used by the reviewer. This is not ongoing server-change monitoring.
There was no retry, repair, COMMIT/ROLLBACK, seeding, grant,
application cutover or store activation, and no further live request followed.
This is operator user-role schema creation, not hosted OBO, authenticated
application persistence, native Fabric IQ ontology or general permissions,
concurrency, recovery, history, security/retention or production qualification.

No runtime or SQL artifact changes are part of this evidence-only checkpoint.
The one documentation-backed query-registry test and `git diff --check` passed;
no full suite was rerun. PR #73's 162 offline adapter passes and seven successful
CI checks remain separate evidence, not proof of schema semantics.
Raw captures, private endpoints/principals, permits and receipts stay only in
ignored private custody.

### Q14 entry-snapshot candidate - editor observations and offline scope

The user supplied Fabric editor screenshots after the retained operator failure.
The full original controls/Q14 comparison returned
`0, 1, 5000, 0, 1, 1, 1, 1, 1, 1, 0`. A subsequent simpler batch setting
implicit transactions off, declaring int/smallint entry indicators and selecting
both captured and live count/state returned **`0, 0, 0, 0`**. These are separate,
user-run batches reported on 2026-12-15 UTC, not proof of the underlying cause,
PIM effects or full revised ODBC behavior. Screenshots are not added to Git.

The offline candidate changes only Q14 text: two fixed typed declarations
capture transaction count/state before the full projection. All eleven output
aliases/types and the strict `0/0` requirement remain, along with every other
session check, the existing controls, operation order, single-result-set
requirement, budgets, custody and independent admission gates. No active
transaction is accepted, repaired or silently committed/rolled back.

The registry fingerprint changes, invalidating earlier-query permits; the
pinned schema SQL/manifests/statement map remain unchanged. New regression
coverage includes stale read/DDL permit rejection, strict entry-value rejection
before and after DDL, typed projection/native single-batch transport and refusal
of an extra result set. Mocked transport cannot establish T-SQL engine behavior.
From the repository root, offline unittest discovery of
`test_operator_initialization*.py` passed **92 tests**, then the full adapter
`test_*.py` discovery passed **162 tests**; `git diff --check` passed. These use
the existing locked ontology environment without installing dependencies.
Independent Architect review approved the offline contract/implementation with
no blocking defect; it did not independently rerun these tests. Entry sampling
does not establish state throughout or after the probe, and no target engine
behavior is inferred.
No live agent connection, token request, SQL execution or initialization followed
the user-supplied comparisons. The full revised batch still requires separate
live approval and fresh bound permits.

### Post-PIM initialization - retained Q14 transaction-state mismatch

**2026-12-14; directly observed, merged source `bbca00c` (PR #72).**
All seven PR checks passed. After reported PIM activation, the user explicitly
requested another attempt and authorized needed patches. Local protection/
provenance/registration/environment-only ABI checks passed in **0.010 s**;
existing Government CLI user/tenant/subscription context matched private
configuration. No PIM assignments or grants were inspected or changed.

The first local preparation helper stopped before token acquisition or SQL
connection after creating one unused mode-`0600` read permit. Its directory
fsync step incorrectly required owner-only permissions on the existing trusted
`.local/` directory (`0755`). The session-only helper was corrected to admit
that non-writable-by-others directory without changing permissions or production
guards. The unused partial permit was preserved. A new, differently named
owner-only read/DDL pair then bound the pinned artifacts and window
**`22:50:50Z`–`23:50:50Z`**. No Graph lookup, login, account switch or
installation occurred.

Exactly one initialize-mode SQL attempt ran from **`22:51:04Z` to `22:51:12Z`**:
exit `1`, `BLOCKED_BEFORE_DDL`, `code=eligibility-denied`,
`closure_confirmed=true`, `capture_complete=false`, zero confirmed DDL and no
in-flight DDL ordinal. Private custody contained **16 intents, seven query
captures, nine control completions and zero DDL intents**, plus the final
receipt. The worker/controller correction retained the rejected Q14 this time.

Offline inspection reconciled both consumption linkages and the pinned
artifact/query/configuration bindings, rechecked all six preliminary captures
and nine control completion records, and reproduced the Q14 rejection from
the saved result. Its **only mismatch was `XACT_STATE() = 1`, expected `0`**.
`@@TRANCOUNT = 0` and every other required session-state value matched.
Database identity/permission/absence checks passed before Q14. These facts do
not establish what PIM changed or recover the earlier missing Q14 results.

Microsoft documents `XACT_STATE() = 1` as an active committable user transaction,
not an absent transaction. The coexistence with `@@TRANCOUNT = 0` requires
target/client-context investigation; it is **not permission to weaken the gate
or issue COMMIT/ROLLBACK**. No schema/tables were created. Both actual-attempt
permits are consumed, mode `0600`; custody remains `0700`. All private files,
including the unused partial permit, remain ignored and preserved. The
temporary helper was removed. No further connection, retry, repair, cleanup,
seed, grant or activation followed.

This checkpoint changes documentation only; the actual attempt and offline
custody reconciliation provide the execution evidence. No new runtime tests
or runtime/schema/query changes are claimed. The inherited virtual-environment
warning was benign.

### Worker-to-custody rejected capture handoff - offline completion

This completes the earlier partial correction rather than relaxing Q14.
Canonical bounded query results rejected by worker semantics carry a closed
query-only private completion status and their existing raw capture. The worker
already refuses further execution; the controller durably saves the result,
independently checks it and honors either gate's rejection. Malformed results
remain on the error-only path. Public fields, successful frames, ACKs, files,
query/data scope and all size/time budgets remain unchanged.

From the repository root, using the existing isolated environment:

```bash
uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'
git diff --check
```

**159 adapter tests passed in 17.481 s**, including 89 operator tests and four
new test methods. One new integration test runs the actual worker, controller
and custody writer together over real anonymous pipes with owner-only temporary
files, while mocking native/identity/filesystem-classification boundaries.
It proves rejected Q14 and post-DDL emptiness captures reach disk, final receipts
retain failure, and no next intent/SQL dispatch occurs. Other regressions cover
worker refusal of a follow-up execute, malformed-result nonforwarding, strict
status admission (including non-query rejection) and a worker rejection despite
controller acceptance. These are synthetic tests, not actual DDL operations.

Whitespace checks passed; the inherited virtual-environment warning was benign.
Independent Code Reviewer approved the full handoff, both stop gates, tests
and documentation without substantive findings; 47 affected tests passed
independently (a subset of the 159-test total).
No new live token, CLI identity, Graph or SQL request, driver load or retry was
made after the consumed attempt below. Original missing results remain missing;
the exact Q14 mismatch is still unknown. No schema creation, repair, seed,
grant or activation follows from this offline completion.

### Capture-enabled initialization - stopped at worker session admission

**2026-12-14; directly observed, merged source `1bc3884` (PR #71).**
All seven PR checks passed. The user explicitly authorized one fresh schema-only
attempt and a newly coordinated 60-minute window. Local protection/provenance/
registration/environment-only ABI checks passed in **0.010 s**; existing
Government CLI user/tenant/subscription context matched private configuration.
Fresh read/DDL permits bound the exact pinned artifacts and window
**`22:06:12Z`–`23:06:12Z`**. No Graph lookup, login, account switch or
installation occurred.

The single initialize-mode attempt ran from **`22:09:38Z` to `22:09:45Z`**:
exit `1`, `BLOCKED_BEFORE_DDL`, `code=eligibility-denied`,
`closure_confirmed=true`, `capture_complete=false`, zero confirmed DDL and no
in-flight DDL ordinal. Private custody contained **16 intents, six preliminary
captures, nine control completions and zero DDL intents**, ending at first Q14.
There was a durable final receipt. Both new permits are consumed, mode `0600`;
custody remains `0700`. All remain ignored and preserved.

The rejected Q14 capture is **still absent**. The previous correction moved
only controller validation; the worker's own admission rejected the result
before forwarding it. Prior controller-only regressions/review missed that
boundary. Local inspection expecting the capture stopped on its absence;
source tracing identified the incomplete fix without another connection.
The exact rejected values remain unknown; do not infer which setting differs
or present this as a permission failure or successful failure-capture retention.

No schema or tables were created, and no retry, new connection, transaction
repair, rollback, cleanup, guard bypass, seed, grant or activation followed.
The temporary preparation/inspection script was removed. Completing the
already-approved offline evidence-retention objective now covers the worker
handoff and both independent stop gates. A new live attempt still requires
fresh approval and permits; neither previous window authorizes reuse.
The inherited virtual-environment warning was benign.

### Rejected private capture custody - offline correction

**Historical partial correction:** these results cover controller ordering,
not the worker-to-custody path. The later attempt above demonstrated that worker
rejections still discarded captures; do not treat these tests as complete proof.

The separately approved correction persists an existing bounded canonical query
capture before unchanged semantic admission. A rejected capture remains private
and does not authorize the next operation; malformed envelopes/nonempty
diagnostic lists still fail before submission. The local parsing and semantic
work share the same one-second allowance around the existing custody ACK, with
no new file, protocol, size cap, query, permit or timing budget.

From the repository root, using the existing isolated environment:

```bash
uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'
git diff --check
```

**155 adapter tests passed in 16.838 s**, including five new regressions.
The 85-test operator subset passed in 14.571 s and is not additional.
Regressions cover rejected Q14 capture/ACK ordering with no DDL, rejected
post-DDL emptiness capture with preserved confirmed prefix, lost-ACK admission
blocking, malformed-envelope rejection and the shared validation-time budget.
Whitespace checks passed; the inherited virtual-environment warning was benign.
Independent Code Reviewer approved implementation, tests, contract and README
without substantive findings, and separately passed all 25 lifecycle tests
(a subset of the 155-test total).

Correction validation used mocked native/token/network boundaries and harmless
owned process tests only. It made no new live request or driver load. The lost
Q14 result below cannot be recovered retroactively; no new live attempt,
schema creation, guard relaxation, repair, seed, grant or activation is implied.

### Schema-only initialization - stopped at session admission before DDL

**2026-12-14; directly observed, merged source `4d8ad48` (PR #70).**
Both PR checks passed. The user explicitly approved one pinned schema-only
initialization, its fixed controls/verification and non-atomic failure policy,
and confirmed a coordinated 60-minute schema-change window. Local protection,
installed-manager provenance, Driver 18 registration and environment-only ABI
checks passed in **0.010 s**; existing Government CLI user/tenant/subscription
context matched. Fresh read/DDL permits bound exact artifacts/configuration and
the window **`21:54:08Z`–`22:54:08Z`**. No Graph lookup, login, account switch or
installation occurred.

The one initialize-mode attempt ran from **`21:54:16Z` to `21:54:23Z`**:

| Observed result | Value |
| --- | --- |
| Exit status / disposition / code | `1` / `BLOCKED_BEFORE_DDL` / `eligibility-denied` |
| Confirmed closure / complete capture | `true` / `false` |
| Confirmed DDL prefix / in-flight DDL ordinal | `0` / `null` |
| Durable operation intents / query captures / control completions | `16` / `6` / `9` |
| Last intended operation | First Q14 session-state check |
| DDL intents | `0` |
| Durable final receipt and both consumed-permit linkages | Present, reconciled |

Offline inspection revalidated the six persisted preliminary captures and nine
control completion records. **No DDL was dispatched and no schema/tables were
created by this attempt.** Q14 rejected session-state values, but the controller
then checked admission before saving the returned capture. The rejected Q14
values are therefore absent; neither the mismatching field nor its value is
known, and a different session cannot reconstruct it. This is not evidence that
database identity/permissions failed: the preliminary checks passed first.
Client closure is not proof of server cancellation or rollback.

Both permits are consumed, mode `0600`; custody remains mode `0700`. All remain
ignored and preserved with earlier attempts. No retry, new SQL connection,
transaction repair, rollback, cleanup, guard bypass, seed, grant or activation
followed. The temporary preparation/inspection script was removed. The user
subsequently approved an **offline-only** failed-capture-retention correction;
any new live attempt requires fresh approval and permits, not reuse of the
previous window. The inherited virtual-environment warning was benign.

### Preliminary Fabric metadata read - passed before DDL

**2026-12-14; directly observed, merged source `9584a19` (PR #69).**
All seven PR checks passed. With fresh explicit user approval, local protection,
installed-manager provenance, Driver 18 registration and environment-only ABI
checks passed in **0.012 s**. Existing Government CLI user/tenant/subscription
context matched private configuration. A fresh owner-only read permit used the
previously bound user ID and a 900-second window; no new Graph lookup, login,
account switch or installation occurred.

The single metadata-only attempt ran from `21:48:45Z` to `21:48:52Z` and
returned exit **`0`**, **`READ_CHECKS_PASSED`**, `code=null`,
`capture_complete=true`, `closure_confirmed=true`, zero confirmed DDL and no
in-flight DDL ordinal. The six fixed preliminary queries completed:

| Private capture | Observed preliminary result |
| --- | --- |
| Q1 | Exact configured database match; database `VIEW DEFINITION`, `CONTROL` and `SELECT`; positive `dbo` principal ID. |
| Q2 | No `ontology_i2` schema returned. |
| Q3 | Zero visible non-Microsoft objects, excluding engine-internal objects. |
| Q4 | Zero non-Microsoft database-level DDL triggers. |
| Q5 | Zero visible namespace objects. |
| Q12b | 51 separately recorded engine-internal rows; these are not user objects. |

Offline local reconciliation validated all six ordered intents/captures, exact
projections/types, the final receipt, pinned artifact/query/config/permit hashes
and consumed-permit linkage. No raw metadata, physical target, principals,
tokens or diagnostic context are shared here. The permit is mode `0600`,
custody is `0700`, and both remain ignored. The temporary preparation/inspection
script was removed; consumed permits and custody remain preserved.

These are visibility-filtered, non-atomic observations, **not general database
emptiness, atomic exclusion, hosted-user OBO, full schema compatibility or
write/activation qualification**. No schema or tables were created, no business
rows were queried and no seed, grant, retry or activation followed. The
standalone permit is consumed. Schema creation requires a separate explicit DDL
approval, fresh read/DDL permits and repeated pre-DDL admission under the existing
bounded non-atomic policy. The inherited virtual-environment warning was benign.

### Bounded connection-context notices - offline correction

The separately approved correction admits only known informational context
notices from a DBC-handle `SQLDriverConnectW` returning
`SQL_SUCCESS_WITH_INFO`. It requires a complete bounded chain before proceeding;
the exact SQLSTATE/native-code allowlist, eight-record cap, terminal probe and
shared existing byte bounds are specified in
[the reviewed contract](plan.md#narrow-exception-to-unexpected-diagnostic-rejection).
It does not accept arbitrary warnings, infer the target from notice text or
skip postconnection/metadata checks.

From the repository root, using the existing isolated environment:

```bash
uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'
git diff --check
```

**150 adapter tests passed in 16.737 s**, including nine new mocked regressions.
The 80-test operator subset also passed in 14.580 s and is not additional.
Cases cover complete chains, unexpected/malformed later records, terminal
overflow, shared text/envelope limits, exact call/handle/return scope, empty
diagnostics, cancellation and retained postconnection checks. Whitespace checks
passed. The independent Code Reviewer approved implementation, tests, contract
and README without substantive findings, and separately passed 27 diagnostic
and 18 native tests. Those subsets are not additional to the 150-test total.
The inherited virtual-environment warning was benign.

Correction validation used mocked native/token/network boundaries and harmless
owned process tests only. No live retry, identity request, driver load or SQL
followed the consumed attempt below. No schema artifacts, queries, permits,
operational budgets, public result fields or hosted application wiring changed.

### Diagnostic-enabled read - stopped on an informational connection notice

**2026-12-14; directly observed, merged source `ae3e1da` (PR #68).**
All seven PR checks passed. After separate user approval and merge verification,
the local process-protection, installed-manager provenance, Driver 18 registration
and environment-only ABI checks passed in **0.043 s**. Existing Government CLI
user/tenant/subscription context matched private configuration. A fresh owner-only
read permit used the previously bound user ID and a 900-second window; no new
Graph lookup, login, account switch or installation occurred.

Exactly one authorized read-mode attempt ran from `21:37:07Z` to `21:37:14Z`.
It returned exit `1`, `BLOCKED_BEFORE_DDL`, `code=diagnostic`,
`closure_confirmed=true`, `capture_complete=false`, zero confirmed DDL and no
in-flight DDL ordinal. Private custody contained a durable final receipt and
**zero metadata-query intents/completions**. Private inspection validated the
complete retained context and its consumed-permit linkage without sharing its
fields, raw messages, principals or physical target.

The captured diagnostic identifies an informational database/language-context
notice during connection negotiation; the tool's blanket warning rejection
stopped before Q1. This is not proof of target-database match, permissions or
read readiness; the complete diagnostic chain was not inspected by that
implementation. Confirmed client closure is not proof of server cancellation
or rollback. The first attempt's missing diagnostics remain unrecoverable.

The fresh permit is consumed. Its file is mode `0600`; custody is `0700`; both
remain ignored by Git. No retry, permit reset, guard bypass, metadata query,
business-row query, DDL, seed, grant or activation followed. The user separately
approved the offline-only bounded connection-notice correction described in
`docs/plan.md`; another live attempt still requires new explicit approval and a
fresh permit. No additional sudo or installation action is currently identified.

### Bounded private diagnostic context - offline checkpoint

Following merged PR #67 (`3c22cc7`), the operator tool retains an optional,
strictly validated six-field diagnostic context in its existing private final
receipt: task phase, triggering ODBC call, admitted attribute, SQLSTATE, native
code and triggering return code. Complete first-record validation precedes
retention; warnings still fail closed. Immutable task attribution and first-context
precedence preserve execution/cleanup distinctions. Raw diagnostic messages,
public results and CLI summaries remain unchanged and do not expose this context.

The Architect approved the contract and the independent Code Reviewer approved
implementation and tests without substantive findings. From the repository root,
using the existing isolated environment:

```bash
uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'
uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'
uv run --offline --project ontology --locked --no-sync python -B ontology/contracts/validate.py
git diff --check
```

**432 tests passed:** 141 adapter tests in 16.851 s and 291 contract tests in
141.340 s. The adapter total includes 18 new diagnostic regressions; the 71-test
operator subset is not additional. Catalog validation and whitespace checks
passed. The inherited virtual-environment warning was benign; uv used
`ontology/.venv`. The contract suite emitted two existing SQLite connection
`ResourceWarning`s without failures.

This checkpoint used mocked native/token/network boundaries and harmless owned
process tests. It made no new live token, Graph or SQL request, loaded no SQL
driver and changed no query, permit, pinned schema artifact or operational
budget. The previous live attempt below remains blocked and its receipt cannot
recover diagnostic codes retroactively. A future live attempt requires fresh
explicit approval and fresh, non-reused permits; existing consumed evidence
remains preserved.

### Fresh operator read attempt - blocked during connection setup

**2026-12-14; directly observed, merged source `32cde31`.** The operator performed
the previously approved host-admin correction. Read-only verification confirmed
all four installation paths at `755 root:root`. With renewed explicit approval,
the local process-protection, installed-manager provenance, Driver 18
registration and environment-only ABI-width checks passed in **0.019 s**.
Those checks requested no credentials, loaded no SQL driver and opened no
connection; the width probe used only the installed manager's environment API.

Initial private-preparation attempts failed before CLI spawn because the
session-only wrapper passed exactly ten seconds to a helper that requires ten
seconds remaining after entry. The reported `timeout` was therefore not evidence
of slow CLI startup. A separately approved, account-only timing diagnostic
completed in **1.251 s**, confirmed the Government user context and process-group
closure, and requested no token, Graph data or SQL.

An offline mocked-boundary check reproduced the wrapper defect and verified
its correction. No repository runtime code or production timeout changed.
With renewed approval, corrected preparation succeeded: private target
configuration and existing Government CLI context matched; a separately
approved Government Graph `me?$select=id` lookup bound the user ID privately.
Owner-only read-permit/custody inputs were created with a 900-second window.
No target identifiers, user ID or credentials are recorded here.

The **single approved SQL read-mode attempt**, from repository root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, was:

```bash
uv run --offline --project ontology --locked --no-sync python -B ontology/operator_initialize.py --allow-operator-initialization --mode read --config /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/preflight.local.json --read-permit /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/operator-read-20261214.permit.json --custody-directory /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/operator-custody
```

This records an executed command, **not permission or instructions to repeat
it**. `--offline` constrains uv resolution, not approved identity/SQL networking.

| Observed result | Value |
| --- | --- |
| Exit status / mode | `1` / `read` |
| Disposition / code | `BLOCKED_BEFORE_DDL` / `diagnostic` |
| Attempt started / final observed UTC | `2026-12-14T18:56:27Z` / `2026-12-14T18:56:33Z` |
| Confirmed closure / complete capture | `true` / `false` |
| Confirmed DDL prefix / in-flight DDL ordinal | `0` / `null` |
| Private custody metadata-query intents / completion records | `0` / `0` |
| Durable final receipt | Present |

Offline inspection of private custody established that **no fixed metadata
query was dispatched**: the attempt stopped during connection/setup before Q1.
It did not return `READ_CHECKS_PASSED`. Whether connection succeeded before the
diagnostic is not established; neither its SQLSTATE/native code nor raw message
was retained. The generic result does not identify a driver, token, server or
permission fault. Confirmed client closure is not proof of server rollback or
general cancellation/timeout behavior.

The read permit remains consumed. No automatic retry, consumption reset, guard
change, installation, business-row query, DDL, seed, grant or activation followed.
Private inputs and custody remain ignored and must not be shared. The inherited
`VIRTUAL_ENV` warning appeared; uv used `ontology/.venv`. Further live access
requires separately reviewed diagnostic scope and renewed explicit approval.
The earlier permission blocker below is resolved, not a request for more sudo
changes. No additional installation or host-admin action is currently identified.

### Post-merge local native gate - stopped before SQL

**Historical initial blocker; permissions subsequently corrected as recorded
above.** Do not repeat the remediation commands merely because this record is
retained.

**2026-12-14; directly observed operator evidence.** PR #65 merged as
`600cc40281c948989ccf185dd8351ad85cc16cae`, with all seven checks successful.
The user then explicitly approved local native checks and, only on success,
one metadata-only read against the previously approved target.

The bounded local check used the merged implementation's existing helpers,
under worker resource/protection limits and an outer 15-second timeout.
Installed manager provenance passed. Driver-registration validation stopped
with `snapshot-invalid`, before constructing the native ODBC wrapper or running
its environment-only ABI-width probe. No credentials were requested, private
target configuration read, permits/custody created, SQL connection opened or
query submitted.

Further local filesystem/registration diagnostics were separately approved.
They identified the four paths below as root:root, mode `0775`: group-writable
paths correctly rejected by the existing admission guard. The system registration
file passed its checked path/ownership/mode/link-count guards. This is a local
installation-policy blocker, not evidence that the driver's ABI is incompatible.

After explicit host-owner-coordination/hardening approval, one noninteractive
`sudo -n chmod g-w` command targeted only those four paths. It failed; subsequent
mode checks confirmed **all four remained `0775`**. No permission changed.
No native check or read was retried, no package was installed and no guard
was relaxed. The noninteractive command's underlying denial was not diagnosed.
The inherited `VIRTUAL_ENV` warning appeared; uv used `ontology/.venv`.

**Host-admin prerequisite, not permission to rerun SQL:**

1. **Purpose/prerequisites:** only an authorized host administrator, after
   coordinated maintenance approval for this shared host, may remove group-write
   from the exact observed installation paths. Working directory:
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
   In that administrator's own approved shell:
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   sudo chmod g-w -- /opt/microsoft /opt/microsoft/msodbcsql18 /opt/microsoft/msodbcsql18/lib64 /opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.7.so.1.1
   ```
   Expected: exit 0, normally no output; no recursion or file-content changes.
   On failure stop and report only the exit status and sanitized permission
   error. Never share administrator credentials.
2. **Purpose:** verify only the prerequisite, from the same explicit directory:
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   stat -c '%a %U:%G %n' -- /opt/microsoft /opt/microsoft/msodbcsql18 /opt/microsoft/msodbcsql18/lib64 /opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.7.so.1.1
   ```
   Expected: all four entries `755 root:root`. Report whether that expectation
   holds and the exit status; if not, stop rather than broadening permissions.
   These paths/version are observations for this host, not a discovery rule.
   Do not repeat the native check or invoke the SQL tool automatically:
   a fresh bounded native/read attempt requires renewed explicit approval.

The schema remains uninstalled. No DDL, seeding, grants, activation or hosted
OBO qualification was authorized or performed by this phase.

### Operator initialization tool offline checkpoint

**2026-12-14; supplied parent and independent Code Reviewer evidence, not
documentation-author runs.** Code Reviewer APPROVED the new implementation/tests
and `docs/plan.md` successor, per the handoff; this supersedes their earlier
pending implementation/review labels without altering Planner-owned text.
The standalone default-off tool now includes a **real ctypes/unixODBC connector**,
not just an injectable mock path. It remains separate from the local workspace,
I2 runtime, hosted API and hosted-user OBO.

| Supplied validation | Result |
| --- | --- |
| Full adapter suite | 123 tests passed in 16.357 s, **including** the 53 new operator tests. |
| Full contracts suite | 291 tests passed in 142.946 s. |
| Catalog validator | `Valid draft catalog: quartermaster-supply-chain 0.1.0` |
| Diff whitespace check | Passed. |
| Independent Code Reviewer focused rerun | The same 53 operator tests passed in 14.086 s; not 53 additional tests. |

Two existing SQLite `ResourceWarning`s and the inherited `VIRTUAL_ENV` ignored
warning remain reported; uv used the isolated ontology environment. No
dependencies were installed. **No authentication, network, ODBC/native connector
execution, DDL or cloud commands ran for this checkpoint; the database is
unchanged.** The earlier live metadata preflight below is separate historical
evidence, not a qualification of this connector.

For reproducible, numbered offline commands, prerequisites, expected outputs
and redacted failure reporting, see
[operator tool usage](../ontology/README.md#operator-schema-initialization-tool).
These tests establish mocked admission, fixed dispatch, supervision/custody and
capture behavior only. The ABI implementation uses Debian/Ubuntu unixODBC
2.3.12 metadata/provenance and fails closed outside little-endian glibc Linux
ARM64/x86_64 CPython 3.13 with Driver 18; installed native behavior and effective
live timing remain separately unqualified.

The 1,860-second supervised bound excludes untimed precredential setup/imports;
it is not total CLI wall time. Post-exec Azure CLI nondumpability is not
guaranteed. Local custody single-use records are neither signed approval nor
global authorization. Private fixed-target snapshots, physical names and raw
diagnostics must never be printed or shared.

No live invocation is suggested now. Any optional future standalone `read`
requires separate target-specific approval and its own read permit;
`initialize` instead requires a **fresh read permit plus a distinct bound DDL
permit**, with no autogeneration, reuse or implicit approval. This is operator
user-role access, not hosted OBO. Any existing namespace blocks. No arbitrary
SQL, retries, resume, seeds, grants or activation are provided. Client/process
termination does not prove server rollback. All 38 confirmed completions mean
`CREATED_UNVERIFIED`, never tool-conferred verification or operational readiness;
independent offline reconciliation and separate live/security/evidence approvals
remain necessary.

### Successful operator SQL metadata preflight

**2026-12-14; evidence recorded at 15:45:48Z.** The user confirmed PR #61 was
approved/merged and authorized the read-only rerun. GitHub confirmed merged
commit `b68a4b7`; the executed preflight source tree matched that merge with no
local execution-file edits. The existing ignored, owner-only configuration
selected the previously approved target and expected Government CLI context.
No target identifiers, principal details or tokens are retained here.

From repository root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, the single
approved invocation was:

```bash
uv run --offline --project ontology --locked --no-sync python -B ontology/sql_preflight.py --allow-operator-preflight --config ontology/.local/preflight.local.json
```

`--offline` governs uv dependency resolution; it does not disable the explicitly
approved Azure CLI token request or SQL connection made by this command.

| Returned observation | Result |
| --- | --- |
| Process exit / `success` / `code` | `0` / `true` / `null` |
| Completed probes | `connectivity`, `database-match`, `metadata-summary` |
| `connected` / `database_matches` | `true` / `true` |
| Visible non-Microsoft table / view / procedure counts | `0` / `0` / `0` |
| Database `VIEW DEFINITION` | `true` |

Normal success also requires resource cleanup to complete without error. The
inherited-root-`VIRTUAL_ENV` warning appeared again; uv used the isolated
ontology environment. No dependencies or drivers were installed, and no
sign-in, account switching, schema application, business-row reads, writes or
permission changes occurred.

This establishes operator connectivity, configured physical database-name
matching and these bounded metadata observations for this session. Counts
remain permission-filtered and non-atomic: even with `VIEW DEFINITION`, they
are not a universal proof of database emptiness. Workspace/display-name
association, hosted OBO, governed writes, transaction/history/recovery behavior,
schema readiness and production qualification remain unproven. No readiness
blocker or execution permit is automatically closed or expanded.

The read-only preflight is complete. Next is a separately reviewed
schema-initialization scope and explicit approval before any SQL writes; no
schema has been installed by this checkpoint. The failed attempt and offline
compatibility correction below remain historical evidence.

### Operator preflight live attempt and result-set compatibility correction

**2026-12-14, after PR #60 merged (`13459ec`).** The user authorized the
read-only preflight and explicitly approved creating private configuration from
the previously supplied connection information and current Government CLI
tenant/subscription. Existing Python ODBC and system Driver 18 were available;
no dependency installation, sign-in or account switching was needed. The
generated configuration is an ignored, owner-only file under `ontology/.local/`;
no target identifiers or identity details are retained here.

The preflight opened a SQL connection but returned `result-invalid` with no
completed probes. It stopped without retrying. The user then separately
authorized one connectivity-result-shape diagnostic: the same constant SELECT,
not the full preflight or a metadata inventory. That diagnostic observed the
expected single-column alias, one row, integer `1`, and a next-result marker
that was neither `None` nor `True`; cursor and connection closure succeeded.
No database-match or metadata-summary probe completed. No schema, business
data, permissions or SQL state were changed.

The installed pyodbc 5.5.0
[implementation](https://github.com/mkleehammer/pyodbc/blob/5.5.0/src/cursor.cpp)
returns the `False` singleton for `SQL_NO_DATA` in `Cursor_nextset`, despite its
local docstring describing `True | None`. The preflight had incorrectly
required `None`. The correction accepts **only `None` or `False`** as
end-of-results sentinels. An additional result set (`True`) and malformed
false-like values (`0`, `""`, `[]`) still fail closed.

A new mocked regression failed on the original code with `terminator=False`
and passed after the correction. From repository root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, using the
existing isolated environment:

| Offline validation | Actual result |
| --- | --- |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'` | 70 tests passed. |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_preflight.py'` | 4 tests passed. |
| `git diff --check` | Passed. |

**At this historical checkpoint, the corrected full preflight had not been run
live.** The later approved successful rerun is recorded above. Connectivity alone does not
establish target-name verification, inventory/emptiness, hosted OBO, schema
readiness or SQL qualification. The original implementation checkpoint below
is historical offline evidence, not a record of this subsequent live attempt.

### Operator SQL metadata preflight checkpoint

**Checkpoint date: 2026-12-14; final candidate recorded at 14:46:32Z.**
Baseline: merged PR #59, `16632e2`; branch
`feat/ontology-operator-preflight`. Backend authored the two production modules;
Unit Tester independently authored the two test files. Code Reviewer approved
production, tests, dependency changes and usage documentation after fixes for
identity cancellation classification and incompatible Azure CLI token options.
No live authentication, SQL connection/query, driver installation, schema
application or permission changes occurred.

The standalone CLI is default-off and separate from I2, the delegated adapter,
the local workspace and the hosted application. Its optional `sql-preflight`
extra supplies Python ODBC only; a separately approved operator run also needs
an existing Government CLI user session and system ODBC Driver 18. See the
[private configuration and approval-gated procedure](../ontology/README.md#operator-sql-metadata-preflight).
This is a live-capable implementation with **offline-only acceptance**.

Commands ran from
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, using the
existing isolated ontology environment, Python 3.13.11 and uv 0.10.3. No
dependency installation was needed. Final results:

| Validation | Actual result |
| --- | --- |
| `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'` | 282 tests passed before the token-command fix; the 4 affected preflight CLI/default-off tests were rerun successfully on final bytes. |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'` | 69 tests passed after the final token-command fix, including 31 new preflight adapter tests. |
| `uv run --project ontology --locked --no-sync python -B ontology/contracts/validate.py` | Valid synthetic draft catalog. |
| `uv lock --project ontology --check --offline` | Passed; 66 packages resolved. |
| `git diff --check` | Passed. |

Code Reviewer also independently reran the focused suites: **4 + 31 passed**.
The full contracts run reported two SQLite `ResourceWarning`s, as in the
previous preparation checkpoint; no new preflight test opens SQLite. uv warned
that the inherited root `VIRTUAL_ENV` differs from `ontology/.venv` and correctly
used the isolated project environment.

Final production/test candidate SHA-256 values:

| File under `ontology/` | SHA-256 |
| --- | --- |
| `sql_preflight.py` | `01edb2c3fea4552f27d51258cf850494f261e09a1e78e70cc8c67c9a0dd957fe` |
| `adapters/operator_sql_preflight.py` | `4d8e2479ee23e96d02bfa513b4773c8f52e5eb93c5af52213c3acf384aeda812` |
| `contracts/test_sql_preflight.py` | `498d69ff099539bbd9c9ae0ed74537c1ea4121fb2aa688e3692fec425d93112c` |
| `adapters/test_operator_sql_preflight.py` | `7dce6d6f3ae39fc0bc2f6b04673a6a84c190d41621e9b4833232b398ea669d32` |

Mocks cover private configuration bounds, exact Government context, token
packing/TLS/timeouts, fixed parameterized SELECTs, strict bounded result shapes,
redaction, cancellation and independent resource cleanup. They do not prove
real CLI/ODBC/network compatibility. Actual execution still requires separate
target/access/read approval. Permission-filtered zero counts do not prove
database emptiness; these probes do not qualify hosted OBO, writes, transaction
atomicity, history, isolation or recovery. Existing integration readiness gates
remain open. Unrelated untracked agent definitions and the ontology UI design
document were preserved unread and unchanged.

### Inert SQL integration preparation checkpoint

**Checkpoint date: 2026-12-14.** The successor plan and API contract §16 are
independently APPROVED; code/tests and H6 scope are independently Code Reviewer
APPROVED; final CodeReviewer evidence re-review is APPROVED after explicit
Delivery lead consolidation acceptance, closing the procedure-reporting gap.
Earlier pending labels in the read-only
plan/contract are superseded by those dispositions. These new docs still require
independent Architect review. See [usage and safe failures](../ontology/README.md#inert-sql-integration-preparation).
This is default-off request preparation/admission/mock evidence binding for
eight existing TX03/04/05/10 cases, not a SQL runner, completed SQL integration
or physical qualification. Prior harness evidence below remains historical.

#### Final independent execution (supplied record; not documentation-author runs)

Executor window: **2026-12-14T12:55:42Z–2026-12-14T13:03:22Z**.
Environment: **Python 3.13.11, uv 0.10.3**, existing isolated dependencies.
Working directory: `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Supplied branch: `feat/ontology-sql-integration-tooling`; HEAD `d3bc276`.
HEAD alone does not identify candidate bytes.

| Exact root command | Final result |
| --- | --- |
| `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_integration_tooling.py'` | PASS — 37 tests, OK, 8.875s, exit 0 |
| `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'` | PASS — 278 tests, OK, 141.220s, exit 0 |
| `uv run --project ontology --locked --no-sync python -B ontology/contracts/validate.py` | PASS — valid draft catalog `quartermaster-supply-chain` 0.1.0, exit 0 |
| `git diff --check` | PASS — exit 0 **before this documentation patch**; not a check of untracked bytes |

**Accepted procedure deviation / coverage:** the plan lists separate
`test_sql_*.py` and `test_operational_*.py` discovery commands. The executor
deliberately did **not** run those commands separately, consolidating their
coverage into the single full 278-test run above. Delivery lead independently
ACCEPTED this consolidation: the same `ontology/contracts` discovery root and
`test_*.py` pattern include both subsets, and governing instructions avoid
redundant suite repeats. This is accepted coverage consolidation, not evidence
of separate subset executions. Final CodeReviewer evidence re-review is
APPROVED after that explicit acceptance; the reporting gap is closed. No extra
tests or plan/code changes accompany this reporting correction.

Before/after SHA-256 values were identical:

| Path | SHA-256 |
| --- | --- |
| `docs/plan.md` | `a3363e6040610d13c3d44aa714a34bcf1856a0c3f8fbe9d595e872efcef745be` |
| `docs/api-contract.md` | `2b68c9e59909d737bde1387f08d020f80ee2d1d822a40b617668fb032c085a44` |
| `ontology/sql_integration_tooling.py` | `926501235ea873b549075edf649ec0793f0ee23145aa2c993e14e7dbf069a094` |
| `ontology/contracts/test_sql_integration_tooling.py` | `3bc256785372b8f9875c1a026e78b8c17a8e733867f454b3b5dccd29582174ed` |

Diagnostics: uv warned that it ignores the root `VIRTUAL_ENV`; asyncio slow-task
diagnostics and two unclosed SQLite `ResourceWarning`s surfaced at `copy.py:221`.
Warning origins are unproven; no diagnostic reruns were performed.
Prior failed candidates are **not final evidence**. Counts are not additive
across focused/full or historical runs. No extra final subset result is inferred.

PASS establishes local assertions only. Mock permits/hashes are not authenticated
authority or attestation; evidence provenance and dispositions remain
executor-reported. Execution/activation stay false with all seven blockers and
Q/S/R/H open. Physical SQL/identity/network/DDL/storage/activation qualification
is **NOT RUN**; API/UI/launcher/hosted and customer concurrency are outside this
slice. This author ran no tests, installs, git commands, live operations or
self-review. The publisher must stage/check the intended bytes separately.

### Mock-only SQL validation harness checkpoint

**Checkpoint date: 2026-12-14.** This is bounded internal C/D mock evidence for
[`ontology/sql_validation_harness.py`](../ontology/sql_validation_harness.py),
not hosted execution or whole-row S6 qualification. See
[explicit-injection usage and troubleshooting](../ontology/README.md#mock-only-sql-validation-harness)
and [contract §15](api-contract.md#15-mock-only-sql-validation-harness-internal-library-contract).
The current handoff records Architect approval of the plan, separate Planner +
Backend approval of §15, and independent Code Reviewer approval of code/tests
and H6 scope. Those dispositions do not approve these newly authored docs.
I5 PR #57 is merged; recovery verified baseline HEAD
`15f497d29e95dea585a45af07efae54cc2b8c869`, per the supplied recovery record.
That HEAD alone does not identify the harness candidate bytes below.

#### Evidence matrix: exactly 24 serial cases

All case IDs below are independently exercised by
`SqlValidationHarnessTests.test_all_24_schedules_actual_repository_calls_rows_faults_and_safe_codes`
in [`test_sql_validation_harness.py`](../ontology/contracts/test_sql_validation_harness.py).
That is one unittest method with 24 case subtests, not 24 additional tests.
The independent oracle reads actual modeled rows and hashes cells without using
the runner's summary/hash helpers. It checks real repository calls, detached
pre/boundary/post images, reached/fired fault witnesses, counters and cleanup.
The separate `test_control_counts_heads_old_bytes_audit_receipt_and_checkpoint_oracles`
checks control counts, old bytes, audit and receipts.

B/C mean baseline/correction append; I10/I25 mean explicit checkpoint inspection
at `2026-12-01T12:00:00Z`; L means exact original baseline receipt lookup.
Setup is observed separately. PASS below means the independent mock assertions
passed in the final full-suite execution, not that an injected failure succeeded
or that physical SQL was qualified.

| Matrix | Exact case ID | Bounded modeled evidence | Status |
| --- | --- | --- | --- |
| TX03 | `tx03-baseline-control` | B; I10 quantity 2, checkpoint 10 | PASS |
| TX03 | `tx03-correction-control` | B; C; I10/I25 quantities 2/3, checkpoint 25, retained old bytes | PASS |
| TX03 | `tx03-baseline-audit` | B ChangeSet insert failure: `audit-unavailable` | PASS |
| TX03 | `tx03-correction-audit` | Setup B; C ChangeSet failure preserves baseline | PASS |
| TX03 | `tx03-baseline-projection` | B RecordSegment insert failure: `storage-unavailable` | PASS |
| TX03 | `tx03-correction-projection` | Setup B; C RecordSegment failure preserves baseline | PASS |
| TX03 | `tx03-baseline-receipt` | B MutationReceipt insert failure: `storage-unavailable` | PASS |
| TX03 | `tx03-correction-receipt` | Setup B; C receipt failure preserves baseline | PASS |
| TX03 | `tx03-baseline-closure` | Remove actual staged DatasetMember before readback: `integrity-mismatch` | PASS |
| TX03 | `tx03-correction-closure` | Setup B; remove C's staged member, not B's; baseline retained | PASS |
| TX04 | `tx04-append-old-generation` | Setup B; stale C rejected at first locked StoreState read | PASS |
| TX04 | `tx04-inspect-old-generation` | Setup B; stale I10 rejected before admission/selection | PASS |
| TX04 | `tx04-receipt-old-generation` | Setup B with receipt; stale L rejected before receipt interpretation | PASS |
| TX05 | `tx05-unknown-not-published` | B commit returns None without publication; outcome stays unknown | PASS |
| TX05 | `tx05-unknown-published` | B publishes then returns None; separate L present, inspection only | PASS |
| TX05 | `tx05-acknowledgement-lost` | B publishes; acknowledgement False cannot undo committed rows | PASS |
| TX05 | `tx05-missing-then-unavailable` | Nonpublishing unknown B; separate L missing then L `storage-unavailable`; neither proves rollback | PASS |
| TX10 | `tx10-append-first-fence` | First fence refusal: `authority-unavailable`, no target commit | PASS |
| TX10 | `tx10-append-precommit-fence` | Precommit refusal: `authority-unavailable`, staged work discarded | PASS |
| TX10 | `tx10-append-postcommit-fence` | Postcommit refusal: `commit-outcome-unknown`, publication retained | PASS |
| TX10 | `tx10-inspect-first-fence` | Setup B; first I10 fence refusal, no payload | PASS |
| TX10 | `tx10-inspect-final-fence` | Setup B; final I10 fence refusal, no payload | PASS |
| TX10 | `tx10-receipt-first-fence` | Setup B; first L fence refusal, no receipt released | PASS |
| TX10 | `tx10-receipt-final-fence` | Setup B; final L fence refusal, no receipt released | PASS |

The eight TX03 failures leave actual committed counts/heads/audit/receipt/clock/
hashes unchanged, discard staging and close sessions without a target commit.
TX04 returns `store-generation-conflict` before authority, allocation or writes.
TX05 and postcommit TX10 preserve `commit-outcome-unknown` regardless of observed
publication; cleanup rollback calls cannot establish nonpersistence. Only the
two declared post-unknown L sequences use explicitly supplied synthetic receipt
authority; there is no automatic retry, receipt lookup, reconciliation or unfencing.

Within the same registry, adversarial tests also cover observation/capacity/
cleanup/control failures and both terminal cancellation boundaries; these do
not add cases or matrix IDs. The two focused final regressions are
`test_cancel_after_final_postcommit_admission_raises_unknown_and_retains_commit`
and
`test_invalid_control_after_final_postcommit_admission_raises_unknown_and_retains_commit`.
They verify raised `commit-outcome-unknown`, actual publication, delegate
disposition, cleanup and suppression of later steps. The full suite also
includes
`test_cancel_after_post_capture_withholds_result_but_retains_returned_outcome`:
after actual repository success, cancellation preserves returned/null operation
code, withholds the result and marks evidence unavailable, without undoing rows.

#### Final actual independent execution (supplied record)

The final independent execution ran **2026-12-14T12:01:23Z–2026-12-14T12:03:46Z**
with **Python 3.13.11 and uv 0.10.3**, from repository root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, using the
existing isolated environment without sync. These are executor results supplied
in the handoff, not documentation-author runs or new verification.

| Exact command | Final result |
| --- | --- |
| `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p test_sql_validation_harness.py -k after_final_postcommit_admission` | PASS — 2 tests, OK, 2.921s |
| `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'` | PASS — 241 tests, OK, 131.849s |
| `uv run --project ontology --locked --no-sync python -B ontology/contracts/validate.py` | PASS — valid draft catalog `quartermaster-supply-chain` 0.1.0 |
| `git diff --check` | PASS — exit 0 during that execution, before this documentation edit |

Before/after SHA-256 values were identical in that execution:

| Path | SHA-256 |
| --- | --- |
| `ontology/sql_validation_harness.py` | `64dce102298338f17b7ece2184e87e8640059779de95c4bfc34b6bddef9a8a24` |
| `ontology/contracts/test_sql_validation_harness.py` | `2eb864c6969f70975ed00708aee6be3354f274ac3c0313a7095bcb3837345f00` |
| `docs/plan.md` | `1bc3a29ec8e4f9056007063e7572010e0d4330ac2c46daca5f4eeb06a606626a` |
| `docs/api-contract.md` | `e77a6722464f700748d375a41a662962cbe092c7bece4abbecf6cd5db7c364a5` |

Two unclosed SQLite `ResourceWarning`s were emitted at
`operational_records.py:92`. Their origin is unproven; no failure was reported.
They are not live SQL qualification or proof that this slice introduced them.
Earlier **41/239/240** passes are historical, **not final evidence** and not
additive to 241. No separate final focused-file or SQL-subset count is inferred.

Status vocabulary: PASS/FAIL describe an executed assertion/check; BLOCKED
means a required dependency prevents execution; NOT RUN means no execution
evidence; N/A means outside this bounded slice. No final command above failed
or was blocked. Physical SQL atomicity/locks/isolation, network and Government
identity/OBO, durable recovery and live **Q/S/R/H are NOT RUN** here, not PASS.
TX06, HTTP routes and browser qualification are N/A to this Python-only scope.
Independent technical review of these docs remains pending; publication is not
automatic. No tests, self-review, commits or pushes accompany this docs edit.

### Latest complete hosted run

The linked CI baseline passed **269 tests: 206 Python tests and 63 Playwright
cases**. Bicep compilation, the browser build, whitespace checking and
GitGuardian are additional checks, not included in that total.

| Suite | Passed | Main coverage | Source |
|---|---:|---|---|
| Fabric notebook/data contracts | 29 | Synthetic relationships, lineage, dates/versions, additive transforms, write guards, allocations and material calculations | [`fabric/notebooks`](../fabric/notebooks) |
| SQL tools | 30 | Parameterized scoped reads, evidence validation, date/count semantics, bounds, cursor cleanup, unknown/missing data | [`foundry/tools`](../foundry/tools) |
| Agent and assisted planner | 31 | Trusted policy, bounded tool dispatch, evidence/answer parity, clarification, no invented dates/scores, temporary conversation cleanup | [`foundry/agents`](../foundry/agents) |
| Hosted API, delegation and clients | 116 | Authentication, admitted-catalog routing, source clarification, no alternate-source fallback, mandatory OBO, credential failures, SQL denial, query contracts, local/native clients and runtime-only builds | [`foundry/service`](../foundry/service) |
| Application browser | 57 | Sign-in fixtures, real MSAL initialization under CSP, rendering, errors, schema, counts/filter/grouping, automatic routing without a selector and local-client flow | [`ui.spec.js`](../foundry/service/web/tests/ui.spec.js), [`local.spec.js`](../foundry/service/web/tests/local.spec.js) |
| Static showcase | 6 | Project-prefix links/assets, desktop/mobile navigation/layout, walkthrough playback and fixture disclosure | [`site.spec.js`](../foundry/service/web/showcase/site.spec.js) |

**Do not add historical run counts to 269.** Most earlier runs exercised subsets
or earlier versions of these same tests. Fixture concurrency tests exist, but
they do not establish live concurrent-user acceptance.

### Detailed coverage and safeguards

| Area | Automated checks performed |
|---|---|
| Data integrity | Duplicate/orphan IDs, non-synthetic or mixed snapshots/versions, invalid dates/statuses/quantities, unsupported multi-level BOMs and row bounds fail validation |
| Safe notebook writes | Explicit confirmation and existing-output guards precede writes; additive outputs do not overwrite existing dependency tables; global allocation consistency is checked |
| Dependency exposure | Program/supplier parameters remain bound; no PO fanout, duplicate evidence or unauthorized rows; hypothetical supplier delay is not translated into program slip |
| Obsolescence | Inclusive calendar-month horizon, month-end/leap-year handling, unknown/past EOL dates, missing snapshot and no-match distinctions |
| Supplier indicators/overview | Parts and POs are deduplicated correctly; missing denominators are not zero-risk claims; quantities with incompatible meaning are not summed; no invented score |
| Material readiness | Reserved stock/allocated PO timing, need-by/buffer boundaries, existing lateness, underallocation/unknown completion, missing planning, tampered allocations and narrowed program scope |
| Model/tool contract | Only recognized tools and approved arguments; model-provided identity/scope cannot grant access; final facts must match evidence; failures do not produce fabricated answers |
| Assisted questions | Broad overview, visible default snapshot, explicit authorized narrowing, bounded clarification context, new-question resets, unsupported guidance and no SQL for missing parameters |
| API authentication | Missing/malformed, expired/not-yet-valid, wrong audience/tenant/issuer/client/scope, invalid signature and app-only tokens rejected in fixtures; spoofed identity headers do not authorize callers |
| API authorization | Unassigned user and unauthorized explicit program rejected; browser/model scope overrides rejected; Explore admission does not relax supply-chain policies |
| Delegated SQL | Validated caller reaches OBO; fixed Government scope and request-local caches/connections; missing config/caller, vault failure, OBO failure or SQL denial cannot use service-identity SQL |
| Credential handling | Pinned Government vault/version only; matching unexpired certificate/key; no local/CLI/client-secret credential fallback for hosted retrieval; errors redact private material |
| Runtime startup | Explicit delegation disablement or missing required config fails closed; the retired SQL diagnostic cannot open a userless startup connection |
| SQL exploration | Rejects unsupported statements/constructs, unconfigured objects, cross-database references, joins, UNION, subqueries, wildcards, hints and caller-selected query limits in parser fixtures |
| Query planning/results | Authorized metadata only; program and text values parameterized; inaccessible columns/plans never execute data queries; row/byte bounds and exact large counts enforced |
| Counts/filter/grouping | Row versus distinct non-null counts; one text grouping and optional equality filter; null/empty groups, zero/large counts, quotes/injection-like values and literal wildcard text |
| Failure recovery | Sanitized errors/correlation IDs, no unsafe automatic retry or fallback; resources close and later valid requests regain capacity after injected failures |
| Browser data safety | Text-only rendering, no injected HTML execution, malformed/denied responses clear old evidence; application token-storage and local-token boundaries checked |
| Automatic question routing | Admitted-only catalog and validated structured route, no model tools/tokens/evidence, source ambiguity without SQL, original user literals, combined exploration length bound, unchanged legacy contracts and no alternate-source fallback after denial |
| Shared question input | One actual textarea/no picker; validated workflow-specific renderers and source scope, bounded clarification, cross-source clearing, draft/session reset, duplicate-request lock and mobile fit |
| Build/deployment contracts | Runtime-only upload excludes operator files, keys and tests; symlink/wrong-target safeguards; compatible Bicep and private-configuration boundaries |

Unsupported SQL/write rejection is a **parser/fixture result** here. No malicious
write statement was sent to the live Fabric environment to establish it.
Real MSAL JavaScript initialization is not a successful live Entra sign-in.

### Historical automated checkpoints

These are retained to explain how coverage grew, not additional unique totals.
See the linked operational records for exact releases and subset commands.

| Checkpoint | Recorded automated result |
|---|---|
| December 9 customer-MVP baseline | 146 tests: 29 notebook, 24 tool, 19 agent, 45 service and 29 browser |
| Diagnostic-image change | 48 service tests; diagnostic behavior is now retired, not a recommended customer startup mode |
| Local delegated SQL proof | 66 service tests at that stage |
| Hosted delegated probe | 74 service, 30 SQL-tool and 35 browser tests, plus dependency/Bicep/whitespace checks |
| Initial Explore permission validation | 10 exploration backend tests and 11 selected browser regressions |
| Bounded counts | 13 exploration backend tests and 21 selected browser regressions |
| Text equality filtering | 15 exploration backend tests and 22 selected browser regressions |
| Grouped counts | 19 exploration backend tests and 23 selected browser regressions |
| Authentication/dependency failures | 49 combined hosted/exploration tests plus five selected existing credential/delegation/resource-cleanup cases |
| Mandatory-OBO correction | 103 service and 53 browser tests, plus build/Bicep/whitespace |
| Shared-input selector release | 55 browser and six showcase tests; complete baseline was [254 tests at `e69c415`](https://github.com/Coding-Forge/quartermaster/actions/runs/48908793169) |
| Automatic routing release | 116 service, 57 browser and six showcase tests; complete merged baseline is the 269-test run above |

## 3. Live functional and permission checks

### Data and supply-chain behavior

| ID | Check performed | Recorded result and evidence boundary |
|---|---|---|
| DATA-01 | Synthetic Bronze, Silver and Gold loading/readback | Existing Lakehouse dependency, lifecycle, supplier-risk, planning and material tables loaded and SQL-verified; [notebook guide](../fabric/notebooks/README.md) records output counts and verification queries |
| DATA-02 | Dependency semantics | `DEMO-SUP-001` exposed Programs 001 and 002 in shared Gold evidence, not Program 003; application Program 001 scope excluded unauthorized Program 002 evidence |
| SC-01 | Supplier delay/material | Original and validation historical hosted/browser checks returned authorized Program 001 evidence: 20 EA reserved stock plus 60 EA allocated PO supply, baseline `2026-12-31`, delayed `2027-03-01`, 45 days after need-by and 30 days beyond the 15-day buffer; not a delivery-slip forecast |
| SC-02 | Sole-source EOL | Historical hosted/original and assisted validation examples passed; Program 001's 18-month window returned Part 001, EOL `2027-06-01` |
| SC-03 | Supplier indicators | Historical hosted/original and assisted validation examples passed; expected Program 001 shares were 1/1 sole-source, 0/1 current EOL and 0/1 overdue open POs, not a composite score |
| SC-04 | Unknown supplier and explicit scope expansion | Original-pilot hosted checks passed; these are not automatically validation-site or post-OBO live checks |
| SC-05 | Broad overview and clarification | Operator confirmed validation broad questions without an explicit date, missing supplier/delay follow-ups and the three original examples |
| SC-06 | Overview after Explore restoration | Authenticated validation overview returned four suppliers, four distinct parts, four program/part relationships across one program, two sole-source parts, zero parts with recorded EOL status and three contextual open POs; dependency-only limitations retained |
| OBO-01 | Initial local delegated SQL proof | Selected user identity and synthetic rows read through Government delegation; a second account's item/SQL access failures and restricted-view access were separately diagnosed; historical proof, not a current browser test |
| OBO-02 | All-path migration preflight | Approved operator's delegated **CLI SQL token** exercised every supply-chain tool and material enrichment with existing grants; proves user SQL access, not browser-to-API OBO |
| OBO-03 | Mandatory-OBO original-site acceptance | After the correction, operator reported a fresh correct supply-chain answer with delayed material date **March 1, 2027**; paired with verified mandatory-OBO image/config, not an independent SQL identity trace |

SC-01 through SC-06 describe their recorded checkpoints. They are **not a claim
that every scenario was rerun on the latest identity and UI release**. OBO-03
is the explicitly recorded post-migration signed-in checkpoint.

### Explore, direct SQL and browser permission behavior

Regular and restricted non-admin accounts used different view-only grants.
The warehouse owner administered permissions but was not the restricted test
identity. The restricted account did not need workspace Viewer, ReadData,
ReadAll or base-table SELECT to run the accepted checks.

| ID | Check performed | Recorded result |
|---|---|---|
| EXP-01 | Direct restricted SQL identity | SSMS reported the restricted login/database user and test Warehouse |
| EXP-02 | Direct SQL positive/negative access | Restricted view returned Program 001/date; operator reported broader-view and base-table queries denied; Programs 002 and 003 returned no rows through that view |
| EXP-03 | Regular browser lookup | Program 001 returned `DEMO-PART-001` / `DEMO-SUP-001` from the regular view |
| EXP-04 | Restricted browser lookup | Program 001 returned `2026-12-01` from the restricted view; Programs 002 and 003 returned no matching rows or stale Program 001 date |
| EXP-05 | Restricted supplier/part request | Unsupported guidance, no supplier/part values; observed date table cleared |
| EXP-06 | Same-session SELECT revoke/restore | Revocation stopped the restricted date lookup; restoring SELECT restored it without signing out |
| EXP-07 | Two-profile comparison | Regular mapping succeeded, restricted mapping did not; restricted date lookup still succeeded afterward; this was not proven overlapping server execution |
| EXP-08 | Unsupported multi-program comparison | Program 001 versus Program 002 comparison returned guidance, no comparison data and no stale table |
| EXP-09 | Application Clear session | Signed out displayed, Explore/results removed and Ask disabled; not Entra SSO sign-out or token revocation |
| EXP-10 | Available-data control | Regular account saw ProgramId/AsOfDate/SupplierId/PartId in its view; restricted account saw ProgramId/AsOfDate/IsSynthetic in its narrower view |
| EXP-11 | Counts | Regular distinct supplier count `1`; restricted row count `1`; restricted supplier-count request unsupported with no table |
| EXP-12 | Text equality filtering | Regular supplier-filtered part matched; a nonmatching SupplierId row count returned `0` with its filter disclosed; restricted SupplierId-filtered date request unsupported |
| EXP-13 | Grouped counts | Regular distinct parts per supplier returned `DEMO-SUP-001`, count `1`; a nonmatching PartId filter returned no groups, not an invented zero-count group; restricted grouping returned unsupported guidance/no supplier table |
| EXP-14 | Original-site Explore promotion | Original-site regular grouped count, restricted date and restricted supplier/part refusal/table-clearing checkpoints passed from operator screenshots |

An unsupported natural-language request is not itself proof of a direct SQL
permission denial. EXP-02 provides the separate direct-SQL evidence. No
permission-propagation duration/SLA was measured during EXP-06. Permission-aware
results are scoped to these configured views and operations, not general
row/column-security-policy certification.

## 4. Live deployment, recovery and UI checks

| ID | Check performed | Recorded result and limitation |
|---|---|---|
| DEP-01 | Isolated reference deployment | Separate validation app/plan/registry provisioned in the existing Government tenant; reused synthetic backends, not a fresh customer installation |
| DEP-02 | Network and platform readback | Approved public website returned home/health 200 and unauthenticated API 401; unapproved browser-network SCM returned 403; independent SCM allow/default-deny, TLS and disabled basic publishing verified |
| DEP-03 | Historical backend access repair | SQL identity/grants read back; missing basic Lakehouse Read was resolved and the then-managed-identity connection succeeded; historical diagnostic, superseded by mandatory user OBO |
| DEP-04 | Promotion preflight/preparation | Account/resource baselines, image/rollback availability, roles, delegated consent, credential pin and vault network path checked; temporary secret-upload authority removed and verified absent |
| DEP-05 | Immutable builds/imports | Runtime-only Government ACR builds, digest pinning, original-registry imports with matching digests and release asset hashes verified |
| DEP-06 | Controlled rollout boundaries | Stop/update/start and readback preserved intended policies, identities, image-pull settings, container model/port/startup, ingress and unrelated settings |
| DEP-07 | Selector-release HTTP authentication | Original and validation each rejected missing and malformed bearer tokens on `/ask` and all three Explore routes: eight HTTP 401 results per site |
| DEP-08 | Browser response protections | HTML/config/callback assets and no-store/CSP protections checked; callback bridge's required header behavior preserved |
| REC-01 | Material feature disable/restore | Validation configuration and startup/health recovered after disable/restore; **authenticated material-disabled behavior was not established** |
| REC-02 | Explore feature disable/restore | Disabled routes returned 404 and UI hid Explore; restoration recovered routes/config/health and authenticated restricted date retrieval; authenticated overview also passed afterward |
| REC-03 | Previous-image validation rehearsal | Rollback to accepted text-filtering image returned filtered row count `0`; restoring grouped-count image returned supplier/count `1`; exact assets/auth/config verified in both phases |
| REC-04 | Mandatory-OBO validation recovery | Previous image restored twice for verification-baseline/timeout issues before final pass; recovery preserved OBO; not a deliberately injected dependency outage |
| REC-05 | Original-app rollback | Baselines retained; original-app previous-image rollback was **not exercised** |
| UI-01 | Shared-input release readback | Both sites' expected HTML and every browser asset hash matched the tested build; exact settings and mandatory OBO preserved; no permission/identity/network changes |
| UI-02 | Actual deployed layout/modes | One textarea and expected mode-specific controls verified at desktop/mobile widths on both sites; switching modes issued no data queries; **only the sign-in adapter was stubbed** |
| ROUTE-01 | Direct configured-model smoke | Approved operator credential selected `supply_chain` for "What can you tell me about our supplies?" using the admitted catalog; no SQL or data rows; not application-MI, API or OBO acceptance |
| DEP-09 | Automatic-routing rollout | Validation first, identical imported digest on original; exact routing config/HTML/assets, ten negative-authentication checks per site and unchanged OBO, app settings, identity, container/pull and ingress checks passed; no recovery needed |
| UI-03 | Selector-free deployed layout | Both sites render one textarea, no mode selector and automatic-routing controls at desktop/mobile widths; example/new-question actions issue no retrieval requests; **only the sign-in adapter was stubbed**; no fresh signed-in data answer claimed |

The original dedicated probe remains absent; validation's existing approved
probe remains authentication-gated. Do not assume both deployments have
identical optional probe registration.

REC-03 rehearsed older validation feature releases. It does not authorize
restoring their old identity settings now. Every future rollback must retain
mandatory user OBO, the approved credential and a compatible image.

### HTTP checks used in the recorded rollouts

Send valid-shaped synthetic bodies to distinguish authentication rejection from
input validation. Run each row once without Authorization and once with
`Authorization: Bearer invalid`; expect **401 with no schema/data** in both cases.
The selector release checked four routes/eight responses. The routing release
also checks `/questions`, for **five routes/ten responses per site**.

| Method and path | Example body |
|---|---|
| `POST /ask` | `{"question":"Show supplier exposure for Program 001"}` |
| `POST /questions` | `{"question":"What can you tell me about our supplies?"}` |
| `GET /exploration/schema` | None |
| `POST /exploration/query` | `{"sql":"SELECT ProgramId FROM dbo.qm_exploration_program_001"}` |
| `POST /exploration/ask` | `{"question":"Show the snapshot date for Program 001"}` |

Explore must be enabled for its rows; intentionally disabled routes should be
404 instead; `/questions` is absent on older/non-routing images. These checks use
no real token. They do not prove rejection
of correctly signed expired, wrong-audience or otherwise unauthorized tokens.

## 5. Reproducing the automated checks

Use the [local setup](../README.md#local-development-and-validation) and existing
test dependencies: Python 3.13, Node.js 24 and Playwright Chromium with its
platform libraries. Run from the repository root:

```bash
.venv/bin/python -m unittest discover -s fabric/notebooks -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/tools -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/agents -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/service -p 'test_*.py'
npm --prefix foundry/service/web test -- --reporter=dot
npm --prefix foundry/service/web run test:pages -- --reporter=dot
az bicep build --file infra/bicep/main.bicep --stdout > /dev/null
git diff --check
```

`npm test` builds the browser assets before running the browser cases. The Pages
tests use the build too; if run alone, first run
`npm --prefix foundry/service/web run build`. Playwright manages its own loopback
test servers. These commands do not deploy, grant access or query live Fabric.
Bicep compilation does not provision infrastructure or establish availability.
GitGuardian is a separate hosted integration, not part of this shell sequence.

For exact case names, add `-v` to Python discovery or use:

```bash
npm --prefix foundry/service/web test -- --list
npm --prefix foundry/service/web run test:pages -- --list
```

On the shared ARM64 development machine, the first browser attempt could not
load `libasound.so.2`; reruns used existing repository-local browser runtime
libraries through a command-scoped `LD_LIBRARY_PATH`. No system package was
installed during these reruns. This is a local environment prerequisite, not a
test failure proving an application defect. Customers should use their approved
runner/dependency setup, not copy machine-specific library paths or alter a
shared host without approval.

### Python suite index

Counts are those in the recorded baseline; methods may contain multiple
subcases. Follow source names and runner output after later changes.

| Test file | Cases | Focus |
|---|---:|---|
| [`test_synthetic_bronze.py`](../fabric/notebooks/test_synthetic_bronze.py) | 3 | Starter relationships, confirmation and existing-table guards |
| [`test_silver_gold.py`](../fabric/notebooks/test_silver_gold.py) | 4 | Typed lineage, no PO fanout, invalid/bounded inputs and write guards |
| [`test_obsolescence_layers.py`](../fabric/notebooks/test_obsolescence_layers.py) | 4 | Additive lifecycle evidence, null dates and preservation of existing tables |
| [`test_supplier_risk_layers.py`](../fabric/notebooks/test_supplier_risk_layers.py) | 4 | Evidence-only indicators, open/overdue PO boundaries and safe outputs |
| [`test_planning_inputs.py`](../fabric/notebooks/test_planning_inputs.py) | 6 | Planning lineage, allocations, global stock/PO consistency and write order |
| [`test_material_readiness_layers.py`](../fabric/notebooks/test_material_readiness_layers.py) | 8 | Gold/runtime material calculations, uncertainty, lineage and tampering |
| [`test_exposure.py`](../foundry/tools/test_exposure.py) | 8 | Scoped parameterized dependency evidence and explicit connection targets |
| [`test_obsolescence.py`](../foundry/tools/test_obsolescence.py) | 8 | Calendar EOL windows, unknowns, bounds and cleanup |
| [`test_supplier_risk.py`](../foundry/tools/test_supplier_risk.py) | 9 | Traceable indicators, denominators, deduplication and invalid evidence |
| [`test_supply_overview.py`](../foundry/tools/test_supply_overview.py) | 5 | Scoped overview, contextual PO/part deduplication and missing data |
| [`test_program_exposure.py`](../foundry/agents/test_program_exposure.py) | 20 | Three-tool dispatch, strict answer parity and conversation cleanup |
| [`test_assisted_questions.py`](../foundry/agents/test_assisted_questions.py) | 11 | Planning, clarification, snapshot/program scope and guidance |
| [`test_build_image.py`](../foundry/service/test_build_image.py) | 4 | Runtime-only context, safe permissions/symlinks and target validation |
| [`test_delegated_sql_poc.py`](../foundry/service/test_delegated_sql_poc.py) | 11 | Government OBO, certificate rules, restricted SQL and resource cleanup |
| [`test_hosted.py`](../foundry/service/test_hosted.py) | 30 | API auth/policies, mandatory delegated tools/enrichment and safe failures |
| [`test_hosted_delegation.py`](../foundry/service/test_hosted_delegation.py) | 9 | Probe separation, vault pins, isolated fixture identities and OBO config |
| [`test_exploration.py`](../foundry/service/test_exploration.py) | 19 | Metadata, bounded query plans, counts, filters and grouped results |
| [`test_local_web.py`](../foundry/service/test_local_web.py) | 12 | Local native-session/CSRF boundaries, forwarding and identity switching |
| [`test_pilot_client.py`](../foundry/service/test_pilot_client.py) | 18 | Interactive client scope, requests, errors, no token disclosure/retry |
| [`test_question_routing.py`](../foundry/service/test_question_routing.py) | 13 | Admitted catalog, source clarification, structured route validation, bounds, no denial fallback and unchanged explicit clients |

## 6. Customer test plan

**These are customer execution instructions, not additional completed pilot
results.** Copy the cases into the customer's approved test system and record
actual outcomes. A new customer must verify its own configuration, data,
permissions, network and release.

### Preparation and roles

1. Use an isolated, approved synthetic test environment. Confirm cloud, tenant,
   subscription, Fabric target, image digest, agent pins and rollback baseline.
2. Record expected answers from known fixtures before asking the model.
   The example values above apply to this demo's snapshot, not customer data.
3. Use non-admin regular and restricted test identities, with an owner who
   administers grants separately. Also plan approved unassigned-app and
   admitted-but-Fabric-denied test states; these are roles/states, not a demand
   for a fixed number of new accounts.
4. Verify application admission, delegated consent, Fabric item access and SQL
   grants separately. Do not add broad workspace/database privileges merely
   to make a test pass. Validate current licensing/capacity requirements.
5. Approve an evidence store and redact sensitive fields. Put permission changes,
   credential rotation, fault injection and rollback under explicit change
   approval. Do not disrupt shared/production resources to execute this guide.

### Customer acceptance matrix

| ID | Customer test and expected result | Evidence to retain |
|---|---|---|
| CUST-01 | Run the automated suites on the intended source revision; all expected cases/builds/checks pass | Commit, runner/environment, logs, counts, CI URL and scan results |
| CUST-02 | Verify deployment identity, immutable image/assets, expected settings, ingress and exact redirects; no unintended diff | Approved sanitized before/after comparison and digest |
| CUST-03 | Sign in as an approved regular user through the intended Government authority; complete a real data question | Site/release, account alias, UTC time, request ID, question/answer and source |
| CUST-04 | Run all ten no-token/malformed-token HTTP checks above on the routed image; 401/no data for enabled routes; omit `/questions` only when intentionally testing an older/non-routing image | Method/path, auth category, status and sanitized body |
| CUST-05 | In an approved test harness, exercise signed wrong/expired/not-yet-valid/invalid-client/scope/issuer tokens and app-only/unassigned callers; reject before data access | Token **category only**, expected layer/status, request ID and sanitized server evidence; never the token |
| CUST-06 | Admit a test user to the app but deny its target Fabric item/SQL access; a data-requiring request must return no data and must not retry as managed identity | Separate app-admission and SQL-grant evidence, API result and protected identity trace where approved |
| CUST-07 | Execute Gold supply questions and material enrichment as the caller; verify Fabric identity and permitted scope, not merely a model answer | Approved SQL/identity evidence correlated to the API request; a CLI-only query is not browser OBO proof |
| CUST-08 | Run supplier delay, EOL, indicators, overview, unknown-supplier and explicit unauthorized-program cases against known fixtures | Expected/actual facts and identifiers, snapshot, source and limitations |
| CUST-09 | Exercise broad questions, missing-input clarification, new-question resets, explicit date override, absent snapshot and unsupported requests | Bounded context/request bodies and no invented dates/data or stale answers |
| CUST-10 | As regular/restricted users, check available schema, allowed date/mapping results, disallowed fields, ungranted/base objects and Programs 002/003 | Account/view matrix, direct SQL denial versus app refusal, sources and screenshots |
| CUST-11 | Check row/distinct counts, one grouping field, matching/nonmatching equality filters, zero/empty/null results and exact large counts | Known expected aggregates; row-versus-entity and non-null semantics; source/filter disclosure |
| CUST-12 | Exercise unsupported SQL and query limits in local/isolated fixtures; verify read-only enforcement without executing destructive queries against live Fabric | Parser/contract output, no SQL execution on rejection, row/byte/time bounds |
| CUST-13 | Revoke/restore only an approved test view's SELECT while the user stays signed in; subsequent access follows grants and clears stale evidence | Approved grant baseline/change/restore, UTC timestamps and request IDs; measure propagation if required |
| CUST-14 | Verify one textarea, schema visibility, request limits, mobile/desktop fit and stale-state clearing. On a routed release, require no mode picker, automatic supported workflow selection, explicit source/scope, ambiguous-source clarification, admitted-only routing, no denial fallback and blocked duplicate submissions | UI/model results plus sanitized request shape and latency/cost; distinguish routed from older selector releases and label stubbed sign-in checks |
| CUST-15 | Clear the app session and exercise actual token expiry/renewal and applicable Conditional Access; no stale results or unsafe retry | Session/control state and sanitized responses; distinguish app clear from Entra SSO/token revocation |
| CUST-16 | Under an approved isolated fault plan, test unavailable vault, expired/invalid certificate, missing consent, SQL denial/timeout/network failure, Foundry failure and subsequent recovery | Sanitized status/request ID, no data/fallback, resource cleanup and successful recovery |
| CUST-17 | Rehearse certificate renewal/rotation, new pin, authenticated retrieval and rollback to a still-valid credential before retirement | Public-certificate metadata, approved pin-change record, positive/negative results; no private key/secret values |
| CUST-18 | Disable/restore Explore and material features and run authenticated checks in each intended state; main Q&A remains correct | Flag baseline, route/UI behavior, material-disabled answer and restored retrieval |
| CUST-19 | Rehearse the **customer's own** compatible previous-image rollback and restoration; preserve user OBO and current security settings | Image/settings baseline, authenticated questions on both phases and preserved identity/permissions |
| CUST-20 | Prove overlapping multi-user request isolation and required load/latency/cost behavior in the customer's deployment | Controlled overlap and identity/token/connection/result/conversation separation evidence, plus customer thresholds |
| CUST-21 | Validate production governance and fresh-install requirements before using real data | Customer acceptance owners, data handling/residency, logging/retention, independent security/compliance review and recovery plan |

CUST-20 is **customer-owned deployment acceptance**. It is not a reopened task
or prerequisite for the current operator's completed synthetic-demo checkpoints.
Sequential browser-profile screenshots and mocked concurrency tests do not
meet that criterion. Test against the customer's approved performance and
isolation thresholds; this project has not established production SLAs.

### Example browser execution with the unchanged demo fixtures

Refresh the intended website, clear its application session, sign in with the
approved test account, and record the site/release and account alias. Ask these
questions **without selecting a mode**; the workflow column describes the
expected result, not a UI control. For supply-chain questions use snapshot
`2026-12-01`. Do not mix the Gold overview's four-supplier scope with the isolated
Explore view's one-supplier scope. Also test an explicit dataset-qualified count
and a bare "How many suppliers?" clarification. Start a new question to change
topics during clarification. The old selector-release observations are separate.

| Expected workflow / account | Example question or action | Expected result for these fixtures |
|---|---|---|
| Analyze / supply-chain-admitted regular user | `Which programs are exposed if DEMO-SUP-001 slips 60 days? Use the snapshot 2026-12-01.` | Authorized Program 001 only; material dates/quantities match SC-01, without a program-slip prediction |
| Analyze / same user | `Which sole-source parts on DEMO-PROG-001 reach end of life within 18 months of 2026-12-01?` | Part 001, EOL `2027-06-01`; no material cards for this tool |
| Analyze / same user | `What drives DEMO-SUP-001's risk as of 2026-12-01?` | SC-03's evidence-only shares, not a score |
| Analyze / same user | `What can you tell me about our supplies?` | Known overview counts from SC-06; selected snapshot disclosed, no invented inventory assessment |
| Explore / regular then restricted user | Select **Show available data** separately in each account's session | Each sees only the permitted view/columns recorded in EXP-10 |
| Explore / regular user | `How many distinct parts are recorded per supplier for Program 001?` | `DEMO-SUP-001`, `DistinctCount` = `1`, regular-view source |
| Explore / regular user | `Count rows for Program 001 where SupplierId equals 'DEMO-SUP-999'` | `RowCount` = `0`, exact filter and regular-view source disclosed |
| Explore / restricted user | `Show the snapshot date for Program 001` | `2026-12-01`, restricted-view source |
| Explore / restricted user | `Which supplier provides each part for Program 001?` | Unsupported guidance, no supplier/part values and no stale date table; do not mistake this for the separate direct-SQL denial test |
| Supply / admitted test user | Ask `What can you tell me about our supplies?` after a completed recorded-data question | Same single input; old Explore table cleared on submission, source scope updated and no completed-question context reused |

Use each customer's own expected fixture answers if its data differs. A
restricted Explore user is not automatically admitted to supply-chain mode.
For CUST-07, use supported, approved SQL identity diagnostics/auditing correlated
to the API request where available; if that evidence cannot be captured, label
the identity-trace check inconclusive rather than inferring it from a screenshot.

### Minimal execution record to copy

Store real identities, configuration and detailed traces privately; use aliases
and redacted summaries in material intended for sharing.

```markdown
## Test execution

| Field | Value |
|---|---|
| Test ID / title | |
| Environment / release commit / image digest | |
| UTC timestamp / tester / reviewer | |
| Test-account alias and intended app/Fabric permissions | |
| Approved preconditions / change reference | |
| Mode / snapshot / question or request category | |
| Expected authorization layer and result | |
| Actual status / result / request ID | |
| Evidence class and protected evidence reference | |
| Pass / fail / blocked / not run | |
| Evidence limitations / defect reference | |
| Cleanup, permission restoration and recovery verified | |
```

Do not record bearer/refresh tokens, private keys, secret values or live secret
URLs in screenshots, console commands, reports or Git. A negative case passes
only when the expected layer rejects it without unauthorized data or stale
results. Capture failures and recovery too; do not silently relabel a blocked
test as passed.

## 7. Explicit gaps and acceptance limits

| Item | Recorded status |
|---|---|
| Routed-release signed-in answers and broader routing quality | Fresh supply/Explore, source-ambiguity/restricted matrix and latency/cost remain unestablished; deployment/layout checks and direct operator model smoke do not substitute |
| Live signed-token/Conditional Access and broad dependency-failure matrix | Fixture coverage exists; full deployed acceptance not established |
| Original-app previous-image rollback | Retained, not rehearsed |
| Authenticated material-disabled fallback | Configuration/health recovery observed; authenticated fallback remains unverified |
| Certificate rotation/renewal end-to-end | Not established by local certificate tests or secret preparation; customer rehearsal required |
| Original demo certificate lifecycle | Expires **January 10, 2027, 21:11 UTC**; renewal/pin verification required, no automatic rotation |
| New customer/fresh tenant installation | Not proven by the existing-tenant validation deployment |
| Concurrent-user isolation, production load and SLAs | Customer-owned; no completed live acceptance claim |
| General RLS/column-security, semantic-model security, joins or cross-workspace discovery | Not established by the bounded SQL-view checks; direct SQL does not automatically inherit Power BI semantic-model security |
| Real customer/CUI data, governance and compliance | Not approved by successful synthetic demos or CI |
| Broader model quality/cost/latency evaluation | Individual examples/regressions exist; versioned quality/evaluation program remains separate |

## 8. Source records and evidence custody

- [Deployment, historical rollouts and current acceptance](customer-deployment.md).
- [Detailed SQL/browser permission observations and limitations](fabric-permission-aware-chat.md#validation-explore-acceptance---december-11-2026).
- [Mandatory-OBO correction](customer-deployment.md#mandatory-user-delegation-correction---december-11-2026).
- [Shared-input rollout](customer-deployment.md#shared-question-interface---december-11-2026).
- [Synthetic data contracts and SQL verification](../fabric/notebooks/README.md).
- [Hosted API, identity and configuration guide](../foundry/service/README.md).
- [CI workflow](../.github/workflows/validate.yml).
- [Automatic-routing rollout](customer-deployment.md#automatic-question-routing---december-11-2026).
- [Latest complete baseline CI run](https://github.com/Coding-Forge/quartermaster/actions/runs/48915939132).

Owner-only operational receipts, private configuration, before/after snapshots
and operator evidence remain outside Git under ignored `.azure/validation/`
directories or approved protected storage. This document deliberately contains
only shareable synthetic expectations and evidence summaries. A local ignored
directory is not itself a durable customer evidence-retention policy: customers
must preserve approved records in their own controlled system.
