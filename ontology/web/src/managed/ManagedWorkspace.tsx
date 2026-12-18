import { useCallback, useEffect, useRef, useState } from "react";
import { createAuth, SessionChanged } from "../pilot/auth";
import type { PilotAuth } from "../pilot/auth";
import type { WebConfig } from "../pilot/api";
import { CatalogDetails } from "../CatalogDetails";
import { Diagram } from "../Diagram";
import type { Selection } from "../Diagram";
import { DraftEditor } from "./DraftEditor";
import { ContextPanel, CoveragePanel, HistoryCollection, MetadataView, PageControls, RecordCollection, RecordInspector } from "./Inspection";
import { ManagedFailure } from "./model";
import type { CollectionPage, DraftFailure, DraftIntent, HistoryEntry, ManagedService, RecordDetail, RecordKind, RecordReference, RecordSelection, RecordSummary } from "./model";
import "./managed.css";

type Bootstrap = Awaited<ReturnType<ManagedService["bootstrap"]>>;
type Head = Awaited<ReturnType<ManagedService["catalog"]>>;
type Tab = "Definitions" | "Records" | "Evidence" | "History";
type Fence = { requestId: string; message: string };
const tabs: readonly Tab[] = ["Definitions", "Records", "Evidence", "History"];

/**
 * Deliberately not a query-string mode or a pilot-storage alias.
 * Mount only from an explicitly server-selected composition with a validated
 * managed transport. Existing local and pilot entry points remain unchanged.
 */
export function ManagedWorkspace({ config, createService }: {
  config: WebConfig; createService: (token: () => Promise<string>) => ManagedService;
}) {
  const [phase, setPhase] = useState("Preparing sign-in");
  const [ready, setReady] = useState(false);
  const [bootstrap, setBootstrap] = useState<Bootstrap | null>(null);
  const [catalogId, setCatalogId] = useState("");
  const [versions, setVersions] = useState<CollectionPage<{ version: string }> | null>(null);
  const [version, setVersion] = useState("");
  const [head, setHead] = useState<Head | null>(null);
  const [sourceId, setSourceId] = useState("");
  const [datasetId, setDatasetId] = useState("");
  const [tab, setTab] = useState<Tab>("Definitions");
  const [kind, setKind] = useState<RecordKind>("entity");
  const [definitionId, setDefinitionId] = useState("");
  const [limit, setLimit] = useState(50);
  const [definition, setDefinition] = useState<Selection | null>(null);
  const [page, setPage] = useState<CollectionPage<RecordSummary> | null>(null);
  const [detail, setDetail] = useState<RecordDetail | null>(null);
  const [history, setHistory] = useState<CollectionPage<HistoryEntry> | null>(null);
  const [historyReference, setHistoryReference] = useState<RecordReference | null>(null);
  const [historical, setHistorical] = useState(false);
  const [editor, setEditor] = useState<"edit" | "copy" | null>(null);
  const [draftFailure, setDraftFailure] = useState<DraftFailure | null>(null);
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [fence, setFence] = useState<Fence | null>(null);
  const [stale, setStale] = useState(false);
  const auth = useRef<PilotAuth | null>(null);
  const service = useRef<ManagedService | null>(null);
  const epoch = useRef(0);
  const busy = useRef(false);
  const dirty = useRef(false);
  const uncertain = useRef<Fence | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const launcher = useRef<HTMLButtonElement | null>(null);
  const onDirty = useCallback((value: boolean) => { dirty.current = value; }, []);
  const clear = useCallback(() => {
    epoch.current++; service.current = null; busy.current = false; dirty.current = false; uncertain.current = null;
    setBootstrap(null); setCatalogId(""); setVersions(null); setVersion(""); setHead(null);
    setSourceId(""); setDatasetId(""); setTab("Definitions"); setKind("entity"); setDefinitionId(""); setLimit(50);
    setDefinition(null); setPage(null); setDetail(null); setHistory(null); setHistoryReference(null); setHistorical(false);
    setEditor(null); setDraftFailure(null); setPending(""); setError(""); setNotice(""); setFence(null); setStale(false);
  }, []);
  const invalidate = useCallback(() => {
    clear(); auth.current?.clear(); setPhase("Session or access changed. All workspace data and inputs were cleared.");
  }, [clear]);
  useEffect(() => {
    let active = true;
    clear(); setReady(false);
    void createAuth(config, () => { if (active) invalidate(); }).then(session => {
      if (!active) { session.dispose(); return; }
      auth.current = session; setReady(true); setPhase("Sign in with your Government account");
    }, () => { if (active) setPhase("Sign-in configuration unavailable."); });
    return () => { active = false; epoch.current++; auth.current?.dispose(); auth.current = null; };
  }, [config, clear, invalidate]);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (dirty.current || uncertain.current || busy.current) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, []);
  function setUnknown(requestId: string) {
    const value = { requestId, message: "Outcome unknown. Mutations are frozen; do not resubmit. Check this exact request's scoped status." };
    uncertain.current = value; setFence(value);
  }
  async function run<T>(label: string, work: (api: ManagedService) => Promise<T>, success: (value: T) => void,
    writeId?: string) {
    const api = service.current;
    if (!api || busy.current || writeId && uncertain.current) return;
    const captured = epoch.current;
    busy.current = true; setPending(label); setError(""); setNotice("");
    try {
      const value = await work(api);
      if (captured !== epoch.current) return;
      success(value);
    } catch (caught) {
      if (captured !== epoch.current) return;
      if (caught instanceof SessionChanged || caught instanceof ManagedFailure && [401, 403].includes(caught.status)) {
        invalidate(); return;
      }
      const failure = caught instanceof ManagedFailure ? caught : new ManagedFailure(
        writeId ? "Write acknowledgment unavailable." : "Managed service response unavailable or invalid.", 0, "client-failure", writeId ? "unknown" : "read");
      if (failure.code === "selection-stale") {
        setStale(true); setPage(null); setDetail(null); setHistory(null);
        if (!editor) { setHead(null); setSourceId(""); setDatasetId(""); setVersions(null); setVersion(""); }
      }
      if (writeId && failure.outcome !== "not-applied") setUnknown(writeId);
      if (writeId) setDraftFailure({ message: failure.message, conflict: failure.status === 409, issues: failure.issues });
      setError(failure.code === "selection-stale"
        ? "Selection is stale. Explicitly reselect the source and dataset; no page was restarted." : failure.message);
    } finally {
      if (captured === epoch.current) { busy.current = false; setPending(""); }
    }
  }
  async function signIn() {
    if (!auth.current || busy.current) return;
    clear(); const captured = epoch.current;
    busy.current = true; setPending("Signing in");
    try {
      await auth.current.signIn();
      if (captured !== epoch.current) return;
      service.current = createService(() => {
        if (!auth.current || captured !== epoch.current) return Promise.reject(new SessionChanged());
        return auth.current.token();
      });
      busy.current = false;
      await run("Loading current capabilities and schema", api => api.bootstrap(), value => {
        setBootstrap(value); setPhase("Authenticated managed ontology"); heading.current?.focus();
      });
    } catch { if (captured === epoch.current) { auth.current?.clear(); setPhase("Sign-in was not completed."); } }
    finally { if (captured === epoch.current) { busy.current = false; setPending(""); } }
  }
  async function signOut() {
    if ((dirty.current || busy.current || uncertain.current) &&
      !window.confirm("Discard local inputs and clear this session? An unknown write is not rolled back by signing out.")) return;
    const logout = auth.current?.prepareSignOut();
    clear(); setPhase("Signed out");
    try { await logout?.(); } catch { setPhase("Workspace cleared. Government sign-out could not be confirmed."); }
  }
  function reloadCapabilities() {
    if (busy.current || dirty.current || uncertain.current || !auth.current) return;
    const session = auth.current;
    clear();
    const captured = epoch.current;
    service.current = createService(() => {
      if (epoch.current !== captured) return Promise.reject(new SessionChanged());
      return session.token();
    });
    void run("Reloading current capabilities; selections cleared", api => api.bootstrap(), value => {
      setBootstrap(value); setPhase("Authenticated managed ontology");
    });
  }
  function clearRecords() { setPage(null); setDetail(null); setHistory(null); setHistoryReference(null); }
  function clearVersion() {
    setHead(null); setSourceId(""); setDatasetId(""); setDefinition(null); setDefinitionId(""); setHistorical(false); clearRecords();
  }
  function chooseCatalog(id: string) {
    setCatalogId(id); setVersion(""); setVersions(null); clearVersion();
    if (id) void run("Loading explicit versions", api => api.versions(id, null), setVersions);
  }
  function chooseVersion(value: string) {
    setVersion(value); clearVersion();
    if (value) void run("Loading exact catalog version", api => api.catalog(catalogId, value), setHead);
  }
  const source = head?.sources.find(item => item.id === sourceId);
  const dataset = source?.datasets.find(item => item.id === datasetId);
  const recordKind: RecordKind = tab === "Evidence" ? "evidence" : kind;
  const selection: RecordSelection | null = head && dataset && source ? {
    catalogId, version, catalogRevision: head.revision, sourceId, datasetId, kind: recordKind,
    definitionId: recordKind === "evidence" ? null : definitionId || null, limit,
  } : null;
  function readPage(cursor: string | null = null) {
    if (!selection || historical) return;
    setPage(null); setDetail(null);
    void run("Loading bounded records", api => api.records(selection, cursor), setPage);
  }
  function inspect(reference: RecordReference) {
    if (!selection) return;
    setDetail(null);
    void run("Loading exact record revision", api => api.record(selection, reference), value => {
      setDetail(value); setHistoryReference(reference);
    });
  }
  function readHistory(cursor: string | null = null) {
    if (!head || historyReference && !datasetId) return;
    setHistory(null);
    void run("Loading bounded history", api => api.history({ catalogId, version, limit, ...(datasetId ? { datasetId } : {}) },
      historyReference, cursor), setHistory);
  }
  function inspectHistory(revision: number) {
    if (!head) return;
    setDetail(null);
    if (historyReference) {
      if (!selection) return;
      const reference = { ...historyReference, revision };
      void run("Loading historical record revision", api => api.record(selection, reference), value => {
        setDetail(value); setHistorical(true);
      });
    } else {
      void run("Loading historical catalog revision", api => api.catalog(catalogId, version, revision), value => {
        setHead(value); setHistorical(true); setDefinition(null);
      });
    }
  }
  function closeEditor() {
    setEditor(null); dirty.current = false; setDraftFailure(null);
    requestAnimationFrame(() => { if (!launcher.current?.disabled) launcher.current?.focus(); });
  }
  async function submit(intent: DraftIntent) {
    await run("Saving immutable catalog intent", async api => {
      const acknowledgment = await api.mutate(intent);
      const fresh = await api.catalog(acknowledgment.catalogId, acknowledgment.version, acknowledgment.revision);
      if (fresh.revision !== acknowledgment.revision ||
        fresh.catalog.catalog_id !== acknowledgment.catalogId || fresh.catalog.catalog_version !== acknowledgment.version) {
        throw new ManagedFailure("Acknowledged revision could not be reloaded exactly.", 0, "reload-mismatch", "unknown");
      }
      return fresh;
    }, value => {
      closeEditor(); setHead(value); setVersion(value.catalog.catalog_version); setSourceId(""); setDatasetId(""); setHistorical(false); clearRecords();
      setNotice(`Authoritatively saved and reloaded revision ${value.revision}. Records were not imported or repopulated.`);
    }, intent.requestId);
  }
  function checkRequest() {
    const captured = uncertain.current;
    if (!captured) return;
    void run("Checking scoped request status", async api => {
      const status = await api.requestStatus(captured.requestId);
      if (status.status !== "committed") return { status, fresh: null };
      const fresh = await api.catalog(status.catalogId, status.version, status.revision);
      if (fresh.revision !== status.revision) throw new ManagedFailure("Committed revision reload mismatch. Fence retained.", 0, "reload-mismatch", "read");
      return { status, fresh };
    }, ({ status, fresh }) => {
      if (status.status === "committed" && fresh) {
        uncertain.current = null; setFence(null); closeEditor(); setHead(fresh);
        setCatalogId(fresh.catalog.catalog_id); setVersion(fresh.catalog.catalog_version);
        setSourceId(""); setDatasetId(""); setHistorical(false); clearRecords(); setNotice("Committed status acknowledged; exact version reloaded.");
      } else if (status.status === "aborted") {
        uncertain.current = null; setFence(null); setNotice("Authoritative abort confirmed. Local inputs retained.");
      } else setNotice(`Request status: ${status.status}. Mutations remain frozen.`);
    });
  }
  const locked = !!pending || editor !== null || !!fence || stale;
  const canEdit = bootstrap?.catalogs.find(item => item.id === catalogId)?.canEdit === true;
  const selectedDefinition = definition?.kind === "entity"
    ? head?.catalog.entity_types.find(item => item.id === definition.id)
    : head?.catalog.relationship_types.find(item => item.id === definition?.id);
  return <main className="managed-workspace">
    <header className="masthead"><div><p className="brand">QUARTERMASTER / ONTOLOGY</p><h1 ref={heading} tabIndex={-1}>Business records and catalog definitions</h1></div></header>
    <section aria-label="Government session"><h2>{phase}</h2>
      {!bootstrap ? <button type="button" disabled={!ready || !!pending} onClick={() => void signIn()}>Sign in</button> :
        <button type="button" onClick={() => void signOut()}>Sign out and clear workspace</button>}
      {bootstrap && <button type="button" className="secondary" disabled={!!pending || editor !== null || !!fence}
        onClick={reloadCapabilities}>Reload capabilities and clear selections</button>}
    </section>
    {pending && <p role="status">{pending}…</p>}{error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {fence && <section className="warning" aria-label="Uncertain mutation"><p role="alert">{fence.message}</p>
      <p>Request UUID: <code>{fence.requestId}</code></p><p>Pending, unknown or not found does not establish rollback.</p>
      <button type="button" disabled={!!pending} onClick={checkRequest}>Check request status</button></section>}
    {bootstrap && <>
      <section className="toolbar" aria-label="Explicit catalog context">
        <label>Catalog<select aria-label="Catalog" value={catalogId} disabled={locked} onChange={event => chooseCatalog(event.target.value)}>
          <option value="">Choose a catalog</option>{bootstrap.catalogs.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id})</option>)}
        </select></label>
        <label>Version<select aria-label="Version" value={version} disabled={locked || !versions} onChange={event => chooseVersion(event.target.value)}>
          <option value="">Choose an exact version</option>{versions?.items.map(item => <option key={item.version}>{item.version}</option>)}
        </select></label>
        <label>Source UID<select aria-label="Source UID" value={sourceId} disabled={locked || historical || !head} onChange={event => {
          setSourceId(event.target.value); setDatasetId(""); setDefinitionId(""); clearRecords();
        }}><option value="">Choose a source</option>{head?.sources.map(item => <option key={item.id}>{item.id}</option>)}</select></label>
        <label>Dataset<select aria-label="Dataset" value={datasetId} disabled={locked || historical || !source} onChange={event => { setDatasetId(event.target.value); clearRecords(); }}>
          <option value="">Choose an exact dataset</option>{source?.datasets.map(item => <option key={item.id}>{item.id}</option>)}
        </select></label>
      </section>
      {versions && <PageControls count={versions.items.length} nextCursor={versions.nextCursor} pending={locked}
        onFirst={() => { setVersion(""); clearVersion(); setVersions(null); void run("Loading first version page", api => api.versions(catalogId, null), setVersions); }}
        onNext={() => { const cursor = versions.nextCursor; setVersion(""); clearVersion(); setVersions(null);
          void run("Loading next version page", api => api.versions(catalogId, cursor), setVersions); }} />}
      {head && <section aria-label="Catalog revision"><h2>{head.catalog.name}</h2>
        <p>{catalogId} / {version} / revision {head.revision} · {historical ? "Historical inspection only" : head.state}</p>
        {historical && <button type="button" disabled={locked} onClick={() => chooseVersion(version)}>Return to current explicitly</button>}
        <CoveragePanel coverage={head.coverage} />
        <details><summary>Full returned catalog context</summary><MetadataView value={head.provenance} /></details>
        {!dataset && <p>Choose an admitted source and exact dataset for record inspection and record history. Catalog history is available separately. No source or dataset is selected automatically.</p>}
      </section>}
      {head && dataset && <ContextPanel context={{ catalogId, version, revision: head.revision, sourceId, datasetId,
        snapshot: dataset.snapshot, datasetContext: dataset.context, coverage: dataset.coverage }} />}
      <nav className="actions" aria-label="Ontology sections">{tabs.map(item =>
        <button type="button" key={item} aria-current={tab === item ? "page" : undefined} disabled={locked}
          onClick={() => { setTab(item); setDefinitionId(""); clearRecords(); }}>{item}</button>)}</nav>
      {head && tab === "Definitions" && <>
        <div className="actions"><button type="button" disabled={locked || historical || !canEdit || head.state !== "draft"}
          onClick={event => { launcher.current = event.currentTarget; setDraftFailure(null); setEditor("edit"); }}>Edit draft</button>
          <button type="button" disabled={locked || historical || !canEdit}
            onClick={event => { launcher.current = event.currentTarget; setDraftFailure(null); setEditor("copy"); }}>Copy exact revision to unused version</button></div>
        <div className="workspace"><nav className="type-list" aria-label="Registered definitions">
          {head.catalog.entity_types.map(item => <button type="button" key={`entity:${item.id}`} onClick={() => setDefinition({ kind: "entity", id: item.id })}>{item.name}</button>)}
          {head.catalog.relationship_types.map(item => <button type="button" key={`relationship:${item.id}`} onClick={() => setDefinition({ kind: "relationship", id: item.id })}>{item.name}</button>)}
        </nav><Diagram catalog={head.catalog} select={setDefinition} /><CatalogDetails definition={selectedDefinition} /></div>
      </>}
      {editor && head && <DraftEditor key={`${catalogId}:${version}:${head.revision}:${editor}`} mode={editor} baseline={head} schema={bootstrap.schema}
        pending={!!pending} fenced={!!fence} failure={draftFailure} onSubmit={submit} onDirty={onDirty} onClose={closeEditor}
        onDiscard={() => { closeEditor(); chooseVersion(version); }} />}
      {(tab === "Records" || tab === "Evidence") && <>
        <section className="toolbar" aria-label="Registered record filters">
          {tab === "Records" && <label>Kind<select aria-label="Kind" value={kind} disabled={locked} onChange={event => {
            setKind(event.target.value === "relationship" ? "relationship" : "entity"); setDefinitionId(""); clearRecords();
          }}><option value="entity">Entity</option><option value="relationship">Relationship</option></select></label>}
          {tab === "Records" && <label>Registered definition<select aria-label="Registered definition" value={definitionId} disabled={locked || !head} onChange={event => { setDefinitionId(event.target.value); clearRecords(); }}>
            <option value="">All registered definitions of this kind</option>{(kind === "entity" ? head?.catalog.entity_types : head?.catalog.relationship_types)
              ?.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id}; source {item.binding.source_id})</option>)}
          </select></label>}
          <label>Page size<select aria-label="Page size" value={limit} disabled={locked} onChange={event => { setLimit(event.target.value === "100" ? 100 : 50); clearRecords(); }}>
            <option value="50">50</option><option value="100">100</option></select></label>
          <button type="button" disabled={locked || historical || !selection} onClick={() => readPage()}>Read bounded page</button>
        </section>
        <RecordCollection page={page} pending={!!pending} error="" onInspect={inspect} onFirst={() => readPage()} onNext={() => readPage(page?.nextCursor ?? null)} />
      </>}
      {tab === "History" && <>
        <label>History scope<select aria-label="History scope" disabled={locked} value={historyReference ? "record" : "catalog"} onChange={event => {
          setHistoryReference(event.target.value === "record" ? detail : null); setHistory(null);
        }}><option value="catalog">Selected catalog version</option>{detail && <option value="record">Inspected record</option>}</select></label>
        <button type="button" disabled={locked || !head || !!historyReference && !datasetId} onClick={() => readHistory()}>Read history</button>
        <HistoryCollection page={history} pending={!!pending} error="" historical={historical} onInspect={inspectHistory}
          onFirst={() => readHistory()} onNext={() => readHistory(history?.nextCursor ?? null)}
          onReturnCurrent={() => { clearRecords(); chooseVersion(version); }} />
      </>}
      {detail && <><RecordInspector record={detail} onInspect={inspect} />
        <button type="button" disabled={locked} onClick={() => { setTab("History"); setHistoryReference(detail); setHistory(null); }}>Inspect this record's history</button></>}
    </>}
  </main>;
}
