import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { ApiError, request, useApi } from "./api";
import type { Catalog, CatalogRecord, CatalogSchema, Entity, Property } from "./api";
import type { Selection } from "./Diagram";

type Props = {
  mode: "create" | "edit" | "catalog";
  catalogIds: string[];
  record: CatalogRecord;
  actor: string;
  collection: string;
  selection: Selection | null;
  onSaved: (catalogId: string, version: string) => void;
  onClose: () => void;
};

function Field({ label, value, change, limit, multiline = false, required = true }: {
  label: string; value: string; change: (value: string) => void;
  limit: number; multiline?: boolean; required?: boolean;
}) {
  const id = useId();
  return <div className="form-field"><label htmlFor={id}>{label}</label>{multiline
    ? <textarea id={id} value={value} onChange={event => change(event.target.value)} required={required} maxLength={limit} rows={3} />
    : <input id={id} value={value} onChange={event => change(event.target.value)} required={required} maxLength={limit} />}
  </div>;
}

export function Authoring({ mode, catalogIds, record, actor, collection, selection, onSaved, onClose }: Props) {
  const [draft, setDraft] = useState(() => {
    const catalog = structuredClone(record.catalog);
    if (mode !== "edit") {
      catalog.catalog_version = "";
      catalog.governance.change_summary = "";
    }
    if (mode === "catalog") {
      catalog.catalog_id = "";
      catalog.name = "";
    }
    catalog.governance = {
      ...catalog.governance, status: "draft",
      reviewed_by: null, reviewed_at: null, published_at: null,
    };
    return catalog;
  });
  const [initial] = useState(() => JSON.stringify(draft));
  const [target, setTarget] = useState(
    selection ? `${selection.kind}:${selection.id}` : `entity:${draft.entity_types[0].id}`,
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState(false);
  const schema = useApi<CatalogSchema>("/catalog-schema", actor, 0);
  const heading = useRef<HTMLHeadingElement>(null);
  const dirty = JSON.stringify(draft) !== initial;
  const [kind, id] = target.split(":");
  const definitions = kind === "entity" ? draft.entity_types : draft.relationship_types;
  const definition = definitions.find(item => item.id === id);
  const keys = kind === "entity" && definition ? (definition as Entity).key : [];

  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (dirty || saving) {
        event.preventDefault();
        event.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty, saving]);

  function update(change: (catalog: Catalog) => void) {
    setDraft(current => {
      const next = structuredClone(current);
      change(next);
      return next;
    });
  }

  function changeDefinition(field: "name" | "description" | "grain", value: string) {
    update(catalog => {
      const items = kind === "entity" ? catalog.entity_types : catalog.relationship_types;
      const item = items.find(item => item.id === id);
      if (item) item[field] = value;
    });
  }

  function changeProperty(propertyId: string, changes: Partial<Property>) {
    update(catalog => {
      const items = kind === "entity" ? catalog.entity_types : catalog.relationship_types;
      const property = items.find(item => item.id === id)?.properties.find(item => item.id === propertyId);
      if (property) Object.assign(property, changes);
    });
  }

  function close() {
    if (!dirty || window.confirm("Discard unsaved draft changes?")) onClose();
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (saving || conflict || !schema.data) return;
    setSaving(true);
    setError("");
    try {
      if (mode === "catalog") {
        await request(`/catalogs/${encodeURIComponent(draft.catalog_id)}`, actor, { body: {
          source_catalog_id: record.catalog.catalog_id, source_version: record.catalog.catalog_version,
          expected_revision: record.revision, catalog_version: draft.catalog_version,
          name: draft.name, description: draft.description, change_summary: draft.governance.change_summary,
        } });
      } else if (mode === "create") {
        await request(collection, actor, { body: { catalog: draft } });
      } else {
        await request(`${collection}/${encodeURIComponent(record.catalog.catalog_version)}`, actor, {
          method: "PUT", body: { catalog: draft, expected_revision: record.revision },
        });
      }
      onSaved(draft.catalog_id, draft.catalog_version);
    } catch (error) {
      let message = error instanceof Error ? error.message : "The draft could not be saved.";
      if (error instanceof ApiError && error.status === 409 && mode === "edit") {
        setConflict(true);
        message += " Your edits are preserved here. No overwrite or automatic retry occurred. Reload the stored draft to discard these edits and inspect the current version.";
      } else if (error instanceof ApiError && error.status === 409 && mode === "catalog") {
        message += " Your input is preserved. Choose another destination if it already exists, or cancel editing to reload a changed source. No action was retried.";
      }
      setError(message);
      setSaving(false);
    }
  }

  const limit = schema.data?.$defs.text.maxLength ?? 0;
  return <section className="editor" aria-label="Draft authoring">
    <div className="panel-title"><h2 tabIndex={-1} ref={heading}>
      {mode === "catalog" ? "Create a separate ontology" : mode === "create" ? "Create a new draft version" : "Edit draft definitions"}
    </h2><span className="badge">{dirty ? "Unsaved changes" : "No changes yet"}</span></div>
    <p className="hint">The map shows the last saved definitions. Saving edits returns this version to draft and clears validation/review.
      Published and retired originals are never overwritten.</p>
    <p className="hint">IDs, keys, bindings, relationship endpoints/cardinality and source settings remain read only.
      Saving validates metadata, not physical source columns, data types or units.</p>
    {mode === "catalog" && <p className="hint">
      Copying {record.catalog.catalog_id} / {record.catalog.catalog_version}, revision {record.revision}.
      The destination must be an unused, server-approved catalog ID. Definitions, mappings and owner/policy
      references are inherited unchanged; this does not create a new domain model or grant source access.
    </p>}
    {schema.loading && <p role="status">Loading catalog schema...</p>}
    {schema.error && <p className="error" role="alert">Cannot load the catalog schema. {schema.error}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {schema.data && <form aria-label="Draft editor" onSubmit={event => void save(event)}>
      <fieldset disabled={saving}>
        <legend>Catalog metadata</legend>
        <div className="form-grid">
          {mode === "catalog" && <label>New ontology ID<select aria-label="New ontology ID"
            required value={draft.catalog_id} onChange={event => update(catalog => { catalog.catalog_id = event.target.value; })}>
            <option value="">Choose an approved catalog ID</option>
            {catalogIds.filter(id => id !== record.catalog.catalog_id).map(id => <option key={id}>{id}</option>)}
          </select></label>}
          {mode !== "edit" ? <label>New catalog version<input value={draft.catalog_version} required
            pattern={schema.data.properties.catalog_version.pattern} placeholder="e.g. 0.2.0"
            title="Enter an unused major.minor.patch version without leading zeros."
            onChange={event => update(catalog => { catalog.catalog_version = event.target.value; })} /></label>
            : <p className="hint">Editing {draft.catalog_version}, based on revision {record.revision}.</p>}
          <Field label="Catalog name" value={draft.name} limit={limit}
            change={value => update(catalog => { catalog.name = value; })} />
          <Field label="Catalog description" value={draft.description} limit={limit} multiline
            change={value => update(catalog => { catalog.description = value; })} />
          <Field label="Change summary" value={draft.governance.change_summary} limit={limit} multiline
            change={value => update(catalog => { catalog.governance.change_summary = value; })} />
        </div>
      </fieldset>
      {mode !== "catalog" && <fieldset disabled={saving}>
        <legend>Existing definitions</legend>
        <label>Definition to edit<select aria-label="Definition to edit" value={target} onChange={event => setTarget(event.target.value)}>
          <optgroup label="Entity types">{draft.entity_types.map(item =>
            <option key={item.id} value={`entity:${item.id}`}>Entity: {item.id}</option>)}</optgroup>
          <optgroup label="Relationships">{draft.relationship_types.map(item =>
            <option key={item.id} value={`relationship:${item.id}`}>Relationship: {item.id}</option>)}</optgroup>
        </select></label>
        {definition && <>
          <div className="form-grid">
            <Field label="Definition name" value={definition.name} limit={limit}
              change={value => changeDefinition("name", value)} />
            <Field label="Definition description" value={definition.description} limit={limit} multiline
              change={value => changeDefinition("description", value)} />
            <Field label="Definition grain" value={definition.grain} limit={limit} multiline
              change={value => changeDefinition("grain", value)} />
          </div>
          <h3>Existing properties</h3>
          {definition.properties.length === 0 && <p className="hint">This definition has no properties. Adding properties is a future slice.</p>}
          <div className="property-forms">{definition.properties.map(property =>
            <fieldset key={`${target}:${property.id}`}>
              <legend>{property.id}</legend>
              <Field label="Property name" value={property.name} limit={limit}
                change={value => changeProperty(property.id, { name: value })} />
              <Field label="Property description" value={property.description} limit={limit} multiline
                change={value => changeProperty(property.id, { description: value })} />
              <label>Data type<select aria-label="Data type" value={property.data_type}
                onChange={event => changeProperty(property.id, { data_type: event.target.value })}>
                {schema.data!.$defs.property.properties.data_type.enum.map(type => <option key={type}>{type}</option>)}
              </select></label>
              <Field label="Unit (blank = not declared)" value={property.unit ?? ""} limit={limit} required={false}
                change={value => changeProperty(property.id, { unit: value.trim() ? value : null })} />
              <label className="checkbox"><input type="checkbox" checked={property.nullable}
                disabled={keys.includes(property.id)}
                onChange={event => changeProperty(property.id, { nullable: event.target.checked })} />
                Nullable{keys.includes(property.id) ? " (key properties must be non-nullable)" : ""}</label>
              <Field label="Null semantics" value={property.null_semantics} limit={limit} multiline
                change={value => changeProperty(property.id, { null_semantics: value })} />
              <p className="hint">Mapped column: <code>{definition.binding.property_columns[property.id]}</code> (read only)</p>
            </fieldset>)}</div>
        </>}
      </fieldset>}
      <div className="actions">
        <button type="submit" disabled={saving || conflict || (mode === "edit" && !dirty)}>
          {saving ? "Saving..." : mode === "catalog" ? "Create ontology" : mode === "create" ? "Create draft" : "Save draft"}
        </button>
        <button type="button" className="secondary" disabled={saving} onClick={close}>Cancel editing</button>
        {conflict && <button type="button" className="secondary" onClick={close}>Reload stored draft</button>}
      </div>
    </form>}
    {!schema.data && <button className="secondary" onClick={close}>Cancel editing</button>}
  </section>;
}
