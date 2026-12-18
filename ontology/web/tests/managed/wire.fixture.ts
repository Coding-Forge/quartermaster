// Independent frozen managed wire fixture, not an implementation DTO/parser.
// No entry URL, bootstrap decision, source mapping, data grant or server is
// invented here. Component scenarios await the frontend AUTHOR STOP handoff.
import { test as base, expect } from "@playwright/test";
import type { Route } from "@playwright/test";
import { readFileSync } from "node:fs";

type Json = any;
export type CapturedCell = { type: string; value: string | boolean | null };
export type CapturedRow = Record<string, CapturedCell>;
type Capture = {
  typed_values: CapturedCell[];
  objects: {
    schema: string;
    object: string;
    capture_sha256: string;
    observed_at_utc: string;
    row_count: number;
    logical_keys: string[][];
    columns: [string, string, number, number, number, boolean][];
    rows: number[][];
  }[];
};

const captured = JSON.parse(readFileSync(new URL(
  "../../../contracts/fixtures/managed-business/actual-source-business-rows.json",
  import.meta.url,
), "utf8")) as Capture;

/** Fresh exact cells; no number conversion, float admission or inferred joins. */
export function capturedObject(name: string) {
  const object = captured.objects.find(item => item.object === name);
  if (!object) throw new Error("Uncaptured business object requested by test");
  return {
    schema: object.schema,
    object: object.object,
    capture_sha256: object.capture_sha256,
    observed_at_utc: object.observed_at_utc,
    logical_keys: structuredClone(object.logical_keys),
    columns: structuredClone(object.columns),
    rows: object.rows.map(indices => Object.fromEntries(
      indices.map((index, column) => [
        object.columns[column][0], structuredClone(captured.typed_values[index]),
      ]),
    ) as CapturedRow),
  };
}

/** Filter existing captured rows only; it is NOT an authorization policy. */
export function capturedProgramRows(name: string, program: string): CapturedRow[] {
  const object = capturedObject(name);
  if (!object.columns.some(column => column[0] === "ProgramId"))
    throw new Error("Program scope is unmapped for this object; no inferred grant");
  return object.rows.filter(row =>
    row.ProgramId.type === "str" && row.ProgramId.value === program);
}

export const prefix = "/ontology/v1";
const mode = "source-backed-managed";
const contract = "ontology-managed-records-v1";

export type Call = {
  method: string;
  path: string;
  query: [string, string][];
  headers: Record<string, string>;
  body: Json;
};
export type Reply = {
  status: number;
  data?: Json;
  error?: {
    code: string;
    outcome: "read" | "not-applied" | "unknown";
    issues: Json[];
    conflict: Json | null;
  };
  // Deliberate structural faults for client rejection tests, not business data.
  corrupt?: "mode" | "contract" | "request-id";
  abort?: boolean;
};
type Planned = {
  method: string;
  path: string | RegExp;
  query: [string, string][];
  reply: Reply | ((call: Call) => Reply);
  wait?: Promise<void>;
  delivered?: () => void;
};

export const success = (data: Json, status = 200): Reply => ({ status, data });
export const failure = (
  code: string,
  status: number,
  outcome: "read" | "not-applied" | "unknown" = "read",
  conflict: Json | null = null,
): Reply => ({ status, error: { code, outcome, issues: [], conflict } });

export class ManagedWire {
  readonly calls: Call[] = [];
  readonly blocked: string[] = [];
  readonly planned: Planned[] = [];
  private readonly releases: (() => void)[] = [];
  private readonly heads = new Map<string, Reply>();
  private sequence = 0;

  constructor(readonly origin: string) {}

  once(method: string, path: Planned["path"], reply: Planned["reply"], query: [string, string][] = []) {
    this.planned.push({ method, path, query, reply });
  }

  hold(method: string, path: Planned["path"], reply: Planned["reply"], query: [string, string][] = []) {
    let release!: () => void;
    const wait = new Promise<void>(resolve => { release = resolve; });
    let deliveryComplete!: () => void;
    const delivered = new Promise<void>(resolve => { deliveryComplete = resolve; });
    this.releases.push(release);
    this.planned.push({ method, path, query, reply, wait, delivered: deliveryComplete });
    return Object.assign(release, { delivered });
  }

  writes() { return this.calls.filter(call => call.method !== "GET"); }
  releaseAll() { this.releases.forEach(release => release()); }
  // Model an independently advanced current head, while exact historical
  // revisions remain queued explicitly. No production import/store is implied.
  currentHead(path: string, data: Json) { this.heads.set(path, success(data)); }

  async respond(route: Route) {
    const request = route.request();
    const url = new URL(request.url());
    const call: Call = {
      method: request.method(),
      path: url.pathname.slice(prefix.length),
      query: [...url.searchParams.entries()],
      headers: await request.allHeaders(),
      body: request.postData() ? request.postDataJSON() : null,
    };
    this.calls.push(call);
    if (call.method === "GET" && call.query.length === 0 && this.heads.has(call.path))
      return this.deliver(route, this.heads.get(call.path)!);
    const expected = this.planned.shift();
    if (!expected || expected.method !== call.method ||
        !(typeof expected.path === "string" ? expected.path === call.path : expected.path.test(call.path)) ||
        JSON.stringify([...expected.query].sort()) !== JSON.stringify([...call.query].sort())) {
      this.blocked.push(`${call.method} ${url.pathname}${url.search}`);
      return route.abort("blockedbyclient");
    }
    await expected.wait;
    const reply = typeof expected.reply === "function" ? expected.reply(call) : expected.reply;
    await this.deliver(route, reply);
    expected.delivered?.();
  }

  private async deliver(route: Route, reply: Reply) {
    if (reply.abort) return route.abort("connectionreset");
    const requestId = `00000000-0000-4000-8000-${(++this.sequence).toString(16).padStart(12, "0")}`;
    const envelope: Json = { mode, contract, request_id: requestId };
    if (reply.status >= 400) envelope.error = reply.error;
    else envelope.data = reply.data;
    if (reply.corrupt === "mode") envelope.mode = "synthetic-cloud-pilot";
    if (reply.corrupt === "contract") envelope.contract = "ontology-v1-proposed";
    if (reply.corrupt === "request-id")
      envelope.request_id = "ffffffff-ffff-4fff-8fff-ffffffffffff";
    return route.fulfill({
      status: reply.status,
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "X-Ontology-Mode": mode,
        "X-Ontology-Contract": contract,
        "X-Request-ID": requestId,
        ...(reply.status === 401 ? { "WWW-Authenticate": "Bearer" } : {}),
      },
      body: JSON.stringify(envelope),
    });
  }
}

export const test = base.extend<{ managedWire: ManagedWire }>({
  managedWire: async ({ context, baseURL }, use) => {
    // The existing Playwright configuration owns port 8772 and must never
    // reuse an existing server. A later handoff selects the managed assets.
    if (!baseURL || new URL(baseURL).origin !== "https://127.0.0.1:8772")
      throw new Error("Managed browser tests require their configured owned loopback server");
    const fixture = new ManagedWire(new URL(baseURL).origin);
    await context.routeWebSocket("**/*", socket => {
      fixture.blocked.push(socket.url());
      socket.close();
    });
    await context.route("**/*", async route => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin === fixture.origin && url.pathname.startsWith(prefix + "/"))
        return fixture.respond(route);
      // Same-origin assets only; no pilot/local API, identity or cloud fallback.
      if (url.origin === fixture.origin && request.method() === "GET" && (
        url.pathname === "/" || url.pathname === "/favicon.ico" ||
        /^\/assets\/[\w.-]+\.(js|css)$/.test(url.pathname)
      )) return route.continue();
      fixture.blocked.push(`${request.method()} ${url.origin}${url.pathname}`);
      return route.abort("blockedbyclient");
    });
    try { await use(fixture); }
    finally {
      fixture.releaseAll();
      expect(fixture.blocked, "No unexpected transport, legacy route or external I/O").toEqual([]);
      expect(fixture.planned, "All explicitly planned wire requests were exercised").toEqual([]);
      for (const call of fixture.calls) {
        for (const header of ["x-demo-actor", "x-local-identity", "x-actor", "x-user-id",
          "x-user-oid", "x-roles", "x-grants", "x-ms-client-principal", "cookie"])
          expect(call.headers[header], `Browser must not assert ${header}`).toBeUndefined();
        if (call.method !== "GET")
          expect(call.headers["idempotency-key"]).toMatch(
            /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/,
          );
      }
    }
  },
});
export { expect } from "@playwright/test";
