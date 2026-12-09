const count = (value, noun) => `${value} ${noun}${value === 1 ? "" : "s"}`;
const text = (value) => typeof value === "string" && value.length > 0;
const strings = (value) => Array.isArray(value) && value.every(text);
const nonnegative = (value) => Number.isInteger(value) && value >= 0;

export function presentAnswer(result) {
  const tool = result.tool_result;
  const fallback = { conclusion: result.answer, facts: [], context: "", limitation: "" };
  if (!tool || !text(tool.as_of_date) || !strings(tool.authorized_program_scope)
      || tool.schedule_impact_calculated !== false) return fallback;
  const context = `Synthetic snapshot: ${tool.as_of_date}. Authorized programs: ${tool.authorized_program_scope.join(", ")}.`;

  if (tool.overview_type === "supply_dependency_overview"
      && ["ok", "no_matching_evidence"].includes(tool.status)
      && [tool.supplier_count, tool.part_count, tool.dependency_count, tool.open_po_count,
        tool.sole_source_part_count, tool.eol_part_count].every(nonnegative)
      && Array.isArray(tool.suppliers)
      && tool.suppliers.every((supplier) => text(supplier.supplier_id) && strings(supplier.part_ids))) {
    return {
      conclusion: result.answer,
      facts: tool.suppliers.map((supplier) => `${supplier.supplier_id}: ${supplier.part_ids.join(", ")}.`),
      context,
      limitation: "Dependency snapshot only, not an inventory balance or material-coverage assessment. Distinct parts and contextual open POs are counted once; quantities are not summed. Missing evidence is not proof of no risk. Ask a supplier-delay question to examine allocated material readiness.",
    };
  }

  if (Array.isArray(tool.programs) && text(tool.supplier_id)
      && nonnegative(tool.hypothetical_delay_days)
      && ["ok", "no_matching_exposure"].includes(tool.status)) {
    if (!tool.programs.every((program) => text(program.program_id)
        && Array.isArray(program.evidence)
        && program.evidence.every((part) => text(part.part_number) && typeof part.sole_source === "boolean"))) return fallback;
    const programs = tool.programs;
    const first = programs[0];
    let conclusion;
    if (!first) {
      conclusion = `No matching dependency exposure to ${tool.supplier_id} was found in your authorized programs for this snapshot.`;
    } else if (programs.length === 1 && first.evidence.length === 1) {
      const part = first.evidence[0];
      conclusion = `${first.program_id} is exposed to ${tool.supplier_id} through ${part.sole_source ? "sole-source " : ""}part ${part.part_number}.`;
    } else {
      const names = programs.map((program) => program.program_id).join(", ");
      conclusion = `${names} ${programs.length === 1 ? "is" : "are"} exposed to ${tool.supplier_id} through the recorded part dependencies below.`;
    }
    return {
      conclusion,
      facts: programs.map((program) => `${program.program_id} depends on ${program.evidence.map((part) =>
        `${part.part_number}${part.sole_source ? " (sole-source)" : ""}${part.lifecycle_status === "EOL" ? " (EOL status)" : ""}`).join(", ")}.`),
      context,
      limitation: `${programs.length ? "" : "No match is not proof of no impact: the supplier or snapshot may be missing, or no dependency may be visible within your scope. "}`
        + `The ${tool.hypothetical_delay_days}-day supplier delay is hypothetical, not a calculated program delay. This dependency response alone does not assess inventory or schedule buffers.`,
    };
  }

  if (text(tool.program_id) && nonnegative(tool.horizon_months)
      && text(tool.horizon_end_date) && Array.isArray(tool.parts)
      && strings(tool.unknown_eol_part_ids) && strings(tool.already_eol_part_ids)
      && tool.parts.every((part) => text(part.part_number) && text(part.supplier_id) && text(part.end_of_life_date))
      && ["ok", "no_matching_obsolescence", "no_snapshot_data"].includes(tool.status)) {
    const parts = tool.parts;
    const window = `${tool.horizon_months}-month window`;
    let conclusion;
    if (tool.status === "no_snapshot_data") {
      conclusion = `No lifecycle snapshot data was found for ${tool.program_id} on ${tool.as_of_date}, so an end-of-life assessment is unavailable.`;
    } else if (parts.length === 1) {
      conclusion = `${parts[0].part_number}, a sole-source part on ${tool.program_id}, has a recorded end-of-life date of ${parts[0].end_of_life_date}, within the requested ${window}.`;
    } else if (parts.length) {
      conclusion = `${count(parts.length, "sole-source part")} on ${tool.program_id} have recorded end-of-life dates within the requested ${window}.`;
    } else {
      conclusion = `No sole-source parts on ${tool.program_id} have recorded end-of-life dates within the requested ${window}.`;
    }
    const facts = parts.map((part) => `${part.part_number} from ${part.supplier_id}: recorded end-of-life date ${part.end_of_life_date}.`);
    if (tool.already_eol_part_ids.length) facts.push(`Already past recorded end of life at the snapshot (outside this window): ${tool.already_eol_part_ids.join(", ")}.`);
    if (tool.unknown_eol_part_ids.length) facts.push(`End-of-life date unknown: ${tool.unknown_eol_part_ids.join(", ")}.`);
    return {
      conclusion, facts,
      context: `${context} Window: ${tool.as_of_date} through ${tool.horizon_end_date}, inclusive.`,
      limitation: "Recorded end-of-life dates are not predictions. Missing dates are unknown, and finding no matches does not prove an absence of obsolescence risk. Approved alternatives, inventory, and program schedule impact have not been assessed.",
    };
  }

  if (text(tool.supplier_id) && tool.risk_score_calculated === false
      && [tool.part_count, tool.sole_source_part_count, tool.eol_part_count,
        tool.open_po_count, tool.overdue_open_po_count].every(nonnegative)
      && ["ok", "no_matching_evidence"].includes(tool.status)) {
    if (tool.status === "no_matching_evidence") {
      return {
        conclusion: `No matching evidence was found to assess ${tool.supplier_id}'s indicators within your authorized programs for this snapshot.`,
        facts: [], context,
        limitation: "This is not proof of no risk: the supplier or snapshot may be missing, or no dependency may be visible within your scope. No supplier risk score, ranking, or schedule impact was calculated.",
      };
    }
    return {
      conclusion: `For ${tool.supplier_id}, the recorded indicators are ${count(tool.sole_source_part_count, "sole-source part")}, ${count(tool.eol_part_count, "part")} with EOL status, and ${count(tool.overdue_open_po_count, "overdue open purchase order")}.`,
      facts: [
        `${tool.sole_source_part_count} of ${count(tool.part_count, "distinct part")} ${tool.part_count === 1 ? "is" : "are"} sole-source.`,
        `${tool.eol_part_count} of ${count(tool.part_count, "distinct part")} ${tool.part_count === 1 ? "has" : "have"} EOL status at the snapshot.`,
        tool.open_po_count
          ? `${tool.overdue_open_po_count} of ${count(tool.open_po_count, "open purchase order")} ${tool.open_po_count === 1 ? "is" : "are"} overdue. Orders due on the snapshot date are not overdue.`
          : "No open purchase orders were found, so overdue performance cannot be assessed.",
      ],
      context,
      limitation: "These are evidence-only indicators, not a calculated risk score, an explanation of the illustrative supplier score, or a supplier ranking. Purchase orders are supplier/part context, not program allocations. Quality, financial health, inventory, alternatives, and schedule impact have not been assessed.",
    };
  }
  return fallback;
}
