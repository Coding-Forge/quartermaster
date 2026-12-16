import type { CatalogSchema, Definition, Property } from "./api";
import { useId } from "react";
import { Field } from "./FormFields";

/** Transport-free fields shared by local and authenticated pilot authoring. */
export function DefinitionFields({ definition, keys, schema, changeDefinition, changeProperty, path }: {
  definition: Definition; keys: string[]; schema: CatalogSchema;
  changeDefinition: (field: "name" | "description" | "grain", value: string) => void;
  changeProperty: (id: string, changes: Partial<Property>) => void;
  path?: string;
}) {
  const limit = schema.$defs.text.maxLength;
  const prefix = useId();
  return <>
    <div className="form-grid">
      <Field label="Definition name" path={path && `${path}.name`} value={definition.name} limit={limit} change={value => changeDefinition("name", value)} />
      <Field label="Definition description" path={path && `${path}.description`} value={definition.description} limit={limit} multiline change={value => changeDefinition("description", value)} />
      <Field label="Definition grain" path={path && `${path}.grain`} value={definition.grain} limit={limit} multiline change={value => changeDefinition("grain", value)} />
    </div>
    <h3>Existing properties</h3>
    {definition.properties.length === 0 && <p className="hint">This definition has no properties. Use New property to add a mapped property.</p>}
    <div className="property-forms">{definition.properties.map((property, index) =>
      <fieldset key={property.id}>
        <legend>{property.id}</legend>
        <Field label="Property name" path={path && `${path}.properties.${index}.name`} value={property.name} limit={limit} change={value => changeProperty(property.id, { name: value })} />
        <Field label="Property description" path={path && `${path}.properties.${index}.description`} value={property.description} limit={limit} multiline change={value => changeProperty(property.id, { description: value })} />
        <label>Data type<select id={`${prefix}-${index}-type`} aria-label="Data type" value={property.data_type} data-field-path={path && `${path}.properties.${index}.data_type`}
          onChange={event => changeProperty(property.id, { data_type: event.target.value })}>
          {schema.$defs.property.properties.data_type.enum.map(type => <option key={type}>{type}</option>)}
        </select></label>
        <Field label="Unit (blank = not declared)" path={path && `${path}.properties.${index}.unit`} value={property.unit ?? ""} limit={limit} required={false}
          change={value => changeProperty(property.id, { unit: value.trim() ? value : null })} />
        <label className="checkbox"><input id={`${prefix}-${index}-nullable`} type="checkbox" checked={property.nullable} disabled={keys.includes(property.id)} data-field-path={path && `${path}.properties.${index}.nullable`}
          onChange={event => changeProperty(property.id, { nullable: event.target.checked })} />
          Nullable{keys.includes(property.id) ? " (key properties must be non-nullable)" : ""}</label>
        <Field label="Null semantics" path={path && `${path}.properties.${index}.null_semantics`} value={property.null_semantics} limit={limit} multiline change={value => changeProperty(property.id, { null_semantics: value })} />
        <p className="hint">Mapped column: <code>{definition.binding.property_columns[property.id]}</code> (read only)</p>
      </fieldset>)}</div>
  </>;
}
