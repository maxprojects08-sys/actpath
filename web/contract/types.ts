export type Role = "provider" | "deployer";
export type VerdictLabel = "PROHIBITED" | "HIGH-RISK" | "TRANSPARENCY" | "MINIMAL" | "NOT HIGH-RISK" | "GPAI";

export interface AuditProfilePayload {
  system_name?: string;
  system_description?: string;
  intended_purpose?: string;
  annex_iii_areas?: string[];
  annex_iii_points?: string[];
  annex_i_product?: boolean;
  annex_i_non_safety_only_use?: boolean;
  annex_i_failure_endangers_safety?: boolean;
  annex_i_conformity_assessment_only_non_safety_risks?: boolean;
  possible_prohibited_practices?: string[];
  direct_human_interaction?: boolean;
  generates_synthetic_content?: boolean;
  emotion_recognition?: boolean;
  biometric_categorisation?: boolean;
  public_interest_text?: boolean;
  uses_gpai_model?: boolean;
  provides_gpai_model?: boolean;
  uses_third_party_gpai_model?: boolean;
  gpai_systemic_risk?: boolean;
  exception_no_significant_risk?: boolean;
  exception_no_material_influence?: boolean;
  exception_task_codes?: string[];
  profiles_natural_persons?: boolean;
  deployer_is_public_body?: boolean;
  deployer_is_employer?: boolean;
  used_at_workplace?: boolean;
  deployer_provides_public_services?: boolean;
  affected_person_explanation_trigger?: boolean;
  human_final_decision?: boolean | null;
  role?: Role | null;
  as_of_date?: string | null;
  as_known_on?: string | null;
  role_unclear?: boolean;
  area_unclear?: boolean;
}

export interface ScreenRequest { profile?: AuditProfilePayload; demo_id?: string; as_of?: string }
export interface ChecklistRequest { profile?: AuditProfilePayload; demo_id?: string; as_of?: string }
export type ChecklistResponse = string;
export interface IntakeRequest { description: string }
export interface WhatIfRequest {
  profile?: AuditProfilePayload;
  demo_id?: string;
  changes: Record<string, unknown>;
  as_of?: string;
}
export interface ExploreRunRequest { query_id: string; params?: Record<string, unknown> }

export interface ErrorResponse { error: { message: string }; cypher_queries: number }
export interface HealthResponse {
  ok: boolean; graph_version: string; nodes: number; relationships: number;
  relate_version: string; api_version: string; cypher_queries: number;
}
export interface DemoItem {
  id: string; title: string; description: string; role: Role | null; profile: Record<string, unknown>;
}
export interface DemosResponse { demos: DemoItem[]; cypher_queries: number }
export interface PointSuggestion {
  point_code: string; title: string; description: string; confidence: number; area?: string;
}
export interface AnnexIIIMatchCandidate {
  id: string; point_code: string; title: string; vector_score: number | null;
  fulltext_score: number | null; combined_rank: number;
}
export interface MatchingProvenance {
  candidates: AnnexIIIMatchCandidate[]; index_names_used: string[]; note: string;
}
export interface BenchmarkMetric { count: number; total: number; percentage: number }
export interface BenchmarkResponse {
  commission_examples: BenchmarkMetric;
  evaluation: Record<string, BenchmarkMetric>;
  cypher_queries: number;
}
export interface IntakeResponse {
  suggested_facts: Record<string, unknown>;
  annex_iii_points: PointSuggestion[];
  matching: MatchingProvenance;
  next_questions: Record<string, unknown>[];
  why_we_ask: string[];
  cypher_queries: number;
}
export interface MissingFact { missing_fact: string; question: string; options: string[] }
export interface ClaimEvidence {
  claim_id: string; query_name: string; cypher: string; params: Record<string, unknown>;
  path_node_ids: string[]; verified: boolean; ms: number;
}
export interface VerdictPayload {
  label: VerdictLabel; plain_label: string; why: string; legal_basis: string[]; colour_key: string;
  verified: boolean; evidence: ClaimEvidence | null;
}
export interface DutyPayload {
  id: string; plain_title: string; plain_summary: string; article: string; eurlex_url: string | null;
  applies_from: string | null; applies_from_all: string[]; original_applies_from: string | null;
  in_force_on_as_of: boolean; role_id: string | null; verified: boolean; evidence: ClaimEvidence | null;
}
export interface DeadlineGroup {
  date: string | null; heading: string; countdown_days: number | null;
  status: "in_force" | "upcoming" | "unspecified"; duty_ids: string[];
}
export interface OmnibusChange { duty_id: string; original_date: string | null; current_date: string | null }
export interface EvidenceNode {
  id: string; type: string; title: string; plain_title: string; article: string;
  effective_date: string | null; eurlex_url: string | null;
}
export interface EvidenceEdge { from: string; to: string; type: string }
export interface EvidenceGraphPart { nodes: EvidenceNode[]; edges: EvidenceEdge[] }
export interface EvidenceGraphPayload { main_chain: EvidenceGraphPart; full: EvidenceGraphPart }
export interface QueryProvenance { name: string; rows: number; ms: number; cypher: string }
export interface ProvenancePayload {
  query_count: number; total_ms: number; queries: QueryProvenance[]; cached?: boolean;
  /** Integrity seal: SHA-256 and graph_version of the Relate store that answered. */
  store_sha256?: string | null; graph_version?: string | null;
}
export interface IntegritySeal {
  store_sha256: string; graph_version: string; source_sha256: string;
  committed_source_sha256: string; committed_graph_version: string; sealed: boolean;
}
export interface MetaPayload {
  graph_version: string; nodes: number; relationships: number; as_of_date: string | null;
  as_known_on: string | null; relate_version: string;
}
export interface ScreenResponse {
  verdict: VerdictPayload | null; needs_more_fact: MissingFact | null; duties: DutyPayload[];
  duties_by_deadline: DeadlineGroup[]; omnibus_changes: OmnibusChange[]; evidence_graph: EvidenceGraphPayload;
  provenance: ProvenancePayload; meta: MetaPayload; cypher_queries: number;
}
export interface TimelineDate { date: string; duty_ids: string[] }
export interface TimelineResponse { dates: TimelineDate[]; cypher_queries: number }
export interface VerifyResponse { evidence: ClaimEvidence; path: EvidenceGraphPart; provenance?: IntegritySeal | null; cypher_queries: number }
export interface DutyDelta { added_duties: string[]; removed_duties: string[]; verdict_changed: boolean }
export interface DiffGraph {
  nodes: (EvidenceNode & { status: "added" | "removed" | "unchanged" })[];
  edges: (EvidenceEdge & { status: "added" | "removed" | "unchanged" })[];
}
export interface WhatIfResponse {
  before: ScreenResponse; after: ScreenResponse; delta: DutyDelta; diff_graph: DiffGraph; cypher_queries: number;
  execution: WhatIfExecution;
}
/** How the what-if ran: a disposable copy of the store, one Relate transaction, always rolled back. */
export interface WhatIfExecution {
  transaction: "rolled_back"; store: "disposable copy"; write_probe: "discarded" | "not_run";
}
export interface ExploreQuery {
  id: string; title: string; description: string; cypher: string; params: Record<string, unknown>;
}
export interface ExploreQueriesResponse { queries: ExploreQuery[]; cypher_queries: number }
export interface ExploreRunResponse {
  query_id: string; cypher: string; rows: Record<string, unknown>[];
  graph: EvidenceGraphPart; elapsed_ms: number; cypher_queries: number;
}
export interface GraphStatsResponse {
  nodes: { label: string; node_count: number }[];
  relationships: { relationship_type: string; relationship_count: number }[];
  cypher_queries: number;
}
