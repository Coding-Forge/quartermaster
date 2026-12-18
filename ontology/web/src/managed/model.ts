import type { Catalog, CatalogSchema } from "../api";

/** Presentation models only. These are not managed API wire envelopes. */
export type Metadata = null | boolean | string | number | readonly Metadata[] | { readonly [name: string]: Metadata };
export type TypedValue =
  | { t: "string" | "integer" | "decimal" | "date" | "timestamp"; v: string }
  | { t: "boolean"; v: boolean }
  | { t: "float64"; bits: string }
  | { t: "null" };
export type TypedField = { name: string; value: TypedValue };
export type RecordKind = "entity" | "relationship" | "evidence";
export type RecordReference = { recordId: string; revision: number; label: string };
export type RecordSummary = RecordReference & { kind: RecordKind; definitionId: string; keys: readonly TypedField[] };
export type RecordDetail = RecordSummary & {
  properties: readonly TypedField[];
  sourceObject: string;
  sourceKeys: readonly TypedField[];
  sourceId: string;
  datasetId: string;
  snapshot: string | null;
  capturedAt: string | null;
  effectiveAt: string | null;
  contractId: string;
  catalogRevision: number;
  mappingHash: string;
  endpoints: readonly { direction: "source" | "target"; reference: RecordReference }[];
  evidence: readonly RecordReference[];
  provenance: Metadata;
};
export type Coverage = { status: string; gaps: readonly string[]; reconciliation: Metadata };
export type Context = {
  catalogId: string; version: string; revision: number;
  sourceId: string; datasetId: string; snapshot: string | null;
  coverage: Coverage;
  datasetContext: Metadata;
};
export type CollectionPage<T> = {
  items: readonly T[]; nextCursor: string | null; coverage: Coverage;
};
export type HistoryEntry = {
  revision: number; recordedAt: string; sourceDate: string | null; action: string;
  provenance?: Metadata;
};
export type DraftBaseline = {
  catalog: Catalog; revision: number; sourceManifestHash: string;
};
export type DraftIntent =
  | { operation: "save"; requestId: string; baseline: DraftBaseline; catalog: Catalog }
  | { operation: "copy"; requestId: string; baseline: DraftBaseline; destinationVersion: string;
      name: string; description: string; changeSummary: string };
export type FieldIssue = { path: string; message: string };
export type DraftFailure = {
  message: string; conflict: boolean; issues: readonly FieldIssue[];
};
export type DraftProps = {
  mode: "edit" | "copy"; baseline: DraftBaseline; schema: CatalogSchema;
  pending: boolean; fenced: boolean; failure: DraftFailure | null;
  onSubmit: (intent: DraftIntent) => Promise<void>;
  onDirty: (dirty: boolean) => void; onClose: () => void; onDiscard: () => void;
};

/** Injected application boundary. An independently agreed HTTP adapter must validate
 * wire envelopes, current admission, selectors and authoritative acknowledgments. */
export interface ManagedService {
  bootstrap(): Promise<{
    schema: CatalogSchema;
    catalogs: readonly { id: string; name: string; canEdit: boolean }[];
  }>;
  versions(catalogId: string, cursor: string | null): Promise<CollectionPage<{ version: string }>>;
  catalog(catalogId: string, version: string, revision?: number): Promise<DraftBaseline & {
    state: string;
    coverage: Coverage;
    provenance: Metadata;
    sources: readonly { id: string; datasets: readonly { id: string; snapshot: string | null; context: Metadata; coverage: Coverage }[] }[];
  }>;
  records(selection: RecordSelection, cursor: string | null): Promise<CollectionPage<RecordSummary>>;
  record(selection: RecordSelection, reference: RecordReference): Promise<RecordDetail>;
  history(selection: HistorySelection, reference: RecordReference | null, cursor: string | null): Promise<CollectionPage<HistoryEntry>>;
  mutate(intent: DraftIntent): Promise<{ catalogId: string; version: string; revision: number }>;
  requestStatus(requestId: string): Promise<
    { status: "pending" | "unknown" | "aborted" } |
    { status: "committed"; catalogId: string; version: string; revision: number }
  >;
}
export type RecordSelection = {
  catalogId: string; version: string; catalogRevision: number;
  sourceId: string; datasetId: string; kind: RecordKind; definitionId: string | null; limit: number;
};
export type HistorySelection = {
  catalogId: string; version: string; limit: number; datasetId?: string;
};
export class ManagedFailure extends Error {
  constructor(message: string, public status: number, public code: string,
    public outcome: "not-applied" | "unknown" | "read", public issues: readonly FieldIssue[] = []) { super(message); }
}
