import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  asObject, canonical, catalogSources, compareInstants, createI5Client, firstPage, validInstant,
} from "./i5Client";
import type {
  AnyResult, AssignmentView, BindingView, CatalogPin, CatalogView, ContextHandle, ExecutionPin, HistoryEvent,
  I5ReadClient, Json, Operation, PageSelector, ReadIntent, ReadOutcome, ReadTicket, RecordRevisionSummary, Results, Stamp, TargetRef,
} from "./i5Client";
import { createI5Fixture } from "./i5Fixtures";
import type { Fixture, Scenario } from "./i5Fixtures";

type Selection = Readonly<{
  catalog: string; version: string; useCase: string; source: string;
  mode: string; checkpoint: number | null; generation: string;
  record: string; revision: number | null; recordCheckpoint: number | null;
  recordMode: "" | "timeline" | "dataset"; dataset: string; instant: string;
  assignment: CatalogPin | null; binding: ExecutionPin | null;
}>;
const EMPTY: Selection = {
  catalog: "", version: "", useCase: "", source: "", mode: "current", checkpoint: null, generation: "",
  record: "", revision: null, recordCheckpoint: null, recordMode: "", dataset: "", instant: "", assignment: null, binding: null,
};
type Frame = Readonly<{ value: AnyResult; ticket: ReadTicket; handle: ContextHandle; key: string; inspection: "current" | "historical" }>;
type Frames = Partial<Record<Operation, Frame>>;
type Failure = Exclude<ReadOutcome, { kind: "success" }>;
type Admission = Readonly<{
  capabilities: Results["capabilities"]; schema: Results["catalog-schema"];
  catalogs: Results["catalogs"]; useCases: Results["use-cases"];
}>;
const toJson = (value: unknown) => value as Json;
const same = (a: unknown, b: unknown) => canonical(a) === canonical(b);
const checkpointSelector = (stamp: Stamp) => ({
  kind: "checkpoint" as const, store_generation: stamp.store_generation, checkpoint: stamp.recorded_checkpoint,
});
const current = { kind: "current" } as const;
function text(value: Json | undefined): string {
  return value === null || value === undefined ? "Unknown / not supplied" : typeof value === "object" ? "See details" : String(value);
}

function TextWindow({ value }: { value: string }) {
  const [offset, setOffset] = useState(0);
  const points = Array.from(value);
  return <><span>{points.slice(offset, offset + 2000).join("")}</span>{points.length > 2000 &&
    <span className="i5-window-controls"> <span>Display window — local clipping, not a history gap.</span>{" "}
      <button type="button" className="secondary" onClick={() => setOffset(offset + 2000 < points.length ? offset + 2000 : 0)}>Next text fragment</button></span>}</>;
}
/** Each expanded value has a single shared 1000-scalar render budget. */
function BoundedData({ value, label }: { value: Json; label: string }) {
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const [offsets, setOffsets] = useState<ReadonlyMap<string, number>>(new Map());
  const prefix = useId();
  let rows = 0, containers = 0;
  const node = (data: Json, path: string, name: string): ReactNode => {
    const container = data !== null && typeof data === "object";
    if (!container) {
      if (rows >= 1000) return null;
      rows++;
      return <div className="i5-json-scalar" key={path}><strong><TextWindow value={name} />: </strong><TextWindow value={data === null ? "null" : String(data)} /></div>;
    }
    // Container controls are bounded too, including containers with no scalar children.
    if (++containers > 1000) return null;
    const expanded = open.has(path), offset = offsets.get(path) ?? 0;
    const entries = Array.isArray(data) ? data.map((entry, index) => [String(index), entry] as const) : Object.entries(data);
    const controlId = `${prefix}-${containers}`;
    return <div className="i5-json-container" key={path}>
      <button type="button" className="secondary" aria-expanded={expanded} aria-controls={controlId}
        disabled={!expanded && rows >= 1000}
        onClick={() => setOpen(previous => {
          const next = new Set(previous); if (expanded) next.delete(path); else next.add(path); return next;
        })}>{expanded ? "Collapse" : "Expand"} {Array.from(name).slice(0, 2000).join("")}</button>
      {Array.from(name).length > 2000 && <TextWindow value={name} />}
      {expanded && <div id={controlId} className="i5-json-children">
        <p className="i5-meta">Display window — local clipping, not a history gap.</p>
        {entries.length === 0 && <p>Empty container.</p>}
        {entries.slice(offset, offset + 100).map(([key, entry], index) => node(entry, `${path}/${offset + index}`, key))}
        {entries.length > 100 && <button type="button" className="secondary" onClick={() => setOffsets(previous => {
          const next = new Map(previous); next.set(path, offset + 100 < entries.length ? offset + 100 : 0); return next;
        })}>Next members</button>}
        {(rows >= 1000 || containers >= 1000) && <p>Display window limit reached. Collapse another section to expand.</p>}
      </div>}
    </div>;
  };
  return <div className="i5-bounded">{node(value, "root", label)}</div>;
}
function Provenance({ value, label = "Provenance" }: { value: Json; label?: string }) {
  return <BoundedData value={value} label={label} />;
}
function Coverage({ value }: { value: { stamp: Stamp; inspection_only?: boolean; history_completeness?: string; gaps?: readonly { code: string; from_revision: number | null; to_revision: number | null }[] } }) {
  return <div className="i5-coverage">
    <dl><dt>Store generation</dt><dd>{value.stamp.store_generation}</dd><dt>Recorded checkpoint</dt><dd>{value.stamp.recorded_checkpoint}</dd>
      {value.inspection_only !== undefined && <><dt>Wire inspection-only flag</dt><dd>{String(value.inspection_only)} — this lab is always read-only</dd></>}
      {value.history_completeness && <><dt>Coverage</dt><dd>{value.history_completeness}</dd></>}</dl>
    {value.gaps?.map((gap, index) => <p key={index}>Gap: {gap.code}; revisions {gap.from_revision ?? "Unknown"}–{gap.to_revision ?? "Unknown"}</p>)}
    {value.history_completeness && value.history_completeness !== "complete" && !value.gaps && <p>No gap detail supplied by this view.</p>}
  </div>;
}
function Select({ id, label, value, options, placeholder, onChange, disabled = false, hint }: {
  id: string; label: string; value: string; options: readonly { value: string; label: string }[]; placeholder: string;
  onChange: (value: string) => void; disabled?: boolean; hint?: string;
}) {
  return <div className="i5-field"><label htmlFor={id}>{label}</label>
    <select id={id} value={value} disabled={disabled} aria-describedby={hint ? `${id}-hint` : undefined} onChange={event => onChange(event.target.value)}>
      <option value="">{placeholder}</option>{options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
    {value && <p className="i5-meta">{options.find(option => option.value === value)?.label}</p>}
    {hint && <p id={`${id}-hint`} className="i5-meta">{hint}</p>}
  </div>;
}
function failureHeading(failure: Failure): string {
  if (failure.kind === "local-error") {
    switch (failure.code) {
      case "protocol-invalid": return "Invalid fixture response. No inspection data is shown.";
      case "fixture-unavailable": return "Offline fixture unavailable.";
      case "local-deadline": return "Inspection deadline exceeded.";
      case "cancelled": return "Request cancelled. No previous result is shown.";
      case "context-superseded": return "";
    }
  }
  const { status, error } = failure;
  if (status === 401) return "Authentication unavailable in this offline lab.";
  if (status === 403) return "Inspection denied.";
  if (status === 404 || status === 405) return "Resource unavailable or not disclosed.";
  if (error.code === "store-generation-conflict") return "Fixture generation changed. Reinitialize to inspect again.";
  if (error.code === "cursor-stale") return "History or page continuation is stale.";
  if (status === 409) return "Inspection context changed.";
  if (status === 410) return "History or effective state unavailable.";
  if ([400, 413, 415, 422].includes(status)) return "Request or format unavailable for this inspection.";
  if (status === 429) return "Fixture read budget exceeded.";
  if (error.code === "capacity-unavailable") return "Fixture capacity unavailable.";
  if (error.code === "audit-unavailable") return "Audit unavailable.";
  if (error.code === "authority-fenced") return "Authority unavailable.";
  if (error.code === "evidence-invalid" || error.code === "integrity-mismatch") return "Inspection integrity check failed.";
  if (status === 504) return "Inspection deadline exceeded.";
  return "Fixture read unavailable.";
}
type PageLike = { next_cursor: string | null };
function PageControls({ resource, page, pending, onFirst, onNext, disabled = false }: {
  resource: string; page?: PageLike; pending: boolean; onFirst: () => void; onNext: () => void; disabled?: boolean;
}) {
  return <div className="i5-actions"><button type="button" className="secondary" disabled={pending || disabled} onClick={onFirst} aria-label={`Read first ${resource} page`}>Read first page</button>
    {page?.next_cursor && <button type="button" disabled={pending || disabled} onClick={onNext} aria-label={`Next ${resource} page`}>Next page</button>}</div>;
}
type HistoryOperation = "catalog-history" | "assignment-history" | "binding-history";
type RecordReference = Extract<TargetRef, { kind: "record" }>;
type Session = { fixture: Fixture; client: I5ReadClient };
function createSession(scenario: Scenario): Session {
  const fixture = createI5Fixture(scenario);
  return { fixture, client: createI5Client({ transport: fixture.transport, runtime: fixture.runtime }) };
}
export default function I5Workspace({ scenario }: { scenario: Scenario }) {
  // Construction occurs only in the explicitly selected initial-load entry.
  const sessionRef = useRef<Session | null>(null);
  if (!sessionRef.current) sessionRef.current = createSession(scenario);
  const { client, fixture } = sessionRef.current;
  const [selection, setSelection] = useState<Selection>(EMPTY);
  const selected = useRef(selection);
  const [frames, setFrames] = useState<Frames>({});
  const expected = useRef(new Map<Operation, ReadTicket>());
  const [admission, setAdmission] = useState<Admission | null>(null);
  const admitted = useRef<Admission | null>(null);
  const [versions, setVersions] = useState<Results["versions"] | null>(null);
  const [sources, setSources] = useState<readonly { value: string; label: string }[]>([]);
  const [catalogBasis, setCatalogBasis] = useState<CatalogView | null>(null);
  const [assignmentBasis, setAssignmentBasis] = useState<AssignmentView | null>(null);
  const [recordRef, setRecordRef] = useState<RecordReference | null>(null);
  const [revisions, setRevisions] = useState<readonly RecordRevisionSummary[]>([]);
  const [datasetOffer, setDatasetOffer] = useState<ExecutionPin | null>(null);
  const [pending, setPending] = useState("");
  const pendingRef = useRef(false);
  const [message, setMessage] = useState("Initializing offline lab…");
  const [failure, setFailure] = useState<Failure | null>(null);
  const [controlError, setControlError] = useState("");
  const activeKey = useRef(canonical(EMPTY));
  const actionSerial = useRef(0);
  const currentTicket = useRef<ReadTicket | null>(null);
  const currentIntent = useRef<ReadIntent | null>(null);
  const focusOrigin = useRef<HTMLElement | null>(null);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const sessionHeading = useRef<HTMLHeadingElement>(null);
  const focusRecoveryNeeded = useRef(false);
  const cancelFocusReturn = useRef(false);
  const [displayEpoch, setDisplayEpoch] = useState(0);
  function get<K extends Operation>(operation: K): Results[K] | undefined {
    const frame = frames[operation];
    if (!frame || !client.isCurrent(frame.handle) || frame.key !== activeKey.current || expected.current.get(operation) !== frame.ticket) return undefined;
    return frame.value as Results[K];
  }
  function setChoice(next: Selection) {
    selected.current = next; setSelection(next);
  }
  function clearRecord() { setRecordRef(null); setRevisions([]); }
  function resetChoices() {
    setChoice(EMPTY); setVersions(null); setSources([]); setCatalogBasis(null); setAssignmentBasis(null);
    clearRecord(); setDatasetOffer(null); setAdmission(null); admitted.current = null;
  }
  function invalidateDerived(intent?: ReadIntent): Selection {
    // Offered catalog/version/use-case handles may survive a view failure.
    // Decoded bases, source/dataset offers and record selectors may not: none
    // may silently enable a later binding or record action after invalidation.
    setCatalogBasis(null); setAssignmentBasis(null); setSources([]);
    setDatasetOffer(null); clearRecord();
    if (intent?.operation === "catalogs" || intent?.operation === "versions") setVersions(null);
    return {
      ...selected.current, source: "", record: "", revision: null, recordCheckpoint: null,
      recordMode: "", dataset: "", instant: "", assignment: null, binding: null,
    };
  }
  function changeContext(next: Selection) {
    activeKey.current = canonical(next);
    setChoice(next);
    expected.current.clear(); setFrames({}); setDisplayEpoch(v => v + 1);
    return client.replaceContext(activeKey.current);
  }
  function rememberFocus() {
    const active = document.activeElement;
    if (active !== cancelButton.current) {
      // Programmatic selection can dispatch change while BODY still owns
      // focus. BODY/HTML are not usable invoking controls or return targets.
      focusOrigin.current = active instanceof HTMLElement && active !== document.body && active !== document.documentElement ? active : null;
      focusRecoveryNeeded.current = true;
    }
  }
  function restoreFocus() {
    // Cancel owns an explicit focus transfer. Its ref is already detached by
    // this layout effect; do not rely on that ref or an older recovery flag
    // to detect the removal of the formerly focused button.
    if (cancelFocusReturn.current || focusRecoveryNeeded.current && (document.activeElement === cancelButton.current || document.activeElement === document.body)) {
      const target = focusOrigin.current;
      if (target?.isConnected && target !== document.body && target !== document.documentElement && !("disabled" in target && target.disabled)) target.focus();
      else sessionHeading.current?.focus();
    }
    cancelFocusReturn.current = false;
    focusRecoveryNeeded.current = false;
  }
  function localFailure(scope: ReadTicket["scope"], code: "protocol-invalid" | "fixture-unavailable"): Failure {
    return { kind: "local-error", scope, code };
  }
  function rejectOutcome(outcome: Failure, intent: ReadIntent) {
    if (outcome.kind === "local-error" && outcome.code === "context-superseded") return;
    const reset = outcome.kind === "service-error" && (outcome.status === 401 || outcome.error.code === "store-generation-conflict") ||
      outcome.kind === "local-error" && outcome.code === "protocol-invalid";
    if (reset) {
      client.resetSession(); resetChoices(); activeKey.current = canonical(EMPTY);
    } else {
      let nextSelection = invalidateDerived(intent);
      if (outcome.kind === "service-error" && (outcome.status === 403 || outcome.status === 404)) {
        const old = admitted.current;
        if (old && "catalog_id" in intent) {
          const next = { ...old, catalogs: { ...old.catalogs, items: old.catalogs.items.filter(v => v.catalog_id !== intent.catalog_id) } };
          admitted.current = next; setAdmission(next); setVersions(null);
          nextSelection = { ...nextSelection, catalog: "", version: "" };
        }
        if (old && "use_case_id" in intent) {
          const next = { ...old, useCases: { ...old.useCases, items: old.useCases.items.filter(v => v.use_case_id !== intent.use_case_id) } };
          admitted.current = next; setAdmission(next);
          nextSelection = { ...nextSelection, useCase: "" };
        }
      }
      changeContext(nextSelection);
    }
    setFailure(outcome); setMessage("");
  }
  type Reader = <I extends ReadIntent>(intent: I, step: string) => Promise<Results[I["operation"]] | undefined>;
  type StageUpdate = (apply: () => void) => void;
  async function action(
    name: string, next: Selection, work: (read: Reader, handle: ContextHandle, stage: StageUpdate) => Promise<boolean>, continuation = false,
    semanticMode?: Frame["inspection"],
  ) {
    rememberFocus();
    const serial = ++actionSerial.current;
    let handle: ContextHandle;
    try { handle = continuation ? client.currentContext() : changeContext(next); }
    catch { setControlError("Offline inspection control unavailable."); return; }
    const key = activeKey.current;
    const stagedFrames: Frames = {};
    const stagedUpdates: (() => void)[] = [];
    pendingRef.current = true; setPending(name); setMessage(name); setFailure(null); setControlError("");
    const read: Reader = async <I extends ReadIntent,>(intent: I, step: string): Promise<Results[I["operation"]] | undefined> => {
      if (actionSerial.current !== serial || !client.isCurrent(handle)) return undefined;
      setPending(step); setMessage(step);
      const ticket = client.read(intent, handle);
      currentTicket.current = ticket; currentIntent.current = intent; expected.current.set(intent.operation, ticket);
      const outcome = await ticket.result;
      if (actionSerial.current !== serial || !client.isCurrent(handle) || expected.current.get(intent.operation) !== ticket) return undefined;
      if (outcome.kind !== "success") { rejectOutcome(outcome, intent); return undefined; }
      // Do not publish a chain step before its caller validates all contextual
      // release/pin/record equalities. Failed chains expose no partial payload.
      const selector = "selector" in intent ? intent.selector : null;
      const historical = intent.operation.endsWith("history") || selector && (
        selector.kind === "checkpoint" || selector.kind === "timeline" || selector.kind === "dataset" ||
        selector.kind === "first" && selector.selection.kind === "checkpoint");
      stagedFrames[intent.operation] = {
        value: outcome.value, ticket, handle, key,
        // A current binding action pins its later reads to the freshly
        // captured assignment checkpoint. That transport selector does not
        // turn the initiating current inspection into a historical action.
        // Actual stamps and wire inspection flags remain untouched in value.
        inspection: semanticMode ?? (historical ? "historical" : "current"),
      };
      return outcome.value;
    };
    try {
      const publish = await work(read, handle, apply => { stagedUpdates.push(apply); });
      if (!publish && serial === actionSerial.current && client.isCurrent(handle)) {
        changeContext(invalidateDerived(currentIntent.current ?? undefined));
      }
      if (publish && serial === actionSerial.current && client.isCurrent(handle) && key === activeKey.current) {
        // Check the expected ticket for every staged resource, not only the
        // last request of a serial action.
        const valid = Object.entries(stagedFrames).every(([operation, frame]) => frame && expected.current.get(operation as Operation) === frame.ticket);
        if (valid) {
          for (const apply of stagedUpdates) apply();
          setFrames(old => ({ ...old, ...stagedFrames }));
        }
      }
    }
    catch {
      if (serial === actionSerial.current && client.isCurrent(handle)) {
        const ticket = currentTicket.current;
        if (ticket) rejectOutcome(localFailure(ticket.scope, "protocol-invalid"), { operation: "capabilities" });
        else setControlError("Offline inspection control unavailable.");
      }
    } finally {
      if (serial === actionSerial.current) {
        pendingRef.current = false; setPending(""); currentTicket.current = null; currentIntent.current = null;
      }
    }
  }
  async function initialize(reset = false) {
    if (reset) { client.resetSession(); resetChoices(); }
    await action("Initializing offline lab: capabilities…", EMPTY, async (read, _handle, stage) => {
      const capabilities = await read({ operation: "capabilities" }, "Initializing offline lab: capabilities…");
      if (!capabilities) return false;
      if (!capabilities.catalog_schema_versions.includes("1.0.0")) {
        setControlError("Unsupported catalog format. Inspection is unavailable in this offline lab."); return false;
      }
      const schema = await read({ operation: "catalog-schema", schema_version: "1.0.0" }, "Initializing offline lab: supported schema…");
      if (!schema) return false;
      const catalogs = await read({ operation: "catalogs", selector: firstPage() }, "Initializing offline lab: admitted catalogs…");
      if (!catalogs) return false;
      const useCases = await read({ operation: "use-cases", selector: firstPage() }, "Initializing offline lab: admitted use cases…");
      if (!useCases) return false;
      const result = { capabilities, schema, catalogs, useCases };
      stage(() => {
        admitted.current = result; setAdmission(result);
        setMessage("Offline initialization complete. Choose an admitted catalog or use case.");
      });
      return true;
    });
  }
  useEffect(() => {
    const unsubscribe = client.subscribe(() => {
      // Refs invalidate render eligibility synchronously, before Promise handlers.
      expected.current.clear(); setFrames({});
    });
    void initialize();
    return () => { ++actionSerial.current; unsubscribe(); client.dispose(); fixture.dispose(); };
    // Initial-load mode only. No effect remount or mode bridge.
  }, []);
  useLayoutEffect(() => {
    const origin = focusOrigin.current;
    const unavailable = origin && (!origin.isConnected || "disabled" in origin && origin.disabled);
    const active = document.activeElement;
    if (pending && unavailable && (active === origin || active === document.body || active === cancelButton.current)) {
      focusRecoveryNeeded.current = true;
      (cancelButton.current ?? sessionHeading.current)?.focus();
    }
    if (!pending) restoreFocus();
  }, [pending, displayEpoch, frames, admission]);

  function cancel() {
    // Arm before invalidation removes pending controls. The layout effect
    // consumes this after the cancellation DOM commit, never before removal.
    cancelFocusReturn.current = true;
    focusRecoveryNeeded.current = true;
    ++actionSerial.current;
    const ticket = currentTicket.current;
    if (ticket) client.cancel(ticket);
    const next = invalidateDerived(currentIntent.current ?? undefined);
    changeContext(next);
    if (!admitted.current) resetChoices();
    pendingRef.current = false; setPending(""); currentTicket.current = null; currentIntent.current = null;
    setFailure(null); setMessage(admitted.current ? "Request cancelled. No previous result is shown." : "Initialization cancelled.");
  }
  const catalogCapability = admission?.catalogs.items.find(v => v.catalog_id === selection.catalog);
  const useCaseCapability = admission?.useCases.items.find(v => v.use_case_id === selection.useCase);
  const busy = Boolean(pending);
  const catalogView = get("catalog"), assignmentView = get("assignment"), bindingView = get("binding");
  const catalogPage = get("catalogs"), useCasePage = get("use-cases"), versionPage = get("versions");
  const summaryPage = get("record-history"), recordView = get("record");
  function canReadCatalog() { return Boolean(catalogCapability?.actions.includes("read") && versions?.items.some(item => item.catalog_id === selection.catalog && item.catalog_version === selection.version)); }
  function canReadUseCase() { return Boolean(useCaseCapability?.actions.includes("read")); }
  function canInspectCatalogHistory() { return Boolean(catalogCapability?.actions.includes("history") && versions?.items.some(item => item.catalog_id === selection.catalog && item.catalog_version === selection.version)); }
  function canInspectUseCaseHistory() { return Boolean(useCaseCapability?.actions.includes("history")); }
  function browseCatalog(catalogId: string) {
    setVersions(null); setSources([]); setCatalogBasis(null); setAssignmentBasis(null); clearRecord(); setDatasetOffer(null);
    const next = { ...selected.current, catalog: catalogId, version: "", source: "", record: "", assignment: null, binding: null, mode: "current", checkpoint: null };
    if (!catalogId) { changeContext(next); return; }
    if (!admitted.current?.catalogs.items.some(item => item.catalog_id === catalogId)) return;
    void action("Loading offered versions…", next, async (read, _handle, stage) => {
      const page = await read({ operation: "versions", catalog_id: catalogId, selector: firstPage() }, "Loading offered versions…");
      if (!page) return false;
      stage(() => { setVersions(page); setMessage("Choose an exact offered version. No version was selected."); });
      return true;
    });
  }
  function rememberCatalog(view: CatalogView) {
    const options = catalogSources(view).map(source => ({ value: text(source.id), label: `${text(source.description)} — ${text(source.id)}` }));
    setCatalogBasis(view);
    setSources(options);
  }
  function verifyOfferedCatalog(view: CatalogView, catalogId: string, version: string, historical = false) {
    const offered = versions?.items.find(item => item.catalog_id === catalogId && item.catalog_version === version);
    if (!offered || view.catalog.catalog_id !== catalogId || view.catalog.catalog_version !== version ||
      view.release !== null && !same(view.release, offered.release) ||
      !historical && !same(view.release, offered.release)) throw new Error("Inspection context changed.");
  }
  function readCatalog(version: string, stamp?: Stamp) {
    setSources([]); setCatalogBasis(null); setAssignmentBasis(null); clearRecord(); setDatasetOffer(null);
    const next = { ...selected.current, version, source: "", record: "", binding: null, mode: stamp ? "catalog-historical" : "catalog-current", checkpoint: stamp?.recorded_checkpoint ?? null };
    if (!version) { changeContext(next); return; }
    const offered = admitted.current?.catalogs.items.find(item => item.catalog_id === next.catalog);
    if (!versions?.items.some(item => item.catalog_id === next.catalog && item.catalog_version === version) ||
      !offered?.actions.includes(stamp ? "history" : "read")) {
      changeContext(next);
      setMessage("Current catalog inspection is not offered. Use explicitly offered History actions where available.");
      return;
    }
    void action("Loading catalog inspection…", next, async (read, _handle, stage) => {
      const view = await read({ operation: "catalog", catalog_id: next.catalog, catalog_version: version, selector: stamp ? checkpointSelector(stamp) : current }, "Loading catalog inspection…");
      if (!view) return false;
      verifyOfferedCatalog(view, next.catalog, version, Boolean(stamp));
      stage(() => { rememberCatalog(view); setMessage(stamp ? "Historical catalog inspection loaded." : "Current catalog inspection loaded."); });
      return true;
    });
  }
  function readAssignment(useCase: string, stamp?: Stamp) {
    setAssignmentBasis(null); clearRecord(); setDatasetOffer(null);
    const next = { ...selected.current, useCase, record: "", assignment: null, binding: null, mode: stamp ? "assignment-historical" : "assignment-current", checkpoint: stamp?.recorded_checkpoint ?? null };
    if (!useCase) { changeContext(next); return; }
    const offered = admitted.current?.useCases.items.find(item => item.use_case_id === useCase);
    if (!offered?.actions.includes(stamp ? "history" : "read")) {
      changeContext(next);
      setMessage("Current assignment inspection is not offered. Use explicitly offered History actions where available.");
      return;
    }
    void action("Loading assignment inspection…", next, async (read, _handle, stage) => {
      const view = await read({ operation: "assignment", use_case_id: useCase, selector: stamp ? checkpointSelector(stamp) : current }, "Loading assignment inspection…");
      if (!view) return false;
      stage(() => { if (!stamp) setAssignmentBasis(view); setMessage(stamp ? "Historical assignment inspection loaded." : "Current assignment inspection loaded."); });
      return true;
    });
  }
  function sourceChange(source: string) {
    ++actionSerial.current; pendingRef.current = false; setPending(""); currentTicket.current = null; currentIntent.current = null;
    clearRecord(); setDatasetOffer(null);
    changeContext({ ...selected.current, source, binding: null, record: "" }); setMessage("Source selection changed. Inspect binding explicitly.");
  }
  function bindingMatchesBasis() {
    const pin = assignmentBasis?.target, view = catalogBasis;
    return Boolean(canReadCatalog() && canReadUseCase() && pin && view?.release && selection.source && selection.useCase === assignmentBasis?.use_case_id &&
      selection.catalog === pin.catalog_id && selection.version === pin.catalog_version &&
      pin.catalog_uid === view.catalog_uid && same(view.release, { release_uid: pin.release_uid, release_hash: pin.release_hash, hash_domain: pin.hash_domain }));
  }
  async function bindingChain(read: Reader, s: Selection, stamp?: Stamp, target?: ExecutionPin): Promise<{
    binding: BindingView; catalog: CatalogView; assignment: AssignmentView;
  } | undefined> {
    const assignment = await read({ operation: "assignment", use_case_id: s.useCase, selector: stamp ? checkpointSelector(stamp) : current }, "Inspecting binding: assignment…");
    if (!assignment?.target) return undefined;
    const pin = assignment.target;
    if (pin.catalog_id !== s.catalog || pin.catalog_version !== s.version || pin.use_case_id !== s.useCase) throw new Error("Inspection context changed.");
    const catalog = await read({ operation: "catalog", catalog_id: s.catalog, catalog_version: s.version, selector: checkpointSelector(assignment.stamp) }, "Inspecting binding: exact catalog release…");
    if (!catalog) return undefined;
    verifyOfferedCatalog(catalog, s.catalog, s.version, true);
    if (!catalog.release || catalog.catalog_uid !== pin.catalog_uid ||
      !same(catalog.release, { release_uid: pin.release_uid, release_hash: pin.release_hash, hash_domain: pin.hash_domain })) throw new Error("Inspection context changed.");
    const declaration = catalogSources(catalog).find(source => source.id === s.source);
    if (!declaration) throw new Error("Inspection context changed.");
    const binding = await read({ operation: "binding", use_case_id: s.useCase, source_id: s.source, selector: checkpointSelector(assignment.stamp) }, "Inspecting binding: source binding…");
    if (!binding) return undefined;
    if (binding.use_case_uid !== assignment.use_case_uid || binding.source_id !== s.source) throw new Error("Inspection context changed.");
    if (binding.target) {
      const actual = binding.target.bound_dataset.source;
      if (!same(pin, binding.target.catalog_pin) || actual.source_id !== s.source ||
        !same(actual.snapshot, declaration.snapshot) || actual.dataset_version !== declaration.dataset_version || actual.calculation_version !== declaration.calculation_version ||
        target && !same(target, binding.target)) throw new Error("Inspection context changed.");
    } else if (target) throw new Error("Inspection context changed.");
    return { binding, catalog, assignment };
  }
  function inspectBinding(stamp?: Stamp, target?: ExecutionPin) {
    if (stamp ? !canInspectCatalogHistory() || !canInspectUseCaseHistory() : !canReadCatalog() || !canReadUseCase()) return;
    clearRecord(); if (!target) setDatasetOffer(null);
    const next = { ...selected.current, record: "", mode: stamp ? "binding-historical" : "binding-current", checkpoint: stamp?.recorded_checkpoint ?? null, binding: target ?? null };
    void action("Inspecting source binding…", next, async (read, _handle, stage) => {
      const result = await bindingChain(read, next, stamp, target);
      if (!result) { setMessage("Binding unavailable for inspection."); return false; }
      stage(() => {
        rememberCatalog(result.catalog);
        if (!stamp) setAssignmentBasis(result.assignment);
        if (target && result.binding.target) setDatasetOffer(result.binding.target);
        setMessage("Source binding inspected. Inspection metadata only — no execution permission.");
      });
      return true;
    }, false, stamp ? "historical" : "current");
  }
  function historyIntent(operation: HistoryOperation, selector: PageSelector, s = selected.current): ReadIntent & { operation: HistoryOperation } {
    if (operation === "catalog-history") return { operation, catalog_id: s.catalog, catalog_version: s.version, selector };
    if (operation === "assignment-history") return { operation, use_case_id: s.useCase, selector };
    return { operation, use_case_id: s.useCase, source_id: s.source, selector };
  }
  function loadHistory(operation: HistoryOperation, page?: Results[HistoryOperation], continuation = false) {
    if (operation === "catalog-history" ? !canInspectCatalogHistory() : !canInspectUseCaseHistory()) return;
    const selector: PageSelector = continuation && page?.next_cursor ? { kind: "continue", cursor: page.next_cursor } : firstPage();
    const next = { ...selected.current, mode: operation, checkpoint: null, record: "" };
    clearRecord();
    void action(`Loading ${operation.replaceAll("-", " ")}…`, next, async (read, _handle, stage) => {
      const result = await read(historyIntent(operation, selector, next), `Loading ${operation.replaceAll("-", " ")}…`);
      if (!result) return false;
      stage(() => setMessage(result.items.length ? "History page loaded. Choose an inspection action explicitly." : "No admitted history events in this page."));
      return true;
    }, continuation);
  }
  function browsePage(operation: "catalogs" | "use-cases" | "versions", continuation = false) {
    const page = operation === "catalogs" ? catalogPage : operation === "use-cases" ? useCasePage : versionPage;
    const selector: PageSelector = continuation && page?.next_cursor ? { kind: "continue", cursor: page.next_cursor } : firstPage();
    const old = selected.current;
    const next = operation === "catalogs" ? { ...old, catalog: "", version: "", source: "", record: "", binding: null } :
      operation === "use-cases" ? { ...old, useCase: "", record: "", assignment: null, binding: null } : { ...old, version: "", source: "", record: "", binding: null };
    if (!continuation) {
      clearRecord(); setDatasetOffer(null);
      if (operation !== "use-cases") { setSources([]); setCatalogBasis(null); if (operation === "catalogs") setVersions(null); }
      else setAssignmentBasis(null);
    }
    void action(`Loading ${operation} page…`, continuation ? old : next, async (read, _handle, stage) => {
      const result = operation === "versions" ?
        await read({ operation, catalog_id: old.catalog, selector }, "Loading versions page…") :
        await read({ operation, selector }, `Loading ${operation} page…`);
      if (!result) return false;
      const previous = admitted.current; if (!previous) return false;
      stage(() => {
        if (operation === "versions") { setVersions(result as Results["versions"]); setChoice({ ...selected.current, version: "", source: "", record: "" }); setSources([]); setCatalogBasis(null); setAssignmentBasis(null); }
        else {
          const updated = operation === "catalogs" ? { ...previous, catalogs: result as Results["catalogs"] } : { ...previous, useCases: result as Results["use-cases"] };
          admitted.current = updated; setAdmission(updated);
          if (operation === "catalogs") { setChoice({ ...selected.current, catalog: "", version: "", source: "", record: "" }); setVersions(null); setSources([]); setCatalogBasis(null); setAssignmentBasis(null); }
          else { setChoice({ ...selected.current, useCase: "", assignment: null, binding: null, record: "" }); setAssignmentBasis(null); }
        }
        clearRecord(); setDatasetOffer(null); setMessage("Page replaced. Choose an offered handle explicitly.");
      });
      return true;
    }, continuation);
  }
  function offeredCatalogPin(pin: CatalogPin) {
    return Boolean(admission?.catalogs.items.some(v => v.catalog_id === pin.catalog_id && v.actions.includes("history")) &&
      selection.catalog === pin.catalog_id && versions?.items.some(v => v.catalog_version === pin.catalog_version));
  }
  function inspectCatalogPin(pin: CatalogPin, stamp: Stamp) {
    if (!offeredCatalogPin(pin)) return;
    const next = { ...selected.current, catalog: pin.catalog_id, version: pin.catalog_version, mode: "catalog-historical",
      generation: stamp.store_generation, checkpoint: stamp.recorded_checkpoint, source: "", record: "", assignment: pin, binding: null };
    setSources([]); clearRecord(); setDatasetOffer(null);
    void action("Inspecting catalog reference…", next, async (read, _handle, stage) => {
      const view = await read({ operation: "catalog", catalog_id: pin.catalog_id, catalog_version: pin.catalog_version, selector: checkpointSelector(stamp) }, "Inspecting catalog reference…");
      if (!view) return false;
      verifyOfferedCatalog(view, pin.catalog_id, pin.catalog_version, true);
      if (view.catalog_uid !== pin.catalog_uid || !view.release || view.release.release_uid !== pin.release_uid ||
        view.release.release_hash !== pin.release_hash || view.release.hash_domain !== pin.hash_domain) throw new Error("Inspection context changed.");
      stage(() => { rememberCatalog(view); setMessage("Catalog reference inspected at its declared checkpoint."); });
      return true;
    });
  }
  function recordHistory(reference: RecordReference, continuation = false) {
    const next = { ...selected.current, record: reference.record_uid, revision: null, recordCheckpoint: null,
      recordMode: "" as const, dataset: "", instant: "", mode: "record-history" };
    setRecordRef(reference); setRevisions([]);
    const selector: PageSelector = continuation && summaryPage?.next_cursor ? { kind: "continue", cursor: summaryPage.next_cursor } : firstPage();
    void action("Loading record history…", continuation ? selected.current : next, async (read, _handle, stage) => {
      const page = await read({ operation: "record-history", record_uid: reference.record_uid, selector }, "Loading record history…");
      if (!page) return false;
      stage(() => { setRevisions(page.items); setMessage(page.items.length ? "Choose an offered record revision and complete selector." : "No admitted record revisions in this page."); });
      return true;
    }, continuation);
  }
  function recordEdit(patch: Partial<Selection>) {
    const next = { ...selected.current, ...patch };
    ++actionSerial.current; pendingRef.current = false; setPending(""); currentTicket.current = null; currentIntent.current = null;
    try { changeContext(next); setMessage("Record selector changed. Inspect explicitly."); }
    catch {
      client.resetSession(); resetChoices(); activeKey.current = canonical(EMPTY);
      setControlError("Offline inspection control unavailable."); setMessage("");
    }
  }
  const chosenRevision = revisions.find(v => v.record_revision === selection.revision && v.change_seq === selection.recordCheckpoint);
  const instantValid = validInstant(selection.instant);
  const instantInRange = Boolean(instantValid && chosenRevision?.effective_ranges.some(range => compareInstants(selection.instant, range.from) >= 0 && (range.to === null || compareInstants(selection.instant, range.to) < 0)));
  const datasetMatchesContext = Boolean(datasetOffer && datasetOffer.catalog_pin.catalog_id === selection.catalog && datasetOffer.catalog_pin.catalog_version === selection.version &&
    datasetOffer.catalog_pin.use_case_id === selection.useCase && datasetOffer.bound_dataset.source.source_id === selection.source);
  const completeRecord = recordRef && chosenRevision && selection.recordMode && instantInRange &&
    (selection.recordMode === "timeline" || datasetMatchesContext && selection.dataset === datasetOffer?.bound_dataset.dataset_uid);
  function inspectRecord() {
    if (!completeRecord || !recordRef || !chosenRevision || !admitted.current) return;
    const reference = recordRef, summary = chosenRevision, dataset = datasetOffer, s = selected.current;
    const generation = admitted.current.capabilities.stamp.store_generation;
    void action("Loading record inspection…", { ...s, generation }, async (read, _handle, stage) => {
      const base = { store_generation: generation, checkpoint: summary.change_seq, effective_at: s.instant };
      const selector = s.recordMode === "dataset" && dataset ?
        { kind: "dataset" as const, ...base, dataset_uid: dataset.bound_dataset.dataset_uid, dataset_manifest_hash: dataset.bound_dataset.dataset_manifest_hash } :
        { kind: "timeline" as const, ...base };
      const view = await read({ operation: "record", record_uid: reference.record_uid, selector }, "Loading record inspection…");
      if (!view) return false;
      if (view.record_revision !== summary.record_revision || reference.record_revision !== view.record_revision ||
        reference.segment_no !== null && reference.segment_no !== view.segment?.segment_no) throw new Error("Inspection context changed.");
      if (dataset && s.recordMode === "dataset") {
        const d = dataset.bound_dataset, actual = view.selected_dataset;
        if (!actual || actual.source_uid !== d.source.source_uid || actual.snapshot_uid !== d.snapshot_uid || actual.snapshot_manifest_hash !== d.snapshot_manifest_hash ||
          actual.snapshot_as_of_date !== d.source.snapshot.value || actual.dataset_version !== d.source.dataset_version ||
          actual.calculation_version !== d.source.calculation_version || view.release.release_uid !== dataset.catalog_pin.release_uid ||
          view.release.release_hash !== dataset.catalog_pin.release_hash) throw new Error("Inspection context changed.");
      }
      stage(() => setMessage("Read-only synthetic record inspection loaded. This is not an executed I4 answer."));
      return true;
    });
  }
  function target(target: TargetRef | null, role: string, stamp: Stamp, available = true): ReactNode {
    if (!target) return <p>{role}: No target supplied.</p>;
    const catalogPin = target.kind === "catalog-pin" ? target.pin : target.kind === "execution-pin" ? target.pin.catalog_pin : null;
    const offered = catalogPin ? offeredCatalogPin(catalogPin) : true;
    const executableRef = target.kind === "execution-pin" && offered && selection.useCase === target.pin.catalog_pin.use_case_id &&
      selection.source === target.pin.bound_dataset.source.source_id;
    return <div className="i5-reference">
      <p><strong>{role}: {target.kind}</strong></p><Provenance label={`${role} reference details`} value={toJson(target)} />
      {target.kind === "record" && <button type="button" disabled={busy || !available} onClick={() => recordHistory(target)}>Inspect record history</button>}
      {target.kind === "catalog-pin" && <button type="button" disabled={busy || !available || !offered} onClick={() => inspectCatalogPin(target.pin, stamp)}>Inspect catalog reference</button>}
      {target.kind === "execution-pin" && <button type="button" disabled={busy || !available || !executableRef} onClick={() => inspectBinding(stamp, target.pin)}>Inspect binding reference</button>}
      {(!offered || target.kind === "execution-pin" && !executableRef) && <p>Reference unavailable for inspection with the currently offered handles.</p>}
      {!available && <p>Unavailable reference; no payload action is available.</p>}
    </div>;
  }
  function historyPanel(operation: HistoryOperation) {
    const page = get(operation);
    const label = operation === "catalog-history" ? "Catalog" : operation === "assignment-history" ? "Assignment" : "Binding";
    const permitted = operation === "catalog-history" ? canInspectCatalogHistory() :
      canInspectUseCaseHistory() && (operation !== "binding-history" || Boolean(selection.source));
    if (selection.mode !== operation && !page) return null;
    return <section className="i5-panel" aria-label={`${label} history`} key={`${operation}-${displayEpoch}`}>
      <h2>{label} history</h2><p>History inspection — inspection only</p>
      {page && <><Coverage value={page} />{page.items.length === 0 && <p>No admitted history events in this page. Coverage: {page.history_completeness}{page.history_completeness === "complete" ? " for this admitted query." : "."}</p>}
        <ol className="i5-events">{page.items.map((event: HistoryEvent) => {
          const stamp = { store_generation: page.stamp.store_generation, recorded_checkpoint: event.change_seq };
          return <li key={event.change_ref}><article>
            <h3>{event.action} — revision {event.revision}</h3>
            <dl><dt>Content revision</dt><dd>{event.content_revision ?? "Unknown"}</dd><dt>Recorded time</dt><dd>{event.recorded_at}</dd>
              <dt>Recorded checkpoint</dt><dd>{event.change_seq}</dd><dt>Origin</dt><dd>{event.origin}</dd>
              <dt>Actor</dt><dd>{event.actor_ref ?? "Unknown / not supplied"}</dd><dt>Availability</dt><dd>{event.availability}</dd>
              <dt>Event coverage</dt><dd>{event.history_completeness}</dd><dt>Change reference</dt><dd>{event.change_ref}</dd></dl>
            {target(event.prior_target, "Prior target", stamp, event.availability === "available")}
            {target(event.new_target, "New target", stamp, event.availability === "available")}
            <button type="button" disabled={busy || event.availability !== "available"} onClick={() => {
              if (operation === "catalog-history") readCatalog(selection.version, stamp);
              else if (operation === "assignment-history") readAssignment(selection.useCase, stamp);
              else inspectBinding(stamp);
            }}>Inspect {label.toLowerCase()} at checkpoint</button>
          </article></li>;
        })}</ol></>}
      <PageControls resource={`${label.toLowerCase()} history`} page={page} pending={busy} disabled={!permitted}
        onFirst={() => loadHistory(operation)} onNext={() => loadHistory(operation, page, true)} />
      <button type="button" className="secondary" onClick={() => {
        if (operation === "catalog-history") readCatalog(selection.version);
        else if (operation === "assignment-history") readAssignment(selection.useCase);
        else inspectBinding();
      }} disabled={busy || (operation === "catalog-history" ? !canReadCatalog() : !canReadUseCase() || operation === "binding-history" && !canReadCatalog())}>Current inspection</button>
    </section>;
  }
  return <main className="i5-workspace">
    <header><p className="i5-brand">QUARTERMASTER / SEMANTIC WORKSPACE</p><h1>Offline I5 inspection</h1><p>Offline fixture lab</p></header>
    <div className="i5-warning"><strong>Offline synthetic fixture — not authenticated / no live connection</strong><p>Read-only synthetic inspection. No sign-in, execution or writes.</p></div>
    <section className="i5-session" aria-labelledby="i5-session-title">
      <h2 id="i5-session-title" ref={sessionHeading} tabIndex={-1}>Offline session: {admission ? "ready" : pending ? "initializing" : "unavailable"}</h2>
      <p role="status" aria-live="polite" aria-atomic="true">{message}</p>
      <p className="i5-meta" aria-busy={busy}>{pending || (admission ? "Offline lab ready." : "No initialized inspection session.")}</p>
      <div className="i5-actions">
        <button type="button" disabled={busy} onClick={() => void initialize(true)}>Reinitialize offline lab</button>
        {busy && <button type="button" ref={cancelButton} onClick={cancel}>Cancel pending request</button>}
      </div>
      {failure && failureHeading(failure) && <div className="i5-error"><p role="alert">{failureHeading(failure)}</p>
        {failure.kind === "service-error" && <>
          {failure.error.detail && <div><p>Coverage: {failure.error.detail.history_completeness}</p>
            {failure.error.detail.gaps.map((gap, index) => <p key={index}>Gap: {gap.code}; revisions {gap.from_revision ?? "Unknown"}–{gap.to_revision ?? "Unknown"}</p>)}
            {failure.error.detail.stub && <Provenance label="Admitted unavailable stub" value={toJson(failure.error.detail.stub)} />}</div>}
          {failure.error.issues_truncated && <p>Additional issues were not supplied.</p>}
          <Provenance label="Failure details" value={toJson(failure.error)} />
        </>}</div>}
      {controlError && <p className="i5-error" role="alert">{controlError}</p>}
      {admission && <Provenance key={`initialization-${displayEpoch}`} label="Initialization details — fixture declarations" value={toJson({
        capabilities: admission.capabilities,
        catalog_page_stamp: admission.catalogs.stamp, use_case_page_stamp: admission.useCases.stamp, schema: admission.schema,
      })} />}
    </section>
    {admission && <div className="i5-lanes">
      <section className="i5-panel" aria-labelledby="i5-catalog-title">
        <h2 id="i5-catalog-title" tabIndex={-1}>Catalog inspection</h2>
        <Select id="i5-catalog" label="Catalog" value={selection.catalog} placeholder="Choose a catalog"
          options={admission.catalogs.items.map(v => ({ value: v.catalog_id, label: `${v.name} — ${v.catalog_id}` }))} onChange={browseCatalog} />
        {!admission.catalogs.items.length && <p>No admitted catalogs in this fixture page.</p>}
        <Coverage value={admission.catalogs} />
        <PageControls resource="catalog" page={catalogPage} pending={busy} onFirst={() => browsePage("catalogs")} onNext={() => browsePage("catalogs", true)} />
        <Select id="i5-version" label="Version" value={selection.version} placeholder="Choose a version" disabled={!selection.catalog || !versions}
          hint="Choose an admitted catalog, then an exact offered version."
          options={versions?.items.map(v => ({ value: v.catalog_version, label: `${v.catalog_version} — ${v.state}` })) ?? []} onChange={value => readCatalog(value)} />
        {versions && <><Coverage value={versions} />{!versions.items.length && <p>No admitted versions in this fixture page. No version was selected.</p>}</>}
        <PageControls resource="version" page={versionPage} pending={busy} disabled={!selection.catalog} onFirst={() => browsePage("versions")} onNext={() => browsePage("versions", true)} />
        <div className="i5-actions">
          <button type="button" className="secondary" aria-pressed={selection.mode === "catalog-current"} aria-controls="i5-catalog-view" disabled={busy || !canReadCatalog()} onClick={() => readCatalog(selection.version)}>Current inspection</button>
          <button type="button" className="secondary" aria-pressed={selection.mode === "catalog-history"} aria-controls="i5-catalog-history-region"
            disabled={busy || !canInspectCatalogHistory()} onClick={() => loadHistory("catalog-history")}>History</button>
        </div>
        <div id="i5-catalog-view" key={`catalog-${displayEpoch}`} aria-busy={busy && pending.includes("catalog")}>
          {catalogView && <><h3>{frames.catalog?.inspection === "historical" ? "Historical inspection" : "Current inspection"}</h3>
            <h3>{text(catalogView.catalog.name)}</h3><p>{text(catalogView.catalog.description)}</p>
            <dl><dt>Semantic version</dt><dd>{text(catalogView.catalog.catalog_version)}</dd><dt>Aggregate/workflow revision</dt><dd>{catalogView.revision}</dd>
              <dt>Content revision</dt><dd>{catalogView.content_revision ?? "Unknown"}</dd><dt>At inspected checkpoint</dt><dd>{catalogView.state}</dd>
              <dt>Current state</dt><dd>{catalogView.current_state}</dd></dl>
            <Coverage value={catalogView} /><Provenance value={toJson({ catalog_uid: catalogView.catalog_uid, version_uid: catalogView.version_uid, document_hash: catalogView.document_hash, release: catalogView.release })} />
            <p>Declarations, not approval or permission.</p><BoundedData label="Catalog document" value={catalogView.catalog} />
          </>}
        </div>
        <Select id="i5-source" label="Source" value={selection.source} placeholder="Choose a source" disabled={!sources.length}
          hint="Choose a source from the explicitly inspected catalog. No source is selected automatically." options={sources} onChange={sourceChange} />
      </section>
      <section className="i5-panel" aria-labelledby="i5-use-case-title">
        <h2 id="i5-use-case-title" tabIndex={-1}>Use-case inspection</h2>
        <Select id="i5-use-case" label="Use case" value={selection.useCase} placeholder="Choose a use case"
          options={admission.useCases.items.map(v => ({ value: v.use_case_id, label: `${v.name} — ${v.use_case_id}` }))} onChange={value => readAssignment(value)} />
        {!admission.useCases.items.length && <p>No admitted use cases in this fixture page.</p>}
        <Coverage value={admission.useCases} />
        <PageControls resource="use-case" page={useCasePage} pending={busy} onFirst={() => browsePage("use-cases")} onNext={() => browsePage("use-cases", true)} />
        <div className="i5-actions">
          <button type="button" className="secondary" aria-pressed={selection.mode === "assignment-current"} aria-controls="i5-assignment-view" disabled={busy || !canReadUseCase()} onClick={() => readAssignment(selection.useCase)}>Current inspection</button>
          <button type="button" className="secondary" aria-pressed={selection.mode === "assignment-history"} aria-controls="i5-assignment-history-region"
            disabled={busy || !canInspectUseCaseHistory()} onClick={() => loadHistory("assignment-history")}>History</button>
        </div>
        {!selection.useCase && <p>Choose an admitted use case.</p>}
        <div id="i5-assignment-view" key={`assignment-${displayEpoch}`}>
          {assignmentView && <><h3>{frames.assignment?.inspection === "historical" ? "Historical assignment inspection" : "Current assignment inspection"}</h3>
            <dl><dt>Assignment revision</dt><dd>{assignmentView.assignment_revision}</dd><dt>At inspected checkpoint</dt><dd>{assignmentView.state}</dd><dt>Current state</dt><dd>{assignmentView.current_state}</dd></dl>
            <Coverage value={assignmentView} />
            {assignmentView.target ? target({ kind: "catalog-pin", pin: assignmentView.target }, "Target", assignmentView.stamp) : <p>Unassigned. No catalog target is declared.</p>}
            <Provenance value={toJson(assignmentView)} />
          </>}
        </div>
        <section aria-labelledby="i5-binding-title">
          <h3 id="i5-binding-title">Source binding</h3><p>Selected source: {selection.source || "No source selected"}</p>
          <p>Inspection metadata only — no execution permission.</p>
          {!bindingMatchesBasis() && <p>Inspect the exact catalog release declared by the current assignment before inspecting this source binding.</p>}
          <div className="i5-actions">
            <button type="button" disabled={busy || !bindingMatchesBasis()} onClick={() => inspectBinding()}>Inspect binding</button>
            <button type="button" className="secondary" aria-controls="i5-binding-view" aria-pressed={selection.mode === "binding-current"} disabled={busy || !bindingMatchesBasis()} onClick={() => inspectBinding()}>Current inspection</button>
            <button type="button" className="secondary" aria-controls="i5-binding-history-region" aria-pressed={selection.mode === "binding-history"}
              disabled={busy || !bindingView || !selection.source || !useCaseCapability?.actions.includes("history")} onClick={() => loadHistory("binding-history")}>History</button>
          </div>
          <div id="i5-binding-view" key={`binding-${displayEpoch}`}>{bindingView && <>
            <h3>{frames.binding?.inspection === "historical" ? "Historical binding inspection" : "Current binding inspection"}</h3>
            <dl><dt>Binding revision</dt><dd>{bindingView.binding_revision}</dd><dt>At inspected checkpoint</dt><dd>{bindingView.state}</dd><dt>Current state</dt><dd>{bindingView.current_state}</dd></dl>
            {!bindingView.target && <p>{bindingView.state === "unbound" ? "Unbound. No dataset target is declared." : "Binding unavailable for inspection."}</p>}
            <Coverage value={bindingView} /><p>Snapshot date is a declared source date, not an effective instant.</p><Provenance value={toJson(bindingView)} />
          </>}</div>
        </section>
      </section>
    </div>}
    <div id="i5-catalog-history-region">{historyPanel("catalog-history")}</div>
    <div id="i5-assignment-history-region">{historyPanel("assignment-history")}</div>
    <div id="i5-binding-history-region">{historyPanel("binding-history")}</div>
    {admission && recordRef && <section className="i5-panel" aria-labelledby="i5-record-title">
      <h2 id="i5-record-title" tabIndex={-1}>Record inspection — synthetic I1 group only</h2>
      <p>Offered reference: {recordRef.record_uid} / revision {recordRef.record_revision} / stored segment {recordRef.segment_no ?? "Unknown"}</p>
      {summaryPage && <Coverage value={summaryPage} />}
      <Select id="i5-record-revision" label="Record revision / checkpoint" value={selection.revision === null ? "" : `${selection.revision}/${selection.recordCheckpoint}`}
        placeholder="Choose a revision / checkpoint" disabled={busy || !revisions.length}
        options={revisions.map(v => ({ value: `${v.record_revision}/${v.change_seq}`, label: `Revision ${v.record_revision} / checkpoint ${v.change_seq}` }))}
        onChange={value => {
          const offered = revisions.find(v => `${v.record_revision}/${v.change_seq}` === value);
          recordEdit({ revision: offered?.record_revision ?? null, recordCheckpoint: offered?.change_seq ?? null, instant: "", dataset: "", recordMode: "" });
        }} />
      {chosenRevision && <div key={`ranges-${displayEpoch}`}><p>Recorded time: {chosenRevision.recorded_at} · Origin: {chosenRevision.origin} · Content hash: {chosenRevision.content_hash ?? "Unknown"} · Coverage: {chosenRevision.history_completeness}</p>
        <p>Effective ranges are half-open [from, to); null to is open-ended.</p>
        {!chosenRevision.effective_ranges.length && <p>No effective range is offered for this revision.</p>}
        <BoundedData label="Effective ranges" value={toJson(chosenRevision.effective_ranges)} /></div>}
      <fieldset disabled={busy || !chosenRevision}><legend>Record inspection mode — required</legend>
        <label><input type="radio" name="i5-record-mode" checked={selection.recordMode === "timeline"} onChange={() => recordEdit({ recordMode: "timeline", dataset: "" })} /> Timeline</label>
        <label><input type="radio" name="i5-record-mode" checked={selection.recordMode === "dataset"} disabled={!datasetMatchesContext} onChange={() => recordEdit({ recordMode: "dataset", dataset: "" })} /> Exact dataset</label>
      </fieldset>
      <Select id="i5-dataset" label="Dataset" value={selection.dataset} placeholder="Choose an inspected dataset reference" disabled={busy || selection.recordMode !== "dataset" || !datasetMatchesContext}
        options={datasetOffer && datasetMatchesContext ? [{ value: datasetOffer.bound_dataset.dataset_uid, label: `${datasetOffer.bound_dataset.dataset_uid} — ${datasetOffer.bound_dataset.dataset_manifest_hash}` }] : []}
        onChange={dataset => recordEdit({ dataset })} />
      {!datasetMatchesContext && <p>No independently inspected matching dataset reference is available. Timeline inspection still requires an explicit checkpoint and effective instant.</p>}
      <div className="i5-field"><label htmlFor="i5-effective">Effective instant (UTC) — required</label>
        <input id="i5-effective" type="text" value={selection.instant} disabled={busy || !chosenRevision} aria-invalid={Boolean(selection.instant && !instantInRange)}
          aria-describedby="i5-effective-hint i5-effective-error" onChange={event => recordEdit({ instant: event.target.value })} />
        <p id="i5-effective-hint">Example format: YYYY-MM-DDTHH:mm:ss[.fraction]Z; no value selected. Preserve 0–7 fractional digits.</p>
        <p id="i5-effective-error">{selection.instant ? !instantValid ? "Enter a complete UTC instant with Z." : !instantInRange ? "Enter an instant within a supplied effective range." : "" : "Enter a complete UTC instant with Z."}</p>
      </div>
      <button type="button" disabled={busy || !completeRecord} onClick={inspectRecord}>Inspect record</button>
      {!completeRecord && <p>Choose a revision, inspection mode and complete effective instant. Exact dataset additionally requires its inspected matching pair.</p>}
      <PageControls resource="record history" page={summaryPage} pending={busy} onFirst={() => recordHistory(recordRef)} onNext={() => recordHistory(recordRef, true)} />
      {recordView && <div key={`record-${displayEpoch}`}><h3>Read-only record inspection</h3>
        <dl><dt>Record kind</dt><dd>{recordView.record_kind}</dd><dt>Record revision</dt><dd>{recordView.record_revision}</dd>
          <dt>Historical availability</dt><dd>{recordView.historical_availability}</dd><dt>Release at inspected checkpoint</dt><dd>{recordView.release_state_at_checkpoint}</dd>
          <dt>Current release state</dt><dd>{recordView.current_release_state}</dd><dt>Stored segment number</dt><dd>{recordView.segment?.segment_no}</dd>
          <dt>Selected effective instant</dt><dd>{selection.instant}</dd></dl>
        <Coverage value={recordView} /><p>{recordView.selected_dataset ? "Exact dataset inspection — not execution." : "Timeline inspection — no exact dataset selected."}</p>
        {recordView.segment?.operation === "tombstone" ? <p>Tombstoned at the inspected checkpoint. No payload is supplied.</p> :
          recordView.segment?.payload && <BoundedData label="Payload" value={recordView.segment.payload} />}
        <Provenance value={toJson({ ...recordView, segment: recordView.segment ? { ...recordView.segment, payload: "See admitted payload disclosure." } : null })} />
        <p>Endpoint and input-link references are inert provenance, not navigation targets. Quantity 2/3 is inspected fixture data, not an executed I4 answer.</p>
      </div>}
    </section>}
  </main>;
}
