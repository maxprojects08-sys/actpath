"""Local-first, reviewable fact suggestions for the quick intake screen."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from actpath.extraction import extract_with_optional_llm, suggest_from_description
from actpath.retrieval import DEFAULT_DATABASE, suggest_annex_iii_points
from actpath.question_engine import next_question

VECTOR_POINT_THRESHOLD = 0.72


def _suggest_local_analysis_facts(
    description: str,
    database: Path = DEFAULT_DATABASE,
    *,
    vector_threshold: float = VECTOR_POINT_THRESHOLD,
) -> dict[str, Any]:
    """Combine explicit keyword matches with only high-confidence local point matches."""
    facts = suggest_from_description(description)
    nearby = suggest_annex_iii_points(description, database, limit=3)
    keyword_points = set(facts.get("annex_iii_points", []))
    matched = set(keyword_points)
    matched.update(
        item["point_code"] for item in nearby
        if float(item.get("vector_score") or 0) >= vector_threshold
    )
    facts["annex_iii_points"] = sorted(matched)
    facts["nearby_annex_iii_points"] = nearby
    confidence = facts.setdefault("fact_confidence", {}).setdefault("annex_iii_points", {})
    reasons = facts.setdefault("fact_reasons", {})
    for point in matched:
        candidate = next((item for item in nearby if item["point_code"] == point), None)
        confidence.setdefault(point, 0.9 if point in keyword_points else float(candidate.get("vector_score") or 0) if candidate else 0.0)
        if candidate and f"Annex III {point}" not in reasons:
            reasons[f"Annex III {point}"] = (
                f"Closest local point suggestion (score {float(candidate.get('vector_score') or 0):.2f}); confirm this matches the intended use."
            )
    facts["human_decision_unclear"] = (
        bool(matched & {"4(a)", "4(b)"})
        and facts.get("human_final_decision") is None
    )
    facts["description"] = description
    open_question = next_question(facts, set())
    facts["open_questions"] = [open_question] if open_question else []
    return facts


def suggest_analysis_facts(
    description: str,
    database: Path = DEFAULT_DATABASE,
    *,
    use_llm: bool = False,
    llm_client: Any = None,
    vector_threshold: float = VECTOR_POINT_THRESHOLD,
) -> dict[str, Any]:
    """Use optional consented LLM suggestions, then retain local evidence and point matches."""
    facts = _suggest_local_analysis_facts(description, database, vector_threshold=vector_threshold)
    if not use_llm:
        return facts
    llm = extract_with_optional_llm(description, user_opted_in=True, client=llm_client)
    llm_points = set(llm.get("annex_iii_points", []))
    facts.update({key: value for key, value in llm.items() if key != "annex_iii_points"})
    facts["annex_iii_points"] = sorted(set(facts["annex_iii_points"]) | llm_points)
    facts["human_decision_unclear"] = (
        bool(set(facts["annex_iii_points"]) & {"4(a)", "4(b)"})
        and facts.get("human_final_decision") is None
    )
    return facts

