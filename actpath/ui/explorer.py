"""Explore the graph tab: bounded read-only Cypher console and prepared questions."""

from __future__ import annotations

import shutil

import relate
import streamlit as st

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.explorer import (
    PORTFOLIO_DEPENDENCY_QUERY,
    explain_conclusion,
    graph_schema,
    profile_read_only_query,
    run_read_only_query,
    SHORTEST_SYSTEM_OBLIGATION_QUERY,
)
from actpath.portfolio import DEFAULT_PORTFOLIO_DATABASE
from actpath.ui.common import (
    ANNEX_III_POINTS,
    ensure_legal_database,
    friendly_error_message,
    show_evidence,
    show_graph_paths,
)
from scripts.build_graph import DEFAULT_DATABASE

QUERY_EXAMPLES: dict[str, str] = {
    "Deployer duty through the AI Act to GDPR Article 35": """MATCH p=(duty:Obligation {id: 'deployer_fundamental_rights_assessment'})
  -[:GROUNDED_IN]->(basis:TextParagraph)<-[:CONTAINS]-(article:TextArticle)
  -[:CONTAINS]->(citing:TextParagraph)-[:CITES]->(gdpr:TextArticle)
WHERE basis.instrument = 'AI_ACT' AND citing.article = 'Article 27(4)'
  AND citing.instrument = 'AI_ACT' AND gdpr.instrument = 'GDPR'
RETURN p, duty.title AS deployer_duty, basis.article AS duty_provision,
       citing.article AS citing_provision, gdpr.article AS gdpr_provision
LIMIT 10""",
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
    "Shortest path from AI system to obligation": SHORTEST_SYSTEM_OBLIGATION_QUERY,
}


def load_explorer_example() -> None:
    selected = st.session_state["explorer_example"]
    st.session_state["explorer_cypher_query"] = QUERY_EXAMPLES[selected]
    st.session_state["explorer_database_target"] = (
        "Company portfolio (portfolio.rl)"
        if selected in {"Portfolio dependency chain (portfolio.rl)", "Shortest path from AI system to obligation"}
        else "Legal graph (data/ai_act.rl)"
    )


def render_explorer_tab() -> None:
    """Render the read-only Cypher Explorer and prepared screening questions."""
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
        try:
            schema = graph_schema(target_db)
            schema_nodes, schema_relationships = st.columns(2)
            with schema_nodes:
                st.subheader("Node types")
                st.dataframe(schema["nodes"], hide_index=True, width="stretch")
            with schema_relationships:
                st.subheader("Relationship types")
                st.dataframe(schema["relationships"], hide_index=True, width="stretch")
        except (FileNotFoundError, relate.Error, OSError, ValueError) as exc:
            st.error(friendly_error_message(exc))
    else:
        st.info("Portfolio database has not been created yet. Seed the demo workspace or add a system first.")

    if "explorer_cypher_query" not in st.session_state:
        st.session_state["explorer_cypher_query"] = next(iter(QUERY_EXAMPLES.values()))
    st.selectbox("Example Cypher queries", list(QUERY_EXAMPLES), key="explorer_example", on_change=load_explorer_example)
    cypher_query = st.text_area("Read-only Cypher", key="explorer_cypher_query", height=150)
    profile_available = shutil.which("relate") is not None
    if not profile_available:
        st.caption("Install the Relate CLI to enable PROFILE plans; ordinary read-only queries remain available.")
    profile_enabled = st.toggle(
        "PROFILE execution plan",
        help="Runs the same bounded read query with PROFILE using the Relate CLI in read-only mode.",
        disabled=not profile_available,
        key="explorer_profile_enabled",
    )
    if st.button("Run read-only query", type="primary"):
        try:
            st.session_state["explorer_cypher_result"] = run_read_only_query(cypher_query, target_db)
            if profile_enabled:
                st.session_state["explorer_cypher_result"]["profile"] = profile_read_only_query(cypher_query, target_db)
            st.session_state.pop("explorer_cypher_error", None)
        except Exception as exc:
            st.session_state["explorer_cypher_error"] = friendly_error_message(exc, context="explorer")
    if st.session_state.get("explorer_cypher_error"):
        st.error(st.session_state["explorer_cypher_error"])
    if "explorer_cypher_result" in st.session_state:
        cypher_result = st.session_state["explorer_cypher_result"]
        st.caption(f"Returned {len(cypher_result['rows'])} row(s). Maximum: 200. No data was written.")
        if "profile" in cypher_result:
            st.subheader("PROFILE plan")
            st.caption(f"Query type: {cypher_result['profile']['query_type']} · Timings: {cypher_result['profile']['timings']}")
            st.json(cypher_result["profile"]["plan"])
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
        try:
            ensure_legal_database()
            explored = run_audit(questions[question])
            st.session_state["explorer_result"] = explored
        except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
            st.error(friendly_error_message(exc))
    if "explorer_result" in st.session_state:
        explored = st.session_state["explorer_result"]
        st.write(explored.risk_categories)
        show_evidence(explored.obligations + explored.transparency_obligations, "Obligations returned by Relate")
        show_graph_paths(explored.paths, "Query result paths")

    st.subheader("Explain this conclusion (Annex III point to dates)")
    explain_code = st.selectbox("Annex III point", options=list(ANNEX_III_POINTS), format_func=lambda value: ANNEX_III_POINTS[value], key="explorer_explain_point")
    if st.button("Explain this conclusion"):
        try:
            ensure_legal_database()
            st.session_state["explorer_explain_result"] = explain_conclusion(explain_code, DEFAULT_DATABASE)
        except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
            st.error(friendly_error_message(exc, context="explorer"))
    if "explorer_explain_result" in st.session_state:
        explain_result = st.session_state["explorer_explain_result"]
        st.dataframe(explain_result["rows"], hide_index=True, width="stretch")
        show_graph_paths(explain_result["paths"], "Point-to-date paths")
