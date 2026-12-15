# ADR 0008: Separate witness runtime and fail-closed launch boundary

**Date:** 2026-12-15
**Status:** Initial ADR APPROVED by independent Planner review (recorded in
`docs/plan.md`); this CA-bundle bound/outbound-trust clarification amendment is
APPROVED by independent Planner review at 2026-12-15 15:58:30Z, not self-approved.
Approval evidence: prior session `2cfa0fbd-6d49-4ef2-bf21-a1b0edf09f7a`,
`events.jsonl` line 6431, Planner `e982cc53-c8c9-4359-8278-10c5d1f693ef`,
event `49973d4d-304f-47c9-a126-7a09fbbb36f5`.
Offline implementation/build/test design only, not deployment or launch approval.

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

### 5. TLS, Government transports and App Service blocker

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
strip them opportunistically or set scope.scheme="https". The selected hostname
also remains restricted to `*.azurewebsites.us` by Root.check. No alternate
host/domain is silently authorized.

**Narrow deployment decision still required:** demonstrate a supported,
authenticated end-to-end TLS/Host/header path to this launcher on the dedicated
Government App Service **and** qualified persistent exclusion/no authority-
serving restart, or request a reviewed transport/hosting amendment to ADR 0006/
§17.2 and Boundary. Ordinary capacity-one App Service settings are insufficient.
This is not permission to move hosting, trust a proxy header, alter Bicep,
mount credentials, start a service or inspect live configuration.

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

**HANDOFF:** Initial ADR approval remains recorded in `docs/plan.md`; original
Planner independently APPROVED this narrowly scoped amendment as recorded above.
Backend implementation and CodeReviewer verification remain separate; amendment
approval does not establish actual outbound-trust proof or launch authority.
Then implementers/independent testers use the exact paths/signatures above.
Security/Records/Operations/platform owners must supply the narrow trusted-
integration and App Service transport/exclusion decisions before production
adapter registration or launch can be claimed complete. Only this ADR authored;
no commands, builds, tests, application/test edits, API edits, cloud/private
credential reads, launches, commits, delegation or self-review performed.
