# Fabric SQL ontology persistence design

**Date:** 2026-12-13
**Status:** Planner APPROVED the preceding corrected design/ADRs; Backend's
remaining release-source date/version finding is amended here.
Same Backend reviewer recheck pending; no approval of this amendment claimed.
**Authority:** Accepted [ADR 0001](../adr/0001-fabric-sql-ontology-persistence.md);
operator-confirmed SQL availability; [plan](../plan.md) S1/S2/S3/S5.

## 1. Scope, evidence and non-authority

This specifies a target, not deployed behavior, executable DDL or permission to
implement/migrate. Fabric SQL database is the system of record for **all
ontology-managed definitions, governance and business records**, not only
Supplier/Part/Program. External sources retain ownership of their own records;
registered imports become managed, source-qualified assertions, not a transfer
of external ownership. Derived Delta/reporting copies are not edit authorities.

The operator supplied a connection and reports workspace `ontology` and database
display name `ontology_catalog`. That supersedes the older README statement
that the database name was only suggested. Display names do not identify the
physical database. No connection, provisioning, permissions or feature support
was verified here. Full server/generated catalog identifiers are intentionally
not reproduced. Store those only in an operator-controlled, untracked profile.
Availability is settled; the qualification questions below are feature/security
questions, not a general availability gate.

Inputs inspected:

| Input | Existing fact and design consequence |
|---|---|
| `.github/copilot-instructions.md`, ADR 0001, plan S1–S7 | Synthetic only; all hosted Fabric reads use certificate OBO; no live operations; S4/S6 remain separately owned. |
| `ontology/contracts/catalog.schema.json`, `validate.py` | JSON Schema 1.0.0 is catalog authority; references, complete composite endpoint mappings and same-source relationships receive extra validation. Definitions are not business rows or grants. |
| `ontology/publication.py` | Local SQLite lifecycle/assignments transact with events. Draft saves increment revisions; lifecycle transitions currently do **not**. Published JSON is retained, but old draft bodies are overwritten. Mock editors cannot review/publish their version; reviewer and publisher may be the same non-editor. |
| `ontology/api/app.py`, `ontology/README.md` | Loopback/test-identity API, strict envelopes, 1 MiB request cap, explicit revisions, fixture-only tools; no authenticated management deployment. |
| `ontology/local_catalog.py`, `offline_demo.py`, `local_tools.py` | Metadata admission differs from program admission; exact pins and bounded execution. Current proof is single-object/single-key, not a general graph executor. |
| `ontology/planning_evidence.py` | Established full-document canonical release hash domain; exporter needs an existing store and is not a migration utility. |
| `ontology/adapters/delegated_sql.py` | Optional request-local delegated reader, maximum 200 evidence rows and 16 projected columns; mock-tested, unwired; no SQL joins or arbitrary source selection. |
| `foundry/service/delegated_identity.py`, `delegated_probe.py`, `foundry/tools/exposure.py`, service README | Government token validation/certificate OBO and TLS helpers; current settings accept Warehouse suffix, not the database suffix. |
| `fabric/notebooks/README.md`, synthetic catalog/evidence fixtures | Current hosted Gold and calculation contracts remain unchanged; multi-table notebook writes are not transactional. Local example has two evidence rows, not the complete hosted Gold dataset. |

The requested path was absent at inspection. Only new architecture/ADR files
are authored; no existing dirty document or implementation is replaced. No
whole-worktree cleanliness claim, test result or independent review is made.
Historical PDF/HTML, plan, runtime, hosted Gold and SQLite remain unchanged.

This original-author amendment addresses the union of seven supplied review
findings: universal mutation generation checks; governed exact dataset bindings;
evidence-contract variants; physically nullable bootstrap heads and endpoint FKs;
unambiguous sealed membership; complete authority recovery journaling; and schema
evolution. Planner's reported proposal-ADR approvals and Backend's ADR 0004
approval are historical dispositions, not approvals of these amendments.
ADR 0004 is unchanged. No author self-review or execution is claimed.

**Non-goals:** deploy the local API, add MCP/discovery services, qualify a model,
rewrite notebooks, add arbitrary graph/SQL queries, replication/CDC, Power BI
integration or native ontology migration. These are not prerequisites.

## 2. Components and flow

Logical components may share one future authenticated service; no new
microservice requirement:

1. **Authenticated boundary:** Government API-token validation, current
   server-owned policy snapshot/epoch and request limits. No `X-Demo-Actor`.
2. **Catalog/governance service:** existing validator, revision-checked lifecycle,
   immutable releases, assignments and editor exclusion. Never trusts approval
   fields supplied in documents.
3. **Managed-record service:** registered row contracts, full composite keys,
   effective-time segments, entity/relationship integrity and classified scope.
4. **Read resolver:** current admission, exact release/assignment, consistent
   recorded checkpoint, explicit effective instant or exact source snapshot.
5. **Delegated database adapter:** protected profile plus caller certificate
   OBO; parameterized bounded reads; separately qualified governed mutations.
6. **Import/calculation coordinator:** stages declared source manifests,
   verifies completeness, then atomically activates a bounded change or sealed
   dataset. Not an unattended application-identity reader.
7. **Audit/integrity and recovery:** transactional change journal; restricted
   security diagnostics; independently controlled manifests/backups and restore.

```text
UI / operator-approved client -> validated caller + current policy
   -> exact pin/catalog resolver -> immutable semantic release
   -> bounded registered plan -> delegated SQL read -> evidence rechecks
   -> deterministic result + pin/hash/checkpoint/source lineage

Authenticated mutation -> expected revisions + validation + authorization
   -> one SQL transaction: new revisions + heads + change + audit -> commit

Approved external snapshot -> staged manifest/rows -> reconcile -> seal/activate
   -> immutable dataset membership -> governed evidence reads
```

No external/source/SQL/audit transaction is presumed distributed. Reads from
external systems are first captured under an explicit snapshot manifest; only
the managed SQL activation is atomic. Failed or incomplete imports are invisible
to active consumers. Model planning sees admitted metadata only, never tokens,
grants, raw audit history or unrestricted rows.

## 3. Physical conventions and ownership

The following are proposed SQL Server-family types, not executed statements.
Their exact Fabric Government behavior is an integration gate (§12).

* `U = uniqueidentifier`, generated internally; `I = nvarchar(128)` logical
  identifier; `V = nvarchar(128)` version; `T = datetime2(7)` UTC;
  `H = binary(32)` SHA-256; `J = nvarchar(max)` validated JSON;
  `B = bigint` positive unless stated; `S = nvarchar(2000)` nonblank text.
* Every column is NOT NULL unless `?` is shown. `PK(...)`, `UQ(...)`,
  `FK(...)` name exact logical keys; all FKs use NO ACTION, never cascade.
  Prefix shorthand below expands to the listed actual columns, not JSON.
* Identifier/string-key comparisons use a qualified case-sensitive binary
  collation (candidate `Latin1_General_100_BIN2`); do not merge case variants,
  trim, case-fold or Unicode-normalize source keys on import. Catalog validator
  rules still apply. Collation/driver round trips need qualification.
* JSON columns require `ISJSON=1` where supported, plus strict trusted validation
  rejecting duplicate keys, nonfinite numbers and invalid encodings. SQL JSON
  syntax checking is not JSON Schema validation.
* Database is single approved tenant, with multiple workspace/source identities;
  explicit tenant/workspace keys still prevent collisions. Cross-tenant use is
  not part of this design.
* `authority_kind varchar(24)` is one of `managed`, `external-assertion`,
  `derived`, `mock-import`. Catalog mappings remain read-only consumer
  declarations; **read_only=true does not prohibit governed store maintenance**.

Identity and policy/owner reference tables contain handles, not passwords,
certificates or permission grants. Operational authorization is external,
protected configuration in the first implementation. A stored owner/policy
handle never grants access by itself.

### 3.1 Database control, identity and audit tables

| Table | Columns, keys and constraints |
|---|---|
| `StoreState` | `singleton tinyint PK CHECK=1`, `store_generation U`, `last_change B CHECK>=0`, `last_authority_change bigint CHECK>=0`, `physical_schema_version V`, `restore_mode bit`. One pre-created row; not caller writable. Generation changes on restore/cutover; recovery/authority fence described in §10.4. |
| `Workspace` | `workspace_uid U PK`, `tenant_id U`, `fabric_workspace_id U`, `display_name S`; UQ `(tenant_id,fabric_workspace_id)`. Display name is not a key. |
| `PrincipalRef` | `principal_uid U PK`, `kind varchar(16)` (`entra-user`,`mock`,`system-import`), `tenant_id U?`, `object_id U?`, `legacy_actor_id I?`. Entra requires both GUIDs and no legacy ID; mock requires legacy ID and no claimed Entra identity. Filtered UQ `(tenant_id,object_id)` for Entra; UQ mock handle in import namespace (below). |
| `ImportNamespace` | `namespace_uid U PK`, `manifest_hash H UQ`, `source_kind I`, `authority_kind varchar(24)`, `history_completeness varchar(16)` (`complete`,`partial`,`baseline-only`,`unavailable`), `notes_ref I`. |
| `LegacyPrincipal` | `namespace_uid U FK ImportNamespace`, `legacy_actor_id I`, `principal_uid U FK PrincipalRef`; PK `(namespace_uid,legacy_actor_id)`, UQ `principal_uid`. This is the namespace for mock handles, not a global ID merge. |
| `OwnerRef` | `owner_ref I PK`, `description S`, `status varchar(16)` (`active`,`disabled`). Catalog owner handle registry; not role assignments. |
| `PolicyRef` | `policy_ref I PK`, `policy_class varchar(16)` (`metadata`,`data`,`records`), `description S`, `status varchar(16)`. No allowlists stored in catalog JSON. |
| `ChangeSet` | `change_seq B PK`, `change_id U UQ`, `request_id U UQ`, `store_generation U`, `actor_uid U FK PrincipalRef`, `recorded_at T`, `action I`, `reason S`, `policy_epoch I`, `origin varchar(16)` (`authenticated`,`mock-import`,`operator-import`,`recovery`), `namespace_uid U? FK ImportNamespace`, `request_hash H`, `previous_hash H?`, `change_hash H`. Immutable after commit; hashes cover canonical change envelope and ordered AuditTarget digests, not themselves. |
| `AuditTarget` | `change_seq B FK ChangeSet`, `ordinal int CHECK>0`, `target_kind I`, `target_uid U`, `prior_revision bigint?`, `new_revision bigint?`, `before_hash H?`, `after_hash H?`, `safe_reason_code I`; PK `(change_seq,ordinal)`. At least one revision ref except security/recovery markers; polymorphic refs verified transactionally against named revision tables. |
| `MutationReceipt` | `request_id U PK FK ChangeSet(request_id)`, `store_generation U`, `request_hash H`, `result_code I`, `result_json J`. Minimal safe response refs; same authenticated subject and scope required to read. Generation equals ChangeSet generation. Request ID remains unique across retained generations; an old receipt cannot be interpreted as current success. |

ChangeSet is the authoritative mutation audit, not a request log.
Authentication failures cannot be inserted using an unvalidated caller's OBO;
they go to a separate protected security log with fixed reason codes.
Read attempts/completions use that log and a required audit receipt before a
response; if the required sink is unavailable, return no data. Ordinary mutation
success requires SQL audit insertion, not merely a diagnostic log line.

### 3.2 Catalog, definitions and governed releases

Every `CatalogRevision` stores the **complete document** and workflow state.
Normalized definitions are deterministic projections at that exact revision;
there is no independently editable parallel definition store.

| Table | Columns, keys and constraints |
|---|---|
| `Catalog` | `catalog_uid U PK`, `workspace_uid U FK Workspace`, `catalog_id I`, `owner_ref I FK OwnerRef`; UQ `(workspace_uid,catalog_id)`. Ownership changes are audited via CatalogRevision, not unaudited overwrites of this current projection. |
| `CatalogVersion` | `version_uid U PK`, `catalog_uid U FK Catalog`, `catalog_version V`, `head_revision B?`, `schema_version V`; UQ `(catalog_uid,catalog_version)`. Physical head is nullable solely for bootstrap; immediate FK `(version_uid,head_revision)` to CatalogRevision when nonnull. Governed routine must populate and validate head before commit (§3.5); no deferred FK assumed. |
| `CatalogRevision` | `version_uid U FK CatalogVersion`, `revision B`, `change_seq B FK ChangeSet`, `state varchar(16)` (`draft`,`validated`,`reviewed`,`published`,`retired`), `document_json J`, `document_hash H`, `owner_ref I FK OwnerRef`, `metadata_policy_ref I FK PolicyRef`, `schema_version V`, `reviewer_uid U? FK PrincipalRef`, `review_change_seq B? FK ChangeSet`, `parent_revision bigint?`; PK `(version_uid,revision)`, UQ `(version_uid,change_seq)`, self-FK parent. Review fields paired; reviewed/published/retired require review provenance; mock imports remain explicitly mock. |
| `CatalogEditor` | `version_uid U FK CatalogVersion`, `principal_uid U FK PrincipalRef`, `first_change_seq B FK ChangeSet`; PK `(version_uid,principal_uid)`. Cumulative: an editor cannot escape exclusion by later edits, role changes or copy within the same version. New version has its own editors. |
| `DefinitionIdentity` | `definition_uid U PK`, `catalog_uid U FK Catalog`, `kind varchar(16)` (`entity`,`relationship`), `definition_id I`; UQ `(catalog_uid,kind,definition_id)`. Never reuse a retired logical definition ID for a different meaning. |
| `SourceIdentity` | `source_uid U PK`, `workspace_uid U FK Workspace`, `source_id I`, `origin_item_ref I`, `authority_kind varchar(24)`; UQ `(workspace_uid,source_id)`. Item/profile resolution is protected registry data, not a request-supplied host. Same source ID in different workspaces is distinct. |
| `CatalogSource` | `version_uid U`, `revision B`, `source_id I`, `source_uid U FK SourceIdentity`, `connection_ref I`, `adapter I CHECK='fabric-sql'`, `authentication I CHECK='delegated-user'`, `read_only bit CHECK=1`, `snapshot_column I`, `snapshot_date date`, `dataset_version I`, `calculation_version I`, `description S`; PK `(version_uid,revision,source_id)`; FK `(version_uid,revision)` CatalogRevision. |
| `Definition` | `version_uid U`, `revision B`, `definition_uid U FK DefinitionIdentity`, `definition_id I`, `kind varchar(16)`, `name S`, `description S`, `grain S`, `synonyms_json J`; PK `(version_uid,revision,definition_uid)`, UQ `(version_uid,revision,kind,definition_id)`; FK revision. Kind/ID/catalog must match DefinitionIdentity (transactional check). Relationship synonyms projection is `[]`, not a new schema field. |
| `Property` | `version_uid U`, `revision B`, `definition_uid U`, `property_id I`, `ordinal int CHECK>0`, `name S`, `description S`, `data_type varchar(16)`, `nullable bit`, `unit S?`, `null_semantics S`; PK `(version_uid,revision,definition_uid,property_id)`, UQ parent+ordinal; FK parent Definition. Type CHECK in current schema's six types. |
| `EntityKey` | Same four parent/property columns as Property, `key_ordinal int CHECK>0`; PK parent+property, UQ parent+key_ordinal; FK Property; referenced property nonnullable and parent kind entity checked in transaction. Preserves declared composite-key order. |
| `Binding` | `version_uid U`, `revision B`, `definition_uid U`, `source_id I`, `object_schema I`, `object_name I`, `duplicate_policy varchar(48) CHECK='collapse-identical-reject-conflicting'`; PK parent triple; FK Definition; FK `(version_uid,revision,source_id)` CatalogSource. |
| `PropertyColumn` | `version_uid U`, `revision B`, `definition_uid U`, `property_id I`, `column_name I`; PK parent+property; FK Property and Binding. Exactly all declared properties mapped, no extras. |
| `RelationshipEnd` | `version_uid U`, `revision B`, `definition_uid U`, `direction varchar(6)` (`source`,`target`), `entity_definition_uid U`, `cardinality varchar(16)`; PK parent+direction; UQ `(version_uid,revision,definition_uid,direction,entity_definition_uid)` candidate key for EndpointColumn. FKs both definitions at same revision. Cardinality CHECK in schema enum; parent relationship/endpoint entity and same bound source checked transactionally. Source direction stores targets_per_source; target direction stores sources_per_target. |
| `EndpointColumn` | `version_uid U`, `revision B`, `definition_uid U`, `direction varchar(6)`, `entity_definition_uid U`, `key_property_id I`, `column_name I`; PK `(version_uid,revision,definition_uid,direction,key_property_id)`; composite FK `(version_uid,revision,definition_uid,direction,entity_definition_uid)` to RelationshipEnd candidate key; FK `(version_uid,revision,entity_definition_uid,key_property_id)` to EntityKey. Repeated endpoint UID cannot differ from its RelationshipEnd. Complete key set required; no inferred columns. |
| `Release` | `release_uid U PK`, `version_uid U UQ FK CatalogVersion`, `published_revision B`, `publish_change_seq B FK ChangeSet`, `canonical_bytes varbinary(max)`, `hash_domain varchar(64)`, `release_hash H`, `schema_hash H`, `approval_origin varchar(16)` (`authenticated`,`mock-import`); FK `(version_uid,published_revision)` CatalogRevision; UQ `(version_uid,release_hash)`. Hash is not globally unique: identical bytes may exist in separately imported stores. |
| `UseCase` | `use_case_uid U PK`, `workspace_uid U FK Workspace`, `use_case_id I`, `head_revision bigint CHECK>=0`; UQ `(workspace_uid,use_case_id)`. Head 0 means never assigned, no fabricated event. |
| `AssignmentRevision` | `use_case_uid U FK UseCase`, `revision B`, `change_seq B FK ChangeSet`, `release_uid U? FK Release`, `release_hash H?`, `action varchar(8)` (`assign`,`unassign`), `prior_revision bigint CHECK>=0`; PK `(use_case_uid,revision)`. Target/hash paired; assign requires both; unassign requires neither. AuditTarget records prior target, so unassignment does not lose it. Hash checked against exact Release. |

For table shorthand `parent+property/ordinal`, parent is precisely
`(version_uid,revision,definition_uid)`; for RelationshipEnd parent it adds
`direction`. All projection FKs are revision-qualified. Relationship lower
cardinality bounds are validated on a sealed, declared-complete dataset, not
against the caller's filtered subset. Partial external evidence cannot establish
global `one-or-many` completeness.

Catalog state is an envelope, distinct from JSON `governance.status`: validated
and reviewed remain schema-valid draft documents with permitted review fields;
published has generated publication fields. Retirement adds a new envelope
revision without rewriting released bytes. API inspection may display current
retired status separately; must not hash an overlaid document as the release.
Canonical bytes retain array order, `$schema` and governance fields.

### 3.3 Operational row contracts, snapshots and calculations

Catalog Schema 1.0.0 describes metadata, **not operational row shape, relationship
instance keys or dataset completeness**. Do not silently add those fields to
catalogs. Introduce a separately versioned, governed operational JSON Schema
contract whose properties/types/nulls/key values are checked against the pinned
catalog. It may impose stricter domain constraints (e.g. BOM quantity positive),
never redefine a property type/unit/null meaning. Next implementation must author
that contract before accepting writes, with domain-owner approval still pending.

| Table | Columns, keys and constraints |
|---|---|
| `ReleaseSource` | `release_uid U FK Release`, `source_uid U FK SourceIdentity`, `version_uid U`, `published_revision B`, `source_id I`; PK `(release_uid,source_uid)`, UQ `(release_uid,source_id)`; FK `(version_uid,published_revision,source_id)` to CatalogSource. Transactional equality checks require version/revision equal Release and source_uid equal CatalogSource. Immutable projection of released source declaration; contains no new catalog JSON fields. |
| `RecordContract` | `contract_uid U PK`, `release_uid U`, `source_uid U`, `contract_kind varchar(16)` (`entity`,`relationship`,`evidence`), `definition_uid U? FK DefinitionIdentity`, `evidence_kind I?`, `contract_version V`, `contract_schema J`, `schema_hash H`, `identity_rule_json J`, `scope_rule_json J`, `contract_change_seq B FK ChangeSet`; FK `(release_uid,source_uid)` ReleaseSource. CHECK: entity/relationship has definition_uid nonnull/evidence_kind null; evidence has definition_uid null/evidence_kind nonnull. Filtered UQ `(release_uid,source_uid,definition_uid,contract_version)` for non-evidence; filtered UQ `(release_uid,source_uid,evidence_kind,contract_version)` for evidence. Definition kind and released binding source must match for non-evidence. Append-only approved declarative rules, never executable SQL/code. |
| `SourceSnapshot` | `snapshot_uid U PK`, `source_uid U FK SourceIdentity`, `snapshot_label I`, `as_of_date date`, `external_version V?`, `manifest_hash H`, `manifest_json J`, `capture_recorded_at T`, `namespace_uid U? FK ImportNamespace`; UQ `(source_uid,snapshot_label,manifest_hash)`, UQ `(snapshot_uid,source_uid,manifest_hash)` for exact binding FK. Manifest includes object IDs, key counts/hashes, completeness and source effective-date claim; same date can have several manifests. |
| `IngestRun` | `ingest_uid U PK`, `snapshot_uid U FK SourceSnapshot`, `transform_version V`, `transform_hash H`, `started_at T`, `completed_at T?`, `status varchar(16)` (`staging`,`failed`,`sealed`), `input_count bigint CHECK>=0`, `output_count bigint CHECK>=0`, `rejected_count bigint CHECK>=0`, `receipt_hash H?`, `initiator_uid U FK PrincipalRef`. Status head is controlled projection; changes audited. Sealed requires completed_at/hash and zero unapproved rejects. |
| `Dataset` | `dataset_uid U PK`, `source_uid U FK SourceIdentity`, `release_uid U FK Release`, `dataset_version I`, `calculation_version I`, `snapshot_uid U FK SourceSnapshot`, `seal_change_seq B? FK ChangeSet`, `manifest_hash H?`, `status varchar(16)` (`staging`,`failed`,`sealed`,`withdrawn`); filtered UQ `(source_uid,dataset_version,calculation_version,snapshot_uid,release_uid,manifest_hash)` where manifest_hash nonnull, UQ `(dataset_uid,source_uid,release_uid,snapshot_uid,manifest_hash)` for exact binding FK; FK `(release_uid,source_uid)` ReleaseSource. Distinct corrected manifests may share snapshot/date/version labels. Seal requires manifest/hash and complete membership. Withdrawal is an audited status revision, never mutation of members. SourceSnapshot source equality checked transactionally. |
| `DatasetState` | `dataset_uid U FK Dataset`, `revision B`, `change_seq B FK ChangeSet`, `status varchar(16)`, `reason S`; PK `(dataset_uid,revision)`. Latest state at checkpoint determines visibility. Dataset.status is current projection. |
| `CalculationRun` | `calculation_uid U PK`, `dataset_uid U FK Dataset`, `contract_id I`, `calculation_version I`, `code_hash H`, `parameter_hash H`, `parameters_json J`, `run_at T`, `initiator_uid U FK PrincipalRef`, `output_manifest_hash H`; immutable completed runs only. Failure diagnostics are separate. |
| `CalculationInput` | `calculation_uid U FK CalculationRun`, `ordinal int CHECK>0`, `snapshot_uid U FK SourceSnapshot`, `dataset_uid U? FK Dataset`, `input_manifest_hash H`; PK `(calculation_uid,ordinal)`. Referenced hash must match registered input. Transitive lineage must be acyclic and complete or explicitly unavailable on legacy import. |
| `ExecutionBinding` | `binding_uid U PK`, `use_case_uid U FK UseCase`, `source_uid U FK SourceIdentity`, `head_revision B?`; UQ `(use_case_uid,source_uid)`; immediate FK `(binding_uid,head_revision)` BindingRevision when nonnull. Physical nullable head follows §3.5 bootstrap rule. |
| `BindingRevision` | `binding_uid U FK ExecutionBinding`, `revision B`, `change_seq B FK ChangeSet`, `use_case_uid U`, `assignment_revision B`, `source_uid U`, `release_uid U`, `action varchar(8)` (`bind`,`unbind`), `dataset_uid U?`, `dataset_manifest_hash H?`, `snapshot_uid U?`, `snapshot_manifest_hash H?`, `prior_revision bigint CHECK>=0`; PK `(binding_uid,revision)`, UQ `(binding_uid,change_seq)`. FK `(use_case_uid,assignment_revision)` AssignmentRevision; FK `(release_uid,source_uid)` ReleaseSource; composite FK `(dataset_uid,source_uid,release_uid,snapshot_uid,dataset_manifest_hash)` Dataset and `(snapshot_uid,source_uid,snapshot_manifest_hash)` SourceSnapshot. Bind requires all four target/hash columns nonnull; unbind requires all null. Transactional equality checks tie use_case/source to ExecutionBinding and release to the referenced assigned release. |

**Evidence contract variant:** evidence is a separate operational contract kind,
not a fabricated DefinitionIdentity or new `evidence_types` field in catalog
Schema 1.0.0. For example `evidence_kind=direct-dependency` has an evidence
RecordContract bound to the exact ReleaseSource; its schema declares BOM
lineage, bounded facts and typed input-link roles. Evidence-to-definition
references in that schema must resolve within the released entity/relationship
definitions and agree with mapped types; evidence-only fields are governed by
the evidence schema. A RecordRevision's release/source/kind and definition UID
or evidence kind must equal its ManagedRecord and selected RecordContract;
validate this transactionally before activation. Evidence contracts cannot
grant new source access or change published bytes. Missing evidence contract
means unsupported write/read projection, not a null-definition bypass.

**Governed selection:** ExecutionBinding is the current per-use-case/source head;
BindingRevision records its release and exact assignment revision plus exact
Dataset/SourceSnapshot UIDs and both manifest hashes. Current execution requires
a `bind` head referencing the current assignment and a sealed, nonwithdrawn
dataset. Missing/stale/unbound selection fails closed; date/version labels or
the existence of just one candidate never select a dataset. A caller may
explicitly inspect another admitted dataset, but cannot execute it as the pin.
Only a current admitted publisher may bind/unbind, with expected binding head
(0 only for creation), assignment revision, release hash and store generation.
Current and proposed source/catalog/data scope is checked under the clock lock;
binding is governance selection, not a grant. Reassignment invalidates existing
bindings even if it later returns to the same release; an explicit new bind is
required. Binding mutations and audit are atomic and recovery-journaled.

**Released-source semantic invariant (mandatory, in addition to exact FKs):**
for Dataset D and its selected SourceSnapshot S, resolve the unique
ReleaseSource for `(D.release_uid,D.source_uid)` to CatalogSource CS at
`Release.version_uid` and `Release.published_revision`, never a current draft
or another revision. Require all of:

```text
S.snapshot_uid = D.snapshot_uid
S.source_uid = D.source_uid = CS.source_uid
S.as_of_date = CS.snapshot_date
D.dataset_version = CS.dataset_version
D.calculation_version = CS.calculation_version
```

For a binding, its release/source/dataset/snapshot and manifest hashes must
match those same D/S/CS rows and the exact currently assigned release.
Canonical released bytes remain the semantic authority; verify CatalogSource/
ReleaseSource projections against those bytes, not a mutable label override.
These cross-table equalities are enforced by trusted transactional validation
under the clock lock at **Dataset seal/activation and every bind/rebind**;
the manifest FKs alone do not enforce them. Any failed equality aborts the
entire seal/binding change and audit transaction, leaving no executable target.
Import/recovery activation must satisfy the same invariant or leave the target
unavailable, never grandfather a mismatched selection.

Execution resolution **and final delivery** repeat all these equalities against
the bound dataset/snapshot and corresponding released CatalogSource, as well
as the exact UID/hash/current-state checks. A mismatch fails closed with no
answer, token, automatic rebind or fallback. Exact UID/manifest selection
**supplements, never overrides**, the released source date/version declarations.
Same-declaration corrections may create new manifests and binding revisions;
changing the declared snapshot date, dataset version or calculation version
requires a new validated/reviewed/published catalog release, an explicit new
use-case assignment revision, and an explicit binding to a matching dataset.
Rebinding alone cannot change those declarations or rewrite the old release.

External snapshot labels are not permissions or promises of reproducibility.
If source bytes cannot be retained, preserve the approved immutable reference,
digest and declared availability; never claim rehydration from a mutable URL.
Snapshot `as_of_date` is a source contract date, not ingestion time or necessarily
the entire effective interval. Exact snapshot reads bind the manifest UID/hash,
not only its date. No implicit latest snapshot/calculation selection.

### 3.4 Managed entity, relationship and evidence history

Stable instance identity is source-qualified, independent of display names,
catalog semantic versions, source snapshots and revision numbers. Surrogate
UUIDs keep FKs small; they do not replace the required composite identity.

| Table | Columns, keys and constraints |
|---|---|
| `ManagedRecord` | `record_uid U PK`, `source_uid U FK SourceIdentity`, `definition_uid U? FK DefinitionIdentity`, `record_kind varchar(16)` (`entity`,`relationship`,`evidence`), `key_hash H`, `key_json J`, `head_revision B?`, `authority_kind varchar(24)`, `evidence_kind I?`; filtered UQ `(source_uid,definition_uid,key_hash)` for entity/relationship, filtered UQ `(source_uid,evidence_kind,key_hash)` for evidence. CHECK exactly the RecordContract kind/null pairing above. Physical nullable head is bootstrap-only; immediate head FK and precommit validation in §3.5. |
| `RecordRevision` | `record_uid U FK ManagedRecord`, `revision B`, `change_seq B FK ChangeSet`, `release_uid U FK Release`, `contract_uid U FK RecordContract`, `prior_revision bigint?`, `content_hash H`, `correction_of_revision bigint?`, `correction_reason S?`; PK `(record_uid,revision)`, UQ `(record_uid,change_seq)`, self-FKs prior/correction. Full replacement **effective timeline** in segments below; never an opaque delta-only history. |
| `RecordSegment` | `record_uid U`, `revision B`, `segment_no int CHECK>0`, `effective_from T`, `effective_to T?`, `operation varchar(16)` (`upsert`,`tombstone`,`redacted`), `payload_json J?`, `payload_hash H`, `snapshot_uid U FK SourceSnapshot`, `ingest_uid U FK IngestRun`, `calculation_uid U? FK CalculationRun`, `classification I CHECK='synthetic'`, `scope_policy_ref I FK PolicyRef`; PK `(record_uid,revision,segment_no)`; FK RecordRevision; CHECK effective_to IS NULL or > effective_from; upsert requires payload, tombstone/redacted forbids it. |
| `RecordScope` | `record_uid U`, `revision B`, `segment_no int`, `scope_kind varchar(16)` (`program`,`source`), `scope_key I`; PK all five; FK RecordSegment. Keys/labels derived by trusted contract/import validation, not submitted grants. Source-only scope allowed only by an explicitly approved non-program data contract. |
| `RelationshipEndpoint` | `record_uid U`, `revision B`, `segment_no int`, `direction varchar(6)` (`source`,`target`), `entity_record_uid U FK ManagedRecord`; PK first four; FK RecordSegment. Exactly two endpoints for each live relationship segment; matching entity types, source UID and full keys checked against pinned release/row contract. Tombstones have no live endpoints. |
| `EvidenceDetail` | `record_uid U`, `revision B`, `segment_no int`, `storage_kind varchar(16)` (`inline`,`reference`), `artifact_ref I?`, `artifact_hash H?`, `byte_count bigint CHECK>=0`, `media_type nvarchar(128)`, `availability varchar(16)` (`available`,`unavailable`,`redacted`); PK first three; FK RecordSegment. Evidence kind checked; reference requires approved opaque handle/hash, inline forbids reference. SQL payload retains queryable bounded facts/lineage even when a large artifact is external. |
| `EvidenceLink` | `record_uid U`, `revision B`, `segment_no int`, `ordinal int CHECK>0`, `input_record_uid U`, `input_revision B`, `input_segment_no int`, `role I`; PK first four; FK output RecordSegment and exact input RecordSegment. No floating links to a current head. |
| `DatasetRecord` | `dataset_uid U FK Dataset`, `record_uid U FK ManagedRecord`, `selected_revision B`; PK `(dataset_uid,record_uid)`, UQ `(dataset_uid,record_uid,selected_revision)`; FK `(record_uid,selected_revision)` RecordRevision. Exactly one selected revision per stable identity in a dataset. Immutable once sealed. |
| `DatasetMember` | `dataset_uid U`, `record_uid U`, `revision B`, `segment_no int`; PK all four; FK `(dataset_uid,record_uid,revision)` DatasetRecord candidate key and FK exact RecordSegment. Members immutable once sealed. Seal verifies unique/nonoverlapping applicable state and complete endpoint/evidence closure (§3.5). |
| `DependencyEvidence` | `record_uid U`, `revision B`, `segment_no int`, `supplier_id I`, `program_id I`, `part_id I`, `bom_id I`, `bom_quantity bigint CHECK>0`, `sole_source bit`, `as_of_date date`, `dataset_version I`, `calculation_version I CHECK='direct-dependency-v1'`, `is_synthetic bit CHECK=1`, `schedule_impact_calculated bit CHECK=0`; PK first three; FK RecordSegment. Optional registered **projection**, not a second authority; must equal payload/mapped facts and source manifest exactly. |

`ManagedRecord.head_revision` FK to RecordRevision uses the same physically
nullable bootstrap insertion rule as CatalogVersion; nonnull before commit.
UUID identity, source,
kind and complete key never change. An identity correction tombstones the wrong
identity and creates the correct one with linked audit/evidence; no in-place
rename. Cross-release compatibility requires explicit contract checks; changed
entity keys/meaning require a new definition ID and governed migration mapping.

**Composite key encoding:** `key_json` is a canonical ordered array of
`[property_id,data_type,value]` triples in EntityKey order, with every nonnull key
component, no delimiter-concatenated strings or float coercion. SHA-256 is over
these canonical bytes; source and definition qualify the unique index. On hash
match, compare the full canonical bytes before treating rows as equal; unequal
bytes are a collision error/quarantine, never a merge. Numeric encoding and
date/date-time canonicalization must be specified in the operational contract;
initial import supports exact string/integer/boolean keys only. Additional key
types are unsupported until deterministic canonicalization is independently
qualified, not silently converted.

Relationship keys follow the registered grain. The current schema has no
relationship `key` field: its RecordContract must explicitly derive a canonical
tuple from both source-qualified endpoint keys and any grain discriminator.
For the example, `supplies=(SupplierId,PartNumber)` and
`requires=(ProgramId,PartNumber)`; BOMId is evidence lineage with a uniqueness
check at the snapshot, not an invented third key changing current semantics.
Other grains may explicitly include discriminators, but require a new contract.
Evidence keys are complete source object/key tuples plus evidence kind, not
unqualified BOM IDs or row numbers. Snapshot-specific observations are revisions
or dataset members, not identity collisions.

JSON stores the entire typed property payload, including unknown/null meanings;
relational columns store integrity, identity, scope, temporal and common bounded
query fields. Do not create a table per business type or claim generic payload
search is an approved executor. Supplier/Part/Program, purchase orders, lifecycle
notices, supplier indicators, inventory, allocations and later approved domains
all fit the same tables with distinct contracts and definitions. Their actual
onboarding/calculations remain separately bounded work.

### 3.5 Index and cross-record enforcement contract

In addition to PK/UQs above, initial nonclustered indexes:

* CatalogRevision `(version_uid,change_seq DESC)` INCLUDE revision/state/hash;
  AssignmentRevision `(use_case_uid,change_seq DESC)` INCLUDE revision/target/hash.
* BindingRevision `(binding_uid,change_seq DESC)` INCLUDE revision,
  assignment_revision/release/dataset/snapshot and manifest hashes.
* Definition `(version_uid,revision,kind)`; Binding
  `(version_uid,revision,source_id)`; PropertyColumn on mapped parent.
* RecordRevision `(record_uid,change_seq DESC)` INCLUDE revision/content_hash;
  RecordSegment `(record_uid,revision,effective_from)` INCLUDE effective_to,
  operation/snapshot; RecordScope `(scope_kind,scope_key,record_uid,revision,segment_no)`.
* RelationshipEndpoint `(entity_record_uid,record_uid,revision,segment_no,direction)`;
  EvidenceLink `(input_record_uid,input_revision,input_segment_no)`.
* Dataset `(source_uid,snapshot_uid,dataset_version,calculation_version)`;
  DatasetMember `(record_uid,revision,segment_no,dataset_uid)`.
* DependencyEvidence `(as_of_date,dataset_version,supplier_id,program_id,part_id,bom_id)`
  INCLUDE revision/segment/quantity/flags; qualify total index-key byte size on
  target (do not blindly index all long identifiers); if necessary replace
  dataset_version with constrained Dataset UID in a verified projection.
* ChangeSet `(recorded_at,change_seq)` and `(actor_uid,change_seq)` restricted to
  audit readers; AuditTarget `(target_kind,target_uid,change_seq)`.

No index on raw JSON/free text or sensitive diagnostic content initially.
Cardinality maxima, non-overlapping effective segments, mandatory endpoints,
row/schema equality, conditional FKs and cross-release/source checks require
trusted transactional routines; a CHECK constraint alone cannot enforce them.
Activation validates the **whole affected consistency group**, including
nonchanged endpoints. For a live relationship, endpoints must have live segments
covering its full effective interval in the selected dataset/timeline. No orphan
or dangling partially effective edge. Minimum cardinalities require a declared
complete dataset; incomplete imports retain that limitation and cannot claim
global compliance. No database trigger/JSON/temporal feature is assumed to solve
these invariants automatically.

**Bootstrap-head enforcement:** CatalogVersion.head_revision,
ManagedRecord.head_revision and ExecutionBinding.head_revision are physically
NULLABLE with `CHECK(head_revision IS NULL OR head_revision>0)` and immediate
FKs when populated. The only allowed create sequence is: insert identity with
NULL head, insert initial revision/content, update head, run final checks, commit.
Every top-level mutation routine owns its transaction and rollback handler;
it cannot return with an open transaction or delegate commit to an arbitrary
client. Direct base-table DML is denied, including INSERT of headless rows.
Final checks under the clock lock require all affected heads nonnull, matching
the greatest activated revision, and no new headless identity. Routine deployment
is disabled until this enforcement and denial boundary is qualified; this is
not a nonexistent deferred NOT NULL/FK feature. UseCase.head_revision=0 remains
the explicit never-assigned exception; positive heads must resolve to its
AssignmentRevision. Recovery/import use the same head checks before reopening.

**Sealed-state uniqueness:** DatasetRecord selects exactly one RecordRevision
for every included stable record. DatasetMember may include several segments
from that selected revision, but seal must prove pairwise nonoverlap of their
half-open effective intervals; null ends are positive infinity. Duplicate
membership or multiple selected revisions is rejected by keys/FKs; conflicting
intervals, missing required segments and unknown state in required intervals
reject seal transactionally. No head/latest-revision fallback fills gaps.

For each live relationship segment, partition its interval at every selected
endpoint boundary. For each resulting subinterval and each direction, exactly
one live selected entity segment of the required stable source-qualified
identity must cover it, matching type/contract/release/source constraints.
Zero matches or more than one rejects the entire seal; endpoint changes may
therefore split validity without ambiguity. Only DatasetRecord/DatasetMember
states participate, never another dataset or current head. Exact EvidenceLink
inputs must also be selected members of the declared evidence closure; a
different input dataset is allowed only as an explicit immutable
CalculationInput with its exact manifest and separately validated closure.
Scope filtering occurs after integrity validation and cannot repair an invalid
dataset. Manifest hashing covers the sorted DatasetRecord selection and all
member identities/revisions/segments and content hashes, so different
membership has a different manifest.

### 3.6 Schema, format and projection evolution protocol

Schema evolution is distinct from business corrections. Neither a physical
upgrade nor a new validator may mutate historical release/payload bytes,
canonicalization rules, key identities or hashes.

Additional control tables (not executed DDL):

| Table | Columns, keys and constraints |
|---|---|
| `FormatRegistry` | `format_uid U PK`, `format_kind varchar(24)` (`catalog`,`operational`,`canonicalization`,`projection`,`manifest`), `format_version V`, `schema_bytes varbinary(max)?`, `schema_hash H?`, `validator_ref I`, `validator_hash H`, `runtime_ref I`, `canonicalizer_ref I`, `canonicalizer_hash H`, `compatibility_json J`, `registered_change_seq B FK ChangeSet`; UQ `(format_kind,format_version,validator_hash,canonicalizer_hash)`. Immutable exact schema bytes/hash paired; non-schema formats use null schema pair. References resolve only retained trusted code/artifacts, never downloaded executable code from documents. |
| `SchemaMigration` | `migration_uid U PK`, `from_version V`, `to_version V`, `migration_hash H`, `compatibility_manifest_hash H`, `phase varchar(16)` (`prepared`,`backfilling`,`verified`,`active`,`failed`), `started_change_seq B FK ChangeSet`, `activated_change_seq B? FK ChangeSet`, `recovery_ref I`; current phase is audited head projection. Unique approved transition/hash; no implicit downgrade. |
| `RevisionFormat` | `target_kind varchar(16)` (`catalog`,`record`,`release`,`dataset`), `target_uid U`, `revision bigint CHECK>=0`, `format_kind varchar(24)`, `format_uid U FK FormatRegistry`; PK `(target_kind,target_uid,revision,format_kind)`. Transactionally checked target references. Revision 0 only for immutable Release/Dataset manifest objects. Persist exact catalog/operational, canonicalization, manifest and projection format references as applicable. |

1. **Register and retain:** retain exact catalog and operational schemas,
   validators (including reference/format checks), dependencies/runtime manifests,
   canonicalizers and key encodings for every readable retained format.
   JSON Schema `$id`/version strings alone are insufficient. Bind new revisions
   to FormatRegistry before activation. Historical inspection uses their
   retained format/validator, not today's stricter rules. If a reader cannot
   safely interpret a retained format, return explicit unsupported/unavailable
   history, never reinterpret/rewrite it. Unsafe executable validators stay
   disabled; a separately approved compatible reader may be supplied by hash.
2. **Classify and approve:** a compatibility manifest enumerates old/new store,
   catalog schema, operational contract, projection, wire/hash/key formats and
   reader/writer versions. Additive physical nullable columns/indexes may be
   compatible; new required properties, changed null/unit meaning, identity/grain,
   type or mapping semantics are not assumed compatible. Domain/security owners
   approve semantic migration mappings; independent Backend/Planner review the
   storage/protocol transition. Catalog Schema 1.0.0 stays unchanged unless a
   separately governed schema version is explicitly introduced.
3. **Expand then backfill:** disable unsupported writers; use a time-bounded
   write freeze for an incompatible transition. Take approved recoverable
   checkpoint/manifest, add new physical structures, and build versioned
   projections in staging from unchanged historical authoritative bytes.
   Reconcile counts, identity, property types, references and canonical hashes.
   A projection change registers a new projection format; it cannot change the
   original release hash or silently replace a historical projection's meaning.
4. **Contract/semantic changes:** insert new immutable RecordContract versions
   with correct entity/relationship/evidence variant. Add a new catalog version
   and authenticated review/release for changed semantics; changed identity
   rules require new definition identity and explicit mapping. Transformations
   create new RecordRevisions/CalculationRuns/Datasets with provenance. Existing
   sealed members/contracts/releases stay exact. Moving execution requires a
   governed assignment/binding revision to the explicit new release/dataset;
   validator deployment alone does not move a pin.
5. **Activate atomically:** after independent acceptance, under the clock lock
   check expected store generation/migration phase, verify supported formats
   for every active pin and relevant writer, activate physical_schema_version
   and reader/projection routing plus audit. Rotate store_generation whenever
   write/wire/hash interpretation or active projection semantics change
   incompatibly, fencing all old mutation requests and contexts. Safe additive
   changes may retain generation only with explicit compatibility evidence.
   Publication/assignment/binding never selects an unsupported format.
6. **Failure:** mark migration failed with safe diagnostics; keep old supported
   read path and original bytes intact. Do not advance version/generation or
   activate partially backfilled structures. Transactional DDL/backfill behavior
   must be qualified; if not atomic, each prepared phase is restartable by exact
   manifest/hash, application remains frozen until reconciled. No mixed-version
   writes or automatic repair/drop.
7. **Downgrade:** before any new-format writes, revert only verified additive
   routing/structures with original bytes/heads unchanged and independently
   accepted reconciliation. **After new-format writes, an old binary/schema
   cannot resume writing** unless a separately approved lossless reverse
   migration preserves every revision, receipt, audit, contract and pin.
   Otherwise freeze and roll forward/restore into quarantine plus reconcile the
   durable post-upgrade journal; never discard those writes or flatten history.
   Removed structures/validators wait for approved retention/hold disposition
   and proof that no retained reader/recovery path requires them.

The migration package and backup include the format registry/artifact custody
manifest. Independent S6 coverage must distinguish offline compatibility checks
from actual SQL DDL/transaction/runtime qualification. No upgrade or downgrade
is executed or approved here.

## 4. Revision and historical consistency semantics

### 4.1 Independent clocks and versions

| Name | Meaning |
|---|---|
| physical_schema_version | Store migration level, not catalog semantics. |
| schema_version / schema_hash | Catalog JSON Schema version and exact validator schema bytes. |
| catalog_version | Author-chosen immutable semantic version once released. No latest/default selection. |
| catalog revision | Monotonic per version; **every future mutation including validate/review/publish/retire increments it**. A deliberate future API change from SQLite, not a claim about today. |
| assignment revision | Independent per use case; absent=0; assign/reassign/unassign each +1, never reset. |
| binding revision | Independent per use case/source; absent=0; bind/rebind/unbind each +1, never reset; names exact assignment/release/dataset/snapshot manifests. |
| record revision | Monotonic per stable record; complete effective timeline as known after one change. |
| dataset/calculation/contract versions | Explicit contract labels plus immutable manifests/code/schema hashes; labels alone do not prove equal bytes. |
| change_seq | Database-wide committed recorded checkpoint; orders cross-record changes. |
| effective_from/to | Business validity, half-open `[from,to)`; null to means open-ended. |
| recorded_at | Trusted database UTC transaction timestamp. Not backdated to source event/capture/import time; ties ordered by change_seq. |

Use explicit revision/checkpoint tokens, never timestamps alone as concurrency
tokens. All time output is UTC `Z`; reject naive datetimes and reversed bounds.
Date-only snapshot `2026-12-01` must not imply a source's effective start/end
without an approved mapping. Imported daily fixtures can use declared synthetic
daily validity `[2026-12-01T00:00:00Z,2026-12-02T00:00:00Z)` with that assumption
in the import manifest, not an invented source history.

### 4.2 Explicit revision history, not implicit platform time travel

Choose append-only full revisions and full timeline segments. Example: at change
10 record revision 1 contains `[Dec 1,Dec 2): quantity=2`; a late correction at
change 25 creates revision 2 containing the same interval with quantity=3 and
`correction_of_revision=1`. At effective Dec 1 noon, checkpoint 10 gives 2;
checkpoint 25 gives 3. Both retain original ingestion/lineage references.
Other unchanged intervals are copied into revision 2. Reject overlap within a
revision. Gaps mean unknown/unavailable, never carry-forward implicitly.

An as-of read takes `(store_generation, recorded_checkpoint, effective_at)`
or exact `(dataset_uid, manifest_hash)`:

1. Authenticate and capture **current** policy epoch; admit each current
   use-case/catalog/source/metadata policy and requested history capability.
2. Start a bounded serializable read transaction; capture StoreState generation
   and committed checkpoint if none supplied. Reject future/foreign-generation
   checkpoints, retention gaps and unavailable baselines explicitly.
3. Select each record's greatest revision with `change_seq <= checkpoint`;
   choose the single live segment covering effective_at. For exact datasets,
   use immutable DatasetMember revisions/segments, not current record heads.
4. Resolve catalog, assignment, binding, dataset status and definition projections at
   **the same checkpoint**, while also checking their current admission and
   status restrictions. Report both historical state and current state.
5. Validate complete relationship/evidence closure at that checkpoint/dataset;
   never mix an old edge with a new endpoint or newly recomputed evidence.
6. Release the database transaction; recheck current policy epoch and current
   pin/status before response. If authority changed, discard result and return
   denial/conflict; no retry/substitution. Historical result is inspection-only.

History readers require explicit current history permission in addition to
ordinary current metadata and data scopes. Past permissions confer no present
right. History across assignments filters **each target** under current catalog
scope; denied targets/actors/counts must not leak via totals or cursor tokens.
Retired releases are inspectable only with history permission and current
catalog admission, visibly retired, never executable. Current revocation,
withdrawal, tombstone/redaction masks or holds restricting disclosure override
old snapshots. Business tombstones may be inspected in earlier states by a
current history reader unless a separate disclosure restriction applies.

An API cannot retroactively retract delivered bytes or atomically transact with
an external identity directory. Authorization is linearized at the final
protected policy/status check; short deadlines and per-request epochs bound
staleness. Immediate revocation stronger than that needs an approved enforcement
mechanism, not a cache promise. No long-lived bearer-data/pin cache.

### 4.3 Serialized commits and atomic consistency groups

Baseline correctness uses short explicit SERIALIZABLE transactions and a
StoreState row update lock for **all** managed writers. Increment last_change
inside that transaction; allocate change_seq from it, not an identity/sequence
allocated before commit. Until commit, no other managed writer advances the
clock. This deliberately conservative write bottleneck guarantees no
lower-numbered commit appears after an already returned checkpoint. Rollback
also rolls back the counter. Database readers never use dirty/NOLOCK reads.
Snapshot/RCSI isolation is not assumed; later performance changes need a new
qualified consistency design.

**Universal generation precondition:** every mutation, including create/copy,
first assignment, unassign, bind/unbind, contract/source/snapshot registration,
ingest/seal/withdrawal, policy disposition and schema migration, requires
`expected_store_generation`. There is no “create has no generation” exception.
Check it against locked StoreState **before** interpreting a receipt, changing
the counter/heads, allocating durable identities or creating any authoritative
effect. Mismatch is `409 store-generation-conflict`, even if request ID/revision
numbers happen to match restored data. Malformed input/authentication may fail
earlier without effects. A receipt lookup also requires an explicit expected
generation and checks it under the clock lock before reading any receipt;
historical receipts, if admitted, are inspection-only and never dedup success.

Mutation algorithm:

1. Validate/authenticate and canonicalize bounded input outside the transaction;
   retain current policy epoch, not caller-provided identity. Request hash
   covers the exact canonical semantic request envelope, including expected
   generation, authenticated tenant/oid, operation/path, all expected heads/
   assignment/binding revisions, payloads and exact target hashes. Transport
   authorization tokens and volatile request timestamps are excluded.
2. Under the clock lock, reject restore/fence mode and check expected generation
   first. Then validate current admission/policy freshness and interpret any
   same-generation receipt only for the same actor/request hash. A match returns
   the original committed receipt, subject to current disclosure and authority
   fence; it never reexecutes. Otherwise check exact expected heads, current
   status, record contracts and complete affected closure. Include **all**
   changed heads and execution binding prerequisites; missing expected revisions
   fail. Registration/creation uses explicit absence, not guessed current heads.
3. Append ChangeSet, revision/segments/projections and AuditTarget records;
   insert release/assignment/dataset activation as applicable; update heads.
   Verify audit hashes, insert MutationReceipt and perform final head/integrity
   checks in the same transaction. Authority-affecting changes also prepare the
   independent durable recovery journal/fence protocol (§10.4).
4. Commit once; return the new revisions, change_seq and store_generation.
   Audit/storage/check failure rolls back everything. Authority changes return
   success only after durable external commit acknowledgement; uncertain
   acknowledgement fences authority reads/token issuance, not fallback.

The only bootstrap exception is privileged creation of StoreState itself in an
empty, inaccessible store: an explicitly approved initialization manifest
allocates its first generation, checks absence and records independent recovery
evidence. Privileged import/recovery is not an ordinary API bypass: each
approved batch explicitly binds the destination generation observed under lock,
namespace/manifest and recovery permit hash; source-generation fields remain
legacy claims. Restore generation rotation is allowed only while restore_mode
is set, application access is disabled, and a permit names old/new generations
and recovery manifests. It is journaled as recovery, never a request-selected
“ignore generation” flag. Head/closure/audit checks still apply. No general
privileged create/unassign/import retry exception exists.

Draft save rewrites the complete current JSON projection, clears approval and
validation, accumulates editors and appends a revision. Review/publish require a
validated/reviewed exact revision, current reviewer/publisher permission and
editor exclusion under the same lock. Publisher may equal reviewer if not an
editor, preserving the existing minimum; stronger two-person rules are an open
human decision. A source copy reads/admission-checks the exact source revision
and inserts a fresh destination identity/version/editor history atomically.
It preserves policy references, not grants; it grants no new domain authority.

A consistency group is one catalog-version save/transition, one pin change
(including current/new targets), or a bounded business aggregate of entity,
relationship and evidence revisions. Initial request limits proposed:
1 MiB input, at most 200 affected record identities/2,000 total segments and
15-second database statement budget; final workload/lock/deadline limits need
qualification. Exceeding a limit is an error, never a partial aggregate commit.
Large imports use staged chunks followed by one Dataset seal transaction
checking full manifest/closure; no staged member is current/executable.
Newly staged identities/revisions must not advance public heads until activation;
staging uses separate import tables/files governed by the same retention policy.
RecordRevision and all tables above describe only activated content.

No automatic retry after conflict/deadlock/timeout/unknown commit. A request
UUID binds actor, expected generation, normalized input and request_hash.
After reconnecting and reauthorizing, an explicit generation-checked receipt
lookup may establish committed/not-found;
not-found during uncertain connectivity is not proof of rollback. Reusing an
ID with different bytes is a conflict. Cancel before commit rolls back; cancel
or disconnect after commit cannot undo it. Lost responses do not authorize a
new request ID as a blind retry.

## 5. Immutable releases and exact pin/execution checks

Preserve `ontology-published-canonical-document-v1`: SHA-256 of UTF-8 bytes from
`json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
allow_nan=False)` over the **entire resolved published document**, including
governance and `$schema`, no newline, no excluded fields, array order unchanged.
This matches the existing preparation hash domain; it is not the SQLite file
hash, an incomplete semantic projection or an RFC 8785 claim. Retain the exact
canonical bytes and original imported release bytes/hash separately when they
differ. Hash domain is stored alongside digest (API hexadecimal lowercase).

Release insert is once per catalog version; ordinary users cannot UPDATE/DELETE.
Retirement changes a catalog revision, not Release. Approval events authenticate
who approved which exact revision/hash; mock imports retain mock provenance and
cannot become authenticated releases merely by loading SQL. Authenticated use
requires explicit new review/publication in a new version with traceable origin,
or a separately human-approved legacy acceptance rule; none is approved here.

An execution token must bind:
`store_generation`, use_case ID/UID, assignment_revision, catalog ID/version,
release_uid/hash/domain, binding_uid/revision, source_uid, dataset_uid and
dataset_manifest_hash, snapshot_uid and snapshot_manifest_hash, dataset and
calculation versions/hashes, record-contract hash and relevant plan fingerprint.
Trusted code attaches these values; model/browser cannot pick policy or grants.

Token source date/version values must be derived from the corresponding released
CatalogSource and agree with the exact selected SourceSnapshot/Dataset (§3.3).
A caller-provided manifest or otherwise valid token cannot authorize different
source semantics. At seal and bind/rebind, enforce
`SourceSnapshot.as_of_date = CatalogSource.snapshot_date`,
`Dataset.dataset_version = CatalogSource.dataset_version` and
`Dataset.calculation_version = CatalogSource.calculation_version` for that
exact release/source; execution and final-delivery checks repeat these three
equalities rather than trusting that their earlier enforcement was sufficient.

At discovery/context and again execution: check exact current assignment,
current binding head and its assignment/release equality, exact Dataset and
SourceSnapshot FK/hash matches, published/nonretired state, sealed/nonwithdrawn
dataset, release hash recomputation, source registry identity and registered
object, admitted metadata policy and independent data scope. A metadata-only
context may report execution unavailable if no binding exists, never fill it in.
Reassignment (including away-and-back), unassignment, retirement, changed
generation/binding/hash/manifest or revoked scope invalidates an old plan.
Never read a browsed version, draft, latest version or replacement source.
Final delivery check repeats **all** assignment/binding/source/dataset/snapshot/
hash/state predicates against current heads and the independent authority fence;
new tokens cannot be issued while that fence is unresolved.
Inspection tokens cannot be used for execution; a historical checkpoint is not
an override for the current pin.

**Correction/rebind:** a corrected snapshot captured on the same `2026-12-01`
date gets a distinct SourceSnapshot UID/hash; seal a new Dataset UID/manifest
with explicit correction lineage, retaining the release's declared date,
dataset_version and calculation_version. Even when the source snapshot is
unchanged, corrected record membership or a rerun of the **same declared**
calculation requires a new Dataset manifest/identity, not overwrite.
A changed declared date or dataset/calculation version instead requires a new
catalog release and explicit assignment revision before a matching new binding;
neither new manifest hashes nor rebind can override the existing release.
A publisher explicitly rebinds under expected generation,
binding revision, current assignment revision/release hash and both exact new
manifest identities. Rebinding increments the binding revision and journals/
audits prior/new selection without changing released catalog bytes. Every
old plan fails, including away-and-back rebinding. Historical binding inspection
can reproduce the prior selection with current history/data admission but
cannot execute it. A sealed corrected dataset alone changes no active selection;
withdrawal of the old one immediately blocks execution until explicit rebind.

## 6. Government identity, authorization and privacy

### 6.1 Operator connection is not application authorization

An operator interactive connection is a separate, explicitly authorized local
diagnostic/migration session using that human's approved Government identity.
It is **not** evidence that hosted OBO, end-user permissions, writes, consent or
application deployment work. No connection, sign-in, token acquisition or secret
operation is performed for this design.

Future hosted metadata, schema inventory, current catalog, history, assignment,
business and evidence **Fabric reads all require per-user certificate-backed
OBO**. Validate signature/keys, fixed Government issuer/tenant, API audience,
lifetime, `oid`, approved `azp` client and delegated `access_as_user` scope before
policy lookup or SQL. Reject app-only assertions and request-supplied
actors/roles/programs/hosts. Policy maps validated tenant-local oid to immutable
current scopes; identity never comes from questions, model output or catalog.

Use a request-local confidential client/certificate and in-memory token cache;
Government authority `login.microsoftonline.us`. Existing SQL scope candidate is
`https://database.usgovcloudapi.net/.default`; qualify it for this exact database
and delegated flow, never infer it solely from hostname. Foundry scope remains
`https://ai.azure.us/.default` if separately used; it is not a SQL audience.
No managed identity/service-principal SQL fallback, even for metadata or history.
Managed identity may retrieve an approved version-pinned Government Key Vault
certificate (`*.vault.usgovcloudapi.net`), not replace the SQL user. No credentials
or certificate private material in docs, JSON catalogs, payloads, requests/logs.

### 6.2 Profile and endpoint qualification

The future server-controlled profile contains exact host/database identity,
tenant/API/client allowlists, Government scope/authority, certificate secret
version handle, approved source/object registry, policy epoch, timeouts and
feature flags. Deployment secrets/settings stay outside tracked docs.

`*.high-database.fabric.microsoft.us` is a safe generic database suffix, **not**
a wildcard connection permission. Require exact operator-allowlisted FQDN and
database identity, no arbitrary ports/URIs/userinfo/connection-string fragments,
no redirects to commercial or other endpoints, and environment/profile match.
Workspace/display name alone is insufficient. Driver configuration requires
`Encrypt=yes;TrustServerCertificate=no`, hostname and certificate-chain
validation, bounded connection/statement timeouts, no embedded password and no
silent authentication-method fallback.

Existing `HostedProbeSettings` and `exposure.connect_with_token` validate
`*.high-datawarehouse.fabric.microsoft.us`. Do not loosen those globally or
mislabel a Warehouse as this database. Implement a separate, explicitly selected
database profile/adapter later, reusing identity primitives only where verified.
Driver, DNS/private networking, TLS trust chain, token audience, delegated
principal mapping and failure modes need separately approved integration.
No live feasibility probe is required to finish this document.

### 6.3 Proposed least privilege and governed writes

* Readers: only approved read surfaces, no base history/audit table enumeration,
  no DDL/DML, no arbitrary SQL. Application filters current metadata and data
  scope; delegated SQL must independently restrict permitted surfaces/rows.
* Editors/reviewers/publishers: proposed **same user certificate OBO**, but only
  narrowly scoped mutation-routine execution for their roles/catalogs/use cases.
  Write identity selection here is a target proposal, not consent/grants.
  No application-only writer or unattended service identity is selected.
* Routines must derive/check the SQL delegated principal against the validated
  authenticated actor mapping, not trust a caller-supplied actor GUID or writable
  session-context value. Current role/scope and editor exclusion checked inside
  the transactional boundary; direct base-table mutation denied.
* Routine ownership/permissions, signed modules or equivalent encapsulation and
  caller-scoped views/RLS are **qualification options**, not claimed Fabric
  features. If the platform cannot enforce the required direct-access and actor
  boundaries, do not enable that read/write route or grant broad base access.
* Catalog policy/owner refs are not grants. Program admission remains independent
  of catalog admission and publication. SQL permission denial always wins.
* Import/records custodians receive a separately approved, time-bounded human
  role. Mock principal rows and imported events never receive those privileges.
* Administrative/schema/recovery roles are separate from routine application
  operation; approval, access reviews, just-in-time use and privileged audit are
  operator-owned requirements. No application role gets db_owner.

The exact protected policy source, how transactional SQL routines enforce
catalog/program scope and policy epochs without spoofable context, and the
minimal grants must be selected by identity/security owners. Until independently
qualified, authenticated application reads/writes are disabled; ordinary SQL
availability is not in question. Token expiration/revocation and downstream
source restrictions remain effective; no cached service identity completes a
denied request. A raw SQL client outside the API must not gain broader history
through shared grants than the approved user policy.

### 6.4 Disclosure, logs and errors

Scope labels are generated from approved ingest/contracts. For program-derived
entities (e.g. shared Part), disclose only projections supported by admitted
program evidence; do not aggregate or merge properties from hidden programs.
Multi-scope records require every declared required scope, or a separately
validated scope-specific projection; one allowed scope never unlocks the whole
record. Evidence traversal rechecks every linked input before disclosure.

Return `Cache-Control: no-store`; no shared result/metadata cache. Same-origin
HTTPS UI/API, no wildcard CORS and no request-selected origins. Bearer headers
only, no query tokens or cookie-auth fallback. Reject nonapproved Origin/Host;
only explicitly configured trusted proxy termination, unlike the loopback
prototype. Catalog text is untrusted display text, not HTML, instructions or SQL.

Bound diagnostics to safe request IDs, action/result codes, counts and latency;
no bearer assertions, SQL tokens, certificate material, connection strings,
raw SQL/parameters, question text, source rows, free-form reasons or exception
strings in general logs. Restricted audit stores actor GUID references and
necessary change reasons/payload links, with its own current admission and
records policy. Actor identifiers are personal data; ordinary history readers
see opaque references unless separately admitted.

Missing identity/configuration, OBO denial, audit failure, timeout, invalid
evidence or hash mismatch fail closed. No empty-success/partial answers, source
fallback or automatic retry. Hash/integrity mismatch quarantines the affected
release/dataset via privileged incident process without destroying original
evidence; do not silently repair it from a cache.

## 7. Concrete synthetic dependency flow

This is a target walkthrough using existing fixture facts, **not an imported
release or live query**. Use illustrative catalog `quartermaster-supply-chain`
version `0.1.0`, source `quartermaster-gold`, dataset
`quartermaster-starter-v1`, calculation `direct-dependency-v1`, exact snapshot
**2026-12-01**. The checked-in catalog is draft; for this example an independently
created synthetic active published release and exact pin are explicit
preconditions, not claims that one exists.

1. A validated user is currently admitted to the use case, catalog metadata
   policy and logical source. Resolve an illustrative assignment revision 7,
   release/hash, binding revision 3 and its exact sealed Dataset D1/manifest H1
   and SourceSnapshot S1/manifest HS1 at checkpoint C. D1/S1/H1/HS1 are symbolic
   synthetic handles, not generated catalog or connection identifiers.
   The binding persists these identities even if another snapshot S2 has the
   same date and dataset/calculation labels. Discover/inspect
   only admitted Supplier/Part/Program and `supplies`/`requires` mappings to
   `dbo.qm_gold_exposure_evidence`; catalog connection_ref cannot override the
   protected source/object registry.
2. User asks “Which programs depend on DEMO-SUP-001?” Metadata-only user has
   empty program scope: discovery/context can succeed, but execution is denied
   **before evidence SQL**. Do not infer programs, return hidden counts, call a
   model for rows or report “no dependencies.”
3. For a user admitted to `DEMO-PROG-001` only, build a registered bounded
   dependency projection, not a generic join or model SQL. Bind supplier ID,
   exact date, the binding's D1/H1 and S1/HS1 and program allowlist as parameters.
   Predicate membership by exact DatasetMember selection; date/version
   predicates alone cannot implement this new managed-store read path.
   Read at most 201 rows (200 plus overflow sentinel), at most 16 mapped
   columns, using that user's OBO. No SQL if scopes/pin/hash no longer match.
4. Imported facts for this snapshot include:
   * SUP-001 / PART-001 / PROG-001 / BOM-001, BOMQuantity=2, SoleSource=true;
   * SUP-001 / PART-002 / PROG-002 / BOM-005, BOMQuantity=1, SoleSource=true.
   All identifiers have full `DEMO-` prefixes as in the fixture. The second row
   is filtered in SQL and never disclosed to the Program-001-only caller.
5. Program 001 maps to its full source-qualified entity key; relationship
   `requires` points to exact Program/Part segment identities; `supplies` points
   Supplier to Part; evidence links to those exact revisions and source snapshot,
   ingest and calculation manifests. Full key equality, schema types/nulls,
   positive integer quantity, duplicate-identical collapse/conflicting reject,
   unique BOM lineage and live endpoints are rechecked. Check every row's
   supplier, admitted program, date, DatasetVersion, CalculationVersion,
   `IsSynthetic=true`, `ScheduleImpactCalculated=false`, source/object identity
   and row/column budget. Any mismatch or 201st row rejects the entire result.
6. Recheck assignment revision 7/hash, binding revision 3, D1/H1, S1/HS1,
   active publication, dataset status, generation, authority fence and current
   policy epoch before delivery. Return Program 001 with Part 001 and
   BOM 001 only, plus assignment/catalog/hash, checkpoint/generation, snapshot
   UID/date/hash, dataset/calculation lineage and evidence references. Empty
   matches mean no matching **authorized** evidence, not no global dependency.
   Do not claim schedule slip, allocation readiness, multi-tier dependency,
   alternate sourcing or a composite supplier risk score.

An as-of inspection of C may reproduce the prior facts with current admission;
it cannot execute a retired/reassigned historical plan. Dataset membership pins
prevent later corrections from silently changing the evidence in an earlier
sealed result. A corrected dataset D2 for the same date is not selected until
an explicit governed rebind to revision 4, which invalidates revision-3 tokens
even if the assignment/catalog release did not change.

## 8. Correction, tombstones, redaction, retention and integrity

### 8.1 Normal versus exceptional changes

* **Correction:** append a linked revision with reason and complete timeline;
  retain original source claim, recorded time and calculation inputs. A
  recalculation creates a new CalculationRun/dataset manifest, not overwritten
  historical evidence. No backdated recorded timestamp.
* **Business deletion:** append a tombstone segment effective at the declared
  business instant, preserving prior timeline intervals and audit. Dependents
  must be tombstoned/corrected or reject the aggregate; do not orphan edges.
  This is not privacy erasure or catalog retirement.
* **Retirement/withdrawal:** disable current execution, preserve immutable
  releases/dataset members and explicit historical inspection restrictions.
* **Exceptional redaction/erasure:** records/security owners approve an explicit
  request and scope (payload, artifacts, indexes, logs, exports and backups).
  Immediately add a current disclosure mask checked even for older checkpoints.
  Physical purge is separate, never ordinary editor DELETE. Preserve a minimal
  nonrevealing revision/audit stub and authorization/disposition reference where
  lawful; a payload hash itself may be sensitive and may require removal.

Additional concrete policy tables:

| Table | Columns, keys and constraints |
|---|---|
| `DisclosureRestriction` | `restriction_uid U PK`, `target_kind I`, `target_uid U`, `from_change_seq B?`, `to_change_seq B?`, `reason_code I`, `approved_ref I`, `created_change_seq B FK ChangeSet`, `released_change_seq B? FK ChangeSet`; range valid if both provided. Null range means all revisions. Current active restriction always checked. Target existence checked transactionally. |
| `RecordsHold` | `hold_uid U PK`, `target_kind I`, `target_uid U`, `policy_ref I FK PolicyRef`, `approved_ref I`, `opened_change_seq B FK ChangeSet`, `closed_change_seq B? FK ChangeSet`; explicit source/dataset/record/release/export or whole-store scope, no free-form SQL predicates. Holds block destruction, not automatically authorize viewing. |
| `Disposition` | `disposition_uid U PK`, `target_kind I`, `target_uid U`, `action varchar(16)` (`mask`,`purge`,`expire-backup`), `approval_ref I`, `policy_version V`, `executed_change_seq B? FK ChangeSet`, `verification_hash H?`, `state varchar(16)` (`requested`,`approved`,`completed`,`blocked`); immutable disposition state events retained via ChangeSet/AuditTarget, controlled head projection. |
| `ExportRegister` | `export_uid U PK`, `manifest_hash H`, `checkpoint B`, `store_generation U`, `recipient_ref I`, `purpose_ref I`, `expires_at T?`, `disposition_uid U? FK Disposition`, `change_seq B FK ChangeSet`. Includes controlled backups/derived export references, not raw paths or bearer URLs. |

Immutable historical rows are immutable for **ordinary roles**, not exempt from
lawful approved disposition. If erasure affects a released catalog, never issue
different bytes with the same hash/version: withdraw access, retain only the
lawful stub/digest, report historical payload unavailable and publish a new
version if appropriate. Reconstruction is bounded by lawful available history;
do not promise indefinite full replay after approved erasure.

### 8.2 Decisions not yet approved by policy owners

| Policy value | Accountable owner / unresolved choice |
|---|---|
| Retention periods for catalogs, business revisions, evidence/artifacts, audit, rejected staging, logs and exports | Records/domain/privacy owners; all durations TBD, no indefinite/default purge assumption. |
| Legal hold initiation/release, conflict between hold and erasure, approval quorum | Legal/records/security owners; precedence and escalation TBD; conflicting requests block physical disposition. |
| Redaction granularity, actor-ID visibility, whether hashes are retainable personal data | Privacy/security owners; TBD by record class. |
| Evidence inline size/external artifact medium, residency, immutable reference and availability requirements | Domain/security/operations; synthetic pilot may use bounded inline JSON only; no external storage provisioned. |
| Backup retention/expiry and treatment of redacted payload on restore | Records/operations/security; TBD; restored stores remain quarantined until the complete current authority/restriction/hold journal is reconciled (§10.4). |
| Required audit durability/tamper-evidence independence and privileged threat model | Security/governance; mechanism/verification frequency and manifest custody TBD. |
| RPO/RTO, freeze window, rollback window and acceptance tolerances | Operations/data owner; numerical targets TBD, measured restore required before cutover. |

Until approved: no destructive disposition, no live-sensitive onboarding,
no unbounded accumulation asserted acceptable and no production cutover.
Synthetic design/implementation preparation can proceed without inventing
values. A hold never becomes authority to ingest data otherwise disallowed.

### 8.3 Integrity against mistakes and privileged tampering

Normal roles append only through governed routines; deny direct history/release
UPDATE/DELETE; audit schema/permission/admin changes independently. The linked
ChangeSet hashes and per-content/release/manifests detect accidental changes
only when compared with a trusted independently held checkpoint manifest.
A SQL administrator able to rewrite all rows/hashes can forge a local chain.
Therefore externally controlled periodic signed/checksummed checkpoint custody,
separate access administration and independent restore/integrity verification
are requirements to select/qualify, not claims of deployed tamper-proof storage.
No native temporal tables, ledger, CDC, immutable blob or product backup feature
is assumed. Audit failure prevents ordinary mutation; privileged maintenance
requires separate recorded approval and post-maintenance verification, never an
“audit off” application mode.

## 9. Future interface contract and S4 boundary

This minimum contract makes the persistence design implementable; it is not
`docs/api-contract.md`, an implemented API or completion of Backend/Frontend S4.
S4 must finalize compatibility/versioning and UX. Existing loopback paths,
statuses and mock behavior stay unchanged. Future authenticated service uses
an explicit proposed `/ontology/v1` prefix so changed lifecycle revision
semantics cannot silently replace the prototype.

All envelopes use Pydantic-style `strict=True, extra="forbid"`. Identifiers and
catalog JSON use existing Schema/validator limits, not a second shape authority.
`Revision = StrictInt > 0`, `AssignmentRevision = StrictInt >= 0`;
`Hash = lowercase hex[64]`, `Checkpoint = StrictInt >= 0`; UUIDs canonical.

```text
ReadStamp = {store_generation: UUID, recorded_checkpoint: Checkpoint}
ExpectedPin = {store_generation: UUID, use_case_id: CatalogId,
  assignment_revision: Revision, catalog_id: CatalogId,
  catalog_version: CatalogVersion, release_hash: Hash}
ExpectedExecution = ExpectedPin + {source_uid: UUID,
  binding_uid: UUID, binding_revision: Revision,
  dataset_uid: UUID, dataset_manifest_hash: Hash,
  snapshot_uid: UUID, snapshot_manifest_hash: Hash}
Mutation = {request_id: UUID, expected_store_generation: UUID,
  reason: NonblankStr[1..2000]}
DraftCreate = Mutation + {catalog: dict}                  # validated existing JSON
DraftEdit = DraftCreate + {expected_revision: Revision}
Transition = Mutation + {expected_revision: Revision}
Assign = Mutation + {expected_revision: AssignmentRevision,
  catalog_id: CatalogId, catalog_version: CatalogVersion, release_hash: Hash}
Bind = Mutation + {expected_revision: AssignmentRevision,
  expected_assignment_revision: Revision, release_hash: Hash,
  dataset_uid: UUID, dataset_manifest_hash: Hash,
  snapshot_uid: UUID, snapshot_manifest_hash: Hash}
Unbind = Mutation + {expected_revision: Revision,
  expected_assignment_revision: Revision, release_hash: Hash}
CatalogView = {catalog: dict, state: LifecycleState, revision: Revision,
  release_hash: Hash|null, stamp: ReadStamp, current_state: LifecycleState,
  inspection_only: bool, history_completeness: HistoryCompleteness}
MutationResult = {request_id: UUID, revision: Revision,
  stamp: ReadStamp, state: str}
RecordChange = {record_uid: UUID|null, source_id: CatalogId,
  definition_id: CatalogId|null, evidence_kind: CatalogId|null,
  key: list, expected_revision: AssignmentRevision,
  contract_hash: Hash, correction_of_revision: Revision|null,
  segments: list[ValidatedOperationalSegment]}
ChangeGroup = Mutation + {expected_pin: ExpectedExecution,
  changes: list[RecordChange, min=1, max=200]}
Error = {code: FixedCode, message: FixedSafeMessage,
  request_id: UUID, retryable: false}
```

Creation has expected record revision 0; existing changes require >0. Segment
envelopes specify exact effective bounds, snapshot/ingest/calculation handles
and typed payload/endpoints, not actor/scope grants. Server verifies/derives
scope and identities from contract. The operational row contract must be
finalized before ChangeGroup is enabled. No request-supplied SQL/mappings,
connection settings, historical approvals or arbitrary artifact URLs.

Every mutating envelope derives from Mutation, including creation, copy,
unassign, binding, schema/records operations not exposed in this minimal table.
The nested ExpectedPin/ExpectedExecution generation must equal
expected_store_generation. Missing generation is 422; a well-formed stale one
is 409 checked under the clock lock before effects or receipt interpretation.
Clients obtain it from an admitted read, not a server-chosen mutation default.

| Proposed method/path under `/ontology/v1` | Contract and success |
|---|---|
| `GET /catalog-schema` | Existing schema bytes/version/hash, 200; authenticated metadata admission, not a Fabric credential probe. |
| `POST /catalogs/{id}/versions` | DraftCreate, path/body IDs match; unused version; 201 MutationResult. Copying catalog retains existing source-revision/destination-unused rules; S4 defines copy envelope. |
| `PUT /catalogs/{id}/versions/{v}` | DraftEdit, 200 MutationResult; clears approval. |
| `POST /catalogs/{id}/versions/{v}/{validate|review|publish|retire}` | Transition, 200 MutationResult including new revision (not today's 204/no revision increment). |
| `GET /catalogs/{id}/versions/{v}` | Optional explicit `checkpoint`, `store_generation` paired; 200 CatalogView, history permission if historical. No implicit historical execution. |
| `GET /catalogs/{id}/versions/{v}/history` | Bounded filtered revision/event page, 200; current target admission and safe opaque continuation bound to stamp/policy. |
| `GET /use-cases/{id}/assignment` | 200 exact current target/hash/state and assignment revision, unassigned revision 0 or retained later revision. |
| `PUT /use-cases/{id}/assignment` | Assign, current/new target scope; 200 revision/stamp/pin. |
| `POST /use-cases/{id}/unassign` | Transition, 200 retained incremented revision; target null. |
| `GET /use-cases/{id}/published` | 200 current exact release + ExpectedPin/ReadStamp; unassigned/retired is conflict, no default. |
| `GET /use-cases/{id}/sources/{source_id}/binding` | 200 current binding revision/exact assignment/release/Dataset/SourceSnapshot UIDs and both manifest hashes, or explicit unbound state; admitted source must match protected registry. |
| `PUT /use-cases/{id}/sources/{source_id}/binding` | Bind, publisher and current/proposed scope; 200 binding revision/stamp/ExpectedExecution. No inference from date/version. |
| `POST /use-cases/{id}/sources/{source_id}/unbind` | Unbind, 200 retained incremented binding revision/stamp; target null. |
| `POST /record-changes` | ChangeGroup; 201 refs/revisions/stamp for complete atomic group. No partial status or generic SQL writes. |
| `GET /records/{uid}` | Explicit generation/checkpoint plus `effective_at` for historical read, or explicit sealed dataset/hash; 200 admitted segment/provenance/inspection flag. Mutually exclusive temporal selectors; no implicit latest snapshot. |
| `GET /records/{uid}/history` | 200 bounded admitted revision refs/effective ranges/change provenance; separately admitted payload fetch. |
| `GET /mutations/{request_id}?expected_store_generation={uuid}` | Required generation checked under clock lock before receipt interpretation; 200 minimal same-generation receipt for current admitted original subject/targets; 404 if not found/admitted, 409 generation mismatch. Neither absence nor a historical inspection receipt is a retry instruction. |

History pages propose 100 maximum items and opaque cursors bound to immutable
checkpoint, query, generation and policy epoch, expiring on policy change.
No raw SQL offsets/counts revealing denied targets. Model/tool execution remains
separately registered and bounded; no new query/graph/model endpoint is approved
by this table. S4 defines final evidence response envelopes from §7.

Errors: 401 invalid/missing token or required reauthentication; 403 current
scope/role/OBO authorization denied; 404 absent or existence-hidden resource;
409 stale revision/pin/lifecycle, generation mismatch or request-ID reuse;
410 admitted but purged/unavailable historical payload (fixed code distinguishes
unavailable imported history from retention); 413 size/group overflow;
415 wrong media type; 422 schema/interval/key/reference/unsupported-contract
validation; 429 bounded request admission exceeded; 502 invalid upstream
evidence/integrity mismatch; 503 missing profile/audit/delegation/storage
availability or ambiguous commit; 504 bounded timeout. Responses never contain
driver/SQL/token details. Existence hiding is consistent for denied IDs; only
admitted callers receive revision conflict details.

S4 UX must preserve edits on save conflicts until confirmed discard/reload,
never retry with refreshed revisions; clear stale pins/plans/answers on context
or identity changes; distinguish effective date from recorded checkpoint and
source snapshot; label unavailable/mock history; make historical views
inspection-only, separate explicit review from execution and keep dirty-work
guards. Do not deploy the local test-identity UI/API as the authenticated service.

## 10. Bounded migration and operational acceptance (S5)

### 10.1 Inventory without inventing inputs

An approved operator inventory, not this authoring session, establishes:

| Input class | Import boundary / missing-history treatment |
|---|---|
| Tracked catalog schema/fixtures and JSON file releases | Preserve file bytes/hash, schema version, IDs, synthetic/draft status and policy handles. A draft file is not a publication or existing pin. |
| Existing operator SQLite, **if one actually exists and is authorized** | Inventory versions, current document/release, cumulative editors/reviewer fields, events, assignments and assignment events from publication.py tables. No default path, creation, seed, publish, pin or A1/A2 export prerequisite. If absent record “not present,” migrate nothing from SQLite. |
| SQLite overwritten draft bodies | Events have action/revision/time but not prior bodies; report unavailable revisions. Retained mock events are evidence of prototype operations, not authenticated approvals. Do not reconstruct bodies from current JSON. |
| Local two-row evidence fixture | Import as fixture-only synthetic assertions with file hash/namespace; not a complete hosted dataset. Preserve Program 002 in controlled input but do not disclose without admission. |
| Relevant authorized Delta/Lakehouse Bronze/Silver/Gold | Inventory actual tables/manifests and accessible versions only with later approval. Current documentation lists starter/additive data; do not infer every historical Delta commit/retention interval exists. Source-owned raw rows and derived calculation outputs remain distinguishable. |
| Existing planning bundles/qualification records/run ledger | Controlled references only, if supplied; keep mock labels/version/hash/attempt semantics. Separate ledger is not publication/business history and is not merged into SQL or reset by migration. SQLite-bound planning consumers remain unchanged pending separate adapter scope. |
| External artifacts/exports/backups | Accountable owner, reference/hash, access/retention/hold and availability; no automatic dereference. Missing artifacts are explicitly unavailable. |

Import manifests record source namespace, byte/object counts, composite-key
rules, schema/validator/code fingerprints, available time ranges, source
timestamps and completeness per record class. Store the original manifest and
canonical hash. Exclude secrets/full endpoint profiles from committed manifests.
Source recorded times are preserved as **legacy claims**, not backdated SQL
ChangeSet.recorded_at. Baseline import changes occur now; pre-import inspections
use a separately labeled legacy view where reconstructable, never pretend a SQL
checkpoint existed in the past.

Migration support tables:

* `LegacyMap(namespace_uid U FK ImportNamespace, source_table I,
  legacy_key_hash H, legacy_key_json J, target_kind I, target_uid U,
  legacy_revision bigint?, target_revision bigint?, source_hash H,
  mapping_hash H)`, PK `(namespace_uid,source_table,legacy_key_hash,
  target_kind,target_uid)`; full-key collision comparison required.
* `LegacyEvent(namespace_uid U FK ImportNamespace, source_table I,
  source_sequence bigint, legacy_revision bigint?, legacy_time T?,
  actor_uid U FK PrincipalRef, event_json J, source_hash H,
  target_uid U?)`, PK `(namespace_uid,source_table,source_sequence)`.
  Append-only imported claims, never authenticated ChangeSet approvals.
* `HistoryGap(namespace_uid U FK ImportNamespace, target_kind I,
  target_uid U, gap_no int, missing_from_revision bigint?,
  missing_to_revision bigint?, reason_code I, manifest_hash H)`,
  PK `(namespace_uid,target_kind,target_uid,gap_no)`. Unknown ranges allowed;
  missing data is not filled with zero, current content or invented events.

SQLite lifecycle revisions repeat across transitions. Preserve every original
revision/sequence in LegacyEvent/LegacyMap; do not renumber the source or claim
it followed the new “every mutation increments” contract. Map baseline heads to
target revision equal to the existing head where feasible (no new lower
revisions fabricated); subsequent SQL mutations increment from there.
Historical releases/pins keep original identifiers, revisions and canonical
hashes in the legacy namespace even if new target revision references differ.
Never silently substitute SQL revision numbers in an old exported pin.

### 10.2 Phases and hard gates

1. **Scope/approval:** operator names accountable data, governance, identity,
   records and recovery owners; enumerates actual sources and first bounded
   dataset/catalog. Approves mapping/identity contracts and explicit synthetic
   daily time assumptions. Missing SQLite does not block managed SQL design.
   No source deletion or hosted migration implied.
2. **Read-only capture:** after separate authorization, capture consistent
   input copies/manifests. SQLite, if present, needs its own consistent snapshot;
   never copy an actively changing file without a qualified method. Delta
   objects need exact versions/manifests across the required set; per-table
   commits do not imply one cross-table snapshot.
3. **Offline transform/rehearsal:** deterministic no-clobber import into isolated
   staging, preserve IDs/source qualification, raw/canonical hashes,
   mock authority and gaps. Collapse identical duplicates only under declared
   contract; quarantine conflicts, missing endpoints and mixed snapshots.
4. **Freeze:** selected first cutover uses a short operator-approved **write
   freeze**, not dual-write/CDC. Freeze all in-scope authorities, record a final
   high-water inventory/manifests, recapture/reconcile changes, and reject
   mismatch. If a reliable freeze is impossible, stop and design a separately
   qualified catch-up protocol; no timestamps-only heuristic.
5. **Load/activate:** idempotent namespace/hash mapping, no overwrite of
   existing release/version/key. Stage complete groups/datasets, validate
   closure, then atomically activate baseline and audited heads. SQL import
   times differ from source event times by design. Re-running a manifest is
   a verified no-op or conflict, not duplicate history.
   Imported legacy assignments have no fabricated dataset binding: their
   absence is explicit and execution stays disabled until an authorized
   generation/revision-checked binding names the reconciled exact manifests,
   with mock-approval restrictions still enforced.
6. **Verify and approve:** independently owned reconciliation/security/restore
   evidence below; human acceptance includes explicit unavailable-history
   acknowledgement and disposition of mock approvals. No automated promotion
   to authenticated publication.
7. **Cutover:** separate authorization selects an explicit profile/generation
   and exact accepted pin. Initial isolated implementation may stay disabled;
   current hosted Gold migration is a **separate** scope and must not be switched
   by this cutover. Keep frozen original sources intact/read-only under approved
   retention. Announce as-of baseline limits to consumers.
8. **Observe/rollback window:** named operator monitors errors/denials/hash
   checks/audit/latency against approved thresholds. No silent fallback reads or
   dual writes. Close rollback only by explicit owner sign-off.

### 10.3 Reconciliation and acceptance evidence

No tests or migrations were executed by this task. These are future acceptance
criteria for independent reviewers/Test owner (S6 supplies the complete matrix):

| Evidence | Required result before activation/cutover |
|---|---|
| Count/key reconciliation | Exact source-to-target counts per class, snapshot and authority, with separately approved duplicate/reject counts; no unexplained delta, null composite key, collision or orphan. Count revisions and distinct identities separately. |
| Relationship/grain integrity | Every endpoint has complete same-source identity and valid interval; maxima enforced; declared-complete minima checked; BOM/evidence keys and lineage reconcile. |
| Hashes/versions | All canonical release bytes/hash domains and original source hashes preserved; schema/catalog/assignment/dataset/calculation/contract versions mapped explicitly. Hash mismatch blocks import, never repairs silently. |
| Exact governed bindings | Every executable use-case/source has a revisioned binding to the exact current assignment/release and Dataset/SourceSnapshot UIDs plus both manifest hashes. Same-date competing snapshots cannot auto-select; rebind invalidates prior tokens without requiring catalog-byte changes. |
| Evidence and structural constraints | Evidence contracts use the release/source/evidence_kind variant, not fictitious catalog definitions; mismatched kinds/releases/sources rejected. Bootstrap heads cannot commit null and EndpointColumn cannot refer to a different endpoint entity. |
| Sealed selection | One selected revision per stable identity; selected intervals never overlap. Every relationship interval resolves exactly one live endpoint state per direction within declared closure; ambiguous/missing matches reject the whole seal. |
| History/event order | Legacy sequences/actions/revisions/times/actors preserved as claims; new SQL changes monotonic/atomic; gaps listed and agreed. Prior drafts not present remain unavailable. |
| As-of consistency | Representative entity/edge/evidence closure at chosen checkpoints/effective times and sealed snapshots; late correction yields old fact at old checkpoint/new fact at new; source date never mistaken for recorded time. |
| Known answer | Exact 2026-12-01 dependency fixture reproduces Program-001-only response for admitted user; separately authorized full fixture yields Programs 001/002, not 003; no schedule-slip claim. Hosted full dataset acceptance uses its own manifest, not the two-row fixture count. |
| Security/authority | Metadata-only caller can inspect admitted definitions but no evidence read; hidden program never returned/count-leaked; current revocation blocks history; mock approvals never authorize live publication; direct base-table read/write denied; OBO/TLS failures never fall back. |
| Concurrency/audit | Every mutation including create/unassign rejects stale generation before effects/receipt interpretation; request hashes bind generation. Stale heads/pins rejected; one winner for concurrent expected revision; failed audit/closure rolls back all; unknown commit resolved by same-generation receipt; two targets never partially commit. Privileged import/recovery requires its distinct destination-generation permit. |
| Schema evolution | Retained validators/formats can interpret available old bytes without rewriting hashes; incompatible contracts/projections require explicit migration/new selections; failed upgrades do not activate partial state; downgrade after new writes cannot discard history. |
| Cutover/freeze | Frozen high-water manifests equal loaded manifests; explicit profile/generation/pin selected; no active competing edit authority, unnoticed partial table update or dual write. |
| Restore/rollback | Independently observed recovery drill meets approved RPO/RTO, verifies content/chain/manifest hashes and complete authority journal through a trusted reopening watermark, including post-backup retirement/unassignment/withdrawal/rebind/masks/holds/policy revocation. No fresh token can use a resurrected pin. Missing journal entries or unresolved intents keep service fenced. Targets and thresholds must be approved, not merely left TBD at cutover. |

### 10.4 Rollback and recovery

Before any target writes, rollback is an explicit routing/profile change to the
still-intact prior isolated authority **only after** independent reconciliation,
current scope and exact pin validation. It is not a request-time fallback.
If no prior persistent store existed, rollback means disable the new capability,
not create SQLite or pretend fixture files contain operational history.

After accepted target writes, old sources are stale: immediately freeze target
writes and keep reads disabled or clearly inspection-only as approved. Do not
flip back and discard those writes. Reconcile/export their durable journal to an
approved compatible authority, or restore/repair SQL; reverse mapping, data-loss
tolerance and who authorizes it require an incident decision. Incompatible
history cannot be silently flattened into the SQLite prototype.

Backup/restore must include a consistent database image, full release bytes,
all revisions/segments/lineage/membership, mutation receipts, manifests,
assignment/binding histories, retirement/withdrawal state, format registry and
retained validation artifacts, disclosure restrictions/holds/dispositions and
protected configuration/policy version references. Certificates/keys have
separate approved custody, never
database payload copies. Artifact restoration is part of evidence availability.
Backup API/mechanism, point-in-time granularity, regional residency, retained
log capabilities, numeric RPO/RTO and retention are qualification/owner
decisions; native SQL backup features are not presumed.

#### Independent authority recovery journal and visibility fence

A backup plus a new generation does **not** prevent freshly issued tokens from
using resurrected assignments. Maintain an independently durable, access-
controlled authority journal outside the restored database's failure/rollback
boundary. Its exact Government medium, custody, residency and durability are
security/operations qualification decisions; no storage feature is presumed.
No application SQL service identity is introduced by this requirement.

Journal **all authority-changing events**, not only privacy restrictions:
catalog publication/retirement and source disablement; use-case assignment,
reassignment/unassignment; bind/rebind/unbind and exact target manifest hashes;
dataset seal/withdrawal; policy revocation/version and disclosure mask/hold/
disposition changes; incompatible schema/format activation; and generation
rotation. Preserve exact prior/new revision refs, source generation/change_seq,
request/change IDs, actor/approval refs and reconstruction payload sufficient
to recover the authority decision. Sensitive journal payload is protected and
minimized, not diagnostic logs. Missing referenced restored data means disable
that selection, never resolve to an older assignment/binding/dataset.

Add SQL `AuthorityIntent(change_seq B PK FK ChangeSet, journal_event_uid U UQ,
store_generation U, payload_hash H, prior_authority_hash H?,
new_authority_hash H, journal_prepare_ref I)`. The external journal stores the
matching canonical control-state payload and independently ordered durable
prepare/commit/abort acknowledgements plus trusted high-water manifests.
`StoreState.last_authority_change` advances atomically with every AuthorityIntent.
External generation linkage and journal event UUIDs distinguish reused SQL
sequence numbers after rollback/restore.

There is **no assumed SQL/external distributed transaction**. Required protocol:

1. Under the SQL clock lock, with expected generation and all authorization/
   revision checks satisfied, construct the canonical authority intent.
   The independent coordinator reserves a fence and durably appends its prepare
   **before SQL commit**. Failure to obtain a durable prepare aborts SQL.
   No credentials/tokens are journaled.
2. Commit revisions/heads/audit/receipt/AuthorityIntent atomically in SQL.
   Then the coordinator verifies the committed ChangeSet/intent by exact
   generation/event/hash and durably records external commit acknowledgement.
   Only after that acknowledgement may mutation success be delivered or the
   affected authority be used for reads/plans/token issuance. Preparing an
   external event does not itself prove SQL commit.
3. If SQL aborts, durably mark the preparation aborted after confirming rollback.
   Unknown commit/process death leaves a reserved unresolved intent. Conservatively
   fence service authority reads/mutations/token issuance until independent
   reconciliation resolves it; do not time-expire, refund, skip or treat it
   as an aborted event based on missing connectivity. A failure after SQL commit
   is an ambiguous result, not a compensating rewrite of history.
4. Every current resolver and final-delivery path requires a fresh trusted
   coordinator fence check: no unresolved intents, expected active generation,
   SQL last_authority_change represented by the acknowledged external frontier,
   and current policy version available. If unavailable/mismatched, return 503
   and no authority-bearing result/token. The baseline uses store-wide fencing;
   narrowing it later requires a separately proven isolation design.

This coordinator is a recovery/durability boundary, not a SQL authentication
fallback or future automatic integration feature to assume deployed. Its
failure behavior, ordinary-operation latency and crash windows require
independent qualification before enabling application authority mutations.
Policy revocations in an external policy system require its durable version/
revocation journal under equivalent custody; merely caching its last value in
SQL is insufficient.

#### Restore/reopening procedure

Restore into a quarantined target with `restore_mode=true` and no application
read/write or token issuance, not over the only copy. Freeze authority mutations
at the independent coordinator/policy authority and obtain a trusted durable
high-water manifest W covering generation ancestry, acknowledged events,
unresolved intents and current policy version. A backup-local watermark is
not proof that no newer revocations exist.

Verify backup/content hashes against independent custody. Reconcile a
gap-free authority-journal chain from the backup's acknowledged frontier
through W, including every prepare/commit/abort outcome. An unresolvable intent,
missing tail, unverifiable watermark, unavailable policy authority or broken
hash/order evidence blocks reopening, including metadata/plan/token endpoints.
Conservatively preserve a potentially effective denial during reconciliation;
never infer permission from a missing commit marker.

Replay/reconcile post-backup retirement, assignment/unassignment, dataset
withdrawal, binding changes and source/policy disablement as well as current
restrictions/holds/dispositions. Preserve original authority-event identity/
sequence as recovery provenance; new recovery ChangeSets do not impersonate
past authenticated actions. If the restored database lacks the exact release,
dataset/record or manifest required by the recovered authority state, record it
as unavailable and leave the use case/source disabled. Do not select an older
still-present pin. Verify selected revisions, nullable-head completion and
formats/contracts as part of reconciliation.

Allocate a new store_generation through the privileged recovery permit while
still fenced; old plans/cursors/mutation requests fail even if integer revisions
match. Recovered receipts retain their original generation and cannot satisfy
current mutations. Historical references remain traceable through the recovery
manifest. Independent acceptance must attempt **freshly issued** plans/tokens
against the recovered pin state: retired, unassigned, withdrawn or unbound
targets remain denied, not merely rejection of pre-restore tokens.

Only named owners can authorize reopening after a complete journal/policy/state
reconciliation manifest through W and independent acceptance evidence. Transition
the coordinator's active generation/frontier under fence; if authority changes
after W, advance/reconcile the frontier before lifting the fence. Release
restore_mode and application routing only when both sides agree and no pending
intent remains. Otherwise stay closed. Numerical RPO for business payload loss
does not authorize loss of security/authority denials; unavailable business
history may be reported, but prior grants cannot be resurrected.

## 11. Decision records and next implementation boundary

Implementation decisions remain proposals, not human deployment authorization.
Supplied review dispositions: Planner approved the proposal ADRs but requested
design changes; Backend approved ADR 0004 and requested changes to 0002/0003/
0005. The latter three and this design are amended for same-reviewer re-review;
no new approval is asserted:

* [ADR 0002](../adr/0002-relational-json-ontology-records.md): normalized
  integrity/identity plus authoritative JSON and explicit operational contracts.
* [ADR 0003](../adr/0003-explicit-ontology-history-and-atomicity.md): full revision
  timelines, committed checkpoint clock, atomic audit and immutable pins.
* [ADR 0004](../adr/0004-delegated-ontology-access-and-governed-writes.md):
  current-admission history and certificate OBO, proposed delegated writes.
* [ADR 0005](../adr/0005-bounded-ontology-migration-and-recovery.md): manifested
  baseline import, explicit history gaps, freeze cutover and recovery gates.

Proposed **next separately authorized implementation** is an isolated,
default-off persistence library and migration rehearsal, not hosted integration:

1. Finalize S4 HTTP/UX compatibility and S6 independent validation matrix, domain
   row schemas, canonical key rules and first synthetic consistency group.
2. Implement SQL repository interfaces/revision validator and offline migration
   manifest/reconciliation logic against synthetic inputs. Existing SQLite
   classes/routes remain available and unchanged; do not auto-migrate or select
   SQL by environment discovery.
3. Author versioned schema migrations (not execute against the supplied target),
   exact database profile validation, parameterized read/routine boundaries and
   disabled adapter. Keep JSON Schema authoritative.
4. Independently validate mocked constraints/transactions/errors/legacy mappings;
   then seek a separate permit for a disposable synthetic SQL integration target
   and permission/concurrency/restore qualification, with exact approved limits.
5. Enable only the approved isolated synthetic scope after human security,
   records and operational acceptance. Hosted agents, Gold replacement, live
   inference, unattended ingestion and wider-domain onboarding are separate.

S7 consolidation here is limited to this handoff/backlog: it does not mark
S4/S6, roadmap checkboxes, human expectations, privacy or live-model gates
complete. Optional A1/A2 and absent operator SQLite do not gate SQL preparation.

## 12. Open decisions and qualification register

| ID | Owner | Required later decision/evidence; affected gate |
|---|---|---|
| Q1 | Operator + identity/network security | Exact untracked database profile, physical database/workspace identity, approved Government SQL audience, DNS/TLS/driver/network and certificate OBO with intended users. Operator availability confirmation stands; hosted reads remain disabled until this path is qualified. |
| Q2 | Backend + SQL/security owner | Types/collation/JSON predicates/FKs/filtered indexes/key lengths, SERIALIZABLE/locking and transactional routine enforcement on target; expected error/timeout/ambiguous commit behavior. No temporal/ledger/CDC assumption. |
| Q3 | Identity/governance owners | Delegated write permission model, nonspoofable actor binding, current policy source/epochs, routine encapsulation/row surfaces, direct SQL deny tests and separation of duties. Proposed writes not approved grants. |
| Q4 | Domain/data owner | Operational JSON Schemas/identity grain, synthetic effective-time mapping, complete dataset boundaries, cross-release compatibility and bounded first domain input manifest. Full generic storage scope is not permission to onboard arbitrary domains. |
| Q5 | Governance/privacy/records | Retention, holds/redaction precedence/quorum, actor visibility, artifact/export policy and treatment of mock legacy approvals. No policy value approved by this design. |
| Q6 | Security/operations | Privileged threat model, independent hash/permission audit custody, complete authority/restriction/hold recovery journal and visibility-fence coordinator, trusted reopening watermark, backup/restore medium/residency and artifact availability. SQL alone is not tamper-proof; unresolved journal/fence keeps routes closed. |
| Q7 | Operations/data owners | Actual legacy inventory, accepted gaps, freeze/rollback windows, reconciliation sign-offs, numeric RPO/RTO/performance/volume targets and restore evidence. No absent SQLite invented. |
| Q8 | Backend/Frontend (S4), Test owner (S6) | Final API/UX envelopes, paging/disclosure/error/dirty-state behavior; independent mocked versus qualified integration acceptance matrix. No tests run/written here. |
| Q9 | Planner + human scope owners | Independent review of this document/ADRs and bounded implementation assignment; roadmap reconciliation without altering historical PDF/HTML or claiming live gates closed. |

**HANDOFF:** The same Planner and Backend Dev reviewers for independent re-review
of this amended design and ADRs 0002/0003/0005 against all seven union findings;
ADR 0004 is unchanged with its reported approval preserved. No re-review result
is claimed. S4 to Backend/Frontend and S6 to Test owner. Human
domain, governance/security/privacy/records and operations owners retain the
decisions in §12. No self-review, test execution, DDL, credential/token operation,
cloud call, migration, deployment or application/runtime change was performed.

## 13. Bounded metadata-only `ontology_i2` catalog delta

**Date:** 2026-12-21. **Status:** proposed architecture/API delta for the
approved bounded metadata-candidate implementation. The user has authorized
the scoped source reads and import subject to technical capability; no live
operation was performed for this document change. This authorization does not
enable unavailable target functionality or authorize DDL, destructive cleanup,
deployment, or unrelated operations. The exact current live blocker to durable
metadata import is that no governed metadata-import writer/authority path is
enabled.

### 13.1 Scope and evidence boundary

This checkpoint admits metadata and verified provenance only. It never copies
business rows into `ontology_i2`, imports sample values/counts, creates
relationship instances, or treats a successful metadata read as authority to
read business data. The fixed candidate boundary is:

* **Nine mirrored SalesLT objects:** `SalesLT.Address`,
  `SalesLT.Customer`, `SalesLT.CustomerAddress`, `SalesLT.Product`,
  `SalesLT.ProductCategory`, `SalesLT.ProductDescription`,
  `SalesLT.ProductModelProductDescription`,
  `SalesLT.SalesOrderDetail`, and `SalesLT.SalesOrderHeader`. Admit only
  supplied source primary-key, unique-key and foreign-key metadata. Exclude
  `SalesLT.ProductModel` (unreplicated), all other/system objects, `dbo`
  utilities, `PasswordHash` and `PasswordSalt` columns/properties, and every
  source row.
* **Five Gold objects:** `qm_gold_exposure_evidence`,
  `qm_gold_program_exposure`, `qm_gold_obsolescence_evidence`,
  `qm_gold_supplier_risk_evidence`, and
  `qm_gold_material_readiness_evidence`.
* **Eleven Silver candidates:** `qm_silver_supplier`, `qm_silver_part`,
  `qm_silver_program`, `qm_silver_bom`, `qm_silver_purchase_order`,
  `qm_silver_part_lifecycle`, `qm_silver_inventory_balance`,
  `qm_silver_schedule_buffer`, `qm_silver_program_demand`,
  `qm_silver_inventory_allocation`, and `qm_silver_po_allocation`.
  A Silver candidate becomes an admitted catalog object only when its
  source-to-output lineage to at least one of the five named Gold objects is
  verified against the relevant notebook. Unverified or ambiguous mappings
  remain visible as unresolved capture evidence, not admitted catalog
  definitions. No Bronze object is in this checkpoint.

The notebook evidence basis is `fabric/notebooks/README.md` and the referenced
`build_silver_gold.ipynb`, `build_obsolescence.ipynb`,
`build_supplier_risk.ipynb`, `build_planning_inputs.ipynb`, and
`build_material_readiness.ipynb`. That material describes derivation contracts;
it does not itself constitute a source schema capture or prove the live target
still has the described schema. Candidate preparation does not create
column-level catalog mappings. Any later mapping requires the exact captured
column and verified notebook lineage where relevant. Do not infer missing
SalesLT keys, Silver lineage, business meaning, grain, or physical columns from
table names or fixture prose.

### 13.2 Capture, completeness and mapping rules

Metadata candidate preparation describes the approved source objects without
persisting a new capture artifact. Each candidate is source-qualified and may
contain object identity/kind; ordered column names and supplied native
type/facets/nullability, collation and character semantics; and supplied
primary-key, unique-key and foreign-key declarations. Preserve the complete
ordered column list for each constraint, exact constraint identity and supplied
constraint state, plus completeness of each declaration set. Record capture
time/method and capture-contract/tool version in the transient result. Capture
no row values, samples, row counts, statistics, credentials, connection strings
or unrestricted object inventory. Filter `PasswordHash` and `PasswordSalt`
before candidate/property projection or API disclosure.

For each object, primary-key, unique-key and foreign-key declaration-capture
state distinguishes a complete declaration set (including a verified empty
set) from partial, unknown, not-captured or unavailable declarations. Preserve
each supplied declaration and its identity/state metadata; absence from an
incomplete or unavailable set is not evidence that no constraint exists.
Retain ordered composite columns exactly; do not sort, pair by name, or
normalize them. A foreign key is eligible only when its ordered target columns
match, position for position, the complete primary-key or unique-key columns of
that exact source-qualified target object. Where referenced-constraint identity
is supplied, it must agree with that captured key. If the target key, ordered
columns, identity, state or completeness cannot be established, retain the
foreign-key evidence as unresolved and do not infer a key, target or edge.

Existing capture readers and bytes remain compatible and unchanged. Any added
capture representation uses a separately versioned reader/contract; a legacy
capture that lacks unique-key or constraint-state information remains
`not-captured`/unavailable for those facts. Do not rewrite old bytes, infer a
verified-empty unique-key set, or upgrade a legacy capture into complete
evidence by default.

Completeness is explicit at candidate and member level. Known values remain
distinct from unknown, not captured, excluded, or unavailable; SQL `NULL` is
not a substitute for missing metadata. Preserve source declarations and any
pre-existing protected capture bytes unchanged. If a candidate cannot establish
a constraint or column facet, represent that fact as unknown/unavailable and
leave the corresponding mapping unresolved. Never synthesize a key, FK,
property, join, cardinality, lineage edge, or “no relationship” assertion from
absence of metadata. A partial candidate may be returned with explicit gaps,
but it cannot be represented as complete, published, persisted, or used to
authorize an evidence read.

`ontology/contracts/catalog.schema.json` version 1.0.0 and
`ontology/contracts/validate.py` remain the authority for ontology catalog
documents and reference/key validation. They do not model physical SQL column
types, source-metadata completeness or notebook lineage; do not add fields to
that strict schema or claim the validator proves those facts. Candidate
metadata and lineage remain separate, versioned representations. Candidate
preparation does not project source columns into catalog properties, create a
catalog document, or define target mappings. Any later catalog mapping requires
separately established source evidence and a reviewed definition; unknown
metadata is never guessed into catalog fields.

The checked-in notebooks distinguish persisted table reads from values derived
in memory within the same notebook. The following table records the direct
table inputs to each selected Gold output; it does not claim that these
notebooks have been executed against a current Lakehouse:

| Gold output(s) | Direct persisted table inputs in the notebook | Same-notebook derivation and lineage notes |
|---|---|---|
| `qm_gold_exposure_evidence`, `qm_gold_program_exposure` | None from Silver. | `build_silver_gold.ipynb` reads the five `qm_bronze_{program,supplier,part,bom,purchase_order}` tables, builds normalized rows in memory, then constructs both Gold outputs from those rows before writing Silver or Gold. The Silver tables emitted by that notebook are sibling outputs, not Gold inputs. The checked-in notebook therefore establishes no direct Silver-to-these-Gold links; in particular `qm_silver_supplier` has no direct reader among these Gold notebooks. |
| `qm_gold_obsolescence_evidence` | `qm_silver_part`, `qm_silver_bom`. | `build_obsolescence.ipynb` defines lifecycle records in memory and uses them to build the lifecycle Bronze and Silver outputs as well as Gold. Gold uses that in-memory lifecycle map and records `qm_bronze_part_lifecycle` as its lifecycle source; it does not read `qm_silver_part_lifecycle`. |
| `qm_gold_supplier_risk_evidence` | `qm_silver_part`, `qm_silver_bom`, `qm_silver_purchase_order`. | `build_supplier_risk.ipynb` directly reads these three Silver tables to construct Gold. |
| `qm_gold_material_readiness_evidence` | `qm_silver_program`, `qm_silver_part`, `qm_silver_bom`, `qm_silver_purchase_order`, `qm_silver_inventory_balance`, `qm_silver_schedule_buffer`, `qm_silver_program_demand`, `qm_silver_inventory_allocation`, `qm_silver_po_allocation`. | `build_material_readiness.ipynb` directly reads these four dependency and five planning Silver tables. The Gold rows are computed from the loaded records in memory. |

For catalog provenance, represent a Silver-to-Gold link as a direct table-input
link only when the notebook reads that persisted Silver table. Do not infer such
a link from co-emission, common Bronze ancestry, a same-notebook in-memory
intermediate, or a Gold source-table label. In particular,
`qm_silver_part_lifecycle` is not a direct input to obsolescence Gold, and the
Silver outputs of `build_silver_gold.ipynb` are not inputs to its Gold outputs.
Keep same-notebook/in-memory derivation as distinct notebook provenance if
needed; it is not a Silver-table read edge. The eleven Silver objects remain
metadata candidates, but candidates without a verified direct input link to a
selected Gold output remain unresolved for Silver-to-Gold lineage. Record every
accepted link against the concrete notebook artifact/version and available
input/output references. Lineage is provenance between derived objects, not an
ontology relationship type or instance.

### 13.3 Source relationships versus ontology relationships

A captured SQL foreign-key declaration is source-schema evidence: it states
what the captured source declares, with its exact source-qualified endpoint
objects and columns. It is not automatically a semantic ontology
relationship. Likewise, a notebook Silver-to-Gold lineage statement is
derivation provenance, not a relationship between business entities.

An ontology relationship definition is an explicit catalog mapping with
validated endpoint entity definitions, complete key-column mappings and
cardinality under the existing catalog schema. It may be authored only when
source evidence and reviewed domain meaning support that exact definition; the
catalog validator's same-source requirement still applies. Source FKs may be
shown as source facts without generating such definitions. No relationship
instances are populated in this metadata-only scope.

Never create an ontology relationship edge between the SalesLT mirror source
and the Lakehouse Gold/Silver source, or between any other distinct source
identities. Keep the two source identities separate even if names or business
terms coincide. A provenance reference to an output's verified notebook
lineage is separately typed and cannot be traversed as an entity relationship,
used as a join, or presented as a business fact.

### 13.4 Target persistence, revision and audit boundary

The target is the existing Fabric SQL `ontology_i2` catalog boundary, but this
delta does not change or execute the authored inert 29-table initialization
artifact. Its current contract is the disabled
`ontology/sql_repository.py`/`ontology/migrations/i2_schema_initialization.sql`
prototype. There is no enabled governed metadata-import writer/authority path.
That is the exact current technical blocker to durable target writes; missing
user approval is not the blocker. The user has authorized scoped source reads
and import subject to technical capability, but that authorization does not
create a writer, establish target schema/authority capability, or make a
candidate a committed import. The existing generation/checkpoint, `ChangeSet`,
`AuditTarget` and `MutationReceipt` are not available as a durable import path
for this bounded deliverable.

The bounded code deliverable is metadata-only candidate preparation. It may
read only the approved source metadata using the approved caller/OBO path when
that adapter is technically available, and validates/prepares source-qualified
candidate metadata in memory. It does not write `ontology_i2`, persist a new
capture/import artifact, create an import receipt, advance a catalog revision,
or claim reload/read-after-write behavior. No target columns, mappings, joins,
or persistence schema are specified or inferred here. The approved plan names
`SourceCatalogArtifact` and `SourceCatalogImportReceipt` as protected existing
source-catalog evidence; their exact physical schema is not inferred, and they
are not claimed to be tables in the authored 29-table initializer.

Preserve `SourceCatalogArtifact` bytes and `SourceCatalogImportReceipt` rows
verbatim. Do not delete, update, reserialize, “clean up,” or overwrite them.
Candidate preparation does not append to or replace either protected resource.
These protected rows/bytes must be preserved; no preservation count or current
state is asserted by this design.

There is no persisted-import, durable receipt, catalog-revision, or reload
contract in this bounded deliverable. A future durable import requires a
separately enabled and reviewed governed writer/authority path and a compatible
target contract; it is not implemented or specified by this section. Never
fall back to SQLite, a local fixture, a newer catalog, an alternate source, an
app identity, or an unaudited SQL write.

The user supplied the following expected table counts. They are unverified
expectations, not observations, source results, target-state assertions, or
acceptance evidence:

| Table | User-supplied expected count (unverified) |
|---|---:|
| `DemoCatalog` | 1 |
| `DemoExtension` | 1 |
| `DemoImportReceipt` | 2 |
| `DemoPublicationExtension` | 1 |
| `DemoRecord` | 6 |
| `DemoPublishedCatalog` | 0 |
| `DemoPublicationEvent` | 0 |
| `SourceCatalogArtifact` | 1 |
| `SourceCatalogImportReceipt` | 1 |
| All other listed tables | 0 |

These are not permission to change any of those tables. In particular, preserve
all existing `SourceCatalogArtifact` bytes and `SourceCatalogImportReceipt`
rows regardless of whether their actual counts match the supplied expectations.

### 13.5 Operational, security and UI boundary

Any future hosted service must use the Government authenticated boundary and
current policy described in §§6 and 9: validate bearer issuer, tenant,
audience, signature, lifetime, approved client and delegated scope before
admission; use the caller's certificate-backed OBO for each future Fabric
metadata read. A durable mutation is outside this bounded deliverable and would
require a separately enabled and qualified governed writer/authority path. No
`X-Demo-Actor`, service-identity SQL fallback, request-selected endpoint,
connection/profile, source object, SQL text, role, grant or policy is allowed.
Use exact server-side source/object allowlists. Require HTTPS, TLS/hostname
validation, same-origin or exact allowlisted CORS (never `*`), strict JSON,
bounded request/response sizes and deadlines, parameterized metadata queries,
and no redirect or commercial-cloud fallback.

General logs contain only correlation/request IDs, fixed result codes,
bounded counts and latency. Do not log bearer assertions, certificates,
connection settings, raw SQL, source row data, unrestricted schema dumps,
free-form reasons or exception text. Return fixed safe errors, no partial
candidate presented as complete, and no inferred absence on timeout. A source
timeout, integrity mismatch, unrecognized object, incomplete required
key/unique-key/FK capture, or invalid notebook evidence blocks candidate
preparation. Preserve available metadata gaps; do not silently repair them or
retry.

The current local React workspace/API remain local prototypes; the current
hosted vanilla-JavaScript app remains separate. Neither currently exposes this
candidate-preparation route, governed metadata-import writer, authority
integration for this workflow, or catalog-authoritative UI read path. UI work is
explicitly outside this bounded deliverable.

**Authorization and capability are distinct:** the user has authorized scoped
source reads and import subject to technical capability. No live source read,
target import/write, migration, cleanup, UI/API behavior, or row verification
was performed by this document change. Candidate preparation is the bounded
deliverable until an enabled governed metadata-import writer/authority path
exists; this is a technical limitation, not a missing-approval claim. DDL,
destructive cleanup and deployment remain outside this scope. No Demo table is
dropped, no protected SourceCatalog row/byte is modified, and no UI is added.

**HANDOFF:** Planner for independent review of this bounded architecture/API
delta. No self-review or implementation approval is claimed.
