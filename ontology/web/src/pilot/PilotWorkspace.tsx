import { useCallback, useEffect, useRef, useState } from "react";
import { Diagram } from "../Diagram";
import type { Selection } from "../Diagram";
import { CatalogDetails } from "../CatalogDetails";
import { Choice } from "../FormFields";
import { createAuth, SessionChanged } from "./auth";
import type { PilotAuth } from "./auth";
import { loadWebConfig, PilotClient, PilotError, safeFailure } from "./api";
import type { Assignment, Capabilities, CatalogName, HistoryEvent, Page, SchemaContext, Summary, VersionRecord } from "./api";
import { PilotAuthoring } from "./PilotAuthoring";
import { PilotAssignments } from "./PilotAssignments";
import { Failure, HistoryPanel, PinDetails } from "./ui";
import type { Resource, Run, Task } from "./ui";

type Bootstrap = { capabilities: Capabilities; schema: SchemaContext; catalogs: CatalogName[]; useCases: string[] };
type Phase = "config-loading" | "signed-out" | "signing-in" | "initializing" | "ready" | "expired" | "denied" | "unavailable";
type Reconciled = { label: string; head: VersionRecord | Assignment; history: Page<HistoryEvent> }[];
const workflow = [
  { action: "validate", label: "Validate", role: "editor", state: "draft", explanation: "Editor; draft; clean current record. Schema/document validation only." },
  { action: "review", label: "Review", role: "reviewer", state: "validated", explanation: "Reviewer; validated; clean current record. Server also checks that you have never edited this version." },
  { action: "publish", label: "Publish", role: "publisher", state: "reviewed", explanation: "Publisher; reviewed; clean current record. Server also checks that you have never edited this version." },
  { action: "retire", label: "Retire", role: "publisher", state: "published", explanation: "Publisher; published; clean current record. Retains release bytes, assignments and history." },
] as const;

export default function PilotWorkspace() {
  const [phase, setPhase] = useState<Phase>("config-loading");
  const [configReady, setConfigReady] = useState(false);
  const [data, setData] = useState<Bootstrap | null>(null);
  const [pending, setPending] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState<PilotError | null>(null);
  const [recovery, setRecovery] = useState<{ resource: Resource; error: PilotError } | null>(null);
  const [reconciled, setReconciled] = useState<Reconciled | null>(null);
  const [recoveryError, setRecoveryError] = useState<PilotError | null>(null);
  const [catalogId, setCatalogId] = useState("");
  const [version, setVersion] = useState("");
  const [versions, setVersions] = useState<Page<Summary, string> | null>(null);
  const [head, setHead] = useState<VersionRecord | null>(null);
  const [history, setHistory] = useState<Page<HistoryEvent> | null>(null);
  const [historyError, setHistoryError] = useState<PilotError | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historical, setHistorical] = useState<VersionRecord | null>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [editor, setEditor] = useState<"edit" | "copy" | "ontology" | null>(null);
  const [assignmentsOpen, setAssignmentsOpen] = useState(false);
  const [panelKey, setPanelKey] = useState(0);
  const auth = useRef<PilotAuth | null>(null);
  const client = useRef<PilotClient | null>(null);
  const generation = useRef(0);
  const busy = useRef(false);
  const writing = useRef(false);
  const dirty = useRef(false);
  const recoveryRef = useRef(false);
  const mounted = useRef(true);
  const sessionHeading = useRef<HTMLHeadingElement>(null);
  const workspaceHeading = useRef<HTMLHeadingElement>(null);
  const assignmentLauncher = useRef<HTMLButtonElement>(null);
  const authoringLauncher = useRef<HTMLButtonElement | null>(null);
  const restoreAuthoringFocus = useRef(false);
  const onDirty = useCallback((value: boolean) => { dirty.current = value; }, []);

  const clearWorkspace = useCallback(() => {
    generation.current++;
    restoreAuthoringFocus.current = false;
    client.current = null; busy.current = false; writing.current = false; dirty.current = false; recoveryRef.current = false;
    setData(null); setPending(""); setNotice(""); setError(null); setRecovery(null); setReconciled(null); setRecoveryError(null);
    setCatalogId(""); setVersion(""); setVersions(null); setHead(null); setHistory(null); setHistoryError(null);
    setHistoryLoading(false); setHistorical(null); setSelection(null); setEditor(null); setAssignmentsOpen(false);
    setPanelKey(value => value + 1);
  }, []);
  const invalidate = useCallback((next: "expired" | "denied" = "expired") => {
    clearWorkspace(); auth.current?.clear(); setPhase(next);
    setNotice("Session or access changed. Workspace data and unsaved changes were cleared.");
  }, [clearWorkspace]);

  // The ref lock is synchronous, not merely a disabled-button render. A stale
  // completion can never release another generation's lock or invoke callbacks.
  const run: Run = useCallback(async <T,>(task: Task<T>) => {
    const activeClient = client.current;
    if (!activeClient || busy.current || task.write && recoveryRef.current) return;
    const captured = generation.current;
    busy.current = true; writing.current = !!task.write;
    setPending(task.label); setError(null);
    if (task.write) setNotice("");
    try {
      const value = await task.work(activeClient);
      if (!mounted.current || generation.current !== captured) return;
      busy.current = false; writing.current = false; setPending("");
      task.success(value);
    } catch (caught) {
      if (!mounted.current || generation.current !== captured) return;
      busy.current = false; writing.current = false; setPending("");
      if (caught instanceof SessionChanged) { invalidate(); return; }
      const failure = safeFailure(caught);
      if (failure.status === 401 || failure.status === 403) { invalidate(failure.status === 403 ? "denied" : "expired"); return; }
      if (task.write && failure.outcome === "unknown") {
        recoveryRef.current = true;
        setRecovery({ resource: task.write, error: failure }); setReconciled(null); setRecoveryError(null);
      }
      if (task.failure) task.failure(failure);
      else if (failure.outcome !== "unknown") setError(failure);
    }
  }, [invalidate]);

  const configure = useCallback(async () => {
    clearWorkspace(); auth.current?.dispose(); auth.current = null;
    const captured = generation.current;
    setConfigReady(false); setPhase("config-loading");
    try {
      const config = await loadWebConfig();
      if (!mounted.current || captured !== generation.current) return;
      const session = await createAuth(config, () => { if (mounted.current) invalidate(); });
      if (!mounted.current || captured !== generation.current) { session.dispose(); return; }
      auth.current = session; setConfigReady(true); setPhase("signed-out");
    } catch {
      if (mounted.current && captured === generation.current) {
        setPhase("unavailable"); setError(new PilotError(0, "sign-in-configuration-unavailable", "not-applicable"));
      }
    }
  }, [clearWorkspace, invalidate]);
  useEffect(() => {
    mounted.current = true;
    void configure();
    return () => { mounted.current = false; generation.current++; auth.current?.dispose(); auth.current = null; };
  }, [configure]);
  useEffect(() => {
    if (phase !== "ready") sessionHeading.current?.focus();
  }, [phase]);
  useEffect(() => {
    // The launcher is still disabled in the form's close handler. Restore focus
    // only after unmount and any follow-up reads have committed the unlocked UI.
    if (!restoreAuthoringFocus.current || editor !== null || pending || phase !== "ready" || recovery || assignmentsOpen) return;
    restoreAuthoringFocus.current = false;
    const launcher = authoringLauncher.current;
    if (launcher?.isConnected && !launcher.disabled) launcher.focus();
    else workspaceHeading.current?.focus();
  }, [editor, pending, phase, recovery, assignmentsOpen]);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (dirty.current || writing.current || recoveryRef.current) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, []);

  function initialize() {
    const session = auth.current;
    if (!session) return;
    clearWorkspace(); client.current = new PilotClient(() => session.token()); setPhase("initializing");
    void run({ label: "Loading admitted capabilities, schema, catalogs and use cases…", work: async api => {
      const capabilities = await api.capabilities();
      const schema = await api.schema();
      const catalogs = await api.catalogs();
      const useCases = await api.useCases();
      if (catalogs.some(item => !capabilities.catalogs.some(scope => scope.catalog_id === item.catalog_id)) ||
        useCases.length !== capabilities.use_case_ids.length || useCases.some(id => !capabilities.use_case_ids.includes(id))) {
        throw new PilotError(0, "client-protocol-failure", "not-applicable");
      }
      return { capabilities, schema, catalogs, useCases };
    }, success: value => { setData(value); setPhase("ready"); setNotice("Workspace ready. Choose a catalog and version."); },
    failure: failure => { setError(failure); setPhase("unavailable"); } });
  }
  async function signIn() {
    if (!auth.current || busy.current) return;
    clearWorkspace(); setPhase("signing-in");
    busy.current = true;
    const captured = generation.current;
    try {
      await auth.current.signIn();
      if (mounted.current && captured === generation.current) initialize();
    } catch {
      if (mounted.current && captured === generation.current) {
        busy.current = false; auth.current?.clear(); setPhase("signed-out"); setNotice("Sign-in was not completed.");
      }
    }
  }
  async function signOut() {
    const message = writing.current || recoveryRef.current
      ? "A change may have committed and its outcome may be unknown. Reconcile current records and history before making another change. Clear this workspace and sign out?"
      : dirty.current ? "Discard unsaved changes and sign out?" : "";
    if (message && !window.confirm(message)) return;
    const session = auth.current;
    const logout = session?.prepareSignOut();
    clearWorkspace(); setPhase("signed-out");
    const captured = generation.current;
    try { await logout?.(); }
    catch {
      if (mounted.current && captured === generation.current) setNotice("Sign-out could not complete. This workspace has been cleared.");
    }
  }
  function clearCatalogView() {
    setHead(null); setHistory(null); setHistoryError(null); setHistoryLoading(false); setHistorical(null); setSelection(null); setError(null); setNotice("");
  }
  function loadVersions(id: string, after?: string) {
    clearCatalogView(); setVersion(""); setVersions(null);
    if (!id) return;
    void run({ label: "Loading catalog versions…", work: api => api.versions(id, after), success: setVersions });
  }
  function loadHistory(id: string, v: string, after?: number) {
    setHistory(null); setHistoryError(null); setHistoryLoading(true);
    void run({ label: "Loading catalog history…", work: api => api.history({ catalogId: id, version: v }, after),
      success: value => { setHistory(value); setHistoryLoading(false); },
      failure: failure => { setHistoryError(failure); setHistoryLoading(false); } });
  }
  function loadHead(id: string, v: string) {
    clearCatalogView();
    if (!id || !v) return;
    void run({ label: "Loading exact catalog version…", work: api => api.head(id, v),
      success: value => { setHead(value); loadHistory(id, v); } });
  }
  function chooseVersion(v: string) { setVersion(v); loadHead(catalogId, v); }
  function inspect(revision: number) {
    setHistorical(null); setSelection(null);
    void run({ label: "Loading exact historical revision…", work: api => api.head(catalogId, version, revision),
      success: value => { setHistorical(value); setNotice(`Historical revision ${value.revision}, inspection only.`); workspaceHeading.current?.focus(); } });
  }
  function returnToCurrent() {
    if (!historical || busy.current || recoveryRef.current || editor || assignmentsOpen) return;
    // Historical inspection identifies the exact resource, never the current
    // mutation revision. Only a fresh head response may restore its baseline.
    loadHead(historical.catalog_id, historical.catalog_version);
    workspaceHeading.current?.focus();
  }
  function saved(value: VersionRecord) {
    restoreAuthoringFocus.current = true;
    setEditor(null); dirty.current = false; setHistorical(null); setSelection(null); setHead(value);
    setCatalogId(value.catalog_id); setVersion(value.catalog_version);
    setNotice(`Draft saved at revision ${value.revision}. Validation and review cleared.`);
    void run({ label: "Refreshing catalog lists…", work: async api => ({
      catalogs: await api.catalogs(), versions: await api.versions(value.catalog_id),
    }), success: lists => {
      setData(current => current ? { ...current, catalogs: lists.catalogs } : null); setVersions(lists.versions);
      loadHistory(value.catalog_id, value.catalog_version);
    } });
  }
  function act(action: "validate" | "review" | "publish" | "retire") {
    if (!head || busy.current || recoveryRef.current || editor || historical || assignmentsOpen) return;
    const effect = action === "publish" ? "Creates an immutable release." : "Blocks new active resolution; retains release bytes, assignments and history. Does not unassign.";
    if ((action === "publish" || action === "retire") &&
      !window.confirm(`${action === "publish" ? "Publish" : "Retire"} ${head.catalog_id} / ${head.catalog_version} at revision ${head.revision}? ${effect}`)) return;
    void run({ label: `${action} in progress…`, write: { catalogId: head.catalog_id, version: head.catalog_version },
      work: api => api.transition(head, action),
      success: value => {
        setHead(value); setHistorical(null); setNotice(`${action} succeeded at revision ${value.revision}.`);
        setVersions(current => current ? { ...current, items: current.items.map(item => item.catalog_version === value.catalog_version ? value : item) } : null);
        loadHistory(value.catalog_id, value.catalog_version);
      }, failure: failure => {
        setError(failure);
        if (failure.status === 409) { setHead(null); setHistory(null); setHistorical(null); setSelection(null); }
      } });
  }
  function reconcile() {
    if (!recovery || busy.current) return;
    setReconciled(null); setRecoveryError(null);
    const resource = recovery.resource;
    void run({ label: "Reading captured current records and histories for human reconciliation…", work: async api => {
      const results: Reconciled = [];
      if ("useCaseId" in resource) {
        results.push({ label: resource.useCaseId, head: await api.assignment(resource.useCaseId), history: await api.history(resource) });
      } else {
        results.push({ label: `${resource.catalogId} / ${resource.version}`,
          head: await api.head(resource.catalogId, resource.version), history: await api.history(resource) });
        if (resource.source) results.push({ label: `Source ${resource.source.catalogId} / ${resource.source.version}`,
          head: await api.head(resource.source.catalogId, resource.source.version), history: await api.history(resource.source) });
      }
      return results;
    }, success: setReconciled, failure: setRecoveryError });
  }
  function finishReconciliation() {
    if (!reconciled || !recovery || busy.current ||
      !window.confirm("I have reconciled the current records and history. Discard local input and continue from these reads? This does not prove whether the previous request committed.")) return;
    const resource = recovery.resource;
    recoveryRef.current = false; dirty.current = false;
    setRecovery(null); setReconciled(null); setRecoveryError(null); setEditor(null); setHistorical(null); setSelection(null); setError(null);
    setPanelKey(value => value + 1); setAssignmentsOpen(false);
    const first = reconciled[0];
    if ("catalogId" in resource && "catalog" in first.head) {
      setCatalogId(resource.catalogId); setVersion(resource.version); setHead(first.head); setHistory(first.history);
      setHistoryError(null); setHistoryLoading(false); setVersions(null);
    } else { setCatalogId(""); setVersion(""); setHead(null); setHistory(null); setVersions(null); }
    setNotice("Local input discarded after human reconciliation. Only newly read heads are actionable.");
    workspaceHeading.current?.focus();
  }
  function recoveryHistory(index: number, after?: number) {
    if (!recovery || !reconciled || busy.current) return;
    const resource = recovery.resource;
    const selectedResource: Resource = index === 1 && "catalogId" in resource && resource.source ? resource.source : resource;
    setRecoveryError(null);
    void run({ label: "Reading reconciliation history page…", work: api => api.history(selectedResource, after),
      success: value => setReconciled(current => current?.map((item, i) => i === index ? { ...item, history: value } : item) ?? null),
      failure: setRecoveryError });
  }
  const locks = { pending, blocked: recovery !== null };
  const outerLocked = !!pending || !!recovery || !!editor || assignmentsOpen;
  const roles = data?.capabilities.catalogs.find(item => item.catalog_id === catalogId)?.roles ?? [];
  const destinations = data?.capabilities.catalogs.filter(item => item.catalog_id !== catalogId && item.roles.includes("editor") &&
    !data.catalogs.some(existing => existing.catalog_id === item.catalog_id)).map(item => item.catalog_id) ?? [];
  const shown = historical ?? head;
  const catalog = shown?.catalog;
  const definition = catalog && (selection?.kind === "relationship"
    ? catalog.relationship_types.find(item => item.id === selection.id)
    : catalog.entity_types.find(item => item.id === selection?.id));

  return <main className="pilot-workspace">
    <header className="masthead"><div><p className="brand">QUARTERMASTER / SEMANTIC WORKSPACE</p><h1>Ontology catalog</h1></div>
      <span className="local-badge">Synthetic cloud pilot</span></header>
    <div className="warning"><strong>Synthetic cloud pilot — not qualified governed authority.</strong>
      <p>Synthetic catalog definitions and workflow only. No business-record queries, planning or agent execution.</p></div>
    <section className="pilot-panel" aria-label="Government Entra session" aria-busy={phase === "config-loading" || phase === "signing-in" || phase === "initializing"}>
      <h2 tabIndex={-1} ref={sessionHeading}>Government Entra session</h2>
      <p>{phase === "ready" ? "Ready" : phase === "config-loading" ? "Loading sign-in configuration…" :
        phase === "signing-in" ? "Signing in…" : phase === "initializing" ? "Initializing admitted workspace…" :
        phase === "expired" ? "Sign-in expired. Workspace cleared. Sign in again." :
        phase === "denied" ? "Access denied. This workspace was cleared. Contact the operator if access is expected." :
        phase === "unavailable" ? configReady ? "Unable to initialize the cloud pilot." :
          "Cloud pilot is unavailable: sign-in configuration could not be loaded. Contact the operator." : "Signed out"}</p>
      <div className="actions">
        {configReady && !["ready", "signing-in", "initializing"].includes(phase) &&
          <button onClick={() => void signIn()}>Sign in with Government Entra</button>}
        {configReady && <button className="secondary" onClick={() => void signOut()}>Sign out</button>}
        {!configReady && phase !== "config-loading" && <button className="secondary" onClick={() => void configure()}>Reload configuration</button>}
        {configReady && phase === "unavailable" && <button className="secondary" disabled={!!pending} onClick={initialize}>Reload workspace</button>}
      </div>
    </section>
    <div className="pilot-status" role="status" aria-live="polite">{pending || notice}</div>
    <Failure error={error} />
    {phase === "ready" && data && <>
      <h2 tabIndex={-1} ref={workspaceHeading}>Admitted catalog workspace</h2>
      {recovery && <section className="pilot-panel warning" aria-label="Uncertain change reconciliation">
        <div role="alert"><h2>Outcome unknown — all mutations locked</h2><p>{recovery.error.message}</p>
          {recovery.error.requestId && <p>Request ID: <code>{recovery.error.requestId}</code></p>}
          <p>Unconfirmed local input is retained only in this admitted session. A missing request ID/event is not rollback proof.
            Reconcile before making any new change, including after reload or sign-in.</p></div>
        <button className="secondary" disabled={!!pending} onClick={reconcile}>Read current record and history</button>
        <Failure error={recoveryError} />
        {reconciled?.map((result, index) => <section key={result.label}><h3>{result.label} — current read</h3>
          <p>Returned revision {result.head.revision}. {"state" in result.head ? `State ${result.head.state}.` : `Target state ${result.head.target_state ?? "unassigned"}.`}</p>
          {"target" in result.head && result.head.target && <PinDetails pin={result.head.target} />}
          {"catalog" in result.head && <details><summary>Inspect freshly read catalog definitions — read only</summary>
            <h4>{result.head.catalog.name}</h4><p>{result.head.catalog.description}</p>
            <p>Change summary: {result.head.catalog.governance.change_summary}</p>
            <p>Document SHA-256: <code>{result.head.document_sha256}</code></p>
            {[...result.head.catalog.entity_types, ...result.head.catalog.relationship_types].map(item =>
              <details key={item.id}><summary>{item.name} ({item.id})</summary><CatalogDetails definition={item} level={4} /></details>)}
            <h4>Sources — inert metadata</h4>{result.head.catalog.sources.map(source => <p key={source.id}>
              {source.id}: {source.description} / {source.connection_ref} / {source.snapshot.column}: {source.snapshot.value}
              / {source.dataset_version} / {source.calculation_version}</p>)}
          </details>}
          <HistoryPanel title={`Reconciliation history ${index + 1}`} page={result.history} loading={false} error={null} disabled={true}
            onFirst={() => undefined} onNext={() => undefined} onInspect={"catalog" in result.head ? () => undefined : undefined} />
          <div className="actions"><button className="secondary" disabled={!!pending} onClick={() => recoveryHistory(index)}>First reconciliation history page</button>
            <button className="secondary" disabled={!!pending || result.history.next_after === null}
              onClick={() => { if (result.history.next_after !== null) recoveryHistory(index, result.history.next_after); }}>Next reconciliation history page</button></div>
        </section>)}
        {reconciled && <button className="secondary" disabled={!!pending} onClick={finishReconciliation}>Discard local input and continue from these reads</button>}
        <p>If unresolved, stop and contact the operator with the safe request ID. Failed or absent reads do not unlock writes.</p>
      </section>}
      <section className="toolbar" aria-label="Workspace selection" aria-busy={!!pending}>
        <Choice label="Catalog" value={catalogId} options={data.catalogs.map(item => ({ value: item.catalog_id, label: `${item.name} (${item.catalog_id})` }))}
          placeholder="Choose a catalog" disabled={outerLocked} change={value => { setCatalogId(value); loadVersions(value); }} />
        <Choice label="Version" value={version} options={versions?.items.map(item => ({ value: item.catalog_version, label: `${item.catalog_version} · ${item.state}` })) ?? []}
          placeholder="Choose a version" disabled={outerLocked || !catalogId} change={chooseVersion} />
        <button className="secondary refresh" disabled={outerLocked || !catalogId} onClick={() => version ? loadHead(catalogId, version) : loadVersions(catalogId)}>Refresh</button>
      </section>
      <div className="actions"><button className="secondary" disabled={outerLocked || !catalogId} onClick={() => loadVersions(catalogId)}>First versions page</button>
        <button className="secondary" disabled={outerLocked || versions?.next_after == null}
          onClick={() => { if (versions?.next_after != null) loadVersions(catalogId, versions.next_after); }}>Next versions page</button>
        <button className="secondary" ref={assignmentLauncher} disabled={outerLocked} onClick={() => {
          setAssignmentsOpen(true); setHistorical(null); setSelection(null); setError(null); setNotice("");
        }}>Use-case assignments</button></div>
      <p className="hint">Binary version order is not semver recency. Pages are not a snapshot. Refresh to read from the beginning.</p>
      {assignmentsOpen && <PilotAssignments key={panelKey} ids={data.useCases} catalogs={data.catalogs} capabilities={data.capabilities}
        run={run} locks={locks} onDirty={onDirty} announce={setNotice} onClose={() => {
          setAssignmentsOpen(false); assignmentLauncher.current?.focus();
        }} />}
      {!data.catalogs.length && <p>No existing catalogs available. An admitted source is required to copy; contact the operator if none exists.</p>}
      {!catalogId && <p>Choose a catalog.</p>}
      {catalogId && !version && <p>{versions && !versions.items.length ? "No existing versions on this page. An admitted source is required to copy." : "Choose a version."}</p>}
      {catalogId && version && !head && !pending && <button className="secondary" disabled={outerLocked} onClick={() => loadHead(catalogId, version)}>Reload current version</button>}
      {head && <>
        <section className="summary"><div><span className="eyebrow">VERSION {head.catalog_version} / REVISION {head.revision}</span>
          <h2>{head.catalog.name}</h2><p>{head.catalog.description}</p></div><div className="summary-stats">
          <span className={`state state-${head.state}`}>{head.state}</span>
          <p>{head.catalog.entity_types.length} entity types · {head.catalog.relationship_types.length} relationships · {head.catalog.sources.length} sources</p></div>
        </section>
        <div className="authoring-actions"><div className="actions">
          <button className="secondary" disabled={outerLocked || !!historical || !destinations.length} onClick={event => {
            authoringLauncher.current = event.currentTarget; setEditor("ontology"); setError(null);
          }}>New ontology</button>
          <button disabled={outerLocked || !!historical || !roles.includes("editor")} onClick={event => {
            authoringLauncher.current = event.currentTarget; setEditor("copy"); setError(null);
          }}>New draft version</button>
          <button className="secondary" disabled={outerLocked || !!historical || !roles.includes("editor") || ["published", "retired"].includes(head.state)} onClick={event => {
            authoringLauncher.current = event.currentTarget; setEditor("edit"); setError(null);
          }}>Edit draft</button></div>
          <p className="hint">Editor on the destination is required. New ontology needs a different, configured unused destination ID;
            absence in the list is not an atomic nonexistence guarantee. Published/retired originals must be copied.
            {historical && " Historical inspection cannot provide a mutation baseline or a copy source."}</p>
        </div>
        {editor && <PilotAuthoring key={`${panelKey}:${editor}:${head.catalog_id}:${head.catalog_version}:${head.revision}`}
          mode={editor} baseline={head} schema={data.schema} destinations={destinations} run={run} locks={locks} onDirty={onDirty}
          onSaved={saved} onClose={() => { restoreAuthoringFocus.current = true; setEditor(null); }}
          onDiscard={() => { setEditor(null); loadHead(catalogId, version); workspaceHeading.current?.focus(); }} />}
        {historical && <div className="warning"><h2>Historical revision {historical.revision} — inspection only</h2>
          <p>State {historical.state}; not an active release or mutation baseline.</p>
          <button className="secondary" disabled={outerLocked} onClick={returnToCurrent}>Return to current</button></div>}
        {catalog && <><div className="workspace">
          <nav className="type-list" aria-label="Definitions"><h2>Entity types</h2>
            {catalog.entity_types.map(item => <button key={item.id} className={selection?.kind === "entity" && selection.id === item.id ? "selected" : ""}
              onClick={() => setSelection({ kind: "entity", id: item.id })}>{item.name}</button>)}
            <h2>Relationships</h2>{!catalog.relationship_types.length && <p>None declared</p>}
            {catalog.relationship_types.map(item => <button key={item.id} className={selection?.kind === "relationship" && selection.id === item.id ? "selected" : ""}
              onClick={() => setSelection({ kind: "relationship", id: item.id })}>{item.name}</button>)}
          </nav>
          <Diagram key={`${panelKey}:${catalogId}:${version}:${shown?.revision}`} catalog={catalog} select={setSelection} />
          <CatalogDetails definition={definition} />
        </div>
        <div className="pilot-lower">
          <section className="pilot-panel" aria-label="Release workflow"><h2>Release workflow</h2>
            <p>Current revision {head.revision}; state {head.state}. Per-catalog roles: {roles.join(", ") || "none"}.</p>
            <p className="hint">Schema {catalog.schema_version}; synthetic catalog.
              Owner: {catalog.governance.owner_ref}; metadata policy: {catalog.governance.metadata_policy_ref}.</p>
            <p className="hint">Change summary: {catalog.governance.change_summary}</p>
            {workflow.map(item => <div className="pilot-workflow-action" key={item.action}>
              <button className="secondary" aria-describedby={`pilot-${item.action}-reason`}
                disabled={outerLocked || !!historical || !roles.includes(item.role) || head.state !== item.state} onClick={() => act(item.action)}>{item.label}</button>
              <p className="hint" id={`pilot-${item.action}-reason`}>{item.explanation}
                {(item.action === "review" || item.action === "publish") && " When enabled: available for server checking, not confirmed eligible."}</p>
            </div>)}
            <p className="hint">Reviewer and publisher may be the same non-editor human. Person separation is not independent administrative authority.</p>
            <p>Document SHA-256: <code>{shown?.document_sha256}</code></p>
            {shown?.validation && <><h3>Validation</h3><p>Document: <code>{shown.validation.document_sha256}</code></p>
              <p>Schema: <code>{shown.validation.schema_sha256}</code></p></>}
            {shown?.review && <><h3>Review</h3><p>{shown.review.reviewer_ref} / <time dateTime={shown.review.reviewed_at}>{shown.review.reviewed_at}</time> (UTC)</p>
              <p>Document: <code>{shown.review.document_sha256}</code></p></>}
            {shown?.release && <><h3>Release identity — inspection only</h3><PinDetails pin={shown.release} /></>}
          </section>
          <HistoryPanel title="Catalog history" page={history} loading={historyLoading} error={historyError} disabled={outerLocked}
            onFirst={() => loadHistory(catalogId, version)} onNext={after => loadHistory(catalogId, version, after)} onInspect={inspect} />
        </div>
        <section className="pilot-panel" aria-label="Source references"><h2>Source references — inert metadata</h2>
          {catalog.sources.map(source => <article key={source.id}><h3>{source.id}</h3><p>{source.description}</p>
            <dl><dt>Connection reference</dt><dd>{source.connection_ref}</dd><dt>Snapshot</dt><dd>{source.snapshot.column}: {source.snapshot.value}</dd>
              <dt>Dataset / calculation</dt><dd>{source.dataset_version} / {source.calculation_version}</dd></dl></article>)}
        </section></>}
      </>}
    </>}
  </main>;
}
