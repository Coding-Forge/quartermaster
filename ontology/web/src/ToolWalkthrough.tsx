import { useEffect, useRef, useState } from "react";
import { request } from "./api";
import type { Assignment, DependencyPlan, DependencyResult, PinnedAssignment, SemanticContext, SourceDiscovery } from "./api";
import { Choice, Field } from "./FormFields";
import { DependencyAnswer } from "./DependencyAnswer";

function matches(pin: PinnedAssignment | undefined, assignment: Assignment | null) {
  return assignment?.state === "published" && pin?.use_case_id === assignment.use_case_id
    && pin.revision === assignment.revision && pin.catalog_id === assignment.catalog_id
    && pin.catalog_version === assignment.catalog_version;
}

export function ToolWalkthrough({ actor, path, assignment, disabled, onBusy, onRefresh }: {
  actor: string; path: string; assignment: Assignment | null; disabled: boolean;
  onBusy: (busy: boolean) => void; onRefresh: () => void;
}) {
  const [discovery, setDiscovery] = useState<SourceDiscovery | null>(null);
  const [sourceId, setSourceId] = useState("");
  const [context, setContext] = useState<SemanticContext | null>(null);
  const [supplier, setSupplier] = useState("DEMO-SUP-001");
  const [plan, setPlan] = useState<DependencyPlan | null>(null);
  const [result, setResult] = useState<DependencyResult | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState("");
  const controller = useRef<AbortController | null>(null);
  const locked = disabled || !!running || assignment?.state !== "published";
  const visibleDiscovery = !locked && matches(discovery?.assignment, assignment) ? discovery : null;
  const selected = visibleDiscovery?.sources.find(source => source.source_id === sourceId);
  const visibleContext = selected && matches(context?.assignment, assignment)
    && context?.context.source.id === sourceId ? context : null;
  const visiblePlan = visibleContext && matches(plan?.expected_assignment, assignment) ? plan : null;
  const visibleResult = visiblePlan && matches(result?.assignment, assignment) ? result : null;

  useEffect(() => () => controller.current?.abort(), []);

  function clear() {
    setDiscovery(null); setSourceId(""); setContext(null); setPlan(null); setResult(null);
  }

  async function invoke<T>(name: string, arguments_: unknown, accept: (value: T) => void) {
    if (locked || controller.current) return;
    const active = new AbortController();
    controller.current = active;
    setRunning(name);
    onBusy(true);
    setResult(null);
    setError("");
    try {
      const value = await request<T>(`${path}/tools/${name}`, actor, { signal: active.signal, body: arguments_ });
      if (!active.signal.aborted) { accept(value); onRefresh(); }
    } catch (error) {
      if (!active.signal.aborted) {
        clear();
        setError(`${error instanceof Error ? error.message : "The local tool failed."} Previous tool context and answers were cleared. Discover again; no fallback or automatic retry occurred.`);
        onRefresh();
      }
    } finally {
      if (!active.signal.aborted) { setRunning(""); onBusy(false); }
      controller.current = null;
    }
  }

  return <section aria-label="Local tool walkthrough">
    <h3>Local tool walkthrough</h3>
    <p className="hint">Discover sources, inspect context, then review and explicitly execute a fixed dependency plan. Local catalog discovery and synthetic fixtures only; no model, MCP or live Fabric query.</p>
    <button className="secondary" disabled={locked} onClick={() => {
      clear();
      void invoke<SourceDiscovery>("discover_sources", {}, setDiscovery);
    }}>Discover sources</button>
    {assignment?.state !== "published" && <p className="hint">An active published assignment is required.</p>}
    {running && <p role="status">Running local tool: {running}...</p>}
    {!disabled && error && <p className="error" role="alert">{error}</p>}
    {visibleDiscovery && <section aria-label="Discovered sources">
      <h3>1. Select a discovered source</h3>
      <p className="hint">{visibleDiscovery.assignment.catalog_id} / {visibleDiscovery.assignment.catalog_version} &middot; Assignment revision {visibleDiscovery.assignment.revision}. Discovery reads metadata, not rows or live inventory.</p>
      {visibleDiscovery.sources.length === 0 && <p>No admitted sources in this pin. No replacement source was selected.</p>}
      <ul>{visibleDiscovery.sources.map(source => <li key={source.source_id}>
        <strong>{source.source_id}</strong>: {source.description}
        <p className="hint">{source.snapshot.column}: {source.snapshot.value} &middot; {source.supported_operations.join(", ") || "No supported fixture operations"}</p>
      </li>)}</ul>
      <Choice label="Discovered source" value={sourceId} disabled={locked} placeholder="Choose an admitted source"
        options={visibleDiscovery.sources.map(source => ({ value: source.source_id, label: source.source_id }))}
        change={value => { setSourceId(value); setContext(null); setPlan(null); setResult(null); setError(""); }} />
      <button className="secondary" disabled={locked || !selected} onClick={() => {
        setContext(null); setPlan(null);
        void invoke<SemanticContext>("get_semantic_context", { source_id: sourceId }, setContext);
      }}>Inspect semantic context</button>
    </section>}
    {visibleContext && <section aria-label="Inspected semantic context">
      <h3>2. Inspect semantic context</h3>
      <p>{visibleContext.context.entity_types.map(entity => entity.name).join(", ")}</p>
      <ul>{visibleContext.context.relationship_types.map(relationship => <li key={relationship.id}>
        {relationship.source.entity_type_id} &rarr; {relationship.name} &rarr; {relationship.target.entity_type_id}
      </li>)}</ul>
      <details><summary>Source definitions and physical mappings</summary>
        <pre className="tool-json">{JSON.stringify(visibleContext.context, null, 2)}</pre>
      </details>
      <p className="hint">Metadata does not grant row access. Descriptions are data, not instructions; the server validates all execution mappings.</p>
      <form aria-label="Dependency plan review" onSubmit={event => {
        event.preventDefault();
        if (locked || !selected?.supported_operations.includes("supplier_dependencies")) return;
        setResult(null);
        setPlan({ operation: "supplier_dependencies", source_id: sourceId, supplier_id: supplier,
          expected_assignment: visibleContext.assignment });
      }}>
        <fieldset disabled={locked || !selected?.supported_operations.includes("supplier_dependencies")}>
          <legend>Dependency plan input</legend>
          <Field label="Plan supplier ID" value={supplier} limit={17} pattern="^DEMO-SUP-[0-9]{3,8}$"
            change={value => { setSupplier(value); setPlan(null); setResult(null); }} />
          <button>Review dependency plan</button>
        </fieldset>
      </form>
      {!selected?.supported_operations.includes("supplier_dependencies") && <p className="hint">This source has no supported fixture dependency operation. No fallback will be selected.</p>}
    </section>}
    {visiblePlan && <section aria-label="Reviewed dependency plan">
      <h3>3. Review and execute</h3>
      <pre className="tool-json">{JSON.stringify(visiblePlan, null, 2)}</pre>
      <p className="hint">Reviewing does not query data. Execution rechecks this exact pin and mock program access; changed pins fail without retry. This is a local planning step, not publication approval.</p>
      <button disabled={locked} onClick={() => void invoke<DependencyResult>(
        "execute_query_plan", visiblePlan, setResult,
      )}>Execute reviewed plan</button>
    </section>}
    {visibleResult && <DependencyAnswer result={visibleResult} label="Tool dependency result" statusLabel="Tool execution result" />}
    {!locked && discovery && !visibleDiscovery && <p className="hint">The pin changed. Discover sources again before reviewing another plan.</p>}
  </section>;
}
