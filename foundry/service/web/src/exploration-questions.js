export class ExplorationQuestionError extends Error {}

const columnName = /^[A-Za-z_][A-Za-z0-9_]{0,127}$/;
const validCell = (value) => value === null || typeof value === "boolean"
  || typeof value === "string" || Number.isSafeInteger(value);

function validEvidence(evidence, answered) {
  const columns = evidence?.columns;
  const rows = evidence?.rows;
  return typeof evidence?.view === "string" && /^dbo\.[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(evidence.view)
    && typeof evidence.truncated === "boolean"
    && Array.isArray(columns) && columns.length > 0 && columns.length <= 16
    && columns.every((column) => typeof column === "string" && columnName.test(column))
    && new Set(columns.map((column) => column.toLowerCase())).size === columns.length
    && Array.isArray(rows) && rows.length <= 100 && (rows.length > 0) === answered
    && rows.every((row) => Array.isArray(row) && row.length === columns.length && row.every(validCell));
}

export function renderExplorationTable(table, { columns, rows }) {
  const headings = table.createTHead().insertRow();
  for (const column of columns) {
    const heading = document.createElement("th");
    heading.scope = "col";
    heading.textContent = column;
    headings.append(heading);
  }
  const body = table.createTBody();
  for (const row of rows) {
    const result = body.insertRow();
    for (const value of row) result.insertCell().textContent = value === null ? "Not recorded" : String(value);
  }
}

export function validateExplorationResult(result) {
  const evidence = result?.evidence;
  if (typeof result?.answer !== "string" || !result.answer.trim()
    || !(["unsupported", "clarification"].includes(result.status) ? evidence === null
      : ["answered", "no_evidence"].includes(result.status)
        && validEvidence(evidence, result.status === "answered"))) {
    throw new ExplorationQuestionError("Exploration returned an unexpected response.");
  }
  return result;
}

export async function askExploration(token, question) {
  const response = await fetch("/exploration/ask", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    credentials: "omit", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(180000),
  });
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    const id = typeof result?.detail === "string"
      && result.detail.match(/Request ID: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i);
    const message = {
      401: "Sign in again before exploring.",
      403: "Your account cannot access this exploration request.",
      429: "Exploration is busy. Try again later.",
    }[response.status] || "Exploration could not complete.";
    throw new ExplorationQuestionError(`${message}${id ? ` Request ID: ${id[1]}` : ""}`);
  }
  return validateExplorationResult(result);
}
