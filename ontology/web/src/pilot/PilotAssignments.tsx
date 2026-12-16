import { useEffect, useRef, useState } from "react";
import { Choice } from "../FormFields";
import type { Assignment, Capabilities, CatalogName, HistoryEvent, Page, Pin, PilotError, Resolution, Summary } from "./api";
import { Failure, HistoryPanel, PinDetails } from "./ui";
import type { Locks, Run } from "./ui";

export function PilotAssignments({ ids, catalogs, capabilities, locks, run, onDirty, onClose, announce }: {
  ids: string[]; catalogs: CatalogName[]; capabilities: Capabilities; locks: Locks; run: Run;
  onDirty: (dirty: boolean) => void; onClose: () => void; announce: (message: string) => void;
}) {
  const [useCaseId, setUseCaseId] = useState("");
  const [current, setCurrent] = useState<Assignment | null>(null);
  const [history, setHistory] = useState<Page<HistoryEvent> | null>(null);
  const [historyError, setHistoryError] = useState<PilotError | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [error, setError] = useState<PilotError | null>(null);
  const [editing, setEditing] = useState<Assignment | null>(null);
  const [catalogId, setCatalogId] = useState("");
  const [version, setVersion] = useState("");
  const [versions, setVersions] = useState<Page<Summary, string> | null>(null);
  const [proposed, setProposed] = useState<Pin | null>(null);
  const [conflict, setConflict] = useState(false);
  const [active, setActive] = useState<Resolution | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const formHeading = useRef<HTMLHeadingElement>(null);
  const editLauncher = useRef<HTMLButtonElement>(null);
  const locked = !!locks.pending || locks.blocked;
  const dirty = editing !== null && (catalogId !== "" || version !== "");
  const publisher = (id: string) => capabilities.catalogs.find(item => item.catalog_id === id)?.roles.includes("publisher") ?? false;
  const currentPermission = !!current && (!current.target || publisher(current.target.catalog_id));
  const candidates = catalogs.filter(item => publisher(item.catalog_id));
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => { onDirty(dirty); return () => onDirty(false); }, [dirty, onDirty]);
  function loadHistory(id: string, after?: number) {
    setHistory(null); setHistoryError(null); setHistoryLoading(true); setActive(null);
    void run({ label: "Loading assignment history…", work: client => client.history({ useCaseId: id }, after),
      success: value => { setHistory(value); setHistoryLoading(false); },
      failure: failure => { setHistoryError(failure); setHistoryLoading(false); } });
  }
  function load(id: string) {
    setCurrent(null); setHistory(null); setHistoryError(null); setError(null); setActive(null);
    setEditing(null); setCatalogId(""); setVersion(""); setVersions(null); setProposed(null); setConflict(false);
    if (!id) return;
    void run({ label: "Loading assignment…", work: client => client.assignment(id),
      success: value => { setCurrent(value); loadHistory(id); },
      failure: setError });
  }
  function begin() {
    if (!current || locked || !currentPermission) return;
    setEditing(current); setCatalogId(""); setVersion(""); setVersions(null); setProposed(null); setConflict(false); setError(null); setActive(null);
    // Heading is mounted by this explicit user action.
    requestAnimationFrame(() => formHeading.current?.focus());
  }
  function cancel() {
    if (locked || dirty && !window.confirm("Discard the unsaved ontology assignment selection?")) return;
    setEditing(null); setError(null); setProposed(null); setActive(null); editLauncher.current?.focus();
  }
  function discardConflict() {
    if (!locked && window.confirm("Discard selection and reload the current assignment?")) {
      load(useCaseId); heading.current?.focus();
    }
  }
  function loadVersions(id: string, after?: string) {
    setVersion(""); setProposed(null); setVersions(null); setActive(null); setError(null);
    if (id) void run({ label: "Loading exact published version candidates…", work: client => client.versions(id, after),
      success: setVersions, failure: setError });
  }
  function chooseVersion(value: string) {
    setVersion(value); setProposed(null); setActive(null); setError(null);
    if (value) void run({ label: "Reading exact proposed release…", work: client => client.head(catalogId, value),
      success: record => {
        if (record.state === "published" && record.release) setProposed(record.release);
        else announce("This exact target is not an active published release. No replacement was selected.");
      }, failure: setError });
  }
  function save() {
    if (!editing || !proposed || conflict || locked || !publisher(proposed.catalog_id) ||
      editing.target && !publisher(editing.target.catalog_id)) return;
    if (!window.confirm(`Assign ${editing.use_case_id}, assignment revision ${editing.revision}, to ${proposed.catalog_id} / ${proposed.catalog_version}?\nRelease ${proposed.release_id}\nPublished revision ${proposed.published_revision}\nSHA-256 ${proposed.release_sha256}\nNo live routing or data permission is changed.`)) return;
    setError(null); setActive(null);
    void run({ label: "Saving exact release assignment…", write: { useCaseId: editing.use_case_id },
      work: client => client.assign(editing, proposed),
      success: value => {
        setCurrent(value); setEditing(null); setProposed(null); setCatalogId(""); setVersion(""); setVersions(null);
        announce(`Assignment saved at assignment revision ${value.revision}.`);
        editLauncher.current?.focus(); loadHistory(value.use_case_id);
      }, failure: failure => {
        setError(failure);
        if (failure.status === 409) { setConflict(true); setCurrent(null); }
      } });
  }
  function unassign() {
    if (!current?.target || !currentPermission || locked || editing) return;
    if (!window.confirm(`Unassign ${current.use_case_id} at assignment revision ${current.revision}? New resolutions fail until an explicit published release is assigned. No replacement is selected.`)) return;
    setError(null); setActive(null);
    void run({ label: "Unassigning ontology…", write: { useCaseId },
      work: client => client.assign(current, null),
      success: value => {
        setCurrent(value); announce(`Unassigned at assignment revision ${value.revision}. No fallback target.`);
        loadHistory(useCaseId);
      }, failure: failure => { setError(failure); if (failure.status === 409) setCurrent(null); } });
  }
  function resolve() {
    if (!current || locked || editing) return;
    setActive(null); setError(null);
    void run({ label: "Checking the exact pinned release…", work: client => client.resolve(useCaseId),
      success: value => { setActive(value); announce(`Pinned release active at this check, assignment revision ${value.assignment_revision}.`); },
      failure: setError });
  }
  const published = versions?.items.filter(item => item.state === "published") ?? [];
  return <section className="pilot-panel" aria-label="Use-case assignments" aria-busy={!!locks.pending}>
    <div className="panel-title"><h2 ref={heading} tabIndex={-1}>Use-case assignments</h2>
      <button className="secondary" disabled={locked || editing !== null} onClick={onClose}>Close assignments</button></div>
    {!ids.length && <p>No use cases admitted.</p>}
    <div className="form-grid">
      <Choice label="Use case" value={useCaseId} options={ids.map(value => ({ value, label: value }))} placeholder="Choose a use case"
        disabled={locked || editing !== null} change={value => { setUseCaseId(value); load(value); }} />
      <button className="secondary" disabled={locked || !!editing || !useCaseId} onClick={() => load(useCaseId)}>Reload assignment</button>
    </div>
    {!useCaseId && <p>Choose a use case. No target is selected automatically.</p>}
    <Failure error={conflict ? null : error} />
    {current && <><h3>Assignment revision {current.revision}</h3>
      {current.target ? <><PinDetails pin={current.target} /><p>Target state: {current.target_state}.
        {current.target_state === "retired" && " Retained pin; unavailable for active use."}</p></> : <p>Unassigned. No fallback target.</p>}
    </>}
    <div className="actions" aria-describedby="pilot-assignment-reasons">
      <button ref={editLauncher} disabled={locked || !!editing || !currentPermission || !candidates.length} onClick={begin}>
        {current?.target ? "Change assignment" : "Assign ontology"}</button>
      <button className="secondary" disabled={locked || !!editing || !current?.target || !currentPermission} onClick={unassign}>Unassign ontology</button>
      <button className="secondary" disabled={locked || !!editing || !current} onClick={resolve}>Check pinned release</button>
    </div>
    <p id="pilot-assignment-reasons" className="hint">Assignment requires publisher on both current (if any) and proposed catalogs, and admitted use-case scope.
      {!currentPermission && current?.target && " Publisher permission on the current catalog is unavailable."}
      {!candidates.length && " No existing admitted catalog has publisher permission."}
      {editing && " Finish or cancel assignment editing before other actions."}</p>
    {editing && <form aria-label="Use-case assignment editor" onSubmit={event => { event.preventDefault(); save(); }}>
      <h3 ref={formHeading} tabIndex={-1}>Select an exact published version</h3>
      <p>Captured assignment revision {editing.revision}. No default or latest selection.
        {locks.blocked && " Proposed input is unconfirmed; all mutations are locked."}</p>
      <fieldset disabled={locked || conflict}><legend>Assignment target</legend>
        <div className="form-grid">
          <Choice label="Proposed catalog" value={catalogId} options={candidates.map(item => ({ value: item.catalog_id, label: item.name }))}
            placeholder="Choose an admitted publisher catalog" change={value => { setCatalogId(value); loadVersions(value); }} />
          <Choice label="Exact published version" value={version} options={published.map(item => ({ value: item.catalog_version, label: item.catalog_version }))}
            placeholder="Choose an exact published version" disabled={!catalogId || !versions} change={chooseVersion} />
        </div>
        {versions && !published.length && <p>No active published versions on this page.</p>}
        <p className="hint">Binary version order is not semver recency. Pages are not a snapshot. Refresh to read from the beginning.</p>
        <div className="actions"><button type="button" className="secondary" disabled={!catalogId} onClick={() => loadVersions(catalogId)}>First versions page</button>
          <button type="button" className="secondary" disabled={versions?.next_after == null}
            onClick={() => { if (versions?.next_after != null) loadVersions(catalogId, versions.next_after); }}>Next versions page</button></div>
        {proposed && <><h4>Proposed release — not yet assigned</h4><PinDetails pin={proposed} /></>}
      </fieldset>
      {conflict && <div className="warning" role="alert"><p>Your proposed selection is preserved. Nothing was overwritten or retried.</p>
        {error && <p>Code: {error.code}</p>}
        {error?.requestId && <p>Request ID: <code>{error.requestId}</code></p>}
        <button type="button" className="secondary" disabled={locked} onClick={discardConflict}>Discard selection and reload assignment</button></div>}
      <div className="actions"><button disabled={locked || conflict || !proposed}>Save assignment</button>
        <button type="button" className="secondary" disabled={locked} onClick={cancel}>Cancel assignment editing</button></div>
    </form>}
    {active && <section className="notice" aria-label="Pinned release check"><h3>Active at this check</h3>
      <p>Assignment revision {active.assignment_revision}. No continued-use guarantee or data query.</p><PinDetails pin={active.target} /></section>}
    {useCaseId && <HistoryPanel title="Assignment history" page={history} loading={historyLoading} error={historyError}
      disabled={locked || editing !== null} onFirst={() => loadHistory(useCaseId)} onNext={after => loadHistory(useCaseId, after)} />}
  </section>;
}
