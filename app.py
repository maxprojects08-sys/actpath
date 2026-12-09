"""ActPath: cited, graph-connected EU AI Act screening demo."""

from __future__ import annotations

import relate
import streamlit as st

from actpath.demo_workspace import seed_demo_workspace
from actpath.ui.agent import render_agent_tab
from actpath.ui.common import (
    DEMOS,
    ensure_demo_workspace,
    ensure_legal_database,
    friendly_error_message,
    load_demo,
)
from actpath.ui.explorer import render_explorer_tab
from actpath.ui.law_updates import render_law_updates_tab
from actpath.ui.portfolio import render_portfolio_tab
from actpath.ui.proposals import render_proposals_tab
from actpath.ui.saved_audits import render_saved_audits_tab
from actpath.ui.screening import render_screening_tab

st.set_page_config(page_title="ActPath | EU AI Act screening", page_icon="⚖️", layout="wide")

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

st.markdown(
    "<div class='hero'><h1>⚖️ ActPath</h1><p>Trace an AI use case to risk categories, duties, dates, and official EU sources.</p></div>",
    unsafe_allow_html=True,
)
st.info("Screening prototype for legal information, not legal advice. A result depends on the facts supplied and must be checked by a qualified reviewer.")

with st.sidebar:
    st.header("How to use ActPath")
    st.write("1. Describe the AI system.\n2. Confirm its role and facts.\n3. Follow the evidence graph and duties.")
    st.caption("Local screening works without an API key or internet connection after setup.")
    st.subheader("Jump to a demo result")
    demo_name = st.selectbox("Choose a demo scenario", ["Choose a demo…", *DEMOS.keys()], key="selected_demo")
    st.button("Load demo result", disabled=demo_name == "Choose a demo…", on_click=load_demo, args=(demo_name,))
    st.subheader("Demo workspace")
    if st.button("Load demo workspace"):
        try:
            ensure_legal_database()
            summary = seed_demo_workspace()
            st.session_state["demo_workspace_notice"] = (
                f"Demo workspace ready: {summary['total_audits']} saved audits, "
                f"{summary['total_systems']} portfolio systems."
            )
        except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
            st.error(friendly_error_message(exc))
    if st.session_state.get("demo_workspace_notice"):
        st.caption(st.session_state["demo_workspace_notice"])
    st.caption("Legal graph source: EU AI Act consolidated text as of 27 July 2026.")
    st.markdown("[Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/oj/eng)")
    st.markdown("[Digital Omnibus on AI — Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)")

try:
    ensure_demo_workspace()
except (FileNotFoundError, relate.Error, ValueError, OSError) as exc:
    st.error(friendly_error_message(exc))
screening_tab, explore_tab, agent_tab, advanced_tab = st.tabs(
    ["Screen AI system", "Explore the graph", "Ask ActPath", "Advanced"]
)
with screening_tab:
    render_screening_tab()
    st.divider()
    st.caption("ActPath · Built with Relate · EU AI Act legal-information prototype · Verify all results against the cited official text.")
with explore_tab:
    render_explorer_tab()
with agent_tab:
    render_agent_tab()
with advanced_tab:
    saved_tab, law_updates_tab, portfolio_tab, proposals_tab = st.tabs(
        ["Saved audits", "Law updates", "AI portfolio", "Proposals"]
    )
    with saved_tab:
        render_saved_audits_tab()
    with law_updates_tab:
        render_law_updates_tab()
    with portfolio_tab:
        render_portfolio_tab(st.session_state.get("law_update_report"))
    with proposals_tab:
        render_proposals_tab()
