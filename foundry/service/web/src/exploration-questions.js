export class ExplorationQuestionError extends Error {}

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
  const evidence = result?.evidence;
  if (typeof result?.answer !== "string" || !result.answer.trim()
    || !(result.status === "unsupported" ? evidence === null
      : ["answered", "no_evidence"].includes(result.status)
        && typeof evidence?.view === "string" && /^dbo\.[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(evidence.view)
        && typeof evidence?.truncated === "boolean" && Array.isArray(evidence.rows)
        && evidence.rows.length <= 100 && (evidence.rows.length > 0) === (result.status === "answered")
        && evidence.rows.every((row) => Array.isArray(row) && row.length === 2
          && row.every((value) => typeof value === "string" && value.trim())))) {
    throw new ExplorationQuestionError("Exploration returned an unexpected response.");
  }
  return result;
}
