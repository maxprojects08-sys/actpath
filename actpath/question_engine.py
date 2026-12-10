"""Pure-Python intake questions ranked by whether an answer can change screening."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


AREA_OPTIONS: tuple[dict[str, Any], ...] = (
    {"id": "employment_hiring", "label": "Choose, interview, or shortlist job candidates", "facts": {"annex_iii_points": ["4(a)"]}},
    {"id": "procedural_hiring", "label": "Only check recruitment paperwork; a person makes every hiring decision", "facts": {"annex_iii_points": ["4(a)"], "exception_task_codes": ["narrow_procedural"], "exception_no_significant_risk": True, "exception_no_material_influence": True, "human_final_decision": True}},
    {"id": "employment_management", "label": "Promote, dismiss, assign, or monitor workers", "facts": {"annex_iii_points": ["4(b)"]}},
    {"id": "credit", "label": "Decide who gets a loan, mortgage, or credit", "facts": {"annex_iii_points": ["5(b)"]}},
    {"id": "insurance", "label": "Price or assess a person's life or health insurance", "facts": {"annex_iii_points": ["5(c)"]}},
    {"id": "critical_infrastructure", "label": "Operate or maintain electricity, water, or other essential infrastructure", "facts": {"annex_iii_points": ["2"]}},
    {"id": "education", "label": "Admit, place, grade, or examine students", "facts": {"annex_iii_points": ["3(a)", "3(b)", "3(c)", "3(d)"]}},
    {"id": "public_benefits", "label": "Decide access to public benefits or essential services", "facts": {"annex_iii_points": ["5(a)"]}},
    {"id": "emergency", "label": "Triage emergency calls or dispatch emergency services", "facts": {"annex_iii_points": ["5(d)"]}},
    {"id": "election", "label": "Influence votes in an election or referendum", "facts": {"annex_iii_points": ["8(b)"]}},
    {"id": "court", "label": "Help a judge or court research or interpret the law", "facts": {"annex_iii_points": ["8(a)"]}},
    {"id": "migration", "label": "Assess asylum, visa, residence, or border-control cases", "facts": {"annex_iii_points": ["7(c)"]}},
    {"id": "law_enforcement", "label": "Support criminal investigations, evidence review, or crime-risk assessments", "facts": {"annex_iii_points": ["6(a)", "6(b)", "6(c)", "6(d)", "6(e)"]}},
    {"id": "migration_polygraph", "label": "Use a polygraph or assess risk in a migration or border case", "facts": {"annex_iii_points": ["7(a)", "7(b)"]}},
    {"id": "biometric_live", "label": "Identify people remotely from live face or biometric data", "facts": {"annex_iii_points": ["1(a)"], "possible_prohibited_practices": ["real_time_remote_biometric"]}},
    {"id": "emotion_school_work", "label": "Infer emotions at work or in a school", "facts": {"annex_iii_points": ["1(c)"], "emotion_recognition": True, "possible_prohibited_practices": ["emotion_workplace_or_school"]}},
    {"id": "social_scoring", "label": "Score people across unrelated parts of their lives", "facts": {"possible_prohibited_practices": ["social_scoring"]}},
    {"id": "manipulation", "label": "Manipulate or deceive people into decisions that harm them", "facts": {"possible_prohibited_practices": ["manipulation_or_deception"]}},
    {"id": "vulnerability", "label": "Exploit age, disability, or social/economic vulnerability to cause harm", "facts": {"possible_prohibited_practices": ["exploitation_of_vulnerability"]}},
    {"id": "face_scraping", "label": "Build or expand face databases by indiscriminately scraping images", "facts": {"possible_prohibited_practices": ["untargeted_facial_scraping"]}},
    {"id": "sensitive_biometrics", "label": "Infer sensitive traits from biometric data", "facts": {"possible_prohibited_practices": ["sensitive_biometric_inference"]}},
    {"id": "chatbot", "label": "Let people interact with a chatbot or virtual assistant", "facts": {"direct_human_interaction": True}},
    {"id": "generated_content", "label": "Generate or alter images, video, audio, or text", "facts": {"generates_synthetic_content": True}},
    {"id": "public_deepfake", "label": "Create a deepfake or publish AI-generated public-interest text", "facts": {"generates_synthetic_content": True, "public_interest_text": True}},
    {"id": "internal_business", "label": "None of these — an internal task for my business", "facts": {}},
)

ROLE_OPTIONS: tuple[dict[str, Any], ...] = (
    {"id": "provider", "label": "I or my organisation built it or sell it", "facts": {"role": "provider"}},
    {"id": "deployer", "label": "I or my organisation use it, but someone else built it", "facts": {"role": "deployer"}},
    {"id": "gpai_provider", "label": "I or my organisation provide the general-purpose model itself", "facts": {"role": "provider", "provides_gpai_model": True}},
)


def _selected_point_ids(facts: dict[str, Any]) -> set[str]:
    return set(facts.get("annex_iii_points", []))


def next_question(facts: dict[str, Any], answered: set[str]) -> dict[str, Any] | None:
    """Return the highest-priority unresolved question that could change the result."""
    points = _selected_point_ids(facts)
    has_trigger = bool(
        points
        or facts.get("possible_prohibited_practices")
        or facts.get("direct_human_interaction")
        or facts.get("generates_synthetic_content")
        or facts.get("annex_i_product")
        or facts.get("provides_gpai_model")
    )
    if not has_trigger and "area" not in answered:
        return {
            "id": "area", "kind": "multi_select", "prompt": "What does it decide or influence?",
            "why": "Annex III and Article 5 classify some uses by the decision or activity the AI affects.",
            "article": "Annex III; Article 5", "options": list(AREA_OPTIONS),
        }
    role = str(facts.get("role") or "")
    confidence = float(facts.get("fact_confidence", {}).get("role", 0.0))
    if (not role or confidence < 0.75) and "role" not in answered:
        return {
            "id": "role", "kind": "single_select", "prompt": "Who built or provides the AI?",
            "why": "Provider and deployer duties differ. A downstream user does not inherit model-provider duties.",
            "article": "Articles 3(3), 3(4), 16, and 26", "options": list(ROLE_OPTIONS),
        }
    limited_task = bool(facts.get("exception_task_codes")) or any(
        term in str(facts.get("description", "")).casefold()
        for term in ("only checks", "procedural", "preparatory", "narrow task")
    )
    if points & {"4(a)", "4(b)"} and limited_task and facts.get("human_final_decision") is None and "human" not in answered:
        return {
            "id": "human", "kind": "single_select", "prompt": "Does a person make the final decision?",
            "why": "Human review is relevant to the limited Article 6(3) exception, but does not by itself remove high-risk status.",
            "article": "Article 6(3)", "options": [
                {"id": "yes", "label": "Yes", "facts": {"human_final_decision": True}},
                {"id": "no", "label": "No", "facts": {"human_final_decision": False}},
                {"id": "unsure", "label": "Not sure", "facts": {"human_final_decision": None}},
            ],
        }
    if role == "deployer" and points & {"5(a)", "5(b)", "5(c)"} and "public_body" not in answered:
        return {
            "id": "public_body", "kind": "single_select", "prompt": "Are you a public body or providing a public service?",
            "why": "This can trigger a fundamental-rights impact assessment in the cases covered by Article 27.",
            "article": "Article 27(1)", "options": [
                {"id": "yes", "label": "Yes, public authority or public service provider", "facts": {"deployer_is_public_body": True, "deployer_provides_public_services": True}},
                {"id": "no", "label": "No", "facts": {"deployer_is_public_body": False}},
                {"id": "unsure", "label": "Not sure", "facts": {}},
            ],
        }
    return None


def apply_answer(facts: dict[str, Any], question: dict[str, Any], answer_ids: list[str]) -> dict[str, Any]:
    """Return a copy of extracted facts merged with user-selected answers."""
    updated = deepcopy(facts)
    if question["id"] == "area":
        updated["annex_iii_points"] = list(updated.get("annex_iii_points", []))
        updated["possible_prohibited_practices"] = list(updated.get("possible_prohibited_practices", []))
    for option in question["options"]:
        if option["id"] not in answer_ids:
            continue
        for key, value in option["facts"].items():
            if isinstance(value, list):
                updated[key] = sorted(set(updated.get(key, [])) | set(value))
            else:
                updated[key] = value
            updated.setdefault("fact_confidence", {})[key] = 1.0
            updated.setdefault("fact_reasons", {})[key] = f"User answer to {question['prompt']}: {option['label']}"
    updated.setdefault("answered_questions", []).append(question["id"])
    return updated


def questions_for_intake(facts: dict[str, Any], answers: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Build no more than two context-sensitive questions in statutory priority order."""
    current = deepcopy(facts)
    result: list[dict[str, Any]] = []
    answered: set[str] = set()
    for question_id, answer_ids in answers.items():
        question = next_question(current, answered)
        if question is None or question["id"] != question_id:
            continue
        result.append(question)
        current = apply_answer(current, question, answer_ids)
        answered.add(question_id)
    while len(result) < 2:
        question = next_question(current, answered)
        if question is None:
            break
        result.append(question)
        answered.add(question["id"])
        # A question without an answer should not cause later questions to appear.
        break
    return result


def would_change_if(facts: dict[str, Any], ruled_out: list[str]) -> list[str]:
    """Explain omitted use cases that would lead to a different screening path."""
    options = {item["id"]: item for item in AREA_OPTIONS}
    selected_points = _selected_point_ids(facts)
    sentences: list[str] = []
    for option_id in ruled_out:
        option = options.get(option_id)
        if not option or option_id == "internal_business":
            continue
        addition = option["facts"]
        added_points = set(addition.get("annex_iii_points", [])) - selected_points
        if added_points:
            article = "Annex III " + ", ".join(sorted(added_points))
            sentences.append(f"If it also {option['label'].lower()}, {article} could make it high-risk.")
        elif addition.get("possible_prohibited_practices"):
            sentences.append(f"If it also {option['label'].lower()}, Article 5 could prohibit that practice.")
        elif addition.get("direct_human_interaction") or addition.get("generates_synthetic_content"):
            sentences.append(f"If it also {option['label'].lower()}, an Article 50 transparency duty could apply to its provider.")
    return sentences
