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
from actpath.extraction import extract_with_optional_llm, suggest_from_description
from actpath.explorer import graph_schema, run_read_only_query
from actpath.storage import list_saved_audits, read_saved_audit, reevaluate_saved_audit, save_audit
from actpath.what_if import compare_what_if
from actpath.retrieval import suggest_annex_iii_points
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
        "description": "A public-facing support chatbot answers customer questions and drafts text responses.",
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
        "description": "A law-enforcement authority considers identifying people in real time using remote biometrics in a publicly accessible space.",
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
        "description": "A school exam proctoring system infers students' emotions from their faces to flag suspicious or disengaged behaviour.",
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
}


def load_explorer_example() -> None:
    st.session_state["explorer_cypher_query"] = QUERY_EXAMPLES[st.session_state["explorer_example"]]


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
    }
    for key, value in defaults.items():
        st.session_state[f"form_{key}"] = value
    for key, value in DEMOS[name].items():
        if key == "description":
            st.session_state["intake_description"] = value
        else:
            st.session_state[f"form_{key}"] = value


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


def verdict_for_result(result) -> tuple[str, str, str]:
    categories = " ".join(result.risk_categories).casefold()
    if "prohibited" in categories:
        return "PROHIBITED", "#b91c1c", "#fee2e2"
    if "not high-risk under article 6(3)" in categories:
        return "NOT HIGH-RISK", "#15803d", "#dcfce7"
    if "high-risk" in categories or "high risk" in categories:
        return "HIGH-RISK", "#c2410c", "#ffedd5"
    if "transparency" in categories or result.transparency_obligations:
        return "TRANSPARENCY", "#a16207", "#fef9c3"
    return "MINIMAL", "#15803d", "#dcfce7"


def key_application_date(result) -> str | None:
    candidates = []
    items = result.obligations + result.transparency_obligations + result.related_sources
    for item in items:
            value = item.get("applies_from") or item.get("effective_date") or item.get("transition_date")
        if value:
            try:
                candidates.append(date.fromisoformat(value))
            except ValueError:
                continue
    if not candidates:
        return None
    today = date.today()
    upcoming = sorted(item for item in candidates if item >= today)
    selected = upcoming[0] if upcoming else max(candidates)
    formatted = f"{selected.day} {selected.strftime('%B %Y')}"
    if selected > today:
        remaining = (selected - today).days
        return f"Key date: {formatted} · {remaining} days remaining"
    return f"Key date: {formatted} · already in force"


NODE_COLORS = {
    "AuditFact": "#dbeafe", "AnnexIIIArea": "#bfdbfe", "AnnexIIIPoint": "#93c5fd",
    "RiskCategory": "#fecaca", "ProhibitedPractice": "#fca5a5", "Exception": "#fde68a",
    "ExceptionCondition": "#fef3c7", "ExceptionTask": "#fef3c7", "Profiling": "#fdba74",
    "Obligation": "#bbf7d0", "Role": "#ddd6fe", "Article": "#e5e7eb", "ApplicationDate": "#cbd5e1",
}


def graphviz_for_path(path: dict) -> str:
    """Render a serialized evidence path as a self-contained DOT graph."""
    def quote(value: str) -> str:
        return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'

    parts = ["digraph Evidence {", "rankdir=LR;", "graph [bgcolor=\"transparent\", pad=\"0.18\", nodesep=\"0.35\", ranksep=\"0.55\"];", "node [shape=\"box\", style=\"rounded,filled\", fontname=\"Arial\", fontsize=\"10\", color=\"#64748b\"];", "edge [fontname=\"Arial\", fontsize=\"8\", color=\"#64748b\", arrowsize=\"0.7\"];"]
    for node in path.get("nodes", []):
        label = f"{node.get('title', node['id'])}\\n{node.get('article', '')}".strip()
        color = NODE_COLORS.get(node.get("type", ""), "#e2e8f0")
        parts.append(f"{quote(node['id'])} [label={quote(label)}, fillcolor={quote(color)}, tooltip={quote(node.get('source', ''))}];")
    for edge in path.get("relationships", []):
        parts.append(f"{quote(edge['from'])} -> {quote(edge['to'])} [label={quote(edge['type'])}];")
    parts.append("}")
    return "\n".join(parts)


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
    st.graphviz_chart(graphviz_for_path(combined), use_container_width=True)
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
                st.graphviz_chart(graphviz_for_path(path), use_container_width=True)
                with st.expander("Query"):
                    st.code(path.get("query", ""), language="cypher")


@st.cache_resource(show_spinner="Building the local legal graph…")
def ensure_legal_database() -> str:
    if not database_matches_source(DEFAULT_SOURCE, DEFAULT_DATABASE):
        create_database(DEFAULT_SOURCE, DEFAULT_DATABASE)
    return str(DEFAULT_DATABASE)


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
    st.caption("Legal graph source: EU AI Act consolidated text as of 27 July 2026.")
    st.markdown("[Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/oj/eng)")
    st.markdown("[Digital Omnibus on AI — Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)")

audit_tab, explore_tab, saved_tab = st.tabs(["Screen AI system", "Explore the graph", "Saved audits"])
with audit_tab:
    st.header("1 · Describe the AI system")
    demo_name = st.selectbox("Load a demo scenario", ["Choose a demo…", *DEMOS.keys()])
    if st.button("Load scenario", disabled=demo_name == "Choose a demo…"):
        load_demo(demo_name)
        st.rerun()

    description = st.text_area(
        "System description",
        key="intake_description",
        height=110,
        placeholder="Describe what the AI does, who uses it, who is affected, and where it is deployed.",
    )
    extract_col, vector_col, llm_col = st.columns(3)
    with extract_col:
        if st.button("Suggest fields locally", use_container_width=True, disabled=not description.strip()):
            suggestions = suggest_from_description(description)
            for key, value in suggestions.items():
                if key != "review_note":
                    st.session_state[f"form_{key}"] = value
            st.session_state["local_suggestion_note"] = suggestions["review_note"]
            st.rerun()
    with vector_col:
        if st.button("Suggest top 3 Annex III points", use_container_width=True, disabled=not description.strip()):
            ensure_legal_database()
            st.session_state.pop("confirmed_vector_points", None)
            st.session_state["vector_point_suggestions"] = suggest_annex_iii_points(description, DEFAULT_DATABASE, limit=3)
    with llm_col:
        llm_opt_in = st.checkbox("I consent to send this description to OpenAI for extraction suggestions", key="llm_opt_in")
        if st.button("Suggest fields with optional LLM", use_container_width=True, disabled=not description.strip() or not llm_opt_in):
            try:
                suggestions = extract_with_optional_llm(description, user_opted_in=llm_opt_in)
                for key, value in suggestions.items():
                    st.session_state[f"form_{key}"] = value
                st.session_state["llm_suggestion_note"] = "LLM suggestions loaded. Review every field before screening."
                st.rerun()
            except Exception as error:
                st.error(str(error))

    if st.session_state.get("local_suggestion_note"):
        st.caption(st.session_state.pop("local_suggestion_note"))
    if st.session_state.get("llm_suggestion_note"):
        st.caption(st.session_state.pop("llm_suggestion_note"))
    if st.session_state.get("vector_point_suggestions"):
        vector_suggestions = st.session_state["vector_point_suggestions"]
        point_by_id = {node["id"]: node for node in ANNEX_III_POINT_DATA}
        point_id_by_code = {node["point_code"]: node["id"] for node in ANNEX_III_POINT_DATA}
        suggested_ids = [point_id_by_code[item["point_code"]] for item in vector_suggestions]
        score_by_id = {point_id_by_code[item["point_code"]]: item["vector_score"] for item in vector_suggestions}
        st.caption("Local lexical-vector suggestions only. Scores are similarity ranks, not probabilities. Review each match; no point is selected automatically.")
        st.multiselect(
            "Confirm suggestions to add to your Annex III point selection",
            options=suggested_ids,
            format_func=lambda value: f"{point_by_id[value]['point_code']} — {point_by_id[value]['summary']} (score {score_by_id[value]:.3f})",
            key="confirmed_vector_points",
        )

    st.header("2 · Confirm the facts")
    with st.form("screening_form"):
        left, right = st.columns(2)
        with left:
            st.text_input("System name", key="form_system_name")
            st.text_input("Intended purpose", key="form_purpose", placeholder="One sentence about the intended use")
            st.selectbox("Your role", ["provider", "deployer"], key="form_role", format_func=lambda value: value.title())
            st.multiselect(
                "Potential Annex III points (select each concrete use)",
                options=list(ANNEX_III_POINTS),
                format_func=lambda value: ANNEX_III_POINTS[value],
                key="form_annex_iii_points",
            )
            st.checkbox("Meets both Annex I criteria: regulated safety component/product and required third-party conformity assessment", key="form_annex_i_product")
            st.checkbox("System is used only for non-safety assistance, optimisation, efficiency, automation, convenience or quality control", key="form_annex_i_non_safety_only_use")
            st.checkbox("Failure or malfunction of this system would endanger health or safety", key="form_annex_i_failure_endangers_safety")
            st.checkbox("Third-party assessment is required solely for risks other than health or safety", key="form_annex_i_conformity_assessment_only_non_safety_risks")
            st.multiselect(
                "Possible Article 5 prohibited practices — select only if potentially applicable",
                options=list(PROHIBITIONS),
                format_func=lambda value: PROHIBITIONS[value],
                key="form_possible_prohibited_practices",
            )
        with right:
            st.caption("Select every fact that may apply. These are screening prompts, not legal conclusions.")
            st.checkbox("People interact directly with the AI", key="form_direct_human_interaction")
            st.checkbox("System generates synthetic audio, image, video, or text", key="form_generates_synthetic_content")
            st.checkbox("System performs emotion recognition", key="form_emotion_recognition")
            st.checkbox("System performs biometric categorisation", key="form_biometric_categorisation")
            st.checkbox("AI-generated text is published to inform the public on matters of public interest", key="form_public_interest_text")
            st.checkbox("I provide a general-purpose AI model", key="form_provides_gpai_model")
            st.checkbox("My system is built on a third-party GPAI model", key="form_uses_third_party_gpai_model")
            st.checkbox("The model may be classified as presenting systemic risk", key="form_gpai_systemic_risk")
            st.checkbox("As deployer, we are a public body", key="form_deployer_is_public_body")
            st.checkbox("As deployer, we are the employer using this system in the workplace", key="form_deployer_is_employer")
            st.checkbox("The system is used at the workplace", key="form_used_at_workplace")
            st.checkbox("As deployer, we provide public services", key="form_deployer_provides_public_services")
            st.checkbox("An affected person may receive an adverse, legally or similarly significant decision based on the AI output", key="form_affected_person_explanation_trigger")
        save_locally = st.checkbox("Save a separate local audit file on this computer", value=False, key="save_audit_locally")
        submitted = st.form_submit_button("Run graph-connected screening", type="primary", use_container_width=True)

    if submitted:
        profile = AuditProfile(
            system_name=st.session_state.get("form_system_name", ""),
            system_description=description,
            intended_purpose=st.session_state.get("form_purpose", ""),
            annex_iii_areas=tuple(st.session_state.get("form_annex_iii_areas", [])),
            annex_iii_points=tuple(sorted(
                set(st.session_state.get("form_annex_iii_points", []))
                | {POINT_CODE_BY_ID[node_id] for node_id in st.session_state.get("confirmed_vector_points", []) if node_id in POINT_CODE_BY_ID}
            )),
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
            role=st.session_state.get("form_role", "provider"),
        )
        if not profile.system_description.strip() or not profile.intended_purpose.strip():
            st.error("Add a system description and intended purpose before running the screening.")
        else:
            ensure_legal_database()
            result = run_audit(profile)
            st.session_state["last_profile"] = profile
            st.session_state["last_result"] = result
            if save_locally:
                path = save_audit(profile, result)
                st.session_state["last_saved_path"] = str(path)

    if "last_result" in st.session_state:
        profile = st.session_state["last_profile"]
        result = st.session_state["last_result"]
        st.header("3 · Screening result")
        verdict, foreground, background = verdict_for_result(result)
        headline = result.risk_categories[0] if result.risk_categories else result.screening_status
        st.markdown(
            f"<div style='padding:1rem 1.25rem;border-radius:12px;background:{background};color:{foreground};margin:.5rem 0 1rem'>"
            f"<div style='font-size:.8rem;font-weight:700;letter-spacing:.08em'>{verdict}</div>"
            f"<div style='font-size:1.2rem;font-weight:700'>{escape(headline)}</div></div>",
            unsafe_allow_html=True,
        )
        key_date = key_application_date(result)
        if key_date:
            st.info(key_date)
        metric_col1, metric_col2, metric_col3 = st.columns(3)
        metric_col1.metric("Risk categories", len(result.risk_categories))
        metric_col2.metric("Graph-linked duties", len(result.obligations) + len(result.transparency_obligations))
        metric_col3.metric("Related legal sources", len(result.related_sources))
        st.download_button(
            "Download compliance checklist",
            data=build_compliance_checklist(profile, result),
            file_name="actpath-compliance-checklist.md",
            mime="text/markdown",
            key="download_compliance_checklist",
        )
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

        st.header("4 · What if the facts change?")
        with st.form("what_if_form"):
            alternative_use = st.text_area(
                "Alternative use and intended-purpose facts",
                placeholder="For example: The system only checks whether an application file is complete; a human reads it and makes every recruitment decision.",
            )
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
                exception_tasks = st.multiselect(
                    "At least one limited task performed by the system",
                    options=["narrow_procedural", "improve_human_work", "pattern_detection", "preparatory"],
                    format_func=lambda value: {
                        "narrow_procedural": "Narrow procedural task",
                        "improve_human_work": "Improve completed human activity",
                        "pattern_detection": "Detect patterns with proper human review",
                        "preparatory": "Preparatory task",
                    }[value],
                )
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
    st.write("Query the current legal graph directly. The database connection is read-only and the console blocks writes and procedures.")
    ensure_legal_database()
    schema = graph_schema(DEFAULT_DATABASE)
    schema_nodes, schema_relationships = st.columns(2)
    with schema_nodes:
        st.subheader("Node types")
        st.dataframe(schema["nodes"], hide_index=True, use_container_width=True)
    with schema_relationships:
        st.subheader("Relationship types")
        st.dataframe(schema["relationships"], hide_index=True, use_container_width=True)

    if "explorer_cypher_query" not in st.session_state:
        st.session_state["explorer_cypher_query"] = next(iter(QUERY_EXAMPLES.values()))
    st.selectbox("Example Cypher queries", list(QUERY_EXAMPLES), key="explorer_example", on_change=load_explorer_example)
    cypher_query = st.text_area("Read-only Cypher", key="explorer_cypher_query", height=150)
    if st.button("Run read-only query", type="primary"):
        try:
            st.session_state["explorer_cypher_result"] = run_read_only_query(cypher_query, DEFAULT_DATABASE)
            st.session_state.pop("explorer_cypher_error", None)
        except Exception as exc:
            st.session_state["explorer_cypher_error"] = str(exc)
    if st.session_state.get("explorer_cypher_error"):
        st.error(st.session_state["explorer_cypher_error"])
    if "explorer_cypher_result" in st.session_state:
        cypher_result = st.session_state["explorer_cypher_result"]
        st.caption(f"Returned {len(cypher_result['rows'])} row(s). Maximum: 200. No data was written.")
        st.dataframe(cypher_result["rows"], hide_index=True, use_container_width=True)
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
