import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { request } from "./api";
import type { Assignment, DependencyResult } from "./api";
import { Field } from "./FormFields";
import { DependencyAnswer } from "./DependencyAnswer";

export function OfflineQuestion({ actor, path, assignment, disabled, onBusy, onRefresh }: {
  actor: string; path: string; assignment: Assignment | null; disabled: boolean;
  onBusy: (busy: boolean) => void; onRefresh: () => void;
}) {
  const [supplier, setSupplier] = useState("DEMO-SUP-001");
  const [result, setResult] = useState<DependencyResult | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const published = assignment?.state === "published";
  const visibleResult = !disabled && published && result
    && result.assignment.use_case_id === assignment.use_case_id
    && result.assignment.revision === assignment.revision
    && result.assignment.catalog_id === assignment.catalog_id
    && result.assignment.catalog_version === assignment.catalog_version ? result : null;

  useEffect(() => () => controller.current?.abort(), []);

  async function run(event: FormEvent) {
    event.preventDefault();
    if (disabled || !published || controller.current) return;
    const active = new AbortController();
    controller.current = active;
    setRunning(true);
    onBusy(true);
    setResult(null);
    setError("");
    try {
      const answer = await request<DependencyResult>(`${path}/offline-dependencies`, actor, {
        signal: active.signal, body: { supplier_id: supplier },
      });
      if (!active.signal.aborted) {
        setResult(answer);
        onRefresh();
      }
    } catch (error) {
      if (!active.signal.aborted) {
        setError(`${error instanceof Error ? error.message : "The synthetic question failed."} No previous answer is shown; no fallback or automatic retry occurred.`);
        onRefresh();
      }
    } finally {
      if (!active.signal.aborted) { setRunning(false); onBusy(false); }
      controller.current = null;
    }
  }

  return <section aria-label="Synthetic dependency question">
    <h3>Synthetic dependency question</h3>
    <p className="hint">Fixed proof: which programs depend on a synthetic supplier? Uses the current pin and local fixture rows only. No model, live Fabric query or schedule forecast.</p>
    <form aria-label="Synthetic dependency question" onSubmit={event => void run(event)}>
      <fieldset disabled={disabled || running || !published}><legend>Fixture question input</legend>
        <Field label="Synthetic supplier ID" value={supplier} limit={17} pattern="^DEMO-SUP-[0-9]{3,8}$"
          change={value => { setSupplier(value); setResult(null); setError(""); }} />
        <button>{running ? "Running synthetic question..." : "Run synthetic question"}</button>
      </fieldset>
    </form>
    {!published && <p className="hint">An active published assignment is required. Assign a compatible release before running this proof.</p>}
    {running && <p role="status">Resolving the pin and checking synthetic evidence...</p>}
    {assignment && !disabled && error && <p className="error" role="alert">{error}</p>}
    {visibleResult && <DependencyAnswer result={visibleResult} />}
  </section>;
}
