"""Rule-based EU AI Act screening with graph-linked legal evidence."""

from __future__ import annotations

from pathlib import Path

from actpath.audit_types import AuditProfile, AuditResult
from actpath.retrieval import (
    DEFAULT_DATABASE,
    nodes_by_id,
    required_obligations,
    retrieve_legal_nodes,
    transparency_obligations,
    transition_sources,
)

PROHIBITED_LABELS = {
    "manipulation_or_deception": "Potentially prohibited manipulative or deceptive practice selected.",
    "exploitation_of_vulnerability": "Potentially prohibited exploitation of vulnerability selected.",
    "social_scoring": "Potentially prohibited social scoring selected.",
    "untargeted_facial_scraping": "Potentially prohibited untargeted facial-image scraping selected.",
    "emotion_workplace_or_school": "Potentially prohibited workplace or education emotion recognition selected.",
    "sensitive_biometric_inference": "Potentially prohibited sensitive-trait biometric categorisation selected.",
    "real_time_remote_biometric": "Potentially prohibited real-time remote biometric identification selected.",
    "predictive_crime_risk": "Potentially prohibited individual crime-risk prediction based solely on profiling selected.",
    "nonconsensual_intimate_material": "Potentially prohibited generation or manipulation of realistic intimate material without the depicted person's consent selected (Article 5(1)(ba), applicable from 2 December 2026).",
    "child_sexual_abuse_material_generation": "Potentially prohibited generation or manipulation of child sexual abuse material selected (Article 5(1)(bb), applicable from 2 December 2026).",
}


def run_audit(profile: AuditProfile, database: Path = DEFAULT_DATABASE) -> AuditResult:
    """Screen stated facts, then retrieve the legal graph paths and citations."""
    result = AuditResult(system_name=profile.system_name.strip() or "Unnamed AI system", screening_status="Initial screening")
    result.assumptions.append(
        "Classification uses only the facts and categories selected by the user; it does not independently verify the deployment context."
    )

    selected_prohibitions = [code for code in profile.possible_prohibited_practices if code in PROHIBITED_LABELS]
    for code in selected_prohibitions:
        result.findings.append(PROHIBITED_LABELS[code])
    if selected_prohibitions:
        result.risk_categories.append("Potentially prohibited practice — Article 5")
        legal_ids = {"prohibited_practices"}
        if "nonconsensual_intimate_material" in selected_prohibitions:
            legal_ids.add("prohibited_nonconsensual_intimate_material")
        if "child_sexual_abuse_material_generation" in selected_prohibitions:
            legal_ids.add("prohibited_child_sexual_abuse_material")
        result.related_sources.extend(nodes_by_id(sorted(legal_ids), database))

    if profile.annex_iii_areas:
        result.risk_categories.append("Potential high-risk AI system — Article 6(2) and Annex III")
        result.findings.append(
            "One or more Annex III areas were selected. Verify the precise intended purpose and the Article 6(3) exception before relying on this result."
        )
    if profile.annex_i_product:
        result.risk_categories.append("Potential high-risk product AI — Article 6(1) and Annex I")
        result.findings.append(
            "The system was marked as a safety component or product covered by Annex I. Verify the applicable product legislation and conformity route."
        )
    if not profile.category_ids and not selected_prohibitions:
        result.risk_categories.append("No high-risk or prohibited trigger selected")
        result.findings.append(
            "This does not establish that the system is outside the AI Act or legally low-risk; review all applicable definitions, scope rules and use cases."
        )

    result.obligations = required_obligations(profile, database)
    if profile.role.lower() == "provider":
        result.obligations = [item for item in result.obligations if item["obligation_id"] != "deployer_obligations"]
    elif profile.role.lower() == "deployer":
        result.obligations = [item for item in result.obligations if item["obligation_id"] != "provider_obligations"]
    result.transparency_obligations = transparency_obligations(profile, database)
    if profile.uses_gpai_model:
        result.findings.append("A general-purpose AI model is used; assess downstream system duties and the model provider's separate Articles 53-55 duties.")
        result.related_sources.extend(retrieve_legal_nodes("general-purpose AI model documentation systemic risk duties pre-existing model transition Article 53 55 111(3)", database, 5))
    if profile.gpai_systemic_risk:
        result.findings.append("The model was flagged as having systemic risk; this screening does not verify the statutory classification criteria.")
    if profile.generates_synthetic_content:
        result.related_sources.extend(retrieve_legal_nodes("synthetic content Article 50(2) pre-existing systems transition deadline 2 December 2026 Article 111(4)", database, 4))
    result.related_sources.extend(transition_sources(profile, database))
    if profile.role.lower() == "deployer":
        result.related_sources.extend(retrieve_legal_nodes("deployer responsibilities instructions monitoring logs Article 26", database, 3))
    else:
        result.related_sources.extend(retrieve_legal_nodes("provider high-risk obligations conformity documentation Article 16", database, 3))

    query = " ".join((profile.intended_purpose, profile.system_description, "EU AI Act risk obligations"))
    result.related_sources.extend(retrieve_legal_nodes(query, database, 5))
    seen: set[str] = set()
    result.related_sources = [
        item for item in result.related_sources if not (item["id"] in seen or seen.add(item["id"]))
    ]
    result.screening_status = "Urgent legal review recommended" if selected_prohibitions else "Screening complete — verify with a qualified reviewer"
    return result
