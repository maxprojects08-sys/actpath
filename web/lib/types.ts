// Contract types generated from the FastAPI handlers (web/contract) plus the Friday additions.
export * from "../contract/types";
import type { EvidenceGraphPart } from "../contract/types";

export interface QueryStep { cypher: string; params: Record<string, unknown>; rows: number; ms: number }

export interface ActHit {
  id: string; kind: string; reference: string; title: string; snippet: string; score: number; source_url: string | null;
}
export interface ActSearchResponse { query: string; hits: ActHit[]; steps: QueryStep[]; cypher_queries: number }
export interface ActNodeRef { id: string; kind: string; reference: string; title: string }
export interface ActNodeResponse {
  id: string; kind: string; reference: string; title: string; text: string; source_url: string | null;
  ancestors: ActNodeRef[]; children: ActNodeRef[]; refers_to: ActNodeRef[]; referred_by: ActNodeRef[];
  grounds_duties: { id: string; plain_title: string; article: string }[];
  steps: QueryStep[]; cypher_queries: number;
}
export interface DutyGroundingResponse {
  duty_id: string; duty_title: string;
  paragraphs: { id: string; reference: string; wording: string; source_url: string | null }[];
  nodes: EvidenceGraphPart["nodes"]; edges: EvidenceGraphPart["edges"];
  steps: QueryStep[]; cypher_queries: number;
}
export interface LawChangeResponse {
  schedule: string; amending_act: string; original_date: string | null; current_date: string | null;
  original_source: string; current_source: string;
  affected_duties: { id: string; plain_title: string; article: string; in_your_result: boolean }[];
  affected_in_result: number; path_cypher: string; steps: QueryStep[]; cypher_queries: number;
}
export interface StoreStats {
  nodes: { label: string; node_count: number }[];
  relationships: { relationship_type: string; relationship_count: number }[];
  store: {
    ok: boolean; errors: string[]; store_path: string; store_bytes: number; store_sha256: string;
    source_path: string; source_sha256: string; graph_version: string; relate_version: string;
  };
  decision_layer: { nodes: number; by_label: Record<string, number>; relationships_by_type: Record<string, number>; relationship_total?: number };
  text_layer: { nodes: number; by_label: Record<string, number>; relationships_by_type: Record<string, number>; relationship_total?: number };
  cross_layer_relationships: { total: number; by_type: Record<string, number> };
  indexes: { name: string; type: string; entity_type: string; labels_or_types: string[]; properties: string[]; state: string }[];
  headline_queries: { name: string; rows: unknown[]; row_count: number; ms: number }[];
  cypher_queries: number;
}

export interface FactReason { fact: string; node_id: string; text: string; article: string }
export interface FactReasonsResponse { reasons: Record<string, FactReason>; cypher: string; cypher_queries: number }

/** GET /api/graph/decision-layer: the decision layer read live from the store. */
export interface DecisionLayerResponse {
  graph_version: string | null;
  nodes: { id: string; label: string; title: string }[];
  /** [from id, to id, relationship type] */
  links: [string, string, string][];
  steps: { cypher: string; params: Record<string, unknown>; rows: number; ms: number }[];
  cypher_queries: number;
}
