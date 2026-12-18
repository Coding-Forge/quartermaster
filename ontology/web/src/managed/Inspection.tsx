import { useId } from "react";
import type { CollectionPage, Context, Coverage, HistoryEntry, Metadata, RecordDetail, RecordReference, RecordSummary, TypedField } from "./model";
import "./managed.css";

/** Text-only recursive rendering: source metadata is never HTML or Markdown. */
export function MetadataView({ value }: { value: Metadata }) {
  if (value === null) return <span>Not available</span>;
  if (Array.isArray(value)) return value.length
    ? <ol>{value.map((item, index) => <li key={index}><MetadataView value={item} /></li>)}</ol>
    : <span>None returned</span>;
  if (typeof value === "object") return <dl>{Object.entries(value).map(([name, item]) =>
    <div key={name}><dt>{name}</dt><dd><MetadataView value={item} /></dd></div>)}</dl>;
  return <span>{String(value)}</span>;
}

export function TypedFields({ fields, label }: { fields: readonly TypedField[]; label: string }) {
  return <section aria-label={label}><h3>{label}</h3>{fields.length === 0 ? <p>None returned.</p> :
    <ol className="managed-fields">{fields.map((field, index) => <li key={`${index}:${field.name}`}>
      <strong>{field.name}</strong> <span className="badge">{field.value.t}</span>
      <code>{field.value.t === "null" ? '{"t":"null"}' : JSON.stringify(field.value)}</code>
    </li>)}</ol>}</section>;
}

export function CoveragePanel({ coverage }: { coverage: Coverage }) {
  return <section aria-label="Coverage and reconciliation">
    <h3>Coverage: {coverage.status}</h3>
    {coverage.gaps.length > 0 && <><h4>Known gaps</h4><ul>{coverage.gaps.map((gap, index) => <li key={index}>{gap}</li>)}</ul></>}
    <details><summary>Returned reconciliation</summary><MetadataView value={coverage.reconciliation} /></details>
  </section>;
}

export function ContextPanel({ context }: { context: Context }) {
  return <section className="managed-context" aria-label="Exact inspection context">
    <h2>{context.catalogId} / {context.version} / revision {context.revision}</h2>
    <dl><dt>Source</dt><dd>{context.sourceId}</dd><dt>Dataset</dt><dd>{context.datasetId}</dd>
      <dt>Snapshot</dt><dd>{context.snapshot ?? "Unavailable"}</dd></dl>
    <h3>Dataset and capture context</h3><MetadataView value={context.datasetContext} />
    <CoveragePanel coverage={context.coverage} />
  </section>;
}

export function PageControls({ count, nextCursor, pending, onFirst, onNext }: {
  count: number; nextCursor: string | null; pending: boolean; onFirst: () => void; onNext: () => void;
}) {
  return <div><p role="status">{count} items on this page. {nextCursor ? "More pages available." : "End of this selection."} Total not supplied.</p>
    <div className="actions"><button type="button" className="secondary" disabled={pending} onClick={onFirst}>Read first page</button>
      <button type="button" disabled={pending || !nextCursor} onClick={onNext}>Next page</button></div></div>;
}

export function RecordCollection({ page, pending, error, onInspect, onFirst, onNext }: {
  page: CollectionPage<RecordSummary> | null; pending: boolean; error: string;
  onInspect: (reference: RecordReference) => void; onFirst: () => void; onNext: () => void;
}) {
  return <section className="managed-panel" aria-label="Record page" aria-busy={pending}>
    {pending && <p role="status">Loading bounded record page…</p>}
    {error && <p role="alert">{error}</p>}
    {!pending && !error && page && <>
      {page.items.length === 0 && <p>No records returned for this exact selection.</p>}
      <ul className="managed-records">{page.items.map(record => <li key={`${record.recordId}:${record.revision}`}>
        <button type="button" className="secondary" onClick={() => onInspect(record)}>{record.label}</button>
        <p>{record.kind} / {record.definitionId} / revision {record.revision}</p>
        <code>{record.recordId}</code><TypedFields label="Ordered typed key" fields={record.keys} />
      </li>)}</ul>
      <PageControls count={page.items.length} nextCursor={page.nextCursor} pending={pending} onFirst={onFirst} onNext={onNext} />
      <CoveragePanel coverage={page.coverage} />
    </>}
    {!pending && !error && !page && <p>Choose an admitted source, dataset and registered record filter, then read a page.</p>}
  </section>;
}

export function RecordInspector({ record, onInspect }: { record: RecordDetail; onInspect: (reference: RecordReference) => void }) {
  return <section className="managed-panel" aria-label="Exact record revision">
    <h2>{record.label}</h2><dl><dt>Record</dt><dd>{record.recordId}</dd><dt>Revision</dt><dd>{record.revision}</dd>
      <dt>Kind / definition</dt><dd>{record.kind} / {record.definitionId}</dd>
      <dt>Source</dt><dd>{record.sourceId}</dd><dt>Dataset</dt><dd>{record.datasetId}</dd>
      <dt>Source object</dt><dd>{record.sourceObject}</dd>
      <dt>Snapshot</dt><dd>{record.snapshot ?? "Unavailable"}</dd>
      <dt>Captured at</dt><dd>{record.capturedAt ?? "Unavailable"}</dd>
      <dt>Source effective date</dt><dd>{record.effectiveAt ?? "Unavailable"}</dd>
      <dt>Contract</dt><dd>{record.contractId}</dd><dt>Catalog revision</dt><dd>{record.catalogRevision}</dd>
      <dt>Mapping hash</dt><dd>{record.mappingHash}</dd></dl>
    <TypedFields label="Ordered typed key" fields={record.keys} />
    <TypedFields label="Properties" fields={record.properties} />
    <TypedFields label="Source key" fields={record.sourceKeys} />
    <h3>Relationship endpoints</h3>
    {record.endpoints.length === 0 ? <p>None returned.</p> : <ul>{record.endpoints.map(endpoint =>
      <li key={`${endpoint.direction}:${endpoint.reference.recordId}:${endpoint.reference.revision}`}>
        {endpoint.direction}: <Reference reference={endpoint.reference} onInspect={onInspect} /></li>)}</ul>}
    <h3>Exact-revision evidence</h3>
    {record.evidence.length === 0 ? <p>No managed evidence references returned. See provenance for external or unavailable lineage.</p> :
      <ul>{record.evidence.map(reference => <li key={`${reference.recordId}:${reference.revision}`}>
        <Reference reference={reference} onInspect={onInspect} /></li>)}</ul>}
    <h3>Full returned provenance</h3><MetadataView value={record.provenance} />
  </section>;
}

function Reference({ reference, onInspect }: { reference: RecordReference; onInspect: (reference: RecordReference) => void }) {
  return <button type="button" className="secondary" onClick={() => onInspect(reference)}>
    {reference.label} — {reference.recordId}, revision {reference.revision}
  </button>;
}

export function HistoryCollection({ page, pending, error, onInspect, onFirst, onNext, onReturnCurrent, historical }: {
  page: CollectionPage<HistoryEntry> | null; pending: boolean; error: string;
  onInspect: (revision: number) => void; onFirst: () => void; onNext: () => void;
  onReturnCurrent: () => void; historical: boolean;
}) {
  const heading = useId();
  return <section className="managed-panel" aria-labelledby={heading} aria-busy={pending}>
    <h2 id={heading}>Revision history</h2>
    <p>Recorded/import time is distinct from source dates. A baseline does not establish earlier history.</p>
    {historical && <button type="button" disabled={pending} onClick={onReturnCurrent}>Return to current explicitly</button>}
    {pending && <p role="status">Loading bounded history…</p>}{error && <p role="alert">{error}</p>}
    {!pending && !error && page && <>
      {page.items.length === 0 && <p>No history entries returned.</p>}
      <ol>{page.items.map(entry => <li key={entry.revision}>
        <button type="button" className="secondary" onClick={() => onInspect(entry.revision)}>Inspect revision {entry.revision}</button>
        <p>{entry.action} · Recorded/import time: {entry.recordedAt} · Source date: {entry.sourceDate ?? "Unavailable"}</p>
        {entry.provenance && <details><summary>Full returned history entry</summary><MetadataView value={entry.provenance} /></details>}
      </li>)}</ol>
      <PageControls count={page.items.length} nextCursor={page.nextCursor} pending={pending} onFirst={onFirst} onNext={onNext} />
      <CoveragePanel coverage={page.coverage} />
    </>}
  </section>;
}
