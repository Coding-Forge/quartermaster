import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { Catalog, Entity, Property } from "../api";
import { DefinitionCreation } from "../DefinitionCreation";
import type { Addition, AdditionMode } from "../DefinitionCreation";
import { DefinitionFields } from "../DefinitionFields";
import { Field } from "../FormFields";
import type { DraftIntent, DraftProps } from "./model";
import "./managed.css";

/** Transport-free editor; its owner must fence uncertain writes and reload acknowledgments. */
export function DraftEditor({ mode, baseline, schema, pending, fenced, failure, onSubmit, onDirty, onClose, onDiscard }: DraftProps) {
  const [draft, setDraft] = useState(() => {
    const value = structuredClone(baseline.catalog);
    if (mode === "copy") { value.catalog_version = ""; value.governance.change_summary = ""; }
    return value;
  });
  const [initial] = useState(() => JSON.stringify(draft));
  const [selected, setSelected] = useState(() => draft.entity_types[0] ? `entity:${draft.entity_types[0].id}` : "");
  const [addition, setAddition] = useState<AdditionMode | null>(null);
  const [additionDirty, setAdditionDirty] = useState(false);
  const [localError, setLocalError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);
  const intentRef = useRef<{ signature: string; intent: DraftIntent } | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const choice = useRef<HTMLSelectElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const dirty = JSON.stringify(draft) !== initial || addition !== null || additionDirty;
  const disabled = pending || fenced || submitting;
  const [kind, id] = selected.split(":");
  const definitions = kind === "entity" ? draft.entity_types : draft.relationship_types;
  const definition = definitions.find(item => item.id === id);
  const definitionIndex = definitions.findIndex(item => item.id === id);
  const keys = kind === "entity" && definition ? (definition as Entity).key : [];
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => { onDirty(dirty); return () => onDirty(false); }, [dirty, onDirty]);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (dirty || submittingRef.current || fenced) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty, fenced]);
  function update(change: (value: Catalog) => void) {
    if (disabled) return;
    setDraft(current => { const next = structuredClone(current); change(next); return next; });
  }
  function changeDefinition(field: "name" | "description" | "grain", value: string) {
    update(catalog => {
      const item = (kind === "entity" ? catalog.entity_types : catalog.relationship_types).find(item => item.id === id);
      if (item) item[field] = value;
    });
  }
  function changeProperty(propertyId: string, change: Partial<Property>) {
    update(catalog => {
      const item = (kind === "entity" ? catalog.entity_types : catalog.relationship_types).find(item => item.id === id);
      const property = item?.properties.find(item => item.id === propertyId);
      if (property) Object.assign(property, change);
    });
  }
  function stage(value: Addition) {
    update(catalog => {
      if (value.kind === "entity") catalog.entity_types.push(value.value);
      else if (value.kind === "relationship") catalog.relationship_types.push(value.value);
      else {
        const item = (kind === "entity" ? catalog.entity_types : catalog.relationship_types).find(item => item.id === id);
        if (item) { item.properties.push(value.value); item.binding.property_columns[value.value.id] = value.column; }
      }
    });
    if (value.kind !== "property") setSelected(`${value.kind}:${value.value.id}`);
    setAddition(null); setAdditionDirty(false);
    requestAnimationFrame(() => choice.current?.focus());
  }
  function cancelAddition() {
    if (disabled || additionDirty && !window.confirm("Discard the unfinished addition?")) return;
    setAddition(null); setAdditionDirty(false);
    requestAnimationFrame(() => choice.current?.focus());
  }
  function close(discard = false) {
    if (disabled || (dirty || discard) && !window.confirm("Discard all unsaved inputs and staged additions?")) return;
    if (discard) onDiscard(); else onClose();
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (disabled || submittingRef.current || failure?.conflict || addition || !form.current?.reportValidity()) return;
    const signature = JSON.stringify([mode, baseline, draft]);
    if (!intentRef.current || intentRef.current.signature !== signature) {
      const common = { requestId: crypto.randomUUID(), baseline: structuredClone(baseline) };
      const intent: DraftIntent = mode === "edit"
        ? { ...common, operation: "save", catalog: structuredClone(draft) }
        : { ...common, operation: "copy", destinationVersion: draft.catalog_version,
            name: draft.name, description: draft.description, changeSummary: draft.governance.change_summary };
      intentRef.current = { signature, intent };
    }
    submittingRef.current = true; setSubmitting(true); setLocalError("");
    try { await onSubmit(structuredClone(intentRef.current.intent)); }
    catch { setLocalError("The save could not be confirmed. The workspace must reconcile this request before another mutation."); }
    finally { submittingRef.current = false; setSubmitting(false); }
  }
  const limit = schema.$defs.text.maxLength;
  return <section className="editor managed-panel" aria-label="Managed draft authoring" aria-busy={pending || submitting}>
    <h2 tabIndex={-1} ref={heading}>{mode === "edit" ? "Edit draft definitions" : "Copy exact revision to an unused version"}</h2>
    <p>{baseline.catalog.catalog_id} / {baseline.catalog.catalog_version} / revision {baseline.revision}</p>
    <p>Expected source-manifest hash: <code>{baseline.sourceManifestHash}</code></p>
    <p>{dirty ? "Unsaved inputs or staged additions." : "No local changes."} Saving definitions does not import records or publish a release.</p>
    <p>Existing IDs, keys, source mappings, endpoints, cardinality, sources and policy handles are protected.</p>
    {fenced && <p role="alert">Mutation outcome unconfirmed. All inputs are frozen. Use the scoped request-status check; do not resubmit.</p>}
    {(failure || localError) && <div role="alert">
      <p>{localError || failure?.message}</p>
      {failure?.conflict && <><p>All local inputs are retained. Continue editing locally, or explicitly discard and reload. Save remains blocked; no refreshed-revision resubmission.</p>
        <button type="button" className="secondary" disabled={disabled} onClick={() => close(true)}>Discard inputs and reload exact version</button></>}
      {!!failure?.issues.length && <ul>{failure.issues.map((issue, index) => <li key={index}>
        <button type="button" className="secondary" onClick={() => {
          const field = Array.from(form.current?.querySelectorAll<HTMLElement>("[data-field-path]") ?? [])
            .find(element => element.dataset.fieldPath === issue.path);
          field?.focus();
        }}>{issue.path}: {issue.message}</button>
      </li>)}</ul>}
    </div>}
    <form ref={form} onSubmit={event => void submit(event)}>
      <fieldset disabled={disabled || addition !== null}><legend>Catalog metadata</legend>
        <div className="form-grid">
          {mode === "copy" && <Field label="Unused destination version" value={draft.catalog_version} path="catalog_version"
            limit={128} pattern={schema.properties.catalog_version.pattern}
            change={value => update(catalog => { catalog.catalog_version = value; })} />}
          <Field label="Catalog name" path={mode === "edit" ? "catalog.name" : "name"} value={draft.name} limit={limit}
            change={value => update(catalog => { catalog.name = value; })} />
          <Field label="Catalog description" path={mode === "edit" ? "catalog.description" : "description"} value={draft.description} limit={limit} multiline
            change={value => update(catalog => { catalog.description = value; })} />
          <Field label="Change summary" path={mode === "edit" ? "catalog.governance.change_summary" : "change_summary"}
            value={draft.governance.change_summary} limit={limit} multiline
            change={value => update(catalog => { catalog.governance.change_summary = value; })} />
        </div>
      </fieldset>
      {mode === "edit" && <fieldset disabled={disabled || addition !== null}><legend>Definitions</legend>
        <label>Definition<select ref={choice} value={selected} onChange={event => setSelected(event.target.value)}>
          {!selected && <option value="">Choose a definition</option>}
          {draft.entity_types.map(item => <option key={`entity:${item.id}`} value={`entity:${item.id}`}>Entity: {item.id}</option>)}
          {draft.relationship_types.map(item => <option key={`relationship:${item.id}`} value={`relationship:${item.id}`}>Relationship: {item.id}</option>)}
        </select></label>
        <div className="actions">
          <button type="button" disabled={!draft.sources.length} onClick={() => setAddition("entity")}>New entity type</button>
          <button type="button" disabled={!draft.sources.length} onClick={() => setAddition("relationship")}>New relationship</button>
          <button type="button" disabled={!definition} onClick={() => setAddition("property")}>New property</button>
        </div>
        {definition && <DefinitionFields key={selected} definition={definition} keys={keys} schema={schema}
          path={`catalog.${kind === "entity" ? "entity_types" : "relationship_types"}.${definitionIndex}`}
          changeDefinition={changeDefinition} changeProperty={changeProperty} />}
      </fieldset>}
      {mode === "copy" && <p>Copy preserves definitions and mappings. Edit the new draft only after authoritative acknowledgment and exact-version reload.</p>}
      {addition && <fieldset disabled={disabled}><legend>Unstaged addition</legend>
        <DefinitionCreation key={`${selected}:${addition}`} mode={addition} catalog={draft} schema={schema} definition={definition}
          onAdd={stage} onCancel={cancelAddition} onDirty={setAdditionDirty} />
      </fieldset>}
      <div className="actions">
        <button disabled={disabled || !!failure?.conflict || !!localError || addition !== null || mode === "edit" && !dirty}>
          {mode === "edit" ? "Save full catalog" : "Copy exact revision"}
        </button>
        <button type="button" className="secondary" disabled={disabled} onClick={() => close()}>Cancel editing</button>
      </div>
    </form>
  </section>;
}
