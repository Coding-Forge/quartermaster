# Ontology catalog contracts

This isolated component starts with a JSON contract and a synthetic draft
catalog. It does not change the hosted Quartermaster API, connect to Fabric,
create a database, execute queries or implement an editor/agent.

## Validate locally

From the repository root, using Python 3.13 and uv:

```bash
uv sync --project ontology --locked
uv run --project ontology --locked python ontology/contracts/validate.py
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_catalog.py' -k test_composite_keys_require_all_endpoint_columns
```

uv manages a separate `ontology/.venv` and committed `uv.lock`. It does not
migrate the existing application's requirements files or root environment.

## Contract and example

[`contracts/catalog.schema.json`](contracts/catalog.schema.json) is the
structural authority, using JSON Schema Draft 2020-12.
[`contracts/validate.py`](contracts/validate.py) additionally checks identifier
uniqueness, references, complete/non-null entity keys, property mappings,
same-source relationship endpoints and publication/review ordering.
The validator uses `jsonschema`; future Pydantic API models must preserve this
contract rather than define a competing format.

[`contracts/fixtures/supply-chain.catalog.json`](contracts/fixtures/supply-chain.catalog.json)
describes `Supplier -> supplies -> Part <- requires <- Program` using the
existing `dbo.qm_gold_exposure_evidence` column and version names. It is a
reviewable draft, not a published catalog or proof of source access.

- Entity and relationship definitions are metadata, not copies of suppliers,
  parts or program records. Property IDs are local to their owning definition.
- Entity identities are qualified by logical source ID, entity type and the
  complete declared key. The source snapshot identifies the observation context;
  matching names or column names alone never establishes identity.
- Source `connection_ref` and `metadata_policy_ref` values are symbolic handles,
  not credentials, endpoints, permissions or implemented policy checks. A future
  consumer must resolve them from trusted configuration and enforce caller
  authorization before exposing metadata or reading rows. Unresolved policy
  references must fail closed.
- The initial source contract is synthetic, read-only Fabric SQL using delegated
  user identity and an exact snapshot. It carries dataset/calculation versions.
  Bindings are identifiers and mappings, never model-provided SQL.
- Source rows repeat entities across program/BOM evidence. Bindings declare that
  identical projections collapse and conflicting facts fail; the validator
  checks definitions only, not rows or physical column existence.
- Cardinality describes the recorded relationship, not supplier alternates or
  future performance. Cross-source mappings, data execution and domain
  calculations are outside this first contract.
- `schema_version` versions the format; `catalog_version` versions the semantic
  content independently. Published/retired metadata requires review/publication
  timestamps, but this validator does not authenticate reviewers, authorize
  publication, enforce stored-version immutability or implement workflow
  transitions. Those belong to the future publication service.

See the [interim architecture](../docs/architecture/interim-agent-ontology.md)
for the broader catalog, delegated-access and agent design. Later slices can
add calculation references and richer provenance after the first dependency
question proves the contract; these definitions do not claim readiness or
program delivery-slip calculations.
