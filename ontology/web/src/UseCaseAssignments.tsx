import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { ApiError, request, useApi } from "./api";
import type { Assignment, AssignmentEvent, Catalog, Identity, MockPlanningSettings, Version } from "./api";
import { Choice } from "./FormFields";
import { OfflineQuestion } from "./OfflineQuestion";
import { ToolWalkthrough } from "./ToolWalkthrough";
import { MockPlanning } from "./MockPlanning";

function AssignmentEditor({ actor, identity, assignment, path, onSaved, onClose }: {
  actor: string; identity: Identity; assignment: Assignment; path: string;
  onSaved: () => void; onClose: () => void;
}) {
  const [catalogId, setCatalogId] = useState("");
  const [version, setVersion] = useState("");
  const [saving, setSaving] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [error, setError] = useState("");
  const versions = useApi<{ versions: Version[] }>(
    catalogId ? `/catalogs/${encodeURIComponent(catalogId)}/versions` : null, actor, 0,
  );
  const published = versions.data?.versions.filter(item => item.state === "published") ?? [];
  const dirty = catalogId !== "" || version !== "";
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (dirty || saving) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty, saving]);

  function close() {
    if (!dirty || window.confirm("Discard the unsaved ontology assignment selection?")) onClose();
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (saving || conflict || !published.some(item => item.catalog_version === version)) return;
    if (!window.confirm(`Assign ${assignment.use_case_id} to ${catalogId} / ${version}? This changes only the local version pin, not data permissions or live agent routing.`)) return;
    setSaving(true);
    setError("");
    try {
      await request(`${path}/assignment`, actor, { method: "PUT", body: {
        expected_revision: assignment.revision, catalog_id: catalogId, catalog_version: version,
      } });
      onSaved();
    } catch (error) {
      let message = error instanceof Error ? error.message : "The assignment could not be saved.";
      if (error instanceof ApiError && error.status === 409) {
        setConflict(true);
        message += " Your selection is preserved. No overwrite or automatic retry occurred. Reload the stored assignment to discard this selection and inspect current targets.";
      }
      setError(message);
      setSaving(false);
    }
  }

  return <form aria-label="Use-case assignment editor" onSubmit={event => void save(event)}>
    <h3 tabIndex={-1} ref={heading}>Select an exact published version</h3>
    <p className="hint">Assignment revision {assignment.revision}. No default or latest version is selected. Publication approval remains unchanged.</p>
    <fieldset disabled={saving || conflict}><legend>Assignment target</legend><div className="form-grid">
      <Choice label="Assigned catalog" value={catalogId}
        change={value => { setCatalogId(value); setVersion(""); }}
        options={identity.catalog_ids.map(id => ({ value: id, label: id }))}
        placeholder="Choose an admitted catalog" />
      <Choice label="Published version" value={version} change={setVersion}
        options={published.map(item => ({ value: item.catalog_version, label: item.catalog_version }))}
        disabled={!catalogId || versions.loading || !!versions.error}
        placeholder="Choose an exact published version" />
    </div></fieldset>
    {versions.loading && <p role="status">Loading published versions...</p>}
    {versions.error && <p className="error" role="alert">{versions.error} No previous targets are shown.</p>}
    {catalogId && versions.data && published.length === 0 && <p className="hint">No active published versions in this catalog. Publish a reviewed version first.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions">
      <button disabled={saving || conflict || !published.some(item => item.catalog_version === version)}>Save assignment</button>
      <button className="secondary" type="button" disabled={saving} onClick={close}>Cancel assignment editing</button>
      {conflict && <button className="secondary" type="button"
        onClick={() => { if (window.confirm("Discard this selection and reload the stored assignment?")) onClose(); }}>
        Reload stored assignment
      </button>}
    </div>
  </form>;
}

export function UseCaseAssignments({ actor, identity, onClose }: {
  actor: string; identity: Identity; onClose: () => void;
}) {
  const ids = identity.use_case_ids ?? [];
  const [choice, setChoice] = useState("");
  const useCaseId = ids.includes(choice) ? choice : ids[0] ?? "";
  const path = useCaseId ? `/use-cases/${encodeURIComponent(useCaseId)}` : null;
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState(false);
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");
  const [failed, setFailed] = useState(false);
  const [proofReset, setProofReset] = useState(0);
  const assignment = useApi<Assignment>(path ? `${path}/assignment` : null, actor, refresh);
  const history = useApi<{ events: AssignmentEvent[] }>(path ? `${path}/history` : null, actor, refresh);
  const mockPlanning = useApi<MockPlanningSettings>("/mock-planning", actor, 0);
  const error = assignment.error || history.error;
  const loading = assignment.loading || history.loading;
  const current = !error && !loading && history.data ? assignment.data : null;
  const heading = useRef<HTMLHeadingElement>(null);
  const locked = editing || pending;
  const publisher = identity.roles.includes("publisher");

  useEffect(() => { heading.current?.focus(); }, []);

  function reload() {
    setEditing(false);
    setNotice("");
    setRefresh(value => value + 1);
    setProofReset(value => value + 1);
    heading.current?.focus();
  }

  async function unassign() {
    if (!path || !current || locked) return;
    if (!window.confirm(`Unassign ${useCaseId}? New resolutions will fail until a publisher explicitly assigns another published version.`)) return;
    setPending(true);
    setProofReset(value => value + 1);
    setNotice("");
    try {
      await request(`${path}/unassign`, actor, { body: { expected_revision: current.revision } });
      setFailed(false);
      setNotice("Use case unassigned. No replacement was selected.");
      setRefresh(value => value + 1);
    } catch (error) {
      setFailed(true);
      setNotice(`${error instanceof Error ? error.message : "Unassignment failed."} No action was retried.`);
      if (error instanceof ApiError && error.status === 409) setRefresh(value => value + 1);
    } finally { setPending(false); }
  }

  async function checkRelease() {
    if (!path || !current || locked) return;
    setPending(true);
    setProofReset(value => value + 1);
    setNotice("");
    try {
      const result = await request<{ assignment_revision: number; catalog: Catalog }>(`${path}/published`, actor);
      setFailed(false);
      setNotice(`Resolved ${result.catalog.catalog_id} / ${result.catalog.catalog_version} at assignment revision ${result.assignment_revision}. No data query was executed.`);
      setRefresh(value => value + 1);
    } catch (error) {
      setFailed(true);
      setNotice(`${error instanceof Error ? error.message : "Resolution failed."} No fallback version was selected.`);
      setRefresh(value => value + 1);
    } finally { setPending(false); }
  }

  return <section className="editor" aria-label="Use-case assignments">
    <div className="panel-title"><h2 tabIndex={-1} ref={heading}>Use-case assignments</h2>
      <button className="secondary" disabled={locked} onClick={onClose}>Close assignments</button></div>
    <p className="hint">One explicit published ontology version per use case. Several use cases may share a version. Local configuration only: no live agent routing or access grants.</p>
    {ids.length === 0 ? <p>No use cases are admitted. Restart the local API with repeatable <code>--use-case-id</code> options, for example <code>--use-case-id supply-chain-impact</code>.</p> : <>
      <Choice label="Use case" value={useCaseId} disabled={locked}
        change={value => { setChoice(value); setNotice(""); }}
        options={ids.map(id => ({ value: id, label: id }))} />
      {loading && <p role="status" aria-label="Loading assignment">Loading assignment and history...</p>}
      {error && <p className="error" role="alert">{error} No previous assignment is shown.</p>}
      {notice && (failed || current) && <p role="status" aria-label="Assignment result" className={`notice${failed ? " notice-error" : ""}`}>{notice}</p>}
      {current && <>
        <p data-testid="assignment-summary">{current.catalog_id
          ? <><code>{current.catalog_id} / {current.catalog_version}</code> &middot; {current.state === "published" ? "Published target" : "Unavailable target: " + current.state}</>
          : "Unassigned"} &middot; Assignment revision {current.revision}</p>
        <p className="hint">Retirement blocks resolution; it never selects another version. Publisher role and both use-case/catalog admission are required to change this pin.</p>
        {!editing && <div className="actions">
          <button disabled={!publisher || pending} onClick={() => { setNotice(""); setEditing(true); }}>
            {current.catalog_id ? "Change assignment" : "Assign ontology"}
          </button>
          <button className="secondary" disabled={!publisher || pending || !current.catalog_id} onClick={() => void unassign()}>Unassign ontology</button>
          <button className="secondary" disabled={pending || !current.catalog_id} onClick={() => void checkRelease()}>Check pinned release</button>
        </div>}
        {editing && path && <AssignmentEditor actor={actor} identity={identity} assignment={current} path={path}
          onClose={reload} onSaved={() => {
            setEditing(false); setFailed(false); setNotice("Assignment saved to the explicitly selected version.");
            setRefresh(value => value + 1);
            heading.current?.focus();
          }} />}
        <div className="audit"><h3>Assignment history</h3>
          {history.data?.events.length === 0 && <p className="hint">No visible assignment events.</p>}
          <ol>{history.data?.events.map(event => <li key={event.sequence}><strong>{event.action}</strong>
            <span>{event.catalog_id} / {event.catalog_version} &middot; {event.actor_id} &middot; assignment revision {event.revision}</span>
            <time dateTime={event.occurred_at}>{event.occurred_at}</time></li>)}</ol>
        </div>
      </>}
      {!editing && path && <OfflineQuestion key={`${useCaseId}:${actor}:${proofReset}`} actor={actor}
        path={path} assignment={current} disabled={pending || !current}
        onBusy={busy => { setPending(busy); if (busy) setNotice(""); }}
        onRefresh={() => setRefresh(value => value + 1)} />}
      {!editing && path && <ToolWalkthrough key={`tools:${useCaseId}:${actor}:${proofReset}`} actor={actor}
        path={path} assignment={current} disabled={pending || !current}
        onBusy={busy => { setPending(busy); if (busy) setNotice(""); }}
        onRefresh={() => setRefresh(value => value + 1)} />}
      {mockPlanning.error && <p className="hint">Mock planning configuration is unavailable. Existing fixture flows remain available.</p>}
      {!editing && path && mockPlanning.data?.enabled && <MockPlanning key={`mock:${useCaseId}:${actor}:${proofReset}`}
        actor={actor} path={path} assignment={current} settings={mockPlanning.data} disabled={pending || !current}
        onBusy={busy => { setPending(busy); if (busy) setNotice(""); }}
        onRefresh={() => setRefresh(value => value + 1)} />}
      <button className="secondary" disabled={locked || loading} onClick={reload}>Reload assignment</button>
    </>}
  </section>;
}
