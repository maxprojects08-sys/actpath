"""Validated API request and response models for ActPath's stable JSON contract."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from actpath.audit_types import AuditProfile


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AuditProfilePayload(StrictModel):
    system_name: str = "AI system"
    system_description: str = ""
    intended_purpose: str = ""
    annex_iii_areas: list[str] = Field(default_factory=list)
    annex_iii_points: list[str] = Field(default_factory=list)
    annex_i_product: bool = False
    annex_i_non_safety_only_use: bool = False
    annex_i_failure_endangers_safety: bool = False
    annex_i_conformity_assessment_only_non_safety_risks: bool = False
    possible_prohibited_practices: list[str] = Field(default_factory=list)
    direct_human_interaction: bool = False
    generates_synthetic_content: bool = False
    emotion_recognition: bool = False
    biometric_categorisation: bool = False
    public_interest_text: bool = False
    uses_gpai_model: bool = False
    provides_gpai_model: bool = False
    uses_third_party_gpai_model: bool = False
    gpai_systemic_risk: bool = False
    exception_no_significant_risk: bool = False
    exception_no_material_influence: bool = False
    exception_task_codes: list[str] = Field(default_factory=list)
    profiles_natural_persons: bool = False
    deployer_is_public_body: bool = False
    deployer_is_employer: bool = False
    used_at_workplace: bool = False
    deployer_provides_public_services: bool = False
    affected_person_explanation_trigger: bool = False
    human_final_decision: bool | None = None
    role: Literal["provider", "deployer"] | None = None
    as_of_date: date | None = None
    as_known_on: date | None = None
    role_unclear: bool = False
    area_unclear: bool = False

    def to_audit_profile(self) -> AuditProfile:
        values: dict[str, Any] = self.model_dump()
        for field in ("annex_iii_areas", "annex_iii_points", "possible_prohibited_practices", "exception_task_codes"):
            values[field] = tuple(values[field])
        for field in ("as_of_date", "as_known_on"):
            if values[field] is not None:
                values[field] = values[field].isoformat()
        values.pop("role_unclear")
        values.pop("area_unclear")
        values["role"] = values["role"] or "provider"
        values["intended_purpose"] = values["intended_purpose"] or values["system_description"]
        return AuditProfile(**values)


class ScreenRequest(StrictModel):
    profile: AuditProfilePayload | None = None
    demo_id: str | None = None
    as_of: date | None = None

    @model_validator(mode="after")
    def exactly_one_input(self) -> ScreenRequest:
        if (self.profile is None) == (self.demo_id is None):
            raise ValueError("Provide exactly one of 'profile' or 'demo_id'.")
        return self


class IntakeRequest(StrictModel):
    description: str = Field(min_length=1, max_length=10_000)


class WhatIfRequest(StrictModel):
    profile: AuditProfilePayload | None = None
    demo_id: str | None = None
    changes: dict[str, Any]
    as_of: date | None = None

    @model_validator(mode="after")
    def exactly_one_input(self) -> WhatIfRequest:
        if (self.profile is None) == (self.demo_id is None):
            raise ValueError("Provide exactly one of 'profile' or 'demo_id'.")
        if not self.changes:
            raise ValueError("Provide at least one fact to change.")
        return self


class ExploreRunRequest(StrictModel):
    query_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class ErrorDetail(BaseModel):
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
    cypher_queries: int = 0


class HealthResponse(BaseModel):
    ok: bool
    graph_version: str
    nodes: int
    relationships: int
    relate_version: str
    api_version: str
    cypher_queries: int


class DemoItem(BaseModel):
    id: str
    title: str
    description: str
    role: str | None
    profile: dict[str, Any]


class DemosResponse(BaseModel):
    demos: list[DemoItem]
    cypher_queries: int


class PointSuggestion(BaseModel):
    point_code: str
    title: str
    description: str
    confidence: float
    area: str = ""


class AnnexIIIMatchCandidate(BaseModel):
    id: str
    point_code: str
    title: str
    vector_score: float | None
    fulltext_score: float | None
    combined_rank: int


class MatchingProvenance(BaseModel):
    candidates: list[AnnexIIIMatchCandidate]
    index_names_used: list[str]
    note: str


class IntakeResponse(BaseModel):
    suggested_facts: dict[str, Any]
    annex_iii_points: list[PointSuggestion]
    matching: MatchingProvenance
    next_questions: list[dict[str, Any]] = Field(max_length=2)
    why_we_ask: list[str]
    cypher_queries: int


class MissingFact(BaseModel):
    missing_fact: str
    question: str
    options: list[str]


class VerdictPayload(BaseModel):
    label: str
    plain_label: str
    why: str
    legal_basis: list[str]
    colour_key: str
    verified: bool
    evidence: EvidencePayload | None = None


class EvidencePayload(BaseModel):
    claim_id: str
    query_name: str
    cypher: str
    params: dict[str, Any]
    path_node_ids: list[str]
    verified: bool
    ms: float


class DutyPayload(BaseModel):
    id: str
    plain_title: str
    plain_summary: str
    article: str
    eurlex_url: str | None
    applies_from: str | None
    applies_from_all: list[str]
    original_applies_from: str | None = None
    in_force_on_as_of: bool
    role_id: str | None
    verified: bool
    evidence: EvidencePayload | None = None


class DeadlineGroup(BaseModel):
    date: str | None
    heading: str
    countdown_days: int | None
    status: Literal["in_force", "upcoming", "unspecified"]
    duty_ids: list[str]


class OmnibusChange(BaseModel):
    duty_id: str
    original_date: str | None
    current_date: str | None


class EvidenceNode(BaseModel):
    id: str
    type: str
    title: str
    plain_title: str
    article: str
    effective_date: str | None
    eurlex_url: str | None


class EvidenceEdge(BaseModel):
    from_: str = Field(alias="from")
    to: str
    type: str

    model_config = ConfigDict(populate_by_name=True)


class EvidenceGraphPart(BaseModel):
    nodes: list[EvidenceNode]
    edges: list[EvidenceEdge]


class EvidenceGraphPayload(BaseModel):
    main_chain: EvidenceGraphPart
    full: EvidenceGraphPart


class QueryProvenance(BaseModel):
    name: str
    rows: int
    ms: float
    cypher: str


class ProvenancePayload(BaseModel):
    query_count: int
    total_ms: float
    queries: list[QueryProvenance]
    cached: bool = False
    # Integrity seal: the Relate store this answer was read from.
    store_sha256: str | None = None
    graph_version: str | None = None


class IntegritySeal(BaseModel):
    """Which Relate store answered, and whether it matches the committed legal graph source."""

    store_sha256: str
    graph_version: str
    source_sha256: str
    committed_source_sha256: str
    committed_graph_version: str
    sealed: bool


class MetaPayload(BaseModel):
    graph_version: str
    nodes: int
    relationships: int
    as_of_date: str | None
    as_known_on: str | None
    relate_version: str


class ScreenResponse(BaseModel):
    verdict: VerdictPayload | None
    needs_more_fact: MissingFact | None
    duties: list[DutyPayload]
    duties_by_deadline: list[DeadlineGroup]
    omnibus_changes: list[OmnibusChange]
    evidence_graph: EvidenceGraphPayload
    provenance: ProvenancePayload
    meta: MetaPayload
    cypher_queries: int


class TimelineDate(BaseModel):
    date: str
    duty_ids: list[str]


class TimelineResponse(BaseModel):
    dates: list[TimelineDate]
    cypher_queries: int


class VerifyResponse(BaseModel):
    evidence: EvidencePayload
    path: EvidenceGraphPart
    provenance: IntegritySeal | None = None
    cypher_queries: int


class BenchmarkMetric(BaseModel):
    count: int
    total: int
    percentage: float


class BenchmarkResponse(BaseModel):
    commission_examples: BenchmarkMetric
    evaluation: dict[str, BenchmarkMetric]
    cypher_queries: int


class DutyDelta(BaseModel):
    added_duties: list[str]
    removed_duties: list[str]
    verdict_changed: bool


class DiffGraph(BaseModel):
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]


class WhatIfExecution(BaseModel):
    """How the what-if ran: on a disposable copy of the store, in a Relate transaction rolled back at the end."""

    transaction: Literal["rolled_back"]
    store: Literal["disposable copy"]
    write_probe: Literal["discarded", "not_run"] = Field(
        ...,
        description="A probe node written inside the transaction after the comparison; 'discarded' means it was absent after the rollback."
    )


class WhatIfResponse(BaseModel):
    before: ScreenResponse
    after: ScreenResponse
    delta: DutyDelta
    diff_graph: DiffGraph
    cypher_queries: int
    execution: WhatIfExecution


class ExploreQueriesResponse(BaseModel):
    queries: list[dict[str, Any]]
    cypher_queries: int


class ExploreRunResponse(BaseModel):
    query_id: str
    cypher: str
    rows: list[dict[str, Any]]
    graph: EvidenceGraphPart
    elapsed_ms: float
    cypher_queries: int


class GraphStatsResponse(BaseModel):
    nodes: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    store: dict[str, Any]
    decision_layer: dict[str, Any]
    text_layer: dict[str, Any]
    cross_layer_relationships: dict[str, Any]
    indexes: list[dict[str, Any]]
    headline_queries: list[dict[str, Any]]
    cypher_queries: int
