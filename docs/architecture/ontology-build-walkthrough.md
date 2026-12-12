# Building an ontology: tables, definitions and graph instances

This illustrative example shows how a data engineer maps physical tables to
business entities and relationships. Names, identifiers and values are
fictional; this is not a deployed ontology or a permission grant.

```mermaid
flowchart TB
    subgraph TABLES["1. Physical tables"]
        direction LR
        S["Suppliers<br/>SupplierId, Name"]
        SP["SupplierParts<br/>SupplierId, PartId"]
        P["Parts<br/>PartId, Description"]
        R["Requirements<br/>ProgramId, PartId<br/>Quantity, NeedBy"]
        G["Programs<br/>ProgramId, Name"]

        S -->|"SupplierId"| SP
        SP -->|"PartId"| P
        G -->|"ProgramId"| R
        R -->|"PartId"| P
    end

    subgraph MODEL["2. Ontology: business definitions you create"]
        direction LR
        OS["Entity type: Supplier"]
        OP["Entity type: Part"]
        OG["Entity type: Program"]

        OS -->|"SUPPLIES<br/>Mapped through SupplierParts"| OP
        OG -->|"REQUIRES<br/>Mapped through Requirements<br/>Attributes: quantity, need-by"| OP
    end

    S -.->|"Entity/key binding"| OS
    P -.->|"Entity/key binding"| OP
    G -.->|"Entity/key binding"| OG

    subgraph INSTANCES["3. Instance graph: connections populated from rows"]
        direction LR
        ACME["Supplier S001<br/>Acme Components"]
        VALVE["Part P100<br/>Hydraulic Valve"]
        ORION["Program G010<br/>Orion"]

        ACME -->|"SUPPLIES"| VALVE
        ORION -->|"REQUIRES<br/>40 units by March 1"| VALVE
    end

    OS -.->|"Supplier row becomes an instance"| ACME
    OP -.->|"Part row becomes an instance"| VALVE
    OG -.->|"Program row becomes an instance"| ORION
```

## What the data engineer defines

The middle layer defines what Supplier, Part and Program mean, identifies their
keys, and declares how source records establish relationships. Solid arrows
within each layer represent key mappings or business relationships; dashed
arrows between layers represent bindings and instantiation, not business edges.

For example:

- A `SupplierParts` row containing `S001, P100` establishes a `SUPPLIES` edge
  between that supplier and part.
- A `Requirements` row containing `G010, P100` establishes a `REQUIRES` edge,
  with quantity and need-by date attached to the relationship.

These illustrative relationships can be many-to-many. Production mappings also
need explicit source-qualified identity, record grain, validity/snapshot,
provenance and duplicate-handling rules. Matching column names alone does not
establish a valid business relationship.

## How an agent uses the relationships

To answer **"Which programs depend on Acme Components?"**, the agent can plan
around this business path:

```text
Acme --SUPPLIES--> Part P100 <--REQUIRES-- Program Orion
```

This establishes a recorded dependency, not a quantified delivery delay.
The relationship can be evaluated through governed table queries; a materialized
graph is optional. Every query or graph traversal must enforce the user's access,
including protection against revealing restricted relationship edges.

See the [interim agent and ontology architecture](interim-agent-ontology.md) for
the proposed discovery, MCP, authorization and phased implementation design.

## Building the interim ontology with existing Fabric Gov capabilities

This second diagram follows the supplied
[Fabric Gov ontology PDF](../../FabricGCCH_Ontology.pdf): build the semantic and
data foundation using available Government services, then transition to native
Fabric IQ when it becomes available and is approved. These are proposed build
steps, not a claim that the components are already deployed.

```mermaid
flowchart TB
    subgraph BUILD["Phase 1: Build the interim capability in Fabric GCC High"]
        ENGINEER["Data engineer and domain owner"]
        CATALOG["Publish entity catalog<br/>Concept IDs, definitions, owners<br/>Keys and relationship mappings"]
        INGEST["Sources and ingestion<br/>Data Factory / Dataflow Gen2<br/>Supported Azure SQL mirroring"]
        EVENTS["Eventstream<br/>Operational events where needed"]

        subgraph STORE["OneLake entity and relationship foundation"]
            GOLD["Lakehouse Gold Delta tables<br/>Supplier, Part, Program<br/>Stable keys and domain schemas"]
            BRIDGES["Relationship tables<br/>SupplierParts and Requirements<br/>Keys, quantity, dates and provenance"]
        end

        MODEL["Power BI semantic model<br/>Descriptions, synonyms, relationships<br/>Governed measures"]
        KQL["Optional Eventhouse KQL graph<br/>make-graph / graph-match<br/>Multi-hop dependency questions"]
        RULES["Optional Activator<br/>Event-driven thresholds and rules"]
        REPORTS["Power BI / supported Copilot<br/>Reports and data questions"]
        GRAPHQL["Optional API for GraphQL<br/>Curated typed entity access"]
        AGENTS["Apps and approved agent consumers<br/>Agent/MCP integration is separate work"]
        ACTIONS["Alerts and approved actions<br/>Separate from read-only agent queries"]

        ENGINEER --> CATALOG
        CATALOG -->|"Define entity keys and bindings"| GOLD
        CATALOG -->|"Define relationship meaning and keys"| BRIDGES
        INGEST --> GOLD
        INGEST --> BRIDGES
        GOLD --> MODEL
        BRIDGES --> MODEL
        GOLD -->|"Approved graph inputs and refresh"| KQL
        BRIDGES -->|"Approved edge inputs and refresh"| KQL
        EVENTS --> KQL
        EVENTS --> RULES
        KQL -->|"Approved event/rule integration"| RULES
        MODEL --> REPORTS
        GOLD --> GRAPHQL
        BRIDGES --> GRAPHQL
        GRAPHQL --> AGENTS
        KQL -->|"Via a governed query tool"| AGENTS
        RULES --> ACTIONS
    end

    subgraph READY["Phase 2: Prepare and validate the transition"]
        REVIEW["Review native feature availability,<br/>compliance, capacity, keys,<br/>bindings and known-answer tests"]
        GATE{"Native Fabric IQ available<br/>in GCC High and approved?"}
        CONTINUE["Continue using the interim capability"]
        REVIEW --> GATE
        GATE -->|"Not yet"| CONTINUE
    end

    CATALOG -.->|"Preserve semantic assets"| REVIEW
    MODEL -.->|"Preserve governed definitions"| REVIEW
    GOLD -.->|"Review future binding eligibility"| REVIEW
    BRIDGES -.->|"Review relationship compatibility"| REVIEW

    subgraph FUTURE["Phase 3: Native Fabric IQ cutover - future and conditional"]
        GENERATE["Generate or map native ontology<br/>from governed semantic assets"]
        BIND["Review entity keys and relationships<br/>Complete source bindings<br/>Use eligible Delta bindings for graph"]
        NATIVE["Native ontology consumers<br/>Optional native graph and rule migration<br/>Validate delegated access and answer parity"]
        CUTOVER["Repoint approved agent integrations<br/>Retire interim components only<br/>after native replacements pass acceptance"]

        GENERATE --> BIND
        BIND --> NATIVE
        NATIVE --> CUTOVER
    end

    GATE -->|"Yes"| GENERATE
    MODEL -.->|"Reuse where compatible"| GENERATE
    GOLD -.->|"Reuse entity data"| BIND
    BRIDGES -.->|"Reuse relationship data"| BIND
```

### Reading this build path

- **The catalog records the business design.** Define entities, keys,
  relationships, ownership and mappings before asking an agent to use them.
- **Gold and relationship tables hold the records.** For example,
  `SupplierParts` supplies the edges connecting supplier and part instances.
- **The semantic model supplies governed analytical meaning.** Reuse its
  descriptions and measures rather than recreating calculations in prompts.
- **Eventhouse adds optional relationship traversal.** KQL graph semantics are
  not the unsupported native Fabric IQ graph-model item. Validate the specific
  Government operators, ingestion/refresh and access controls before using them.
- **GraphQL and reports expose curated consumption paths.** Neither automatically
  implements agent discovery; the agent/MCP tools described in the architecture
  proposal remain a separate layer.
- **Activator adds optional rules and actions.** It is not required for the
  initial read-only ontology-informed question experience.
- **Native cutover reuses assets where compatible.** Do not assume automatic
  one-to-one migration of measures, rules, bindings, permissions or interfaces.

The arrows show design and data dependencies, not inherited permissions.
Semantic-model RLS does not automatically protect direct SQL, GraphQL or copied
KQL graph data. Every consumption path needs validated user authorization.
The Lakehouse-centered path reflects the PDF's proposed foundation; it does not
require every future registered source to be copied into that Lakehouse.
