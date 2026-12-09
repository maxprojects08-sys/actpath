"""Portfolio UI module: company AI inventory table and law-change blast-radius graph."""

from __future__ import annotations

from typing import Any

import relate
import streamlit as st

from actpath.portfolio import (
    law_change_blast_radius,
    law_change_blast_radius_graph,
    list_portfolio_systems,
)
from actpath.ui.common import friendly_error_message
from actpath.visualization import graphviz_for_path


def render_blast_radius_section(law_title: str, changed_ids: list[str]) -> None:
    """Render the impacted systems table and Graphviz chain diagram for changed legal IDs."""
    st.subheader("Company AI inventory blast radius")
    try:
        blast_radius = law_change_blast_radius(changed_ids)
    except (FileNotFoundError, relate.Error, OSError, ValueError) as exc:
        st.error(friendly_error_message(exc))
        return
    if blast_radius:
        st.dataframe(blast_radius, hide_index=True, width="stretch")
        try:
            blast_graph = law_change_blast_radius_graph(law_title, changed_ids)
        except (FileNotFoundError, relate.Error, OSError, ValueError) as exc:
            st.error(friendly_error_message(exc))
            return
        if blast_graph["nodes"]:
            st.graphviz_chart(graphviz_for_path(blast_graph), width="stretch")
    else:
        st.info("No registered systems in the company AI inventory (portfolio.rl) are affected by this migration.")


def render_portfolio_tab(report: dict[str, Any] | None = None) -> None:
    """Render the company AI inventory table and optional blast radius."""
    st.header("Company AI inventory")
    st.caption("Registered systems stored in `data/audits/portfolio.rl` with `APPLIES_RULE`, `USES_MODEL`, and `DEPENDS_ON` relationships.")
    try:
        portfolio_systems = list_portfolio_systems()
    except (FileNotFoundError, relate.Error, OSError, ValueError) as exc:
        st.error(friendly_error_message(exc))
        return
    if portfolio_systems:
        st.dataframe(portfolio_systems, hide_index=True, width="stretch")
    else:
        st.caption("No AI systems registered yet. Screen a system and select 'Add to company AI inventory (portfolio .rl)' or load the demo workspace.")
    if report:
        changed_ids = sorted(set(report["actual_changed_nodes"]) | set(report["actual_added_nodes"]))
        render_blast_radius_section(report["title"], changed_ids)
