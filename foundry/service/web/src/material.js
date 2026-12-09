const integer = (value) => Number.isInteger(value) && value >= 0;
const date = (value) => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
const daysBetween = (start, end) => (Date.parse(end) - Date.parse(start)) / 86400000;

export function presentMaterial(result) {
  const assessment = result.material_readiness;
  if (assessment === undefined) return null;
  const exposure = result.tool_result;
  if (!assessment || assessment.calculation_version !== "allocated-material-readiness-v1"
      || assessment.schedule_impact_calculated !== false
      || assessment.supplier_id !== exposure.supplier_id
      || assessment.as_of_date !== exposure.as_of_date
      || assessment.hypothetical_delay_days !== exposure.hypothetical_delay_days
      || JSON.stringify(assessment.authorized_program_scope) !== JSON.stringify(exposure.authorized_program_scope)
      || !Array.isArray(assessment.demands) || !Array.isArray(assessment.missing_planning_dependencies)
      || !["ok", "partial_planning_data", "no_planning_data", "no_dependency_exposure"].includes(assessment.status)) {
    throw new Error("Unexpected material assessment.");
  }
  const dependencies = new Set(exposure.programs.flatMap((program) =>
    program.evidence.map((part) => JSON.stringify([program.program_id, part.part_number, part.bom_id]))));
  const cards = assessment.demands.map((demand) => {
    if (!dependencies.has(JSON.stringify([demand.program_id, demand.part_number, demand.bom_id]))
        || ![demand.required_quantity, demand.reserved_on_hand_quantity, demand.allocated_po_quantity,
          demand.unallocated_quantity, demand.buffer_calendar_days].every(integer)
        || demand.required_quantity === 0 || demand.quantity_unit !== "EA"
        || demand.reserved_on_hand_quantity + demand.allocated_po_quantity + demand.unallocated_quantity !== demand.required_quantity
        || !date(demand.need_by_date) || !date(demand.latest_material_ready_date)
        || daysBetween(demand.need_by_date, demand.latest_material_ready_date) !== demand.buffer_calendar_days) {
      throw new Error("Unexpected material demand.");
    }
    for (const timing of [demand.baseline, demand.delayed]) {
      const unknown = demand.unallocated_quantity > 0;
      if (!timing || (unknown
        ? timing.status !== "insufficient_allocated_supply" || timing.material_ready_date !== null
          || timing.days_after_need_by !== null || timing.days_beyond_buffer !== null || timing.buffer_remaining_days !== null
        : !date(timing.material_ready_date)
          || ![timing.days_after_need_by, timing.days_beyond_buffer, timing.buffer_remaining_days].every(integer)
          || !["on_time_for_material_need", "within_material_buffer", "beyond_material_buffer"].includes(timing.status))) {
        throw new Error("Unexpected material timing.");
      }
      if (!unknown) {
        const late = Math.max(0, daysBetween(demand.need_by_date, timing.material_ready_date));
        const beyond = Math.max(0, late - demand.buffer_calendar_days);
        const status = late === 0 ? "on_time_for_material_need"
          : beyond === 0 ? "within_material_buffer" : "beyond_material_buffer";
        if (timing.days_after_need_by !== late || timing.days_beyond_buffer !== beyond
            || timing.buffer_remaining_days !== Math.max(0, demand.buffer_calendar_days - late)
            || timing.status !== status) {
          throw new Error("Inconsistent material timing.");
        }
      }
    }
    if (demand.unallocated_quantity
      ? demand.additional_days_beyond_buffer !== null
      : demand.additional_days_beyond_buffer !== Math.max(0, demand.delayed.days_beyond_buffer - demand.baseline.days_beyond_buffer)) {
      throw new Error("Inconsistent material comparison.");
    }
    const facts = [
      `Need: ${demand.required_quantity} EA by ${demand.need_by_date}. Reserved on-hand stock: ${demand.reserved_on_hand_quantity} EA. Allocated incoming PO supply: ${demand.allocated_po_quantity} EA.`,
      `Milestone ${demand.milestone_id}: ${demand.buffer_calendar_days} calendar days of material buffer; latest material readiness ${demand.latest_material_ready_date}.`,
    ];
    if (demand.unallocated_quantity) {
      facts.push(`${demand.unallocated_quantity} EA remains unallocated. Material completion, lateness, and buffer sufficiency are unknown.`);
    } else {
      if (!integer(demand.additional_days_beyond_buffer)) throw new Error("Unexpected material comparison.");
      facts.push(`Without the hypothetical delay, allocated material is ready ${demand.baseline.material_ready_date}; with it, material is ready ${demand.delayed.material_ready_date}.`);
      facts.push(`With the delay: ${demand.delayed.days_after_need_by} calendar days after need-by; ${demand.delayed.days_beyond_buffer} days beyond the latest material-readiness date; ${demand.delayed.buffer_remaining_days} buffer days remain.`);
      facts.push(`The baseline was already ${demand.baseline.days_beyond_buffer} days beyond the buffer. This scenario adds ${demand.additional_days_beyond_buffer} days beyond it.`);
    }
    return { title: `${demand.program_id} / ${demand.part_number} / ${demand.demand_id}`, facts };
  });
  let summary;
  if (cards.length === 1) {
    const demand = assessment.demands[0];
    if (demand.unallocated_quantity) {
      summary = `${demand.demand_id} has ${demand.unallocated_quantity} EA without allocated supply. The available data cannot establish material completion or buffer sufficiency.`;
    } else if (demand.delayed.status === "beyond_material_buffer") {
      summary = `For ${demand.part_number}, the ${assessment.hypothetical_delay_days}-day supplier-delay scenario puts allocated material readiness ${demand.delayed.days_beyond_buffer} calendar days beyond the latest material-readiness date.`;
    } else if (demand.delayed.status === "within_material_buffer") {
      summary = `Allocated material for ${demand.part_number} would be ready after its baseline need-by date, but within the ${demand.buffer_calendar_days}-day material buffer.`;
    } else {
      summary = `Allocated material for ${demand.part_number} would meet its need-by date even with the ${assessment.hypothetical_delay_days}-day supplier-delay scenario.`;
    }
  } else if (cards.length) {
    const late = assessment.demands.filter((demand) => demand.delayed.status === "beyond_material_buffer").length;
    const unknown = assessment.demands.filter((demand) => demand.unallocated_quantity > 0).length;
    summary = `${cards.length} modeled demands assessed: ${late} beyond their material buffers and ${unknown} with insufficient allocated supply to determine completion.`;
  } else {
    summary = assessment.status === "no_dependency_exposure"
      ? "No matching authorized dependency exposure was returned, so no material-readiness assessment was made. This is not proof of no impact."
      : "No matching planning data was found for the authorized dependencies. Inventory coverage and buffer sufficiency cannot be determined.";
  }
  const missing = assessment.missing_planning_dependencies.map((dependency) => {
    if (!dependencies.has(JSON.stringify([dependency.program_id, dependency.part_number, dependency.bom_id]))) {
      throw new Error("Unexpected missing planning dependency.");
    }
    return `No planning data for ${dependency.program_id} / ${dependency.part_number} (${dependency.bom_id}).`;
  });
  return {
    summary, cards, missing,
    limitation: "This is a reserved-material assessment, not a program delivery-slip forecast. Only explicitly allocated supply for modeled demands is used; unreserved stock is not reassigned. Material buffers are shared by milestone and must not be added across parts. No critical path, working calendar, or downstream activities are modeled.",
  };
}
