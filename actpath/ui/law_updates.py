"""Law updates tab: rehearse legal migrations and inspect affected audits and portfolio."""

from __future__ import annotations

import json

import relate
import streamlit as st

from actpath.law_updates import rehearse_digital_omnibus
from actpath.portfolio import list_portfolio_systems
from actpath.ui.common import friendly_error_message
from actpath.ui.portfolio import render_blast_radius_section


def render_law_updates_tab() -> None:
    """Render the Digital Omnibus migration rehearsal and downstream impact views."""
    st.header("Law updates")
    st.write("Rehearse Regulation (EU) 2026/1744 on a disposable copy of the pre-amendment legal graph.")
    st.caption("The live legal graph and saved audit files are read-only during this rehearsal.")
    if st.button("Rehearse Digital Omnibus migration", type="primary"):
        with st.spinner("Building a copy and checking the declared migration…"):
            try:
                st.session_state["law_update_report"] = rehearse_digital_omnibus()
            except (FileNotFoundError, relate.Error, ValueError, json.JSONDecodeError, KeyError, OSError) as exc:
                st.error(friendly_error_message(exc))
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
        changed_ids = sorted(set(report["actual_changed_nodes"]) | set(report["actual_added_nodes"]))
        render_blast_radius_section(report["title"], changed_ids)
    try:
        portfolio_systems = list_portfolio_systems()
    except (FileNotFoundError, relate.Error, OSError, ValueError) as exc:
        st.error(friendly_error_message(exc))
        portfolio_systems = []
    st.subheader("Company AI inventory (portfolio.rl)")
    if portfolio_systems:
        st.dataframe(portfolio_systems, hide_index=True, width="stretch")
    else:
        st.caption("No AI systems registered yet. Screen a system and select 'Add to company AI inventory (portfolio .rl)'.")
