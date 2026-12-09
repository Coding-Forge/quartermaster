# Fabric permission-aware chat development plan

## Goal

Extend the existing Quartermaster application with general-purpose, read-only
questions over Fabric data. Fabric should authorize data access using the
identity of the user authenticated to the application, rather than the
application's managed identity.

Target Azure Government / Fabric GCC High without depending on Fabric Data
Agents. This document describes proposed development, not implemented or
validated functionality.

## Current application

The application already provides Government Entra browser sign-in, a
bearer-authenticated FastAPI API, Foundry integration, and Fabric SQL access.
However, its data access and questions are intentionally constrained:

| Area | Current behavior |
|---|---|
| Browser authentication | Government Entra authorization code / PKCE through MSAL |
| API authentication | Validates delegated tokens, tenant, audience, issuer, scope, and approved clients |
| User authorization | `QUARTERMASTER_PROGRAM_POLICIES` maps user object IDs to allowed program IDs |
| SQL identity | App Service managed identity, not the signed-in user |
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

The existing demo should retain its program policies, managed-identity data
path, deterministic calculations, and checked evidence behavior until an
explicit migration is approved.

Exploration must never route through the demo's managed-identity SQL path when
delegated access fails. Keep the two execution paths explicit.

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
- Concurrent users do not share tokens, connections, results, or conversations.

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
