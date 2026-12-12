import { useEffect, useRef, useState } from "react";
import { ApiError, request, useApi } from "./api";
import type { Action, CatalogRecord, Definition, Entity, Event, Identity, Relationship, Version } from "./api";
import { Diagram } from "./Diagram";
import type { Selection } from "./Diagram";
import { Authoring } from "./Authoring";
import { UseCaseAssignments } from "./UseCaseAssignments";

const actions: { id: Action; label: string; role: string; state: string }[] = [
  { id: "validate", label: "Validate", role: "editor", state: "draft" },
  { id: "review", label: "Review", role: "reviewer", state: "validated" },
  { id: "publish", label: "Publish", role: "publisher", state: "reviewed" },
  { id: "retire", label: "Retire", role: "publisher", state: "published" },
];

function Details({ definition }: { definition: Definition | undefined }) {
  if (!definition) return <aside className="details"><h2>Definition details</h2><p>Select an item from the map or list.</p></aside>;
  const entity = "key" in definition ? definition as Entity : null;
  const relationship = "source" in definition ? definition as Relationship : null;
  return <aside className="details" aria-label="Definition details">
    <span className="eyebrow">{entity ? "Entity type" : "Relationship type"}</span>
    <h2>{definition.name}</h2><code>{definition.id}</code>
    <p>{definition.description}</p>
    <h3>Identity &amp; meaning</h3>
    {entity && <><p><strong>Key:</strong> {entity.key.join(", ")}</p>
      <p><strong>Aliases:</strong> {entity.synonyms.join(", ") || "None declared"}</p></>}
    {relationship && <dl>
      <dt>Direction</dt><dd>{relationship.source.entity_type_id} &rarr; {relationship.target.entity_type_id}</dd>
      <dt>Targets per source</dt><dd>{relationship.cardinality.targets_per_source}</dd>
      <dt>Sources per target</dt><dd>{relationship.cardinality.sources_per_target}</dd>
    </dl>}
    <p className="hint">{definition.grain}</p>
    <h3>Properties ({definition.properties.length})</h3>
    {definition.properties.length === 0 && <p className="hint">No relationship properties declared.</p>}
    {definition.properties.map(property => <article className="property" key={property.id}>
      <strong>{property.name}</strong><code>{property.id}</code>
      <p>{property.description}</p>
      <p className="hint">{property.data_type} &middot; {property.nullable ? "Nullable" : "Required"} &middot; Unit: {property.unit ?? "Not declared"}</p>
      <p className="hint">{property.null_semantics}</p>
      <p className="mapping">Column: <code>{definition.binding.property_columns[property.id]}</code></p>
    </article>)}
    <h3>Source mapping</h3>
    <p><code>{definition.binding.source_id}</code></p>
    <p><code>{definition.binding.object_schema}.{definition.binding.object_name}</code></p>
    <p className="hint">A mapping does not grant source or row access.</p>
  </aside>;
}

export default function App() {
  const [actor, setActor] = useState("demo-editor");
  const [catalogChoice, setCatalogChoice] = useState("");
  const [versionChoice, setVersionChoice] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [pending, setPending] = useState<Action | null>(null);
  const [notice, setNotice] = useState("");
  const [noticeError, setNoticeError] = useState(false);
  const [editor, setEditor] = useState<"create" | "edit" | "catalog" | null>(null);
  const [assignmentsOpen, setAssignmentsOpen] = useState(false);
  const assignmentLauncher = useRef<HTMLButtonElement>(null);
  const assignmentsWereOpen = useRef(false);
  const locked = pending !== null || editor !== null || assignmentsOpen;
  const identity = useApi<Identity>("/identity", actor, refresh);
  const catalogIds = identity.data?.catalog_ids ?? [];
  const catalogId = catalogIds.includes(catalogChoice) ? catalogChoice : catalogIds[0] ?? "";
  const collection = catalogId ? `/catalogs/${encodeURIComponent(catalogId)}/versions` : null;
  const versions = useApi<{ versions: Version[] }>(collection, actor, refresh);
  const available = versions.data?.versions ?? [];
  const version = available.some(item => item.catalog_version === versionChoice) ? versionChoice
    : available.length === 1 ? available[0].catalog_version : "";
  const path = collection && version ? `${collection}/${encodeURIComponent(version)}` : null;
  const record = useApi<CatalogRecord>(path, actor, refresh);
  const history = useApi<{ events: Event[] }>(path ? `${path}/history` : null, actor, refresh);
  const error = identity.error || versions.error || record.error || history.error;
  const loading = identity.loading || versions.loading || record.loading || history.loading;
  const current = !error && !loading && record.data && history.data ? record.data : null;
  const catalog = current?.catalog;
  const definition = catalog && (selection?.kind === "relationship"
    ? catalog.relationship_types.find(item => item.id === selection.id)
    : catalog.entity_types.find(item => item.id === selection?.id) ?? catalog.entity_types[0]);

  useEffect(() => {
    if (!assignmentsOpen && assignmentsWereOpen.current) assignmentLauncher.current?.focus();
    assignmentsWereOpen.current = assignmentsOpen;
  }, [assignmentsOpen]);

  async function act(action: Action) {
    if (!current || !path || locked) return;
    if (action === "publish" || action === "retire") {
      const effect = action === "retire" ? "This blocks active reads and preserves the release snapshot." : "This creates an immutable release.";
      if (!window.confirm(`${action === "publish" ? "Publish" : "Retire"} ${version}? ${effect} Test identities only.`)) return;
    }
    setPending(action);
    setNotice("");
    setNoticeError(false);
    try {
      await request<void>(`${path}/${action}`, actor, { body: { expected_revision: current.revision } });
      setNotice(`${actions.find(item => item.id === action)?.label} succeeded for version ${version}.`);
      setRefresh(value => value + 1);
    } catch (error) {
      setNoticeError(true);
      setNotice(error instanceof Error ? error.message : "The action failed.");
      if (error instanceof ApiError && error.status === 409) {
        setNotice(`${error.message} Reloading the current revision; your action was not retried.`);
        setRefresh(value => value + 1);
      }
    } finally {
      setPending(null);
    }
  }

  function chooseActor(value: string) {
    setActor(value);
    setSelection(null);
    setNotice("");
  }

  return <main>
    <header className="masthead">
      <div><p className="brand">QUARTERMASTER / SEMANTIC WORKSPACE</p><h1>Ontology catalog</h1>
        <p>Explore business definitions, inspect mappings and manage reviewed releases.</p></div>
      <span className="local-badge">Local prototype</span>
    </header>
    <div className="warning"><strong>Test identities only &mdash; not sign-in.</strong> Synthetic metadata, local SQLite and no live Fabric connection. Do not deploy or tunnel this service.</div>
    <section className="toolbar" aria-label="Workspace selection">
      <label>Test identity<select aria-label="Test identity" value={actor} disabled={locked}
        onChange={event => chooseActor(event.target.value)}>
        <option value="demo-editor">Demo editor</option><option value="demo-reviewer">Demo reviewer</option>
        <option value="demo-publisher">Demo publisher</option>
      </select></label>
      <label>Catalog<select aria-label="Catalog" value={catalogId} disabled={!catalogId || locked}
        onChange={event => { setCatalogChoice(event.target.value); setVersionChoice(""); setSelection(null); }}>
        {!catalogId && <option value="">No catalog available</option>}
        {catalogIds.map(id => <option key={id}>{id}</option>)}
      </select></label>
      <label>Version<select aria-label="Version" value={version} disabled={available.length === 0 || locked}
        onChange={event => { setVersionChoice(event.target.value); setSelection(null); setNotice(""); }}>
        {!version && <option value="">Choose a version</option>}
        {available.map(item => <option key={item.catalog_version} value={item.catalog_version}>
          {item.catalog_version} &middot; {item.state}
        </option>)}
      </select></label>
      <button className="secondary refresh" disabled={locked || loading}
        onClick={() => { setNotice(""); setRefresh(value => value + 1); }}>Refresh</button>
    </section>
    <div className="actions"><button className="secondary" ref={assignmentLauncher}
      disabled={locked || !identity.data || !!identity.error} onClick={() => setAssignmentsOpen(true)}>
      Use-case assignments
    </button></div>
    {assignmentsOpen && identity.data && <UseCaseAssignments actor={actor} identity={identity.data} onClose={() => {
      setAssignmentsOpen(false);
    }} />}
    {notice && <p className={`notice${noticeError ? " notice-error" : ""}`} role="status" aria-label="Action result">{notice}</p>}
    {error && <div className="error" role="alert"><strong>Unable to load the workspace.</strong> {error} No previous catalog is shown.</div>}
    {loading && <p className="empty" role="status" aria-label="Loading workspace">Loading admitted catalog metadata&hellip;</p>}
    {!loading && !error && !current && <section className="empty"><h2>{available.length > 0 ? "Choose a version" : "No catalog versions available"}</h2>
      <p>{available.length > 0 ? "Select an exact catalog version to inspect it." : "This approved catalog ID has no versions. Select an existing catalog and version, then use New ontology to copy it here. Seed the synthetic fixture if no catalogs exist."}</p></section>}
    {catalog && current && <>
      <section className="summary">
        <div><span className="eyebrow">VERSION {catalog.catalog_version} / REVISION {current.revision}</span>
          <h2>{catalog.name}</h2><p>{catalog.description}</p></div>
        <div className="summary-stats"><span className={`state state-${current.state}`} data-testid="workflow-state">{current.state}</span>
          <p>{catalog.entity_types.length} entity types &middot; {catalog.relationship_types.length} relationships &middot; {catalog.sources.length} sources</p></div>
      </section>
      <div className="authoring-actions">
        <div className="actions">
          <button className="secondary"
            disabled={locked || catalogIds.length < 2 || !identity.data?.roles.includes("editor")}
            onClick={() => { setNotice(""); setEditor("catalog"); }}>New ontology</button>
          <button disabled={locked || !identity.data?.roles.includes("editor")}
            onClick={() => { setNotice(""); setEditor("create"); }}>New draft version</button>
          <button className="secondary"
            disabled={locked || !identity.data?.roles.includes("editor") || ["published", "retired"].includes(current.state)}
            onClick={() => { setNotice(""); setEditor("edit"); }}>Edit draft</button>
        </div>
        <p className="hint">Editor role required. Released versions must be copied to an unused version; cancel editing before changing identity or navigating.</p>
        <p className="hint">New ontology copies this version to an unused approved catalog ID. Configure additional IDs with the launcher's repeatable --catalog-id option; browser requests cannot grant access.</p>
      </div>
      {editor && collection && <Authoring mode={editor} catalogIds={catalogIds} record={current} actor={actor}
        collection={collection} selection={selection}
        onSaved={(savedCatalogId, savedVersion) => {
          setEditor(null); setCatalogChoice(savedCatalogId); setVersionChoice(savedVersion); setNoticeError(false);
          if (savedCatalogId !== catalogId) setSelection(null);
          setNotice(`Draft ${savedVersion} saved. Validation and review are required before publication.`);
          setRefresh(value => value + 1);
        }}
        onClose={() => { setEditor(null); setRefresh(value => value + 1); }} />}
      <div className="workspace">
        <nav className="type-list" aria-label="Ontology definitions">
          <h2>Entity types</h2>
          {catalog.entity_types.map(item => <button key={item.id} aria-label={`Inspect entity type: ${item.name}`} className={definition?.id === item.id && "key" in definition ? "selected" : ""}
            onClick={() => setSelection({ kind: "entity", id: item.id })}>{item.name}<span>{item.properties.length} properties</span></button>)}
          <h2>Relationships</h2>
          {catalog.relationship_types.map(item => <button key={item.id} aria-label={`Inspect relationship type: ${item.name}`} className={definition?.id === item.id && "source" in definition ? "selected" : ""}
            onClick={() => setSelection({ kind: "relationship", id: item.id })}>{item.name}<span>{item.source.entity_type_id} &rarr; {item.target.entity_type_id}</span></button>)}
        </nav>
        <Diagram key={`${catalog.catalog_id}:${catalog.catalog_version}:${actor}`} catalog={catalog} select={setSelection} />
        <Details definition={definition} />
      </div>
      <div className="governance-grid">
        <section className="governance"><div className="panel-title"><h2>Release workflow</h2><span className="badge">Server enforced</span></div>
          <p className="hint">Draft &rarr; Validated &rarr; Reviewed &rarr; Published &rarr; Retired. Editing resets review; released versions cannot be overwritten.</p>
          <div className="actions">{actions.map(action => <button key={action.id}
            className={action.id === "retire" ? "secondary" : ""}
            disabled={locked || current.state !== action.state || !identity.data?.roles.includes(action.role)}
            title={`Requires ${action.role} role and ${action.state} state. Editors cannot approve their own version.`}
            onClick={() => void act(action.id)}>{pending === action.id ? "Working..." : action.label}</button>)}</div>
          <dl><dt>Owner</dt><dd>{catalog.governance.owner_ref}</dd><dt>Metadata policy</dt><dd>{catalog.governance.metadata_policy_ref}</dd>
            <dt>Reviewer</dt><dd>{catalog.governance.reviewed_by ?? "Not reviewed"}</dd>
            <dt>Published</dt><dd>{catalog.governance.published_at ?? "Not published"}</dd></dl>
          <p className="hint">{catalog.governance.change_summary}</p>
        </section>
        <section className="audit"><h2>Audit history</h2><ol>
          {history.data?.events.map(event => <li key={event.sequence}><strong>{event.action}</strong>
            <span>{event.actor_id} &middot; revision {event.revision}</span><time dateTime={event.occurred_at}>{event.occurred_at}</time></li>)}
        </ol></section>
      </div>
      <section className="sources"><h2>Source references</h2>
        {catalog.sources.map(source => <article key={source.id}><h3>{source.id}</h3>
          <p>{source.description}</p><p className="hint">Snapshot: {source.snapshot.value} &middot; Dataset: {source.dataset_version} &middot; Calculation: {source.calculation_version}</p>
        </article>)}
      </section>
    </>}
    <footer>Ontology management prototype &middot; View-only graph layout &middot; Definitions, not business instances &middot; No production authentication</footer>
  </main>;
}
