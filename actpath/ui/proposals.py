"""Human review queue for agent-proposed fact and portfolio changes."""

from __future__ import annotations

import streamlit as st

from actpath.proposals import DEFAULT_PROPOSALS_DATABASE, decide_proposal, list_proposals


def render_proposals_tab() -> None:
    """List pending proposals and record an explicit human decision."""
    st.header("Proposals")
    st.caption("Agent suggestions remain pending until a person approves or rejects them. This queue never writes to the legal graph.")
    try:
        proposals = list_proposals(DEFAULT_PROPOSALS_DATABASE)
    except Exception as exc:
        st.error(f"Could not read the proposal queue: {exc}")
        return
    if not proposals:
        st.info("No proposals yet. An MCP agent may submit a fact correction or a portfolio system for review.")
        return
    st.dataframe([
        {"ID": item["id"], "Kind": item["kind"], "Status": item["status"], "Created": item["created_at"]}
        for item in proposals
    ], hide_index=True, width="stretch")
    for item in proposals:
        with st.expander(f"{item['kind'].replace('_', ' ').title()} · {item['status']} · {item['id']}"):
            st.json(item["payload"])
            if item.get("decision_note"):
                st.caption(f"Decision note: {item['decision_note']}")
            if item["status"] != "pending":
                continue
            note = st.text_input("Reviewer note", key=f"proposal_note_{item['id']}")
            approve_col, reject_col = st.columns(2)
            if approve_col.button("Approve proposal", key=f"approve_{item['id']}"):
                decide_proposal(item["id"], "approved", note, DEFAULT_PROPOSALS_DATABASE)
                st.success("Approval recorded. The legal graph was not changed.")
                st.rerun()
            if reject_col.button("Reject proposal", key=f"reject_{item['id']}"):
                decide_proposal(item["id"], "rejected", note, DEFAULT_PROPOSALS_DATABASE)
                st.info("Rejection recorded; identical future proposals will be blocked.")
                st.rerun()
