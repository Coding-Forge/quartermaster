const view = "dbo.qm_exploration_program_001";
const columns = ["ProgramId", "AsOfDate", "SupplierId", "PartId"];
const requestId = /Request ID: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i;

export class ExplorationCheckError extends Error {}

export async function checkExploration(token) {
  async function check(path, name, { sql, expected = 200, matches }) {
    let response;
    try {
      response = await fetch(path, {
        method: sql ? "POST" : "GET",
        headers: { Authorization: `Bearer ${token}`, ...(sql && { "Content-Type": "application/json" }) },
        ...(sql && { body: JSON.stringify({ sql }) }),
        credentials: "omit", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(60000),
      });
    } catch {
      throw new ExplorationCheckError(`${name}: no response. Check connectivity and try again.`);
    }

    const body = await response.json().catch(() => null);
    if (response.status !== expected) {
      const id = typeof body?.detail === "string" && body.detail.match(requestId);
      throw new ExplorationCheckError(`${name}: unexpected HTTP ${response.status}.${id ? ` Request ID: ${id[1]}` : ""}`);
    }
    if (!matches(body)) throw new ExplorationCheckError(`${name}: unexpected result.`);
  }

  const same = (left, right) => JSON.stringify(left) === JSON.stringify(right);
  await check("/exploration/schema", "Schema discovery", {
    matches: (body) => Array.isArray(body?.views) && body.views.length === 1
      && body.views[0]?.name === view && Array.isArray(body.views[0].columns)
      && same(body.views[0].columns.map((column) => column?.name), columns),
  });
  for (const [program, rows] of [["001", [["DEMO-SUP-001", "DEMO-PART-001"]]], ["002", []], ["003", []]]) {
    await check("/exploration/query", `Program ${program} lookup`, {
      sql: `SELECT SupplierId, PartId FROM ${view} WHERE ProgramId = 'DEMO-PROG-${program}'`,
      matches: (body) => body?.view === view && same(body.columns, ["SupplierId", "PartId"])
        && same(body.rows, rows) && body.truncated === false,
    });
  }
  for (const [name, source] of [
    ["Base table denial", "dbo.qm_exploration_fixture"],
    ["Unassigned view denial", `${view}_restricted`],
  ]) {
    await check("/exploration/query", name, {
      sql: `SELECT ProgramId FROM ${source}`,
      expected: 422,
      matches: (body) => body?.detail === "Query is outside the supported exploration contract.",
    });
  }
}
