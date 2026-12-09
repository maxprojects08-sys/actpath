"""Screen AI system tab: natural-language intake, screening result, and what-if."""

from __future__ import annotations

from datetime import date
from html import escape

import relate
import streamlit as st

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.checklist import build_compliance_checklist
from actpath.extraction import extract_with_optional_llm, openai_key_available
from actpath.intake import suggest_analysis_facts
from actpath.portfolio import list_portfolio_systems, register_system_in_portfolio
from actpath.presentation import key_application_date, verdict_for_result
from actpath.storage import save_audit
from actpath.ui.common import (
    ANNEX_III_POINTS,
    PROHIBITIONS,
    ensure_legal_database,
    friendly_error_message,
    show_evidence,
    show_graph_paths,
    show_role_grouped_evidence,
)
from actpath.what_if import compare_what_if
from scripts.build_graph import DEFAULT_DATABASE


def mark_intake_dirty() -> None:
    st.session_state["analysis_ready"] = False
    st.session_state.pop("last_result", None)


def analyze_intake() -> None:
    description = st.session_state.get("intake_description", "").strip()
    if not description:
        st.session_state["analysis_notice"] = "Describe the system before analyzing it."
        st.session_state["analysis_ready"] = False
        return
    try:
        ensure_legal_database()
        facts = suggest_analysis_facts(description, DEFAULT_DATABASE)
    except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
        st.session_state["analysis_error"] = friendly_error_message(exc)
        st.session_state["analysis_ready"] = False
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
            st.session_state["analysis_notice"] = "Optional OpenAI suggestions are loaded for your review."
        except Exception:
            st.session_state["analysis_notice"] = "Optional OpenAI extraction was unavailable; local suggestions were used. No key or API error was displayed."
    else:
        st.session_state["analysis_notice"] = "Local extraction used. No description was sent to an external service."

    current_role = st.session_state.get("form_role_selection", "Choose a role…")
    if facts.get("role"):
        current_role = facts["role"].title()
    elif current_role not in {"Provider", "Deployer"}:
        current_role = "Choose a role…"
    st.session_state["form_role_selection"] = current_role
    for key, value in facts.items():
        if key in {"review_note", "role", "role_unclear", "human_decision_unclear", "human_final_decision", "nearby_annex_iii_points"}:
            continue
        st.session_state[f"form_{key}"] = value
    if facts.get("human_final_decision") is not None:
        st.session_state["form_human_final_decision"] = "Yes" if facts["human_final_decision"] else "No"
    else:
        if st.session_state.get("form_human_final_decision") not in {"Yes", "No"}:
            st.session_state["form_human_final_decision"] = "Not sure"
    st.session_state["nearby_annex_iii_points"] = facts.get("nearby_annex_iii_points", [])
    st.session_state["pending_role_question"] = current_role not in {"Provider", "Deployer"}
    st.session_state["pending_human_question"] = (
        facts.get("human_decision_unclear", False)
        and st.session_state.get("form_human_final_decision", "Not sure") == "Not sure"
    )
    st.session_state["analysis_ready"] = not (
        st.session_state["pending_role_question"] or st.session_state["pending_human_question"]
    )
    purpose = st.session_state.get("form_purpose", "").strip()
    if not purpose:
        st.session_state["form_purpose"] = description.split(".", 1)[0].strip()


def answer_role(role: str) -> None:
    st.session_state["form_role_selection"] = role.title()
    st.session_state["pending_role_question"] = False
    st.session_state["analysis_ready"] = not st.session_state.get("pending_human_question", False)


def answer_human_decision(answer: str) -> None:
    st.session_state["form_human_final_decision"] = answer
    st.session_state["pending_human_question"] = False
    st.session_state["analysis_ready"] = not st.session_state.get("pending_role_question", False)


def resolve_role_selection() -> None:
    if st.session_state.get("form_role_selection") in {"Provider", "Deployer"}:
        st.session_state["pending_role_question"] = False
        if not st.session_state.get("pending_human_question", False):
            st.session_state["analysis_ready"] = True


def resolve_human_selection() -> None:
    if st.session_state.get("form_human_final_decision") in {"Yes", "No"}:
        st.session_state["pending_human_question"] = False
        if not st.session_state.get("pending_role_question", False):
            st.session_state["analysis_ready"] = True


def render_screening_tab() -> None:
    """Render the primary AI system intake, graph screening result, and what-if section."""
    st.header("Describe your AI system")
    st.session_state.setdefault("form_system_name", "")
    st.session_state.setdefault("form_role_selection", "Choose a role…")
    st.session_state.setdefault("form_annex_iii_points", [])
    st.session_state.setdefault("form_human_final_decision", "Not sure")
    st.session_state.setdefault("analysis_ready", False)
    st.session_state.setdefault("legal_as_of_date", date.today())
    st.session_state.setdefault("legal_as_known_on", date.today())
    st.text_input("System name", key="form_system_name", on_change=mark_intake_dirty)
    description = st.text_area(
        "Describe your AI system",
        key="intake_description",
        height=125,
        placeholder="In one or two sentences, describe what the AI does, who uses it, and who it affects.",
        on_change=mark_intake_dirty,
    )
    st.selectbox(
        "Your role",
        ["Choose a role…", "Provider", "Deployer"],
        key="form_role_selection",
        on_change=resolve_role_selection,
    )
    st.multiselect(
        "Potential Annex III points",
        options=list(ANNEX_III_POINTS),
        format_func=lambda value: ANNEX_III_POINTS[value],
        key="form_annex_iii_points",
    )
    with st.expander("Legal time travel"):
        time_col1, time_col2 = st.columns(2)
        time_col1.date_input("As of date", key="legal_as_of_date")
        time_col2.date_input("As known on", key="legal_as_known_on", max_value=date.today())
        st.caption("The first date selects which duties are in force; the second selects the published legal version used for that historical view.")
    st.button("Analyze", type="primary", width="stretch", on_click=analyze_intake)
    if st.session_state.get("analysis_notice"):
        st.caption(st.session_state.pop("analysis_notice"))
    if st.session_state.get("analysis_error"):
        st.error(st.session_state.pop("analysis_error"))

    if st.session_state.get("pending_role_question"):
        st.markdown("**Did you build it or do you use it?**")
        role_left, role_right = st.columns(2)
        role_left.button("I provide/build it", on_click=answer_role, args=("provider",), width="stretch")
        role_right.button("I use/deploy it", on_click=answer_role, args=("deployer",), width="stretch")
    if st.session_state.get("pending_human_question"):
        st.markdown("**Does a human make the final decision?**")
        human_left, human_right = st.columns(2)
        human_left.button("Yes", on_click=answer_human_decision, args=("Yes",), width="stretch")
        human_right.button("No", on_click=answer_human_decision, args=("No",), width="stretch")

    if st.session_state.get("analysis_ready"):
        role_value = st.session_state.get("form_role_selection", "Choose a role…")
        point_values = st.session_state.get("form_annex_iii_points", [])
        st.subheader("What I understood")
        understood = [f"Role: {role_value}"]
        understood.extend(f"Annex III {ANNEX_III_POINTS[point]}" for point in point_values)
        understood_fields = (
            ("form_direct_human_interaction", "People interact directly with the AI"),
            ("form_generates_synthetic_content", "The AI generates synthetic content"),
            ("form_emotion_recognition", "The AI performs emotion recognition"),
            ("form_biometric_categorisation", "The AI performs biometric categorisation"),
            ("form_public_interest_text", "Generated content informs the public on matters of public interest"),
            ("form_provides_gpai_model", "You provide a general-purpose AI model"),
            ("form_uses_third_party_gpai_model", "The system uses a third-party GPAI model"),
            ("form_uses_gpai_model", "The system uses a general-purpose AI model"),
            ("form_gpai_systemic_risk", "The model may present systemic risk"),
            ("form_deployer_is_public_body", "The deployer is a public body"),
            ("form_deployer_is_employer", "The deployer is the employer"),
            ("form_used_at_workplace", "The system is used at the workplace"),
            ("form_deployer_provides_public_services", "The deployer provides public services"),
            ("form_affected_person_explanation_trigger", "An affected person may receive a significant decision"),
            ("form_annex_i_product", "The system may be an Annex I product safety component"),
            ("form_annex_i_non_safety_only_use", "The system is used only for non-safety assistance"),
            ("form_annex_i_failure_endangers_safety", "System failure could endanger health or safety"),
            ("form_annex_i_conformity_assessment_only_non_safety_risks", "Product assessment concerns only non-safety risks"),
            ("form_exception_no_significant_risk", "The exception's no-significant-harm condition is asserted"),
            ("form_exception_no_material_influence", "The exception's no-material-influence condition is asserted"),
            ("form_profiles_natural_persons", "The system profiles natural persons"),
        )
        for key, label in understood_fields:
            if st.session_state.get(key):
                understood.append(label)
        final_decision = st.session_state.get("form_human_final_decision", "Not sure")
        if final_decision in {"Yes", "No"}:
            understood.append(f"A human {'does' if final_decision == 'Yes' else 'does not'} make the final decision")
        task_labels = {
            "narrow_procedural": "Narrow procedural task",
            "improve_human_work": "Improve completed human activity",
            "pattern_detection": "Pattern detection with human review",
            "preparatory": "Preparatory task",
        }
        understood.extend(
            f"Article 6(3) limited task: {task_labels.get(code, code)}"
            for code in st.session_state.get("form_exception_task_codes", [])
        )
        for selected in st.session_state.get("form_possible_prohibited_practices", []):
            understood.append(f"Potential Article 5 red flag: {PROHIBITIONS.get(selected, selected)}")
        st.markdown("\n".join(f"- {label}" for label in understood))
        near_points = st.session_state.get("nearby_annex_iii_points", [])
        if near_points:
            matches = ", ".join(f"{item['point_code']} ({item['vector_score']:.2f})" for item in near_points)
            st.caption(f"Three closest local Annex III matches: {matches}. A match is selected automatically only at score ≥ 0.72 or when a direct keyword matches; confirm every point.")
        st.caption("Edit any label below; the graph result updates automatically.")

        optional_fact_keys = (
            "form_direct_human_interaction", "form_generates_synthetic_content", "form_emotion_recognition",
            "form_biometric_categorisation", "form_public_interest_text", "form_provides_gpai_model",
            "form_uses_third_party_gpai_model", "form_uses_gpai_model", "form_gpai_systemic_risk",
            "form_deployer_is_public_body", "form_deployer_is_employer", "form_used_at_workplace",
            "form_deployer_provides_public_services", "form_affected_person_explanation_trigger",
            "form_annex_i_product", "form_annex_i_non_safety_only_use", "form_annex_i_failure_endangers_safety",
            "form_annex_i_conformity_assessment_only_non_safety_risks", "form_possible_prohibited_practices",
            "form_exception_no_significant_risk", "form_exception_no_material_influence",
            "form_exception_task_codes", "form_profiles_natural_persons",
        )
        has_optional_facts = any(st.session_state.get(key) for key in optional_fact_keys)
        with st.expander("Adjust all facts", expanded=has_optional_facts):
            st.text_input("Intended purpose", key="form_purpose", placeholder="One sentence about the intended use")
            if openai_key_available():
                st.checkbox(
                    "I consent to send this description to OpenAI for optional fact extraction",
                    key="intake_llm_consent",
                )
            with st.expander("Transparency", expanded=any(st.session_state.get(f"form_{key}") for key in (
                "direct_human_interaction", "generates_synthetic_content", "emotion_recognition", "biometric_categorisation", "public_interest_text"))):
                st.checkbox("People interact directly with the AI", key="form_direct_human_interaction")
                st.checkbox("System generates synthetic audio, image, video, or text", key="form_generates_synthetic_content")
                st.checkbox("System performs emotion recognition", key="form_emotion_recognition")
                st.checkbox("System performs biometric categorisation", key="form_biometric_categorisation")
                st.checkbox("AI-generated text is published on a matter of public interest", key="form_public_interest_text")
            with st.expander("GPAI", expanded=any(st.session_state.get(f"form_{key}") for key in (
                "provides_gpai_model", "uses_third_party_gpai_model", "uses_gpai_model", "gpai_systemic_risk"))):
                st.checkbox("I provide a general-purpose AI model", key="form_provides_gpai_model")
                st.checkbox("My system is built on a third-party GPAI model", key="form_uses_third_party_gpai_model")
                st.checkbox("The model may be classified as presenting systemic risk", key="form_gpai_systemic_risk")
                st.checkbox("The system uses a general-purpose model", key="form_uses_gpai_model")
            with st.expander("Deployer context", expanded=any(st.session_state.get(f"form_{key}") for key in (
                "deployer_is_public_body", "deployer_is_employer", "used_at_workplace", "deployer_provides_public_services", "affected_person_explanation_trigger"))):
                st.checkbox("As deployer, we are a public body", key="form_deployer_is_public_body")
                st.checkbox("As deployer, we are the employer using this system in the workplace", key="form_deployer_is_employer")
                st.checkbox("The system is used at the workplace", key="form_used_at_workplace")
                st.checkbox("As deployer, we provide public services", key="form_deployer_provides_public_services")
                st.checkbox("An affected person may receive a significant decision based on the AI output", key="form_affected_person_explanation_trigger")
                st.selectbox("Does a human make the final decision?", ["Not sure", "Yes", "No"], key="form_human_final_decision", on_change=resolve_human_selection)
            with st.expander("Annex I product", expanded=any(st.session_state.get(f"form_{key}") for key in (
                "annex_i_product", "annex_i_non_safety_only_use", "annex_i_failure_endangers_safety", "annex_i_conformity_assessment_only_non_safety_risks"))):
                st.checkbox("Meets both Annex I criteria: regulated safety component/product and required third-party conformity assessment", key="form_annex_i_product")
                st.checkbox("System is used only for non-safety assistance, optimisation, efficiency, automation, convenience or quality control", key="form_annex_i_non_safety_only_use")
                st.checkbox("Failure or malfunction would endanger health or safety", key="form_annex_i_failure_endangers_safety")
                st.checkbox("Third-party assessment is required solely for risks other than health or safety", key="form_annex_i_conformity_assessment_only_non_safety_risks")
            with st.expander("Article 5 red flags", expanded=bool(st.session_state.get("form_possible_prohibited_practices"))):
                st.multiselect("Possible prohibited practices — confirm only if applicable", options=list(PROHIBITIONS), format_func=lambda value: PROHIBITIONS[value], key="form_possible_prohibited_practices")
            with st.expander("Article 6(3) exception", expanded=any(st.session_state.get(f"form_{key}") for key in (
                "exception_no_significant_risk", "exception_no_material_influence", "exception_task_codes", "profiles_natural_persons"))):
                st.checkbox("No significant risk of harm", key="form_exception_no_significant_risk")
                st.checkbox("The system does not materially influence the decision", key="form_exception_no_material_influence")
                st.multiselect("At least one limited task performed by the system", options=["narrow_procedural", "improve_human_work", "pattern_detection", "preparatory"], format_func=lambda value: {
                    "narrow_procedural": "Narrow procedural task", "improve_human_work": "Improve completed human activity",
                    "pattern_detection": "Detect patterns with proper human review", "preparatory": "Preparatory task",
                }[value], key="form_exception_task_codes")
                st.checkbox("The system profiles natural persons", key="form_profiles_natural_persons")

        if st.session_state.get("pending_role_question") or st.session_state.get("pending_human_question"):
            st.info("Answer the short question above to finish the screening.")
        else:
            role = role_value.casefold()
            human_final = st.session_state.get("form_human_final_decision", "Not sure")
            task_codes = tuple(st.session_state.get("form_exception_task_codes", []))
            limited_human_review = human_final == "Yes" and "narrow_procedural" in task_codes
            profile = AuditProfile(
                system_name=st.session_state.get("form_system_name", ""),
                system_description=description,
                intended_purpose=st.session_state.get("form_purpose", "") or description.split(".", 1)[0],
                annex_iii_areas=tuple(st.session_state.get("form_annex_iii_areas", [])),
                annex_iii_points=tuple(point_values),
                annex_i_product=st.session_state.get("form_annex_i_product", False),
                annex_i_non_safety_only_use=st.session_state.get("form_annex_i_non_safety_only_use", False),
                annex_i_failure_endangers_safety=st.session_state.get("form_annex_i_failure_endangers_safety", False),
                annex_i_conformity_assessment_only_non_safety_risks=st.session_state.get("form_annex_i_conformity_assessment_only_non_safety_risks", False),
                possible_prohibited_practices=tuple(st.session_state.get("form_possible_prohibited_practices", [])),
                direct_human_interaction=st.session_state.get("form_direct_human_interaction", False),
                generates_synthetic_content=st.session_state.get("form_generates_synthetic_content", False),
                emotion_recognition=st.session_state.get("form_emotion_recognition", False),
                biometric_categorisation=st.session_state.get("form_biometric_categorisation", False),
                public_interest_text=st.session_state.get("form_public_interest_text", False),
                uses_gpai_model=st.session_state.get("form_uses_gpai_model", False),
                provides_gpai_model=st.session_state.get("form_provides_gpai_model", False),
                uses_third_party_gpai_model=st.session_state.get("form_uses_third_party_gpai_model", False),
                gpai_systemic_risk=st.session_state.get("form_gpai_systemic_risk", False),
                deployer_is_public_body=st.session_state.get("form_deployer_is_public_body", False),
                deployer_is_employer=st.session_state.get("form_deployer_is_employer", False),
                used_at_workplace=st.session_state.get("form_used_at_workplace", False),
                deployer_provides_public_services=st.session_state.get("form_deployer_provides_public_services", False),
                affected_person_explanation_trigger=st.session_state.get("form_affected_person_explanation_trigger", False),
                exception_no_significant_risk=st.session_state.get("form_exception_no_significant_risk", False) or limited_human_review,
                exception_no_material_influence=st.session_state.get("form_exception_no_material_influence", False) or limited_human_review,
                exception_task_codes=task_codes,
                profiles_natural_persons=st.session_state.get("form_profiles_natural_persons", False),
                human_final_decision=True if human_final == "Yes" else False if human_final == "No" else None,
                role=role,
                as_of_date=st.session_state["legal_as_of_date"].isoformat(),
                as_known_on=st.session_state["legal_as_known_on"].isoformat(),
            )
            try:
                ensure_legal_database()
                result = run_audit(profile)
            except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
                st.error(friendly_error_message(exc))
                return
            st.session_state["last_profile"] = profile
            st.session_state["last_result"] = result
            st.header("Screening result")
            verdict, foreground, background = verdict_for_result(result)
            headline = result.risk_categories[0] if result.risk_categories else result.screening_status
            category_claim = next((claim for claim in result.conclusions if claim["kind"] == "category" and claim["value"] == headline), None)
            if category_claim and not category_claim["certain"]:
                verdict = "UNCERTAIN — EVIDENCE NOT VERIFIED"
                foreground, background = "#374151", "#e5e7eb"
            st.markdown(
                f"<div style='padding:1rem 1.25rem;border-radius:12px;background:{background};color:{foreground};margin:.5rem 0 1rem'>"
                f"<div style='font-size:.8rem;font-weight:700;letter-spacing:.08em'>{verdict}</div>"
                f"<div style='font-size:1.2rem;font-weight:700'>{escape(headline)}</div></div>",
                unsafe_allow_html=True,
            )
            if category_claim and category_claim["certain"]:
                st.caption(f"Conclusion evidence: {category_claim['evidence_id']} · verified by QueryRun {category_claim['query_run_id']}")
            query_count = len(result.query_runs)
            query_ms = sum(float(run.get("duration_ms", 0.0)) for run in result.query_runs)
            st.caption(f"Answered by {query_count} Relate Cypher queries in {query_ms:.1f} ms (read-only, data/ai_act.rl)")
            with st.expander("Query provenance", expanded=False):
                if result.query_runs:
                    provenance_rows = []
                    for run in result.query_runs:
                        refs_meta = run.get("touched_refs", {})
                        articles = sorted({
                            meta["article"]
                            for meta in refs_meta.values()
                            if meta.get("article")
                        })
                        if not articles:
                            articles = list(run.get("touched_ids", []))
                        provenance_rows.append({
                            "name": run["name"],
                            "rows": run["row_count"],
                            "ms": round(float(run["duration_ms"]), 2),
                            "articles touched": ", ".join(articles) if articles else "—",
                        })
                    st.dataframe(provenance_rows, hide_index=True, width="stretch")
                else:
                    st.caption("No Cypher queries recorded for this screening.")
            key_date = key_application_date(result, today=st.session_state["legal_as_of_date"])
            if key_date:
                st.info(key_date)
                date_claim = next((claim for claim in result.conclusions if claim["kind"] == "key_date"), None)
                if date_claim and date_claim["certain"]:
                    st.caption(f"Key date evidence: {date_claim['evidence_id']} · verified by QueryRun {date_claim['query_run_id']}")
                else:
                    st.warning("The key application date is uncertain because its graph path could not be reproduced.")
            metric_col1, metric_col2, metric_col3 = st.columns(3)
            metric_col1.metric("Risk categories", len(result.risk_categories))
            metric_col2.metric("Graph-linked duties", len(result.obligations) + len(result.transparency_obligations))
            metric_col3.metric("Related legal sources", len(result.related_sources))
            st.download_button("Download compliance checklist", data=build_compliance_checklist(profile, result), file_name="actpath-compliance-checklist.md", mime="text/markdown", key="download_compliance_checklist")
            existing_systems = [item["name"] for item in list_portfolio_systems() if item["name"] != result.system_name]
            with st.expander("Add to company AI inventory (portfolio .rl)", expanded=False):
                inv_col1, inv_col2 = st.columns(2)
                depends_on = inv_col1.multiselect("Depends on", options=existing_systems, key="portfolio_depends_on")
                model_vendor = inv_col2.text_input(
                    "Model / vendor",
                    placeholder="e.g. Shared LLM gateway",
                    key="portfolio_model_vendor",
                )
                register_portfolio = st.button("Register in portfolio .rl")
            save_col, _ = st.columns(2)
            if save_col.button("Save audit locally as .rl"):
                try:
                    st.session_state["last_saved_path"] = str(save_audit(profile, result))
                except (relate.Error, OSError, ValueError) as exc:
                    st.error(friendly_error_message(exc))
            if register_portfolio:
                try:
                    system_id = register_system_in_portfolio(
                        profile,
                        result,
                        audit_path=st.session_state.get("last_saved_path", ""),
                        depends_on=depends_on,
                        model_name=model_vendor.strip() or None,
                    )
                    st.session_state["last_portfolio_system_id"] = system_id
                except (relate.Error, OSError, ValueError) as exc:
                    st.error(friendly_error_message(exc))
            for finding in result.findings:
                st.warning(finding)
            if result.obligations:
                show_role_grouped_evidence(result.obligations, "Obligations by role")
            if result.transparency_obligations:
                show_role_grouped_evidence(result.transparency_obligations, "Transparency duties by role")
            show_graph_paths(result.paths, "Classification and obligation paths")
            show_evidence(result.related_sources, "Related legal text found by local retrieval")
            with st.expander("Assumptions and limitations"):
                for assumption in result.assumptions:
                    st.write(f"- {assumption}")
                st.write(result.legal_notice)
                st.write("The prototype covers selected categories and duties. It is not a full legal conformity assessment.")
            if st.session_state.get("last_saved_path"):
                st.success(f"Saved locally as a separate audit database: {st.session_state['last_saved_path']}")
            if st.session_state.get("last_portfolio_system_id"):
                st.success(f"Registered in company AI inventory (portfolio.rl) as: {st.session_state['last_portfolio_system_id']}")

            st.header("What if the facts change?")
            with st.form("what_if_form"):
                alternative_use = st.text_area("Alternative use and intended-purpose facts", placeholder="For example: The system only checks whether an application file is complete; a human reads it and makes every recruitment decision.")
                change_col1, change_col2 = st.columns(2)
                with change_col1:
                    add_employment = st.checkbox("In the alternative scenario, also use this for recruitment or worker management")
                    add_interaction = st.checkbox("In the alternative scenario, people interact directly with the system")
                with change_col2:
                    add_content = st.checkbox("In the alternative scenario, it generates synthetic content")
                    add_annex_i = st.checkbox("In the alternative scenario, it is part of an Annex I regulated product")
                st.markdown("**Article 6(3) Annex III exception — alternative facts**")
                exception_col1, exception_col2 = st.columns(2)
                with exception_col1:
                    exception_no_harm = st.checkbox("No significant risk of harm (including no material influence on the decision)")
                    profile_people = st.checkbox("The system profiles natural persons")
                with exception_col2:
                    exception_tasks = st.multiselect("At least one limited task performed by the system", options=["narrow_procedural", "improve_human_work", "pattern_detection", "preparatory"], format_func=lambda value: {
                        "narrow_procedural": "Narrow procedural task", "improve_human_work": "Improve completed human activity",
                        "pattern_detection": "Detect patterns with proper human review", "preparatory": "Preparatory task",
                    }[value])
                compare = st.form_submit_button("Compare scenarios")
            if compare:
                changes = {
                    "system_description": alternative_use.strip() or profile.system_description,
                    "intended_purpose": alternative_use.strip() or profile.intended_purpose,
                    "annex_iii_points": tuple(sorted(set(profile.annex_iii_points) | ({"4(a)"} if add_employment else set()))),
                    "direct_human_interaction": profile.direct_human_interaction or add_interaction,
                    "generates_synthetic_content": profile.generates_synthetic_content or add_content,
                    "annex_i_product": profile.annex_i_product or add_annex_i,
                    "exception_no_significant_risk": exception_no_harm,
                    "exception_no_material_influence": exception_no_harm,
                    "exception_task_codes": tuple(exception_tasks),
                    "profiles_natural_persons": profile_people,
                }
                try:
                    ensure_legal_database()
                    before, after, delta = compare_what_if(profile, changes, DEFAULT_DATABASE)
                except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
                    st.error(friendly_error_message(exc))
                    return
                before_titles = {item["obligation_id"]: item["title"] for item in before.obligations + before.transparency_obligations}
                after_titles = {item["obligation_id"]: item["title"] for item in after.obligations + after.transparency_obligations}
                st.markdown("**What-if changes**")
                for obligation_id in delta["added_obligations"]:
                    st.markdown(f"<span style='color:#15803d;font-weight:700'>＋ Added</span> {escape(after_titles.get(obligation_id, 'Obligation'))}", unsafe_allow_html=True)
                for obligation_id in delta["removed_obligations"]:
                    st.markdown(f"<span style='color:#b91c1c;font-weight:700'>− Removed</span> {escape(before_titles.get(obligation_id, 'Obligation'))}", unsafe_allow_html=True)
                if not delta["added_obligations"] and not delta["removed_obligations"]:
                    st.caption("No obligation changes.")
                st.write("Added risk categories:", ", ".join(delta["added_risk_categories"]) or "None")
                st.write("Removed risk categories:", ", ".join(delta["removed_risk_categories"]) or "None")
                before_col, after_col = st.columns(2)
                with before_col:
                    show_graph_paths(before.paths, "Before — graph paths")
                with after_col:
                    show_graph_paths(after.paths, "After — graph paths")
                with st.expander("Alternative scenario details"):
                    for category in after.risk_categories:
                        st.write(f"- {category}")
                    show_evidence(after.obligations, "Alternative graph-linked duties")
                    show_evidence(after.transparency_obligations, "Alternative transparency duties")
