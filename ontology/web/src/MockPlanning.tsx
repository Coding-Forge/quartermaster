import { useEffect, useRef, useState } from "react";
import { request } from "./api";
import type { Assignment, DependencyResult, MockPlanningResult, MockPlanningSettings, PinnedAssignment } from "./api";
import { Field } from "./FormFields";
import { DependencyAnswer } from "./DependencyAnswer";

function matches(pin: PinnedAssignment | undefined, assignment: Assignment | null) {
  return assignment?.state === "published" && pin?.use_case_id === assignment.use_case_id
    && pin.revision === assignment.revision && pin.catalog_id === assignment.catalog_id
    && pin.catalog_version === assignment.catalog_version;
}

export function MockPlanning({ actor, path, assignment, settings, disabled, onBusy, onRefresh }: {
  actor: string; path: string; assignment: Assignment | null; settings: MockPlanningSettings; disabled: boolean;
  onBusy: (busy: boolean) => void; onRefresh: () => void;
}) {
  const [question, setQuestion] = useState(settings.question_template);
  const [proposal, setProposal] = useState<MockPlanningResult | null>(null);
  const [reviewed, setReviewed] = useState(false);
  const [result, setResult] = useState<DependencyResult | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState("");
  const controller = useRef<AbortController | null>(null);
  const locked = disabled || !!running || assignment?.state !== "published";
  const visibleProposal = !locked && matches(proposal?.assignment, assignment) ? proposal : null;
  const plan = visibleProposal?.status === "planned" ? visibleProposal.plan : null;
  const visibleResult = plan && reviewed && matches(result?.assignment, assignment) ? result : null;

  useEffect(() => () => controller.current?.abort(), []);

  function clear() {
    setProposal(null); setReviewed(false); setResult(null);
  }

  async function invoke<T>(operation: "plan" | "execute", body: unknown, accept: (value: T) => void) {
    if (locked || controller.current) return;
    const active = new AbortController();
    controller.current = active;
    setRunning(operation);
    onBusy(true);
    setError("");
    setResult(null);
    try {
      const value = await request<T>(
        operation === "plan" ? `${path}/mock-planning` : `${path}/tools/execute_query_plan`,
        actor, { signal: active.signal, body },
      );
      if (!active.signal.aborted) { accept(value); onRefresh(); }
    } catch (error) {
      if (!active.signal.aborted) {
        clear();
        setError(`${error instanceof Error ? error.message : "Mock planning failed."} Previous plans and answers were cleared; no fallback or automatic retry occurred.`);
        onRefresh();
      }
    } finally {
      if (!active.signal.aborted) { setRunning(""); onBusy(false); }
      controller.current = null;
    }
  }

  return <section aria-label="Mock question planning">
    <h3>Mock question planning</h3>
    <p className="hint">Deterministic synthetic responses, not a model. Planning reads admitted metadata only; it never executes evidence, grants access or approves publication.</p>
    <form aria-label="Mock question input" onSubmit={event => {
      event.preventDefault();
      if (locked) return;
      clear();
      void invoke<MockPlanningResult>("plan", { question }, setProposal);
    }}>
      <fieldset disabled={locked}><legend>Reviewed synthetic question</legend>
        <Field label="Mock planning question" value={question} limit={settings.max_question_characters} multiline
          change={value => { setQuestion(value); clear(); setError(""); }} />
        <p className="hint">Supported shape: {settings.question_template} One synthetic supplier ID; other wording or extra conditions require clarification.</p>
        <button>Plan mock question</button>
      </fieldset>
    </form>
    {assignment?.state !== "published" && <p className="hint">An active published assignment is required.</p>}
    {running && <p role="status">{running === "plan" ? "Planning with deterministic mock responses..." : "Executing the explicitly reviewed fixture plan..."}</p>}
    {!disabled && error && <p className="error" role="alert">{error}</p>}
    {visibleProposal && <>
      <p className="hint">{visibleProposal.assignment.catalog_id} / {visibleProposal.assignment.catalog_version} &middot; Assignment revision {visibleProposal.assignment.revision}.
        {" "}{visibleProposal.planner_calls} mock planner calls / {visibleProposal.metadata_tool_calls} metadata reads. Evidence executed during planning: no.</p>
      {visibleProposal.status !== "planned" && <p role="status" aria-label="Mock planning outcome">
        {visibleProposal.status}: {visibleProposal.planner_message} This is not an evidence answer.
      </p>}
    </>}
    {plan && <section aria-label="Proposed mock plan">
      <h3>Inspect the proposed plan</h3>
      <pre className="tool-json">{JSON.stringify(plan, null, 2)}</pre>
      <p className="hint">Review this exact supplier, source and pin before execution. Execution rechecks current publication and mock program access; planning alone reads no rows.</p>
      <button className="secondary" disabled={locked || reviewed} onClick={() => setReviewed(true)}>Review mock plan</button>
      {reviewed && <p role="status" aria-label="Mock plan review">Plan reviewed locally. No evidence was executed.</p>}
      <button disabled={locked || !reviewed} onClick={() => {
        if (reviewed) void invoke<DependencyResult>("execute", plan, setResult);
      }}>Execute reviewed mock plan</button>
    </section>}
    {visibleResult && <DependencyAnswer result={visibleResult} label="Mock dependency result" statusLabel="Mock execution result" />}
    {!locked && proposal && !visibleProposal && <p className="hint">The pin changed. Plan and review again; no replacement was selected.</p>}
  </section>;
}
