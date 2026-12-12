import { useEffect, useRef, useState } from "react";
import type { Catalog, CatalogSchema, Definition, Entity, Property, Relationship } from "./api";
import { Choice, Field } from "./FormFields";

export type AdditionMode = "entity" | "relationship" | "property";
export type Addition =
  | { kind: "entity"; value: Entity }
  | { kind: "relationship"; value: Relationship }
  | { kind: "property"; value: Property; column: string };

type PropertyDraft = { value: Property; column: string; key: boolean };
const options = (values: string[]) => values.map(value => ({ value, label: value }));

export function DefinitionCreation({ mode, catalog, schema, definition, onAdd, onCancel, onDirty }: {
  mode: AdditionMode; catalog: Catalog; schema: CatalogSchema; definition: Definition | undefined;
  onAdd: (addition: Addition) => void; onCancel: () => void; onDirty: (dirty: boolean) => void;
}) {
  const emptyProperty = (key = false): PropertyDraft => ({
    value: {
      id: "", name: "", description: "", data_type: schema.$defs.property.properties.data_type.enum[0],
      nullable: false, unit: null, null_semantics: "",
    },
    column: "", key,
  });
  const [draft, setDraft] = useState(() => ({
    id: "", name: "", description: "", grain: "",
    sourceId: catalog.sources[0].id, objectSchema: "", objectName: "",
    sourceEntity: "", targetEntity: "",
    sourceColumns: {} as Record<string, string>, targetColumns: {} as Record<string, string>,
    targetsPerSource: schema.$defs.cardinality.properties.targets_per_source.enum[0],
    sourcesPerTarget: schema.$defs.cardinality.properties.sources_per_target.enum[0],
    properties: mode === "relationship" ? [] as PropertyDraft[] : [emptyProperty(mode === "entity")],
  }));
  const [initial] = useState(() => JSON.stringify(draft));
  const [error, setError] = useState("");
  const fields = useRef<HTMLFieldSetElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const dirty = JSON.stringify(draft) !== initial;
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => { onDirty(dirty); }, [dirty, onDirty]);
  const limit = schema.$defs.text.maxLength;
  const idRules = { limit: schema.$defs.id.maxLength, pattern: schema.$defs.id.pattern };
  const columnRules = { limit: schema.$defs.identifier.maxLength, pattern: schema.$defs.identifier.pattern };
  const entities = catalog.entity_types.filter(entity => entity.binding.source_id === draft.sourceId);

  function changeProperty(index: number, change: Partial<PropertyDraft>, value: Partial<Property> = {}) {
    setDraft(current => ({
      ...current, properties: current.properties.map((property, item) => item === index
        ? { ...property, ...change, value: { ...property.value, ...value } } : property),
    }));
  }

  function add() {
    setError("");
    for (const field of fields.current!.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>("input, select, textarea")) {
      if (!field.reportValidity()) return;
    }
    const properties = draft.properties.map(property => property.value);
    if (new Set(properties.map(property => property.id)).size !== properties.length) {
      setError("New property IDs must be unique within this definition.");
      return;
    }
    if (mode === "property") {
      if (!definition) return;
      if (definition.properties.some(property => property.id === properties[0].id)) {
        setError("This property ID already exists. Choose a new ID.");
        return;
      }
      onAdd({ kind: "property", value: properties[0], column: draft.properties[0].column });
      return;
    }
    const existing = mode === "entity" ? catalog.entity_types : catalog.relationship_types;
    if (existing.some(item => item.id === draft.id)) {
      setError("This definition ID already exists. Choose a new ID.");
      return;
    }
    const common: Definition = {
      id: draft.id, name: draft.name, description: draft.description, grain: draft.grain, properties,
      binding: {
        source_id: draft.sourceId, object_schema: draft.objectSchema, object_name: draft.objectName,
        property_columns: Object.fromEntries(draft.properties.map(property => [property.value.id, property.column])),
        duplicate_policy: schema.$defs.binding.properties.duplicate_policy.const,
      },
    };
    if (mode === "entity") {
      const key = draft.properties.filter(property => property.key).map(property => property.value.id);
      if (key.length === 0) {
        setError("Choose at least one non-nullable key property for the new entity type.");
        return;
      }
      onAdd({ kind: "entity", value: { ...common, key, synonyms: [] } });
    } else {
      const source = entities.find(entity => entity.id === draft.sourceEntity);
      const target = entities.find(entity => entity.id === draft.targetEntity);
      if (!source || !target) {
        setError("Choose source and target entity types from the selected source.");
        return;
      }
      onAdd({ kind: "relationship", value: {
        ...common,
        source: { entity_type_id: source.id, key_columns: Object.fromEntries(source.key.map(key => [key, draft.sourceColumns[key]])) },
        target: { entity_type_id: target.id, key_columns: Object.fromEntries(target.key.map(key => [key, draft.targetColumns[key]])) },
        cardinality: { targets_per_source: draft.targetsPerSource, sources_per_target: draft.sourcesPerTarget },
      } });
    }
  }

  return <fieldset ref={fields} className="definition-creation">
    <legend>New {mode === "entity" ? "entity type" : mode}</legend>
    <h3 ref={heading} tabIndex={-1}>Define a new {mode === "entity" ? "entity type" : mode}</h3>
    <p className="hint">Add to draft stages this addition in memory. Save the draft afterward to persist it.
      New mappings are declarations only, not verified columns or permission grants.</p>
    {mode === "property" && definition && <p className="hint">
      Adding to {definition.id}, mapped to {definition.binding.source_id} /
      {definition.binding.object_schema}.{definition.binding.object_name}. Existing keys and mappings stay unchanged.
    </p>}
    {error && <p className="error" role="alert">{error}</p>}
    {mode !== "property" && <>
      <div className="form-grid">
        <Field label="New definition ID" value={draft.id} {...idRules} change={id => setDraft(current => ({ ...current, id }))} />
        <Field label="New definition name" value={draft.name} limit={limit} change={name => setDraft(current => ({ ...current, name }))} />
        <Field label="New definition description" value={draft.description} limit={limit} multiline
          change={description => setDraft(current => ({ ...current, description }))} />
        <Field label="New definition grain" value={draft.grain} limit={limit} multiline
          change={grain => setDraft(current => ({ ...current, grain }))} />
      </div>
      <fieldset><legend>New source mapping</legend>
        <p className="hint">Select an existing catalog source and explicitly name the mapped object. This does not provision or query it.</p>
        <div className="form-grid">
          <Choice label="Existing catalog source" value={draft.sourceId} options={options(catalog.sources.map(source => source.id))}
            change={sourceId => setDraft(current => ({
              ...current, sourceId, sourceEntity: "", targetEntity: "", sourceColumns: {}, targetColumns: {},
            }))} />
          <Field label="Mapped object schema" value={draft.objectSchema} {...columnRules}
            change={objectSchema => setDraft(current => ({ ...current, objectSchema }))} />
          <Field label="Mapped object name" value={draft.objectName} {...columnRules}
            change={objectName => setDraft(current => ({ ...current, objectName }))} />
        </div>
      </fieldset>
    </>}
    {mode === "relationship" && <>
      <p className="hint">Both endpoints must use the selected source. Map every endpoint key to a column
        in the relationship object, not necessarily its entity object. Changing a source or endpoint clears its key mappings.</p>
      <div className="form-grid">{(["source", "target"] as const).map(direction => {
        const label = direction === "source" ? "Source" : "Target";
        const entityId = direction === "source" ? draft.sourceEntity : draft.targetEntity;
        const columns = direction === "source" ? draft.sourceColumns : draft.targetColumns;
        return <fieldset key={direction}><legend>{label} endpoint</legend>
          <Choice label={`${label} entity type`} value={entityId} placeholder="Choose an entity type"
            options={entities.map(entity => ({ value: entity.id, label: `${entity.name} (${entity.id})` }))}
            change={value => setDraft(current => direction === "source"
              ? { ...current, sourceEntity: value, sourceColumns: {} }
              : { ...current, targetEntity: value, targetColumns: {} })} />
          {entities.find(entity => entity.id === entityId)?.key.map(key =>
            <Field key={key} label={`${label} key column: ${key}`} value={Object.hasOwn(columns, key) ? columns[key] : ""} {...columnRules}
              change={value => setDraft(current => direction === "source"
                ? { ...current, sourceColumns: { ...current.sourceColumns, [key]: value } }
                : { ...current, targetColumns: { ...current.targetColumns, [key]: value } })} />)}
        </fieldset>;
      })}</div>
      <div className="form-grid">
        <Choice label="Targets per source" value={draft.targetsPerSource}
          options={options(schema.$defs.cardinality.properties.targets_per_source.enum)}
          change={targetsPerSource => setDraft(current => ({ ...current, targetsPerSource }))} />
        <Choice label="Sources per target" value={draft.sourcesPerTarget}
          options={options(schema.$defs.cardinality.properties.sources_per_target.enum)}
          change={sourcesPerTarget => setDraft(current => ({ ...current, sourcesPerTarget }))} />
      </div>
    </>}
    {mode === "entity" && <p className="hint">Define at least one property and select all properties
      forming the complete entity key. Key properties cannot be nullable. Aliases start empty.</p>}
    <div className="property-forms">{draft.properties.map((property, index) =>
      <fieldset key={index}><legend>New property {index + 1}</legend>
        <Field label="New property ID" value={property.value.id} {...idRules}
          change={id => changeProperty(index, {}, { id })} />
        <Field label="New property name" value={property.value.name} limit={limit}
          change={name => changeProperty(index, {}, { name })} />
        <Field label="New property description" value={property.value.description} limit={limit} multiline
          change={description => changeProperty(index, {}, { description })} />
        <Choice label="New property data type" value={property.value.data_type}
          options={options(schema.$defs.property.properties.data_type.enum)}
          change={data_type => changeProperty(index, {}, { data_type })} />
        {mode === "entity" && <label className="checkbox"><input type="checkbox" checked={property.key}
          onChange={event => changeProperty(index, { key: event.target.checked }, event.target.checked ? { nullable: false } : {})} />Part of entity key</label>}
        <label className="checkbox"><input type="checkbox" checked={property.value.nullable} disabled={mode === "entity" && property.key}
          onChange={event => changeProperty(index, {}, { nullable: event.target.checked })} />New property nullable</label>
        <Field label="New property unit (blank = not declared)" value={property.value.unit ?? ""} limit={limit} required={false}
          change={value => changeProperty(index, {}, { unit: value.trim() ? value : null })} />
        <Field label="New property null semantics" value={property.value.null_semantics} limit={limit} multiline
          change={null_semantics => changeProperty(index, {}, { null_semantics })} />
        <Field label="New property mapped column" value={property.column} {...columnRules}
          change={column => changeProperty(index, { column })} />
        {mode !== "property" && <button type="button" className="secondary"
          disabled={mode === "entity" && draft.properties.length === 1}
          onClick={() => setDraft(current => ({ ...current, properties: current.properties.filter((_, item) => item !== index) }))}>
          Remove pending property {index + 1}
        </button>}
      </fieldset>)}</div>
    {mode !== "property" && <button type="button" className="secondary"
      onClick={() => setDraft(current => ({ ...current, properties: [...current.properties, emptyProperty()] }))}>Add pending property</button>}
    <div className="actions">
      <button type="button" onClick={add}>Add to draft</button>
      <button type="button" className="secondary" onClick={() => {
        if (!dirty || window.confirm("Discard this unfinished addition?")) onCancel();
      }}>Cancel addition</button>
    </div>
  </fieldset>;
}
