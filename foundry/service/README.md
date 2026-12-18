# Authenticated hosted Quartermaster API and browser UI

## Source-derived catalog runtime — default off

**2026-12-18: code-only approved (`aae0e4bd`); scoped offline checks PASS per independent executor `6e624c98`, not live qualification.**
No source-catalog native Driver 18/live SQL, hosted OBO or signed-in UI acceptance
has been established. Historical deployment results below do not qualify this
slice. Business evidence remains in the source; only source-derived definitions/
mappings and an import receipt belong in the two new `ontology_i2` tables.

`QUARTERMASTER_SOURCE_CATALOG_ENABLED` defaults to `false` and accepts only literal
`true`/`false`. Enabling requires existing delegated-chat/certificate settings,
an explicit `QUARTERMASTER_EXPLORATION_MODEL_DEPLOYMENT`, and protected
`QUARTERMASTER_SOURCE_CATALOG_CONFIG` JSON. Startup validates configuration but
does not install, import, grant or publish. Activation requires separate approval.

The following is the **exact configuration shape**, a template, not deployable
values. Substitute approved environment-placeholder values before serialization;
revision placeholders must become positive JSON integers, not strings. The
application parses JSON; it does **not** expand `${...}` itself.

```text
{
  "registrations": [{
    "registration_id": "${REGISTRATION_ID}",
    "target": {
      "server": "${CATALOG_TARGET_HOST}",
      "database": "${CATALOG_TARGET_DATABASE}",
      "endpoint_kind": "catalog_target"
    },
    "source": {
      "server": "${SOURCE_WAREHOUSE_HOST}",
      "database": "${SOURCE_WAREHOUSE_DATABASE}",
      "endpoint_kind": "source_warehouse"
    },
    "pin": {
      "artifact_id": "${ARTIFACT_ID}",
      "artifact_version": "${ARTIFACT_VERSION}",
      "artifact_sha256": "${ARTIFACT_SHA256}",
      "source_registry_id": "${SOURCE_REGISTRY_ID}",
      "source_registry_revision": ${SOURCE_REGISTRY_REVISION},
      "admission_revision": ${ADMISSION_REVISION}
    },
    "source_id": "${SOURCE_ID}",
    "source_slice": {
      "object_schema": "dbo",
      "object_name": "qm_gold_exposure_evidence",
      "supplier_ids": ["${APPROVED_OBSERVED_SUPPLIER_ID}"],
      "program_ids": ["${APPROVED_OBSERVED_PROGRAM_ID}"],
      "snapshot": "2026-12-01"
    }
  }],
  "admissions": {"${CALLER_OBJECT_ID}": ["${REGISTRATION_ID}"]}
}
```

Registrations are the protected exact host/database allowlist, not request
parameters: target requires `*.high-database.fabric.microsoft.us`, source
requires `*.high-datawarehouse.fabric.microsoft.us`. Suffix validation is not
permission to substitute a host. Existing Warehouse validation is not broadened.
Both connections enforce Driver 18, encryption and certificate validation.
Every metadata and evidence read uses the validated user's Government
certificate-backed OBO; **no CLI, managed-identity or other SQL fallback**.
Admission is keyed by tenant-local `oid`; source program scope also intersects
the existing per-user `QUARTERMASTER_PROGRAM_POLICIES`. Source IDs, registry
revision and artifact identity/hash must match the stored canonical DRAFT.
No latest/default pin or published-approval claim is inferred.

### Question/API and UI behavior

When enabled, the existing same-origin `POST /questions` discovers only protected,
caller-admitted registrations, routes among admitted capabilities, inspects the
chosen metadata and plans only `supplier_dependencies` for an explicit supplier
ID present in user text. Discovery is not workspace inventory. At most two
model requests (routing/planning) precede deterministic evidence rendering;
metadata, not returned business rows, goes to the source planner. No fallback
to another workflow follows source failure or denial.

Illustrative request using an identifier present in the curated observation
(not an instruction or approval to call a live endpoint):

```http
POST /questions
Authorization: Bearer ${DELEGATED_API_ACCESS_TOKEN}
Content-Type: application/json

{"question":"Show recorded dependencies for DEMO-SUP-001.","snapshot_date":"2026-12-01","clarification_context":[]}
```

The body admits only `question` (1–4,000 characters), optional ISO
`snapshot_date` and up to six `{role,content}` clarification turns. A different
source snapshot is rejected. Requests cannot supply registration/pin, SQL,
connection settings, caller identity or grants. Example source-planner
clarification response, not a recorded execution:

```json
{"request_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","status":"clarification","answer":"Please specify the supplier ID and intended source for the dependency question.","routing":{"workflow":"source_catalog","source_scope":"Admitted source ${SOURCE_ID}: dbo.qm_gold_exposure_evidence"},"tool_result":null}
```

Evidence-bearing responses use `answered` or `no_matching_authorized_evidence`
and `tool_result.format=source-dependency-answer-v1`: authorized program scope,
program/part lists, checked supplier/program/part/BOM/quantity/sole-source facts,
`schedule_impact_calculated:false`, limitations and exact DRAFT provenance/pin.
Only the fixed `2026-12-01` / `quartermaster-starter-v1` /
`direct-dependency-v1` same-row Gold projection is supported, capped at 200
returned rows. Null/type/version/scope/grain conflicts and overflow fail closed.
No match is not proof of no dependency or impact; quantities have no inferred unit.
No joins, global-key guarantees, delay/readiness or schedule-slip calculation.

The existing one-question-box UI validates this distinct response, renders
source facts and **SOURCE-DERIVED DRAFT METADATA** provenance as text, and clears
stale results on failure/context changes. Operator admission is not publication.
There is no source-catalog management/import/publication HTTP endpoint.

Errors use `{"detail":{"code":"source_catalog_stale","request_id":"…"}}`.
`401 authentication_required/reauthentication_required`: restore approved user
sign-in/delegation; `403 source_not_admitted/source_access_denied`: inspect exact
admission, program scope and user SQL rights without broadening them;
`409 source_catalog_stale`: inspect the protected pin/content, never retry with
a replacement; `422 invalid_request`: correct body/snapshot;
`429 source_catalog_busy`: two requests are already active in this app instance;
`503 source_backend_unavailable`: investigate protected config, OBO, Driver 18
and exact objects. Report only fixed code/request ID, never tokens, rows,
connection strings or native exception text.

**Current identity contract - December 11, 2026:** all hosted Fabric reads,
including supply-chain tools, material enrichment and Explore, require the
signed-in user's certificate-backed OBO identity. Managed identity is retained
for Foundry, Key Vault and image pull only. Missing delegated configuration or
failed user access cannot select a service-identity SQL path. See the
[migration sharing gate](../../docs/customer-deployment.md#mandatory-user-delegation-correction---december-11-2026)
for live acceptance status; older results below are historical.

**Earlier deployment baseline - December 9, 2026:** the browser UI, Government Entra sign-in,
three agent tools and material-readiness enrichment are deployed. The original
pilot's agent version **3** and deployment are unchanged. It passed hosted material/EOL/indicator,
unknown-supplier and Program 002 exclusion checks. The separate validation app
has a verified browser supplier-delay/material answer after its ingress and
Fabric item-Read repairs.
Validation now runs assisted planner version **4** with a visible snapshot
default; live planner/SQL and signed-out browser checks passed. The operator
confirmed signed-in broad questions, clarification follow-ups, and the three
original examples on this updated deployment.

The [MVP deployment/runbook](../../docs/customer-deployment.md) is authoritative
for image digests, approvals, acceptance, customer setup and rollback.
Only the [remaining work](../../docs/customer-deployment.md#remaining-mvp-validation-and-documentation-work)
is outstanding; deployment procedures below are not unshipped demo features.

## Current hosting and cost

The original pilot is **https://quartermaster-api-app.azurewebsites.us/**.
Its Linux B1 plan `quartermaster-api-forge` and Basic registry
`containerregistyforge` are in `Fabric-RG`, US Gov Virginia. The app is in
`quartermaster-api-app_group`; do not delete the shared `Fabric-RG` as cleanup.
The main container targets port `8000`. User-assigned identity `ua-id-af77`
handles registry-scoped AcrPull, while the system-assigned identity accesses
Foundry and its pinned Key Vault credential. Fabric reads use delegated user
tokens. Registry admin credentials are disabled.

The Bicep reference provisioned a separate validation app, B1 plan and Basic
registry. Validation compute is in US Gov Arizona; its registry remains in
Virginia. It uses its own system-assigned identity and dedicated API/SPA
registrations. Approved users need Fabric item access and SELECT on the four
required Gold evidence tables, not source-table or database-wide read roles.
Historical runtime SQL grants are not used by the hosted retrieval code.

Both websites have operator-approved public HTTPS access. Entra token checks and
per-user program policies remain enforced; SCM/deployment endpoints have their
own approved-IP/default-deny rules. This is **not private networking**. The
customer Bicep example remains IP-restricted by default.

December 8, 2026 retail samples for US Gov Virginia were $0.0316/hour for Linux
B1 and $0.208/day for ACR Basic, approximately **$29.40/month** at 730 hours for
one plan/registry pair. These are historical estimates, not a quote or a total
for both deployments; exclude model usage, builds, storage, network, telemetry,
taxes and contract pricing. Stopping an app does not stop plan/registry charges.
A private-only design requires separate networking, SKU and cost validation.

## Request and identity flow

The separate [delegated SQL identity probe](../../docs/fabric-permission-aware-chat.md#isolated-local-identity-probe)
tests certificate-backed Government OBO locally. It is not part of the hosted
request path and does not substitute for hosted user-delegated acceptance.
The [default-off hosted probe](../../docs/fabric-permission-aware-chat.md#default-off-hosted-identity-probe)
adds a separate native-client test endpoint with a Key Vault-backed certificate.
`/ask` requires certificate-backed OBO per request using the hosted API audience.
`QUARTERMASTER_DELEGATED_CHAT_ENABLED` defaults to `true`; explicit `false` or
missing required SQL/certificate configuration prevents startup, not delegation.

```text
Government Entra browser/native delegated API token
    -> HTTPS POST /ask
    -> signature, tenant, issuer, audience, lifetime, scope and client checks
    -> server-controlled per-user program policy
    -> managed identity -> Foundry prompt agent
    -> in-container function dispatcher -> user OBO token -> scoped Fabric Gold SQL SELECT
    -> checked facts + optional deterministic material enrichment
    -> readable answer, source evidence and request ID
```

`hosted.py` accepts only a JSON `question` of 1..4,000 characters. Caller-supplied
scope/identities/extra fields are rejected. Asserted identity headers such as
`x-ms-client-principal` are not trusted. Program permissions come from a
server-controlled mapping keyed by the validated token's tenant-local `oid`,
not display name, email, model output or request body.

The updated browser uses one shared question textarea and automatic
`POST /questions` routing when Explore and its model deployment are configured.
Without that feature, it retains supply-chain `/ask`. There is no mode selector.
See [automatic question routing](#automatic-question-routing) for scope
clarification, limits and extending the capability catalog. Both sites now run
the routing image; earlier selector-release acceptance remains historical.

The API accepts **v2 delegated access tokens** with the correct API audience,
Government issuer, approved `azp` client and `access_as_user` scope. App-only
tokens are denied. `/ask` requires a program policy; `/questions` requires at
least one admitted capability and cannot confer access to the other. Only the
configured Government JWKS URL is used; token-supplied URLs cannot redirect
key discovery. The initial selected user is restricted to `DEMO-PROG-001`.

Foundry authentication always uses `ManagedIdentityCredential` and Government
scopes only. SQL uses user-delegated certificate-backed OBO per request, with no
service-identity SQL fallback. There is no hosted CLI, client-secret or
API-key fallback. The API separately enforces each user's narrower policy in
SQL parameters and returned evidence.

Supply-chain execution, exploration execution and automatic classification each
have a separate two-request per-process capacity limit; excess work receives
429. Classification capacity is released before invoking a selected executor.
This is not distributed rate limiting or live concurrent-user acceptance.
The router adds one bounded model request before the chosen workflow's existing
model/tool bounds. Existing query limits remain. Backend failures return 503 with
a correlation ID, not raw exceptions. The diagnostic validation image also logs
validated SQLSTATE, numeric native codes and fixed indicators without raw SQL
messages or tokens. See the [diagnostic procedure](../../docs/customer-deployment.md#operations-onboarding-and-rollback).
Container access logs are disabled; platform logging still requires production
review.

`GET /healthz` is unauthenticated **liveness only**, not SQL/Foundry readiness.
Interactive API documentation is disabled.

## Web Q&A UI (deployed)

The same FastAPI application serves `/`, with examples for supplier exposure,
sole-source EOL and supplier indicators. Answers lead with a deterministic
conclusion from authorized evidence, supporting facts and calculation limits.
The original API answer is expandable under **Technical summary**, and source
JSON is under **Source evidence**. Enriched responses contain both
`dependency_exposure` and `material_readiness`. Unknown shapes fall back to the
API answer rather than inventing a conclusion. Questions are independent.

The UI bundles a pinned MSAL Browser package, not a CDN. Government Entra popup
authorization-code/PKCE sign-in targets `login.microsoftonline.us`.
Tokens remain in MSAL `memoryStorage` and are sent only in the Authorization
header to same-origin `/ask`, not persisted in browser storage, cookies or URLs.
API requests do not follow redirects, retry automatically or send cookies.
Refreshing discards the app session. **Clear session** discards the in-memory
cache and displayed question/evidence, not the separate Entra SSO session.

`QUARTERMASTER_WEB_CLIENT_ID` must already be in the approved-client list;
setting it cannot authorize a new caller. If unset, browser sign-in is disabled.
`/web-config` exposes public tenant/client/scope configuration only, not user
mappings, credentials or SQL configuration. Public assets do not bypass API
authentication.

The existing deployments have dedicated single-tenant SPA registrations,
delegated consent and exact HTTPS `/auth/redirect` URIs. For a **new deployment**,
configure its own SPA, API permission/consent, approved-client entry and setting.
A native client's `http://localhost` redirect cannot replace a SPA redirect.
No client secret, implicit grant, CORS relaxation or device-code flow is needed.

`/auth/redirect` serves MSAL v5's same-origin redirect bridge. Responses use
`Cache-Control: no-store`; the bridge has no Cross-Origin-Opener-Policy header
that would break popup communication. Only the bridge permits same-origin
framing. CSP limits identity connections/frames to Government Entra.
Preserve these headers on new deployments. Full customer Conditional Access
and session-policy acceptance remains a production task.

### Available data in Explore (validation deployment)

The source now adds **Show available data** to the existing signed-in Explore
panel. It calls `/exploration/schema` with the current user's delegated API
token and displays only the returned configured views, column names and SQL
types. This describes the configured exploration database, not all Fabric
workspaces or every object in that database. No rows are queried by this control,
and no additional permissions, consent, model calls or settings are required.

Each click retrieves current metadata without browser caching. Previous
metadata is cleared before a refresh, on session changes, and when submitting
an exploration question; failed or empty refreshes cannot leave an older schema
displayed. Responses are validated before text-only rendering. Permission,
reauthentication and connectivity failures use sanitized messages.

This UI change is deployed to the validation website only from source commit
`96f8ace` (Government ACR run `had`, December 11, 2026). Health, new assets,
unsigned-schema rejection and unchanged configuration boundaries were verified.
Signed-in browser acceptance also passed: the regular account saw ProgramId,
AsOfDate, SupplierId and PartId in its regular view; the restricted account saw
only ProgramId, AsOfDate and IsSynthetic in its restricted view.
The original pilot is unchanged. The existing Explore gate and
admission rules still apply. The metadata control does not broaden the
supported question or SQL contract.

### Bounded counts in Explore (validation deployment)

The source now supports two additional question types for one explicit program
in one accessible configured view:

- **Row count:** "How many rows are recorded for Program 001?"
- **Distinct-field count:** "How many distinct suppliers are recorded for Program 001?"

The planner selects only an intent, view and optional single column from
user-authorized metadata. Backend code constructs `COUNT_BIG(*)` or
`COUNT_BIG(DISTINCT [column])` and binds the program as a parameter on the same
delegated connection. Counts cover matching rows in the accessible view, not
just the first 100 displayed records. The existing 15-second SQL timeout
remains in effect.

Row counts are not necessarily entity counts. Distinct counts exclude nulls
and follow the database's comparison rules. Zero is a valid count, including
when no rows match; zero distinct non-null values does not establish that no
rows exist. Counts outside JavaScript's safe integer range are rendered exactly
as decimal strings.

Missing programs can request clarification. Unavailable fields and unsupported
plans cannot execute a data query. Joins, multiple aggregates per request,
comparisons and other calculations remain unsupported. The optional text-field
equality condition and single-field grouped counts are described below. The raw
`/exploration/query` contract is unchanged and still rejects aggregate SQL.
Existing table lookups and Ask Quartermaster retain their behavior.

The original count release was deployed to validation only from merged source
`13a39aa` (Government ACR run `hae`, December 11, 2026). Operator-run browser
acceptance passed: the regular account received a distinct supplier count of
`1`, the restricted account received a row count of `1` from its restricted
view, and its supplier-count request returned unsupported guidance without
a result table. See the [scoped acceptance record](../../docs/fabric-permission-aware-chat.md#bounded-count-browser-acceptance).
Only validation's image changed; permissions, consent, model configuration
and other app settings were preserved. The original pilot remains unchanged.

### Text-field equality filtering in Explore (validation deployment)

The implementation extends recorded-field lookups and both count intents with
one optional text-field equality condition in the same accessible view:

- "Show parts for Program 001 supplied by DEMO-SUP-001."
- "How many rows are recorded for Program 001 where SupplierId equals DEMO-SUP-001?"
- "How many distinct parts are recorded for Program 001 where SupplierId equals DEMO-SUP-001?"

The structured planner returns a nullable `filter` containing only a column
and value, never SQL or an operator. Backend validation requires an exact
authorized column name of type char, nchar, varchar or nvarchar and a nonempty
value of at most 256 characters copied verbatim from the question. The
explicit program remains a separate required parameter; ProgramId cannot
be overridden by the additional filter.

Backend-built SQL adds exactly one `AND [verified_column] = ?` condition.
Both values are bound on the same delegated connection. Equality follows
database comparison rules, including collation and trailing-space semantics;
it does not guarantee case-sensitive or byte-for-byte matching. Percent and
underscore characters are literal values, not SQL wildcard operators.
Answers disclose the applied field and value for tables, empty results and
counts, while the evidence shape and existing result/time limits are unchanged.

Multiple additional conditions, OR/negation, ranges, substring/LIKE searches,
null tests, non-text fields and unavailable fields remain unsupported.
The raw `/exploration/query` contract is unchanged. Questions without an
additional filter retain their prior behavior.

The text-filtering release was deployed to validation only from merged source `0e19d55`
(Government ACR run `haf`, December 11, 2026). The operator reported a matching
part lookup, a nonmatching SupplierId-filtered row count of `0` with the filter
disclosed in the answer, and unsupported guidance for the restricted account's
SupplierId-filtered date lookup. The scoped filtering checkpoint is complete;
see the [acceptance record](../../docs/fabric-permission-aware-chat.md#text-field-filtering-browser-acceptance).
Only validation's image changed. The accepted counts image was retained as that
release's rollback baseline; the original pilot, permissions, consent and other
app settings were preserved.

### Grouped counts in Explore (validation deployment)

The implementation supports one text grouping field and one aggregate in a
single authorized view for one explicit program:

- "How many rows are recorded per supplier for Program 001?"
- "How many distinct parts are recorded per supplier for Program 001?"
- "How many rows are recorded per supplier for Program 001 where PartId equals DEMO-PART-001?"

The structured planner selects `grouped_row_count` with the grouping column,
or `grouped_distinct_count` with the grouping column first and the counted
column second. The fields must differ. Grouping requires an authorized bounded
text column other than ProgramId; the existing optional text-field equality
filter remains available. Backend code constructs `COUNT_BIG`/`GROUP BY` SQL
from verified metadata and binds the program and optional filter values.
The model never supplies SQL, operators or ordering.

Counts cover all matching rows for each group, not a sampled row set. The
backend orders by the grouping field for stable presentation and returns at
most 100 groups within the existing 32,000-byte evidence budget and 15-second
SQL timeout. Truncation does not imply the largest or most important groups
were selected; no ranking or grand total is calculated.

Grouping and distinctness follow database comparison rules. Null grouping
values are included and displayed as **Not recorded**; distinct counts exclude
nulls in the counted field. A group can therefore have a distinct count of
zero. No matching groups produce `no_evidence`, not an invented zero-count
group. Large counts remain exact decimal strings when needed by the browser.

Multiple grouping fields, multiple aggregates, HAVING, totals, ranking,
user-selected sorting, joins, cross-program comparisons and arbitrary SQL
remain unsupported. The raw `/exploration/query` contract still rejects
aggregate/grouped SQL. Existing ungrouped lookups and counts are unchanged.

This extension is deployed to validation only from merged source `0e728da`
(Government ACR run `hag`, December 11, 2026). Operator-supplied screenshots
confirmed a distinct part count of `1` for `DEMO-SUP-001`, no matching groups
for a nonmatching PartId filter with source provenance retained, and
unsupported guidance without supplier results for the restricted account.
The scoped grouped-count checkpoint is complete; see the
[acceptance record](../../docs/fabric-permission-aware-chat.md#grouped-count-browser-acceptance).
Only validation's image changed. The accepted text-filtering image is the
rollback baseline; the original pilot, permissions, consent and other app
settings were preserved.

### Real local application using the existing pilot

`local_web.py` runs the real UI on your computer and forwards questions to the
fixed hosted pilot API. It does not create another cloud host or query
SQL/Foundry locally. Native Government authorization-code/PKCE sign-in uses
the approved `quartermaster-pilot-client` and `http://localhost` redirect, not
MSAL Browser or a new SPA registration.

After building the UI and installing test/client dependencies, run from the root:

```bash
.venv/bin/python foundry/service/local_web.py \
  --client-id "<approved-native-client-id>" \
  --expected-agent-version 3
```

Open **http://127.0.0.1:8766**, select **Sign in**, and submit a complete synthetic
question. The upstream API's ingress and caller policies still apply. The
expected-version option verifies the response; it does not select/create/deploy
an agent version. Questions use actual hosted services and may incur charges.

Tenant configuration comes from `AZURE_GOV_TENANT_ID`; the API ID comes from
`QUARTERMASTER_API_CLIENT_ID` or `QUARTERMASTER_CLIENT_ID`. Supply the native
client ID via `--client-id` or `QUARTERMASTER_PILOT_CLIENT_ID`. These application
IDs are not secrets. No token-pasting, device-code or CLI-token fallback is used.
The browser/CLI cannot change the HTTPS API destination.

Entra tokens stay in the local Python process. The browser receives only an
opaque HttpOnly, SameSite=Strict session cookie. Exact loopback Host, same-origin
POST, a custom request header and that cookie are required. The server binds to
`127.0.0.1`, not `0.0.0.0`. Login/questions/logout are serialized; upstream 401
clears the token, and requests are not retried.

This is a **single-operator development runner**, not a multiuser host or an OS
isolation boundary. Do not expose it through a proxy/tunnel or use controlled
data on shared/untrusted workstations. Reload retains the process session;
**Clear session** or stopping the process discards it, not Entra SSO.
Local-session endpoints and the runner are excluded from the production image.

### Local build and verification

Use Python 3.13 and Node.js 24. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r foundry/service/requirements-test.txt
npm --prefix foundry/service/web ci
npm --prefix foundry/service/web run build
.venv/bin/python -m unittest discover -s foundry/service -p 'test_*.py'
cd foundry/service/web
npx playwright install chromium
npm test
```

Chromium needs its platform runtime libraries. On shared machines, obtain
approval from the environment owner before system dependency changes.
The tests use real static routes/CSP and local fixtures for sign-in/API/identity
clients, not live tenant access. The diagnostic update passed **48 service
tests**, including SQL-error redaction and the opt-in connection probe.

For a non-authenticated layout preview, run `npm run preview` in
`foundry/service/web`, then open `http://127.0.0.1:8765`. That test-only loopback
server has no SQL/Foundry backend, rejects bearer tokens and disables sign-in.
Stop it after use. Actual local operation uses `local_web.py` above.

The Dockerfile builds assets in a Node stage and copies built output into the
Python/ODBC runtime. Cloud builds and deployed runtime behavior are verified.
For a new approved release, use the runtime-only
[image builder and deployment procedure](../../docs/customer-deployment.md#ordered-deployment-for-a-new-environment);
do not upload operator configuration or assume local tests deploy an image.

## Server configuration

Store configuration in App Service/approved storage, not source or images:

| Variable | Required value |
|---|---|
| `AZURE_GOV_TENANT_ID` | Government tenant GUID |
| `QUARTERMASTER_API_CLIENT_ID` | API application/client ID, used as token audience |
| `QUARTERMASTER_ALLOWED_CLIENT_IDS` | JSON array of approved interactive client GUIDs |
| `QUARTERMASTER_PROGRAM_POLICIES` | JSON mapping of allowed user object IDs to program-ID arrays |
| `QUARTERMASTER_SQL_SERVER` | Lakehouse SQL hostname ending in `.high-datawarehouse.fabric.microsoft.us` |
| `QUARTERMASTER_SQL_DATABASE` | Lakehouse SQL database/catalog |
| `QUARTERMASTER_AGENT_VERSION` | Explicit tested version; `3` for the current deployments |
| `QUARTERMASTER_SQL_SCHEMA` | Optional; default `dbo` |
| `QUARTERMASTER_PROJECT_ENDPOINT` | Optional; default existing Government project |
| `QUARTERMASTER_AGENT_NAME` | Optional; default `quartermaster-program-exposure` |
| `QUARTERMASTER_WEB_CLIENT_ID` | Approved SPA GUID already in the allowed-client list; unset disables browser sign-in |
| `QUARTERMASTER_MATERIAL_READINESS_ENABLED` | `true` enables material enrichment; current deployments use `true`, default is `false` |
| `QUARTERMASTER_ASSISTED_AGENT_VERSION` | Optional separately created question-planner version; unset preserves the legacy tool-selection flow |
| `QUARTERMASTER_DEFAULT_SNAPSHOT` | Visible assisted-mode snapshot default; defaults to `2026-12-01`, not today's date |
| `QUARTERMASTER_SQL_DIAGNOSTICS` | Retired; cannot trigger a startup SQL connection without a user |
| `QUARTERMASTER_DELEGATED_PROBE_ENABLED` | Optional `true`/`false`; default `false` leaves `/delegated-probe` absent |
| `QUARTERMASTER_DELEGATED_API_CLIENT_ID` | Required only when enabled: separate approved OBO API audience in the same tenant |
| `QUARTERMASTER_DELEGATED_ALLOWED_CLIENT_IDS` | Enabled probe only: nonempty JSON array of dedicated caller IDs; existing browser sign-in is unchanged |
| `QUARTERMASTER_DELEGATED_ALLOWED_USER_IDS` | Enabled probe only: private nonempty JSON array of admitted test-user IDs, separate from demo program policies |
| `QUARTERMASTER_DELEGATED_CHAT_ENABLED` | Defaults to `true`; only `true` accepted. Explicit disablement fails startup; no managed-identity SQL mode |
| `QUARTERMASTER_DELEGATED_CHAT_API_CLIENT_ID` | API client ID for OBO; defaults to and must match `QUARTERMASTER_API_CLIENT_ID` |
| `QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL` | Required: version-pinned Government Key Vault secret URL; never certificate/key material |
| `QUARTERMASTER_EXPLORATION_ENABLED` | Optional `true`/`false`; default `false` leaves exploration routes unregistered |
| `QUARTERMASTER_EXPLORATION_SQL_SERVER`, `QUARTERMASTER_EXPLORATION_SQL_DATABASE` | Enabled exploration only: separate GCC High Fabric SQL target for validation; never the `/ask` database |
| `QUARTERMASTER_EXPLORATION_ALLOWED_USER_IDS` | Enabled exploration only: JSON array of admitted Entra user object IDs; Fabric still determines what they may read |
| `QUARTERMASTER_EXPLORATION_VIEWS` | Enabled exploration only: JSON array of unqualified `dbo` view names (up to 8), discoverable only with the caller's SQL permissions |
| `QUARTERMASTER_EXPLORATION_CHECK_ENABLED` | Optional `true`/`false`; default `false`. With exploration enabled, shows the temporary check to signed-in validation users |
| `QUARTERMASTER_EXPLORATION_MODEL_DEPLOYMENT` | Optional explicit Government Foundry deployment supporting Responses structured output. With exploration enabled, adds `/exploration/ask`, automatic `/questions` routing and the browser's available-data controls; both planners reuse this deployment |

A policy shape is `{"<user-object-guid>":["DEMO-PROG-001"]}`. Keep actual user
mappings private. Do not copy application secrets or Foundry API keys into the
hosted runtime.

### Assisted questions (validation deployment, opt-in)

This feature is enabled on both websites. The initial validation checkpoint
below predates original-site promotion and mandatory SQL delegation. A real
Government Foundry/SQL overview passed using the operator identity. The deployed
website passed health, assisted configuration, signed-out browser controls, and
missing/invalid-token rejection checks. The operator subsequently confirmed
signed-in broad questions, missing-input clarification/follow-ups, and the
supplier-delay, EOL, and supplier-indicator examples on the new image. These are
operator-reported manual checks, not a complete negative/failure acceptance suite.
Assisted planning does not itself change Microsoft Entra sign-in or user/program
policies. Its SQL tools now use the same mandatory OBO path as legacy questions.

With the updated image and compatible planner version explicitly enabled:

- "What can you tell me about our supplies?" runs an authorized dependency
  overview without requiring a supplier ID or a date in the question.
- The browser visibly selects `QUARTERMASTER_DEFAULT_SNAPSHOT`. An explicit
  ISO date in the user's question can override it, and the response updates
  the displayed date. A missing snapshot returns no matching evidence, not
  a healthy-supply claim or an automatic switch to another date.
- Missing supplier/delay or program/EOL-horizon details produce a normal
  clarification response, not an outage. The browser sends the pending
  question and clarification turns with the next reply.
- Unsupported capabilities produce fixed guidance without querying SQL.
- Completed questions stand alone. Only pending clarifications retain context,
  limited to six turns in browser memory. A new-question action, example,
  snapshot change, sign-out, or reload clears that context.

The new overview reads the already-permitted `qm_gold_exposure_evidence` table.
It counts distinct suppliers, parts, program/part dependencies, and contextual
open POs. It does **not** sum quantities, claim stock coverage, predict shortages,
check future EOL windows, or calculate delivery slip. Existing supplier-delay
questions retain their separate material-readiness enrichment when enabled.
No new Fabric grants are required for an identity with the existing Gold access.

`POST /ask` still requires `question`. Assisted mode additionally accepts:

```json
{
  "question": "DEMO-SUP-001",
  "snapshot_date": "2026-12-01",
  "clarification_context": [
    {"role": "user", "content": "Show supplier indicators"},
    {"role": "assistant", "content": "Which supplier should I examine?"}
  ]
}
```

Context is bounded, untrusted conversational input, not authorization or a
trusted model transcript. Every request revalidates the caller and resolves
the current server policy. Only `user`/`assistant` roles and bounded text are
accepted. There are no browser-selected identities, endpoints, or entitlements.
Legacy-mode deployments reject assisted request fields instead of ignoring them.

Responses have `status: answered`, `clarification`, or `unsupported`. Guidance
has `tool_result: null`; answers contain checked evidence. Request IDs remain
present. Missing tool selection in the legacy flow also returns fixed
clarification guidance. Invalid evidence, malformed plans, invented identifiers,
or incomplete/unbounded model execution fail closed with HTTP 502 and a
sanitized verification message. Actual backend failures remain HTTP 503; neither
returns raw exception details. Access denials remain HTTP 403.

#### Activation and rollback

1. Review the [planner-version creation procedure](../agents/README.md#assisted-question-planner-validation-deployment).
   Create a new prompt-agent version only with approval and retain the actual
   returned version. The planner has a different schema from legacy versions.
2. Build/deploy the updated runtime image using the existing approved procedure.
   The build context includes the new planner, prompt, and overview module.
3. Keep `QUARTERMASTER_AGENT_VERSION` pinned to the existing legacy version.
   Set `QUARTERMASTER_ASSISTED_AGENT_VERSION` to the new planner version and
   confirm the visible default snapshot. It must differ from the legacy pin.
   Bicep exposes optional `assistedAgentVersion` and `defaultSnapshot` parameters.
4. Perform live checks for the broad question, each original intent, a missing
   parameter and follow-up, unsupported requests, absent snapshots, an excluded
   program, and backend failures. Confirm actual Government Responses-schema
   behavior and SQL counts; mocked tests are not live acceptance.
5. To disable assisted mode, remove `QUARTERMASTER_ASSISTED_AGENT_VERSION`.
   The legacy agent pin and existing workflows remain available. Reload the
   browser after a mode change. An image rollback must use that image's compatible
   configuration.

No versions, app settings, roles, data, or images are changed by local tests.
With a compatible hosted deployment, the single-operator local runner supports
`--assisted-questions --expected-agent-version "<planner-version>"` and optional
`--default-snapshot YYYY-MM-DD`. Those switches do not deploy or enable the
feature on the hosted API. The native CLI's interactive question loop remains
single-turn.

### Inventory and material buffers (deployed)

Supplier-delay questions can include deterministic `material_readiness`
alongside the original `answer` and `tool_result`. After validating the exposure
result, the API queries matching supplier/snapshot/authorized-program rows from
`qm_gold_material_readiness_evidence` using the **same user-delegated SQL
connection** and trusted policy. The agent version/schema/request count is
unchanged. EOL and supplier indicators receive no material enrichment.

The calculation combines reserved usable stock and allocated incoming POs to
find baseline/delayed material-ready dates. It reports quantities, need-by,
milestone buffer, lateness and added beyond-buffer days separately from existing
lateness. Underallocation gives unknown completion; missing dependencies are
explicit. The UI shows material cards and both evidence objects. Responses
without enrichment display a notice, not an assertion that buffers suffice.

This is **not a program delivery-slip forecast**. Unreserved supply is not
reassigned, milestone buffers are not summed across parts, and no critical path,
working calendar or downstream schedule is modeled.
`schedule_impact_calculated` stays false. SQL reads are bounded to 200 rows and
200 allocations, allocation JSON to 50,000 characters per field, and enriched
responses to 120,000 serialized bytes. Invalid evidence, missing permissions or
oversized results fail through the redacted 503 path.

The six Gold rows, table-only grants, image rollout, opt-in setting and real
hosted material result are complete in the demo. For new environments, follow
the [notebook guide](../../fabric/notebooks/README.md#curated-material-readiness-loaded-and-verified)
and customer runbook rather than rerunning the demo's completed notebooks.
Rollback disables the material flag and, if needed, restores the prior digest;
do not delete data tables.

## Automatic question routing

**Deployed to both sites December 11, 2026.** The immutable image built from
merged source `a0d68f4` passed validation-first rollout, exact asset/configuration
checks, ten missing/malformed-token checks per site and selector-free
desktop/mobile layout checks. Layout used only an auth-adapter stub, not a real
signed-in query. A direct operator-credential model smoke selected the correct
supply-chain route, not proof of API/OBO retrieval or application-MI execution.
New signed-in routed retrieval and broader model-quality acceptance remain
separate. No permissions, consent, agent versions or unrelated resource settings
changed. See the [rollout record](../../docs/customer-deployment.md#automatic-question-routing---december-11-2026).

`POST /questions` accepts the same bounded `Question` shape as `/ask`: `question`,
optional `snapshot_date`, and at most six `clarification_context` turns. It does
not accept a caller-selected route, identity, connection, SQL or capability
catalog. `/web-config` advertises `question_routing: true` only when the new
endpoint is registered. Legacy `/ask` and `/exploration/ask` remain explicit,
unchanged entry points for native/local/API clients.

The server constructs a capability catalog from the validated caller's existing
program policy and separate exploration admission. A no-tools structured-output
model selects exactly one admitted capability, source/question clarification,
or unsupported guidance. It receives question/context and capability
descriptions, never a user bearer token, private certificate, SQL connection or
data rows. The route and output shape are checked before any executor runs.
Model, invalid-plan and authorization failures never trigger another source.

The selected existing handler rechecks its own admission/policy and performs
all Fabric reads through user OBO. Supply-chain snapshot/program restrictions,
deterministic enrichment and Explore's caller-visible metadata/query validation
remain intact. Both workflows return `routing.workflow` and a human-readable
`routing.source_scope`; evidence still identifies the actual program/snapshot
or selected SQL view/filter. Broad supply summaries route to supply-chain tools;
recorded-field lookups/grouped counts route to Explore when supported.

The Gold dataset and isolated exploration Warehouse have different scopes.
A bare question such as "How many suppliers?" must clarify the intended dataset
rather than silently choose one. Clarification is not a permanent mode
selection: only unresolved-question turns carry forward, and a completed answer
or **Start a new question** clears them. Explore receives the original user
question/replies joined verbatim, not model-rewritten filters or assistant
instructions. Their combined length must fit its existing 1,000-character
limit; overlong requests get guidance without execution or truncation. Supply
questions retain the 4,000-character input bound. The optional snapshot control
applies only to supply-chain analysis; a blank value uses its configured default.

### Adding more data

| Change | Routing maintenance |
|---|---|
| More rows or newer snapshots in an existing supported dataset | No routing-code change; load/validate data and select the intended snapshot |
| Supported columns in an already approved Explore view | Existing caller-scoped metadata discovery picks them up; verify meaning, supported types, budgets and grants; add semantic guidance when names are ambiguous |
| Another approved view in the configured Explore database | Update the server view allowlist and appropriate grants; verify its scope and semantics so the planner does not guess among overlapping sources |
| A new database, domain or analysis capability | Add an approved connector/executor or tool as needed, catalog descriptions, configuration, admission/permissions and acceptance tests; do not make every Fabric item automatically discoverable |

`question_routing.py` holds the bounded capability descriptions and admission
selection; existing settings hold the actual approved SQL targets/views. This
is catalog-driven orchestration, not a growing keyword-dispatch list, but it
does not learn new business definitions or calculations merely because a table
exists. Extending an executor requires its own validation. An extra classification
call also has latency and model-usage cost that customer acceptance must measure.

Local regression checks cover route validation, admitted catalogs, source
clarification, caller/context preservation, query bounds, no denial fallback,
legacy clients, source disclosure and stale-state clearing. Real model routing
quality, signed-in OBO on this image, supported examples, ambiguous questions,
restricted-user cases and latency/cost remain deployment acceptance, not proof
supplied by mocked tests or the older video.

## Read-only exploration backend (feature-gated)

Exploration does not change `/ask` or the existing program policies. It is
enabled on both recorded demo hosts; use an isolated approved target when
validating a new deployment. The API requires a registered OBO certificate and
delegated SQL consent for admitted users. Give them basic warehouse Read and SQL `SELECT`
on the intended views, not ReadData or base-table access. Disable the flag to
remove both routes.

Both routes use the existing hosted API bearer token and exchange it for a
per-request user-delegated SQL token. There is no managed-identity SQL fallback.
`GET /exploration/schema` lists supported columns for configured views the
caller can select from. `POST /exploration/query` accepts a JSON `sql` field:

```json
{"sql":"SELECT SupplierId, PartId FROM dbo.qm_exploration_program_001 WHERE ProgramId = 'DEMO-PROG-001'"}
```

The initial contract is one schema-qualified view, explicit unqualified column
names, and an optional equality predicate with a string or integer literal.
The backend parses T-SQL, checks the projection and predicate against the
caller's catalog, and rebuilds SQL with bound literal parameters. Queries are
unordered, time-limited, and return at most 100 rows and 32 KB of result data
with a `truncated` flag. Joins, subqueries, expressions, writes, and
cross-database references are not supported. There is no model-generated SQL.

With an explicit model deployment configured, the exploration workflow
accepts natural-language questions about recorded fields in a
single explicit program. Examples: “Which supplier provides each part for
Program 001?” or “Show the snapshot date for Program 001.” The planner
receives the question, program identifier, and
eligible view and column metadata, with no tools or conversation history. The
backend checks the selected fields against the caller-visible view and binds
the program itself. The browser renders the bounded results as a table with
its source and any truncation notice; SQL rows are never sent to the model.
Bounded row/distinct counts, one text grouping and one optional text equality
filter are also supported; joins, general comparisons, sorting and unrestricted
aggregates are not.
If a lookup is missing the program, the planner can request clarification
without opening a Fabric connection or receiving catalog metadata. The user
adds one program to the question and resubmits to the explicit API; automatic
routing can instead carry a bounded clarification reply. Neither retains
completed-question history. The updated browser's **Ask Quartermaster** form
uses `/questions`; available-data inspection still uses `/exploration/schema`.

For the isolated Program 001 fixture, the optional **Run exploration check**
button runs the fixed schema, allowed-row, and denied-source checks using the
current browser sign-in. Disable the check flag after acceptance; the backend
routes can remain enabled.

## Agent tools and new-environment rollout

Version **3** already supports supplier exposure, sole-source EOL and evidence-only
supplier indicators. There is no pending version-1/version-2 tool activation on
the existing hosts. For a **new environment**, create and verify compatible
agent versions using the [agent guide](../agents/README.md), load the
[datasets](../../fabric/notebooks/README.md), grant item Read plus the four Gold
SELECT permissions, and deploy a compatible image before selecting its returned
agent version. Do not assume another tenant will return the same version numbers.

The 18-month EOL example returns Part 001, EOL 2027-06-01; 24 months also includes
Part 005, EOL 2028-07-01. The Program 001 supplier-indicator example returns 1/1
sole-source, 0/1 current EOL and 0/1 overdue open POs. No composite score,
ranking, manufacturer prediction or arbitrary SQL is supported.

Use the controlled **stop, update, start** deployment sequence. A configuration
change can trigger startup; issuing another restart during it has cancelled MSI
startup on this platform. Preserve image-pull identity, port/startup, user/client
policies and approved ingress. The runbook distinguishes the original pilot's
sitecontainers configuration from validation's classic container configuration.

## Local browser-authenticated smoke check

`pilot_client.py` signs in with MSAL browser authorization-code/PKCE and the
Government authority, then sends one fixed synthetic request to the pilot.
It uses no device-code flow, API key, secret or CLI token. Token cache is
process-memory only; tokens and raw sign-in errors are not printed.

```bash
.venv/bin/python -m pip install -r foundry/service/requirements-client.txt
.venv/bin/python foundry/service/pilot_client.py \
  --client-id "<approved-native-client-id>" \
  --expected-agent-version 3
```

The tenant/API ID defaults match `local_web.py`. Sign in as the approved user.
The client waits up to five minutes for sign-in and three minutes for the
single API request, without an automatic API retry. WSL uses `powershell.exe`
when available to open the Windows browser; no persistent browser/shell
configuration changes are made. Keep the native redirect `http://localhost`.

The API destination is fixed, redirects do not receive bearer tokens and
response reads are size-bounded. PASS requires Program 001/BOM 001, the fixed
supplier/snapshot/delay, expected version and uncalculated program-schedule flag.
Failure prints only a safe status/correlation ID, not tokens or raw error bodies.
The real request incurs normal model charges.

## Interactive terminal demo

```bash
.venv/bin/python foundry/service/pilot_client.py \
  --client-id "<approved-native-client-id>" \
  --expected-agent-version 3 \
  --interactive
```

The expected-version option verifies, not selects or deploys, the host's version.
Its CLI default is still `1`; explicitly pass `3` for the current hosts.
Each question is an independent request: repeat the supplier/program, snapshot
and relevant delay/horizon rather than relying on conversation memory.
All three deployed question types are supported. Delay affects the material
scenario, not dependency membership or a calculated program delivery date.

Blank input, `/help`, `/exit`, `/quit` and EOF make no API request. Questions
are bounded to 4,000 characters. Failures are not retried; 401 ends the session
so the operator can sign in again. Answers/request IDs have no fixed-smoke-check
PASS label. Tokens remain in process memory with no disk cache or automatic
refresh. Use synthetic data only.
