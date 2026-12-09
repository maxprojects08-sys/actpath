"""ActPath: cited, graph-connected EU AI Act screening demo."""

from __future__ import annotations

import re
import json
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.checklist import build_compliance_checklist
from actpath.demo_workspace import seed_demo_workspace
from actpath.extraction import extract_with_optional_llm, openai_key_available
from actpath.explorer import PORTFOLIO_DEPENDENCY_QUERY, explain_conclusion, graph_schema, run_read_only_query
from actpath.intake import suggest_analysis_facts
from actpath.law_updates import rehearse_digital_omnibus
from actpath.portfolio import (
    DEFAULT_PORTFOLIO_DATABASE,
    law_change_blast_radius,
    law_change_blast_radius_graph,
    list_portfolio_systems,
    register_system_in_portfolio,
)
from actpath.storage import DEFAULT_AUDIT_DIRECTORY, find_audits_using_article, list_saved_audits, read_saved_audit, reevaluate_saved_audit, save_audit
from actpath.what_if import compare_what_if
from actpath.presentation import key_application_date, verdict_for_result
from actpath.visualization import graphviz_for_path
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE, create_database, database_matches_source

st.set_page_config(page_title="ActPath | EU AI Act screening", page_icon="⚖️", layout="wide")

ANNEX_III_POINT_DATA = [node for node in json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))["nodes"] if node["label"] == "AnnexIIIPoint"]
ANNEX_III_POINTS = {node["point_code"]: f"{node['point_code']} — {node['summary']}" for node in ANNEX_III_POINT_DATA}
POINT_CODE_BY_ID = {node["id"]: node["point_code"] for node in ANNEX_III_POINT_DATA}
PROHIBITIONS = {
    "manipulation_or_deception": "Manipulation or deception",
    "exploitation_of_vulnerability": "Exploiting vulnerabilities",
    "social_scoring": "Social scoring",
    "untargeted_facial_scraping": "Untargeted facial-image scraping",
    "emotion_workplace_or_school": "Emotion recognition at work or school",
    "sensitive_biometric_inference": "Sensitive-trait biometric inference",
    "real_time_remote_biometric": "Real-time remote biometric identification",
    "predictive_crime_risk": "Individual crime-risk prediction from profiling",
    "nonconsensual_intimate_material": "Intimate material generated/manipulated without consent (applies 2 Dec 2026)",
    "child_sexual_abuse_material_generation": "AI-generated or manipulated child sexual abuse material (applies 2 Dec 2026)",
}

DEMOS = {
    "Recruitment screening": {
        "system_name": "CandidateMatch",
        "description": "A recruitment tool ranks job applicants and recommends interview shortlists to HR staff.",
        "purpose": "Support recruitment and selection of job applicants.",
        "role": "deployer",
        "annex_iii_points": ["4(a)"],
        "deployer_is_employer": True,
        "used_at_workplace": True,
        "annex_i_product": False,
        "possible_prohibited_practices": [],
        "direct_human_interaction": False,
        "generates_synthetic_content": False,
        "emotion_recognition": False,
        "biometric_categorisation": False,
        "public_interest_text": False,
        "uses_gpai_model": False,
        "provides_gpai_model": False,
        "uses_third_party_gpai_model": False,
        "gpai_systemic_risk": False,
    },
    "Customer support chatbot": {
        "system_name": "HelpDesk AI",
        "description": "We provide a public-facing support chatbot built on a third-party GPT model; it answers customer questions and generates synthetic text responses.",
        "purpose": "Provide customer support and generate conversational text.",
        "role": "provider",
        "annex_iii_points": [],
        "annex_i_product": False,
        "possible_prohibited_practices": [],
        "direct_human_interaction": True,
        "generates_synthetic_content": True,
        "emotion_recognition": False,
        "biometric_categorisation": False,
        "public_interest_text": False,
        "uses_gpai_model": False,
        "provides_gpai_model": False,
        "uses_third_party_gpai_model": True,
        "gpai_systemic_risk": False,
    },
    "Biometric policing scenario": {
        "system_name": "Public Space Identifier",
        "description": "A law-enforcement authority uses real-time remote biometric identification and biometric categorisation to identify people in public spaces.",
        "purpose": "Support a law-enforcement identification operation.",
        "role": "deployer",
        "annex_iii_points": ["6(e)", "1(a)"],
        "annex_i_product": False,
        "possible_prohibited_practices": ["real_time_remote_biometric"],
        "direct_human_interaction": False,
        "generates_synthetic_content": False,
        "emotion_recognition": False,
        "biometric_categorisation": True,
        "public_interest_text": False,
        "uses_gpai_model": False,
        "provides_gpai_model": False,
        "uses_third_party_gpai_model": False,
        "gpai_systemic_risk": False,
    },
    "School exam emotion monitoring": {
        "system_name": "ExamSense",
        "description": "A school uses AI emotion recognition to infer students' emotions from their faces and monitor them during exams.",
        "purpose": "Monitor students during examinations.",
        "role": "provider",
        "annex_iii_points": ["3(d)"],
        "emotion_recognition": True,
        "possible_prohibited_practices": ["emotion_workplace_or_school"],
    },
    "Credit scoring": {
        "system_name": "CreditLens",
        "description": "A bank deploys an AI system to evaluate a natural person's creditworthiness for a consumer loan.",
        "purpose": "Support consumer credit decisions.",
        "role": "deployer",
        "annex_iii_points": ["5(b)"],
    },
    "Deepfake generator for public-interest content": {
        "system_name": "Synthetic Studio",
        "description": "A generative service creates realistic synthetic video and audio for publication on matters of public interest.",
        "purpose": "Create and publish synthetic public-interest media.",
        "role": "provider",
        "generates_synthetic_content": True,
        "public_interest_text": True,
    },
    "Electoral microtargeting": {
        "system_name": "VoteReach",
        "description": "A campaign system profiles voters and directly presents tailored messages designed to influence election choices.",
        "purpose": "Influence voting behaviour through direct exposure to targeted messages.",
        "role": "provider",
        "annex_iii_points": ["8(b)"],
    },
    "Spam filter": {
        "system_name": "InboxGuard",
        "description": "A mail service classifies incoming messages to move unwanted spam into a junk folder.",
        "purpose": "Filter unwanted email for an inbox service.",
        "role": "provider",
    },
    "General-purpose AI model provider": {
        "system_name": "Foundation model provider",
        "description": "We provide a general-purpose AI model for downstream system providers to integrate into their products.",
        "purpose": "Provide a general-purpose AI model.",
        "role": "provider",
        "provides_gpai_model": True,
        "uses_gpai_model": False,
        "uses_third_party_gpai_model": False,
        "gpai_systemic_risk": False,
    },
}

QUERY_EXAMPLES = {
    "Deployer obligations for hiring (Annex III 4(a))": """MATCH p=(point:AnnexIIIPoint {point_code: '4(a)'})-[:PART_OF]->(area:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory)-[:REQUIRES]->(obligation:LegalNode)-[:BINDS]->(role:Role {id: 'role_deployer'})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
RETURN p, article_path, obligation.title AS duty, article.title AS article
LIMIT 50""",
    "Annex III point 8(b) classification": """MATCH p=(point:AnnexIIIPoint {point_code: '8(b)'})-[:PART_OF]->(area:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory)
RETURN p, point.title AS point, risk.title AS risk
LIMIT 20""",
    "Digital Omnibus deadline change": """MATCH p=(old:ApplicationDate {id: 'date_annex_iii_original'})-[:SUPERSEDED_BY]->(current:ApplicationDate)<-[:APPLIES_FROM]-(risk:RiskCategory {id: 'high_risk_annex_iii'})
RETURN p, old.effective_date AS original_date, current.effective_date AS current_date, risk.title AS category
LIMIT 10""",
    "Provider requirements via Article 16": """MATCH p=(point:AnnexIIIPoint {point_code: '4(a)'})-[:PART_OF]->(:AnnexIIIArea)-[:CLASSIFIED_AS]->(:RiskCategory)-[:REQUIRES]->(duty:Obligation)-[:ENSURED_BY]->(:Obligation)-[:DEFINED_IN]->(article:Article {id: 'article_16'})
RETURN p, duty.title AS provider_requirement, article.title AS responsibility_article
LIMIT 50""",
    "Explain this conclusion": """MATCH p=(pt:AnnexIIIPoint {point_code: '4(a)'})-[*1..5]->(d:ApplicationDate)
RETURN p, pt.point_code AS point_code, d.effective_date AS effective_date, d.title AS date_title
LIMIT 25""",
    "Portfolio dependency chain (portfolio.rl)": PORTFOLIO_DEPENDENCY_QUERY,
}


def load_explorer_example() -> None:
    selected = st.session_state["explorer_example"]
    st.session_state["explorer_cypher_query"] = QUERY_EXAMPLES[selected]
    st.session_state["explorer_database_target"] = (
        "Company portfolio (portfolio.rl)"
        if selected == "Portfolio dependency chain (portfolio.rl)"
        else "Legal graph (data/ai_act.rl)"
    )


def load_demo(name: str) -> None:
    defaults = {
        "system_name": "", "purpose": "", "role": "provider", "annex_iii_areas": [],
        "annex_iii_points": [], "annex_i_product": False, "annex_i_non_safety_only_use": False,
        "annex_i_failure_endangers_safety": False, "annex_i_conformity_assessment_only_non_safety_risks": False,
        "possible_prohibited_practices": [], "direct_human_interaction": False,
        "generates_synthetic_content": False, "emotion_recognition": False,
        "biometric_categorisation": False, "public_interest_text": False,
        "uses_gpai_model": False, "provides_gpai_model": False,
        "uses_third_party_gpai_model": False, "gpai_systemic_risk": False,
        "deployer_is_public_body": False, "deployer_is_employer": False,
        "used_at_workplace": False, "deployer_provides_public_services": False,
        "affected_person_explanation_trigger": False,
        "exception_no_significant_risk": False, "exception_no_material_influence": False,
        "exception_task_codes": [], "profiles_natural_persons": False,
        "human_final_decision": None,
    }
    for key, value in defaults.items():
        st.session_state[f"form_{key}"] = value
    for key, value in DEMOS[name].items():
        if key == "description":
            st.session_state["intake_description"] = value
        else:
            st.session_state[f"form_{key}"] = value
            if key == "role":
                st.session_state["form_role_selection"] = value.title()
    st.session_state["analysis_ready"] = False
    st.session_state["pending_role_question"] = False
    st.session_state["pending_human_question"] = False
    st.session_state.pop("last_result", None)
    st.session_state.pop("last_profile", None)


def show_evidence(items: list[dict], title: str) -> None:
    if not items:
        return
    if title:
        st.subheader(title)
    for item in items:
        with st.expander(f"{item.get('title', 'Legal source')} · {item.get('article', '')}"):
            st.write(item.get("summary", ""))
            if item.get("applies_from") or item.get("effective_date"):
                date_label = item.get("date_label") or ("Applies from" if item.get("applies_from") else "Application date")
                st.caption(f"{date_label}: {item.get('applies_from') or item.get('effective_date')}")
            if item.get("superseded"):
                replacement = item.get("current_title") or item.get("current_id") or "a newer provision"
                if item.get("current_title") and item.get("current_id"):
                    st.caption(f"Status: superseded by {replacement} ({item['current_id']}).")
                else:
                    st.caption(f"Status: superseded by {replacement}.")
            if item.get("applicability_status"):
                st.caption(f"Status on {st.session_state.get('legal_as_of_date', date.today()).isoformat()}: {item['applicability_status']}")
            if item.get("transition_date"):
                st.caption(f"Pre-existing model transition deadline: {item['transition_date']}")
            if item.get("source"):
                match = re.search(r"https?://\S+", item["source"])
                if match:
                    st.markdown(f"[Open official source]({match.group(0)})")
                else:
                    st.write(item["source"])
            if item.get("retrieval_score") is not None:
                st.caption(f"Hybrid vector/full-text rank score: {item['retrieval_score']:.4f}. Use this for discovery, then read the source text.")
            if item.get("vector_score") is not None:
                st.caption(f"Vector similarity: {item['vector_score']:.3f}.")


def show_role_grouped_evidence(items: list[dict], title: str) -> None:
    if not items:
        return
    st.subheader(title)
    roles = (("role_provider", "Provider"), ("role_deployer", "Deployer"))
    for role_id, label in roles:
        role_items = [item for item in items if item.get("role_id") == role_id]
        if role_items:
            st.markdown(f"**{label}**")
            show_evidence(role_items, "")
    unassigned = [item for item in items if item.get("role_id") not in {"role_provider", "role_deployer"}]
    if unassigned:
        show_evidence(unassigned, "Applicable operator")


def show_graph_paths(paths: list[dict], title: str = "Evidence paths") -> None:
    if not paths:
        return
    st.subheader("Evidence graph")
    evidence = {"nodes": {}, "relationships": {}}
    for path in paths:
        evidence["nodes"].update({item["id"]: item for item in path.get("nodes", [])})
        evidence["relationships"].update({
            (item["from"], item["type"], item["to"]): item
            for item in path.get("relationships", [])
        })
    combined = {
        "nodes": list(evidence["nodes"].values()),
        "relationships": list(evidence["relationships"].values()),
    }
    st.graphviz_chart(graphviz_for_path(combined), width="stretch", height=560)
    st.subheader(title)
    groups: dict[str, list[dict]] = {}
    for path in paths:
        key = path.get("obligation_id") or path.get("group_title") or path.get("conclusion", "Graph conclusion")
        groups.setdefault(key, []).append(path)
    for key, group in groups.items():
        heading = group[0].get("group_title") or group[0].get("conclusion", key)
        with st.expander(heading, expanded=False):
            for path in group:
                caption = path.get("conclusion", "Graph conclusion")
                st.markdown(f"**{caption}**")
                st.graphviz_chart(graphviz_for_path(path), width="stretch")
                with st.expander("Query"):
                    st.code(path.get("query", ""), language="cypher")


@st.cache_resource(show_spinner="Building the local legal graph…")
def ensure_legal_database() -> str:
    if not database_matches_source(DEFAULT_SOURCE, DEFAULT_DATABASE):
        create_database(DEFAULT_SOURCE, DEFAULT_DATABASE)
    return str(DEFAULT_DATABASE)


@st.cache_resource(show_spinner="Preparing demo workspace…")
def ensure_demo_workspace() -> None:
    if not list_saved_audits(DEFAULT_AUDIT_DIRECTORY):
        ensure_legal_database()
        seed_demo_workspace(DEFAULT_AUDIT_DIRECTORY, DEFAULT_PORTFOLIO_DATABASE, DEFAULT_DATABASE)


def mark_intake_dirty() -> None:
    st.session_state["analysis_ready"] = False
    st.session_state.pop("last_result", None)


def analyze_intake() -> None:
    description = st.session_state.get("intake_description", "").strip()
    if not description:
        st.session_state["analysis_notice"] = "Describe the system before analyzing it."
        st.session_state["analysis_ready"] = False
        return
    ensure_legal_database()
    facts = suggest_analysis_facts(description, DEFAULT_DATABASE)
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


st.markdown(
    """
    <style>
    .block-container {max-width: 1180px; padding-top: 2rem;}
    [data-testid="stMetric"] {background: #f3f5f9; padding: 1rem; border-radius: 12px;}
    .hero {padding: 1.5rem 1.7rem; border-radius: 18px; background: linear-gradient(120deg,#102548,#295c78); color: white; margin-bottom: 1rem;}
    .hero p {color: #e3edf8; margin-bottom: 0;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown("<div class='hero'><h1>⚖️ ActPath</h1><p>Trace an AI use case to risk categories, duties, dates, and official EU sources.</p></div>", unsafe_allow_html=True)
st.info("Screening prototype for legal information, not legal advice. A result depends on the facts supplied and must be checked by a qualified reviewer.")

with st.sidebar:
    st.header("About this demo")
    st.write("A deterministic screening layer connected to a local Relate graph. It works without an API key or internet connection after setup.")
    st.subheader("Try a demo")
    demo_name = st.selectbox("Choose a demo scenario", ["Choose a demo…", *DEMOS.keys()], key="selected_demo")
    st.button("Load demo", disabled=demo_name == "Choose a demo…", on_click=load_demo, args=(demo_name,))
    st.subheader("Demo workspace")
    if st.button("Load demo workspace"):
        ensure_legal_database()
        summary = seed_demo_workspace()
        st.session_state["demo_workspace_notice"] = (
            f"Demo workspace ready: {summary['total_audits']} saved audits, "
            f"{summary['total_systems']} portfolio systems."
        )
    if st.session_state.get("demo_workspace_notice"):
        st.caption(st.session_state["demo_workspace_notice"])
    st.caption("Legal graph source: EU AI Act consolidated text as of 27 July 2026.")
    st.markdown("[Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/oj/eng)")
    st.markdown("[Digital Omnibus on AI — Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)")

ensure_demo_workspace()
audit_tab, explore_tab, saved_tab, law_updates_tab = st.tabs(["Screen AI system", "Explore the graph", "Saved audits", "Law updates"])
with audit_tab:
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
            ensure_legal_database()
            result = run_audit(profile)
            st.session_state["last_profile"] = profile
            st.session_state["last_result"] = result
            st.header("Screening result")
            verdict, foreground, background = verdict_for_result(result)
            headline = result.risk_categories[0] if result.risk_categories else result.screening_status
            st.markdown(
                f"<div style='padding:1rem 1.25rem;border-radius:12px;background:{background};color:{foreground};margin:.5rem 0 1rem'>"
                f"<div style='font-size:.8rem;font-weight:700;letter-spacing:.08em'>{verdict}</div>"
                f"<div style='font-size:1.2rem;font-weight:700'>{escape(headline)}</div></div>",
                unsafe_allow_html=True,
            )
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
                st.session_state["last_saved_path"] = str(save_audit(profile, result))
            if register_portfolio:
                system_id = register_system_in_portfolio(
                    profile,
                    result,
                    audit_path=st.session_state.get("last_saved_path", ""),
                    depends_on=depends_on,
                    model_name=model_vendor.strip() or None,
                )
                st.session_state["last_portfolio_system_id"] = system_id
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
                ensure_legal_database()
                before, after, delta = compare_what_if(profile, changes, DEFAULT_DATABASE)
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

    st.divider()
    st.caption("ActPath · Built with Relate · EU AI Act legal-information prototype · Verify all results against the cited official text.")

with explore_tab:
    st.header("Explore the graph")
    st.write("Query the current legal graph or company portfolio directly. The database connection is read-only and the console blocks writes and procedures.")
    ensure_legal_database()
    st.session_state.setdefault("explorer_database_target", "Legal graph (data/ai_act.rl)")
    target_choice = st.radio(
        "Target Relate database",
        ["Legal graph (data/ai_act.rl)", "Company portfolio (portfolio.rl)"],
        horizontal=True,
        key="explorer_database_target",
    )
    target_db = (
        DEFAULT_PORTFOLIO_DATABASE
        if target_choice == "Company portfolio (portfolio.rl)"
        else DEFAULT_DATABASE
    )
    if target_db.exists():
        schema = graph_schema(target_db)
        schema_nodes, schema_relationships = st.columns(2)
        with schema_nodes:
            st.subheader("Node types")
            st.dataframe(schema["nodes"], hide_index=True, width="stretch")
        with schema_relationships:
            st.subheader("Relationship types")
            st.dataframe(schema["relationships"], hide_index=True, width="stretch")
    else:
        st.info("Portfolio database has not been created yet. Seed the demo workspace or add a system first.")

    if "explorer_cypher_query" not in st.session_state:
        st.session_state["explorer_cypher_query"] = next(iter(QUERY_EXAMPLES.values()))
    st.selectbox("Example Cypher queries", list(QUERY_EXAMPLES), key="explorer_example", on_change=load_explorer_example)
    cypher_query = st.text_area("Read-only Cypher", key="explorer_cypher_query", height=150)
    if st.button("Run read-only query", type="primary"):
        try:
            st.session_state["explorer_cypher_result"] = run_read_only_query(cypher_query, target_db)
            st.session_state.pop("explorer_cypher_error", None)
        except Exception as exc:
            st.session_state["explorer_cypher_error"] = str(exc)
    if st.session_state.get("explorer_cypher_error"):
        st.error(st.session_state["explorer_cypher_error"])
    if "explorer_cypher_result" in st.session_state:
        cypher_result = st.session_state["explorer_cypher_result"]
        st.caption(f"Returned {len(cypher_result['rows'])} row(s). Maximum: 200. No data was written.")
        st.dataframe(cypher_result["rows"], hide_index=True, width="stretch")
        if cypher_result["truncated"]:
            st.info("The result reached the 200-row limit. Add a smaller LIMIT to inspect a narrower result.")
        show_graph_paths(cypher_result["paths"], "Graph paths returned by Cypher")

    st.subheader("Prepared screening questions")
    st.write("Run a prepared audit profile and inspect the resulting classification and obligation paths.")
    questions = {
        "What obligations apply to a deployer of a recruitment system?": AuditProfile("Recruitment system", "Ranks job applicants", "Recruitment and selection", annex_iii_points=("4(a)",), role="deployer"),
        "What transparency duties apply to a public chatbot?": AuditProfile("Public chatbot", "Answers users directly and generates text", "Public-facing conversation", direct_human_interaction=True, generates_synthetic_content=True),
        "How does a potential social-scoring practice connect to Article 5?": AuditProfile("Scoring service", "Scores people based on behaviour over time", "Social scoring", possible_prohibited_practices=("social_scoring",)),
    }
    question = st.selectbox("Prepared question", list(questions), key="prepared_graph_question")
    if st.button("Run prepared screening"):
        ensure_legal_database()
        explored = run_audit(questions[question])
        st.session_state["explorer_result"] = explored
    if "explorer_result" in st.session_state:
        explored = st.session_state["explorer_result"]
        st.write(explored.risk_categories)
        show_evidence(explored.obligations + explored.transparency_obligations, "Obligations returned by Relate")
        show_graph_paths(explored.paths, "Query result paths")

    st.subheader("Explain this conclusion (Annex III point to dates)")
    explain_code = st.selectbox("Annex III point", options=list(ANNEX_III_POINTS), format_func=lambda value: ANNEX_III_POINTS[value], key="explorer_explain_point")
    if st.button("Explain this conclusion"):
        ensure_legal_database()
        st.session_state["explorer_explain_result"] = explain_conclusion(explain_code, DEFAULT_DATABASE)
    if "explorer_explain_result" in st.session_state:
        explain_result = st.session_state["explorer_explain_result"]
        st.dataframe(explain_result["rows"], hide_index=True, width="stretch")
        show_graph_paths(explain_result["paths"], "Point-to-date paths")

with saved_tab:
    st.header("Saved audits")
    saved_audits = list_saved_audits()
    if not saved_audits:
        st.info("No saved audits yet. Run a screening and select “Save a separate local audit file on this computer”.")
    else:
        selected_path = st.selectbox(
            "Saved audit file",
            options=[item["path"] for item in saved_audits],
            format_func=lambda value: next(
                f"{item['system_name']} · {item['created_at']} · {item['status']}"
                for item in saved_audits if item["path"] == value
            ),
        )
        saved = read_saved_audit(Path(selected_path))
        st.caption(f"Saved as an isolated Relate database: {selected_path}")
        st.write(f"**Original screening:** {saved['status']}")
        with st.expander("Saved facts and conclusions"):
            st.json(saved["profile"].__dict__)
            st.write(saved["snapshot"].get("risk_categories", []))
            st.write(saved["snapshot"].get("obligations", []))
            st.write(f"Legal references saved: {len(saved['snapshot'].get('references', []))}")
        st.subheader("Query provenance")
        query_runs = saved.get("query_runs", [])
        if query_runs:
            st.dataframe(
                [
                    {
                        "Order": run["order"],
                        "Query": run["name"],
                        "Started at": run["started_at"],
                        "Duration (ms)": run["duration_ms"],
                        "Rows": run["row_count"],
                        "Touched legal IDs": ", ".join(run["touched_ids"]),
                        "Error": run["error"] or "",
                    }
                    for run in query_runs
                ],
                hide_index=True,
                width="stretch",
            )
            with st.expander("Inspect QueryRun Cypher and parameters"):
                for run in query_runs:
                    st.markdown(f"**{run['order']}. {run['name']}** (`{run['id']}`)")
                    st.code(run["cypher"], language="cypher")
                    st.caption(f"Params: {run['params_json']}")
        else:
            st.caption("No QueryRun provenance recorded in this saved audit.")
        if st.button("Open and re-evaluate against the current graph", type="primary"):
            ensure_legal_database()
            comparison = reevaluate_saved_audit(Path(selected_path), DEFAULT_DATABASE)
            st.subheader("What changed")
            st.write("Added conclusions:", ", ".join(comparison["added_conclusions"]) or "None")
            st.write("Removed conclusions:", ", ".join(comparison["removed_conclusions"]) or "None")
            st.write("Added obligations:", ", ".join(comparison["added_obligations"]) or "None")
            st.write("Removed obligations:", ", ".join(comparison["removed_obligations"]) or "None")
            st.write("Added legal references:", ", ".join(comparison["added_legal_references"]) or "None")
            st.write("Removed legal references:", ", ".join(comparison["removed_legal_references"]) or "None")
            if comparison["changed_legal_references"]:
                st.write("Updated legal citations:", comparison["changed_legal_references"])
            current_result = comparison["result"]
            show_evidence(current_result.obligations + current_result.transparency_obligations, "Current graph obligations")
            show_graph_paths(current_result.paths, "Current graph paths")

    st.subheader("Which saved audits used Article X?")
    article_search = st.text_input(
        "Article",
        placeholder="e.g. Article 26, Article 4, Article 50(1)",
        key="saved_audit_article_search",
    )
    if article_search.strip():
        article_matches = find_audits_using_article(article_search)
        if article_matches:
            st.dataframe(
                [
                    {
                        "System": item["system_name"],
                        "Created at": item["created_at"],
                        "Status": item["status"],
                        "Queries": ", ".join(item["queries"]),
                        "Touched refs": ", ".join(item["matched_refs"]),
                        "File": item["path"],
                    }
                    for item in article_matches
                ],
                hide_index=True,
                width="stretch",
            )
        else:
            st.info(f"No saved audits touched {article_search.strip()}.")

with law_updates_tab:
    st.header("Law updates")
    st.write("Rehearse Regulation (EU) 2026/1744 on a disposable copy of the pre-amendment legal graph.")
    st.caption("The live legal graph and saved audit files are read-only during this rehearsal.")
    if st.button("Rehearse Digital Omnibus migration", type="primary"):
        with st.spinner("Building a copy and checking the declared migration…"):
            st.session_state["law_update_report"] = rehearse_digital_omnibus()
    report = st.session_state.get("law_update_report")
    if report:
        st.markdown(f"**{report['title']}** — {report['source']}")
        st.write("Migration result:", "Passed — no undeclared losses" if report["passed"] else "Review required")
        st.json({
            "before fingerprint": report["before_fingerprint"],
            "after fingerprint": report["after_fingerprint"],
            "changed node IDs": report["actual_changed_nodes"],
            "added node IDs": report["actual_added_nodes"],
            "added relationships": report["actual_added_relationships"],
            "unexpected losses": report["unexpected_losses"],
            "declared-change mismatches": report["mismatches"],
        })
        st.subheader("Saved audits affected")
        if report["affected_audits"]:
            st.dataframe(report["affected_audits"], hide_index=True, width="stretch")
        else:
            st.info("No saved audits refer to the changed application-date nodes.")
        st.subheader("Company AI inventory blast radius")
        changed_ids = sorted(set(report["actual_changed_nodes"]) | set(report["actual_added_nodes"]))
        blast_radius = law_change_blast_radius(changed_ids)
        if blast_radius:
            st.dataframe(blast_radius, hide_index=True, width="stretch")
            blast_graph = law_change_blast_radius_graph(report["title"], changed_ids)
            if blast_graph["nodes"]:
                st.graphviz_chart(graphviz_for_path(blast_graph), width="stretch")
        else:
            st.info("No registered systems in the company AI inventory (portfolio.rl) are affected by this migration.")
    portfolio_systems = list_portfolio_systems()
    st.subheader("Company AI inventory (portfolio.rl)")
    if portfolio_systems:
        st.dataframe(portfolio_systems, hide_index=True, width="stretch")
    else:
        st.caption("No AI systems registered yet. Screen a system and select 'Add to company AI inventory (portfolio .rl)'.")
