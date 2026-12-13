import { useEffect, useState } from "react";

export type State = "draft" | "validated" | "reviewed" | "published" | "retired";
export type Action = "validate" | "review" | "publish" | "retire";
export type Identity = { principal_id: string; roles: string[]; catalog_ids: string[]; use_case_ids: string[] };
export type Version = { catalog_id: string; catalog_version: string; revision: number; state: State };
export type Property = {
  id: string; name: string; description: string; data_type: string;
  nullable: boolean; unit: string | null; null_semantics: string;
};
export type Binding = {
  source_id: string; object_schema: string; object_name: string;
  property_columns: Record<string, string>; duplicate_policy: string;
};
export type Definition = {
  id: string; name: string; description: string; grain: string;
  properties: Property[]; binding: Binding;
};
export type Entity = Definition & { key: string[]; synonyms: string[] };
export type Relationship = Definition & {
  source: { entity_type_id: string; key_columns: Record<string, string> };
  target: { entity_type_id: string; key_columns: Record<string, string> };
  cardinality: { targets_per_source: string; sources_per_target: string };
};
export type Catalog = {
  catalog_id: string; catalog_version: string; schema_version: string;
  name: string; description: string;
  governance: {
    status: string; owner_ref: string; metadata_policy_ref: string;
    change_summary: string; reviewed_by: string | null;
    reviewed_at: string | null; published_at: string | null;
  };
  entity_types: Entity[]; relationship_types: Relationship[];
  sources: {
    id: string; description: string; connection_ref: string;
    snapshot: { column: string; value: string };
    dataset_version: string; calculation_version: string;
  }[];
};
export type CatalogRecord = { state: State; revision: number; catalog: Catalog };
export type CatalogSchema = {
  properties: { catalog_version: { pattern: string } };
  $defs: {
    id: { maxLength: number; pattern: string };
    identifier: { maxLength: number; pattern: string };
    text: { maxLength: number };
    property: { properties: { data_type: { enum: string[] } } };
    binding: { properties: { duplicate_policy: { const: string } } };
    cardinality: { properties: {
      targets_per_source: { enum: string[] }; sources_per_target: { enum: string[] };
    } };
  };
};
export type Event = {
  sequence: number; revision: number; action: string; actor_id: string; occurred_at: string;
};
export type Assignment = {
  use_case_id: string; revision: number; catalog_id: string | null; catalog_version: string | null;
  state: State | "unassigned";
};
export type AssignmentEvent = Event & { catalog_id: string; catalog_version: string };
export type DependencyResult = {
  mode: string; question: string; status: string; answer: string;
  assignment: { use_case_id: string; revision: number; catalog_id: string; catalog_version: string };
  catalog: { catalog_id: string; catalog_version: string; schema_version: string; development_draft: boolean };
  source: {
    source_id: string; object_schema: string; object_name: string;
    snapshot: { column: string; value: string }; dataset_version: string; calculation_version: string;
  };
  authorized_program_scope: string[];
  evidence: { bom_id: string; supplier_id: string; program_id: string; part_id: string }[];
  limitations: string[];
};
export type PinnedAssignment = DependencyResult["assignment"];
export type SourceDiscovery = {
  assignment: PinnedAssignment;
  sources: { source_id: string; description: string; snapshot: { column: string; value: string }; supported_operations: string[] }[];
};
export type SemanticContext = {
  assignment: PinnedAssignment;
  context: {
    catalog_id: string; catalog_version: string;
    source: Catalog["sources"][number];
    entity_types: Entity[]; relationship_types: Relationship[];
  };
};
export type DependencyPlan = {
  operation: "supplier_dependencies"; source_id: string; supplier_id: string; expected_assignment: PinnedAssignment;
};
export type MockPlanningSettings = {
  enabled: boolean; mode: string; question_template: string; max_question_characters: number;
};
export type MockPlanningResult = {
  mode: string; question: string; assignment: PinnedAssignment;
  planner_calls: number; metadata_tool_calls: number; evidence_executed: false;
} & (
  { status: "planned"; plan: DependencyPlan }
  | { status: "clarification" | "unsupported"; planner_message: string }
);

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function request<T>(
  path: string, actor: string, options: { signal?: AbortSignal; body?: unknown; method?: "PUT" } = {},
): Promise<T> {
  const response = await fetch(path, {
    signal: options.signal,
    method: options.method ?? (options.body === undefined ? "GET" : "POST"),
    headers: {
      "X-Demo-Actor": actor,
      ...(options.body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    ...(options.body === undefined ? {} : { body: JSON.stringify(options.body) }),
  });
  if (response.headers.get("X-Ontology-Mode") !== "local-test-identities") {
    throw new Error("This workspace requires the local test API. No action was retried.");
  }
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    const detail = typeof result.detail === "string" ? result.detail : `Request failed (${response.status}).`;
    throw new ApiError(response.status, detail);
  }
  return response.status === 204 ? undefined as T : response.json();
}

type Resource<T> = { key: string; data: T | null; error: string; loading: boolean };

export function useApi<T>(path: string | null, actor: string, refresh: number) {
  const key = JSON.stringify([path, actor, refresh]);
  const [resource, setResource] = useState<Resource<T>>({
    key: "", data: null, error: "", loading: false,
  });
  useEffect(() => {
    const controller = new AbortController();
    setResource({ key, data: null, error: "", loading: path !== null });
    if (path !== null) {
      request<T>(path, actor, { signal: controller.signal }).then(
        data => {
          if (!controller.signal.aborted) setResource({ key, data, error: "", loading: false });
        },
        error => {
          if (!controller.signal.aborted) {
            setResource({ key, data: null, error: String(error.message), loading: false });
          }
        },
      );
    }
    return () => controller.abort();
  }, [path, actor, refresh, key]);
  // Hide old data on the render that changes identity, before effect cleanup runs.
  return resource.key === key ? resource : { key, data: null, error: "", loading: path !== null };
}
