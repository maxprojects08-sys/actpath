"""Four-step, plain-language intake for an ActPath screening."""

from __future__ import annotations

from typing import Any

import relate
import streamlit as st

from actpath.extraction import extract_with_optional_llm, openai_key_available
from actpath.intake import suggest_analysis_facts
from actpath.question_engine import apply_answer, next_question
from actpath.ui.common import (
    ANNEX_III_POINT_DATA,
    PROHIBITIONS,
    ensure_legal_database,
    friendly_error_message,
)
from actpath.ui.copy_text import WIZARD_COPY
from scripts.build_graph import DEFAULT_DATABASE

ROLE_CHOICES = tuple(option["label"] for option in WIZARD_COPY["step2"]["options"])
ROLE_BY_DESCRIPTION = {
    ROLE_CHOICES[0]: "provider",
    ROLE_CHOICES[1]: "deployer",
    ROLE_CHOICES[3]: "gpai_provider",
}
ROLE_EXPLANATIONS = {
    option["label"]: " ".join(filter(None, (option.get("explanation"), option.get("hint"))))
    for option in WIZARD_COPY["step2"]["options"]
}
EXAMPLES = {item["label"]: item["description"] for item in WIZARD_COPY["step1"]["chips"]}
AREA_CARD_IDS = {
    "biometrics": "biometrics",
    "critical_infrastructure": "critical_infrastructure",
    "education": "education",
    "employment": "work",
    "essential_services": "essential_services",
    "law_enforcement": "law_enforcement",
    "migration": "migration_borders",
    "justice": "justice",
    "democratic_processes": "elections",
}
AREA_LABELS = {
    key: next((card["label"] for card in WIZARD_COPY["step3"]["area_cards"] if card["id"] == card_id), card_id)
    for key, card_id in AREA_CARD_IDS.items()
}
POINTS_BY_AREA: dict[str, list[dict[str, Any]]] = {}
for _point in ANNEX_III_POINT_DATA:
    POINTS_BY_AREA.setdefault(_point["area_code"], []).append(_point)


def _point_label(point: dict[str, Any]) -> str:
    """Return a user-facing activity description without exposing an internal ID."""
    return str(point["summary"])


def _point_selection_changed() -> None:
    st.session_state["form_annex_iii_points"] = sorted(
        code for code in st.session_state.get("wizard_point_codes", [])
        if st.session_state.get(f"wizard_point_{code}", False)
    )


def _reset_for_description_edit() -> None:
    st.session_state["analysis_ready"] = False
    st.session_state["wizard_step"] = 1
    st.session_state.pop("last_result", None)
    st.session_state.pop("last_profile", None)


def _load_example(description: str) -> None:
    st.session_state["intake_description"] = description
    if not st.session_state.get("form_system_name"):
        st.session_state["form_system_name"] = ""
    _reset_for_description_edit()


def _prepare_intake() -> None:
    description = st.session_state.get("intake_description", "").strip()
    if not description:
        st.session_state["wizard_error"] = "Describe what the AI does before continuing."
        return
    try:
        ensure_legal_database()
        facts = suggest_analysis_facts(description, DEFAULT_DATABASE)
    except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
        st.session_state["wizard_error"] = friendly_error_message(exc)
        return

    if openai_key_available() and st.session_state.get("intake_llm_consent", False):
        try:
            llm_facts = extract_with_optional_llm(description, user_opted_in=True)
            for key, value in llm_facts.items():
                if key == "annex_iii_points":
                    facts[key] = sorted(set(facts.get(key, [])) | set(value))
                elif isinstance(value, bool) and value:
                    facts[key] = True
                elif isinstance(value, list) and value:
                    facts[key] = sorted(set(facts.get(key, [])) | set(value))
            st.session_state["analysis_notice"] = "Optional OpenAI suggestions are ready for your review."
        except Exception:
            st.session_state["analysis_notice"] = "Optional OpenAI extraction was unavailable; local suggestions were used."
    else:
        st.session_state["analysis_notice"] = "Local suggestions are ready. Your description was not sent to an external service."

    skip = {"review_note", "role", "role_unclear", "human_decision_unclear", "nearby_annex_iii_points"}
    for key, value in facts.items():
        if key in skip:
            continue
        st.session_state[f"form_{key}"] = value
        st.session_state[f"suggested_{key}"] = value
    detected_decision = facts.get("human_final_decision")
    st.session_state["form_human_final_decision"] = (
        "Yes" if detected_decision is True else "No" if detected_decision is False else "Not sure"
    )
    st.session_state["suggested_human_final_decision"] = st.session_state["form_human_final_decision"]
    st.session_state["form_annex_iii_points"] = list(facts.get("annex_iii_points", []))
    st.session_state["nearby_annex_iii_points"] = facts.get("nearby_annex_iii_points", [])
    st.session_state["form_role_selection"] = str(facts.get("role") or "")
    if not st.session_state.get("form_purpose", "").strip():
        st.session_state["form_purpose"] = description.split(".", 1)[0].strip()

    detected_role = facts.get("role")
    if facts.get("provides_gpai_model"):
        role_choice = ROLE_CHOICES[3]
    elif detected_role == "deployer":
        role_choice = ROLE_CHOICES[1]
    elif detected_role == "provider":
        role_choice = ROLE_CHOICES[0]
    else:
        role_choice = None
    st.session_state["wizard_role_choice"] = role_choice
    st.session_state["wizard_combined_perspective"] = "Provider"
    st.session_state["wizard_step"] = 2
    st.session_state["analysis_ready"] = False
    st.session_state.pop("wizard_error", None)


def _continue_from_role() -> None:
    choice = st.session_state.get("wizard_role_choice")
    if choice == ROLE_CHOICES[2]:
        choice = st.session_state.get("wizard_combined_perspective")
    if choice == "Provider":
        st.session_state["form_role_selection"] = "provider"
    elif choice == "Deployer":
        st.session_state["form_role_selection"] = "deployer"
    elif choice == ROLE_CHOICES[0]:
        st.session_state["form_role_selection"] = "provider"
    elif choice == ROLE_CHOICES[1]:
        st.session_state["form_role_selection"] = "deployer"
    elif choice == ROLE_CHOICES[3]:
        st.session_state["form_role_selection"] = "provider"
        st.session_state["form_provides_gpai_model"] = True
        st.session_state["form_uses_gpai_model"] = False
        st.session_state["form_uses_third_party_gpai_model"] = False
    else:
        st.session_state["wizard_error"] = "Choose the role you want to screen."
        return
    st.session_state["wizard_step"] = 3
    st.session_state.pop("wizard_error", None)


def _start_screening() -> None:
    if not st.session_state.get("form_role_selection"):
        st.session_state["wizard_error"] = "Choose a role before analyzing the system."
        st.session_state["wizard_step"] = 2
        return
    st.session_state["wizard_step"] = 4
    st.session_state["analysis_ready"] = True
    st.session_state.pop("wizard_error", None)


def _suggested_caption(key: str) -> None:
    value = st.session_state.get(f"suggested_{key}")
    if isinstance(value, bool):
        text = "Yes" if value else "No"
        st.caption(f"Local suggestion: {text}. Confirm or change this answer.")


def _question(key: str, label: str, why: str) -> None:
    st.checkbox(label, key=f"form_{key}", help=f"Why we ask: {why}")
    _suggested_caption(key)


def _render_point_cards() -> None:
    selected = set(st.session_state.get("form_annex_iii_points", []))
    st.session_state["wizard_point_codes"] = [point["point_code"] for point in ANNEX_III_POINT_DATA]
    for point in ANNEX_III_POINT_DATA:
        st.session_state.setdefault(f"wizard_point_{point['point_code']}", point["point_code"] in selected)

    st.subheader("Which activities match your system?")
    st.caption("We preselected close matches from your description. Open an area to review or change them.")
    for area_code, points in POINTS_BY_AREA.items():
        area_label = AREA_LABELS.get(area_code, area_code.replace("_", " ").title())
        expanded = any(point["point_code"] in selected for point in points)
        with st.expander(area_label, expanded=expanded):
            for point in points:
                code = point["point_code"]
                st.checkbox(
                    _point_label(point),
                    key=f"wizard_point_{code}",
                    on_change=_point_selection_changed,
                    help=f"Annex III point {code}. Confirm that the AI system is used for this purpose.",
                )


def _render_quick_questions() -> None:
    description = st.session_state.get("intake_description", "").casefold()
    selected = set(st.session_state.get("form_annex_iii_points", []))
    role = st.session_state.get("form_role_selection", "")
    has_people_decisions = bool(selected) or any(term in description for term in ("decision", "applicant", "worker", "student", "person"))
    has_conversation = any(term in description for term in ("chatbot", "chat bot", "assistant", "conversational", "talk to users"))
    has_content = st.session_state.get("form_generates_synthetic_content", False) or any(
        term in description for term in ("generate", "generated", "draft", "synthetic", "deepfake", "creates text", "creates video")
    )
    has_model = any(term in description for term in ("gpt", "llama", "model", "gpai", "foundation"))
    has_biometrics = any(term in description for term in ("biometric", "emotion recognition", "face recognition"))
    has_work_context = bool(selected & {"4(a)", "4(b)"}) or any(
        term in description for term in ("workplace", "at work", "employee", "worker", "hiring", "recruitment")
    )
    has_product = st.session_state.get("form_annex_i_product", False) or any(
        term in description for term in ("safety component", "medical device", "machinery", "vehicle type approval", "toy safety")
    )
    has_article5 = bool(st.session_state.get("form_possible_prohibited_practices")) or any(
        term in description for term in ("social score", "social scoring", "manipulate", "emotion recognition at work", "emotion recognition in school", "scrape facial")
    )

    if has_people_decisions:
        st.subheader("Decisions about people")
        st.selectbox(
            "Does a human review the final decision?",
            ["Not sure", "Yes", "No"],
            key="form_human_final_decision",
            help="Why we ask: human review can affect which duties and exceptions apply.",
        )
        st.caption(f"Local suggestion: {st.session_state.get('suggested_human_final_decision', 'Not sure')}. Confirm or change it.")
        if any(term in description for term in ("profile", "profiling", "score", "rank", "creditworthiness", "voter")):
            _question("profiles_natural_persons", "Does the system profile people?", "Profiling can override the Article 6(3) exception for Annex III systems.")

    if role == "deployer" and selected:
        st.subheader("Deployer context")
        if has_work_context:
            _question("deployer_is_employer", "Are you the employer using this system at work?", "Article 26(7) applies to an employer deploying a high-risk system in the workplace.")
            _question("used_at_workplace", "Is the system used in a workplace?", "This helps determine whether worker information duties apply.")
        if any(term in description for term in ("public body", "public authority", "government", "municipality", "ministry")) or selected & {"5(a)", "5(b)", "5(c)"}:
            _question("deployer_is_public_body", "Are you a public authority or acting on its behalf?", "Public deployers have additional registration and impact-assessment duties in defined cases.")
            _question("deployer_provides_public_services", "Do you provide a public service?", "Article 27 includes certain private entities that provide public services.")
        if selected & {"5(a)", "5(b)", "5(c)", "6(a)", "6(d)", "7(c)"}:
            _question("affected_person_explanation_trigger", "Could an AI-supported decision significantly affect a person?", "Article 86 gives a right to an explanation in defined significant-decision cases.")

    if has_conversation or st.session_state.get("form_direct_human_interaction", False):
        st.subheader("People and generated content")
        _question("direct_human_interaction", "Do people interact directly with the AI?", "Article 50(1) may require people to be told they are interacting with AI.")
    if has_content or st.session_state.get("form_generates_synthetic_content", False):
        if not (has_conversation or st.session_state.get("form_direct_human_interaction", False)):
            st.subheader("Generated content")
        _question("generates_synthetic_content", "Does the AI generate or alter content?", "Article 50 includes duties for certain synthetic outputs and deepfakes.")
        if any(term in description for term in ("public", "news", "election", "campaign")) or st.session_state.get("form_public_interest_text", False):
            _question("public_interest_text", "Is the content published to inform the public on an issue of public interest?", "Article 50(4) covers certain AI-generated or altered text published on public-interest matters.")
    if has_biometrics or st.session_state.get("form_emotion_recognition", False) or st.session_state.get("form_biometric_categorisation", False):
        st.subheader("Sensitive signals")
        _question("emotion_recognition", "Does it infer emotions from people?", "Emotion recognition can trigger transparency duties and may be prohibited in some work and education settings.")
        _question("biometric_categorisation", "Does it categorise people using biometric data?", "Biometric categorisation has specific notice and prohibited-practice rules.")
    if has_model or st.session_state.get("form_uses_third_party_gpai_model", False) or st.session_state.get("form_provides_gpai_model", False):
        st.subheader("General-purpose AI model")
        _question("uses_third_party_gpai_model", "Is your system built on a GPAI model supplied by another provider?", "Article 53 model-provider duties do not automatically belong to a downstream system provider.")
        if st.session_state.get("form_provides_gpai_model", False):
            _question("gpai_systemic_risk", "Has the GPAI model been classified as presenting systemic risk?", "Article 55 adds duties for GPAI model providers whose models present systemic risk.")
    if has_product:
        st.subheader("Product safety")
        _question("annex_i_product", "Is the AI a safety component of an Annex I regulated product?", "Article 6(1) depends on the product law and conformity-assessment conditions.")
    if has_article5:
        st.subheader("Potentially prohibited practices")
        st.multiselect(
            "Does any of these practices describe the system?",
            options=list(PROHIBITIONS),
            format_func=lambda value: PROHIBITIONS[value],
            key="form_possible_prohibited_practices",
            help="Why we ask: Article 5 bans specific practices. Select only a practice that matches the actual use.",
        )

    if selected and (
        st.session_state.get("form_exception_task_codes")
        or st.session_state.get("form_exception_no_significant_risk")
        or st.session_state.get("form_exception_no_material_influence")
        or any(term in description for term in ("only checks", "procedural", "preparatory", "human makes the final decision"))
    ):
        with st.expander("Article 6(3) exception", expanded=True):
            _question("exception_no_significant_risk", "Is there no significant risk of harm?", "This is one required condition for the Article 6(3) exception.")
            _question("exception_no_material_influence", "Does the AI have no material influence on the final decision?", "The exception also requires no material influence, and it never applies when the system profiles people.")
            st.multiselect(
                "Does it perform one of these limited tasks?",
                options=["narrow_procedural", "improve_human_work", "pattern_detection", "preparatory"],
                format_func=lambda value: {
                    "narrow_procedural": "A narrow procedural task",
                    "improve_human_work": "Improve a completed human activity",
                    "pattern_detection": "Detect patterns with proper human review",
                    "preparatory": "A preparatory task",
                }[value],
                key="form_exception_task_codes",
                help="Why we ask: at least one task type listed in Article 6(3) is required.",
            )


def _finalize_intake() -> None:
    facts = st.session_state.get("intake_facts", {})
    if not facts.get("role"):
        facts["role"] = "provider"
        facts["role_defaulted"] = True
        facts.setdefault("fact_reasons", {})["role"] = "Role was unclear; defaulted to provider duties, the broader screening perspective."
    st.session_state["intake_facts"] = facts
    facts["open_questions"] = []
    ignored = {"role_unclear", "human_decision_unclear", "nearby_annex_iii_points", "fact_confidence", "fact_reasons", "open_questions", "review_note", "description", "question_answers"}
    for key, value in facts.items():
        if key not in ignored:
            st.session_state[f"form_{key}"] = value
    st.session_state["form_role_selection"] = "provider" if facts.get("role") == "gpai_provider" else facts.get("role", "provider")
    st.session_state["form_annex_iii_points"] = list(facts.get("annex_iii_points", []))
    st.session_state["analysis_ready"] = True
    st.session_state["wizard_step"] = 4
    st.session_state.pop("current_question", None)


def _begin_minimal_screening() -> None:
    description = st.session_state.get("intake_description", "").strip()
    if not description:
        st.session_state["wizard_error"] = WIZARD_COPY["result"]["errors"]["description_too_short"]
        return
    try:
        ensure_legal_database()
        facts = suggest_analysis_facts(description, DEFAULT_DATABASE)
    except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
        st.session_state["wizard_error"] = friendly_error_message(exc)
        return
    facts["description"] = description
    facts["question_answers"] = {}
    if openai_key_available() and st.session_state.get("intake_llm_consent", False):
        try:
            llm_facts = extract_with_optional_llm(description, user_opted_in=True)
            for key, value in llm_facts.items():
                if key == "annex_iii_points":
                    facts[key] = sorted(set(facts.get(key, [])) | set(value))
                elif isinstance(value, bool) and value:
                    facts[key] = True
                elif isinstance(value, list) and value:
                    facts[key] = sorted(set(facts.get(key, [])) | set(value))
        except Exception:
            st.session_state["analysis_notice"] = "Optional OpenAI extraction was unavailable; local keyword suggestions were used."
    st.session_state["intake_facts"] = facts
    st.session_state["question_count"] = 0
    st.session_state["question_answers"] = {}
    question = next_question(facts, set())
    facts["open_questions"] = [question] if question else []
    st.session_state["intake_facts"] = facts
    if question is None:
        _finalize_intake()
    else:
        st.session_state["current_question"] = question
        st.session_state["wizard_step"] = 2


def _answer_intake_question() -> None:
    question = st.session_state.get("current_question")
    if not question:
        return
    selected = st.session_state.get("intake_question_answer", [])
    answer_ids = selected if question["kind"] == "multi_select" else ([selected] if selected else [])
    if not answer_ids:
        st.session_state["wizard_error"] = "Choose an answer to continue."
        return
    facts = apply_answer(st.session_state["intake_facts"], question, answer_ids)
    if question["id"] == "area":
        facts["ruled_out_area_options"] = [option["id"] for option in question["options"] if option["id"] not in answer_ids]
    answers = st.session_state.get("question_answers", {})
    answers[question["id"]] = answer_ids
    facts["question_answers"] = answers
    st.session_state["intake_facts"] = facts
    st.session_state["question_answers"] = answers
    st.session_state["question_count"] = len(answers)
    st.session_state.pop("intake_question_answer", None)
    if len(answers) >= 2:
        facts["open_questions"] = []
        _finalize_intake()
        return
    next_item = next_question(facts, set(answers))
    if next_item is None:
        facts["open_questions"] = []
        _finalize_intake()
    else:
        facts["open_questions"] = [next_item]
        st.session_state["current_question"] = next_item


def _fact_chip_options(facts: dict[str, Any]) -> tuple[list[str], dict[str, tuple[str, Any]]]:
    choices: list[str] = []
    mapping: dict[str, tuple[str, Any]] = {}
    for role, label in (("provider", "Role: provider — built or sell the AI"), ("deployer", "Role: deployer — use an AI built by someone else")):
        choices.append(label)
        mapping[label] = ("role", role)
    point_titles = {item["point_code"]: item["summary"] for item in ANNEX_III_POINT_DATA}
    for code in point_titles:
        label = f"Annex III {code}: {point_titles.get(code, code)}"
        choices.append(label)
        mapping[label] = ("annex_iii_points", code)
    boolean_labels = {
        "direct_human_interaction": "People interact directly with the AI",
        "generates_synthetic_content": "AI generates or alters content",
        "emotion_recognition": "AI infers emotions",
        "biometric_categorisation": "AI categorises people using biometrics",
        "public_interest_text": "Content concerns a public-interest topic",
        "uses_third_party_gpai_model": "Uses a third-party GPAI model",
        "provides_gpai_model": "Provides a general-purpose AI model",
        "annex_i_product": "Part of a regulated Annex I product",
        "annex_i_non_safety_only_use": "Annex I use is only non-safety-related",
        "annex_i_failure_endangers_safety": "Product failure could endanger health or safety",
        "annex_i_conformity_assessment_only_non_safety_risks": "Conformity assessment covers only non-safety risks",
        "profiles_natural_persons": "Profiles natural persons",
        "deployer_is_public_body": "Deployer is a public authority",
        "deployer_is_employer": "Deployer is the employer using the AI at work",
        "used_at_workplace": "AI is used in a workplace",
        "deployer_provides_public_services": "Deployer provides a public service",
        "affected_person_explanation_trigger": "A decision may significantly affect a person",
        "exception_no_significant_risk": "No significant risk of harm under Article 6(3)",
        "exception_no_material_influence": "No material influence on the final decision",
        "gpai_systemic_risk": "GPAI model has systemic risk",
    }
    for key, label in boolean_labels.items():
        choices.append(label)
        mapping[label] = (key, True)
    for code in PROHIBITIONS:
        label = f"Potential Article 5 practice: {PROHIBITIONS.get(code, code)}"
        choices.append(label)
        mapping[label] = ("possible_prohibited_practices", code)
    return choices, mapping


def _selected_fact_chips(facts: dict[str, Any]) -> list[str]:
    choices, mapping = _fact_chip_options(facts)
    selected: list[str] = []
    for label in choices:
        field, value = mapping[label]
        if field == "role" and facts.get("role") == value:
            selected.append(label)
        elif field == "annex_iii_points" and value in facts.get(field, []):
            selected.append(label)
        elif field == "possible_prohibited_practices" and value in facts.get(field, []):
            selected.append(label)
        elif field not in {"role", "annex_iii_points", "possible_prohibited_practices"} and bool(facts.get(field)):
            selected.append(label)
    return selected


def _sync_assumption_chips() -> None:
    facts = st.session_state.get("intake_facts", {})
    selected = set(st.session_state.get("assumption_chips", []))
    _, mapping = _fact_chip_options(facts)
    old_role = facts.get("role")
    selected_roles = [(label, value) for label, (field, value) in mapping.items() if field == "role" and label in selected]
    if len(selected_roles) > 1:
        chosen = next(((label, value) for label, value in selected_roles if value != old_role), selected_roles[0])
        selected = {label for label in selected if not (label.startswith("Role:") and label != chosen[0])}
        st.session_state["assumption_chips"] = [label for label in st.session_state["assumption_chips"] if label in selected]
        selected_roles = [chosen]
    selected_role = selected_roles[0][1] if selected_roles else None
    facts["role"] = selected_role
    facts["provides_gpai_model"] = "Provides a general-purpose AI model" in selected
    facts["annex_iii_points"] = sorted(
        value for label, (field, value) in mapping.items() if field == "annex_iii_points" and label in selected
    )
    facts["possible_prohibited_practices"] = sorted(
        value for label, (field, value) in mapping.items() if field == "possible_prohibited_practices" and label in selected
    )
    for label, (field, value) in mapping.items():
        if field not in {"role", "annex_iii_points", "possible_prohibited_practices"}:
            facts[field] = label in selected
        if label in selected and not facts.get("fact_reasons", {}).get(label):
            facts.setdefault("fact_reasons", {})[label] = "User-confirmed assumption from the editable chips."
    st.session_state["intake_facts"] = facts
    if not facts.get("role"):
        facts["role"] = "provider"
        facts["role_defaulted"] = True
        facts.setdefault("fact_reasons", {})["role"] = "Role was unclear; defaulted to provider duties, the broader screening perspective."
    st.session_state["form_role_selection"] = facts.get("role") or "provider"
    st.session_state["form_annex_iii_points"] = list(facts.get("annex_iii_points", []))
    for key in (
        "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
        "biometric_categorisation", "public_interest_text", "uses_third_party_gpai_model",
        "provides_gpai_model", "annex_i_product", "annex_i_non_safety_only_use",
        "annex_i_failure_endangers_safety", "annex_i_conformity_assessment_only_non_safety_risks",
        "profiles_natural_persons", "deployer_is_public_body", "deployer_is_employer",
        "used_at_workplace", "deployer_provides_public_services", "affected_person_explanation_trigger",
        "exception_no_significant_risk", "exception_no_material_influence", "gpai_systemic_risk",
        "possible_prohibited_practices",
    ):
        if key in facts:
            st.session_state[f"form_{key}"] = facts[key]


def _advanced_role_index(role: object) -> int:
    return 1 if isinstance(role, str) and role.strip().casefold() == "deployer" else 0


def _render_advanced_facts() -> None:
    facts = st.session_state.get("intake_facts", {})
    with st.expander("Advanced: fill in all facts yourself"):
        with st.form("advanced_facts_form"):
            role = st.selectbox("Screen this role", ["provider", "deployer"], format_func=lambda value: value.title(), index=_advanced_role_index(facts.get("role")), key="advanced_role")
            points = st.multiselect("Annex III points", [item["point_code"] for item in ANNEX_III_POINT_DATA], default=facts.get("annex_iii_points", []), key="advanced_points")
            fields = (
                ("annex_i_product", "Part of an Annex I regulated product"),
                ("annex_i_non_safety_only_use", "Annex I use is only non-safety-related"),
                ("annex_i_failure_endangers_safety", "Product failure could endanger health or safety"),
                ("annex_i_conformity_assessment_only_non_safety_risks", "Conformity assessment covers only non-safety risks"),
                ("direct_human_interaction", "People interact directly with the AI"),
                ("generates_synthetic_content", "Generates or alters content"),
                ("emotion_recognition", "Infers emotions"),
                ("biometric_categorisation", "Categorises people using biometrics"),
                ("public_interest_text", "Publishes AI-generated text on a public-interest topic"),
                ("uses_third_party_gpai_model", "Uses a third-party GPAI model"),
                ("provides_gpai_model", "Provides the GPAI model itself"),
                ("profiles_natural_persons", "Profiles natural persons"),
                ("deployer_is_public_body", "Deployer is a public body"),
                ("deployer_is_employer", "Deployer is the employer using the system at work"),
                ("used_at_workplace", "System is used at a workplace"),
                ("deployer_provides_public_services", "Deployer provides a public service"),
                ("affected_person_explanation_trigger", "A decision may significantly affect a person"),
                ("exception_no_significant_risk", "No significant risk of harm under Article 6(3)"),
                ("exception_no_material_influence", "No material influence on the final decision"),
                ("gpai_systemic_risk", "GPAI model has systemic risk"),
            )
            boolean_values = {
                key: st.checkbox(label, value=bool(facts.get(key, False)), key=f"advanced_{key}")
                for key, label in fields
            }
            human_value = facts.get("human_final_decision")
            human_label = "Yes" if human_value is True else "No" if human_value is False else "Not sure"
            human_choice = st.selectbox("Does a person make the final decision?", ["Not sure", "Yes", "No"], index=["Not sure", "Yes", "No"].index(human_label), key="advanced_human_decision")
            exception_tasks = st.multiselect("Article 6(3) limited task types", ["narrow_procedural", "improve_human_work", "pattern_detection", "preparatory"], default=facts.get("exception_task_codes", []), key="advanced_exception_tasks")
            practices = st.multiselect("Potential Article 5 practices", list(PROHIBITIONS), default=facts.get("possible_prohibited_practices", []), format_func=lambda value: PROHIBITIONS[value], key="advanced_prohibitions")
            apply = st.form_submit_button("Apply advanced facts")
        if apply:
            facts["role"] = role
            facts["annex_iii_points"] = points
            facts.update(boolean_values)
            facts["human_final_decision"] = True if human_choice == "Yes" else False if human_choice == "No" else None
            facts["exception_task_codes"] = exception_tasks
            facts["possible_prohibited_practices"] = practices
            facts.setdefault("fact_reasons", {})["advanced"] = "User edited the full fact form."
            st.session_state["intake_facts"] = facts
            st.session_state["form_role_selection"] = role
            st.session_state["form_annex_iii_points"] = points
            for key, value in facts.items():
                if key in {"role_unclear", "human_decision_unclear", "nearby_annex_iii_points", "fact_confidence", "fact_reasons", "open_questions", "review_note", "description", "question_answers"}:
                    continue
                st.session_state[f"form_{key}"] = value
            st.session_state["pending_assumption_chips"] = _selected_fact_chips(facts)


def render_intake_wizard() -> bool:
    """Render one sentence, at most two multiple-choice questions, and assumptions."""
    st.session_state.setdefault("wizard_step", 1)
    st.session_state.setdefault("form_system_name", "AI system")
    st.session_state.setdefault("intake_description", "")
    st.session_state.setdefault("analysis_ready", False)
    if st.session_state.get("analysis_ready"):
        pending_chips = st.session_state.pop("pending_assumption_chips", None)
        if pending_chips is not None:
            # Set the widget value before Streamlit instantiates the keyed widget.
            st.session_state["assumption_chips"] = pending_chips
        facts = st.session_state.get("intake_facts", {})
        choices, _ = _fact_chip_options(facts)
        if st.session_state.get("assumption_chips") is None:
            st.session_state["assumption_chips"] = _selected_fact_chips(facts)
        reasons = facts.get("fact_reasons", {})
        if reasons:
            st.caption(" · ".join(reasons.values()))
        if not any(facts.get(key) for key in ("annex_iii_points", "possible_prohibited_practices", "direct_human_interaction", "generates_synthetic_content", "annex_i_product")):
            st.caption("No Annex III, Article 5, Article 50, or Annex I trigger matched the description. Review the editable assumptions or Advanced facts.")
        st.multiselect("Assumptions — edit a chip to rerun the screening", options=choices, key="assumption_chips", on_change=_sync_assumption_chips)
        _render_advanced_facts()
        return True
    if not st.session_state.get("intake_facts"):
        step1 = WIZARD_COPY["step1"]
        st.subheader(step1["title"])
        st.caption(step1["helper"])
        st.text_area("Describe your AI system", key="intake_description", height=110, placeholder=step1["placeholder"])
        chips = step1["chips"]
        for start in range(0, len(chips), 3):
            columns = st.columns(3)
            for column, chip in zip(columns, chips[start : start + 3], strict=False):
                with column:
                    st.button(
                        chip["label"],
                        key=f"load_example_{start}_{chip['label']}",
                        on_click=_load_example,
                        args=(chip["description"],),
                        width="stretch",
                    )
        st.button("Analyze", type="primary", on_click=_begin_minimal_screening, width="stretch")
    else:
        question = st.session_state.get("current_question")
        if question:
            step2 = WIZARD_COPY["step2"]
            step3 = WIZARD_COPY["step3"]
            prompt_id = {"human": "human_review", "public_body": "public_body"}.get(question["id"])
            prompt_copy = next((item for item in step3["questions"] if item["id"] == prompt_id), None)
            if question["id"] == "role":
                st.subheader(step2["title"])
                st.caption(step2["helper"])
                with st.expander("Who counts as provider, deployer or model provider?"):
                    for definition in step2["definitions"].values():
                        st.write(definition)
            elif question["id"] == "area":
                st.subheader(step3["title"])
                st.caption(step3["helper"])
                st.subheader(question["prompt"])
                with st.expander("Examples by area"):
                    for card in step3["area_cards"]:
                        st.markdown(f"**{card['label']}** — {card['example']}")
            elif prompt_copy:
                st.subheader(prompt_copy["question"])
                st.caption(prompt_copy["why_we_ask"])
            else:
                st.subheader(question["prompt"])
                st.caption(question["why"])
            st.caption(f"Why we ask: {question['article']}")
            role_options = {"provider": step2["options"][0], "deployer": step2["options"][1], "gpai_provider": step2["options"][3]}
            labels = {
                item["id"]: (role_options[item["id"]]["label"] if question["id"] == "role" else item["label"])
                for item in question["options"]
            }
            def format_option(value: str) -> str:
                return labels[value]
            if question["kind"] == "multi_select":
                st.multiselect("Select all that apply", options=list(labels.keys()), format_func=format_option, key="intake_question_answer")
            else:
                st.radio("Choose one", options=list(labels.keys()), format_func=format_option, index=None, key="intake_question_answer")
            st.button("Continue", type="primary", on_click=_answer_intake_question, width="stretch")
        else:
            _finalize_intake()
            return True
    if st.session_state.get("wizard_error"):
        st.error(st.session_state.pop("wizard_error"))
    if st.session_state.get("analysis_notice"):
        st.caption(st.session_state.pop("analysis_notice"))
    return False
