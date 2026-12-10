"""Input and output types for ActPath's transparent screening audit."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AuditProfile:
    system_name: str
    system_description: str
    intended_purpose: str
    annex_iii_areas: tuple[str, ...] = ()
    annex_iii_points: tuple[str, ...] = ()
    annex_i_product: bool = False
    annex_i_non_safety_only_use: bool = False
    annex_i_failure_endangers_safety: bool = False
    annex_i_conformity_assessment_only_non_safety_risks: bool = False
    possible_prohibited_practices: tuple[str, ...] = ()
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
    exception_task_codes: tuple[str, ...] = ()
    profiles_natural_persons: bool = False
    deployer_is_public_body: bool = False
    deployer_is_employer: bool = False
    used_at_workplace: bool = False
    deployer_provides_public_services: bool = False
    affected_person_explanation_trigger: bool = False
    human_final_decision: bool | None = None
    role: str = "provider"
    as_of_date: str | None = None
    as_known_on: str | None = None

    @property
    def category_codes(self) -> tuple[str, ...]:
        """Return input schedule codes; Relate resolves them to legal category nodes."""
        codes: list[str] = []
        if self.annex_iii_areas or self.annex_iii_points:
            codes.append("annex_iii")
        if self.annex_i_eligible:
            codes.append("annex_i")
        return tuple(codes)

    @property
    def annex_i_eligible(self) -> bool:
        """Apply Article 6(1a)-(1c) exclusions to the two Article 6(1) criteria."""
        return (
            self.annex_i_product
            and not self.annex_i_conformity_assessment_only_non_safety_risks
            and (not self.annex_i_non_safety_only_use or self.annex_i_failure_endangers_safety)
        )

    @property
    def transparency_codes(self) -> tuple[str, ...]:
        selected: list[str] = []
        if self.direct_human_interaction:
            selected.append("direct_human_interaction")
        if self.generates_synthetic_content:
            selected.append("generates_synthetic_content")
        if self.emotion_recognition or self.biometric_categorisation:
            selected.extend(("emotion_recognition", "biometric_categorisation"))
        if self.public_interest_text:
            selected.append("public_interest_text")
        return tuple(selected)


@dataclass
class AuditResult:
    system_name: str
    screening_status: str
    risk_categories: list[str] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    obligations: list[dict] = field(default_factory=list)
    transparency_obligations: list[dict] = field(default_factory=list)
    related_sources: list[dict] = field(default_factory=list)
    paths: list[dict] = field(default_factory=list)
    as_of_date: str | None = None
    as_known_on: str | None = None
    application_versions: list[dict] = field(default_factory=list)
    date_impacts: list[dict] = field(default_factory=list)
    query_runs: list[dict] = field(default_factory=list)
    conclusions: list[dict] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    legal_notice: str = "This tool provides legal information for screening purposes, not legal advice."
