import type { Definition, Entity, Relationship } from "./api";

export function CatalogDetails({ definition, level = 2 }: { definition: Definition | undefined; level?: 2 | 4 }) {
  const Heading = level === 2 ? "h2" : "h4";
  const Subheading = level === 2 ? "h3" : "h5";
  if (!definition) return <aside className="details"><h2>Definition details</h2><p>Select an item from the map or list.</p></aside>;
  const entity = "key" in definition ? definition as Entity : null;
  const relationship = "source" in definition ? definition as Relationship : null;
  return <aside className="details" aria-label="Definition details">
    <span className="eyebrow">{entity ? "Entity type" : "Relationship type"}</span>
    <Heading>{definition.name}</Heading><code>{definition.id}</code>
    <p>{definition.description}</p>
    <Subheading>Identity &amp; meaning</Subheading>
    {entity && <><p><strong>Key:</strong> {entity.key.join(", ")}</p>
      <p><strong>Aliases:</strong> {entity.synonyms.join(", ") || "None declared"}</p></>}
    {relationship && <dl>
      <dt>Direction</dt><dd>{relationship.source.entity_type_id} &rarr; {relationship.target.entity_type_id}</dd>
      <dt>Targets per source</dt><dd>{relationship.cardinality.targets_per_source}</dd>
      <dt>Sources per target</dt><dd>{relationship.cardinality.sources_per_target}</dd>
    </dl>}
    <p className="hint">{definition.grain}</p>
    <Subheading>Properties ({definition.properties.length})</Subheading>
    {definition.properties.length === 0 && <p className="hint">No relationship properties declared.</p>}
    {definition.properties.map(property => <article className="property" key={property.id}>
      <strong>{property.name}</strong><code>{property.id}</code>
      <p>{property.description}</p>
      <p className="hint">{property.data_type} &middot; {property.nullable ? "Nullable" : "Required"} &middot; Unit: {property.unit ?? "Not declared"}</p>
      <p className="hint">{property.null_semantics}</p>
      <p className="mapping">Column: <code>{definition.binding.property_columns[property.id]}</code></p>
    </article>)}
    <Subheading>Source mapping</Subheading>
    <p><code>{definition.binding.source_id}</code></p>
    <p><code>{definition.binding.object_schema}.{definition.binding.object_name}</code></p>
    <p className="hint">A mapping does not grant source or row access.</p>
  </aside>;
}
