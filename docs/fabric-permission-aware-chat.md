# Fabric permission-aware chat development plan

## Goal

Extend the existing Quartermaster application with general-purpose, read-only
questions over Fabric data. Fabric should authorize data access using the
identity of the user authenticated to the application, rather than the
application's managed identity.

Target Azure Government / Fabric GCC High without depending on Fabric Data
Agents. Bounded hosted exploration is enabled on the original and separate
validation websites against an isolated synthetic test warehouse. The
December 11 checks below establish specific permission boundaries, not
production acceptance or general-purpose query support. See the completed
[original-app promotion checkpoint](#original-app-promotion-acceptance).

## Current application

The application already provides Government Entra browser sign-in, a
bearer-authenticated FastAPI API, Foundry integration, and Fabric SQL access.
Its bounded supply-chain workflow has the following constraints;
the separate user-delegated Explore mode is described below:

| Area | Current behavior |
|---|---|
| Browser authentication | Government Entra authorization code / PKCE through MSAL |
| API authentication | Validates delegated tokens, tenant, audience, issuer, scope, and approved clients |
| User authorization | `QUARTERMASTER_PROGRAM_POLICIES` maps user object IDs to allowed program IDs |
| SQL identity | Signed-in user's certificate-backed OBO identity; required for tools and material enrichment, without managed-identity SQL fallback |
| Data scope | One configured Fabric SQL endpoint/database and specific Gold evidence tables |
| Agent tools | Supplier exposure, obsolescence exposure, and supplier risk drivers |
| Agent execution | Exactly one supported tool call followed by a checked answer |
| Presentation | Supply-chain-specific evidence and material-readiness rendering |
| Conversation state | Each question is independent |

Relevant implementation:

- [API authentication and backend execution](../foundry/service/hosted.py):
  `authorize()`, `managed_answer()`, `Settings`, and `/ask`.
- [SQL connection and program filtering](../foundry/tools/exposure.py):
  `connect_with_token()`, `AccessPolicy`, and `get_program_exposure()`.
- [Agent execution](../foundry/agents/program_exposure.py):
  `dispatch_call()`, `run_question()`, answer validation, and rendering.
- [Browser authentication](../foundry/service/web/src/auth.js).
- [Question submission and presentation](../foundry/service/web/src/app.js).

## Validation Explore acceptance - December 11, 2026

This record covers operator-run SSMS checks, signed-in browser observations,
and the direct HTTP authentication checks described below on
`https://quartermaster-validation-c1cf2c.azurewebsites.us/`, using only synthetic
data in `QuartermasterExplorationTest`. The SSMS/browser checks are manual,
not an automated live acceptance suite.
The original pilot was not changed during this validation checkpoint; its
later, separately approved promotion is recorded below.

**Checkpoint status: scoped functional validation complete.** The observed
permission boundaries, revoke/restore behavior, session clearing,
unsupported/no-evidence responses, Explore disable/restore, and post-restore
supply overview are sufficient to close this manual validation checkpoint.
No further routine manual checks are planned for this checkpoint. The remaining
boundaries below are neither failed tests nor completed production-readiness
acceptance. These validation checks did not themselves authorize the later
original-app promotion.

### Permission and admission setup

The warehouse owner administers grants but is not the restricted test identity.
Two separate non-admin accounts have basic warehouse **Read**, with different
view-only SQL grants:

| Test account | SQL SELECT access | Intended result |
|---|---|---|
| Regular | `dbo.qm_exploration_program_001` | Program 001 date and supplier/part mapping |
| Restricted | `dbo.qm_exploration_program_001_restricted` | Program 001 date, without supplier/part columns |

The restricted account has no workspace role, ReadData, ReadAll, or base-table
SELECT. Workspace Viewer or broad item permissions must not be added merely to
make the Fabric query editor available. Direct SQL diagnostics can instead use
SSMS under the test account's Entra identity; the website is the end-to-end test.

Both accounts were admitted through the validation app's
`QUARTERMASTER_EXPLORATION_ALLOWED_USER_IDS` setting, and
`QUARTERMASTER_EXPLORATION_VIEWS` includes both views. Adding the restricted
account preserved the regular account's admission. API-to-SQL delegated
`user_impersonation` consent was added for the restricted principal only,
preserving the regular principal's consent without adding tenant-wide SQL
consent. Application admission and delegated consent do not grant Fabric data
access. Keep user IDs and account mappings in approved private configuration.

### Observed results

| Check | Observed outcome |
|---|---|
| Restricted SQL identity | SSMS reported the restricted account's login/database user and the test warehouse |
| Restricted SQL positive access | Restricted view returned `DEMO-PROG-001` and `2026-12-01` |
| Restricted SQL negative access | Operator reported broader-view and base-table queries denied; Programs 002 and 003 returned no rows through the restricted view |
| Restricted browser date lookup | Returned `2026-12-01`, citing `dbo.qm_exploration_program_001_restricted` |
| Restricted browser program boundary | Separate date lookups for Programs 002 and 003 returned no matching rows, citing the restricted view, with no date or stale Program 001 table |
| Restricted browser supplier/part lookup | Returned no supplier/part data and cleared the previous date table |
| Regular browser supplier/part lookup | Returned `DEMO-PART-001` / `DEMO-SUP-001`, citing `dbo.qm_exploration_program_001` |
| SELECT revoked during restricted browser session | Subsequent date lookup returned "No view you can read supports a lookup by program"; no date or stale table remained |
| SELECT restored in the same signed-in session | Date lookup again returned `2026-12-01` from the restricted view, without signing out |
| Two-profile comparison and follow-up | Regular account received the mapping, restricted account received no mapping, and the restricted account's subsequent date lookup still succeeded |
| Regular browser comparison request | "Compare the snapshot dates for Program 001 and Program 002" returned unsupported-request guidance, no comparison data, and no prior result table |
| Restricted browser Clear session | Page showed Signed out, removed the Explore panel and its displayed results, and disabled Ask question pending sign-in |

The restricted supplier/part response is generic unsupported-request guidance,
not an explicit permission-denied message. It demonstrates that no values were
returned; the direct SQL checks separately establish the denied object boundary.
The revoke/restore observations establish that these permission changes took
effect for subsequent requests in an existing browser session. Exact SQL-change
and query timestamps were not captured, so no propagation duration or SLA is
claimed.

The Clear session observation establishes visible application-session clearing,
not Entra SSO sign-out or revocation of previously issued tokens.

### Live HTTP authentication rejection

Direct requests to the validation site on December 11 returned the following:

| Endpoint | No Authorization header | Malformed bearer token |
|---|---|---|
| `GET /exploration/schema` | HTTP 401 | HTTP 401 |
| `POST /exploration/query` | HTTP 401 | HTTP 401 |
| `POST /exploration/ask` | HTTP 401 | HTTP 401 |

Both POST endpoints received valid-shaped bodies: a read-only Program 001 view
query and the snapshot-date question, respectively. All six responses contained
only a sanitized authentication error, with no schema or data returned. These
checks used no real access tokens and changed no settings or permissions.
They do not establish rejection of correctly signed but expired, wrong-audience,
wrong-tenant, or unapproved-client tokens; those remain separate live checks.

### Local backend contract regression

On December 11, all **10 existing exploration tests passed** with:

```bash
.venv/bin/python -m unittest discover -s foundry/service -p 'test_exploration.py' -v
```

The parser cases reject `SELECT INTO`, a multi-statement SELECT/DELETE,
unconfigured sources, cross-database references, joins, UNION, subqueries,
wildcard projections, caller-supplied TOP, hints, and query options. Other cases
check metadata-based column access, parameterized query reconstruction, bounded
results, caller delegation, and rejection of broader/inaccessible model plans.
They also check that invalid query input or missing credentials cannot open a
SQL connection, and missing-program questions can clarify without Fabric access.

These are local tests with mocked cloud dependencies, not authenticated HTTP
tests of the deployed SQL-query endpoint. No write statement was sent to Fabric.
The browser comparison observation above establishes unsupported-question
handling only; it is not the proof of backend SQL enforcement.

### Local browser regression

On December 11, all **11 selected existing browser tests passed** after building
the UI:

```bash
LD_LIBRARY_PATH="$PWD/.venv/playwright-runtime/usr/lib/aarch64-linux-gnu" \
  npm --prefix foundry/service/web test -- ui.spec.js \
  --grep 'exploration|Explore warehouse|sign-in|token renewal|real MSAL' \
  --reporter=dot
```

Run from the repository root. The library path is specific to the existing
local Linux ARM64 browser runtime: the initial attempt could not launch Chromium
because `libasound.so.2` was not on the loader path. The rerun used the existing
local library without installing packages or changing system configuration.

The selected tests cover hidden/unconfigured controls, authenticated Explore
routing, evidence and source rendering, missing-program clarification,
stale-result clearing on denied/malformed responses, disabled/cancelled sign-in,
token-renewal failure, and real MSAL initialization under the service CSP.
These are local browser fixtures, not additional live Entra/Fabric acceptance.
The live Clear session observation is recorded separately above.

### Validation-only Explore disable/restore check

On December 11, with operator approval, the validation app's
`QUARTERMASTER_EXPLORATION_ENABLED` setting was changed from `true` to `false`
and then restored to `true`. No image, SQL grants, consent, or original-pilot
configuration was changed during this check.

While disabled, public configuration no longer advertised Explore, all three
Explore routes returned HTTP 404, health remained up, and `/ask` still returned
HTTP 401 for a valid-shaped unauthenticated request. The operator refreshed the
browser and confirmed Explore was hidden while Ask Quartermaster remained
visible. This does not establish authenticated Ask Quartermaster execution.

After restoration, saved configuration confirmed `true`, public configuration
advertised Explore again, all three Explore routes again returned HTTP 401
without authentication, and health remained up. The operator then confirmed
authenticated browser recovery as the restricted account: the Program 001
snapshot lookup returned `2026-12-01`, citing
`dbo.qm_exploration_program_001_restricted`. **The Explore feature-switch
disable/restore check passed, including authenticated retrieval after
restoration.** This is not rollback to a previous image or full deployment
rollback acceptance.

After restoration, the operator also verified **Ask Quartermaster** as the
regular account using Supply overview with the `2026-12-01` snapshot. The
response reported four suppliers, four distinct parts, four program/part
relationships across one program, two sole-source parts, zero parts with
recorded EOL status, and three distinct contextual open purchase orders.
Supporting facts displayed the four supplier/part mappings, with the expected
dependency-only limitations and no authorization or service error. This
establishes that overview's authenticated post-restore regression, not every
existing tool path or authenticated execution while Explore was disabled.

### Bounded-count browser acceptance

The bounded-count implementation from merged source `13a39aa` (PR #15) was
built with the runtime-only Government ACR helper (run `hae`) and deployed only
to validation on December 11. Health, updated HTML/bundled-client checks and
six missing/malformed-token Explore rejections passed. Readback confirmed
that only validation's image changed; both apps' settings, identities, ingress
and sitecontainers configuration were preserved.

The operator then supplied three signed-in browser screenshots:

| Account | Program 001 request | Observed outcome |
|---|---|---|
| Regular | Distinct suppliers | `DistinctCount` = `1`, described as distinct non-null SupplierId values, citing `dbo.qm_exploration_program_001` |
| Restricted | Rows | `RowCount` = `1`, with the row-versus-entity limitation, citing `dbo.qm_exploration_program_001_restricted` |
| Restricted | Distinct suppliers | Generic unsupported-request guidance and no result table |

These are operator-run browser observations of the live question path, not
an independently captured SQL execution trace. The restricted supplier
request demonstrates application refusal without supplier results, not a
new direct SQL permission-denial check. No permissions or consent changed.

The implementation also passed 13 local backend tests, the UI build and
21 selected browser regressions, including zero and exact large counts,
inaccessible fields and malformed count results. Those cases use cloud
fixtures and are not additional live acceptance claims.

**The scoped counts checkpoint is complete.** No further routine manual
checks are planned for this feature. The original pilot remains unchanged;
broader production-readiness boundaries below remain separate.

### Text-field filtering browser acceptance

The text-field equality extension from merged source `0e19d55` (PR #17) was
built with the runtime-only Government ACR helper (run `haf`) and deployed only
to validation on December 11. The accepted counts image was retained as the
rollback baseline. Health, updated HTML/bundled-client checks and six
missing/malformed-token Explore rejections passed. Configuration readback
confirmed that only validation's image changed, with the original pilot,
both apps' other settings, identities, ingress and sitecontainers preserved.

The operator reported these signed-in browser outcomes in chat:

| Account | Program 001 request | Reported outcome |
|---|---|---|
| Regular | Show parts supplied by `DEMO-SUP-001` | PartId reported as `demo-part-001` |
| Regular | Count rows where SupplierId equals `DEMO-SUP-999` | `RowCount` = `0`; the answer explicitly disclosed `SupplierId equals "DEMO-SUP-999"` and the row-versus-entity limitation |
| Restricted | Show the snapshot date where SupplierId equals `DEMO-SUP-001` | Generic unsupported-request guidance |

These are operator-reported UI outcomes, not an independently captured SQL
trace or automated live suite. The restricted response establishes application
refusal, not a new direct SQL permission-denial check; no result-table visibility
claim is inferred from its text-only report. No permissions or consent changed.

The implementation also passed 15 local backend tests, the UI build and
22 selected browser regressions. These use cloud fixtures and cover bound
quoted/injection-like values, literal wildcard characters, exact leading-zero
and Unicode values, inaccessible/non-text fields, count and result limits,
filter-scope rendering and clearing unsupported results.

**The scoped text-filtering checkpoint is complete.** No further routine manual
checks are planned for this feature. This does not reopen prior checkpoints or
establish broader production readiness.

### Grouped-count browser acceptance

The grouped-count extension from merged source `0e728da` (PR #19) was built
with the runtime-only Government ACR helper (run `hag`) and deployed only to
validation on December 11. The accepted text-filtering image was retained
as the rollback baseline. Health, updated HTML/bundled-client checks and six
missing/malformed-token Explore rejections passed. Configuration readback
confirmed that only validation's image changed, preserving the original pilot
and both apps' other settings, identities, ingress and sitecontainers.

The operator supplied three signed-in browser screenshots in the requested
regular/regular/restricted account order:

| Account | Program 001 request | Observed outcome |
|---|---|---|
| Regular | Distinct parts per supplier | SupplierId `DEMO-SUP-001` with `DistinctCount` = `1`, citing `dbo.qm_exploration_program_001`; the answer disclosed distinct non-null PartId counts and database comparison rules |
| Regular | Rows per supplier where PartId equals `DEMO-PART-999` | No matching groups; the answer disclosed the PartId filter, retained the regular-view source, and displayed no table or invented zero-count group |
| Restricted | Rows per supplier | Generic unsupported-request guidance with no supplier results or result table |

These are operator-run browser observations, not an independently captured
SQL trace or automated live suite. The restricted response demonstrates
application refusal, not a new direct SQL permission-denial check. No
permissions or consent changed.

The implementation also passed 19 backend exploration tests and 23 selected
browser cases, the UI build and whitespace checks. These use cloud fixtures
and cover null/empty groups, exact large and zero distinct counts, malformed
results, inaccessible fields, bound program/filter values, output limits and
generic table/source rendering; those edge cases are not additional live claims.

**The scoped grouped-count checkpoint is complete.** No further routine manual
checks are planned for this feature. Prior checkpoints remain closed, and
broader production-readiness boundaries remain separate.

### Local authentication and dependency-failure regression

On December 11, the remaining non-concurrency failure checks were extended with
two focused Explore HTTP fixture tests. All 49 tests in `test_hosted` and
`test_exploration` passed. Five additional selected existing tests passed for
version-pinned Key Vault access, vault failure before OBO/SQL, invalid/expired
certificate rejection, delegation failure and query-resource cleanup.

The new cases cover all three Explore routes with locally signed expired,
not-yet-valid, wrong-audience, wrong-tenant, wrong-issuer, unapproved-client,
wrong-scope and invalid-signature tokens, plus absent/malformed tokens and an
unapproved user. Rejected callers never reach the exploration runner.
Injected consent, credential, delegation, SQL-denial, SQL-timeout, network and
unexpected failures return sanitized errors without the supply-chain fallback.
Subsequent successful requests verify capacity recovery; an invalid question
plan separately returns a sanitized HTTP 502 and permits a later request.

These are local fixtures, not signed Government Entra tokens or live
Key Vault/Fabric/Foundry outage tests. No live credentials, permissions, service
availability or deployed image changed. They do not close the live failure
acceptance boundaries below.

### Validation previous-image rollback and restoration

On December 11, with explicit operator approval, validation was temporarily
switched from the accepted grouped-count image to the accepted text-filtering
image, then restored:

| Phase | Immutable image digest | Operator-reported signed-in result |
|---|---|---|
| Rollback to text filtering | `sha256:c519f4d633898c87edd9123d3973e71e715ad1c5a76b0e7924e82236e732c433` | Program 001 rows filtered by SupplierId `DEMO-SUP-999`: `RowCount` = `0`, correct filter and regular-view source confirmed |
| Restore grouped counts | `sha256:518118d862f66ebbebed588cb150bc7195c7aaefdbee30b66ffa0ce4a39b16d6` | Program 001 distinct parts per supplier: `DEMO-SUP-001`, `DistinctCount` = `1`, citing `dbo.qm_exploration_program_001` |

For each phase, automated checks verified health, the exact previously accepted
HTML/JavaScript hashes, unchanged public configuration, and six missing/malformed
token rejections. Private configuration comparisons confirmed that only
validation's image changed temporarily; restoration returned both apps to their
captured configuration baseline. The original pilot's image, settings, identity,
ingress, sitecontainers and public responses remained unchanged throughout.
No permissions, consent, credentials or other application settings were changed.

**The scoped validation previous-image rollback/restoration checkpoint is
complete**, including operator-run authenticated retrieval on both images.
These browser reports are not independent SQL traces. This does not establish
original-app rollout/rollback acceptance, a material-disabled fallback, live
dependency-outage behavior or full production readiness. Private owner-only
evidence is retained under `.azure/validation/rollback-rehearsal-20261211/`.

## Original-app promotion acceptance

This is the historical Explore-only promotion. The later
[mandatory user-delegation correction](customer-deployment.md#mandatory-user-delegation-correction---december-11-2026)
supersedes its supply-chain identity and rollback assumptions and has a separate
signed-in acceptance gate.

On December 11, 2026, preparation and deployment received separate operator
approvals. The accepted grouped-count image was imported into the original
registry without rebuilding and promoted to
`https://quartermaster-api-app.azurewebsites.us/`, pinned to
`quartermaster-api@sha256:518118d862f66ebbebed588cb150bc7195c7aaefdbee30b66ffa0ce4a39b16d6`.

Preparation added a dedicated original-API certificate in a version-pinned
secret, secret-scoped runtime read access, additive original-app outbound
firewall rules and principal-specific SQL consent for the two approved Explore
users. Existing vault rules/default-deny policy and the validation credential
were preserved. Explicitly approved temporary operator upload access was
removed and verified absent. No tenant-wide SQL consent, Fabric grants,
program-policy changes or service-identity SQL fallback were added.

The original app was stopped, its existing main sitecontainer image and exactly
seven reviewed Explore/credential settings were updated, and it was restarted.
Its image-pull identity, port, startup, other container properties, managed
identities, ingress, slot flags, pre-existing settings and supply-chain
managed-identity SQL path were preserved. The validation app and both apps'
registration/consent metadata were unchanged during deployment.

Automated checks passed for health, exact accepted HTML/callback/client asset
hashes, the original browser/API configuration and response protections.
Each Explore route and `/ask` returned HTTP 401 for missing and malformed
bearer tokens, for eight rejections total; the dedicated probe remained disabled
with HTTP 404. Private comparisons verified that only the approved image and
seven setting additions changed on the original app.

The operator then supplied screenshots following these original-site checks:

| Account and mode | Observed outcome |
|---|---|
| Regular, supply-chain supplier delay | Program 001 / Part 001 used 20 EA reserved stock plus 60 EA allocated PO supply; readiness changed from 2026-12-31 to 2027-03-01, 45 days after need-by and 30 days beyond the 15-day material buffer; no program-slip forecast |
| Regular, Explore distinct parts per supplier | `DEMO-SUP-001`, `DistinctCount` = `1`, citing `dbo.qm_exploration_program_001` |
| Restricted, Explore snapshot date | `2026-12-01`, citing `dbo.qm_exploration_program_001_restricted` |
| Restricted, Explore supplier/part lookup | Unsupported guidance, no supplier/part results, and the previous date table cleared |

**The scoped original-app rollout checkpoint is complete.** No further routine
operator checks are planned. The screenshots follow the requested account/site
sequence; their crops do not independently show hostname or signed-in identity.
They are browser observations, not independent token/SQL traces, concurrency
acceptance, live fault injection or production certification.

The original digest/settings rollback is retained; no rollback was needed or
exercised during this promotion. The original app's dedicated demo certificate
expires **January 10, 2027 at 21:11 UTC**. Renew it and verify an approved
version-pin update before expiry; automatic rotation is not configured.
Private owner-only preparation, baseline, rollout and acceptance evidence is
retained in the ignored `.azure/validation/original-app-preparation-20261211/`
and `.azure/validation/original-app-promotion-20261211/` directories.

## Remaining acceptance boundaries

- **Strict concurrent-request isolation is customer-owned acceptance, not
  an operator task or a passed test.** On December 11, the operator permanently
  tabled concurrency testing in this development environment because coordinated
  testing is unavailable. Do not reopen it as an operator prerequisite or add
  further concurrency-test work to this development backlog. Customers must
  prove concurrent-user isolation in their own deployment before claiming
  production readiness.
  Separate browser profiles returned the correct account-specific results, but
  screenshots do not establish overlapping server execution or prove all token,
  connection, result, and conversation isolation paths. This does not block the
  other scoped validation checks or a separately approved demo-app promotion,
  and does not establish full acceptance.
- Broader live authentication/dependency failure checks remain open, including
  expired tokens, Conditional Access, unavailable Key Vault, expired certificate,
  and timeout handling. Successful sign-in and the repaired consent path do not
  substitute for those checks.
- These results cover configured single-view lookups, bounded row/distinct-field
  counts with at most one text grouping field, and one additional text-field
  equality condition only. They do not establish joins, other aggregations,
  grouping dimensions or filters, arbitrary SQL, additional workspaces/databases,
  or general row/column-security-policy acceptance.
- The validation previous-image rollback/restoration and original-app promotion
  checkpoints above are complete. Original-app previous-image rollback was
  retained, not exercised. Production data-handling review remains required
  before using customer data; completed synthetic-data checks do not replace it.
  Future deployment, permission or live fault changes require their own approval;
  no additional accounts or permission changes are needed merely to document
  these results.

## Proposed architecture

```text
User signs in through Government Entra
    -> browser sends delegated API token
    -> API validates caller and application admission
    -> API exchanges token on behalf of the user for a SQL token
    -> backend discovers authorized schema and executes validated read queries
    -> Fabric SQL endpoint enforces the user's permissions
    -> bounded query results go to Foundry for explanation
    -> UI displays answer, results, sources, and limitations
```

Keep managed identity for Foundry access. Use the user's delegated identity
for data access. Tokens remain in trusted authentication/backend components
and must never enter model prompts, tool arguments, responses, or logs.

Fabric controls which data the user may access. The application still controls
who may use the application, which endpoints it supports, and operational
restrictions such as read-only execution and query limits.

## 1. Validate delegated SQL authentication first

Before expanding the agent, prove that Government Entra on-behalf-of (OBO)
authentication works with the actual GCC High Fabric SQL endpoint.

Required work:

- Configure the API as a confidential client with an approved credential,
  preferably certificate-based, and appropriate credential storage and rotation.
- Confirm the downstream SQL delegated permission, consent requirements,
  Government authority, and resource audience for this deployment.
- Preserve existing validation of the incoming delegated API token.
- Retain validated caller identity and the incoming assertion in a
  request-scoped backend authentication context.
- Exchange the incoming API token for a delegated SQL token.
- Use that SQL token with the existing ODBC token-based connection mechanism.
- Verify that the SQL connection represents the signed-in user.
- Handle consent, Conditional Access, token expiry, and reauthentication
  requirements without exposing token details.

The incoming API token cannot simply be forwarded to SQL because its audience
is the application API, not SQL.

Do not fall back to managed-identity SQL access if delegation fails. Do not
reuse another user's token or SQL connection. Review connection pooling and
token caching to ensure identity isolation.

**Exit criterion:** Two users with different Fabric SQL permissions can connect
through the application and receive only their respective authorized results.

### Isolated local identity probe

`foundry/service/delegated_sql_poc.py` implements the first identity experiment,
not the hosted exploration API. Run it on a trusted operator workstation with
the existing test/client dependencies and ODBC Driver 18 installed:

```bash
.venv/bin/python foundry/service/delegated_sql_poc.py \
  --config .azure/delegated-poc/probe.local.json
```

The probe uses a dedicated native application's Government authorization-code/
PKCE sign-in, validates the API token's signature, issuer, tenant, audience,
version, expiry, delegated scope and approved client/user, then performs
certificate-backed OBO for `https://database.usgovcloudapi.net/.default`.
It creates a fresh in-memory confidential-client cache, disables ODBC pooling
before its first connection, and closes its cursor/connection on success or
failure. There is no client-secret, CLI-token, managed-identity or model fallback.
Neither working website nor its registrations need changing.

Prepare **separate, single-tenant** API and native-client registrations:

1. Configure the API for v2 tokens, `api://<API-client-ID>` and an admin-consented
   delegated `access_as_user` scope. Upload only the public half of a short-lived
   RSA certificate; keep its private key owner-only on the trusted workstation.
   The initial operator certificate has a 30-day lifetime, not automatic rotation.
2. Discover the Government SQL service principal and its enabled
   `user_impersonation` delegated scope in the actual tenant. Add that permission
   to the API. Do not copy commercial-cloud resource IDs or use an application
   permission.
3. Configure the native client for the exact `http://localhost` redirect and
   the API's delegated scope. Do not enable implicit flow, add a native-client
   secret or register the native redirect as a SPA.
4. An authorized administrator grants the API-to-SQL and client-to-API delegated
   consent for each approved test principal. The initial setup uses
   **principal-specific** consent, not tenant-wide `AllPrincipals`.
   Application consent does not grant Fabric item or SQL data access.
   When adding another principal, create a distinct Graph
   `oauth2PermissionGrant` for that principal and verify both records. The CLI
   `az ad app permission grant` helper replaced the first principal's grant
   during this experiment; do not assume repeated calls append grants.
   Check actual consent after browser sign-in too: an administrator can grant
   organization-wide consent interactively, independently of this setup.
5. Store configuration in ignored private operator storage. An example shape
   (all IDs and targets below are placeholders):

   ```json
   {
     "tenant_id": "11111111-1111-4111-8111-111111111111",
     "api_client_id": "22222222-2222-4222-8222-222222222222",
     "native_client_id": "33333333-3333-4333-8333-333333333333",
     "allowed_user_ids": ["44444444-4444-4444-8444-444444444444"],
     "sql_server": "example.high-datawarehouse.fabric.microsoft.us",
     "sql_database": "synthetic_lakehouse",
     "certificate_path": "certificate.pem",
     "private_key_path": "key.pem"
   }
   ```

Certificate/key paths are relative to the configuration file. Never commit or
upload the private configuration, key, tokens or identity-bearing output.
The existing runtime-only image builder excludes this local probe and its
configuration; it is not deployed with the application.

Each run opens a new sign-in, prints the SQL login/database user, and reads only
fixed synthetic evidence counts by program from `dbo.qm_gold_exposure_evidence`
for `2026-12-01`, limited to 10 programs and a 15-second query timeout. The
optional restricted-view test below uses a second fixed source. The probe accepts
no user/model-generated SQL and sends no results to Foundry. Compare the returned
SQL identity to the selected test account. Counts reflect **Fabric permissions**,
not the hosted demo's Program 001 policy; a privileged test user may see more
synthetic programs. This is not a full permission inventory or authorization
migration.

Test a permitted operator first, then a second approved account without Fabric
access. Confirm both reach OBO and the second cannot retrieve evidence. A failed
connection alone does not prove a permission denial: distinguish account,
licensing, network and service failures using approved platform diagnostics.
After explicitly approved minimal item/table grants, repeat with the second
account and check expected differences. Record observations privately. A single
successful user, or an account with no access, does not complete the two-user
positive-access exit criterion. Full row/column and revocation tests remain
separate work.

For the approved limited-access test, an administrator creates this additive
view and grants only view SELECT to the second account:

```sql
CREATE VIEW [dbo].[qm_poc_program_001_exposure]
AS
SELECT [ProgramId], [AsOfDate], [IsSynthetic]
FROM [dbo].[qm_gold_exposure_evidence]
WHERE [ProgramId] = N'DEMO-PROG-001' AND [IsSynthetic] = 1;
GO
GRANT SELECT ON OBJECT::[dbo].[qm_poc_program_001_exposure]
TO [<approved-test-user-UPN>];
```

Do not overwrite an existing view or grant underlying-table SELECT as a
workaround. Use Fabric's supported external-principal resolution; the grant
creates the database principal/CONNECT in this tested environment. Basic
Lakehouse Read is still required separately.

```bash
.venv/bin/python foundry/service/delegated_sql_poc.py \
  --config .azure/delegated-poc/probe.local.json --restricted-view
```

This mode requires nonempty Program 001-only view evidence, then attempts the
fixed underlying-table query on the same connection. It succeeds only when the
table query fails with SQLSTATE `42000` and a permission error (`229` or `373`).
Unexpected table access, empty/wrong-scope view results, timeouts and network
failures do not count as a successful limited-access test. SQL failures expose
only validated SQLSTATE/native codes, not raw server messages.

**Live local proof - December 10, 2026:** the operator's Government OBO connection
reported the selected user's SQL identity and returned four synthetic evidence
rows each for Programs 001, 002 and 003. A separate account passed API validation
and OBO but initially failed SQL login (`28000` / `18456`); after operator-granted
Lakehouse Read, the probe failed with `42000` / `373`. Following approval, the
restricted view and view-only SELECT were added. The second account's delegated
SQL connection then returned Program 001's four rows through the view, while
direct underlying-table access was denied. Both working websites were left on
their existing managed-identity paths. All 66 service tests passed.

This establishes the **local two-user OBO/SQL identity and object-permission
experiment**, not the hosted exploration exit criterion. Program filtering in a
view is not a completed migration of the demo's authorization model, and does
not cover all joins, row/column policies, revocation or concurrent-user scenarios.
The gated hosted probe below is the next implementation step; do not enable
general exploration or remove existing program policies based on this proof.

After testing, remove the dedicated consent grants/registrations when no longer
needed and securely remove the local private key through the operator's approved
process. Do not delete the working website registrations or change its grants.
For long-lived hosted deployment, design protected credential storage and
rotation separately; a local unencrypted owner-only key is not that design.

References: [OBO flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow)
and [MSAL confidential client](https://learn.microsoft.com/en-us/python/api/msal/msal.application.confidentialclientapplication).

### Default-off hosted identity probe

**Local implementation only:** no Key Vault, role assignment, hosted setting,
registration or deployment was created/changed for this step. Live hosted
OBO/Key Vault acceptance remains pending separate operator approval.
Local validation passed 74 service tests, 30 SQL-tool tests, 35 browser tests,
dependency consistency, Bicep compilation and whitespace checks. Browser tests
used a session-local ALSA library without a system package installation. Runtime
context/COPY sources are tested, but an actual container build remains pending:
Docker is unavailable locally and no cloud image build was approved.

The application can expose `POST /delegated-probe` when
`QUARTERMASTER_DELEGATED_PROBE_ENABLED=true`. Otherwise the route is absent
(404) and no probe credentials are loaded. This is a fixed synthetic identity
experiment, not arbitrary SQL or general chat. Its supported modes are
`{"mode":"evidence"}` and `{"mode":"restricted_view"}`; extra fields are rejected.
Both use the same fixed queries/snapshot as the local probe. Restricted mode
also requires direct-table permission denial.

The endpoint accepts the **separate OBO API's audience**, approved caller IDs,
and explicit test-user admission list, not the browser demo's audience or
program mapping. The dedicated native client acquires that API token through
Government Entra authorization-code/PKCE. The existing browser still requests
the original demo API token and has no new exploration control.

Each request independently validates the caller, retrieves a pinned certificate
secret through the app's managed identity, performs OBO with a fresh in-memory
MSAL cache, and opens/closes its own SQL connection. SQL receives only the
user-delegated token. Managed identity is used for **Key Vault**, never as a data
fallback for this endpoint. Hosted `/ask` now requires certificate-backed OBO
for the same API audience. `QUARTERMASTER_DELEGATED_CHAT_ENABLED` defaults to
`true`; explicit disablement fails startup. ODBC pooling is disabled before any SQL
connection; both routes share the existing two-request per-process concurrency
bound. This is not a distributed limiter.
The identity/evidence query timeout is 15 seconds; endpoint/model discovery,
OBO, Key Vault and connection operations also have bounded individual timeouts,
not a single end-to-end deadline.

Before any **validation-only** activation, separately approve:

1. A Government Key Vault and its network/egress policy. Store exactly one PEM
   public certificate and its matching unencrypted RSA private key together in
   a protected secret. No PFX/password parser is provided. Register the public
   certificate on the dedicated OBO API and plan renewal before expiry; the
   original local certificate is short-lived, not an automatic rotation design.
2. Read permission for the validation app's system-assigned identity scoped
   to that specific secret (for example, an approved secret-scoped Key Vault
   Secrets User assignment). Do not grant vault-wide administrator access or
   broaden its existing Fabric permissions. The private key is exported into
   server memory for MSAL signing, so this is not non-exportable/HSM signing.
3. Explicit per-test-user delegated consent on both hops and separately
   verified Fabric item/SQL access. Preserve the local proof's restricted view;
   do not grant the service identity access as a delegation workaround.
4. An image containing `delegated_identity.py`, `delegated_probe.py` and the
   declared MSAL/Key Vault/cryptography dependencies. The runtime-only builder
   includes these modules but still excludes local interactive clients,
   operator files, private keys and live test results.

Configure privately, using placeholders only in source:

| Setting | Required enabled value |
|---|---|
| `QUARTERMASTER_DELEGATED_PROBE_ENABLED` | `true` |
| `QUARTERMASTER_DELEGATED_API_CLIENT_ID` | Dedicated OBO API client ID, different from the demo API |
| `QUARTERMASTER_DELEGATED_ALLOWED_CLIENT_IDS` | JSON array containing the approved dedicated native client ID |
| `QUARTERMASTER_DELEGATED_ALLOWED_USER_IDS` | Private JSON array of approved test-user object IDs |
| `QUARTERMASTER_DELEGATED_CHAT_ENABLED` | Required behavior for `/ask`: defaults to `true`; `false` is rejected |
| `QUARTERMASTER_DELEGATED_CHAT_API_CLIENT_ID` | Optional `/ask` OBO API client ID; defaults to `QUARTERMASTER_API_CLIENT_ID` and should match browser audience |
| `QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL` | `https://<vault>.vault.usgovcloudapi.net/secrets/<name>/<32-hex-version>` |

The probe uses the existing configured SQL server/database, captured at startup,
with no request-time environment mutation. Only Government vault URLs with an
explicit version are accepted; latest/versionless URLs, commercial vaults,
query strings and alternate hosts are rejected. The PEM is retrieved and
validated per request, not stored in app settings, images or the repository.
There is no filesystem, CLI, client-secret or other credential fallback.
The reference Bicep keeps the probe default-off but requires delegated `/ask`
and a pinned certificate URL. It does **not** create a
vault, upload credentials, grant secret access or configure Entra consent.
Its private `delegatedProbeAccess` parameter is an object containing the
`allowedUserIds` array.

For hosted acceptance, use the dedicated native-client token in memory with a
no-redirect HTTPS client against the approved validation hostname. Do not paste
tokens into a terminal command, browser console, GitHub issue or test artifact.
Run both modes with the appropriate two accounts and verify the SQL identity,
permitted results and denial boundary. Repeat concurrent-user isolation,
unassigned/wrong-audience/expired-token, consent/reauthentication, Key Vault
unavailability, certificate expiry, SQL-denial and timeout scenarios before
claiming live hosted readiness. Local fixtures test these routing and isolation
mechanisms but do not replace real Government-cloud acceptance.

Responses are `401` for invalid API authentication or an OBO consent/
reauthentication requirement, `403` for an unapproved caller or recognized SQL
permission/login rejection, `422` for unsupported input, `429` for capacity,
`502` for unverified probe results, and `503` for other dependency failures.
Errors include a request ID, never raw provider messages, claims challenges,
tokens or key material. Recognized SQL login failure alone does not identify
the exact missing permission. This proof returns a reauthentication instruction;
automated Conditional Access claims-challenge handling is future work.

To disable the probe, set its enable flag to `false` and restart, confirming the
route returns 404 and `/ask` is unchanged. For image rollback, restore the saved
digest and matching settings; preserve the demo's identities and program
policies. Certificate rotation creates a new registered certificate/secret
version and explicitly updates the pinned URL after validation. Cleanup of
dedicated registrations, consent, vault secrets and test grants requires its
own approved operational step.

## 2. Make Fabric authorization authoritative

The current application enforces program access through
`QUARTERMASTER_PROGRAM_POLICIES`, parameterized SQL filters, and evidence checks.
Do not remove those protections before equivalent required restrictions exist
in Fabric and have been verified through the new query path.

Required work:

- Inventory existing program restrictions and intended user/group access.
- Configure appropriate Fabric item access and SQL object, row-level, and
  column-level permissions for the chosen endpoint.
- Verify restrictions using the actual delegated user connections.
- Separate application admission checks from data authorization in the API.
- Once equivalent protections pass acceptance checks, remove the dependency
  on application program mappings for the new exploration mode.

Power BI semantic-model security and measures do not automatically apply to
direct SQL access against underlying data. SQL exploration must rely on the
security enforced by the SQL endpoint.

If future questions require semantic-model measures or model-specific security,
design a separate supported semantic-model query path. Do not silently
substitute SQL and claim equivalent semantics or authorization.

## 3. Add general schema discovery and read-only querying

The current three tools and rigid answer schemas cannot support arbitrary
analytical questions. Introduce a separate exploration workflow rather than
loosening the existing domain tools.

Candidate tools:

| Tool | Purpose |
|---|---|
| `list_data_sources` | List supported, accessible sources within the configured exploration scope |
| `describe_tables` | Retrieve authorized table/column metadata and available relationship context |
| `execute_read_query` | Execute a validated, bounded read query as the signed-in user |

For the first release, support only the currently configured SQL endpoint and
database. Listing sources can initially describe that configured scope.
Automatic discovery across Fabric workspaces is separate work requiring
delegated Fabric API access, permission checks, and supported Government APIs.

Required work:

- Discover metadata under the same user identity used for execution.
- Supply useful table descriptions, relationships, and business definitions.
- Replace the exactly-one-tool-call constraint with a bounded discovery,
  query, and answer loop for exploration mode.
- Allow clarification when a question or business definition is ambiguous.
- Validate generated SQL in backend code using an appropriate SQL parser and
  explicit supported constructs, not prompt instructions or keyword matching
  alone.
- Reject writes, DDL, executable procedures, unsupported external access, and
  other operations outside the supported read-query contract.
- Resolve targets through server-controlled endpoint configuration; do not let
  model arguments select arbitrary hosts or credentials.
- Enforce query timeouts, result row/byte limits, tool-call limits, and model
  usage limits.
- Bound tool results before sending them to Foundry.
- Treat retrieved data and descriptions as untrusted content, not instructions.
- Clearly identify truncated results, unavailable sources, and failed queries.

Database permissions remain the data authorization boundary. Query validation
adds an application-level read-only restriction even for users who otherwise
have write permissions.

## 4. Generalize API responses and browser presentation

Add a general exploration response contract containing:

- Answer text grounded in returned results.
- Optional tabular results.
- Source references identifying the queried database and relevant objects.
- Limitations, ambiguity, and truncation notices.
- Request/correlation ID.

Update the browser to present these responses without expecting supplier,
program, obsolescence, or material-readiness evidence shapes. Keep output
rendering safe; do not insert model-generated HTML directly into the page.

Continue using the existing Government sign-in foundation. Add handling for
delegated-consent or reauthentication requirements and replace program-specific
access-denied messages in exploration mode.

Conversation history is not required for the initial release. If added later:

- Isolate conversations by validated tenant and user.
- Reauthorize each new data query.
- Define retention and deletion behavior for prompts, results, and answers.
- Account for previously retrieved data remaining in conversation history
  after a user's data access changes.
- Do not use shared answer, schema, or result caches that bypass user access.

## 5. Preserve the existing demo

Introduce a separately gated **Explore data** mode while retaining the existing
bounded supply-chain workflow.

The existing demo retains its program policies, deterministic calculations and
checked evidence behavior. The user approved migration of all hosted Fabric
retrieval on December 11; the former managed-identity SQL path is now removed.
See the [migration and acceptance gate](customer-deployment.md#mandatory-user-delegation-correction---december-11-2026).

Neither supply-chain nor exploration may route through managed-identity SQL
when delegation fails. Keep the capability-specific limits explicit without
changing the shared user-delegated identity rule.

Update configuration documentation, infrastructure parameters, runtime image
inputs, and dependency manifests as required by the implementation. Do not
place credentials, user mappings, or tokens in source control or images.

## Implementation sequence

1. Prove Government OBO token exchange and a user-authenticated SQL connection.
2. Establish and verify required Fabric SQL permissions for test users.
3. Add request-scoped delegated data access behind an exploration feature gate.
4. Add schema discovery and validated read querying for one database.
5. Add bounded agent orchestration and a generic response contract.
6. Add exploration UI and focused automated tests.
7. Complete live Government-cloud acceptance checks before enabling the mode.
8. Expand to additional databases/workspaces or semantic models only as
   separately validated capabilities.

## Acceptance criteria

### Identity and authorization

- Two users with different permissions receive different authorized results.
- A user without required item/SQL access cannot retrieve data.
- Restricted rows and columns remain inaccessible through direct queries,
  joins, aggregations, and metadata discovery as applicable.
- Removing access affects subsequent queries according to the platform's
  documented propagation/token behavior; measure and document that behavior.
- Missing, invalid, expired, wrong-audience, wrong-tenant, and unapproved-client
  API tokens remain rejected.
- Delegation failures do not fall back to the service identity.
- Concurrent users do not share tokens, connections, results, or conversations
  (customer-owned deployment acceptance; permanently outside the current
  operator's test backlog).

### Query and answer behavior

- Questions outside the three existing supply-chain intents can be answered
  from authorized tables.
- Ambiguous questions can request clarification rather than inventing meaning.
- Writes and unsupported SQL constructs are rejected by backend enforcement.
- Large or expensive queries terminate within configured limits.
- Answers reflect returned evidence, with source and truncation disclosures.
- Unsupported sources and permission failures produce useful, sanitized errors.
- Retrieved content cannot change tool authorization or execution rules.

### Regression and deployment

- Existing supply-chain mode and its tests retain their current behavior.
- Automated API/tool/UI tests cover the new workflow and identity isolation.
- Live acceptance verifies OBO, Fabric enforcement, and failure handling;
  mocked tests alone are insufficient.
- Review logging, retention, model processing boundaries, and customer
  data-handling approvals before using non-synthetic data.
- Deployment has an explicit enable/disable mechanism and rollback procedure.

## Open decisions before implementation

- Initial endpoint/database and which tables contain the intended data.
- Required program-level restrictions to enforce in Fabric.
- API confidential-client credential and consent approach.
- Business definitions and relationships needed for useful answers.
- Whether initial exploration is single-turn or conversational.
- Scope and approval process for later cross-workspace discovery.

## Microsoft references

Revalidate Government-cloud availability and authentication requirements at
implementation time:

- [Fabric GCC High availability](https://learn.microsoft.com/en-us/fabric/enterprise/us-government-community-cloud-high)
- [SQL granular permissions](https://learn.microsoft.com/en-us/fabric/data-warehouse/sql-granular-permissions)
- [SQL row-level security](https://learn.microsoft.com/en-us/fabric/data-warehouse/tutorial-row-level-security)
- [Microsoft identity platform OBO flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow)
- [Azure Government models](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/azure-government)
