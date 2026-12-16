import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Field, Choice } from "../FormFields";
import { DefinitionCreation } from "../DefinitionCreation";
import type { Addition, AdditionMode } from "../DefinitionCreation";
import { DefinitionFields } from "../DefinitionFields";
import type { Entity, Property } from "../api";
import type { CatalogDocument, PilotError, SchemaContext, VersionRecord } from "./api";
import { Failure, Issues } from "./ui";
import type { Locks, Run } from "./ui";

export function PilotAuthoring({ mode, baseline, schema, destinations, run, locks, onDirty, onClose, onSaved, onDiscard }: {
  mode: "copy" | "ontology" | "edit"; baseline: VersionRecord; schema: SchemaContext; destinations: string[];
  run: Run; locks: Locks; onDirty: (dirty: boolean) => void; onClose: () => void;
  onSaved: (record: VersionRecord) => void; onDiscard: () => void;
}) {
  const [draft, setDraft] = useState<CatalogDocument>(() => {
    const catalog = structuredClone(baseline.catalog);
    catalog.governance = { ...catalog.governance, status: "draft", reviewed_by: null, reviewed_at: null, published_at: null };
    if (mode !== "edit") { catalog.catalog_version = ""; catalog.governance.change_summary = ""; }
    if (mode === "ontology") { catalog.catalog_id = ""; catalog.name = ""; }
    return catalog;
  });
  const [initial] = useState(() => JSON.stringify(draft));
  const [selection, setSelection] = useState(`entity:${draft.entity_types[0].id}`);
  const [addition, setAddition] = useState<AdditionMode | null>(null);
  const [additionDirty, setAdditionDirty] = useState(false);
  const [error, setError] = useState<PilotError | null>(null);
  const [conflict, setConflict] = useState(false);
  const [keepEditing, setKeepEditing] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const definitionSelect = useRef<HTMLSelectElement>(null);
  const dirty = JSON.stringify(draft) !== initial || additionDirty || addition !== null;
  const disabled = !!locks.pending || locks.blocked;
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => { onDirty(dirty); return () => onDirty(false); }, [dirty, onDirty]);
  const [kind, definitionId] = selection.split(":");
  const definitions = kind === "entity" ? draft.entity_types : draft.relationship_types;
  const definition = definitions.find(item => item.id === definitionId);
  const definitionIndex = definitions.findIndex(item => item.id === definitionId);
  const keys = kind === "entity" && definition ? (definition as Entity).key : [];
  function update(change: (catalog: CatalogDocument) => void) {
    setDraft(current => { const next = structuredClone(current); change(next); return next; });
  }
  function changeDefinition(field: "name" | "description" | "grain", value: string) {
    update(catalog => {
      const item = (kind === "entity" ? catalog.entity_types : catalog.relationship_types).find(item => item.id === definitionId);
      if (item) item[field] = value;
    });
  }
  function changeProperty(id: string, change: Partial<Property>) {
    update(catalog => {
      const item = (kind === "entity" ? catalog.entity_types : catalog.relationship_types).find(item => item.id === definitionId);
      const property = item?.properties.find(item => item.id === id);
      if (property) Object.assign(property, change);
    });
  }
  function add(value: Addition) {
    update(catalog => {
      if (value.kind === "entity") catalog.entity_types.push(value.value);
      else if (value.kind === "relationship") catalog.relationship_types.push(value.value);
      else {
        const item = (kind === "entity" ? catalog.entity_types : catalog.relationship_types).find(item => item.id === definitionId);
        if (item) { item.properties.push(value.value); item.binding.property_columns[value.value.id] = value.column; }
      }
    });
    if (value.kind !== "property") setSelection(`${value.kind}:${value.value.id}`);
    setAddition(null); setAdditionDirty(false);
    definitionSelect.current?.focus();
  }
  function cancelAddition() {
    if (additionDirty && !window.confirm("Discard the unfinished definition addition?")) return;
    setAddition(null); setAdditionDirty(false); definitionSelect.current?.focus();
  }
  function close() {
    if (disabled) return;
    if (!dirty || window.confirm("Discard unsaved draft changes?")) onClose();
  }
  function discard() {
    if (disabled || !window.confirm("Discard all local edits and reload the exact current source version?")) return;
    onDiscard();
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (disabled || conflict || addition) return;
    setError(null);
    await run({
      label: mode === "edit" ? "Saving draft…" : "Creating draft…",
      write: { catalogId: draft.catalog_id, version: draft.catalog_version,
        ...(mode === "edit" ? {} : { source: { catalogId: baseline.catalog_id, version: baseline.catalog_version } }) },
      work: client => mode === "edit" ? client.save(baseline, draft) : client.copy(draft.catalog_id, {
        source_catalog_id: baseline.catalog_id, source_version: baseline.catalog_version, expected_source_revision: baseline.revision,
        catalog_version: draft.catalog_version, name: draft.name, description: draft.description, change_summary: draft.governance.change_summary,
      }),
      success: onSaved,
      failure: failure => {
        setError(failure);
        if (failure.status === 409 && (mode === "edit" || failure.code !== "destination-exists")) setConflict(true);
      },
    });
  }
  const limit = schema.schema.$defs.text.maxLength;
  return <section className="editor" aria-label="Draft authoring" aria-busy={!!locks.pending}>
    <div className="panel-title"><h2 tabIndex={-1} ref={heading}>
      {mode === "edit" ? "Edit draft definitions" : mode === "ontology" ? "Create a separate ontology" : "Create a new draft version"}
    </h2><span className="badge">{locks.blocked ? "Unconfirmed local input" : dirty ? "Unsaved changes" : "No changes yet"}</span></div>
    <p>Source: {baseline.catalog_id} / {baseline.catalog_version}, captured revision {baseline.revision}.</p>
    {baseline.state === "retired" && <p className="warning">Creates a new draft; does not reactivate this release.</p>}
    <p className="hint">The map shows the last saved record, not staged edits. Existing IDs, keys, bindings, endpoints, cardinality,
      sources and owner/policy references remain read only. Saving clears validation and review.</p>
    <p className="hint">Schema/reference validation does not verify physical columns/types, units or business meaning.</p>
    <Failure error={conflict || error?.issues.length ? null : error} />
    {conflict && <div className="warning" role="alert"><p>Stored version changed. Your edits are preserved. Nothing was overwritten or retried.</p>
      {error && <p>Code: {error.code}</p>}
      {error?.requestId && <p>Request ID: <code>{error.requestId}</code></p>}
      <div className="actions"><button type="button" className="secondary" disabled={disabled} onClick={() => setKeepEditing(true)}>Keep editing</button>
        <button type="button" className="secondary" disabled={disabled} onClick={discard}>Discard edits and reload</button></div>
      {keepEditing && <p>Editing locally only. Save is locked until confirmed discard and reload.</p>}</div>}
    <form ref={form} aria-label="Draft editor" onSubmit={event => void submit(event)}>
      <Issues error={conflict ? null : error} form={form} />
      <fieldset disabled={disabled || addition !== null}><legend>Catalog metadata</legend>
        <div className="form-grid">
          {mode === "ontology" && <Choice label="New ontology ID" value={draft.catalog_id}
            change={catalog_id => update(catalog => { catalog.catalog_id = catalog_id; })}
            options={destinations.map(value => ({ value, label: value }))} placeholder="Choose an approved unused catalog ID" />}
          {mode !== "edit" && <Field label="New catalog version" path="catalog_version" value={draft.catalog_version} limit={128}
            pattern={schema.schema.properties.catalog_version.pattern} change={value => update(catalog => { catalog.catalog_version = value; })} />}
          <Field label="Catalog name" path={mode === "edit" ? "catalog.name" : "name"} value={draft.name} limit={limit} change={value => update(catalog => { catalog.name = value; })} />
          <Field label="Catalog description" path={mode === "edit" ? "catalog.description" : "description"} value={draft.description} limit={limit} multiline
            change={value => update(catalog => { catalog.description = value; })} />
          <Field label="Change summary" path={mode === "edit" ? "catalog.governance.change_summary" : "change_summary"}
            value={draft.governance.change_summary} limit={limit} multiline change={value => update(catalog => { catalog.governance.change_summary = value; })} />
        </div>
      </fieldset>
      {mode === "edit" && <fieldset disabled={disabled || addition !== null}><legend>Existing definitions</legend>
        <label>Definition to edit<select ref={definitionSelect} value={selection} onChange={event => { setSelection(event.target.value); setError(null); }}>
          <optgroup label="Entity types">{draft.entity_types.map(item => <option key={item.id} value={`entity:${item.id}`}>Entity: {item.id}</option>)}</optgroup>
          <optgroup label="Relationships">{draft.relationship_types.map(item => <option key={item.id} value={`relationship:${item.id}`}>Relationship: {item.id}</option>)}</optgroup>
        </select></label>
        <div className="actions">
          <button type="button" className="secondary" onClick={() => setAddition("entity")}>New entity type</button>
          <button type="button" className="secondary" onClick={() => setAddition("relationship")}>New relationship</button>
          <button type="button" className="secondary" disabled={!definition} onClick={() => setAddition("property")}>New property</button>
        </div>
        {definition && <DefinitionFields key={selection} definition={definition} keys={keys} schema={schema.schema}
          path={`catalog.${kind === "entity" ? "entity_types" : "relationship_types"}.${definitionIndex}`}
          changeDefinition={changeDefinition} changeProperty={changeProperty} />}
      </fieldset>}
      {mode !== "edit" && <p className="hint">Copy preserves definitions and mappings. Use Edit draft after the revision-1 copy succeeds.</p>}
      {addition && <fieldset disabled={disabled}><legend>Staged addition</legend>
        <DefinitionCreation key={`${selection}:${addition}`} mode={addition} catalog={draft} schema={schema.schema} definition={definition}
          onAdd={add} onCancel={cancelAddition} onDirty={setAdditionDirty} />
      </fieldset>}
      {addition && <p className="hint">Finish or cancel the addition before saving.</p>}
      <div className="actions">
        <button disabled={disabled || conflict || addition !== null || mode === "edit" && !dirty}>
          {mode === "edit" ? "Save draft" : "Create draft"}
        </button>
        <button className="secondary" type="button" disabled={disabled} onClick={close}>Cancel editing</button>
      </div>
    </form>
  </section>;
}
