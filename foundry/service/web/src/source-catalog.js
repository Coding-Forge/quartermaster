const fields = (value, names) => value !== null && typeof value === "object"
  && !Array.isArray(value) && Object.keys(value).length === names.length
  && names.every((name) => Object.hasOwn(value, name));
const text = (value, maximum = 128) => typeof value === "string"
  && value.trim().length > 0 && value.length <= maximum;
const positive = (value) => Number.isSafeInteger(value) && value > 0;
const hash = (value) => typeof value === "string" && value.length === 64 && /^[0-9a-f]{64}$/.test(value);
const uuid = (value) => typeof value === "string"
  && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
const list = (value, check, maximum = 200) => Array.isArray(value)
  && value.length <= maximum && value.every(check);
const matches = (value, pattern) => typeof value === "string" && pattern.exec(value)?.[0] === value;
// Response field constraints from the shared contract's catalog authority;
// this UI does not accept or validate catalog documents.
const logicalId = (value) => text(value) && matches(value, /^[a-z][a-z0-9]*([._-][a-z0-9]+)*$/);
const version = (value) => text(value)
  && matches(value, /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/);
const supplierId = (value) => matches(value, /^DEMO-SUP-[0-9]{3,8}$/);
const programId = (value) => matches(value, /^DEMO-PROG-[0-9]{3,8}$/);
const partId = (value) => matches(value, /^DEMO-PART-[0-9]{3,8}$/);
const bomId = (value) => matches(value, /^DEMO-BOM-[0-9]{3,8}$/);
const compare = (left, right) => left < right ? -1 : left > right ? 1 : 0;
const orderedUnique = (values, comparator = compare) => values.every((value, index) =>
  index === 0 || comparator(values[index - 1], value) < 0);
const identifiers = (value, check, maximum) => list(value, check, maximum) && orderedUnique(value);
const compareFacts = (left, right) => {
  for (const field of ["program_id", "part_number", "bom_id", "supplier_id", "bom_quantity", "sole_source"]) {
    const difference = compare(left[field], right[field]);
    if (difference) return difference;
  }
  return 0;
};

export class SourceCatalogError extends Error {}

function requireValid(condition) {
  if (!condition) throw new SourceCatalogError("The service returned an unexpected source-catalog response.");
}

function validateSourceCatalogEnvelope(result) {
  requireValid(fields(result, ["request_id", "status", "answer", "routing", "tool_result"])
    && uuid(result.request_id) && text(result.answer, 16000)
    && fields(result.routing, ["workflow", "source_scope"])
    && result.routing.workflow === "source_catalog" && text(result.routing.source_scope, 256));
}

export function validateSourceCatalogGuidance(result) {
  validateSourceCatalogEnvelope(result);
  requireValid(["clarification", "unsupported"].includes(result.status) && result.tool_result === null);
  return result;
}

export function validateSourceCatalogResult(result) {
  validateSourceCatalogEnvelope(result);
  requireValid(["answered", "no_matching_authorized_evidence"].includes(result.status));
  const tool = result.tool_result;
  requireValid(fields(tool, ["format", "status", "supplier_id", "authorized_program_scope",
    "programs", "facts", "schedule_impact_calculated", "provenance", "limitations"])
    && tool.format === "source-dependency-answer-v1" && tool.status === result.status
    && supplierId(tool.supplier_id) && identifiers(tool.authorized_program_scope, programId, 50)
    && tool.authorized_program_scope.length > 0
    && tool.schedule_impact_calculated === false
    && list(tool.limitations, (item) => text(item, 2000), 20) && tool.limitations.length > 0
    && list(tool.programs, (program) => fields(program, ["program_id", "part_ids"])
      && programId(program.program_id) && tool.authorized_program_scope.includes(program.program_id)
      && identifiers(program.part_ids, partId, 200) && program.part_ids.length > 0, 50)
    && orderedUnique(tool.programs, (left, right) => compare(left.program_id, right.program_id))
    && list(tool.facts, (fact) => fields(fact, ["supplier_id", "program_id", "part_number",
      "bom_id", "bom_quantity", "sole_source"])
      && fact.supplier_id === tool.supplier_id && programId(fact.program_id)
      && tool.authorized_program_scope.includes(fact.program_id)
      && partId(fact.part_number) && bomId(fact.bom_id)
      && positive(fact.bom_quantity) && fact.bom_quantity <= 2147483647
      && typeof fact.sole_source === "boolean")
    && orderedUnique(tool.facts, compareFacts));
  const programs = new Map(tool.programs.map((program) => [program.program_id, new Set(program.part_ids)]));
  requireValid(programs.size === tool.programs.length
    && (tool.facts.length > 0) === (result.status === "answered")
    && (tool.programs.length > 0) === (result.status === "answered"));
  const seen = new Set();
  const recorded = new Map();
  const parts = new Map();
  const edges = new Map();
  const boms = new Map();
  for (const fact of tool.facts) {
    const key = JSON.stringify([fact.program_id, fact.part_number, fact.bom_id]);
    requireValid(programs.get(fact.program_id)?.has(fact.part_number) && !seen.has(key));
    const edge = JSON.stringify([fact.program_id, fact.part_number]);
    const edgeValue = JSON.stringify([fact.bom_id, fact.bom_quantity]);
    const bomValue = JSON.stringify([fact.supplier_id, fact.program_id, fact.part_number]);
    requireValid((!parts.has(fact.part_number) || parts.get(fact.part_number) === fact.sole_source)
      && (!edges.has(edge) || edges.get(edge) === edgeValue)
      && (!boms.has(fact.bom_id) || boms.get(fact.bom_id) === bomValue));
    parts.set(fact.part_number, fact.sole_source);
    edges.set(edge, edgeValue);
    boms.set(fact.bom_id, bomValue);
    seen.add(key);
    if (!recorded.has(fact.program_id)) recorded.set(fact.program_id, new Set());
    recorded.get(fact.program_id).add(fact.part_number);
  }
  for (const [program, parts] of programs) {
    requireValid(recorded.get(program)?.size === parts.size
      && [...parts].every((part) => recorded.get(program).has(part)));
  }
  const provenance = tool.provenance;
  requireValid(fields(provenance, ["pin", "catalog_id", "catalog_version", "catalog_status",
    "origin", "source_id", "object_schema", "object_name", "snapshot", "dataset_version",
    "calculation_version", "metadata_capture_sha256", "source_inspection_capture_sha256"])
    && provenance.catalog_status === "draft" && provenance.origin === "source-derived"
    && provenance.snapshot === "2026-12-01"
    && logicalId(provenance.catalog_id) && logicalId(provenance.source_id)
    && version(provenance.catalog_version)
    && provenance.object_schema === "dbo" && provenance.object_name === "qm_gold_exposure_evidence"
    && provenance.dataset_version === "quartermaster-starter-v1"
    && provenance.calculation_version === "direct-dependency-v1"
    && hash(provenance.metadata_capture_sha256) && hash(provenance.source_inspection_capture_sha256));
  const pin = provenance.pin;
  requireValid(fields(pin, ["artifact_id", "artifact_version", "artifact_sha256",
    "source_registry_id", "source_registry_revision", "admission_revision"])
    && logicalId(pin.artifact_id) && version(pin.artifact_version) && hash(pin.artifact_sha256)
    && logicalId(pin.source_registry_id) && positive(pin.source_registry_revision)
    && positive(pin.admission_revision));
  return result;
}

export function presentSourceCatalog(result) {
  const tool = result.tool_result;
  const source = tool.provenance;
  const pin = source.pin;
  return {
    conclusion: result.answer,
    facts: tool.facts.map((fact) =>
      `${fact.program_id}: part ${fact.part_number}, supplier ${fact.supplier_id}, BOM ${fact.bom_id}, BOM quantity ${fact.bom_quantity}; sole-source: ${fact.sole_source ? "yes" : "no"}.`),
    context: [
      "SOURCE-DERIVED DRAFT METADATA. Operator admission is not published approval.",
      `Source scope: ${result.routing.source_scope}. Supplier: ${tool.supplier_id}. Authorized programs: ${tool.authorized_program_scope.join(", ")}.`,
      `Catalog: ${source.catalog_id}, version ${source.catalog_version} (${source.catalog_status}; ${source.origin}).`,
      `Source: ${source.source_id}; object: ${source.object_schema}.${source.object_name}; snapshot: ${source.snapshot}.`,
      `Dataset version: ${source.dataset_version}; calculation version: ${source.calculation_version}.`,
      `Artifact pin: ${pin.artifact_id}, version ${pin.artifact_version}; SHA-256: ${pin.artifact_sha256}.`,
      `Source registry: ${pin.source_registry_id}, revision ${pin.source_registry_revision}; admission revision: ${pin.admission_revision}.`,
      `Metadata capture SHA-256: ${source.metadata_capture_sha256}; source inspection capture SHA-256: ${source.source_inspection_capture_sha256}.`,
    ].join(" "),
    limitation: [
      "Only checked dependency facts within the returned authorized scope and pinned source are shown. No match is not proof of zero dependencies globally.",
      "No supplier delay days, material readiness, or program schedule slip were calculated.",
      ...tool.limitations,
    ].join(" "),
  };
}
