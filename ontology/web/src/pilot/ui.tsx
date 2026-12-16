import { useEffect, useId, useRef, useState } from "react";
import type { RefObject } from "react";
import type { HistoryEvent, Page, Pin, PilotClient, PilotError } from "./api";

export type Resource = { catalogId: string; version: string; source?: { catalogId: string; version: string } } | { useCaseId: string };
export type Task<T> = {
  label: string; write?: Resource; work: (client: PilotClient) => Promise<T>;
  success: (value: T) => void; failure?: (error: PilotError) => void;
};
export type Run = <T>(task: Task<T>) => Promise<void>;
export type Locks = { pending: string; blocked: boolean };
export function PinDetails({ pin }: { pin: Pin }) {
  return <dl className="pilot-pin">
    <dt>Catalog</dt><dd>{pin.catalog_id}</dd><dt>Version</dt><dd>{pin.catalog_version}</dd>
    <dt>Release ID</dt><dd>{pin.release_id}</dd><dt>Published revision</dt><dd>{pin.published_revision}</dd>
    <dt>Release SHA-256</dt><dd>{pin.release_sha256}</dd>
  </dl>;
}
export function Failure({ error }: { error: PilotError | null }) {
  if (!error || error.outcome === "unknown") return null;
  return <div className="error" role="alert"><p>{error.message}</p><p>Code: {error.code}</p>
    {error.requestId && <p>Request ID: <code>{error.requestId}</code></p>}
    {!!error.issues.length && <ul>{error.issues.map((issue, index) => <li key={index}>{issue.path || "Request"}: {issue.code}</li>)}</ul>}</div>;
}
export function Issues({ error, form }: { error: PilotError | null; form: RefObject<HTMLFormElement | null> }) {
  const heading = useRef<HTMLDivElement>(null);
  const prefix = useId();
  const [targets, setTargets] = useState<Record<number, string>>({});
  useEffect(() => {
    const fields = [...(form.current?.querySelectorAll<HTMLElement>("[data-field-path]") ?? [])];
    const found: Record<number, string> = {};
    for (const field of fields) { field.removeAttribute("aria-invalid"); field.removeAttribute("aria-describedby"); }
    error?.issues.forEach((issue, index) => {
      const path = issue.path.replace(/^\$[./]?/, "").replace(/^body[./]/, "").replaceAll("/", ".").replace(/\[(\d+)\]/g, ".$1").replace(/^\./, "");
      const field = fields.find(item => item.dataset.fieldPath === path);
      if (field) {
        found[index] = field.id;
        field.setAttribute("aria-invalid", "true");
        field.setAttribute("aria-describedby", `${prefix}-${index}`);
      }
    });
    setTargets(found);
    if (error?.issues.length) heading.current?.focus();
    return () => { for (const field of fields) { field.removeAttribute("aria-invalid"); field.removeAttribute("aria-describedby"); } };
  }, [error, form, prefix]);
  if (!error?.issues.length) return null;
  return <div className="error" role="alert" tabIndex={-1} ref={heading}><h3>Correct these fields</h3>
    <ul>{error.issues.map((issue, index) => <li id={`${prefix}-${index}`} key={`${issue.path}-${index}`}>
      {targets[index] ? <a href={`#${targets[index]}`} onClick={event => {
        event.preventDefault(); document.getElementById(targets[index])?.focus();
      }}>{issue.path || "Request"}: {issue.code}</a> : <>{issue.path || "Request"}: {issue.code}</>}
    </li>)}</ul></div>;
}
export function HistoryPanel({ title, page, loading, error, disabled, onFirst, onNext, onInspect }: {
  title: string; page: Page<HistoryEvent> | null; loading: boolean; error: PilotError | null; disabled: boolean;
  onFirst: () => void; onNext: (cursor: number) => void; onInspect?: (revision: number) => void;
}) {
  return <section className="pilot-panel" aria-label={title} aria-busy={loading}>
    <h2>{title}</h2><p className="hint">Pages are not a snapshot. Refresh to read from the beginning.</p>
    {loading && <p>Loading history page…</p>}<Failure error={error} />
    {page && <>{!page.items.length && <p>No visible events on this page.</p>}
      <ol className="pilot-events">{page.items.map(item => <li key={item.revision}>
        <h3>{item.action} / revision {item.revision}</h3>
        <p>{item.actor_ref} / <time dateTime={item.occurred_at}>{item.occurred_at}</time> (UTC)</p>
        <p>Request ID: <code>{item.request_id}</code></p>
        {item.document_sha256 && <p>Document SHA-256: <code>{item.document_sha256}</code></p>}
        {!onInspect && <><h4>Previous target</h4>{item.previous_target ? <PinDetails pin={item.previous_target} /> : <p>Unassigned</p>}
          <h4>Target</h4>{item.target ? <PinDetails pin={item.target} /> : <p>Unassigned</p>}</>}
        {onInspect && <button className="secondary" disabled={disabled} onClick={() => onInspect(item.revision)}>Inspect revision {item.revision}</button>}
      </li>)}</ol></>}
    <div className="actions">
      <button className="secondary" disabled={disabled} onClick={onFirst}>First {onInspect ? "catalog" : "assignment"} history page</button>
      <button className="secondary" disabled={disabled || page?.next_after == null}
        onClick={() => { if (page?.next_after != null) onNext(page.next_after); }}>Next history page</button>
    </div>
  </section>;
}
