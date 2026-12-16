import { test as base, expect } from "@playwright/test";
import type { Route } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { SYNTHETIC_TOKEN } from "./msal.fixture";

// Independent §18 wire fixture. Never imports the pilot client/DTO/parser.
// The original synthetic definitions and schema are read, never rewritten.
export const original = JSON.parse(readFileSync(
  new URL("../../../contracts/fixtures/supply-chain.catalog.json", import.meta.url), "utf8",
));
const schemaBytes = readFileSync(new URL("../../../contracts/catalog.schema.json", import.meta.url));
const schema = JSON.parse(schemaBytes.toString("utf8"));
const sha = (value: string | Buffer) => createHash("sha256").update(value).digest("hex");
export const catalogId = original.catalog_id as string;
export const version = original.catalog_version as string;
export const api = "/ontology-pilot/v1";
export const head = `/catalogs/${catalogId}/versions/${version}`;
export const useCase = "synthetic-impact";
export const origin = "http://127.0.0.1:18773";
const mode = "synthetic-cloud-pilot";
const contract = "ontology-cloud-pilot-v1";
const uuid = (n: number) => `00000000-0000-4000-8000-${n.toString(16).padStart(12, "0")}`;
export const config = {
  tenant_id: uuid(1), client_id: uuid(2),
  api_scope: `api://${uuid(3)}/access_as_user`,
  authority: `https://login.microsoftonline.us/${uuid(1)}`,
  redirect_uri: `${origin}/auth/redirect`,
};
type Json = any;
export type Call = { method: string; path: string; query: string; body: Json; headers: Record<string, string> };
type Reply = { status?: number; data?: Json; code?: string; outcome?: string;
  issues?: { path: string; code: string }[];
  rawRevision?: string;
  escapeRevisionKey?: boolean;
  rawContinuation?: string;
  corrupt?: "mode" | "request-id" | "contract"; abort?: boolean };
type Override = { method: string; path: string; reply: Reply; wait?: Promise<void> };

export class PilotFixture {
  calls: Call[] = [];
  blocked: string[] = [];
  config: Json = structuredClone(config);
  roles = ["editor", "reviewer", "publisher"];
  records = new Map<string, Json>();
  snapshots = new Map<string, Json>();
  events = new Map<string, Json[]>();
  assignment: Json = { use_case_id: useCase, revision: 0, target: null, target_state: null };
  assignmentEvents: Json[] = [];
  overrides: Override[] = [];
  releases: (() => void)[] = [];
  sequence = 10;

  constructor() {
    this.records.set(head, this.record());
    this.snapshots.set(`${head}/revisions/1`, structuredClone(this.records.get(head)));
    this.events.set(head, [this.event(1, "seed-draft")]);
  }
  record(state = "draft", revision = 1): Json {
    const catalog = structuredClone(original);
    if (state === "published" || state === "retired") {
      Object.assign(catalog.governance, { status: "published", reviewed_by: "synthetic-reviewer",
        reviewed_at: "2026-12-01T00:00:00Z", published_at: "2026-12-01T00:01:00Z" });
    }
    const hash = sha(JSON.stringify(catalog));
    return {
      catalog_id: catalogId, catalog_version: version, revision, state, document_sha256: hash,
      catalog, validation: state === "draft" ? null : { document_sha256: hash, schema_sha256: sha(schemaBytes) },
      review: ["reviewed", "published", "retired"].includes(state) ?
        { reviewer_ref: "synthetic-reviewer", reviewed_at: "2026-12-01T00:00:00Z", document_sha256: hash } : null,
      release: ["published", "retired"].includes(state) ? { catalog_id: catalogId, catalog_version: version,
        release_id: uuid(4), published_revision: state === "retired" ? revision - 1 : revision,
        release_sha256: hash } : null,
    };
  }
  event(revision: number, action: string, previous_target: Json = null, target: Json = null): Json {
    return { revision, action, request_id: uuid(++this.sequence), actor_ref: "synthetic-person",
      occurred_at: "2026-12-01T00:00:00Z", document_sha256: null, previous_target, target };
  }
  setHead(state: string, revision: number) {
    const record = this.record(state, revision);
    this.records.set(head, record);
    this.snapshots.set(`${head}/revisions/${revision}`, structuredClone(record));
    return record;
  }
  once(method: string, path: string, reply: Reply) { this.overrides.push({ method, path, reply }); }
  hold(method: string, path: string, reply: Reply) {
    let release!: () => void;
    const wait = new Promise<void>(resolve => { release = resolve; });
    this.releases.push(release);
    this.overrides.push({ method, path, reply, wait });
    return release;
  }
  writes() { return this.calls.filter(call => call.method !== "GET"); }
  async respond(route: Route) {
    const request = route.request(), url = new URL(request.url());
    const path = url.pathname.slice(api.length), method = request.method();
    const call = { method, path, query: url.search, headers: await request.allHeaders(),
      body: request.postData() ? request.postDataJSON() : null };
    this.calls.push(call);
    const at = this.overrides.findIndex(item => item.method === method && item.path === path);
    if (at >= 0) {
      const override = this.overrides.splice(at, 1)[0];
      await override.wait;
      if (override.reply.abort) { await route.abort("connectionreset"); return; }
      await this.reply(route, override.reply);
      return;
    }
    let data: Json;
    let status = 200;
    const record = this.records.get(path);
    if (method === "GET") {
      if (path === "/web-config") data = this.config;
      else if (path === "/capabilities") data = {
        catalogs: [{ catalog_id: catalogId, roles: this.roles },
          { catalog_id: "synthetic-maintenance", roles: ["editor"] }],
        use_case_ids: [useCase], features: ["catalog-management", "assignment-management", "history"],
      };
      else if (path === "/catalog-schema") data = { schema, schema_sha256: sha(schemaBytes) };
      else if (path === "/catalogs") data = [{ catalog_id: catalogId, name: original.name }];
      else if (path === "/use-cases") data = [{ use_case_id: useCase }];
      else if (path === `/use-cases/${useCase}/assignment`) {
        data = { ...this.assignment, target_state: this.assignment.target ? this.records.get(head).state : null };
      } else if (path === `/use-cases/${useCase}/history`) data = { items: this.assignmentEvents, next_after: null };
      else if (path === `/use-cases/${useCase}/resolve`) {
        if (!this.assignment.target) return this.reply(route, { status: 409, code: "assignment-unassigned" });
        if (this.records.get(head).state !== "published")
          return this.reply(route, { status: 409, code: "target-retired" });
        data = { assignment_revision: this.assignment.revision, target: this.assignment.target };
      } else if (record) data = record;
      else if (this.snapshots.has(path)) data = this.snapshots.get(path);
      else if (path.endsWith("/versions")) data = { items: [...this.records.entries()]
        .filter(([key]) => key.startsWith(path + "/")).map(([, value]) => {
          const { catalog: _catalog, validation: _validation, review: _review, ...summary } = value;
          return summary;
        }), next_after: null };
      else if (path.endsWith("/history") && this.events.has(path.slice(0, -8)))
        data = { items: this.events.get(path.slice(0, -8)), next_after: null };
      else return this.unexpected(route, call);
    } else if (method === "POST" && path.endsWith("/versions")) {
      const body = call.body;
      const source = this.records.get(`/catalogs/${body.source_catalog_id}/versions/${body.source_version}`);
      const destination = `${path}/${body.catalog_version}`;
      if (body.expected_source_revision !== source.revision)
        return this.reply(route, { status: 409, code: "revision-conflict", outcome: "not-applied" });
      if (this.records.has(destination))
        return this.reply(route, { status: 409, code: "destination-exists", outcome: "not-applied" });
      const catalog = structuredClone(source.catalog);
      Object.assign(catalog, { catalog_id: path.split("/")[2], catalog_version: body.catalog_version,
        name: body.name, description: body.description });
      Object.assign(catalog.governance, { status: "draft", reviewed_by: null, reviewed_at: null,
        published_at: null, change_summary: body.change_summary });
      data = { ...this.record(), catalog, catalog_id: catalog.catalog_id,
        catalog_version: catalog.catalog_version, document_sha256: sha(JSON.stringify(catalog)) };
      status = 201;
      this.store(destination, data, "copy-draft");
    } else if (method === "PUT" && record) {
      if (call.body.expected_revision !== record.revision)
        return this.reply(route, { status: 409, code: "revision-conflict", outcome: "not-applied" });
      data = { ...record, revision: record.revision + 1, state: "draft", catalog: call.body.catalog,
        document_sha256: sha(JSON.stringify(call.body.catalog)), validation: null, review: null, release: null };
      this.store(path, data, "save-draft");
    } else if (method === "POST" && /\/(validate|review|publish|retire)$/.test(path)) {
      const key = path.slice(0, path.lastIndexOf("/")), action = path.split("/").at(-1)!;
      const current = this.records.get(key);
      if (call.body.expected_revision !== current.revision)
        return this.reply(route, { status: 409, code: "revision-conflict", outcome: "not-applied" });
      const state = ({ validate: "validated", review: "reviewed", publish: "published", retire: "retired" } as Json)[action];
      data = this.record(state, current.revision + 1);
      if (action === "retire") { data.release = current.release; data.catalog = current.catalog; }
      this.store(key, data, action);
    } else if (method === "PUT" && path === `/use-cases/${useCase}/assignment`) {
      if (call.body.expected_revision !== this.assignment.revision)
        return this.reply(route, { status: 409, code: "revision-conflict", outcome: "not-applied" });
      const previous = this.assignment.target;
      data = this.assignment = { use_case_id: useCase, revision: this.assignment.revision + 1,
        target: call.body.target, target_state: "published" };
      this.assignmentEvents.push(this.event(data.revision, "assign", previous, data.target));
    } else if (method === "POST" && path === `/use-cases/${useCase}/unassign`) {
      if (call.body.expected_revision !== this.assignment.revision)
        return this.reply(route, { status: 409, code: "revision-conflict", outcome: "not-applied" });
      const previous = this.assignment.target;
      data = this.assignment = { use_case_id: useCase, revision: this.assignment.revision + 1,
        target: null, target_state: null };
      this.assignmentEvents.push(this.event(data.revision, "unassign", previous));
    } else return this.unexpected(route, call);
    await this.reply(route, { status, data });
  }
  store(path: string, data: Json, action: string) {
    this.records.set(path, structuredClone(data));
    this.snapshots.set(`${path}/revisions/${data.revision}`, structuredClone(data));
    this.events.set(path, [...(this.events.get(path) ?? []), this.event(data.revision, action)]);
  }
  async unexpected(route: Route, call: Call) {
    this.blocked.push(`${call.method} ${call.path}${call.query}`);
    await route.abort("blockedbyclient");
  }
  async reply(route: Route, reply: Reply) {
    const requestId = uuid(++this.sequence);
    const status = reply.status ?? 200;
    const envelope: Json = { mode, contract, request_id: requestId };
    if (status >= 400) envelope.error = { code: reply.code ?? "access-denied",
      message: "Synthetic fixture failure.", outcome: reply.outcome ?? "not-applicable", issues: reply.issues ?? [] };
    else envelope.data = reply.data;
    if (reply.corrupt === "mode") envelope.mode = "local-demo";
    if (reply.corrupt === "contract") envelope.contract = "ontology-v1-proposed";
    if (reply.corrupt === "request-id") envelope.request_id = uuid(999);
    let body = JSON.stringify(envelope);
    if (reply.rawRevision !== undefined) body = body.replace(/"revision":\d+/, `"revision":${reply.rawRevision}`);
    if (reply.escapeRevisionKey) body = body.replace('"revision":', '"rev\\u0069sion":');
    if (reply.rawContinuation !== undefined) body = body.replace(/"next_after":(?:null|\d+)/, `"next_after":${reply.rawContinuation}`);
    await route.fulfill({ status, headers: {
      "Content-Type": "application/json", "Cache-Control": "no-store",
      "X-Ontology-Mode": mode, "X-Ontology-Contract": contract, "X-Request-ID": requestId,
      ...(status === 201 ? { Location: `${api}/catalogs/${reply.data.catalog_id}/versions/${reply.data.catalog_version}` } : {}),
    }, body });
  }
}

export const test = base.extend<{ pilot: PilotFixture }>({
  pilot: async ({ context }, use) => {
    const fixture = new PilotFixture();
    await context.routeWebSocket("**/*", socket => {
      fixture.blocked.push(socket.url());
      socket.close();
    });
    await context.route("**/*", async route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) {
        fixture.blocked.push(`${url.origin}${url.pathname}`);
        return route.abort("blockedbyclient");
      }
      if (url.pathname.startsWith(api + "/")) return fixture.respond(route);
      // Only the test's own UI/module assets may reach the loopback server.
      if (route.request().method() === "GET" && (
        url.pathname === "/" || url.pathname === "/favicon.ico" ||
        /^\/assets\/[\w.-]+\.(js|css)$/.test(url.pathname))) return route.continue();
      fixture.blocked.push(url.pathname);
      return route.abort("blockedbyclient");
    });
    try { await use(fixture); }
    finally {
      fixture.releases.forEach(release => release());
      expect(fixture.blocked, "No live identity/cloud, legacy API, tools or unexpected requests").toEqual([]);
      for (const call of fixture.calls) {
        expect(call.headers["x-demo-actor"]).toBeUndefined();
        expect(call.headers.cookie).toBeUndefined();
        expect(call.query).not.toContain(SYNTHETIC_TOKEN);
        expect(JSON.stringify(call.body)).not.toContain(SYNTHETIC_TOKEN);
        if (call.path !== "/web-config") expect(call.headers.authorization).toBe(`Bearer ${SYNTHETIC_TOKEN}`);
        else expect(call.headers.authorization).toBeUndefined();
      }
    }
  },
});
export { expect } from "@playwright/test";
