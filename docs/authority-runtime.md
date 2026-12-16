# Authority witness runtime: offline packaging and launch blockers

**Offline hostname/VM-shell reconciliation — 2026-12-15; authored for independent Architect review.**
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

**Separate hostname checkpoint, reported in the supplied handoff:** Backend Dev
`7b8926e8` authored the hostname-only implementation; Code Reviewer `3925fa6e`
returned **APPROVED**. Unit Tester `2f72eeed` added **10 new tests** in the
existing `test_af2.py` and `test_runtime.py`. Independent focused validation
passed **11 tests**, including the existing transport guard, in **23.386s**
on Linux / Python **3.13.11**; diff check **PASS**, with independent Code
Reviewer approval of the tests. These results are separate from, and not
additive to, the historical 123-test run and corrected two-test runs above.
No new full-suite result, deployed-host compatibility or target qualification
is reported. This documentation author ran no tests or evidence checks.

**Separate current candidate-image checkpoint — 2026-12-15:** supplied
independent Code Reviewer approval covers the four new image-only Bicep sources
and associated infrastructure tests. Independent validation reports **22 tests
PASS, zero skips, 64.119s**, Python **3.13.11** / Bicep **0.46.1
(545b338e2c)**, compiling 12 authority inputs plus hosted main; all four new
sources lint-clean and whitespace clean. These are 15 legacy plus seven image
tests, not a runtime rerun. The subscription entry declares only an RG and
guarded native-source disk/private-gallery/definition/version graph; it neither
connects to the VM shell nor changes its pin. The staging disk remains retained
and billed, alongside one billed Standard_LRS replica. See the [finite
interface and preservation holds](../infra/README.md#candidate-image-only-finite-interface-and-retained-resources)
and [evidence/model limitations](testing-and-validation.md#offline-candidate-image-checkpoint--2026-12-15).
This offline checkpoint performed no cloud what-if, adoption, deployment, VM
boot or runtime qualification. A Generalized gallery declaration is not image
byte/native-dependency attestation. All trust/custody/AF3 and launch blockers
remain; documentation is submitted for independent review.

**Earlier infrastructure checkpoint:** independent tester `9137`
reports **15 tests PASS in 49.164s, zero skips**, using
`.venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'`
with Python **3.13.11** / Bicep **0.46.1**. Eight authority templates and
hosted main compiled offline; all three changed witness Bicep files passed
`lint --no-restore` (exit 0, no diagnostics), and whitespace was clean.
Code Reviewer `ea35` returned final **APPROVED**, no findings, for the three
IaC files and tests. These supplied results cover a **declarative VM shell**,
not the runtime suite. They are separate from the prior **11 hostname tests**
and older **123/two-test** records; do not sum them or infer full-runtime,
Government API/target, actual isolation, subnet or key-custody qualification.
Documentation remains pending independent Architect `9ded3737` review.

[ADR 0008](adr/0008-authority-witness-runtime.md) is the configuration/runtime
design authority, not this guide. The original WR-I plan was Architect
**APPROVED**, and the Architect-authored
[§6 integration/hosting addendum](adr/0008-authority-witness-runtime.md#6-wr-i-trusted-integration--hosting-addendum--design-approved-operationally-blocked)
was independently Planner **APPROVED with no findings**.
Per the supplied independent-review handoff, the Linux checkpoint in the
[plan](plan.md) is Architect **APPROVED**; the
[dated ADR 0006 topology/DNS amendment](adr/0006-independent-government-authority-foundation.md#2026-12-15-amendment--government-linux-vm-and-exact-dns-identity),
[API §§17.2](api-contract.md#172-concrete-topology-and-independent-trust),
[17.3](api-contract.md#173-role-custody-identity-and-credentials),
[17.7](api-contract.md#177-closed-proposed-administrative-rest-surface) and
[17.8](api-contract.md#178-review-implementation-and-later-qualification-gates),
and affected ADR 0008 sections were authored by Architect `24a38377` and
independently **APPROVED** by Planner `0c38b6a2`.
Those amendment approvals remain **design documentation only**: they select the
Government Linux VM/exact DNS design, not a production trust mechanism or
qualified target. The hostname checkpoint implements only hostname eligibility;
the separate infrastructure checkpoint implements only the shell described below.
The original approval history retains its original scope. The provider protocol
and all qualification gates remain intact. See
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
| Linux VM/DNS design accepted; hostname eligibility implemented offline | The separately reviewed hostname-only change removes the App-Service-only syntax restriction. Production adapter registration, target qualification and operation remain blocked. |
| Declarative Linux VM shell implemented/tested offline | Guarded VM/NIC/NSG/disk declarations and narrow initial public-key administration mapping, not a provisioned VM, isolated target or operational witness. |
| Separate candidate-image graph implemented/tested offline | Exact platform source and `0.1.0` gallery declarations, not live reconciliation evidence, VM boot, native-profile qualification or authority readiness. |
| `constructed-launch-blocked` | Builder success message and manifest status; retained synthetic construction evidence exists, not target-runtime qualification. |
| Package-complete/launch-blocked | A later release supported by independent archive, dependency and actual runtime-profile evidence; not claimed here. |
| Authorized operation | Still blocked by reviewed trust/hosting integration, qualification and separate operational approvals. |

Neither a source ZIP, successful build, synthetic test nor previously provisioned
empty resource shell establishes an image, App Service readiness or a running
authority service.

The approved design replaces **only the witness's** original App Service
hosting/hostname eligibility with a dedicated, separately administered
**Azure Government Linux VM** and **one independently approved exact bare DNS
hostname pinned in the protected root**. Linux is the default; Windows requires
a documented need and new design decision. Journal, immutable ledger, separate
CAS head, signing and custody exclusions are unchanged. Compute and **every
supporting resource/service must be Government**; no commercial fallback.

Demonstrated DNS control, independently approved matching TLS certificate
identity and separate protected TLS-key custody remain required. A DNS suffix
or certificate alone proves neither Government placement nor independent
control. No actual hostname, region, SKU, resource, principal, DNS/certificate
issuance/control mechanism or supporting-service availability is selected here.
No wildcard admission, aliases, discovery, request-selected host, port suffix
or Host rewrite is permitted.

**Current implementation: strict hostname eligibility, not deployed compatibility.**
`ontology/authority_foundation/config.py:Root.check()` now enforces the
[API §17.2 hostname grammar](api-contract.md#172-concrete-topology-and-independent-trust)
instead of the old App-Service-only syntax predicate:

- Lowercase ASCII letters, digits, hyphens and dots only; 3–253 total
  characters and at least two nonempty labels, each 1–63 characters.
- Every label fully matches
  `[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?`; the final label starts with a
  letter, and no label starts with `xn--`. Single-character labels and
  repeated interior hyphens are allowed; numeric-only labels are allowed
  before, but not as, the final label.
- Unicode/IDNA, IP literal spellings, uppercase, whitespace, underscores,
  empty labels, trailing dots, wildcards, URLs, credentials, paths, queries,
  fragments, escapes, brackets and ports are rejected, not repaired.
  There is no trimming, case folding, normalization, resolution or discovery.

Synthetic `witness.example`, `a.b`, `1.a`, `a--b.c` and conforming
`witness-1.azurewebsites.us` are eligible syntax, not approved targets.
Previously regex-accepted leading/trailing-hyphen, overlength and `xn--`
legacy labels are **intentionally rejected**, without grandfathering, root
rewriting or compatibility fallback.

Syntax failure remains `422 invalid-protected-configuration`. Exact root
digest and unmodified manifest `api_host` equality remain required; changing
an eligible host without its matching protected pin/hash still fails with
`503 root-custody-unavailable`. The real loader calls `Root.check()`; malformed
hostname failures surface there as `invalid-configuration` (exit 2).

The hostname checkpoint changed only the hostname eligibility predicate. Loader,
launcher, Boundary, authentication, direct TLS, certificate checks, custody
and lifecycle controls did not change. Exact raw ASCII Host equality still
rejects aliases, case changes, trailing dots and ports, including `:443`.
No suffix establishes Government residency, DNS control or approval.
The obsolete implementation blocker is closed **only for this syntax change**;
there is still no production trust adapter, qualified VM target or deployed
host compatibility result. This guide authorizes no further implementation,
protected-input access or launch.

### Current offline VM shell, not a runtime installation

The approved source now replaces only `infra/bicep/authority/witness.bicep`
and its `modules/witness.bicep` composition, with the separate resource-free
`modules/witness-require-valid.bicep` guard. Ledger/head, their shared guard,
and hosted main remain unchanged. The
[infrastructure guide](../infra/README.md#current-vm-shell-finite-inputs-and-fixed-denial-posture)
summarizes the finite source interface under ADR 0008 §6.4.

One exact generalized Linux x86-64 image/version declaration, fixed OS-disk
`FromImage` and mandatory `osProfile` replace inherited/specialized OS access.
The only administrative payload is an approved username/computer name and
one externally supplied canonical RSA SSH **public** key (3072/4096-bit modulus,
exponent 65537), mapped unchanged to the derived authorized-keys path with
password authentication disabled. `administrationReviewRef` is an opaque
syntax-checked reference, not authenticated approval, private-key custody or
witness authority. Actual image contents/provisioning behavior, account/key
ownership, privileged rights and the bound external handoff remain gates.
No actual region, SKU, image, account/key, subnet, address or DNS is selected.

The private NIC/NSG denies inbound/outbound, with all four
Dedicated/Reference × Dynamic/Static combinations implemented. Reference/Static
requires an explicit prefix declaration; the network owner must later verify
its exact match to an actual configured subnet prefix, address availability/
conflicts and inherited controls. Offline containment is not that verification.
New blank versus existing-reference state attachment is explicit, separate
from OS and preserved on VM deletion; no mount preparation or non-rewind
guarantee follows. No private key/password, bootstrap, cloud-init, package,
extension, run-command, runtime startup, management ingress or grant is supplied.
Static denial is not independent quarantine or proof of platform-channel
denial/actual isolation. Outputs are structural IDs and fixed
`DECLARATIVE_VM_SHELL_ONLY_NOT_QUALIFIED`/blockers, never readiness.

**Historical App Service witness parameters and deployment instructions are
not VM-shell inputs or procedures.** Both preserved
`infra/parameters/authority.witness.example.json` and
`authority.witness-key-reference.example.json` retain their old signature;
neither is usable with current witness source. No migration, adoption,
stop/deletion/redeployment, live deployment command or runnable launch
procedure is introduced. Ordinary host power-on is not authority launch.
The provider remains default-off/launch-blocked; all U-S/R/O/H/T/N owner facts,
Government/Linux and exact DNS/TLS gates below remain unchanged.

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
| **Government hosting/platform owners, with Security and DNS/TLS custodians (U-H)** | Applicable Government Linux compute and supporting-service placement/support references; demonstrated DNS control, approved exact bare DNS/matching TLS identity and separate TLS-key custody; actual direct ASGI TLS, exact Host and complete injected-header path; protected mounts, durable exclusive filesystem and lifecycle/no-authority-serving-restart enforcement. Support documentation and later exact-target proof are separate requirements; neither is supplied. |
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
Writer integration and ontology population also remain blocked.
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

Actual **TLS ≥1.2 terminates directly at the ASGI server**, with actual HTTPS
scheme and the **exact bare protected Host** matching the approved TLS identity.
`Boundary._prepare` retains exact-Host, duplicate/header-bound and forbidden-header
checks. No aliases, port suffixes, Host/scheme rewrites, forwarded/proxy/platform
identity trust, opportunistic header stripping or proxy TLS-termination
substitute is allowed.

The approved
[§6.4 hosting matrix](adr/0008-authority-witness-runtime.md#64-hosting-decision-matrix-and-amendment-boundary)
selects the Government Linux VM design in place of the original unresolved
App Service candidate. Microsoft's public
[App Service documentation, “Detect HTTPS session”](https://learn.microsoft.com/en-us/azure/app-service/configure-custom-container#detect-https-session)
describes front-end TLS termination with TLS not reaching the app; that path
does not satisfy direct ASGI TLS. Linux App Service or a custom domain alone
does not fix it. This is topology rationale, not an exhaustive platform
impossibility claim or Government VM/network/feature support proof.

Applicable Government support and later exact-target TLS/Host/complete-header,
mount, persistence and lifecycle proof remain separate blockers. A VM,
capacity-one setting or local latch establishes none of them. Maintenance,
reboot, backup/clone/restore or process death must never reopen authority:
cross-host single-use exclusion, independent idle/death/uncertain-cleanup
ingress fencing and no authority-serving restart/failover remain mandatory.
Unsupported requirements stop the candidate and return for a specific reviewed
decision, not a workaround. Design acceptance authorizes no provisioning,
credential mounts, deployment, launch, genesis, retry/refund/latch reset or
idle-head recovery.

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
| `invalid-arguments` / `invalid-configuration` | Use only the documented grammar and ADR envelope. Unknown fields/modes and malformed files are not ignored. Hostname eligibility now uses the strict DNS rules above, including intentional rejection of invalid legacy labels; no normalization, regex/pin/Host rewrite or grandfathering workaround. |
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
