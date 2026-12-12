import type { DependencyResult } from "./api";

export function DependencyAnswer({ result, label = "Synthetic dependency result", statusLabel = "Synthetic question result" }: {
  result: DependencyResult; label?: string; statusLabel?: string;
}) {
  return <section aria-label={label}>
    <h3>{result.question}</h3>
    <p className="notice" role="status" aria-label={statusLabel}>{result.answer}</p>
    <dl>
      <dt>Use case</dt><dd>{result.assignment.use_case_id}</dd>
      <dt>Assignment revision</dt><dd>{result.assignment.revision}</dd>
      <dt>Ontology</dt><dd>{result.catalog.catalog_id} / {result.catalog.catalog_version}</dd>
      <dt>Source</dt><dd>{result.source.source_id} / {result.source.object_schema}.{result.source.object_name}</dd>
      <dt>Snapshot</dt><dd>{result.source.snapshot.column}: {result.source.snapshot.value}</dd>
      <dt>Dataset</dt><dd>{result.source.dataset_version}</dd>
      <dt>Calculation</dt><dd>{result.source.calculation_version}</dd>
      <dt>Mock program scope</dt><dd>{result.authorized_program_scope.join(", ")}</dd>
    </dl>
    <h3>Checked synthetic evidence</h3>
    {result.evidence.length === 0 && <p>No matching evidence in the authorized snapshot; this is not proof of no global impact.</p>}
    <ol aria-label="Synthetic evidence">{result.evidence.map(row => <li key={row.bom_id}>
      {row.bom_id}: {row.supplier_id} &rarr; {row.part_id} &rarr; {row.program_id}
    </li>)}</ol>
    <ul>{result.limitations.map(item => <li key={item}>{item}</li>)}</ul>
    <p className="hint">This answer uses the pin resolved at request start. Run again to resolve current assignments and publication state; this is not ongoing authorization.</p>
  </section>;
}
