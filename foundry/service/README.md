# Authenticated hosted pilot preparation

**Status: deployed liveness and unauthenticated rejection verified; authenticated execution pending.** Following the initial preparation-only phase, the user created the registry and Web App, ran the cloud build, and configured identities and caller authentication settings. Project-scoped Foundry access and a single-table SQL grant were separately approved and applied. Network access is now restricted to the approved caller's single public IP for testing. A local browser-authentication test client is prepared; actual sign-in and the hosted Gold/agent round trip remain pending.

## Current pilot state (December 8, 2026)

- ACR Basic `containerregistyforge` and Linux B1 plan `quartermaster-api-forge` are in `Fabric-RG`, US Gov Virginia. Web App `quartermaster-api-app` is in `quartermaster-api-app_group` and reuses that plan; do not delete `Fabric-RG` as pilot cleanup.
- User-run ACR Task `ha1` built and pushed Linux AMD64 image `containerregistyforge.azurecr.us/quartermaster-api:pilot`. The reported digest was `sha256:6549dec4388e7eb1639d5df8b8d088e28e79b00a6022832607b028dd22628d0c`. A successful build does not prove container startup or backend connectivity.
- The main site container targets port `8000`. User-assigned identity `ua-id-af77` is configured for image pull and has registry-scoped `AcrPull`; registry admin credentials remain disabled. The Web App also has a system-assigned identity for Foundry and Fabric.
- The existing `quartermaster` API registration was reused: single tenant, v2 access tokens, delegated admin-consent-only `access_as_user`. Separate single-tenant `quartermaster-pilot-client` has native redirect `http://localhost`; the user granted its delegated API permission.
- Saved service settings parse successfully. Checks verified the expected tenant/API audience, only the approved pilot client, only the selected user with `DEMO-PROG-001`, the Government SQL hostname format, a nonempty database name, and pinned agent version `1`. No caller identifiers or credentials are recorded here.
- With explicit user approval, the assistant assigned **Foundry User only at the `quartermaster` project scope** to the Web App's system-assigned identity and verified the assignment. This is a pilot compromise: Foundry User allows agent development/modification, not just invocation. No parent-account, resource-group, or subscription assignment was made.
- With separate explicit approval, the assistant granted `SELECT` on only `dbo.qm_gold_exposure_evidence` to `quartermaster-api-app`. The SQL catalog confirmed the external principal, that table grant, and a platform-created database `CONNECT` grant. No explicit `CREATE USER`, other-table permission, data write, workspace membership, or item-sharing change was made. This service-level table permission covers all rows; the API separately enforces caller-specific Program 001 scope.
- The user was guided through Lakehouse sharing for `quartermaster-api-app` with all additional SQL/Spark permissions unchecked. That item permission has not been independently read back. Real hosted identity calls, browser token issuance, and end-to-end positive/negative authenticated API tests still require completion. The operator successfully read the expected 12 Gold evidence rows using the SQL endpoint/database configured on the host; this is not a managed-identity test.
- With user approval, public access was enabled only for the selected caller's `/32` allow rule at priority `100`, with unmatched traffic denied. Read-only checks confirmed exactly that one allow rule and SCM inheritance of main-site rules. The standalone SCM default still reports Allow, but SCM is configured to use the main rules; do not disable inheritance without separately reviewing SCM restrictions. No caller IP is recorded in source.
- Live, certificate-validated HTTPS checks from the permitted terminal returned `200 {"status":"up"}` for `/healthz` and `401` for an unauthenticated `/ask`. This establishes deployed process liveness and missing-token rejection, not Foundry/SQL access or denied access from a second network.

## Selected direction and cost

Use App Service Linux **B1** and ACR **Basic** in **US Gov Virginia**. A container packages Python, the agent dispatcher, and ODBC Driver 18 without depending on the host's built-in driver inventory. The managed Foundry prompt agent remains unchanged; this is not Foundry Hosted Agents.

Initial read-only Government subscription checks on December 8, 2026 advertised B1/S1 Linux App Service availability in Virginia, Arizona, and Texas, and registry availability in those regions. At that preparation stage both `Microsoft.Web` and `Microsoft.ContainerRegistry` were `NotRegistered`. The subsequent user-created pilot and successful ACR build are recorded above; these do not establish availability of other SKUs/features.

The public [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) returned:

| US Gov Virginia meter | USD retail rate | Illustrative month |
|---|---|---|
| App Service Basic Plan - Linux, B1 | $0.0316/hour | $23.07 at 730 hours |
| Container Registry, Basic Registry Unit | $0.208/day | $6.33 at 730/24 days |

Combined baseline is approximately **$29.40/month**, before model usage, image builds, extra storage, network transfer, telemetry, taxes, and contract-specific prices/discounts. These are estimates, not a budget cap or billing quote. A stopped app does not eliminate the App Service plan charge; registry charges also continue while the registry exists.

Functions remains an alternative, but its exact Government plan availability, driver packaging, and runtime limits were not validated. AKS/VM hosting would introduce unnecessary operations for this small pilot. No assumption is made about Container Apps availability.

This design uses a public `*.azurewebsites.us` endpoint, currently limited to the approved test IP. It is not private networking. ACR Basic does not provide a private-registry design; a private-only requirement needs a revised SKU/network/cost plan.

## Request and identity flow

```text
Approved interactive client
    -> Government Entra delegated API token
    -> HTTPS POST /ask
    -> RS256 signature, tenant, issuer, audience, expiry, scope and client checks
    -> server-controlled per-user program policy
    -> managed identity -> Foundry prompt agent
    -> local-in-container dispatcher -> scoped Gold SQL SELECT
    -> checked structured facts -> deterministic answer
```

`hosted.py` accepts only a JSON `question` field of 1..4,000 characters. Caller-supplied scope/identities/extra fields are rejected. `x-ms-client-principal` and other asserted identity headers are not trusted. Program permissions come from a server-controlled mapping keyed by the validated token's tenant-local `oid`, never from display name, email, model output, or body fields.

The pilot accepts **v2 delegated access tokens** with the correct API audience, Government issuer, an approved `azp` client, and the `access_as_user` scope. App-only tokens and users without a configured program policy are denied. A token proves authentication; it does not itself assign program access.

Only the selected tenant's fixed Government JWKS URL is used. Token-provided issuer/key URLs do not control discovery. The initial caller policy should grant only `DEMO-PROG-001`, retaining the existing cross-program exclusion test. The scope is controlled by the app operator; this is not a self-service entitlement system.

Outgoing Foundry and SQL authentication uses `ManagedIdentityCredential` only, with Government scopes. No Azure CLI, environment client secret, or API-key fallback is available in hosted execution. The App Service system-assigned identity is distinct from the existing Foundry project's managed identity and application registration.

Two concurrent questions are permitted per process; excess work receives HTTP 429. This is not a distributed rate limiter or a denial-of-service defense. Foundry/SQL operations retain their existing timeouts, row limits and two-request agent bound. Failures return a correlation ID without backend error details. Access logs are disabled in the container command; application warnings contain only correlation ID and exception class. Review platform logging separately before deployment.

`GET /healthz` is an unauthenticated liveness check only. It reports no configuration or data and does **not** prove SQL, Foundry, or managed-identity readiness. Interactive API docs are disabled.

## Server configuration

Configure these only in App Service settings/approved configuration storage, not in source control or an image:

| Variable | Required value |
|---|---|
| `AZURE_GOV_TENANT_ID` | Government tenant GUID |
| `QUARTERMASTER_API_CLIENT_ID` | Client ID of the API app registration, used as token audience |
| `QUARTERMASTER_ALLOWED_CLIENT_IDS` | JSON array of approved interactive client application GUIDs |
| `QUARTERMASTER_PROGRAM_POLICIES` | JSON object mapping allowed user object IDs to program-ID arrays |
| `QUARTERMASTER_SQL_SERVER` | Existing Lakehouse SQL hostname ending in `.high-datawarehouse.fabric.microsoft.us` |
| `QUARTERMASTER_SQL_DATABASE` | Existing Lakehouse SQL database/catalog |
| `QUARTERMASTER_AGENT_VERSION` | Explicit tested version, currently `1`; change only after a separately approved new-version rollout |
| `QUARTERMASTER_SQL_SCHEMA` | Optional; default `dbo` |
| `QUARTERMASTER_PROJECT_ENDPOINT` | Optional; defaults to the existing Government project |
| `QUARTERMASTER_AGENT_NAME` | Optional; defaults to `quartermaster-program-exposure` |

For example, a policy shape is `{"<user-object-guid>":["DEMO-PROG-001"]}`. Replace placeholders in runtime configuration only. No actual user identifiers are supplied by this preparation. Do not copy the existing Quartermaster application's client secret or Foundry API key into the hosted app.

## Approval and deployment gates

1. Approve billable provisioning, final resource names, and deployment scope. Prefer a dedicated pilot resource group so eventual cleanup cannot remove existing Fabric/Foundry resources. Nothing in this directory provisions resources.
2. Register the required providers and create the registry, plan, and app only after approval. Keep the app non-public or ingress-restricted during initial setup; enable HTTPS-only, current TLS, the intended port (`8000` / `WEBSITES_PORT` for the custom-container setup), and a system-assigned identity before admitting pilot users.
3. Configure an approved Government Entra API registration with v2 access tokens, delegated `access_as_user`, and explicitly approved interactive clients. The pilot reuses `quartermaster` as the API and has a separate `quartermaster-pilot-client` for sign-in. Establish the required consent process; no broad client consent or tenant setting changes are implied. Supply the audience, clients, and immutable user/program policy to the app. Do not use device-code login, which this tenant previously blocked.
4. Approve and apply minimum runtime identity permissions. ACR image pull requires scoped `AcrPull`. Foundry conversation/Responses access must be tested with the existing project endpoint. The built-in Foundry Agent Consumer role advertises endpoint invoke/interact actions, but those alone have not been proven sufficient for this runner's project-level conversation operations. Choose/validate a suitably scoped role; do not silently assign a broader role as a fallback.
5. Grant the runtime identity only the required Fabric item connection permission and SQL `SELECT` on `qm_gold_exposure_evidence`, subject to Government support validation. Avoid workspace Admin/Contributor and broad data-read grants. [Fabric granular permissions](https://learn.microsoft.com/en-us/fabric/data-warehouse/sql-granular-permissions) require item Read or suitable workspace access for connectivity; SQL grants alone are not sufficient. Fabric implicitly creates principals during grants: do not copy Azure SQL `CREATE USER` recipes. Any service-principal bootstrap/tenant-setting requirements must be validated explicitly for this GCC High Lakehouse endpoint, not assumed from commercial Warehouse examples.
6. Build a Linux AMD64 image and validate ODBC imports/runtime behavior. The user completed the image build through ACR Tasks; hosted runtime behavior remains unverified. No local Docker/Podman executable was available during preparation. The root `.dockerignore` allowlists only the runtime source/dependency files.
7. Pull the image using the app identity and test from the actual host: Government SQL token acquisition, TLS connection, Gold read, denied non-Gold access, Foundry invocation, image pull, and network reachability. Existing user-identity tests do not establish any of these managed-identity results.
8. Test invalid/no token (401), valid but unassigned user (403), unauthorized client/scope/tenant, request-supplied scope, Program 002 exclusion, unknown supplier/snapshot, concurrency limits, and backend failure. Confirm no secrets/questions/evidence enter platform logs unintentionally. Validate the public HTTPS endpoint only after authentication configuration is in place.

The existing Fabric capacity is in Texas, while this proposed host and Foundry are in Virginia. Existing local connectivity does not validate host-to-Fabric cross-region connectivity or associated latency/egress costs.

## Local browser-authenticated smoke check

`pilot_client.py` performs one fixed synthetic request to the deployed pilot. It uses MSAL's browser authorization-code/PKCE flow with the Government tenant authority and only the API's delegated `access_as_user` scope. It does not use device-code login, API keys, client secrets, or Azure CLI tokens. Its token cache is process-memory only; neither access tokens nor raw sign-in errors are printed.

Run from the repository root in a chosen virtual environment:

```bash
python -m pip install -r foundry/service/requirements-client.txt
python foundry/service/pilot_client.py \
  --client-id "<quartermaster-pilot-client-application-id>"
```

The tenant defaults to `AZURE_GOV_TENANT_ID`. The API audience defaults to `QUARTERMASTER_API_CLIENT_ID`, or the existing `QUARTERMASTER_CLIENT_ID` because the pilot reuses that API registration. Explicit `--tenant-id` and `--api-client-id` flags are also available. Only the public pilot-client application ID is supplied as `--client-id`; no secret is required. Do not copy tokens into terminal arguments or chat.

Complete sign-in as the selected Government user in the browser. The client waits up to five minutes for sign-in and up to three minutes for the single API request; it makes no automatic API retry. WSL uses `powershell.exe` when available to open the Windows default browser; no browser or shell configuration is persisted. The native redirect must remain `http://localhost`.

The fixed HTTPS API destination cannot be overridden through command-line options, and redirects are not followed with the bearer token. Responses are size-bounded. A successful smoke check requires Program 001 only, BOM 001 evidence, the fixed supplier/snapshot/delay, pinned agent version, and an uncalculated schedule-impact flag. It prints a PASS line, request ID, and the synthetic answer. An HTTP failure prints only its status and, if available, a validated correlation UUID; no token or raw error body is dumped.

This request can incur normal charges on the existing Foundry deployment. Keep IP restrictions in place; do not enable all-network access to make the client work. After testing, disable public access again if the temporary test window is over. No image rebuild is needed for this local-only client, which is excluded from the runtime build context.

Seven new local client tests passed alongside the ten service tests, including no API request after failed sign-in, no token in output, Government authority/scope wiring, actual redirect rejection with a local test server, error redaction, bounded reads, and rejection of wrong-scope evidence. These tests do not establish that a real user has signed in or that a managed-identity SQL/Foundry request has succeeded.

## Interactive terminal demo

Add `--interactive` to the same client command to sign in once and enter questions:

```bash
python foundry/service/pilot_client.py \
  --client-id "<quartermaster-pilot-client-application-id>" \
  --interactive
```

The same tenant/API flags and environment defaults apply. Without `--interactive`, the fixed smoke check and its strict PASS criteria remain unchanged. `--expected-agent-version` defaults to `1` and checks the version returned by the host; it never chooses or deploys a version.

At `You>`, enter a synthetic supplier-exposure question with an explicit supplier ID, snapshot date, and hypothetical delay, for example:

```text
Which programs are exposed if DEMO-SUP-001 slips 30 days? Use the snapshot 2026-12-01.
```

Each question is a separate API request and independent agent invocation, not a multi-turn conversation. Follow-ups such as "what about 90 days?" must repeat the supplier and snapshot. Only the deployed exposure tool is currently supported. The separately prepared obsolescence tool requires the rollout below; supplier-risk scoring, arbitrary SQL, and schedule-impact calculations remain unsupported. Changing delay changes hypothetical context, not dependency membership.

Answers and request IDs are printed without the fixed smoke-check PASS label. Program scope stays server-controlled; the client cannot broaden access. Blank input, `/help`, `/exit`, and `/quit` make no API request. Questions are limited to 4,000 characters. EOF or Ctrl+C at the prompt ends the session. Request errors are reported without automatic retries; HTTP 401 ends the session so the operator can rerun and sign in again. Tokens stay in process memory, with no disk cache or automatic refresh.

Each submitted question can incur normal model charges. Use synthetic data only. This local-only mode needs no image rebuild, API changes, or permission/network changes, and does not complete the outstanding hosted negative-access tests.

## Obsolescence rollout (prepared, not yet deployed)

Local source now supports synthetic sole-source EOL-window questions. **The live
version-1 pilot does not yet support them.** No lifecycle tables, SQL grants,
managed agent versions, images, or App Service settings were changed by preparing
this feature.

Apply these stages only after the relevant operator approval:

1. Import/run `fabric/notebooks/build_obsolescence.ipynb` in the existing default
   Lakehouse, following its confirmation guard and the
   [verification queries](../../fabric/notebooks/README.md#additive-synthetic-lifecycle-dataset-prepared-not-yet-deployed).
   It adds only the new lifecycle/obsolescence tables; do not overwrite the working
   dependency tables.
2. Separately approve and grant the App Service system-assigned identity `SELECT`
   on **only** `dbo.qm_gold_obsolescence_evidence` (use the actual schema).
   Retain the existing exposure-table grant. Do not grant Bronze/Silver access,
   broad database reads, workspace roles, or new caller program access.
3. Explicitly create and locally test a new
   [two-tool agent version](../agents/README.md#opt-in-obsolescence-version-prepared-not-yet-deployed),
   recording the returned numeric version. Version `1` is not altered.
4. Approve an AMD64 image rebuild and rollout with a new image tag/digest. The
   Dockerfile and build-context allowlist now include `obsolescence.py` and the
   additional prompt. Deploy that compatible image while still pinned to version
   `1`, then set `QUARTERMASTER_AGENT_VERSION` to the verified new version.
   Do not point the old image at the new agent: it cannot dispatch the added tool.
5. Restart the interactive client with `--expected-agent-version "<returned-version>"`
   in addition to the existing sign-in flags. This verifies the host switched;
   the flag cannot make a version-1 host support EOL questions.

With the upgraded host, ask:

```text
Which sole-source parts on DEMO-PROG-001 reach end of life within 18 months of 2026-12-01?
```

Expect only `DEMO-PART-001`, EOL `2027-06-01`, window through `2028-06-01`.
A 24-month horizon additionally includes `DEMO-PART-005`, EOL `2028-07-01`.
Dates are invented synthetic fixture inputs, not manufacturer notices or
predictions. Program access stays server-controlled. Also rerun the original
supplier-exposure check with `--expected-agent-version "<returned-version>"`.

Rollback retains the additive tables and existing version `1`: pin the host back
to `1`, and restore the previous image if needed. No table deletion is needed.
Cloud execution, SQL metadata synchronization, container build, and the new managed
version still need actual validation; local tests do not establish those results.

## Local validation and later image build

In a chosen virtual environment:

```bash
python -m pip install -r foundry/service/requirements-test.txt
python -m unittest discover -s foundry/service -p 'test_*.py'
python -m unittest discover -s foundry/agents -p 'test_*.py'
python -m unittest discover -s foundry/tools -p 'test_*.py'
```

The service tests use generated test signing keys and in-process requests; they neither provision resources nor authenticate real callers. Hosted end-to-end operation remains unverified. For a separately approved local rebuild when a build engine is available, run from the repository root:

```bash
docker build --platform linux/amd64 -f foundry/service/Dockerfile -t quartermaster-api:pilot .
```

Base image and package versions must be pinned/scanned according to deployment policy before a production release. Package repositories used during image construction are software supply-chain dependencies, not inference endpoints or an authorization to send application data outside the Government environment.

## Supplier-risk rollout (prepared, not yet deployed)

The live agent version `2` and image `quartermaster-api:obsolescence-ha2` support
supplier dependency and EOL-window questions. The new evidence-only risk tool is
**local preparation only**. No new table, grant, agent version, build, or App
Service change was made while preparing it; asking the live version-2 agent a
supplier-risk question is not yet supported.

After the relevant separate approvals:

1. Import/run `fabric/notebooks/build_supplier_risk.ipynb` against the existing
   default Lakehouse. Follow its confirmation guard and
   [verification queries](../../fabric/notebooks/README.md#evidence-only-supplier-risk-inputs-prepared-not-yet-deployed).
   It creates only `qm_gold_supplier_risk_evidence` (12 starter rows); do not
   reload/overwrite existing tables.
2. Grant the existing runtime identity `SELECT` on **only**
   `dbo.qm_gold_supplier_risk_evidence`, using the actual schema. Retain the
   existing two Gold-table grants; add no source-table permissions, roles,
   caller programs, or network access.
3. Explicitly create and test a
   [three-tool agent version](../agents/README.md#opt-in-supplier-risk-version-prepared-not-yet-deployed).
   Record the returned version; verify risk, supplier-exposure, and EOL questions
   before selecting it on the host. Versions 1 and 2 remain intact.
4. Approve a new AMD64 ACR build and rollout with a unique tag/digest. The
   Dockerfile and allowlist now include `supplier_risk.py` and the additional
   prompt. Use the proven controlled **stop, update, start** sequence rather than
   restarting during a configuration-triggered startup; the preceding rollout
   required that sequence to recover a platform-cancelled MSI startup.
   First deploy the compatible image while still pinned to version `2`, verify
   the actual running image digest and readiness, then select the tested new
   `QUARTERMASTER_AGENT_VERSION` using the same controlled sequence.
5. Restart the interactive client with
   `--expected-agent-version "<returned-version>"`. Test the new question through
   the hosted API and managed identity, then recheck the two existing tool paths.
   Preserve and read back caller settings, image-pull identity, port/startup,
   and network restrictions.

After rollout, the new prompt is:

```text
What drives DEMO-SUP-001's risk as of 2026-12-01?
```

Under Program 001 scope, expect 1/1 sole-source parts, 0/1 current EOL parts, and
0/1 overdue open POs. This is not a score or ranking and does not explain the old
illustrative `RiskScore`. The starter fixture genuinely has no overdue open POs;
the tool must not manufacture a positive signal. No open POs is an undefined share,
not proof of good delivery performance.

The existing client already accepts an explicitly expected newer numeric version;
the flag alone cannot enable a tool on a version-2 host. No auth-flow or
permission-policy changes are needed. Rollback uses agent `2` and the preserved
`obsolescence-ha2` image, retaining the additive Gold table; no deletion is required.
