"""Guided AI Act screening and the plain-language evidence result."""

from __future__ import annotations

from datetime import date
from html import escape
from typing import Any

import relate
import streamlit as st

from actpath.audit_types import AuditProfile, AuditResult
from actpath.checklist import build_compliance_checklist
from actpath.portfolio import list_portfolio_systems, register_system_in_portfolio
from actpath.presentation import key_application_date, official_article_url, verdict_for_result
from actpath.serialize import serialize_audit
from actpath.storage import save_audit
from actpath.intake import needs_one_more_fact
from actpath.ui.common import (
    cached_screening,
    ensure_legal_database,
    friendly_error_message,
    legal_graph_stamp,
    show_evidence,
    show_graph_paths,
)
from actpath.ui.copy_text import WIZARD_COPY
from actpath.ui.wizard import render_intake_wizard
from actpath.ui.what_if import render_what_if_panel
from actpath.visualization import graphviz_for_path
from actpath.question_engine import would_change_if
from scripts.build_graph import DEFAULT_DATABASE


def _new_screening() -> None:
    for key in list(st.session_state):
        key_text = str(key)
        if key_text.startswith(("form_", "suggested_", "wizard_point_")):
            st.session_state.pop(key, None)
    for key in (
        "intake_description", "nearby_annex_iii_points", "last_result", "last_profile",
        "last_saved_path", "last_portfolio_system_id", "portfolio_depends_on", "portfolio_model_vendor",
        "intake_facts", "question_answers", "question_count", "current_question", "assumption_chips",
    ):
        st.session_state.pop(key, None)
    st.session_state["wizard_step"] = 1
    st.session_state["analysis_ready"] = False


def _resolve_missing_fact(fact_id: str, value: str) -> None:
    facts = st.session_state.get("intake_facts", {})
    if not isinstance(facts, dict):
        facts = {}
    answered = set(facts.get("answered_questions", []))
    if fact_id == "role":
        facts["role"] = value
        facts["role_unclear"] = False
        facts.pop("role_defaulted", None)
        st.session_state["form_role_selection"] = value
        st.session_state["form_role_unclear"] = False
    elif fact_id == "human_final_decision":
        decision = value == "yes"
        facts["human_final_decision"] = decision
        facts["human_decision_unclear"] = False
        st.session_state["form_human_final_decision"] = "Yes" if decision else "No"
    answered.add(fact_id if fact_id != "human_final_decision" else "human")
    facts["answered_questions"] = sorted(answered)
    st.session_state["intake_facts"] = facts


def _render_needs_one_more_fact(missing: dict[str, str]) -> None:
    st.warning(f"**Needs one more fact — {escape(missing['label'])}**\n\n{escape(missing['question'])}")
    if missing["id"] == "role":
        left, right = st.columns(2)
        left.button(
            "We built or provide it", key="resolve_missing_role_provider",
            on_click=_resolve_missing_fact, args=("role", "provider"), width="stretch",
        )
        right.button(
            "We use someone else's AI", key="resolve_missing_role_deployer",
            on_click=_resolve_missing_fact, args=("role", "deployer"), width="stretch",
        )
    elif missing["id"] == "human_final_decision":
        left, right = st.columns(2)
        left.button(
            "Yes, a person decides", key="resolve_missing_human_yes",
            on_click=_resolve_missing_fact, args=("human_final_decision", "yes"), width="stretch",
        )
        right.button(
            "No, the AI decides", key="resolve_missing_human_no",
            on_click=_resolve_missing_fact, args=("human_final_decision", "no"), width="stretch",
        )
    elif st.button("Adjust all facts", key="resolve_other_missing_fact"):
        st.session_state.update(wizard_step=3, analysis_ready=False)


def _build_profile(description: str) -> AuditProfile:
    human_final = st.session_state.get("form_human_final_decision", "Not sure")
    task_codes = tuple(st.session_state.get("form_exception_task_codes", []))
    limited_human_review = human_final == "Yes" and "narrow_procedural" in task_codes
    return AuditProfile(
        system_name=st.session_state.get("form_system_name", "AI system"),
        system_description=description,
        intended_purpose=st.session_state.get("form_purpose", "").strip() or description.split(".", 1)[0],
        annex_iii_areas=tuple(st.session_state.get("form_annex_iii_areas", [])),
        annex_iii_points=tuple(st.session_state.get("form_annex_iii_points", [])),
        annex_i_product=st.session_state.get("form_annex_i_product", False),
        annex_i_non_safety_only_use=st.session_state.get("form_annex_i_non_safety_only_use", False),
        annex_i_failure_endangers_safety=st.session_state.get("form_annex_i_failure_endangers_safety", False),
        annex_i_conformity_assessment_only_non_safety_risks=st.session_state.get(
            "form_annex_i_conformity_assessment_only_non_safety_risks", False
        ),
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
        exception_no_significant_risk=(
            st.session_state.get("form_exception_no_significant_risk", False) or limited_human_review
        ),
        exception_no_material_influence=(
            st.session_state.get("form_exception_no_material_influence", False) or limited_human_review
        ),
        exception_task_codes=task_codes,
        profiles_natural_persons=st.session_state.get("form_profiles_natural_persons", False),
        human_final_decision=True if human_final == "Yes" else False if human_final == "No" else None,
        role=str(st.session_state.get("form_role_selection", "provider")).casefold(),
        as_of_date=_screening_day(st.session_state.get("legal_as_of_date")).isoformat(),
        as_known_on=_screening_day(st.session_state.get("legal_as_known_on")).isoformat(),
    )


def _screening_day(value: object) -> date:
    return value if isinstance(value, date) else date.today()


def _normalize_legal_dates(state: Any) -> None:
    today = date.today()
    for key in ("legal_as_of_date", "legal_as_known_on"):
        if not isinstance(state.get(key), date):
            state[key] = today
    if state["legal_as_known_on"] > today:
        state["legal_as_known_on"] = today


def _combined_graph(paths: list[dict], *, main_chain: bool) -> dict:
    display_types = {
        "AnnexIIIArea", "AnnexIIIPoint", "RiskCategory", "Obligation", "Role", "Article",
        "ApplicationDate", "ProhibitedPractice", "Exception", "ExceptionCondition", "ExceptionTask",
        "Profiling", "ModelCategory", "LegalNote", "VoluntaryCode",
    }
    nodes: dict[str, dict] = {}
    relationships: dict[tuple[str, str, str], dict] = {}
    for path in paths:
        for node in path.get("nodes", []):
            if not main_chain or node.get("type") in display_types:
                nodes[node["id"]] = node
        for relationship in path.get("relationships", []):
            relationships[(relationship["from"], relationship["type"], relationship["to"])] = relationship
    visible_relationships = [
        edge for edge in relationships.values()
        if edge["from"] in nodes and edge["to"] in nodes
    ]
    return {"nodes": list(nodes.values()), "relationships": visible_relationships}


def _why_this_result(result: AuditResult) -> str:
    categories = " ".join(result.risk_categories).casefold()
    if "prohibited" in categories:
        return "The facts you confirmed match a practice that may be prohibited under Article 5."
    if "general-purpose ai model provider" in categories:
        return "You indicated that you provide a general-purpose AI model, so Chapter V provider duties may apply."
    if "high-risk product ai" in categories:
        return "You indicated that this AI is part of a regulated product covered by Annex I."
    if "high-risk ai system" in categories:
        return "The confirmed use matches a high-impact activity listed in Annex III."
    if "article 6(3)" in categories:
        return "The confirmed facts meet the limited Article 6(3) exception conditions for the selected Annex III activity."
    if "transparency" in categories:
        return "The facts you confirmed trigger one or more transparency duties under Article 50."
    return "No higher-risk trigger was selected from the facts supplied. Other Act requirements may still apply."


def _render_duties(serialized: dict[str, Any]) -> None:
    obligations = {item["id"]: item for item in serialized["duties"]}
    st.subheader("What you need to do")
    if not obligations:
        st.info("No specific duty was returned for these facts. Review the legal scope and assumptions below.")
        return
    for deadline in serialized["duties_by_deadline"]:
        date_value = deadline.get("date")
        if date_value:
            start_date = date.fromisoformat(date_value)
            date_label = f"{deadline['heading']} · {start_date.day} {start_date.strftime('%b %Y')}"
        else:
            date_label = deadline["heading"]
        st.markdown(f"#### {date_label}")
        for duty_id in deadline["duty_ids"]:
            item = obligations[duty_id]
            title = item.get("plain_title") or "Applicable duty"
            summary = item.get("plain_summary") or "Review the cited provision."
            article = item.get("article") or "Legal basis in the evidence graph"
            source_url = item.get("source_url") or official_article_url(str(article))
            article_label = (
                f"[{escape(str(article))}]({source_url})" if source_url else escape(str(article))
            )
            st.markdown(f"**{escape(str(title))}** · {article_label}")
            st.write(summary)


def _render_digital_omnibus_impact(result: AuditResult) -> None:
    """Show date changes already returned as native Relate time-travel paths."""
    legacy_transition = next((
        item for item in result.related_sources
        if item.get("id") == "legacy_high_risk_system_transition"
    ), None)
    if not result.date_impacts and legacy_transition is None:
        return
    st.subheader("What changed with the 2026 Digital Omnibus")
    for impact in result.date_impacts:
        by_id = {
            node["id"]: node
            for node in impact.get("path", {}).get("nodes", [])
            if node.get("type") == "ApplicationDate"
        }
        original = by_id.get("date_annex_iii_original") or by_id.get("date_annex_i_original")
        current = next((node for node in by_id.values() if node.get("id") not in {
            "date_annex_iii_original", "date_annex_i_original",
        }), None)
        if not original or not current:
            continue
        old_date = date.fromisoformat(str(original["effective_date"]))
        new_date = date.fromisoformat(str(current["effective_date"]))
        left, right = st.columns(2)
        left.metric("Original deadline", f"{old_date.day} {old_date.strftime('%B %Y')}")
        right.metric("Current deadline", f"{new_date.day} {new_date.strftime('%B %Y')}")
        st.caption(impact.get("message", "The application date changed under Regulation (EU) 2026/1744."))
    if legacy_transition:
        st.markdown(f"**{legacy_transition['title']} · {legacy_transition['article']}**")
        st.write(legacy_transition["summary"])
        st.caption(
            f"{legacy_transition.get('date_label', 'Compliance deadline')}: "
            f"{legacy_transition.get('effective_date', 'date not specified')}"
        )


def _render_experts(result: AuditResult, profile: AuditProfile, key_date: str | None) -> None:
    with st.expander("For experts", expanded=False):
        query_count = len(result.query_runs)
        st.caption(f"Answered by {query_count} read-only Relate Cypher queries · data/ai_act.rl")
        if key_date:
            st.caption(key_date)
        for claim in result.conclusions:
            evidence = claim.get("evidence_id") or "not available"
            query_run = claim.get("query_run_id") or "not available"
            st.caption(f"{claim.get('kind')}: {claim.get('value')} · evidence {evidence} · QueryRun {query_run}")
        if result.query_runs:
            provenance_rows = []
            for run in result.query_runs:
                refs_meta = run.get("touched_refs", {})
                articles = sorted({meta["article"] for meta in refs_meta.values() if meta.get("article")})
                if not articles:
                    articles = list(run.get("touched_ids", []))
                provenance_rows.append({
                    "name": run["name"],
                    "rows": run["row_count"],
                    "ms": round(float(run["duration_ms"]), 2),
                    "articles touched": ", ".join(articles) if articles else "—",
                })
            with st.expander("Query provenance"):
                st.dataframe(provenance_rows, hide_index=True, width="stretch")
        if result.related_sources:
            with st.expander("Related legal text and retrieved sources"):
                show_evidence(result.related_sources, "")
        if result.paths:
            with st.expander("Full evidence paths and Cypher"):
                render_paths = st.toggle(
                    "Render individual path graphs", value=False, key="render_individual_path_graphs"
                )
                show_graph_paths(result.paths, "Path details", render_path_graphs=render_paths)
        with st.expander("Legal time and assumptions"):
            time_col1, time_col2 = st.columns(2)
            time_col1.date_input("Screening date", key="legal_as_of_date")
            time_col2.date_input("Law version known on", key="legal_as_known_on", max_value=date.today())
            for assumption in result.assumptions:
                st.write(f"- {assumption}")
            st.write(WIZARD_COPY["disclaimer"])
            st.write(result.legal_notice)
            st.write("This prototype covers selected categories and duties. It is not a full legal conformity assessment.")




def render_screening_tab() -> None:
    """Render the four-step intake and the graph-backed screening result."""
    _normalize_legal_dates(st.session_state)
    if not render_intake_wizard():
        return

    description = st.session_state.get("intake_description", "")
    intake_facts = st.session_state.get("intake_facts", {})
    if st.session_state.get("form_role_unclear"):
        intake_facts = {**intake_facts, "role_unclear": True}
    missing_fact = needs_one_more_fact(intake_facts)
    if missing_fact:
        _render_needs_one_more_fact(missing_fact)
        return
    profile = _build_profile(description)
    try:
        ensure_legal_database()
        result = cached_screening(profile, str(DEFAULT_DATABASE), legal_graph_stamp())
    except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
        st.error(friendly_error_message(exc))
        return
    st.session_state["last_profile"] = profile
    st.session_state["last_result"] = result
    serialized = serialize_audit(result, profile)

    verdict, foreground, background = verdict_for_result(result)
    headline = serialized["verdict"]["plain_label"]
    category_claim = next((claim for claim in result.conclusions if claim["kind"] == "category" and claim["value"] == headline), None)
    if category_claim and not category_claim["certain"]:
        verdict = "UNCERTAIN — EVIDENCE NOT VERIFIED"
        foreground, background = "#374151", "#e5e7eb"
        st.warning(WIZARD_COPY["result"]["errors"]["low_confidence"])
    verdict_key = (
        "prohibited" if "PROHIBITED" in verdict else
        "high_risk" if "HIGH-RISK" in verdict else
        "transparency" if "TRANSPARENCY" in verdict else
        "minimal" if "MINIMAL" in verdict else None
    )
    verdict_copy = WIZARD_COPY["result"]["verdicts"].get(verdict_key) if verdict_key else None
    key_date = key_application_date(result, today=_screening_day(st.session_state.get("legal_as_of_date")))
    articles = sorted({item.get("article", "") for item in [*result.obligations, *result.transparency_obligations] if item.get("article")})
    article_basis = ", ".join(articles[:5]) or "the graph-linked provisions shown below"
    verdict_url = next((official_article_url(article) for article in articles if official_article_url(article)), None)
    verdict_explanation = (
        f'<div style="font-size:.9rem;margin-top:.35rem">{escape(verdict_copy["explanation"])}</div>'
        if verdict_copy else ""
    )
    st.markdown(
        f"<div style='padding:1.2rem 1.4rem;border-radius:16px;background:{background};color:{foreground};margin:.5rem 0 1rem'>"
        f"<div style='font-size:.8rem;font-weight:700;letter-spacing:.08em'>{escape(verdict)}</div>"
        f"<div style='font-size:1.5rem;font-weight:700;margin:.2rem 0'>{escape(headline)}</div>"
        f"<div>{escape(verdict_copy['title']) + ' · ' if verdict_copy else ''}{escape(_why_this_result(result))}</div>"
        f"{verdict_explanation}"
        f"<div style='font-size:.85rem;margin-top:.5rem'>Legal basis: {escape(article_basis)}"
        + (f" · <a href='{escape(verdict_url, quote=True)}' target='_blank' rel='noopener noreferrer'>View the article</a>" if verdict_url else "")
        + "</div></div>",
        unsafe_allow_html=True,
    )
    query_count = len(result.query_runs)
    st.caption(f"Answered by {query_count} Relate Cypher queries (read-only, data/ai_act.rl)")

    _render_duties(serialized)
    _render_digital_omnibus_impact(result)
    change_lines = would_change_if(
        st.session_state.get("intake_facts", {}),
        st.session_state.get("intake_facts", {}).get("ruled_out_area_options", []),
    )
    if change_lines:
        st.markdown("**Would change if…** " + " ".join(change_lines))
    if key_date:
        st.info(key_date)

    st.subheader("Evidence graph")
    graph_data = serialized["evidence_graph"]["main_chain"]
    graph = {"nodes": graph_data["nodes"], "relationships": graph_data["edges"]}
    if graph["nodes"]:
        st.graphviz_chart(graphviz_for_path(graph), width="stretch", height=430)
    else:
        st.info(WIZARD_COPY["result"]["errors"]["no_match"])

    with st.expander("Show full graph"):
        full_graph = _combined_graph(result.paths, main_chain=False)
        if full_graph["nodes"]:
            st.graphviz_chart(graphviz_for_path(full_graph), width="stretch", height=580)

    render_what_if_panel(profile, result, DEFAULT_DATABASE)

    action_cols = st.columns(4)
    action_cols[0].download_button(
        "Download checklist",
        data=build_compliance_checklist(profile, result),
        file_name="actpath-compliance-checklist.md",
        mime="text/markdown",
        key="download_compliance_checklist",
        width="stretch",
    )
    if action_cols[1].button("Save audit", width="stretch"):
        try:
            st.session_state["last_saved_path"] = str(save_audit(profile, result))
        except (relate.Error, OSError, ValueError) as exc:
            st.error(friendly_error_message(exc))
    if action_cols[2].button("Add to portfolio", width="stretch"):
        st.session_state["show_portfolio_form"] = not st.session_state.get("show_portfolio_form", False)
    if action_cols[3].button("New screening", width="stretch", on_click=_new_screening):
        pass

    if st.session_state.get("show_portfolio_form"):
        existing_systems = [item["name"] for item in list_portfolio_systems() if item["name"] != result.system_name]
        depends_on = st.multiselect("Depends on", options=existing_systems, key="portfolio_depends_on")
        model_vendor = st.text_input("Model or vendor", placeholder="e.g. Shared LLM gateway", key="portfolio_model_vendor")
        if st.button("Register in portfolio"):
            try:
                st.session_state["last_portfolio_system_id"] = register_system_in_portfolio(
                    profile,
                    result,
                    audit_path=st.session_state.get("last_saved_path", ""),
                    depends_on=depends_on,
                    model_name=model_vendor.strip() or None,
                )
                st.success("Added to the company AI portfolio.")
            except (relate.Error, OSError, ValueError) as exc:
                st.error(friendly_error_message(exc))
    if st.session_state.get("last_saved_path"):
        st.success(f"Saved locally as a separate audit database: {st.session_state['last_saved_path']}")

    _render_experts(result, profile, key_date)
    for finding in result.findings:
        st.warning(finding)
    st.button("Edit answers", on_click=lambda: st.session_state.update(wizard_step=3, analysis_ready=False))
