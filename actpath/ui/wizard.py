"""Four-step, plain-language intake for an ActPath screening."""

from __future__ import annotations

from typing import Any

import relate
import streamlit as st

from actpath.extraction import extract_with_optional_llm, openai_key_available
from actpath.intake import suggest_analysis_facts
from actpath.ui.common import (
    ANNEX_III_POINT_DATA,
    PROHIBITIONS,
    ensure_legal_database,
    friendly_error_message,
)
from scripts.build_graph import DEFAULT_DATABASE

ROLE_CHOICES = (
    "We built it and sell it",
    "We use an AI system someone else built",
    "We built it and use it ourselves",
    "We build a general-purpose AI model others build on",
)
ROLE_BY_DESCRIPTION = {
    "We built it and sell it": "provider",
    "We use an AI system someone else built": "deployer",
    "We build a general-purpose AI model others build on": "gpai_provider",
}
ROLE_EXPLANATIONS = {
    "We built it and sell it": "Provider: the organisation that develops, or has developed, an AI system and places it on the market or puts it into service under its name.",
    "We use an AI system someone else built": "Deployer: the organisation using an AI system under its authority, except for personal, non-professional activity.",
    "We built it and use it ourselves": "ActPath screens one legal role at a time. Choose whether to review provider duties or deployer duties in this screening.",
    "We build a general-purpose AI model others build on": "GPAI model provider: the organisation that develops or has developed a general-purpose AI model and places it on the market under its name.",
}
EXAMPLES = {
    "Hiring": "We use an AI system to rank job applicants and recommend interview shortlists to HR staff.",
    "Credit scoring": "Our bank uses AI to evaluate a person's creditworthiness for a consumer loan.",
    "Customer chatbot": "We provide a customer support chatbot built on a third-party GPT model that answers questions.",
    "Exam proctoring": "A school uses AI emotion recognition to monitor students during exams.",
    "Spam filter": "Our mail service uses AI to move unwanted spam into a junk folder.",
    "Marketing deepfake": "Our service creates realistic synthetic video for a public campaign about a current issue.",
}
AREA_LABELS = {
    "biometrics": "Biometrics",
    "critical_infrastructure": "Critical infrastructure",
    "education": "Education and exams",
    "employment": "Work and recruitment",
    "essential_services": "Credit, insurance and essential services",
    "law_enforcement": "Law enforcement",
    "migration": "Migration and border control",
    "justice": "Courts and justice",
    "democratic_processes": "Elections and referendums",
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


def render_intake_wizard() -> bool:
    """Render steps 1–3; return True when a completed result should be shown."""
    st.session_state.setdefault("wizard_step", 1)
    st.session_state.setdefault("form_system_name", "")
    st.session_state.setdefault("intake_description", "")
    st.session_state.setdefault("form_annex_iii_points", [])
    st.session_state.setdefault("form_human_final_decision", "Not sure")
    st.session_state.setdefault("form_role_selection", "")
    st.session_state.setdefault("analysis_ready", False)
    if st.session_state.get("analysis_ready") and st.session_state.get("wizard_step") == 4:
        return True

    step = int(st.session_state["wizard_step"])
    st.progress(step / 4, text=f"Step {step} of 4")
    if step == 1:
        st.subheader("What does your AI do?")
        st.text_input("System name", key="form_system_name", on_change=_reset_for_description_edit)
        st.text_area(
            "Describe your AI system",
            key="intake_description",
            height=125,
            placeholder="In one or two sentences, describe what the AI does, who uses it, and who it affects.",
            on_change=_reset_for_description_edit,
        )
        st.caption("Try a starting point, then edit it to match your system.")
        example_columns = st.columns(3)
        for index, (label, description) in enumerate(EXAMPLES.items()):
            example_columns[index % 3].button(
                label,
                key=f"example_{index}",
                on_click=_load_example,
                args=(description,),
                width="stretch",
            )
        if openai_key_available():
            st.checkbox(
                "I consent to send this description to OpenAI for optional fact extraction",
                key="intake_llm_consent",
                help="Local extraction is used when you do not opt in. Your API key is never displayed or stored by the app.",
            )
        st.button("Continue", type="primary", on_click=_prepare_intake, width="stretch")
    elif step == 2:
        st.subheader("Who are you in relation to this AI?")
        detected_choice = st.session_state.get("wizard_role_choice")
        default_index = ROLE_CHOICES.index(detected_choice) if detected_choice in ROLE_CHOICES else None
        choice = st.radio(
            "Choose the role you want to screen",
            ROLE_CHOICES,
            index=default_index,
            key="wizard_role_choice",
        )
        st.caption(ROLE_EXPLANATIONS[choice] if choice else "Choose the option that best describes your role.")
        if choice == ROLE_CHOICES[2]:
            st.radio(
                "Which role should this screening assess?",
                ["Provider", "Deployer"],
                key="wizard_combined_perspective",
                help="The current screening evaluates one role at a time. Run a second screening for the other role.",
            )
        back, forward = st.columns(2)
        back.button("Back", on_click=lambda: st.session_state.update(wizard_step=1), width="stretch")
        forward.button("Continue", type="primary", on_click=_continue_from_role, width="stretch")
    elif step == 3:
        st.subheader("A few quick questions")
        _render_point_cards()
        _render_quick_questions()
        back, analyze = st.columns(2)
        back.button("Back", on_click=lambda: st.session_state.update(wizard_step=2), width="stretch")
        analyze.button("Analyze", type="primary", on_click=_start_screening, width="stretch")

    if st.session_state.get("wizard_error"):
        st.error(st.session_state.pop("wizard_error"))
    if st.session_state.get("analysis_notice"):
        st.caption(st.session_state.pop("analysis_notice"))
    return False
