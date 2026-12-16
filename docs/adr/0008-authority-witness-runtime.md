# ADR 0008: Separate witness runtime and fail-closed launch boundary

**Date:** 2026-12-15
**Status:** Initial ADR APPROVED by independent Planner review (recorded in
`docs/plan.md`); this CA-bundle bound/outbound-trust clarification amendment is
APPROVED by independent Planner review at 2026-12-15 15:58:30Z, not self-approved.
Approval evidence: prior session `2cfa0fbd-6d49-4ef2-bf21-a1b0edf09f7a`,
`events.jsonl` line 6431, Planner `e982cc53-c8c9-4359-8278-10c5d1f693ef`,
event `49973d4d-304f-47c9-a126-7a09fbbb36f5`.
Offline implementation/build/test design only, not deployment or launch approval.

**WR-I §6 addendum — 2026-12-15: APPROVED for design documentation only.**
Independent Planner `a59b5137` returned APPROVED with no findings, relayed by
the delivery lead; this records independent review, not author self-approval.
The prior approval and amendment provenance above remain historical approvals
of their existing scope, not approval of §6. The user separately authorized
this design-only authoring after independent approval of the WR-I plan.
No production integration or hosting capability is selected or qualified here.

**2026-12-15 Linux VM/DNS amendment — APPROVED, DESIGN DOCUMENTATION ONLY.**
Independent Planner `0c38b6a2` returned APPROVED with no findings, as relayed
in the review handoff; not author self-approval.
The user's Linux design direction is reflected in §§2, 5 and 6 below, with the
proposed hosting/identity delta centered on §6.4 and aligned to ADR 0006/API
§17.2. The original ADR and WR-I approvals above do not approve this amendment.
No actual target or production trust mechanism is selected or qualified.

**2026-12-15 §6.4 witness VM infrastructure-design amendment — APPROVED,
DESIGN DOCUMENTATION ONLY.**
Independent Planner `f3526ed9` returned APPROVED with no findings, as relayed
in the review handoff; not author self-approval.
The separately authored infrastructure-design plan received independent
Architect APPROVED before this authoring. Earlier approvals retain only their
recorded scopes and do not approve this new subsection. This is proposed
design documentation, not IaC, provisioning, mechanism selection or permission
to operate.

**2026-12-15 §6.4 initial Linux administrator provisioning exception —
APPROVED, DESIGN/INTERFACE ONLY.**
Independent Planner `8d6264c8` APPROVED the user-authorized narrow
generalized-image, externally approved administrator username/one SSH
public-key interface, as relayed by the user. This records supplied independent
review, not author self-approval; earlier approvals retain their original
scopes. No actual administrator, key, image or target is selected, and neither
implementation nor provisioning is performed here.

## Context

The witness-package checkpoint atop `docs/plan.md` requests a real executable
distribution, not a mock preparation library. Empty denied resource shells
are not an authorized service. ADRs 0006–0007 and API contract §17 still govern;
the historical “no service is provisioned” wording in §17 is not a statement
that the subsequently reported empty shells are absent.

Inspected actual `ontology/authority_foundation/{api,config,contracts,custody,
provider,transports,verification,__init__}.py`, `ontology/pyproject.toml`,
`ontology/uv.lock`, the authority README/contracts and witness Bicep module.
`api.create_app` is a default-off factory, not an entry point.
`Provider.start()` checks the root/genesis pin and claims `StartupGate`, but
does not check the clock, audit or continuing custody before marking active.
The enabled lifespan calls start before its try/finally: failure there does
not invoke `Provider.stop()`. `FileAudit` owns no persistent open descriptor;
each append closes its file and directory descriptors after fsync.

`Session` constructs request-owned HTTP clients; opening it obtains real
Government tokens, connects delegated ODBC and constructs Blob/Vault clients.
`authenticate` uses pinned human JWT keys, with no discovery. Five distinct
cryptographic identities are checked across checkpoint, two approval keys
and two certificate clients; human issuer keys are additional verification
material. Neither those pins nor a successful local hash comparison proves
independent approval, current signing-key acceptability or launch authority.

There are no production custody/qualified-time implementations behind the
existing callback signatures. `Tokens.token` uses `time.time()`, Blob dates use
`datetime.now()`, PyJWT validates lifetime using system UTC, and TLS also depends
on system time. An unrelated injected clock alone cannot qualify those uses.
`Boundary` requires actual ASGI HTTPS and the exact bare protected Host, and
rejects forwarded/original/identity headers. An ordinary App Service
TLS-terminated HTTP backend does not meet that contract.

## Options

1. Reuse the hosted image, App Service Python startup/build automation or a
   source-only ZIP with undeclared dependencies: rejected; unrelated code,
   implicit provisioning and incompatible proxy/startup assumptions.
2. Introduce a dedicated container now: possible later, but does not solve
   external custody, persistent exclusion or App Service TLS termination.
   No qualified base/native-runtime inventory is supplied; a second artifact
   format is unnecessary for this offline checkpoint.
3. Explicit allowlisted Python ZIP application, locked preprovisioned native/
   Python runtime, real assembly and direct-TLS launch path, refusing absent
   trusted integration: selected. This is deployable application packaging,
   **not** a self-contained OS image or approved App Service deployment.
4. Signed local permits, configured clock error, always-true callbacks or a
   new cloud custody service: rejected. The former counterfeit external trust;
   the latter expands scope instead of selecting the missing integration.

## Decision

### 1. Artifact and dependency boundary

Keep the ontology uv project virtual (`package=false`). Implement only the
separate `ontology/authority_runtime/` assembly/launcher/build support.
The one application artifact is `authority-witness.pyz`, extracted/usable
outside the checkout without `sys.path` edits or imports of `ontology`.
ZIP root inventory is exactly:

- `__main__.py`: inert-until-invoked entry shim to `authority_runtime.__main__`;
- `authority_runtime/{__init__,__main__,config,assembly,custody,launcher}.py`;
- `authority_foundation/{__init__,api,config,contracts,custody,provider,
  transports,verification}.py`.

The source `authority_runtime/build.py` stages that explicit inventory; it is
not shipped as a runtime capability. No recursive repository copy/upload.
Exclude `journal.sql` (separate unexecuted installation artifact), tests,
bytecode, `.git`, `.local`, ignored configurations, keys, credentials, web,
hosted/local APIs, I2 and infrastructure. Missing/extra/symlinked source input
fails the build. Do not silently package dirty bytes as a reported merge SHA.

Sibling release files are a hash-locked `requirements-runtime.txt`, safe
`build-manifest.json`, synthetic path-only `deployment.example.json`, and
runtime prerequisite/blocked-launch documentation. Hashes cover the exact
source/archive/dependency and build-recipe bytes; no actual config/private
paths appear. Hashes are reproducibility evidence, not independent approval.
Retained build identity must bind this actual release, including dependency
and native-runtime profile, rather than only a source branch.

Select CPython **3.13, Linux x86-64** for this first artifact. A separately
preprovisioned runtime must provide the exact recorded Python patch level,
unixODBC, Microsoft ODBC Driver 18, native shared-library closure and approved
CA bundle. Record concrete versions/hashes in the build's runtime profile;
unprovided profile/cached artifacts block validation, never trigger downloads.
This ADR does not claim another architecture/OS or App Service built-in Python
stack works. The ZIP contains Python application code, not native extensions.

Add a bounded `authority-runtime` optional dependency for uvicorn; retain
`authority-foundation` dependencies and the existing separate `api` extra.
Generate the runtime manifest from the selected locked dependency closure of
authority-foundation plus uvicorn, with exact versions and permitted artifact
hashes, not copied version ranges or the entire multi-extra lock environment.
Current lock contains uvicorn **0.56.0**; any selected-version change requires
normal manifest/lock review. Native wheels/dependencies are preprovisioned from
approved cached artifacts under hashes, outside application startup. Neither
build nor runtime may contact an index, resolve/install on launch, or compile
missing native prerequisites opportunistically. No Azure SDK/default identity
chain is needed by these REST transports.

### 2. Protected file configuration (not HTTP)

The only serving CLI grammar is `authority-witness.pyz --config ABSOLUTE_FILE`.
`--help`/version do not read configuration, import the server/native clients,
acquire authority or open sockets. No ASGI import-string serving escape hatch,
environment config, positional secrets, CLI overrides or automatic mode.
Configuration design lives here; no public API contract amendment is needed.

Pydantic-style schema, all records strict and extra-forbid:

```text
FileRef = {path: AbsolutePath[1..1024]}
PublicRef = {reference: Id, pem: FileRef, sha256: Hash}
ClientFiles = {tenant_id: UUID, client_id: UUID,
               certificate: FileRef, private_key: FileRef,
               certificate_sha256: Hash}
DeploymentV1 = {
  format: "authority-witness-deployment-1",
  mode: "genesis" | "established",
  root_manifest: FileRef, retained_root_hash: FileRef,
  signing_public_key: PublicRef,
  approval_public_keys: {
    "security-approver": PublicRef, "records-approver": PublicRef},
  human_signing_keys: list[{kid: ASCII[1..128], pem: FileRef,
                            sha256: Hash}, min=1, max=16],
  obo_client: ClientFiles, witness_client: ClientFiles,
  retained_genesis: FileRef | null,
  latch: AbsolutePath, audit: AbsolutePath,
  tls: {certificate_chain: FileRef, private_key: FileRef,
        ca_bundle: FileRef, certificate_der_sha256: Hash,
        bind_ip: IPv4Literal, port: StrictInt[1024..65535]},
  trust_adapter: "platform-custody-v1"
}
```

`platform-custody-v1` is a **reserved integration identifier, not an existing
adapter or evidence of platform support**. Until §4's decision is supplied
and reviewed, CLI serving rejects it as `trusted-integration-unavailable`.
There is no "mock", "none", plugin path, Python import name or selectable
fallback. Tests may inject typed doubles through non-CLI Python seams only;
none are distributed.

Read UTF-8 JSON with duplicate-key/nonfinite-number rejection: envelope and
root each <=64 KiB, depth <=12, arrays <=128, strings <=1024. Individual
PEM/key/certificate inputs, including the TLS certificate chain, remain
<=64 KiB each. Only the multi-certificate CA bundle (`tls.ca_bundle` and the
runtime CA-bundle input compared against it) has a <=512 KiB (524,288-byte)
per-read cap; all protected input reads remain <=2 MiB aggregate, including
both bundle reads and any repeated reads. All other protected-read limits and
file protections remain unchanged.

The independent CodeReviewer reports the locked certifi 2026.11.20 CA bundle
is 223,646 bytes: the former blanket 64 KiB PEM cap cannot admit its exact
bytes. Keeping that cap is therefore rejected; an unbounded bundle or a global
cap increase is unnecessary. The selected finite 512 KiB cap admits that
multi-certificate bundle with more than twice its reported size in capacity,
while retaining the total 2 MiB bound. This is a proposed loader-bound
correction, not evidence that implementation or an actual runtime trust
profile has passed. Never trim, normalize or substitute CA bytes to fit;
oversize inputs fail closed, and future growth beyond the cap needs review.

The retained root hash file
contains exactly the lowercase 64-hex digest plus optional final LF, using
the existing `digest("root", manifest)` domain, not an ordinary JSON file hash.
Use existing Policy/Id/Hash/UUID/time validators and the exhaustive
`Root.check()` pin comparisons. Closed deployment root fields are exactly the
current root-pin dictionary plus `retained_build` and `custody_approval_ref`;
do not invent a second catalog/permission schema or accept unknown root fields.

**2026-12-15 current-source alignment — pending independent Planner review:**
`ontology/authority_foundation/config.py:Root.check()` now accepts API §17.2's
approved strict exact DNS grammar for `api_host`, retaining the exact
unmodified manifest pin and root-hash checks. The former
`[a-z0-9-]+\.azurewebsites\.us` restriction is historical. The separately
implemented offline validator change does not establish approval/control of
any DNS identity, Government placement, TLS/Host qualification or deployment.
No root/config/schema/binding/loader change is made by this source-trace update.

Construct Root scalar/policy fields from those manifest pins; load public
keys and client credentials from the file records and compare every reference/
fingerprint/tenant/client against that same manifest. Public/human fingerprints
hash the exact PEM bytes; certificate pins hash DER, as existing checks do.
No PEM normalization to repair mismatches. Human kids are unique and the
complete supplied key set must equal the manifest set. Established requires
externally retained canonical genesis checkpoint bytes, matching independently
retained custody binding, root/epoch and valid signature/hash; pass its hash to
`retained_genesis_checkpoint_hash`. Genesis requires null here, not a generated
pin. No root/approval signature is generated, and local files never approve
themselves. Custody authenticates the bindings in §4.

File names are not URLs. Require absolute paths, no `..`, symlinks in any
component, devices/FIFOs/sockets or hard-linked regular input files. Open via
no-follow directory-relative traversal, inspect ownership/type/mode/inode and
bounded stable reads on held descriptors, reject replacement/size changes.
Protected directories must be preprovisioned, owned by root or the dedicated
runtime UID and not group/world writable. Input files are read-only to runtime;
only root/runtime UID may own them, no group/world write; private keys must
be 0400/0600 with no group/other access. Approval private keys and checkpoint
signing private keys never enter this package/process. The two client private
keys are separately mounted PKCS#8 PEM with no password, matching the existing
loader; at-rest/mount protection belongs to credential custody, not env passwords.
TLS is a third, separate credential, never generated or reused as an OBO,
witness or approval credential. Verify chain, exact api_host SAN, validity,
fingerprint and matching key before bind. Do not log paths/PEM/values.

Latch/audit are distinct paths outside protected input/build trees and cannot
alias each other or any input. Their pre-existing parents must have dedicated
0700 ownership and qualified durable exclusive filesystem semantics.
Audit is a preprovisioned single-link 0600 regular file; latch must be absent,
but absence is not launch permission. Runtime never creates parent directories,
replaces files, rotates/truncates audit or removes/reset latches. Secure parent
custody must continue after validation: `FileAudit`/`StartupGate` reopen paths,
so preflight alone does not defeat later parent substitution.

### 3. Real assembly, startup and cleanup

Proposed implementation signatures (not existing interfaces):

```text
config.load(path: Path) -> ValidatedDeployment
assembly.assemble(config: ValidatedDeployment, *,
                  trust: TrustedRuntime) -> RuntimeAssembly
launcher.main(argv: Sequence[str]) -> int
```

`ValidatedDeployment` contains detached checked file bytes, Root, explicit mode,
paths and TLS settings; no callable/import strings. `RuntimeAssembly` owns Root,
FileAudit, StartupGate, Provider and the enabled factory result. Wire exactly:
`StartupGate(latch, trust.authorize_launch, trust.custody_current,
trust.retain_genesis)` and `Provider(root=..., clock=trust.clock,
startup_gate=..., audit=FileAudit(audit_path), mode=config.mode)`.
Retain default **real** `Session` and `authenticate`; never install FastAPI
dependency overrides in production. `create_app(enabled=True, provider=...)`
is the sole administrative app. Trust closures bind the exact checked
deployment/build/root/process identity, not only a file path or caller boolean.

Assembly/file validation constructs no Session, HTTP client, token, ODBC
connection or socket. All imports, package build, help and version are
side-effect-free with respect to config/credentials, disk mutations and
network/native connections. Importing installed dependency definitions is not
permission to probe endpoints. Trust preparation is explicit at launch and
must use only the separately reviewed mechanism, not hidden discovery.

Startup order: validate files/runtime profile and Root; obtain/validate trusted
bindings and qualified system-clock coverage; preflight append/fsync FileAudit
using its existing five-field diagnostic shape with safe UUIDs/fixed startup
stage/count; validate TLS; then enter the enabled app lifespan exactly once.
`authorize_launch` atomically consumes external launch permission; provider
start claims/fsyncs the local persistent latch. After claim, verify current
custody and Budget/window before opening a listener. No socket activation,
prebound listener, startup API request, genesis seeding or SQL DDL.
File preflight cannot substitute for these lifespan checks.

The launcher must own an outer finally around lifespan **startup as well as
shutdown**, invoking `Provider.stop()` if start/claim partially fails.
Always suppress ready output and return nonzero on any failed gate, lifespan,
bind or TLS initialization, even if uvicorn would otherwise return normally.
Local exit classes: 2 invalid config/arguments, 3 missing prerequisites or
trusted integration, 4 refused/uncertain launch or runtime quarantine.
Diagnostics are fixed redacted codes only; no raw validation/OS/ASGI tracebacks.

Use programmatic uvicorn Server, not its environment-driven CLI: one process/
worker, asyncio+h11, lifespan on, reload off, proxy headers off, no trusted
forwarded IPs, access log off and no default exception/startup log handlers.
Fix WebSocket handling off, keep-alive 0, listen backlog 1, h11 incomplete-event
bound 32768 and graceful shutdown bound 60 seconds. Boundary retains body/header,
single-inflight, downstream and total request bounds; server settings cannot
weaken them. No parent worker supervisor, retry loop or automatic restart.

Shutdown closes admission/listener, lets the existing bounded request cleanup
run, and stops/quarantines the provider. Preserve provider cleanup-before-release,
head-close, native-connection ownership and ASGI delivery-quarantine behavior.
No launcher cleanup CAS, retry, compensating deletion, token reuse or forced
native-success claim. `FileAudit` has no close method to invent. Its failure
blocks startup/success; it is not external retention. After uncertain native
closure, do not claim clean process termination; external custody keeps ingress
closed and recovery blocked. Process death, bind failure after claim, cancellation
or normal shutdown never refunds the consumed external launch/local latch.

### 4. Missing external-trust decision: finite interfaces, not an authority service

`authority_runtime/custody.py` defines these non-request Python seams:

```text
TrustedRuntime.prepare(binding: LaunchBinding) -> None
TrustedRuntime.authorize_launch() -> bool
TrustedRuntime.custody_current() -> bool
TrustedRuntime.clock() -> tuple[UTC datetime, maximum_error_seconds]
async TrustedRuntime.retain_genesis(checkpoint: bytes) -> bool
TrustedRuntime.close() -> None
```

`LaunchBinding` binds actual build/runtime-profile/envelope hashes, root/epoch,
explicit mode, retained genesis if any, every verification/certificate pin,
TLS identity and persistent state identity to the exact process launch.
The methods adapt to the existing StartupGate/Budget signatures. Their return
types are compatibility surfaces, **not definitions of authentic evidence**:

- `prepare` must authenticate independently retained root/build/approval/key
  bindings and the current complete human issuer key set, including revocation/
  rollback protection. It must qualify the selected credential/TLS mounts,
  state storage, platform exclusion and clock. A self-signed local statement,
  hash match, timestamp or operator-configured `accepted=true` cannot do this.
- `authorize_launch` must consume a nonreplayable authorization for this binding
  exactly once under protected durable exclusion across hosts, clones,
  restores and process deaths, before the local latch. Lost acknowledgement or
  local latch failure consumes/quarantines, not retries. Local O_EXCL is only
  defense in depth, not the cross-host exclusion authority.
- `custody_current` must re-evaluate continuing root/build/role/key/certificate/
  launch/storage/clock protections at every existing Budget call. Current key
  acceptability means both the complete pinned human JWT set remains approved
  and the exact-version checkpoint/approval keys remain approved, not merely
  that an old signature verifies. Bind authenticated evidence to this launch,
  reject stale/replayed/substituted observations, and fail closed on unavailable/
  changed evidence. Never hot-replace keys/root or auto-restart to rotate them.
- `clock` must provide measured qualified UTC uncertainty <=1s, detect loss of
  synchronization/steps and cover the OS clock actually used by PyJWT, token
  assertions, Blob dates, certificate and TLS checks throughout their use.
  Configuring an error of zero or using file age is not qualification. If the
  selected mechanism cannot qualify system-clock uses, return for a narrow
  internal time-injection design; no monkeypatch or disabling JWT lifetime.
- `retain_genesis` authenticates independent durable retention of the exact
  canonical checkpoint/root binding outside both SQL restore domains before
  returning true, while the provider head is busy. A timeout/lost or unverifiable
  acknowledgement returns failure/uncertainty; no local audit/file/Blob-write
  acknowledgement is promoted into independent retention.

Synchronous custody/time methods must complete from qualified local platform
interfaces within a fixed <=1s call bound, without blocking network discovery
inside Budget. Asynchronous retention shares the existing request deadline,
with no retries. Failure/staleness never becomes a warning. A continuing monitor
must close admission/quarantine on trust loss or provider quarantine while
idle as well as in requests; it may check only custody/time, never poll journal
SQL with a workload identity. `close` disposes integration resources, never
releases launch exclusion or authorizes recovery.

**Blocking selection, not delegated implementation guesswork:** Security/
Records/Operations must name the existing independently controlled custody
mechanism, authenticated local interface, exact evidence/binding/revocation
semantics, external exclusion/ingress enforcement and retention acknowledgement;
platform/time owners must name the qualified system-clock mechanism. No such
mechanism/channel is defined in the inspected source. This ADR does **not**
invent a socket protocol, signer, new cloud control plane, local permit issuer
or organizational service to supply it. These choices require a short reviewed
integration addendum before any production adapter is registered. Interface
stubs must raise unavailable, never return success.

### 5. TLS, Government transports and historical App Service blocker

The implemented launch path uses **direct TLS at the ASGI server**, TLS >=1.2,
with a separately approved file-mounted certificate/key and exact
`Root.api_host` Host (no port suffix). No scheme rewriting or forwarded-header
trust. No CORS/browser Origin, cookies or platform-asserted identities.
Human bearer validation and journal OBO remain mandatory after TLS.

Outbound HTTP must be effectively independent of environment trust overrides,
with retries=0, no redirects and
certificate/hostname validation against the approved runtime CA trust.
The inspected HTTPX client sets `trust_env=False`, but its explicitly supplied
`AsyncHTTPTransport(retries=0)` retains its own default `trust_env=True`;
the client flag alone is not proof of actual outbound trust. Without changing
that transport/wire contract, runtime must fail closed if either
`SSL_CERT_FILE` or `SSL_CERT_DIR` is present (including an empty value), before
launch and at every continuing-custody check. Never auto-remove, rewrite or
honor those variables. This is a required invariant, not a claim that the
Backend author's separately implemented guard has passed independent review.
ODBC remains Driver 18, Encrypt=yes, TrustServerCertificate=no,
ConnectRetryCount=0. Preserve exact Government Entra/SQL/Blob/Vault endpoints
and existing scopes, including the shared Storage audience; no endpoint/proxy/
credential env overrides, interception bypass or commercial fallback. Fixed
system CA provisioning is allowed only as independently approved runtime
material; do not assume envelope `ca_bundle` configures HTTPX/ODBC. Compare it
to the runtime's actual outbound trust profile; a different trust configuration
needs explicit transport integration review. Exact CA-file equality is necessary
for this assembly but does not alone prove the trust actually used by HTTPX
or ODBC; that remains an independent runtime qualification requirement.

Direct TLS is not claimed to work through the existing App Service ingress:
HTTP backend scheme or injected forbidden headers will be rejected. Do not
strip them opportunistically or set scope.scheme="https". The historical
`*.azurewebsites.us` restriction in Root.check has been replaced by the
approved strict exact DNS grammar; §2 records the current source trace.
No alternate host/domain is silently authorized by syntax acceptance.

**2026-12-15 design-approved amendment:** §6.4 selects the dedicated Government Linux
VM design direction in place of the original unresolved App Service candidate,
with one independently approved protected-root-pinned bare DNS identity.
This changes proposed topology/identity eligibility, not `Boundary` or the
TLS/authentication rules above. The later offline Root.check-only grammar
implementation is recorded in §2; it does not implement a VM deployment.
Actual support, exact-target TLS/Host/header behavior and persistent exclusion/
no-authority-serving-restart remain unqualified. A VM or capacity-one setting
is insufficient. This is not permission to implement, provision, alter Bicep,
mount credentials, start a service or inspect live configuration.

### 6. WR-I trusted-integration / hosting addendum — design approved, operationally blocked

#### Context, options and decision

This addendum fulfills WR-I-A/V in the current [plan](../plan.md). It describes
the missing integration contract around the finite seams in §4, not a new
authority service, adapter implementation or operational procedure. The
runtime guide remains an operator/status guide, not another schema. No owner
responses, protected records, live observations or platform support findings
were obtained in this authoring session.

Options considered:

1. **Keep §§4–5 intact and map existing independent mechanisms, or record
   blocking gaps.** Selected for this design document. It preserves the
   boundary but may yield no implementable integration; that is preferable to
   manufacturing trust.
2. **Assume App Service direct TLS/persistence works, or treat local signatures,
   hashes, a configured clock error or a latch as external custody.** Rejected:
   neither source inspection nor resource-shell creation establishes those
   guarantees.
3. **Request a separately reviewed transport/hosting or internal-time
   amendment if existing mechanisms cannot meet the boundary.** Unselected
   in the original WR-I addendum. The dated design-approved amendment in §6.4 now
   proposes a Linux VM/DNS replacement only; no proxy trust, time provider
   or protocol change is selected.

**Decision:** deliver a blocked integration design with explicit owner inputs
and later acceptance gates. `platform-custody-v1` remains reserved/unavailable.
The original WR-I decision left all rules in §§1–5, ADR 0006 and API contract
§17 unchanged. The dated design-approved amendment changes only proposed witness
hosting/identity eligibility as traced in §6.4; every other rule remains.
Review of the original addendum approved documentation only; every operational
gate stays closed.

#### 6.1 Fact, attestation, option and unresolved-decision register

Classification is per claim, not per document:

- **V — verified repository fact:** established by read-only source/document
  inspection only; not a runtime observation or independent trust proof.
- **A — owner-attested but unqualified:** an identified owner supplies a
  non-sensitive description/reference; exact-target qualification remains
  outstanding. No external-mechanism owner attestation has been supplied here.
- **P — proposed option/acceptance obligation:** not implemented or proven by
  its inclusion here.
- **U — unresolved:** required owner, mechanism, applicability or proof missing.
  Silence is not an attestation; placeholders do not authorize a default.

Owner labels below are requested responsibilities, **not named appointments,
verified role separation or new grants**. Source references identify ordinary
repository contracts, not protected evidence locations.

| ID / class | Claim and applicability | Responsible owner / non-sensitive source | Remaining qualification or gap |
|---|---|---|---|
| V1 / V | The production adapter selector always refuses; typed test seams do not register a production implementation. Applies to current CLI. | Runtime maintainer; `ontology/authority_runtime/custody.py:production_adapter`, `launcher.py:main`; runtime guide “What exists”. | Static behavior only; no CLI execution or release qualification performed. |
| V2 / V | Binding construction, continuing checks and direct-TLS launch path exist in repository source. | Runtime maintainer; `custody.py:LaunchBinding`, `assembly.py:assemble/RuntimeAssembly`, `launcher.py:LifespanGuard/_serve`; §§3–5. | No real custody, TLS handshake, native cleanup, scheduling bound or hosting proof follows. |
| V3 / V | `Boundary` requires actual HTTPS/exact Host and rejects the header families in §6.4. | Foundation maintainer; `ontology/authority_foundation/api.py:Boundary._prepare`; §5 and API §17.7. | No platform header-path observation or compatibility established. |
| V4 / V | The retained guide reports synthetic construction, historical tests and an aarch64 observation, not selected x86-64 qualification or package completeness. | Release/documentation owners; `docs/authority-runtime.md`, “Retained evidence boundary”. | The record itself was not opened; no new result, build or evidence reconciliation claimed. User-reported PR #82/#81 status remains a reported baseline, not verified ancestry/deployment. |
| U-S / U | Authenticated independent custody, current keys and credential/mount control for every launch and continuing check. | Security Authority and signing/credential custodians, names not supplied; §4; ADR 0006; API §17.3. | Existing mechanism, authenticated local interface, approval provenance, exclusions, freshness/revocation/replay rules and timing all absent. |
| U-R / U | Independent durable genesis retention and current non-rollback records protection. | Records/Recovery and immutable-record custodians, names not supplied; §4; API §§17.2, 17.5, 17.8. | Independent acknowledgement mechanism, interval/holds/residency and custody facts absent; full immutable inventory remains an AF3 gate. |
| U-O / U | Durable cross-host single-use consumption, one active launch, persistent state custody and independent ingress quarantine. | Operations and platform owners, names not supplied; §§3–5; API §§17.5–17.6. | No existing exclusion/fencing mechanism, lost-ack handling or process-death enforcement supplied. |
| U-H / U | Supported Government Linux VM TLS/Host/header, mounts, storage and lifecycle path under the design-approved amendment. | Government hosting/platform owners, names not supplied; §§5, 6.4; API §17.2. | Applicable Government compute/supporting-service references, DNS control/approved matching TLS identity and exact-target proof absent. Direct TLS, persistence and lifecycle compatibility remain unverified. |
| U-T / U | Qualified SYSTEM UTC for every actual time consumer, local bounded calls and timely trust-loss detection. | Platform/time owners with Security, names not supplied; §4; `assembly.py:RuntimeAssembly.clock`; API §17.4. | Mechanism, uncertainty measurement, step/staleness detection, validity intervals and latency enforcement absent. |
| U-N / U | Exact CPython 3.13 Linux x86-64, Python/native Driver 18 closure and effective HTTPX/ODBC CA trust. | Release/native-runtime owners with platform and Security; §§1, 5; runtime guide prerequisites. | No observed qualified target profile/cache/native reconciliation; CA equality is insufficient. |
| P1 / P | Retain the existing boundary and stop on any U entry; later acceptance scenarios are §6.5. | Architect authored; independent Planner `a59b5137` approved design documentation; current WR-I plan. | Independent Planner `a59b5137` returned APPROVED with no findings, relayed by the delivery lead; no scenario has run. |
| P2 / P | User-selected Government Linux VM design direction and one independently approved exact bare DNS identity; no trust weakening. | User/design owners; dated ADR 0006 amendment, API §§17.2–17.3/17.7–17.8 and §6.4 here. | Independent Planner `0c38b6a2` APPROVED with no findings, DESIGN DOCUMENTATION ONLY. Root.check now implements the approved strict DNS grammar, not hosting or identity qualification; every U entry remains open. |

For each future owner response, record only a safe owner designation, source
reference, assertion date/validity, applicable platform/runtime scope, claimed
control, independence/exclusions and still-required qualification. Change U to
A only for the specific attested claim, never to V/qualified by assertion.
Do not copy protected bindings, principals, key material, endpoints, evidence
contents or configuration paths into this ADR. Non-sensitive references do
not confer permission to retrieve their underlying records.

#### 6.2 Components, bindings and finite trusted-seam map

Logical data flow, **not a selected transport**:

```text
independent Security / Records / Operations / platform controls (all U)
          -> authenticated local observations (mechanism unresolved)
          -> TrustedRuntime bound to one checked LaunchBinding
          -> StartupGate / Budget / idle monitor / retention callback
human bearer -> unchanged Boundary/authentication -> human OBO journal routines
          -> unchanged complete SQL/immutable/head proof and disclosure gates
```

Independent retention and external ingress/exclusion enforcement are outside
the runtime's self-approval domain. The witness-only client remains limited to
the existing Blob/Key Vault data plane; it does not become a custody authority,
human identity, SQL credential or background currentness checker. Existing
immutable-ledger proof and independent genesis retention are separate duties.

The binding is server-owned and immutable for this assembly. Source
`custody.py:LaunchBinding` and `assembly.py:assemble` provide these fields;
they are **not** a new JSON/HTTP schema:

| Existing binding material | What external custody must authenticate, not merely compare locally |
|---|---|
| `release` (`build_hash`, `archive_hash`, `dependency_hash`, `runtime_profile_hash`, `profile`) | Approval of the exact actual release and independently reconciled Python/native/CA profile. The manifest-byte `build_hash` and reported inventory are not signed approval by themselves. |
| `envelope_hash`, `root_hash`, `epoch`, `mode`, `retained_genesis_hash` | Independently approved complete protected configuration/root, exact epoch and explicit mode; established mode's canonical retained genesis and root binding. Root pins carry exact resource identities, policy, approvals and operating interval. |
| `verification_pins` | Complete approved human issuer key set; exact-version checkpoint/approval-key acceptability; both distinct client IDs/certificate pins and retained approval/build references. Successful old signature verification does not establish current acceptability. |
| `tls_certificate_hash`, `ca_bundle_hash` | Separate approved TLS identity/matching key and actual effective inbound/outbound trust profile, not a convenient replacement certificate or bundle. |
| `protected_files` | Checked input/directory/state identities, mount provenance and continuing parent protection. Local inode/path metadata does not prove storage durability, cross-host exclusion or restore resistance. |
| `process_id`, `launch_id` | This exact process launch, tied to independently authenticated host/execution and persistent-state scope. PID reuse or a locally generated UUID alone cannot prevent replay across clones/restores. |

No field is request-selectable. Owner-supplied descriptions cannot replace the
runtime binding, silently extend the envelope or hot-swap keys/root/profile.
If the existing interface cannot express an essential authenticated binding,
stop and return for a narrow reviewed design change; do not smuggle it through
an environment value, caller header, plugin or undocumented callback protocol.

| Existing seam / consumers | Required trust input and responsibility (mechanism currently U) | Timing, failure and ownership |
|---|---|---|
| `prepare(binding)` / startup | U-S/O/H/T/N authenticate the entire binding and independent approval/currentness; establish protected credential/state mounts, clock coverage and exclusion/ingress prerequisites. | §4's synchronous local ≤1s obligation applies; no network discovery, launch consumption or request Session. It may acquire only integration-owned observation resources. Partial preparation requires disposal; unavailability refuses before listening. |
| `authorize_launch()` / `StartupGate.claim` | U-O with U-S supplies durable atomic single-use consumption for this binding and enforces one active launch across hosts, clones, restores and process deaths. | ≤1s local call; true only after authenticated durable consumption. False/error/timeout/lost acknowledgement never permits a retry or refund. No later local latch outcome can unconsume it. |
| `custody_current()` / Budget, startup and idle monitoring | U-S/O/H/T/N continuously re-evaluate complete bindings, exact current key acceptability, mount/state protection, exclusion, ingress and clock validity. | ≤1s local call; unavailable/stale/replayed/substituted observations fail closed. No “last good” grace, key refresh, network discovery or workload-identity SQL polling. |
| `clock()` / Budget, credential and TLS checks | U-T authenticates measured SYSTEM UTC and maximum uncertainty ≤1s, covering the actual OS clock used by JWT validation, assertions, Blob dates, certificates and TLS, not just the returned datetime. | ≤1s local call, UTC/finite bound and qualified validity throughout use; steps, stale qualification or unbounded error refuse/quarantine. System-now proximity checks are sanity checks only. |
| `retain_genesis(checkpoint)` / genesis while head busy | U-R authenticates durable retention of the exact canonical checkpoint/root/epoch outside both SQL restore domains, under approved custody and interval. | Async within the unchanged overall request deadline, no retry. True requires authenticated durable acknowledgement for these exact bytes/binding. Timeout/lost/unverifiable acknowledgement stays unknown/fenced even if retention may have happened. |
| `close()` / outer cleanup, including partial startup | U-O/S and integration owner dispose only integration-owned resources after admission closure; platform/Operations retain independent fencing/exclusion. | §4's synchronous bound applies; cleanup exception/overrun/uncertain native closure is not success. Never release consumption/exclusion, reset latch, acknowledge a journal outcome or authorize recovery. |

Freshness is not a chosen numeric TTL here: owners must identify the
authenticated observation source, currentness/revocation frontier, maximum
observation age/validity and bounded propagation/loss-detection interval for
each control. Bind observations to the full launch and protected control
generation; reject rollback, replay, stale acceptance and cross-launch
substitution. Validity must cover the relevant effect/disclosure; an earlier
check is not indefinite authority. If instant revocation/required stage
checks cannot compose with the proposed observation lifetime, that is a
blocker, not permission to invent a grace period.

All synchronous bounds are obligations on the actual local mechanism and
scheduling, not proof provided by elapsed-time checks after a callback
returns. Source `assembly.py:bounded` detects late returns but cannot interrupt
a blocked call; `prepare`/`close` are not wrapped by that helper. The idle
watch's 0.25s sleep is not a guaranteed wall-clock quarantine bound under a
blocked event loop/process. Owners must specify and later qualify enforceable
call bounds and independent ingress-loss enforcement; no implementation fix
or numeric monitoring SLA is selected here. Retention and request/native
cleanup keep the existing ≤15s downstream/≤60s total bounds in API §17.4.

Runtime owns provider/admission/listeners and integration-resource disposal;
each request owns its real Session/tokens/native connections. External owners
retain state-parent protection, durable exclusion, custody/currentness and
ingress fencing beyond process lifetime. No resource ownership transfer can
turn `close()` or process exit into permission to reopen.

#### 6.3 Startup, continuing custody, loss and shutdown sequences

These are required sequences for a future reviewed integration, **not launch
instructions or claims that the currently unavailable CLI can serve**.

1. **Initial deny / configuration:** external ingress stays closed. Validate
   §§1–2 protected files, exact release/profile and Root without request
   Sessions, tokens or native connections. Current production adapter refusal
   occurs after configuration and before assembly/audit/latch/listener. No
   synthetic trust is substituted to pass it.
2. **Prepare / preflight:** only after separately approved registration,
   construct the bound assembly; authenticate §6.2 custody and qualified system
   time, check continuing protection and approved windows. Preflight bounded
   audit append/fsync, then validate separate TLS material. Any missing fact,
   stale key/time, mount/CA mismatch or audit failure stops before listener;
   dispose partially acquired integration resources without changing state
   into an approved/reusable launch.
3. **Consume then latch:** enter enabled lifespan once. Recheck custody/time;
   atomically consume external launch permission, then exclusively create,
   write/fsync the persistent local latch and fsync its parent. Lost external
   acknowledgement, latch collision/write/fsync failure, cancellation or death
   after possible consumption leaves consumption uncertain/consumed and
   quarantined. Never try another host/path/UUID to obtain permission again.
4. **Post-claim before listener:** require protected claimed-state identity,
   active/nonquarantined provider, continuing custody, qualified system time
   and Budget/window reserve checks. Only then may listener startup occur.
   Bind/TLS/lifespan failure still consumes the launch. External admission
   cannot open merely because a socket exists; owner enforcement must compose
   with all these gates. A prebound listener/socket-activation path is excluded.
5. **Continuing / request:** idle monitoring and existing per-stage Budget
   checks both remain mandatory. Human bearer validation, current admission,
   per-user certificate-backed OBO and full SQL/immutable/head proof remain
   unchanged. `custody_current()` cannot stand in for journal currentness.
   Missing/replayed custody, key revocation, clock step/staleness, state-parent
   substitution, forbidden environment override or provider quarantine closes
   admission/listeners and invokes independent ingress fencing even when idle.
   No stale result or authority output is permitted on failure.
6. **Genesis retention:** under the unchanged ceremony, retain the exact
   canonical checkpoint independently while the head remains busy, before
   advancing/releasing it or declaring genesis success. Missing/lost retention
   acknowledgement prevents success and leaves uncertainty fenced; an ordinary
   successful Blob create, local audit entry or matching hash is insufficient.
   Established startup never invents or adopts a missing genesis pin.
7. **Shutdown / uncertain delivery:** close admission/listeners, stop/quarantine
   the provider and complete the existing bounded request/native cleanup with
   the head held busy until the protocol's verified release. Retain the outer
   cleanup around partial lifespan startup and signal ownership through
   cleanup. A possibly committed release CAS may leave an idle head; failed
   delivery/uncertain cleanup still requires operational quarantine. Do not
   issue a compensating CAS, repeat a native operation or assert clean closure.
   Integration `close()` disposes observation resources only.
8. **Process death / platform restart / clone / restore:** runtime cleanup
   cannot be relied on. Independent ingress/exclusion/state custody must keep
   authority closed; the persisted consumed authorization/latch cannot be
   rolled back, deleted, refunded or implicitly superseded. No authority-serving
   restart/failover, automatic reauthorization, idle-head recovery or fresh
   state directory is allowed. Independently approved recovery remains a
   separate unavailable ceremony, not a path introduced by this addendum.

#### 6.4 Hosting decision matrix and amendment boundary

**2026-12-15 amendment — independently APPROVED, DESIGN DOCUMENTATION ONLY**
by Planner `0c38b6a2`, with no findings. Replace only
the proposed witness's App Service hosting and suffix eligibility with a
dedicated, separately administered **Azure Government Linux VM** and **one
independently approved exact bare DNS identity pinned in the protected root**.
Linux is selected and remains the default; Windows requires a demonstrated
requirement and new decision. No actual name, region, SKU, principal, resource,
DNS/certificate issuance/control mechanism or supporting-service feature is
selected. Compute and every supporting resource/service must be Government;
commercial fallback is forbidden.

The original WR-I addendum left App Service unresolved. Microsoft's public
[custom-container documentation, “Detect HTTPS session”](https://learn.microsoft.com/en-us/azure/app-service/configure-custom-container#detect-https-session)
describes front-end TLS termination with TLS not reaching the app, incompatible
with unchanged actual ASGI TLS. Merely choosing Linux App Service or a custom
domain does not repair that path. This rationale is neither an exhaustive
platform impossibility claim nor Government VM/network/feature qualification.
Generic Government endpoint, WORM or concurrency references in API §17.2
likewise supply no hosting proof.

No applicable exact-path Government support proof or target observation is
established. The matrix retains separate support and exact-target gates; the
VM is a design direction, not a qualified path or missing external mechanism.

| Concern / owner | Required supported path; support status now | Later exact-target pass condition / stop condition |
|---|---|---|
| TLS termination and ASGI scheme / platform + Security | Actual TLS ≥1.2 terminates at the ASGI server with approved separate file-mounted identity; actual `scope.scheme == "https"`. **U-H: unsupported/unverified as a candidate, not proven impossible or available.** | Pass only with applicable Government hosting support and observed authentic path satisfying §5. Ordinary front-end TLS → backend HTTP, scheme rewriting or inferred HTTPS stops. Re-encrypted proxy paths are not presumed compliant. |
| Exact DNS/Host/TLS identity / platform + Security + DNS/TLS custodians | Demonstrated DNS control and independently approved matching TLS certificate identity for one exact bare protected `Root.api_host`, with separate protected TLS-key custody. A suffix alone proves neither control nor Government placement. **U-H/S; Root.check now enforces the approved strict exact DNS grammar, not control or qualification.** | Exact target path preserves that Host and TLS identity under separately authorized target qualification; offline grammar implementation/testing is not that proof. Missing/unapproved control, TLS-name mismatch, wildcard admission, alias, discovery, request-selected host, added port, internal hostname, duplicate Host or host rewrite workaround stops. |
| Complete ingress/header path / platform + foundation owner | Document every hop and all platform-injected headers, including health/auth/diagnostic paths; none may violate `Boundary`. **U-H; no header inventory supplied.** | Exact-target inventory has no forbidden headers or duplicates; allowed additions convey no authority and fit existing bounds. Unexpected/unknown path stops pending assessment, not opportunistic stripping. |
| Independent ingress fencing / Operations + platform | Fencing survives idle trust loss, event-loop blockage, death and uncertain cleanup; bypass paths excluded. **U-O/H.** | Qualification demonstrates bounded enforcement without relying solely on process cooperation, stale readiness or absent traffic. Health probes cannot bypass auth/gates or trigger genesis. No new health/readiness route is selected. |
| Latch/audit storage and parents / Operations + storage/platform | Qualified durable exclusive filesystem; protected pre-existing parents, fsync/create/exclusion semantics and non-rewind state custody under §§2–4. **U-O/H.** | Exact mount/UID/parent and crash/clone/restore behavior preserves consumption, audit and path identities. Ephemeral storage, shared-write ambiguity, backup rollback or missing durable fsync semantics stops. A persistent mount alone is insufficient. |
| Lifecycle / Operations + platform | One active launch across hosts/slots/clones; no authority-serving restart/failover, reload or supervisor. **U-O/H.** | Recycle, scaling, maintenance, failed bind, deployment swap and restore never reopen authority or issue fresh permission. Capacity-one settings alone do not pass. Unsupported lifecycle enforcement stops. |
| Protected input/TLS/credential mounts / Security + platform | Noncircular, separately controlled mounts, no automatic key generation/replacement and continuing file/parent custody. **U-S/H.** | Exact-target protection and role exclusions hold without exposing material. Two client credentials and separate TLS custody remain distinct; platform-asserted identities are not substituted. |
| Runtime/native/CA/system time / release + platform/time + Security | Exact CPython 3.13 Linux x86-64 patch, locked wheels, unixODBC/Driver 18/native closure and approved effective CA profile; qualified SYSTEM UTC. **U-N/T/H.** | Independently reconcile actual artifacts and trust used by HTTPX/ODBC/TLS and qualify all clock consumers. Synthetic inventories, aarch64 smoke, package import, CA equality or configured uncertainty do not pass. |

For traceability, the existing `Boundary._prepare` forbidden header predicate
is case-insensitive after lowercasing. Exact names: `origin`, `cookie`,
`x-demo-actor`, `forwarded`, `remote-user`, `remote-addr`. Prefix families:
`x-forwarded-`, `x-ms-client-principal`, `x-actor`, `x-user`, `x-identity`,
`x-auth-`, `x-ms-token-`, `x-tenant`, `x-oid`, `x-object-`, `x-principal`,
`x-role`, `x-scope`, `x-client-id`, `x-original-`. Duplicate names are rejected;
total header bytes remain ≤32768. This is a source trace, not a new allowlist:
every injected header still needs classification, and content/media/body/query
checks remain unchanged. No CORS, cookies, browser UI, proxy assertions or
request-provided grants/configuration are added.

If supported hosting cannot meet any row, **stop this candidate** and request
a specific reviewed decision, not a workaround. The design-approved amendment changes
ADR 0006's witness-only option-3 selection and affected consequences, API
§17.2's topology/DNS rule and §17.3's deployment-custodian wording without
changing exclusions. API §17.7 clarifies unchanged transport only; §17.8 adds
explicit DNS/TLS/Government-compute qualification gates. No other provider
component, REST path/method/schema/status/error/audit contract or §2 ontology
API boundary changes.

**Current executable trace:** §2's `Root.check()` now implements the approved
strict exact DNS grammar; the azurewebsites.us-only implementation gap is
historical. The supplied handoff reports the Root.check-only offline change,
11 focused tests PASS in 23.386s and independent CodeReviewer `3925fa6e`
APPROVED code/tests, not author-executed tests or target qualification.
This source alignment authorizes no further regex/root/config/schema,
binding-format, loader, launcher or test changes. No DNS identity/VM is
qualified or deployed, and no production adapter is supplied.
`Boundary._prepare` remains unchanged; actual ASGI TLS ≥1.2 and exact bare
Host are not replaced by proxy termination/re-encryption, forwarded trust,
scheme rewriting or header stripping. Auth/OBO, strict validation, Government
endpoint/scope pins (including the shared Storage audience), no CORS, protected
non-environment configuration, separate secrets custody, redacted fixed-code
logging and fail-closed errors remain §§2–5/API §17.

All LaunchBinding/TrustedRuntime seams, authenticated custody/current-key and
SYSTEM UTC uncertainty/call-bound requirements, consume-before-latch,
post-claim/pre-listener checks, independent cross-host/clone/restore/death
single-use exclusion, idle/death/uncertain-cleanup ingress quarantine, durable
genesis retention outside both SQL restore domains, persistence and no
authority-serving restart/failover survive unchanged. VM maintenance, reboot
or backup cannot refund/reopen authority; local latch, ordinary Blob
acknowledgement, capacity one or idle head supplies none of these guarantees.

##### Witness-only Linux VM infrastructure design — independently approved, design documentation only

**Superseding offline implementation source trace — 2026-12-15.**
The witness-only shell is now implemented in
`infra/bicep/authority/witness.bicep`,
`infra/bicep/authority/modules/witness.bicep` and the resource-free
`infra/bicep/authority/modules/witness-require-valid.bicep`.
The wrapper/module expose the finite reviewed generalized-image/initial
administrator interface, private denied-network shell, all four network/
allocation combinations and separate preserved state attachment. Reference/
Static containment validates only the supplied prefix declaration, not actual
subnet configuration or allocation availability. Optional network/storage
decomposition modules were not added. Ledger/head, their shared guard, hosted
main and historical App Service parameter examples remain unchanged; those
examples/instructions are incompatible with the current witness signature.
Source replacement is not migration, adoption or mutation of live resources.

Independent tester `9137` reports 15 infrastructure tests PASS in 49.164s,
zero skips, compiling eight authority templates plus hosted main offline with
Bicep 0.46.1/Python 3.13.11; all three changed Bicep files lint clean, with
whitespace clean. Independent Code Reviewer `ea35` returned final APPROVED,
no findings, for the three IaC files and tests. These are supplied independent
results, not checks executed by this ADR author, and are separate from the
11-test hostname and historical runtime results. They establish no provisioning,
Government API/region/image/feature support, actual isolation or key custody.
All external trust/time/exclusion/quarantine/retention/native owner gates,
AF3, clean final genesis, runtime launch, writer integration and ontology
population remain blocked. This note supersedes only design-time source/gap
and future-IaC status statements below; decisions and operational gates are
unchanged. Earlier documentation-only handoffs retain their dated scope.

**Context and decision scope.** The approved Linux VM direction needs a
structural resource/interface design to inform a later shell-IaC checkpoint.
At design authorship, the witness Bicep was an App Service shell, not a VM implementation.
This subsection proposes the replacement design only; no resource existence,
effective access, supported Government feature or readiness is established.
All resource types below are candidate declarative responsibilities, subject
to Government support and exact-target gates, not selected API versions.

**Options and tradeoffs.**

1. **Dedicated Linux VM, NIC and restrictive network boundary, separated
   persistent state attachment, no authority bootstrap:** selected structural
   design. It avoids assuming an HTTP platform front end while exposing OS,
   native-runtime, administration and storage obligations that still need
   qualification. One VM is not cross-host exclusion or a high-availability
   authority.
2. **Reuse the historical App Service witness shell:** rejected for the
   proposed VM implementation; its site/plan settings cannot implement direct
   ASGI TLS, VM disk custody or the missing independent mechanisms. Historical
   shell approval is not replacement or migration approval.
3. **Choose a proxy, automatic failover, managed custody/time service or
   certificate bootstrap to complete the infrastructure:** rejected. These
   would change trust or invent mechanisms absent from §§4/6.1. Windows is
   unselected; only demonstrated need and a separate reviewed decision can
   replace the Linux default.

**Proposed resources and ownership.** Ownership denotes responsibilities to
be appointed and verified, not named principals, grants or confirmed custody.
No shared hosted-app deployment identity or application mount is assumed.

| Structural component | Proposed declaration/reference boundary | Responsibility and limit |
|---|---|---|
| Deployment scope | One explicitly supplied Government subscription/resource-group scope under witness deployment custody; reference the approved scope rather than create organizational authority. | Witness Deployment/Head Custodian with Security verifies exclusions under API §17.3. Resource-group separation alone proves no effective-rights separation. |
| Compute | One dedicated `Microsoft.Compute/virtualMachines` candidate, Linux x86-64, exact immutable image/version reference, explicit capacity/SKU and OS-disk profile; no scale set, worker pool or failover peer. | Deployment/host Operations manages the shell. U-N/H still blocks runtime/native/CA qualification; no application installation, launcher invocation or startup configuration is declared. |
| Network attachment | One dedicated NIC, private address attachment and dedicated restrictive NSG; a dedicated witness subnet is preferred within a separately administered network boundary. Existing network/subnet references are an alternative only after effective inherited routes/rules/peering and custody are assessed. | Platform supplies the topology and scope. No implicit public IP, NAT, load balancer, gateway, DNS zone/link, peering or cross-network reachability is created. Shared-subnet constraints may reject the reuse alternative. |
| Durable storage | Explicit OS managed-disk candidate plus a separate prospective durable data-disk attachment for latch/audit state. Existing state-disk reference versus new blank disk declaration is explicit and mutually exclusive. | Operations/storage custody supplies identities and attachment controls. Neither disk class supplies non-rewind or independent exclusion; a blank attachment is not a prepared filesystem or permission to launch. |
| Protected material | External handoff only for protected envelope/root/public verification material, two distinct client credentials and separate TLS material. No secret store, mount extension or population resource is selected. | Security/credential/TLS custodians retain material and continuing mount/parent control. Declaration of the VM confers no read or key-management right. |
| External services | Existing independent ledger/head, journal SQL and pinned signing-key contracts remain outside this replacement design. | Existing custodians retain their exclusions. No new account, journal, signing service, retention service or policy authority is introduced by this shell. |

**Network alternatives, flows and denial.** The initial proposed shell admits
no witness or management ingress. A dedicated NIC NSG must explicitly deny
all inbound traffic, including intra-VNet traffic otherwise admitted by
platform defaults; no default SSH, broad management CIDR, load-balancer probe
exception or authenticated-witness exception is permitted. Later rules must
be higher-priority, narrowly scoped exceptions reviewed under their own
authorization, not defaults hidden behind an “enabled” parameter. No rule
change in this checkpoint is authorized.

The later ingress alternatives are (a) private routed access to the NIC,
preferred for assessment because no public endpoint is required, or (b)
explicitly approved public-address/L4 pass-through access if a demonstrated
need justifies the additional exposure and every path can be qualified.
Neither alternative is selected as an actual target; public resources are
absent from the base shell design. A separately approved management path
must be distinct from witness traffic and fail closed when unspecified.
No bastion, VPN, SSH service, administrative principal or remote-execution
mechanism is selected here. The no-ingress shell is deliberately not yet a
usable remotely administered authority.

Future authorized witness flow is: admitted human client -> fully inventoried
Government network hops -> NIC -> **actual TLS ≥1.2 at the ASGI server** ->
unchanged Boundary/human authentication -> certificate-backed human OBO for
journal routines. L4 alternatives must pass original TLS/HTTP bytes without
TLS termination/re-encryption, PROXY protocol, Host/port/scheme rewriting,
header injection/stripping or forwarded/platform identity trust. The exact
approved protected bare DNS Host and certificate identity remain mandatory;
an internal IP or DNS route is not an alternative Host identity. Every
management, health, diagnostic and data-path hop requires later classification.
No health/readiness route, authentication exemption or probe-triggered launch
is added. Static NSGs/routing are not the independent idle/death/uncertain-
cleanup ingress fence, whose mechanism remains U-O/H.

Outbound intent is also deny-by-default, including implicit intra-network
access; no “allow Internet” or blanket Government-domain rule is admitted.
Later explicit dependency rules may cover only exact protected Government
Entra, journal SQL, ledger/head Blob and signing Vault destinations and
separately approved infrastructure needs such as name resolution. Time
qualification cannot be replaced by simply allowing a time endpoint.
Government service tags, private endpoints, DNS services, address mappings,
platform management channels and NSG effectiveness are not presumed available
or sufficient: the exact dependency inventory, any required exceptions and
enforcement layer must be separately reviewed. If denying implicit/platform
traffic is unenforceable or prevents safe provisioning/management, stop for
a precise decision, not a broad bypass. No environment proxy, endpoint
discovery, credential chain, commercial fallback or background SQL probe is
permitted. This describes required future policy, not deployed isolation.

**Storage and lifecycle.** OS/image storage receives no protected witness
state or private credential payload in this design. The sole admitted public
administrative authentication payload is the initial SSH public key specified
below; generalized image state is not proof of sanitized image contents.
An exact Linux image reference is not
qualification of CPython 3.13's patch level, unixODBC/Driver 18/native closure,
effective CA trust or SYSTEM UTC. No image rollout/build, user-supplied
cloud-init/customData/userData, VM extensions, package download/install,
run-command, socket activation,
service unit, scheduled task or startup script is part of the shell. Ordinary
host power-on/reboot is distinct from authority launch; no bootstrap or
automatic authority-serving start/restart/failover is configured or authorized.
Maintenance and platform recovery cannot refund an earlier launch.

The prospective state disk is distinct from OS, temporary/ephemeral disks,
build trees and protected read-only inputs. Later state preparation must
satisfy §2's separate latch/audit paths, pre-existing dedicated 0700 parents,
preprovisioned single-link 0600 audit file, absent latch and qualified
exclusive creation/fsync/append semantics, with continuing parent custody.
There is no formatting, directory creation, mount population, ownership
change, audit initialization, latch deletion/reset or destructive detach/
replacement procedure here. Runtime UID and actual filesystem/mount identity
are external custody facts, not VM defaults.

Managed/persistent disks, encryption or retention-oriented deletion settings
do not establish anti-rollback. Snapshots, backup restore, image capture,
disk copy, clone, reattachment to another VM, host repair and concurrent
attachment must not create another admissible launch or rewind consumed
state. Preservation-on-VM-deletion and no automatic state-disk replacement
are requirements for later IaC design; no feature support is claimed.
No backup/restore automation or state import/export is introduced. U-O/H must
establish independent durable cross-host/clone/restore/death exclusion and
fencing before use; changing a disk ID or using a fresh directory is no
recovery path. FileAudit/state disks are neither the immutable ledger nor
authenticated independent genesis retention outside both SQL restore domains.

**Identity, administration and secret boundary.** Deployment authority,
host administration, credential/TLS custody and runtime data-plane authority
are distinct responsibilities. Host root access can compromise local bytes;
an owner label, separate resource group or POSIX mode alone does not establish
independent custody. Security must resolve effective privileged access and
break-glass fencing against API §17.3 before provisioning/operation. No
administrator, principal, SSH key or credential is appointed by this design.

The base VM declares **no runtime managed identity**. A later infrastructure
management need could justify a separately reviewed, explicitly scoped
managed identity, but none is selected or granted here. Managed identity must
not become a Fabric/journal SQL fallback, human authentication substitute,
approval signer, custody/current-key oracle, exclusion/retention authority,
or a means to retrieve/populate protected mounts implicitly. No roles, access
policies, consent, client registrations, key permissions or trust grants are
resources in the shell. The two certificate-backed client roles and separate
TLS credential remain unchanged. Except for the explicit initial username/
public-key exception below, VM administration credentials cannot be smuggled
in via parameters, image metadata or extensions. The exception specifies
initial OS account provisioning only; actual administrative custody, effective
rights, handoff and any future management reachability remain owner gates,
not mechanisms inferred from a review reference.

**Initial administrator provisioning exception — independently APPROVED,
DESIGN/INTERFACE ONLY, by Planner `8d6264c8`.**

**Context and options.** The previous finite interface excluded all public
keys and OS-profile administration inputs, so it could not honestly specify
ordinary generalized-image Linux VM provisioning. Omitting `osProfile` or
attaching a specialized OS disk would instead rely on inherited image/disk
accounts and access, not remove credentials or establish approved custody.
Microsoft's [Linux provisioning overview](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/provisioning)
describes initial account/SSH configuration; its
[generalized/specialized image documentation](https://learn.microsoft.com/en-us/azure/virtual-machines/shared-image-galleries#generalized-and-specialized-images)
states that specialized-image VMs omit `osProfile` and retain source login
accounts. These are general semantics, not Government feature qualification.
Options considered are (1) retain the exclusion and stop VM creation,
(2) inherit specialized-image administration, rejected as an unapproved
custody transfer, or (3) admit only externally approved initial username and
one SSH public key, the user-authorized narrow exception specified here.

**Decision and exact resource mapping.** Require `imageOsState` equal to the
case-sensitive literal `Generalized`, matching the externally reviewed exact
`linuxImageVersionRef`. Fix OS disk `createOption` to `FromImage`; it is not
an operator-selectable mode. Reject specialized/unknown image state, `Attach`
or other OS-disk creation modes, and any attempt to omit/null/empty
`osProfile`. No existing OS disk adoption or inherited-account fallback is
admitted. These requirements do not affect the separate state-data-disk modes.
The only administrator provisioning inputs are the required scalar strings
`adminUsername`, `adminSshPublicKey` and `computerName` specified below; no
generic OS-profile object or key array is accepted.

Map `adminUsername` and `computerName` directly, without normalization, to
`properties.osProfile.adminUsername` and `.computerName`. Emit
`properties.osProfile.linuxConfiguration.disablePasswordAuthentication=true`
and exactly one `.ssh.publicKeys` entry with `keyData=adminSshPublicKey` and
`path='/home/' + adminUsername + '/.ssh/authorized_keys'`. That destination
is derived, never supplied or overridden; it is not a protected witness
mount/path input. `adminPassword`, `osProfile.secrets`, `customData` and
VM `userData` must be absent, not null/empty stand-ins. No private key,
password, key generation/retrieval, extension, run-command, user-authored
cloud-init/bootstrap payload, runtime installation/start or grant resource
is authorized. This is only declarative initial account/key provisioning
through the reviewed image's ordinary provisioning behavior, not permission
to install/configure a provisioning agent or select its implementation.
Existing image/native, platform-traffic and no-bootstrap gates remain; an
image requiring additional prohibited payloads or network exceptions stops.

**Finite lexical and key constraints.** All matches below are full-string,
case-sensitive ASCII matches; reject rather than trim, case-fold or repair.

- `adminUsername`: 1–32 characters matching `[a-z][a-z0-9_]{0,31}`.
  Reject these reserved names even when they match: `administrator`, `admin`,
  `user`, `user1`, `test`, `user2`, `test1`, `user3`, `admin1`, `a`, `actuser`,
  `adm`, `admin2`, `aspnet`, `backup`, `console`, `david`, `guest`, `john`,
  `owner`, `root`, `server`, `sql`, `support`, `support_388945a0`, `sys`,
  `test2`, `test3`, `user4`, `user5`. Numeric reserved names are already
  excluded by the grammar. No alternate home-directory/path input exists.
- `computerName`: 1–63 characters matching
  `[a-z]([a-z0-9-]{0,61}[a-z0-9])?`. No dot, underscore, trailing hyphen,
  whitespace or implicit default; this guest hostname supplies no protected
  DNS/Host/TLS approval.
- `adminSshPublicKey`: at most 1024 ASCII characters, consisting of the
  literal `ssh-rsa`, one ASCII space and one canonical padded RFC 4648
  standard-Base64 token. No comment, options, certificate format, newline,
  additional whitespace or second key. Decoded RFC 4253 key data must contain
  exactly the three length-prefixed fields: algorithm `ssh-rsa`, positive
  minimally encoded mpint exponent 65537 and positive minimally encoded
  mpint modulus of exactly 3072 or 4096 bits; reject trailing bytes,
  malformed lengths and noncanonical encoding. This conservative format
  subset selects no actual key and makes no Government support claim.
  Future offline validation must check the decoded structure as well as
  textual bounds; lexical acceptance or template compilation alone is not
  key validation. Unsupported validation/platform combinations stop rather
  than relaxing the contract.
- `administrationReviewRef`: required opaque ASCII reference of 1–256
  characters matching `[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}`; no resolution,
  file lookup or network fetch. Its external approved handoff must bind the
  deployment scope, exact image/state, username, computer name, canonical
  public key and derived destination, with accountable administrator and
  private-key custody/effective-rights review under API §17.3. No additional
  principal identifier, approval evidence or private material enters IaC.
  Missing, unapproved or mismatched handoff stops provisioning; syntax alone
  never proves approval. `protectedMountHandoffRef` remains separate and
  does not approve OS administration.

**Consequences.** A public SSH key is not a private secret, but installing it
authorizes its corresponding private-key holder for the initial OS
administrator account; denied networking does not undo that authorization.
This is not a credential-free/no-administrator-selection deployment and
confers no witness, approval, signing, data-plane or independent custody
authority. Security and host Operations must approve actual account/key
ownership, image contents/ordinary provisioning behavior, privileged access
and handoff before any separately authorized provisioning. Management ingress
remains denied, with no SSH-service configuration or management-path selection.
All U-S/R/O/H/T/N gates remain open. No key bytes, username or derived login
path may be added to outputs/logs; retain structural outputs and fixed codes.
Independent Planner `8d6264c8` completed design/interface approval; this
amendment may inform separately authorized offline IaC implementation.
Provisioning/operation require separate authorization.

**2026-12-15 referenced-subnet static containment clarification —
independently APPROVED by Planner `8d6264c8`, DESIGN/INTERFACE ONLY.**

**Context and options.** The previous table required `subnetPrefix` to be
absent in Reference mode, while permitting Static allocation and requiring
subnet containment validation. `networkRef`/`subnetRef` identify resources,
not address ranges; neither their syntax nor an opaque review reference
provides a CIDR. Options are (1) reject Reference + Static, which silently
removes a permitted combination, (2) look up live subnet properties, excluded
from this offline checkpoint, or (3) admit an explicit non-secret prefix
declaration for that combination. Choose (3), reusing `subnetPrefix` rather
than adding a second prefix field, a trusted metadata artifact or an approval
flag. This changes one field's mode applicability, not the topology modes.

**Decision and finite inputs.** Preserve `networkMode` literals `Dedicated`
and `Reference`, and `privateAddressMode` literals `Dynamic` and `Static`.
`networkName`, `subnetName` and `addressSpace` remain required only for
Dedicated mode and absent for Reference mode; `networkRef`/`subnetRef` remain
required only for Reference mode and absent for Dedicated mode.

| Network / allocation | `subnetPrefix` | `privateAddress` |
|---|---|---|
| Dedicated / Dynamic | Required; declared created-subnet prefix | Absent |
| Dedicated / Static | Required; declared created-subnet prefix | Required |
| Reference / Dynamic | Absent | Absent |
| Reference / Static | Required; declared existing-subnet prefix | Required |

Use the same canonical private IPv4 CIDR validation for every admitted
`subnetPrefix`: ASCII string, 9–18 characters, exactly four decimal octets
0–255 separated by dots, one slash and a decimal prefix length 8–29 inclusive.
Reject signs, whitespace, leading zeroes except the single digit `0`, extra
components and host bits set in the network address. The entire CIDR must
lie within one RFC 1918 block (10/8, 172.16/12 or 192.168/16).
`addressSpace` in Dedicated mode follows the same CIDR constraints and must
contain the complete subnet range. No address space is inferred in Reference
mode. `privateAddress` is a canonical ASCII dotted IPv4 string of 7–15
characters with the same octet grammar and no slash. For either Static
combination require `subnetStart + 4 <= privateAddress < subnetLast`, using
numeric IPv4 comparison: exclude the first four and last subnet addresses.
All guards consume the exact prefix/address strings passed by the caller;
no normalization, guessed range, derived-from-resource-name CIDR or static
fallback is allowed. Apply the same constraints at the entry point and
direct resource-module boundary before any resource changes.

**Consequences and ownership.** In Reference + Static, `subnetPrefix` is only
a caller declaration used for internal consistency/containment checks. It is
not authenticated metadata or proof of the referenced subnet's configuration.
The existing external network/address-plan review must bind `networkRef`,
`subnetRef`, the exact configured applicable prefix and proposed static
address. Before separately authorized provisioning, the network custodian
must establish that the declared prefix equals an actual configured prefix
of that subnet, confirm allocation availability/no conflicts, and reconcile
inherited routes, rules and custody. A containing supernet or invented subrange
is not a substitute. Missing or mismatched owner verification blocks
provisioning; opaque review-reference syntax cannot establish it.
Do not fetch subnet properties through ARM `reference`/`existing` property
access, a deployment script, CLI or other cloud lookup to close this offline
gap. Reference mode continues to create no VNet/subnet and changes no existing
subnet properties; the NIC uses the unchanged `subnetRef`. The declared prefix
is not an output or permission to alter that subnet. Dynamic allocation does
not assert an actual allocated address or conflict check. Denial rules,
no-management/no-bootstrap/no-grants boundaries and all U-S/R/O/H/T/N owner
qualification gates are unchanged. No real subnet, prefix, address or target
is selected here. Independent Planner `8d6264c8` APPROVED this narrow amendment
with no findings, as relayed by the user; no implementation or validation
result is claimed. Provisioning/operation require separate authorization.

**Finite proposed non-secret parameter/interface surface.** At design
authorship this was a future IaC inventory, not an implemented Bicep signature;
the superseding source trace above records current implementation status.
It is **not** a protected runtime configuration schema.
All entries are required declarations or explicit
“not selected/not created” states; no inferred region, image, SKU, network,
identity or readiness defaults. Fields grouped in a row are the finite
structural fields proposed here. Public/reference-only means no secret bytes
or dereferencing permission; actual protected identifiers/values are not
recorded in this ADR or committed examples.

| Proposed fields / purpose | Required validation constraint | Supplying responsibility | Classification; unresolved gate |
|---|---|---|---|
| `deploymentScopeRef`, `custodyReviewRef` / placement and custody | Exact approved Government scope, nonempty safe review reference; no scope inferred from CLI context or reference syntax. | Deployment custodian + Security | Non-secret references only; actual scope, exclusions and support U-S/H. |
| `location` / resource placement | Explicit approved Government region consistent across proposed resources and residency decisions; no copied regional allowlist asserted supported. | Platform + Records | Non-secret selection; no region selected, U-H/R. |
| `vmName`, `nicName`, `nsgName`, `osDiskName` / proposed resource names | Explicit valid resource-specific bounded names; collision/existing ownership assessed later; no name implies adoption or overwrite. | Deployment/platform | Non-secret structural values; exact naming constraints/API versions deferred to reviewed IaC, U-H. |
| `linuxImageVersionRef`, `imageOsState`, `nativeProfileReviewRef` / OS/profile binding | Immutable exact image version, Linux x86-64; `imageOsState` must be `Generalized` and match the reviewed image; OS disk creation is fixed `FromImage`. Reject moving `latest`/unversioned selectors, specialized/unknown state and OS-disk `Attach`; review reference cannot assert qualification by itself. | Release/native + platform | Non-secret references/state only; image contents, ordinary provisioning behavior and full native/CA profile U-N/H. |
| `adminUsername`, `adminSshPublicKey`, `computerName` / initial OS account | Required scalars satisfying the exact grammar/key validation and deterministic `osProfile` mapping above; exactly one externally approved public key, no password or fallback. | Security + host Operations + external administrator/key custodian | Narrow public administrative provisioning exception, not witness credentials or custody authority; actual choices/handoff U-S/H. |
| `vmSize`, `osDiskProfile` / compute and OS persistence | Explicit SKU and bounded disk capacity/class/OS caching and lifecycle choices; forbid ephemeral OS selection for this design; no unsupported combination accepted. | Platform/storage | Non-secret structural selections; concrete choices/support U-H/N. |
| `networkMode`, `networkRef`, `subnetRef` / attachment topology | Exactly dedicated-network declaration or existing-network/subnet reference mode; no simultaneous create/adopt, implicit peering or public-address mode; scope/routes/dependencies reviewed. | Platform + network custodian | Non-secret mode/references; actual topology and Government support U-H/O. |
| `networkName`, `subnetName`, `addressSpace` / dedicated alternative | Required only for dedicated creation, absent in reference mode; explicit nonoverlapping approved private address space and valid names; no guessed ranges. | Network custodian | Non-secret structural values; address plan and inherited controls U-H. |
| `subnetPrefix` / subnet range declaration | Required for Dedicated with either allocation mode and Reference + Static; absent for Reference + Dynamic. Exact canonical private IPv4 CIDR/containment rules above; in Reference + Static this declares, but does not prove, an existing configured prefix. | Network custodian | Non-secret structural declaration; actual subnet match, address plan and inherited controls remain external U-H. |
| `privateAddressMode`, `privateAddress` / NIC addressing | Explicit Dynamic/Static allocation; address absent for Dynamic and required for Static in either network mode, with exact usable-host containment above. Actual subnet match/conflict checks remain external before provisioning; not DNS/Host approval. | Network custodian | Non-secret values; actual allocation and stable identity implications U-H/O. |
| `denialPolicyReviewRef`, `managementPathReviewRef`, `egressDependencyReviewRef` / policy boundaries | Nonempty safe references to independently reviewed requirements; baseline denies ingress/egress; references cannot generate allow rules, management credentials or grants. | Platform/network + Security + Operations | Non-secret review references only; management and exact later exception inventory U-H/O/S/T. |
| `stateAttachmentMode`, `stateDiskRef`, `stateDiskName`, `stateDiskProfile`, `stateLun` / prospective state | Exactly existing-reference or new-blank declaration; mutually exclusive identity fields; explicit capacity/class/caching/preserve-on-delete intent and collision-free attachment; no format/mount/restore payload. | Operations/storage | Non-secret structural values/references; filesystem, exclusive durability and non-rewind U-O/H. |
| `administrationReviewRef`, `protectedMountHandoffRef` / responsibility seams | Administration reference grammar/binding is specified above; protected-mount handoff remains separate. References cannot infer principal/key/password values, resolve paths/vault secrets or create role assignments. Only the explicit initial account/public-key inputs are admitted. | Security + host/credential/TLS custodians | Non-secret references only; actual approved administration/handoff and continuing custody U-S/H. |
| `dnsTlsApprovalRef`, `externalDependencyReviewRef` / later prerequisites | Safe approval/status references only; no hostname-to-root update, DNS record, certificate issuance, trust-service creation or assumption that approval exists. | DNS/TLS + Security/Records/Operations/platform | Non-secret references only; actual DNS/TLS identity and all U-S/R/O/H/T/N remain external. |

Except for the exact initial OS administration inputs above, the parameter
surface excludes arbitrary objects/scripts, runtime configuration bytes,
SQL/data, root manifests/digests/signatures, launch permits, certificates,
all other public keys and all private keys, passwords, tokens, secret values,
role-assignment specifications and request-supplied identity/configuration.
It also excludes actual protected
file paths, runtime UID/mount contents, exact protected DNS/TLS pins and
custody/time/exclusion/retention evidence: those are later external handoffs
under existing §§2–4, not new IaC inputs. Referencing approval never grants it.
If VM creation requires an unresolved administrative or platform dependency,
later implementation stops pending a reviewed interface decision; it must
not add secret parameters or generate credentials as a convenience.

Later implementation must reject unknown fields, wrong-mode fields, missing
selections, malformed or mismatched scope references and unsupported features
before resource changes. No template may fetch protected contents to validate
references. These are future validation obligations, not current validation
results. Structural outputs may identify declared VM/NIC/disk/NSG resources
and fixed blocked-status codes only, never secrets, protected pins, launch
permission or `ready=true`. Preserve redacted fixed-code logging and fail-
closed errors; no raw deployment/configuration/credential exception contents
or new authority HTTP error contract is introduced.

**Historical design-time repository mapping and unchanged non-migration boundary.**

| Path | Inspected role at design authorship | Then-proposed change, separately authorized |
|---|---|---|
| `infra/bicep/authority/witness.bicep` | Existing resource-group entry point forwards App Service names/SKU/location and optional public key references to its module; returns site/plan references and blocked status. | Replace witness-only interface with reviewed VM-shell parameters and structural blocked outputs. Do not retain App Service SKU/site outputs as if they describe a VM. |
| `infra/bicep/authority/modules/witness.bicep` | Existing Linux App Service plan/site shell, disabled/public-network-denied settings and publishing policies; not a VM/NIC/disk implementation. | Replace witness compute composition with the reviewed VM/NIC/NSG/OS/state-attachment boundary, including only the explicit initial OS account/public-key provisioning exception once independently reviewed. No runtime, private credential or authority initialization. |
| `infra/bicep/authority/modules/witness-network.bicep`, `infra/bicep/authority/modules/witness-storage.bicep` | Proposed paths only; no existence or implementation asserted. | Optional decomposition only if justified during later IaC review; network mode/denial and disk attachment responsibilities only, confined to `infra/bicep/authority/`. |
| `infra/bicep/authority/ledger.bicep`, `infra/bicep/authority/head.bicep` and their existing modules | Independent ledger/head contracts, not replacement targets. | Unchanged; no retention, custody, account or journal redesign. |
| `infra/bicep/main.bicep` | Hosted application infrastructure, separate from witness. | Unchanged; no dependency, deployment or hosted-runtime modification. |

Source replacement is not resource migration. This design neither creates,
adopts, mutates, redeploys, stops nor deletes any historical App Service or
other live resource, and does not assume one exists. Deployment mode, existing
resource inventory, naming collisions, historical-shell disposition and
destructive-change prevention require a separately authorized implementation/
deployment handoff. No deployment command, parameter example or resource
cleanup procedure is supplied here.

**Consequences and remaining blockers.** A finite structural shell can now be
specified without a new authority mechanism, at the cost of intentionally
unresolved provisioning/access and operational dependencies. Parameterization
is neither permission nor support/effective-rights proof. Every U-S/R/O/H/T/N
entry remains open: authenticated custody/current complete keys and protected
mounts, qualified SYSTEM UTC uncertainty ≤1s and enforceable ≤1s synchronous
local calls, durable consume-before-latch cross-host exclusion, independent
idle/death/uncertain-cleanup fencing and authenticated durable genesis retention
outside both SQL restore domains. No local socket/signer/permit/time/retention
service is invented. Native/CA qualification, complete AF3 inventory/failure/
identity/platform acceptance, genesis and first-draft writer/integration
remain blocked independently of the VM shell. No API shape/auth/OBO/CORS
change, ontology population, runtime launch or I2 activation follows.

**Amendment handoff:** independent Planner `f3526ed9` APPROVED the new amendment
header and §6.4 infrastructure design with no findings, DESIGN DOCUMENTATION
ONLY, as relayed in the review handoff; not author self-approval or operational
completion. Planner reports the guide remains accurate; Docs Writer/guide
edits are skipped as unnecessary. No IaC, application,
test, guide, plan or API-contract edits; tests/builds are not needed or executed
for this documentation-only checkpoint. Future shell IaC, focused
infrastructure unittest/compilation, target qualification, provisioning and
operation each require their own scoped review/authorization. No protected
reads, installs, cloud operations, evidence files, CI-timeout changes or
commits accompany this authoring.

##### Candidate-image IaC contract — 2026-12-15, design only

**Context.** The separate candidate-image checkpoint needs a bounded resource
graph not covered by the VM shell. This subsection is the sole exception to
that shell's exclusion of image build/rollout: declarative platform-image disk
creation and gallery publication only, without VM integration. Earlier review
records retain their original scopes; this text claims no implementation,
test result, deployment, adoption or runtime qualification. The supplied exact
live image binding has already been independently validated; this checkpoint
does not repeat cloud queries or record its protected resource identifiers.

**Options.**

1. Leave image creation imperative/outside IaC: rejected; it cannot express the
   required future deployment/configuration boundary.
2. Extend the VM shell or introduce a general image factory/Image Builder:
   rejected; it couples independent checkpoints or adds unnecessary execution,
   selectors, permissions and lifecycle operations.
3. Separate subscription entry point and directly invocable guarded RG module:
   selected. This adds explicit RG/scope validation and retained staging cost,
   while keeping the exact candidate graph independent of the runtime.

**Decision — components and finite interface.** Use only
`infra/bicep/authority/witness-image.bicep` (subscription scope) and
`infra/bicep/authority/modules/witness-image.bicep` (resource-group scope).
The entry declares one RG and invokes the module there. Direct module use
declares no RG. Do not modify or connect the existing witness, ledger/head,
shared guards, hosted templates or historical parameter examples.

All following inputs are required, non-null, without defaults. No additional
public inputs are admitted. Grammar is ASCII, case-preserving, fully anchored;
reject rather than trim, case-fold or otherwise normalize.

| Input | Subscription entry | Direct RG module / constraint |
|---|---|---|
| `deploymentScopeRef` | Actual `/subscriptions/<subscriptionId>` | Actual full `/subscriptions/<subscriptionId>/resourceGroups/<name>`; 1–2048 characters in either signature, exact equality with actual deployment scope |
| `resourceGroupName` | 1–90 characters, `[A-Za-z0-9._()-]+`, not ending in `.` | Not an input; derive from actual RG scope |
| `location` | Required | Required; 6–64 lowercase letters/digits, beginning `usgov` or `usdod`; syntax is not an availability allowlist |
| `stagingDiskName` | Required | Required; 1–80 characters, first alphanumeric, remaining `[A-Za-z0-9_.-]`, last alphanumeric or `_` (a single alphanumeric is valid) |
| `galleryName`, `imageDefinitionName` | Required | Required; each 1–80 characters, `[A-Za-z0-9._-]+`, first/last alphanumeric (a single alphanumeric is valid) |
| `sourceImageVersion` | Required | Required; sole allowed value `24.04.202612110` |
| `galleryIdentifier` | Required | Required sealed object with exactly `publisher`, `offer`, `sku`; each required 1–128 characters, `[A-Za-z0-9._-]+` |

These are deliberately bounded subsets, not promises to admit every Azure
name. Identifier fields are gallery-definition metadata, not platform-source
selectors. Their bounded punctuation admits ordinary existing metadata without
inventing a factory. The source publisher/offer/SKU, gallery version, feature,
disk and replication properties below are constants, not interface options.
No actual subscription/tenant IDs, target names or metadata bindings belong in
tracked examples; independent tests use synthetic inline fixtures.

**Computed guards and ordering.** Follow the existing resource-free
`@allowed([true])` computed-constraint pattern, not caller approval switches.
Two image-only helpers are admitted, if needed:
`modules/witness-image-subscription-require-valid.bicep` (subscription scope)
and `modules/witness-image-require-valid.bicep` (RG scope), relative to
`infra/bicep/authority/`. They declare no resources. Their finite boolean inputs
are computed cloud/scope/input-validity checks, with no defaults; every check
must reject false. Do not alter the VM/storage guards or add further helpers
without a specific reviewed need.

The entry checks actual `environment().name == 'AzureUSGovernment'`, actual
subscription equality, and the complete entry input contract **before RG
creation**. The RG declaration depends on that guard; the image module depends
on the RG and receives its scope reference derived from actual subscription
and validated RG name, never a separate caller-selected RG ID.
The module independently checks actual Government cloud, full actual RG scope
equality and its complete input contract. Every disk/gallery/definition/version
creation has a dependency path to that RG guard, including direct invocation.
Use one declared location throughout, including RG placement in the entry,
all four image resources and the version's sole target region. An existing
RG's actual placement/ownership remains an external preservation check.
No template dereferences live properties, calls a preflight service or accepts
`approved`, plan-null, metadata-verified or other validity assertions.

Pin `Microsoft.Resources/resourceGroups` to `2022-09-01`,
`Microsoft.Compute/disks` to `2023-10-02`, and all three gallery resource types
to `2023-07-03`. These stable schema selections bound the property surface;
the disk API also matches the existing authority disk convention. They are
proposed schema pins, not evidence that Government accepts the graph. Use
local Bicep modules only, with compiler-emitted deployment wrappers, no registry
restore or linked template. An unavailable schema/property blocks this design
for review rather than triggering an API/profile fallback.

**Resource/data flow and fixed properties.** Apart from required nested
deployments, the entry's expanded graph contains exactly one RG and these four
RG resources; the direct module contains exactly the latter four:

1. **Managed OS disk:** `Microsoft.Compute/disks`, unattached, fixed
   `sku.name='Standard_LRS'`, `creationData.createOption='FromImage'`,
   `networkAccessPolicy='DenyAll'`, `publicNetworkAccess='Disabled'`.
   `creationData.imageReference.id` is exactly
   `/subscriptions/<subscriptionId>/providers/Microsoft.Compute/locations/<location>/publishers/Canonical/artifacttypes/vmimage/offers/ubuntu-24_04-lts/skus/server/versions/24.04.202612110`,
   constructed from the actual selected subscription, declared location and
   fixed source fields. No `diskSizeGB`, resize, URI, snapshot, copy/import,
   managed-image intermediate, attachment or export/access-grant operation.
   Preserve source-native capacity; the reported 30 GB is not a size override.
2. **Gallery:** `Microsoft.Compute/galleries`, default private. Omit
   `sharingProfile` entirely, including any explicit private/preview profile.
   The original default-private command's `SIGSharing` error does not justify
   reintroducing a preview profile. No sharing/permission operation or resource.
3. **Definition:** `Microsoft.Compute/galleries/images`, parented to that
   gallery, using the exact declared identifier metadata. Fix `osType='Linux'`,
   `osState='Generalized'`, `architecture='x64'`, `hyperVGeneration='V2'`,
   and exactly the feature `{name: 'SecurityType', value: 'TrustedLaunchSupported'}`.
   No purchase plan or alternate feature/security mode.
4. **Version:** `Microsoft.Compute/galleries/images/versions`, parented to that
   definition, name fixed `0.1.0`. Its REST binding is precisely
   `properties.storageProfile.osDiskImage.source.id = <declared staging disk ID>`,
   not a top-level `source`, image reference or managed-image source.
   It depends on both disk and definition. Omit `dataDiskImages`; there are no
   data disks. Fix `publishingProfile.replicationMode='Full'`,
   `excludeFromLatest=true`, and exactly one `targetRegions` element with
   `name=location`, `regionalReplicaCount=1`,
   `storageAccountType='Standard_LRS'`. Any global replica count/storage-class
   fields, if emitted, must repeat `1`/`Standard_LRS`, never add replication.
   No additional versions, end-of-life/deletion scheduling or rollout.

The only public outputs in each signature are `resourceGroupId`,
`stagingDiskId`, `galleryId`, `imageDefinitionId`, `imageVersionId` and
`provisioningStatus='DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED'`.
These identify declared resources, not independently observed resources or
binding/content attestations. Never output Succeeded/Completed, plan-null,
effective privacy, native-ready or launch permission.

**Validation split and testable acceptance.**

- **Offline:** compile both entry/module and each admitted helper using the
  existing no-restore, in-memory harness; inspect the recursively expanded
  compiled ARM graph, parameters, properties, scope and dependency paths.
  Independent tests must evaluate emitted constraints with synthetic valid and
  invalid inputs for entry and direct invocation, not merely assert Bicep text
  or duplicate string constants. Cover exact source-ID construction, nested
  disk-to-version binding/parentage, native-size omission, default-private
  omission, all fixed metadata/replica settings and the exact output surface.
  Reject `latest`, partial/alternate pins, case/whitespace substitutions,
  missing/unknown/extra-object fields, malformed names, wrong scope and wrong
  actual cloud. Assert guard-before-RG and guard-before-each-resource paths;
  test helpers' false rejection separately. Extend the fail-closed ARM subset
  model only for necessary emitted expressions and actual scope contexts;
  cross-check its string/scope semantics rather than treating it as ARM.
  Explicitly classify image templates in the finite inventory: the existing
  broad `witness` filename classification must not skip this separate graph.
  Independently forbid VM/NIC/network/bootstrap, identity/RBAC/keys,
  grant/export/disk-access, sharing, Image Builder, deployment scripts, extra
  resources and destructive automation. Preserve old regression assertions,
  template baselines and compile timeouts. Lint/diff results are additional
  checks, not substitutes for compiled graph and rejection tests.
- **External, only at a separately authorized later operation:** source
  availability/active status, null purchase plan, source-native size and
  Linux/x64/V2/TrustedLaunchSupported metadata; actual API/region acceptance,
  current resource state, effective rights/privacy, ownership and adoption
  compatibility. The definition declares Generalized; managed-disk properties
  do not prove a generalized/sanitized OS or inspect its contents. No boot,
  mount, terms acceptance or provider registration is introduced to establish
  these facts. Existing supplied binding validation is not repeated now.
  Offline checks are neither runtime/CA qualification nor proof of live
  no-change, availability, successful replication or byte-level attestation.

**Preservation, security and consequences.** Retain the staging disk after
publication; it remains billed. No deletion, cleanup, resize, overwrite,
recreation or adoption permission follows from this contract. Exact version
pins and omission of destructive operations are not immutable-preservation
guarantees: ARM may update an existing resource, reject publication or propose
changes. Bicep cannot implement a general create-if-absent-and-never-touch
promise here. Before later reapplication/adoption require separately approved
Government what-if and named-resource owner review of existing RG, disk,
gallery, definition and version; stop on mismatch or unexpected change,
never repair by overwriting/recreating. No live validation/what-if/write now.

All future Azure deployment/configuration uses Bicep or Terraform, existing
Bicep by default. CLI is limited to read, compilation/validation, what-if and
separately approved invocation of reviewed IaC, never imperative configuration.
Execution uses an independently approved operator's existing authorization;
no identity, grant, key, credential, secret or runtime payload is provisioned.
No public/HTTP interface, API error shape, authentication or CORS change exists.
Configuration is only the finite nonsecret IaC inputs; actual target parameters
stay restricted/ignored. Report failures with sanitized relative paths, fixed
diagnostic codes and exit status, not raw cloud payloads or protected bindings.
Invalid inputs fail closed; unsupported Government behavior or metadata
mismatch stops for review, without alternate sources or weaker properties.
No VM/boot/mount/bootstrap, application installation, authority launch, AF3,
custody/time/exclusion/native/CA gate or clean-genesis boundary is relaxed.

#### 6.5 Owner blockers, dependencies and later proposed acceptance

Every U entry in §6.1 is open. Named accountable owners and non-sensitive
mechanism/support references are themselves missing inputs. Dependencies:
U-S + U-N + U-T authenticate preparation; U-O + U-H compose consumption,
persistence and ingress; U-R + U-S establish retention acknowledgement and
custody exclusions. None can be inferred from another owner's attestation.
AF3's complete-current-inventory, platform/identity/records qualifications and
clean final-genesis obligations remain additional gates, not WR-I achievements.

The following are proposed later scenarios, **not tests, observations, evidence
records or instructions to execute**. All require prior independent design
review and a separately scoped user authorization; protected target scenarios
also require the applicable Security/Records/Operations/platform approvals
and explicit protected-input/live-operation permission. No such permission is
conferred by design approval.

| Scenario / blocker / accountable owner | Required later pass behavior | Refuse/stop criterion |
|---|---|---|
| Missing, substituted, stale or replayed binding/approval observations; complete JWT key set or exact signing/approval-key revocation / U-S / Security + signing custodian | Authenticate full bound provenance/currentness at startup and required continuing stages; reject cross-launch reuse. | Any unknown/old key acceptability, incomplete set, unbounded observation age or unverifiable source: no listener, or quarantine/no disclosure after launch. |
| Clock uncertainty, step, stale synchronization, expired window/certificate / U-T / time owner + Security | Qualify actual SYSTEM UTC across JWT, assertions, Blob dates, certificates, TLS and Budget; all ≤1s uncertainty/call bounds and existing window checks hold. | Returned timestamp alone, blocked call, detection gap or unqualified consumer: refuse/quarantine; no independent injected-clock substitute. |
| Two simultaneous launches, host clone, process death/restore, lost consumption acknowledgement / U-O / Operations + platform | At most one bound launch can consume; ambiguity remains consumed/uncertain with independent fencing after death. | Replay/new path/new UUID, state rollback, timeout refund, restart or second active launch possible: registration/launch blocked. |
| Latch collision/write/fsync/parent substitution or audit append/fsync failure / U-O/H / Operations + storage owner | Preflight failure prevents listening; post-consumption latch failure never refunds; parent/state custody continues. | A local latch/audit success claimed as independent exclusion/retention, or unsafe parent/persistence: stop. |
| Idle key/custody loss, blocked loop or failed ingress enforcement / U-S/O/H/T / Operations + platform + Security | Demonstrate required bounded local and independent closure; active requests suppress unsafe output and retain protocol fencing. | Reliance solely on 0.25s sleep, healthy process, no requests or SQL workload polling: stop. |
| Lost, stale, wrong-checkpoint or unverifiable retention acknowledgement / U-R / Records/Recovery + immutable-record custodian | Exact canonical genesis binding independently retained under approved interval/custody; authenticated durable acknowledgement arrives while busy. | Local file/FileAudit/ordinary Blob acknowledgement or uncertain retention: no genesis success; unknown/fenced, no retry/adoption. |
| DNS control/approval, TLS scheme/name/Host or any forbidden/injected header mismatch / U-H/S / platform + Security + DNS/TLS custodians | Independently approved exact bare DNS/TLS identity, demonstrated control and supported exact-target-qualified direct-TLS/Host/header path; offline Root.check grammar compatibility alone is insufficient; unchanged `Boundary`. | Missing/unapproved DNS control, TLS-name mismatch, wrong/duplicate/ported Host, HTTP backend, forwarded/proxy assertion, header stripping/scheme rewrite workaround or unknown Government support/path: refuse/stop or quarantine after launch, never reopen. |
| Native/CA/profile mismatch or unsupported persistence/restart behavior / U-N/H/O / release + platform + Operations | Reconcile selected actual artifacts/trust/storage/lifecycle, not supplied inventory strings alone. | Missing native facts, CA override, ephemeral/rewind state or automatic authority-serving restart: stop. |
| Cancellation, repeated signal, uncertain native close or uncertain final CAS/delivery / U-O / Operations + runtime/native owners | Preserve bounded cleanup-before-release, outer cleanup and independent quarantine even if head is idle; dispose resources without releasing exclusion. | Forced-success cleanup, retry/refund/reset, orphaned authority listener or inferred clean recovery: no success/reopen. |

**Proceed/stop gates:**

1. **Original WR-I documentation independently approved:** Independent Planner `a59b5137`
   returned APPROVED with no findings, relayed by the delivery lead. Missing facts remain
   explicit blockers; no unavailable mechanism is fabricated by that approval.
   Independent Planner `0c38b6a2` APPROVED the dated Linux VM/DNS amendment
   with no findings, DESIGN DOCUMENTATION ONLY;
   the original approval does not cover it.
2. **Owner-input/design refinement only after appropriate authorization:**
   receive non-sensitive descriptions/references, confirm accountable owners
   and exclusions, and keep U/A/qualification status distinct. Unsupported
   requirements return to the user with the precise needed design decision.
3. **Production registration/implementation does not proceed under WR-I:**
   all seam/hosting selections and enforceable timing/failure semantics need
   independent review, plus separate implementation authorization. A/“supported”
   alone is not target-qualified. Missing mechanisms stop registration.
4. **Qualification/operation do not proceed:** later independently authorized
   implementation may use the existing network-blocked
   `ontology/contracts/authority_foundation/` `unittest` validation. Such tests
   cannot qualify real custody, hosting, time, identity or durability. Exact-
   target/AF3 acceptance, approvals and explicit deployment/launch/genesis
   authorization remain separate; no grant, SQL/DDL/DeploymentPin write,
   signature/root generation, recovery or I2 activation is authorized here.
5. **Downstream guide:** only after Planner approves the architecture may Docs
   Writer narrowly align `docs/authority-runtime.md` to the reviewed decisions,
   preserving historical results and launch-blocked status. No guide edit,
   evidence artifact (`validation-results.json` or substitute), test/build,
   install, cloud probe, CI-timeout fix or commit is part of this authoring.

**Consequences:** the addendum is usable as an owner-input and decision checklist
without asserting a nonexistent production adapter or qualified Linux VM
path. It deliberately does not resolve absent independent trust, native/CA,
time, persistence or hosting facts. Greater availability, proxy tolerance,
automatic restart/recovery or weaker custody would require a separately
specified and reviewed decision, not an implementation convenience.

**Historical original WR-I handoff (not approval of the Linux VM/DNS amendment):**
Independent Planner `a59b5137` returned APPROVED for §6 design
documentation with no findings, relayed by the delivery lead; no author self-review or self-approval
is claimed. Return this status-only update to Planner for final byte/status
confirmation, then await the separate Docs Writer handoff for independent guide
review. §§1–5 and their historical approvals remain intact; no normative API
delta is selected and `docs/api-contract.md` remains unchanged. All U-S/R/O/H/T/N
owner gaps, production adapter registration, target qualification, launch and
genesis remain blocked. The original consequences/handoff below retain their
historical scope; §6 approval is separately recorded above.

## Consequences

The offline implementation can genuinely deliver the real isolated ZIP,
dependency/runtime profile, protected loader, real provider assembly and
direct-TLS launcher path, exercised only with independent tests substituting
external boundaries. It must not be relabeled mock-only or replaced with a
validator. Equally, a release whose CLI always refuses pending the above
integration is **package-complete/launch-blocked**, not operationally complete.
WR-B2's synthetic lifespan criterion alone cannot establish deployable-host
compatibility or completion of the trusted production integration.

Planner fixes required: replace the undecided ZIP/container choice with §1;
carry §§4–5 as specific integration/hosting decision dependencies, not callback
implementation chores; add system-clock/current-key coverage and partial-start
cleanup to WR-B1/B2/T; and let this self-contained ADR fulfill WR-0's config
design without requiring a second normative `docs/authority-runtime.md`.
Any later operator guide repeats prerequisites/status, not a competing schema.

No hosted/local API, provider wire, catalog schema, I2, frontend or infrastructure
change is selected. Existing API §17 schemas/status codes/errors and all
currentness/retention/provider gates remain intact. Missing external trust
refuses **before listener creation**; it never becomes a public configuration
endpoint, readiness claim or warning. Build/test evidence is not qualification,
deployment, authorized launch, grant, retention approval or genesis.

**Historical original ADR handoff (not approval of the Linux VM/DNS amendment):**
Initial ADR approval remains recorded in `docs/plan.md`; original
Planner independently APPROVED this narrowly scoped amendment as recorded above.
Backend implementation and CodeReviewer verification remain separate; amendment
approval does not establish actual outbound-trust proof or launch authority.
Then implementers/independent testers use the exact paths/signatures above.
Security/Records/Operations/platform owners must supply the narrow trusted-
integration and App Service transport/exclusion decisions before production
adapter registration or launch can be claimed complete. Only this ADR authored;
no commands, builds, tests, application/test edits, API edits, cloud/private
credential reads, launches, commits, delegation or self-review performed.

**AMENDMENT HANDOFF:** Independent Planner `0c38b6a2` APPROVED the dated Linux
VM/DNS amendment with no findings, DESIGN DOCUMENTATION ONLY; not self-approved.
The original approval scopes
remain historical. The current-source update is pending independent Planner
review, not self-approved. Root.check now implements the approved strict exact
DNS grammar; the former suffix restriction is historical. All U-S/R/O/H/T/N
owner gaps, unavailable production adapter, target x86-64/native/CA reconciliation,
AF3 qualification, separate operational approvals, launch and genesis remain
blocked. No implementation/provisioning/live permission follows.
