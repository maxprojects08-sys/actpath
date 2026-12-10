"""Independent, pure-Python AI Act screening rules over the canonical JSON graph data."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from actpath.audit_types import AuditProfile

PROHIBITION_IDS = {
    "manipulation_or_deception": "prohibited_article5_a",
    "exploitation_of_vulnerability": "prohibited_article5_b",
    "social_scoring": "prohibited_article5_c",
    "predictive_crime_risk": "prohibited_article5_d",
    "untargeted_facial_scraping": "prohibited_article5_e",
    "emotion_workplace_or_school": "prohibited_article5_f",
    "sensitive_biometric_inference": "prohibited_article5_g",
    "real_time_remote_biometric": "prohibited_article5_h",
    "nonconsensual_intimate_material": "prohibited_nonconsensual_intimate_material",
    "child_sexual_abuse_material_generation": "prohibited_child_sexual_abuse_material",
}
EXCEPTION_TASK_IDS = {
    "narrow_procedural": "exception_narrow_procedural",
    "improve_human_work": "exception_improve_human_work",
    "pattern_detection": "exception_pattern_detection",
    "preparatory": "exception_preparatory",
}
TRANSPARENCY_IDS = {
    "direct_human_interaction": "ai_interaction_notice",
    "generates_synthetic_content": "synthetic_content_marking",
    "public_interest_text": "deepfake_disclosure",
    "emotion_recognition": "emotion_biometric_notice",
    "biometric_categorisation": "emotion_biometric_notice",
}


@dataclass(frozen=True)
class ReferenceDecision:
    verdict: str
    articles: frozenset[str]
    key_date: str | None


def _day(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _application_date(
    schedule: str, profile: AuditProfile, nodes: dict[str, dict[str, Any]], edges: list[dict[str, str]],
) -> dict[str, Any] | None:
    as_of = _day(profile.as_of_date)
    known_on = _day(profile.as_known_on or profile.as_of_date)
    versions = {
        edge["to"] for edge in edges
        if edge["type"] == "GOVERNS_APPLICATION"
        and nodes.get(edge["to"], {}).get("schedule") == schedule
        and date.fromisoformat(nodes.get(edge["from"], {}).get("recorded_from", "1900-01-01")) <= known_on
        and date.fromisoformat(nodes.get(edge["from"], {}).get("valid_from", "1900-01-01")) <= as_of
    }
    return max(
        (nodes[node_id] for node_id in versions),
        key=lambda item: (item.get("valid_from", ""), item.get("recorded_from", "")),
        default=None,
    )


def evaluate(profile: AuditProfile, source: Path) -> ReferenceDecision:
    """Apply explicit rules without Relate, Cypher, or the graph-audit implementation."""
    data = json.loads(source.read_text(encoding="utf-8"))
    nodes = {node["id"]: node for node in data["nodes"]}
    edges = data["edges"]
    outgoing: dict[tuple[str, str], list[str]] = {}
    incoming: dict[tuple[str, str], list[str]] = {}
    for edge in edges:
        outgoing.setdefault((edge["from"], edge["type"]), []).append(edge["to"])
        incoming.setdefault((edge["to"], edge["type"]), []).append(edge["from"])

    selected_practices = {
        PROHIBITION_IDS[code] for code in profile.possible_prohibited_practices if code in PROHIBITION_IDS
    }
    selected_points: set[str] = set()
    if profile.annex_iii_points:
        selected_points = {
            node_id for node_id, node in nodes.items()
            if node.get("label") == "AnnexIIIPoint" and node.get("point_code") in profile.annex_iii_points
        }
    elif profile.annex_iii_areas:
        selected_areas = {
            node_id for node_id, node in nodes.items()
            if node.get("label") == "AnnexIIIArea" and node.get("area_code") in profile.annex_iii_areas
        }
        selected_points = {
            edge["from"] for edge in edges if edge["type"] == "PART_OF" and edge["to"] in selected_areas
        }

    exception_ok = (
        profile.exception_no_significant_risk
        and profile.exception_no_material_influence
        and any(task in EXCEPTION_TASK_IDS for task in profile.exception_task_codes)
        and not profile.profiles_natural_persons
    )
    exception_points = {
        point for point in selected_points
        if exception_ok and "article_6_3_exception" in incoming.get((point, "MAY_EXEMPT"), [])
    }
    is_prohibited = bool(selected_practices)
    high_points = selected_points - exception_points if not is_prohibited else set()
    high_i = profile.annex_i_eligible and not is_prohibited
    is_high = bool(high_points or high_i)
    is_gpai_provider = profile.provides_gpai_model

    transparency_ids = {
        node_id for field, node_id in TRANSPARENCY_IDS.items() if getattr(profile, field)
    }
    # Article 50 duties are surfaced even when a prohibited/high-risk category also applies.
    transparency_ids.intersection_update(nodes)

    if is_prohibited:
        verdict = "PROHIBITED"
    elif is_gpai_provider:
        verdict = "GPAI"
    elif exception_points and not is_high:
        verdict = "NOT HIGH-RISK"
    elif is_high:
        verdict = "HIGH-RISK"
    elif transparency_ids:
        verdict = "TRANSPARENCY"
    else:
        verdict = "MINIMAL"

    role_id = "role_deployer" if profile.role.lower() == "deployer" else "role_provider"
    obligation_ids: set[str] = set()

    def add_obligation(obligation_id: str) -> None:
        obligation = nodes.get(obligation_id)
        if not obligation:
            return
        obligation_ids.add(obligation_id)

    if high_points:
        risk = "high_risk_annex_iii"
        point_codes = {nodes[point].get("point_code") for point in high_points}
        for obligation_id in outgoing.get((risk, "REQUIRES"), []):
            if role_id not in outgoing.get((obligation_id, "BINDS"), []):
                continue
            if obligation_id == "deployer_explanation_right" and not profile.affected_person_explanation_trigger:
                continue
            if obligation_id == "deployer_worker_notice" and not (
                profile.deployer_is_employer and (point_codes & {"4(a)", "4(b)"} or profile.used_at_workplace)
            ):
                continue
            if obligation_id == "deployer_fundamental_rights_assessment":
                permitted = profile.deployer_is_public_body or profile.deployer_provides_public_services
                permitted = permitted or bool(point_codes & {"5(b)", "5(c)"})
                if "2" in point_codes or not permitted:
                    continue
            if obligation_id == "deployer_public_registration" and not (
                profile.deployer_is_public_body and "2" not in point_codes
            ):
                continue
            if obligation_id == "provider_registration" and "2" in point_codes:
                continue
            add_obligation(obligation_id)
        if role_id == "role_provider":
            for obligation_id in outgoing.get(("high_risk_annex_iii", "REQUIRES"), []):
                if obligation_id == "provider_obligations":
                    add_obligation(obligation_id)
                    for ensured in outgoing.get((obligation_id, "ENSURED_BY"), []):
                        if role_id in outgoing.get((ensured, "BINDS"), []):
                            add_obligation(ensured)

    if high_i:
        for obligation_id in outgoing.get(("high_risk_annex_i", "REQUIRES"), []):
            if role_id not in outgoing.get((obligation_id, "BINDS"), []):
                continue
            if obligation_id == "deployer_worker_notice" and not (
                profile.deployer_is_employer and profile.used_at_workplace
            ):
                continue
            add_obligation(obligation_id)

    if exception_points and not profile.profiles_natural_persons:
        for exception_id in outgoing.get(("article_6_3_exception", "REQUIRES"), []):
            add_obligation(exception_id)

    if profile.provides_gpai_model:
        for obligation_id in outgoing.get(("gpai_model", "REQUIRES"), []):
            if "role_provider" in outgoing.get((obligation_id, "BINDS"), []):
                add_obligation(obligation_id)

    if transparency_ids:
        for obligation_id in transparency_ids:
            if role_id in outgoing.get((obligation_id, "BINDS"), []):
                add_obligation(obligation_id)

    # Article 4(1) is the baseline duty returned for every screened role.
    add_obligation("ai_literacy")
    articles = {
        str(nodes[obligation].get("article", "")) for obligation in obligation_ids
        if nodes.get(obligation, {}).get("article") and outgoing.get((obligation, "DEFINED_IN"))
    }
    articles.update(str(nodes[node].get("article", "")) for node in selected_practices if nodes.get(node, {}).get("article"))
    if profile.uses_gpai_model or profile.uses_third_party_gpai_model:
        downstream = nodes.get("gpai_downstream_information_right")
        if downstream and downstream.get("article"):
            articles.add(str(downstream["article"]))

    main_date: str | None = None
    if is_prohibited:
        values = [nodes[node_id].get("effective_date") for node_id in selected_practices if node_id in nodes]
        valid = [value for value in values if value]
        main_date = min(valid) if valid else None
    elif high_i:
        schedule = _application_date("annex_i", profile, nodes, edges)
        main_date = schedule.get("effective_date") if schedule else None
    elif high_points:
        schedule = _application_date("annex_iii", profile, nodes, edges)
        main_date = schedule.get("effective_date") if schedule else None
    elif verdict == "TRANSPARENCY":
        values = [nodes[item].get("effective_date") for item in transparency_ids if item in nodes]
        valid = [value for value in values if value]
        main_date = min(valid) if valid else None
    elif is_gpai_provider:
        values = [nodes[node].get("effective_date") for node in obligation_ids if node in nodes and "Article 53" in nodes[node].get("article", "")]
        valid = [value for value in values if value]
        main_date = min(valid) if valid else None

    return ReferenceDecision(verdict, frozenset(articles), main_date)
