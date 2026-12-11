"""Local-first, reviewable fact suggestions for the quick intake screen."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from actpath.extraction import extract_with_optional_llm, suggest_from_description
from actpath.concepts import concepts_in
from actpath.intent_match import classify, facts_hint
from actpath.retrieval import DEFAULT_DATABASE, suggest_annex_iii_points
from actpath.question_engine import next_question

VECTOR_POINT_THRESHOLD = 0.72


def needs_one_more_fact(facts: dict[str, Any]) -> dict[str, str] | None:
    """Return the decisive unresolved fact instead of letting the UI guess it."""
    answered = set(facts.get("answered_questions", []))
    if facts.get("role_defaulted") or (facts.get("role_unclear") and "role" not in answered):
        return {
            "id": "role",
            "label": "Role",
            "question": "Did you build or provide the AI, or do you use an AI built by someone else?",
        }

    points = set(facts.get("annex_iii_points", []))
    limited_task = bool(facts.get("exception_task_codes"))
    if (
        points & {"4(a)", "4(b)"}
        and limited_task
        and facts.get("human_final_decision") is None
        and (facts.get("human_decision_unclear") or "human" in answered)
    ):
        return {
            "id": "human_final_decision",
            "label": "Final decision",
            "question": "Does a person make the final decision after reviewing the AI output?",
        }

    if facts.get("annex_iii_area_unclear") or facts.get("area_unclear"):
        return {
            "id": "annex_iii_area",
            "label": "Annex III area",
            "question": "Which Annex III activity does the system support?",
        }

    contradictory = facts.get("contradictory_facts")
    if contradictory:
        first = contradictory[0] if isinstance(contradictory, list) else contradictory
        if isinstance(first, dict):
            return {
                "id": str(first.get("id", "fact")),
                "label": str(first.get("label", "Conflicting fact")),
                "question": str(first.get("question", "Please confirm the conflicting fact.")),
            }
        return {"id": "fact", "label": "Conflicting fact", "question": str(first)}
    return None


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



# How the deterministic intent matcher (actpath.intent_match) joins the keyword rules in the intake.
MATCHER_SUGGEST = 0.5  # a matcher reading fills a gap the rules left only at or above this confidence
MATCHER_OVERRIDE = 0.7  # ... and adds a second reading next to weak rules only at or above this
MATCHER_PROHIBITED = 0.7  # an Article 5 practice from the matcher alone needs this (and its legal elements)
MATCHER_MINIMAL = 0.7  # an everyday reading from the matcher alone needs this
# ... or this when the text affirms no decision about people (10-fold CV: precision 0.886 in 0.5-0.7 then, about 0.89 at 0.7-0.8 before this rule)
MATCHER_MINIMAL_NO_DECISION = 0.5
SURE_RULE = 0.8  # rule readings at or above this are strong; the wizard pre-selects them
# A matcher reading's fact confidence is the precision the matcher measured in 10-fold cross-validation for its
# score band (python -m scripts.eval_intent_match, "precision_by_confidence"), so 0.7+ reads as sure as a rule.
MATCHER_PRECISION_BY_SCORE = ((0.9, 0.9863), (0.7, 0.942), (0.5, 0.7737), (0.3, 0.6412))


# The same, measured only on the Annex III readings whose area a rule topic of the same area corroborates (e.g. the
# "hiring" topic next to a 4(a) reading): 10-fold cross-validation over the exemplar bank, topics from the rules.
# Corroborated: a rule topic of the same area plus an affirmed action concept (ACTION_CONCEPTS), or a concept of the same
# area (AREA_CONCEPTS) plus an affirmed decision about people (PERSON_DECISION_CONCEPTS).
MATCHER_PRECISION_CORROBORATED = ((0.9, 0.987), (0.7, 0.962), (0.5, 0.816), (0.3, 0.702))
# Concepts (actpath.concepts) that say the system decides about, sorts or evaluates people. Read outside negated spans,
# so "it doesn't rank or filter anything" carries none.
# (ADMIT, GRADE, STREAM, PROMOTE and ALLOCATE are left out here: "admissions office", "points", "level", "rewards" and
# "schedule" name a context as often as a decision.)
PERSON_DECISION_CONCEPTS = frozenset((
    "DECISION_ABOUT_PERSON", "DENIAL", "SCREEN", "FIRE", "SCORE_PEOPLE", "PENALISE",
    "REVOKE", "PROFILE", "IDENTIFY", "WATCHLIST", "CONTROL", "LIE", "CHEAT", "PROCTOR"))
ACTION_CONCEPTS = PERSON_DECISION_CONCEPTS | frozenset((
    "ADMIT", "GRADE", "STREAM", "PROMOTE", "ALLOCATE", "MONITOR", "PREDICT", "INFER", "EMOTION", "PRICE", "VERIFY", "SECURITY_RISK", "PERSUADE", "EVIDENCE"))
AREA_CONCEPTS = {
    "1": frozenset(("FACE", "BIOMETRIC", "EMOTION", "WATCHLIST", "SENSITIVE")), "2": frozenset(("INFRASTRUCTURE",)),
    "3": frozenset(("STUDENT", "SCHOOL", "EXAM", "ADMIT", "GRADE", "STREAM", "PROCTOR", "CHEAT")),
    "4": frozenset(("JOB", "APPLICANT", "CV", "INTERVIEW", "WORKER", "EMPLOYER", "FIRE", "PROMOTE", "PRODUCTIVITY")),
    "5": frozenset(("CREDIT", "INSURANCE", "BENEFIT", "EMERGENCY")), "6": frozenset(("POLICE", "CRIME", "VICTIM", "EVIDENCE")),
    "7": frozenset(("MIGRANT", "BORDER")), "8": frozenset(("COURT", "LAW", "ELECTION"))}
_NEGATED_CLAUSE = re.compile(r"\b(no|not|never|without|nothing|doesn't|does not|don't|do not|isn't|is not|won't|cannot|can't|nor|doesnt|dont|isnt|wont|cant|didnt)\b")


def affirmed_concepts(description: str) -> set[str]:
    """Concepts of the text outside negated spans (from a negation word to the end of its clause)."""
    parts = re.split(r"[.;,!?()]|\bbut\b", description.casefold().replace("\u2019", "'"))
    kept = []
    for part in parts:
        negation = _NEGATED_CLAUSE.search(part)
        kept.append(part[:negation.start()] if negation else part)  # a negation covers the rest of its clause
    return set(concepts_in(" . ".join(kept)))
# Rule topics that name an Annex III area (the first character of the point code).
TOPIC_AREA = {
    "face_recognition": "1", "biometric_categorisation": "1", "emotion_detection": "1", "energy_grid": "2", "water_gas_network": "2",
    "traffic_control": "2", "exam_proctoring": "3", "admissions": "3", "grading": "3", "hiring": "4", "employee_monitoring": "4",
    "credit_scoring": "5", "insurance_pricing": "5", "benefits_eligibility": "5", "emergency_triage": "5", "predictive_policing": "6",
    "law_enforcement": "6", "border_control": "7", "justice": "8", "elections": "8"}


def matcher_precision(score: float, *, corroborated: bool = False) -> float:
    table = MATCHER_PRECISION_CORROBORATED if corroborated else MATCHER_PRECISION_BY_SCORE
    return next((precision for floor, precision in table if score >= floor), 0.0)
# Topics in or next to an area the Act regulates; any other topic is an everyday use, and then the matcher alone
# must be near-certain (MATCHER_EVERYDAY_TOPIC) to add a high-risk or prohibited reading.
REGULATED_TOPICS = frozenset((
    "gpai_training", "social_scoring", "manipulation", "biometric_categorisation", "emotion_detection", "face_recognition", "deepfake", "voice_cloning",
    "exam_proctoring", "admissions", "grading", "hiring", "employee_monitoring", "credit_scoring", "insurance_pricing", "benefits_eligibility",
    "emergency_triage", "medical_imaging", "medical_diagnosis", "predictive_policing", "border_control", "law_enforcement", "justice", "elections",
    "energy_grid", "water_gas_network", "traffic_control", "driving_assist", "machine_safety", "toys"))
MATCHER_EVERYDAY_TOPIC = 0.9
_FLAG_FACTS = ("annex_i_product", "direct_human_interaction", "generates_synthetic_content", "public_interest_text", "provides_gpai_model",
               "emotion_recognition", "biometric_categorisation")


def apply_intent_matcher(facts: dict[str, Any], description: str) -> dict[str, Any]:
    """Add the intent matcher's reading where the rules found nothing, never against strong rules.

    The rules stay first. The matcher fills a gap (no use, practice or flag found; a topic alone is a gap) at
    confidence >= MATCHER_SUGGEST, offers its own Annex III reading next to different rule readings at >= MATCHER_OVERRIDE,
    and never sets an Article 5 practice below MATCHER_PROHIBITED (the matcher's own legal-element gate also applies).
    Its suggestion carries the precision measured for its score band, so the wizard confirms it only when that is high, and the
    reason names the closest exemplar. The person still confirms every reading.
    """
    result = classify(description)
    category, confidence = result.get("category"), float(result.get("confidence") or 0.0)
    candidates = result.get("candidates") or []
    exemplar = str(candidates[0].get("matched_exemplar") or "") if candidates and category == candidates[0].get("category") else ""
    note: dict[str, Any] = {"category": category, "confidence": round(confidence, 3), "abstained": bool(result.get("abstained")),
                            "fallback_from_prohibited": bool(result.get("fallback_from_prohibited")), "matched_exemplar": exemplar,
                            "used": False, "reason": "",
                            # Up to three readings for a "Did you mean A, B or C?" pick when nothing is sure (a later matcher
                            # may return them as result["choices"]; else the ranked candidates are used).
                            "choices": [{"category": str(item.get("category")), "label": str(item.get("label") or ""),
                                         "confidence": round(float(item.get("score") or item.get("confidence") or 0.0), 3),
                                         "matched_exemplar": str(item.get("matched_exemplar") or "")}
                                        for item in (result.get("choices") or candidates)[:3] if item.get("category")]}
    facts["intent_match"] = note
    if not category:
        return facts
    points = list(facts.get("annex_iii_points") or [])
    confidence_by_point = facts.setdefault("fact_confidence", {}).setdefault("annex_iii_points", {})
    practices = list(facts.get("possible_prohibited_practices") or [])
    strong_points = [point for point in points if float(confidence_by_point.get(point, 0.9)) >= SURE_RULE]
    rule_signal = bool(strong_points or practices or any(facts.get(flag) is True for flag in _FLAG_FACTS))
    reason = f"Similar to: {exemplar}" if exemplar else "Similar to the matcher's examples for this use"
    topic_ids = [str(topic.get("id")) for topic in facts.get("topics") or []]
    # Only everyday topics (none in or next to a regulated area): then the matcher alone must be near-certain.
    # An everyday topic next to the reading: the matcher must be near-certain, unless the text affirms a decision about people.
    concepts = affirmed_concepts(description)
    everyday_topic = any(topic not in REGULATED_TOPICS for topic in topic_ids) and not concepts & PERSON_DECISION_CONCEPTS
    if everyday_topic and category.startswith(("annex_iii:", "art5:")) and confidence < MATCHER_EVERYDAY_TOPIC:
        note["reason"] = "An everyday topic was read in the text; the matcher's reading was not strong enough to add."
        return facts
    hint = facts_hint(category)

    def use(kind: str) -> None:
        note.update(used=True, reason=reason, applied=kind)

    if category == "minimal":
        floor = MATCHER_MINIMAL if concepts & PERSON_DECISION_CONCEPTS else MATCHER_MINIMAL_NO_DECISION
        if not rule_signal and not points and not facts.get("topics") and confidence >= floor:
            facts["topics"] = [{"id": "everyday_tool", "label": "An everyday tool that does not decide about people", "phrase": ""}]
            use("topic")
        return facts
    if "annex_iii_points" in hint:
        point = hint["annex_iii_points"][0]
        if point in points:
            note["agrees_with_rules"] = True
            return facts
        # A gap (no use or practice, or only a topic or flag): fill it at MATCHER_SUGGEST. A different use than the rules: offer the
        # matcher's reading too at MATCHER_OVERRIDE, or at MATCHER_SUGGEST when the text corroborates its area (the person picks
        # in the wizard); rule readings are never removed.
        # An Article 50, GPAI or Annex I flag is no competing use: it can come with an Annex III use.
        use_signal = bool(strong_points or practices)
        corroborated = ((any(TOPIC_AREA.get(topic) == point[0] for topic in topic_ids) and bool(concepts & ACTION_CONCEPTS))
                        or (bool(concepts & AREA_CONCEPTS.get(point[0], frozenset())) and bool(concepts & PERSON_DECISION_CONCEPTS)))
        override = MATCHER_SUGGEST if corroborated else MATCHER_OVERRIDE
        if (not use_signal and confidence >= MATCHER_SUGGEST) or (not practices and confidence >= override):
            facts["annex_iii_points"] = sorted(set(points) | {point})
            confidence_by_point[point] = matcher_precision(confidence, corroborated=corroborated)
            facts.setdefault("fact_reasons", {})[f"Annex III {point}"] = reason
            facts["human_decision_unclear"] = bool(set(facts["annex_iii_points"]) & {"4(a)", "4(b)"}) and facts.get("human_final_decision") is None
            use("annex_iii")
        return facts
    if "possible_prohibited_practices" in hint:
        practice = hint["possible_prohibited_practices"][0]
        if practice in practices:
            note["agrees_with_rules"] = True
        elif not rule_signal and confidence >= MATCHER_PROHIBITED:
            facts["possible_prohibited_practices"] = practices + [practice]
            facts["fact_confidence"].setdefault("possible_prohibited_practices", {})[practice] = matcher_precision(confidence)
            facts.setdefault("fact_reasons", {})[f"Article 5: {practice}"] = reason
            use("art5")
        return facts
    if not rule_signal and confidence >= MATCHER_SUGGEST:
        for key, value in hint.items():
            facts[key] = value
            facts.setdefault("fact_reasons", {})[key] = reason
        use("flag")
    elif all(facts.get(key) == value for key, value in hint.items()):
        note["agrees_with_rules"] = True
    return facts
