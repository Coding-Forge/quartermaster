# Authority witness runtime: offline packaging and launch blockers

**WR-I design alignment — 2026-12-15; these guide updates await independent Architect review.**
The prior source-alignment documentation (Docs Writer `f7922814`) was Architect
approved (`e4e82161`). Existing independent CodeReviewer approval of source,
builder, dependencies and CI, including the CA-bundle bound, SSL-environment
invariant and signal-cleanup fixes, is unchanged.

Retained synthetic/offline evidence now records construction and a historical
123-test pass **before two test-only isolation corrections**. The recovered
original session records a corrected two-test pass at 2026-12-15 16:17:23Z.
Subsequent independent validation passed those exact two tests in 4.399s;
the final corrected-test Code Reviewer verdict is **APPROVED**, with no material
findings, and the reviewer separately passed the same two tests in 5.080s.
There is **no new full-suite result**. See the
[runtime validation record](testing-and-validation.md#authority-witness-runtime--offline-handoff-reconciliation)
for provenance, checks and limitations. These are retained/reported observations,
not commands executed by this documentation author, release qualification,
deployment or launch approval.

[ADR 0008](adr/0008-authority-witness-runtime.md) is the configuration/runtime
design authority, not this guide. Per the supplied independent-review handoff,
the WR-I [plan](plan.md) is Architect **APPROVED**, and the Architect-authored
[§6 integration/hosting addendum](adr/0008-authority-witness-runtime.md#6-wr-i-trusted-integration--hosting-addendum--design-approved-operationally-blocked)
is Planner **APPROVED with no findings**, now recorded in ADR 0008.
Acceptance is **design documentation only**: the addendum records a blocked
design, selects no production mechanism or qualified hosting path, and changes
no normative runtime or HTTP contract.
[API contract §17](api-contract.md#17-proposed--independent-government-authority-foundation)
retains the provider protocol and qualification gates. See
[operational approvals](customer-deployment.md) and
[validation evidence](testing-and-validation.md) for their respective records.

## What exists, and what remains blocked

`ontology/authority_runtime/` implements a separate standard-library builder,
protected-file loader, real provider assembly and direct-TLS launcher.
`ontology/` remains a virtual uv project (`package=false`); this is not the local
ontology API/UI or the hosted application's runtime.

The builder can construct an isolated `authority-witness.pyz` offline.
Construction does not import application dependencies, install packages, probe
native libraries or contact services. Missing production trust does not prevent
construction with a complete synthetic inventory.

**The production trust adapter is always unavailable.** The reserved
`platform-custody-v1` identifier has no registered implementation. After valid
configuration loads, the CLI returns `trusted-integration-unavailable` (exit 3)
before assembly, audit/latch mutation, enabled lifespan, server construction,
listener creation, tokens or native connections. Earlier argument, dependency
or file failures may produce another refusal first.

There is no CLI enable switch, environment opt-in, plugin/import-string adapter,
mock serving mode or alternate entry point. `api.create_app` is a default-off
factory, not a deployment command. Imports and help/version acquire no authority
and read no deployment configuration or credentials; they make no network/native
connections. Help/version avoid importing the server and native clients.

| Milestone | Meaning |
|---|---|
| WR-I design accepted, integration blocked | Independent approval of the plan/addendum permits this guide alignment, not implementation, production adapter registration, qualification or operation. |
| `constructed-launch-blocked` | Builder success message and manifest status; retained synthetic construction evidence exists, not target-runtime qualification. |
| Package-complete/launch-blocked | A later release supported by independent archive, dependency and actual runtime-profile evidence; not claimed here. |
| Authorized operation | Still blocked by reviewed trust/hosting integration, qualification and separate operational approvals. |

Neither a source ZIP, successful build, synthetic test nor previously provisioned
empty resource shell establishes an image, App Service readiness or a running
authority service.

### WR-I owner facts and authority boundaries

The approved design leaves **all U-S/R/O/H/T/N entries open** in
[ADR 0008 §6.1](adr/0008-authority-witness-runtime.md#61-fact-attestation-option-and-unresolved-decision-register).
No external-mechanism owner attestation, applicable hosting support reference
or exact-target qualification is established by that approval. Owner labels
are requested responsibilities, not named appointments or verified separation.

| Missing owner-supplied facts | Required non-sensitive description/reference; still blocked |
|---|---|
| **Security / signing and credential custodians (U-S)** | Existing independent custody mechanism and authenticated local interface; complete launch-binding approval provenance, current complete human JWT keys and exact-version checkpoint/approval-key acceptability; freshness, revocation, replay/rollback protection and separate client/TLS mount custody. |
| **Records/Recovery / immutable-record custodians (U-R)** | Existing independent durable retention outside both SQL restore domains, exact canonical genesis/root binding and authenticated durable acknowledgement; retention/operating interval, holds, residency and custody exclusions. FileAudit, local files and ordinary Blob-write acknowledgements are insufficient. |
| **Operations with platform owners (U-O)** | Durable single-use launch consumption and one-active-launch enforcement across hosts, clones, restores and process death; lost-ack handling, protected latch/audit parents and independent idle/death/uncertain-cleanup ingress fencing. |
| **Government hosting/platform owners (U-H)** | Applicable support references for actual direct ASGI TLS, exact bare Host and complete injected-header path; protected mounts, durable exclusive filesystem and lifecycle/no-authority-serving-restart enforcement. Support documentation and later exact-target proof are separate requirements; neither is supplied. |
| **Platform/time owners with Security (U-T)** | Qualified SYSTEM UTC covering JWT, token assertions, Blob dates, certificates, TLS and Budget; measured uncertainty ≤1s, step/staleness detection, observation validity and enforceable ≤1s synchronous local calls with bounded trust-loss enforcement. |
| **Release/native-runtime owners with platform and Security (U-N)** | Observed exact CPython 3.13 Linux x86-64 profile, selected cached wheels, unixODBC/Driver 18/native closure and effective HTTPX/ODBC CA trust, independently reconciled against actual artifacts. |

Any later authorized owner response supplies only safe owner/source references,
assertion validity, applicable scope, control and independence/exclusions, plus
remaining qualification—not protected bindings, configuration or evidence
contents. An attestation is not qualification; a reference is not permission
to retrieve its protected source. Missing mechanisms remain blockers, not
adapter implementation choices.

[§6.2–§6.5](adr/0008-authority-witness-runtime.md#62-components-bindings-and-finite-trusted-seam-map)
map the existing finite seams, required failure sequences, hosting decisions
and proposed later acceptance scenarios. Those scenarios have **not run**.
Production integration selection/refinement and implementation require their
own authorization and independent review; release completeness requires
actual artifact/profile evidence. Exact-target/AF3 qualification, operational
approvals, deployment, launch and clean final genesis remain separate gates.
Design acceptance closes none of them and authorizes no protected-input access,
cloud operation or runnable launch procedure.

### Retained evidence boundary

Existing ignored evidence under
`ontology/.local/authority-runtime-test-release/` includes the historical
full-layer log, `independent-evidence.json`, synthetic profile and five release
siblings. It records Linux **aarch64**, CPython **3.13.11**, not the required
Linux x86-64 runtime. The outside-checkout extracted smoke exercised real
imports/configuration/assembly/TLS setup/enabled lifespan with external trust,
public CA path and server substituted; network, native connections, tokens and
listeners were forbidden. It does not establish a direct-TLS handshake.

The selected x86-64 wheel cache, observed target profile, exact ODBC Driver 18/
native closure and effective outbound CA trust remain unqualified. Production
trust adapter, custody/current-key bindings, qualified system time, durable
cross-host launch exclusion, direct-TLS/Host/hosting compatibility, AF3 and clean
final genesis remain blocked. Neither targeted-test approval nor synthetic
construction closes these gates or establishes package-complete status.

## Release boundary and preprovisioning

The builder writes exactly these siblings into an **existing empty** output
directory owned by the builder UID, not group/world writable:

- `authority-witness.pyz` — executable-mode ZIP application, not an OS image;
- `requirements-runtime.txt` — exact selected wheel hashes and versions;
- `build-manifest.json` — content hashes and normalized runtime inventory;
- `deployment.example.json` — synthetic file references, not usable credentials
  or approved configuration;
- `RUNTIME-PREREQUISITES.txt` — prerequisite and blocked-launch notice.

The archive contains its root entry shim, the six runtime modules and eight
foundation modules allowlisted in ADR 0008 §1. The builder is not shipped in the
archive. It does not recursively upload the repository. SQL installation
artifacts, tests, bytecode, `.local`, keys, web applications and infrastructure
are excluded. Missing, symlinked or unexpected immediate non-test Python source
inventory is refused, rather than silently expanding the artifact.

The manifest binds actual source bytes, entry inventory, recipe, project/lock,
archive, requirements, profile and other release siblings. Source identity is
`content-addressed-worktree-not-a-merged-sha`; it does not attest a merge commit.
Local hash agreement is reproducibility evidence, not independent approval.

### Explicit profile input

The actual builder CLI requires **both** `--runtime-profile` and `--output`;
both paths must be absolute. No default host inventory is inferred.
The profile is a closed, path-free JSON record with format
`authority-witness-runtime-profile-1`. The implementation in
`ontology/authority_runtime/build.py` validates:

- explicit `synthetic` or `observed` evidence classification;
- Linux x86-64 / CPython target and exact `3.13.x` patch;
- version/hash facts for Python, unixODBC, `msodbcsql18`, CA bundle and a
  nonempty, uniquely named native-library inventory;
- exactly the selected Python dependency closure, each with name, version,
  wheel filename and SHA-256 matching the reviewed lock.

The selected closure is `authority-foundation` plus `authority-runtime`,
including uvicorn (currently locked at 0.56.0), not the entire ontology
multi-extra environment. Generated requirements use `--only-binary=:all:` and
`--require-hashes`. The builder's conservative wheel-name/target check is not an
installer or complete platform compatibility resolver.

Profile facts are **input assertions**. Even `observed` does not mean the builder
has inspected a cached wheel or reconciled the native host. Construction needs
only an already available Python 3.13 standard library, reviewed source/lock and
complete profile; wheels need not be imported or present merely to write bytes.
Release validation separately requires approved cached artifacts and a
preprovisioned runtime: the exact recorded CPython patch, Python wheel closure,
unixODBC, Microsoft ODBC Driver 18, complete native shared-library closure and
approved CA trust, with independently reconciled versions/hashes.

Missing qualified native-closure or cache facts block those validation and
completeness claims. Do not invent inventory, relabel synthetic evidence,
download dependencies, access an index, compile missing libraries or install
anything during startup. Application source packaging and runtime/native
preprovisioning are distinct deliveries.

## Protected configuration and identities

The serving grammar is `authority-witness.pyz --config ABSOLUTE_FILE`; it is
documented here, **not an instruction to launch**. There is no implicit serving
mode. Use ADR 0008 §2 for the strict deployment envelope and file rules; do not
treat the generated example or this summary as a second schema.

Configuration is bounded UTF-8 JSON with duplicate/nonfinite, unknown-field and
structural rejection. Files are explicit absolute local references, not URLs,
environment values or inline credentials. No path traversal, symlink components,
hard-linked inputs, special files, writable/untrusted ancestors or unstable
reads are admitted. Private keys require protected 0400/0600 files. The loader
does not repair permissions, normalize PEMs or create parent directories.

Per ADR 0008 §2, envelope/root and ordinary PEM/key/certificate reads retain
their 64 KiB bounds. **Only the multi-certificate CA bundle** has the 512 KiB
(524,288-byte) per-read exception, including the runtime bundle comparison.
Protected reads share the 2 MiB aggregate budget, including repeated bundle
reads. Do not trim/substitute CA bytes to fit or generalize the exception.

The existing **five distinct cryptographic identities** are the checkpoint
signing key, Security approval key, Records approval key, journal OBO certificate
client and witness-only certificate client. Additional human JWT public-key
pins must match the complete approved set. Public verification keys and exact
versions/fingerprints do not confer current approval by themselves.

The TLS certificate/private key is a **separate credential**, excluded from
reuse with those identities or human signing keys. Client and TLS private keys
are separate file-mounted PKCS#8 inputs. Checkpoint/approval signing private
keys never enter the package/process. This guide supplies no key, root,
approval, signature or credential-generation procedure.

Explicit modes:

- **Established:** requires the independently retained canonical genesis
  checkpoint and its verified root/epoch/signature binding.
- **Genesis:** requires no retained checkpoint input; it only selects the
  existing ceremony route. Startup never generates, seeds or invokes genesis.

The retained root digest uses the existing domain-separated `digest("root",
manifest)`, not an ordinary JSON file hash. Matching a locally retained digest
does not independently approve a root.

Audit and latch paths must be distinct from inputs/build trees. Their dedicated
state parents must already be runtime-owned 0700 directories on qualified
durable exclusive storage; audit is a preprovisioned single-link 0600 file and
latch must initially be absent. Absence is not permission. Never clear a latch,
truncate audit or substitute another state directory to retry.

## Assembly, trust and hosting obligations

Actual assembly retains real `Root`, `PublicKey`, two `CertificateClient`s,
`FileAudit`, `StartupGate`, `Provider`, `Session` and `authenticate`; there is no
production dependency override. It constructs no request Session or native
connection. Only non-CLI typed seams accept trusted integration; independent
tests may supply synthetic doubles there, not a deployable trust source.

The approved WR-I addendum maps these obligations but does **not** supply the
missing owner mechanisms or authorize adapter registration. Before any separately
authorized production implementation/registration, owner facts and selections
must satisfy its complete binding, current-key, qualified **system** UTC,
cross-host/process-death exclusion, idle ingress quarantine and independent
retention obligations under independent review. Local signatures, configured
clock error and true callbacks cannot replace those facts.

The ≤1s synchronous local-call bounds are design obligations, not guarantees
from elapsed-time checks after return: blocked calls cannot be interrupted by
those checks, and `prepare`/`close` are not wrapped by that helper. Likewise,
the idle monitor's 0.25s sleep is not a wall-clock quarantine guarantee under
event-loop/process blockage. Owners must supply enforceable bounds and
independent ingress fencing; this guide selects no mechanism or monitoring SLA.

With such an approved integration, the implemented path checks protected
files/release and continuing trust, preflights durable audit append/fsync and
validates TLS before the enabled lifespan. External authorization is consumed
before the persistent local latch. Post-claim custody/Budget/window checks
precede listening; idle monitoring closes admission on trust loss/quarantine.
One worker, no reload/retry/supervisor, no proxy-header trust and no access or
unsafe exception logging are fixed launcher behavior.

Outer cleanup spans partial startup, bind failure, cancellation and shutdown:
stop/quarantine the provider, close admission/listeners and dispose integration
resources. Signal ownership extends through cleanup; repeated termination
signals do not force an early cleanup bypass, and replay follows cleanup.
No cleanup, process death or failed launch refunds external authorization or
removes/resets the latch. Uncertain native closure is not proven clean
termination; ingress/recovery must remain fenced. `FileAudit` has no close
method and is not independent retention.

Direct ASGI TLS and the **exact bare protected Host** remain mandatory.
Ordinary App Service TLS termination to HTTP, injected forbidden headers and
automatic restarts are incompatible with this boundary pending reviewed
integration. Do not rewrite scheme, strip headers or enable forwarded-header
trust to make it work. Hosting/TLS/Host/persistent-exclusion compatibility
requires evidence or a reviewed amendment; this guide claims none.
The approved §6.4 matrix leaves the Government App Service candidate unresolved,
not proven compatible or impossible. Unsupported requirements stop that
candidate and return for a separately specified/reviewed amendment; no hosting
move, proxy trust, scheme rewrite, header stripping or automatic restart is
authorized by the design acceptance.

There is no managed identity, default credential chain, Azure CLI credential,
app-only SQL or proxy-asserted identity fallback. Government endpoints and
per-human certificate-backed OBO remain pinned by the foundation.

`SSL_CERT_FILE` and `SSL_CERT_DIR` must both be **absent**, even empty values are
refused before/through continuing assembly checks. Runtime never removes or
honors them. The envelope CA bytes must match the profile and actual certifi
bundle; equality alone does not qualify effective HTTPX/ODBC trust. System CA
provisioning and Driver 18 trust still need independent reconciliation under
ADR 0008 §5.

## Numbered offline validation procedure — future executor only

These exact commands remain **future-executor examples**, not the commands
recorded in the retained evidence or a request to run them in this authoring
session. WR-I design approval does not authorize these builds/tests or any
launch; the listed executor approvals remain separate prerequisites.
All paths below are synthetic: `/example/quartermaster` denotes the
repository root; `/example/witness-release` and `/example/offline-check` are
outside it. An authorized executor must substitute approved local paths.
Do not use production files, credentials, root generation, deployment, listeners
or cloud operations. No HTTP endpoint is exercised; the administrative API
remains inaccessible through the current production CLI.

1. **Confirm scope and pre-existing prerequisites.**
   Working directory: repository root `/example/quartermaster`.
   Prerequisite/approval: authorization for offline validation of the reviewed
   source and approved plan/design; independent Architect review of these guide
   updates remains pending. Action: confirm an existing CPython 3.13 executable, reviewed
   lock/source, explicitly classified profile at the path in step 3, empty
   builder-owned non-writable-to-others release directory, and existing outside
   check directory. For tests, require existing uv and an already synchronized
   locked ontology environment with both authority extras and required native
   import libraries. Independently reconcile real inventory/cache/native facts
   before any release-completeness claim.
   Expected: prerequisites identified without fetching or probing services.
   Failure: record the missing prerequisite/evidence category and stop the
   affected step; do not sync/install, fabricate a profile or download tooling.

2. **Exercise independent offline regressions.**
   Working directory: `/example/quartermaster`.
   Prerequisite/approval: step 1's test environment and offline-test authorization;
   fixtures only, with network/token/native connection boundaries blocked.
   Commands:

   ```bash
   cd /example/quartermaster
   uv run --offline --project ontology --locked --no-sync --extra authority-foundation --extra authority-runtime python -B -m unittest discover -s ontology/contracts/authority_foundation -p 'test_*.py'
   ```

   Expected: discovered AF2/runtime cases complete with `OK` and exit 0.
   Independent runtime tests cover protected files, construction, outside-checkout
   imports/help and real assembly/lifespan with mocked server/socket boundaries.
   This is not a TLS handshake, native closure or production trust qualification.
   Failure: report actual discovery/pass/failure counts, exit status, failing test
   IDs and redacted fixed codes. Zero discovery, missing dependencies or
   `FAILED` is not a pass. Historical and targeted counts in the linked record
   are not results of a new execution of this example command.

3. **Construct only the isolated archive and release siblings.**
   Working directory: `/example/quartermaster`.
   Prerequisite/approval: offline-build authorization; complete pre-existing
   non-secret profile and empty approved output directory from step 1.
   A synthetic profile proves construction only. Command:

   ```bash
   cd /example/quartermaster
   python3.13 -B ontology/authority_runtime/build.py --runtime-profile /example/quartermaster/ontology/.local/authority-runtime-input/runtime-profile.json --output /example/witness-release
   ```

   Expected: stdout `constructed-launch-blocked`, exit 0, and exactly the five
   siblings listed above. Action: independent validator reconciles the recorded
   source/archive/recipe/lock/profile/sibling hashes with actual bytes and retains
   the evidence classification. `native_reconciliation` remains
   `not-performed-by-builder` even for an observed input.
   Failure: builder prints `build-input-refused` on stderr and exits 2, including
   invalid arguments, incomplete/unlocked profile, unsafe source or nonempty
   output. Report the fixed code and missing-input category without private
   paths or contents. Do not overwrite or mix releases.

4. **Check archive help/version outside the checkout, without configuration.**
   Working directory: `/example/offline-check`.
   Prerequisite/approval: step 3's retained archive and offline artifact-validation
   approval; existing Python 3.13. No deployment configuration is supplied.
   Commands:

   ```bash
   cd /example/offline-check
   python3.13 -I -B /example/witness-release/authority-witness.pyz --help
   python3.13 -I -B /example/witness-release/authority-witness.pyz --version
   ```

   Expected: help prints the `--config ABSOLUTE_FILE` grammar and
   `Production launch blocked pending reviewed trusted integration.`; version
   prints `authority-witness 0.1.0`. Both exit 0 without config/dependency/server
   loading, sockets or `PYTHONPATH`/`sys.path` edits. Step 2's independent tests
   provide the guarded import/assembly checks; help alone does not prove them.
   Failure: retain the exit status and redacted diagnostic; missing archive or
   interpreter blocks this step, never permits a download. Do not proceed to
   `--config` or start a service as a workaround.

## Refusal runbook

Local exit classes are 2 (invalid arguments/configuration), 3 (prerequisite or
trusted integration unavailable) and 4 (refused/uncertain launch or quarantine).
Examples below are fixed diagnostics, not observed results:

| Diagnostic | Operator/developer action |
|---|---|
| `build-input-refused` | Check required absolute profile/output arguments, empty output, explicit source inventory and locked wheel/profile facts offline. Do not fetch missing inputs. |
| `invalid-arguments` / `invalid-configuration` | Use only the documented grammar and ADR envelope. Unknown fields/modes and malformed files are not ignored. |
| `protected-file-refused` / `protected-file-capacity` | Return to approved file custody/bounds, including the CA-only exception and aggregate budget. No weakening or runtime repair. |
| `root-pin-mismatch` / `genesis-pin-mismatch` | Stop for independent custody reconciliation; do not regenerate pins or approve local bytes. |
| `state-storage-refused` / `state-storage-changed` | Keep ingress closed; qualified state custody must resolve the failure. Never delete/reset a latch. |
| `runtime-prerequisite-unavailable` / `runtime-profile-unverified` / `runtime-profile-mismatch` | Reconcile preprovisioned versions, artifacts and evidence; synthetic or absent facts are not production qualification. |
| `trusted-integration-unavailable` | Expected current CLI blocker after valid configuration. Approved §6 records missing owner facts; it does not register an adapter. Resolve those facts and obtain separately authorized/reviewed integration, not a switch/plugin/fallback. |
| `outbound-trust-override-refused` / `outbound-trust-mismatch` | Escalate environment/CA provisioning to owners. Never silently unset overrides or substitute bundles. |
| `clock-unqualified` / `tls-refused` / `launch-refused` / `integration-cleanup-uncertain` | Remain fenced; independent owners must resolve uncertainty under the reviewed protocol. No retry/refund/recovery is authorized here. |

Report fixed codes, command exit status and safe evidence categories only.
Do not publish protected paths, key material, identifiers, configuration values
or raw OS/validation/ASGI exceptions. Retained artifact/test observations and
reported independent results are recorded in `testing-and-validation.md`;
do not infer additional results from source or this guide.
