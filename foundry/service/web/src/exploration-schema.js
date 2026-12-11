export class ExplorationSchemaError extends Error {}

const identifier = /^[A-Za-z_][A-Za-z0-9_]{0,127}$/;
const types = new Set(["bigint", "bit", "date", "int", "smallint", "tinyint", "char", "nchar", "varchar", "nvarchar"]);
const distinct = (names) => new Set(names.map((name) => name.toLowerCase())).size === names.length;

function validViews(views) {
  return Array.isArray(views) && views.length <= 8
    && views.every((view) => typeof view?.name === "string" && /^dbo\.[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(view.name)
      && Array.isArray(view.columns) && view.columns.length > 0 && view.columns.length <= 16
      && view.columns.every((column) => typeof column?.name === "string" && identifier.test(column.name)
        && types.has(column.type))
      && distinct(view.columns.map((column) => column.name)))
    && distinct(views.map((view) => view.name));
}

export async function getExplorationSchema(token) {
  const response = await fetch("/exploration/schema", {
    headers: { Authorization: `Bearer ${token}` },
    credentials: "omit", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(60000),
  });
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    const id = typeof result?.detail === "string"
      && result.detail.match(/Request ID: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i);
    const message = {
      401: "Sign in again before viewing available data.",
      403: "Your account cannot access available exploration data.",
      429: "Exploration is busy. Try again later.",
    }[response.status] || "Available data could not be loaded. Try again later.";
    throw new ExplorationSchemaError(`${message}${id ? ` Request ID: ${id[1]}` : ""}`);
  }
  if (!validViews(result?.views)) {
    throw new ExplorationSchemaError("Available data returned an unexpected response.");
  }
  return result.views;
}

export function renderExplorationSchema(container, views) {
  for (const view of views) {
    const section = document.createElement("section");
    const heading = document.createElement("h3");
    heading.textContent = view.name;
    const columns = document.createElement("ul");
    for (const column of view.columns) {
      const item = document.createElement("li");
      item.textContent = `${column.name} (${column.type})`;
      columns.append(item);
    }
    section.append(heading, columns);
    container.append(section);
  }
}
