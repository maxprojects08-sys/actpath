"""Saved audits tab: inspect snapshots, QueryRun provenance, re-evaluate, and search Article X."""

from __future__ import annotations

import json
from pathlib import Path

import relate
import streamlit as st

from actpath.auditor_package import build_auditor_package
from actpath.storage import (
    find_audits_using_article,
    list_saved_audits,
    read_saved_audit,
    reevaluate_saved_audit,
)
from actpath.ui.common import ensure_legal_database, friendly_error_message, show_evidence, show_graph_paths
from scripts.build_graph import DEFAULT_DATABASE


def render_saved_audits_tab() -> None:
    """Render saved audit inspection, QueryRun timeline, re-evaluation, and Article X search."""
    st.header("Saved audits")
    saved_audits = list_saved_audits()
    if not saved_audits:
        st.info("No saved audits yet. Run a screening and select “Save audit locally as .rl”.")
    else:
        selected_path = st.selectbox(
            "Saved audit file",
            options=[item["path"] for item in saved_audits],
            format_func=lambda value: next(
                f"{item['system_name']} · {item['created_at']} · {item['status']}"
                for item in saved_audits if item["path"] == value
            ),
        )
        try:
            saved = read_saved_audit(Path(selected_path))
        except (FileNotFoundError, relate.Error, ValueError, json.JSONDecodeError, KeyError, OSError) as exc:
            st.error(friendly_error_message(exc))
            saved = None
        if saved is not None:
            st.caption(f"Saved as an isolated Relate database: {selected_path}")
            st.write(f"**Original screening:** {saved['status']}")
            if st.button("Export auditor package", key=f"export_auditor_{saved['id']}"):
                try:
                    filename, package_bytes, manifest = build_auditor_package(Path(selected_path))
                except (FileNotFoundError, relate.Error, ValueError, OSError, RuntimeError) as exc:
                    st.error(friendly_error_message(exc))
                else:
                    st.session_state["auditor_package"] = {
                        "audit_id": saved["id"], "filename": filename,
                        "data": package_bytes, "manifest": manifest,
                    }
            package_state = st.session_state.get("auditor_package")
            if package_state and package_state["audit_id"] == saved["id"]:
                st.download_button(
                    "Download auditor package",
                    data=package_state["data"],
                    file_name=package_state["filename"],
                    mime="application/zip",
                    key=f"download_auditor_{saved['id']}",
                )
                st.caption(
                    f"Includes the audit .rl and manifest.json · clone method: "
                    f"{package_state['manifest']['clone_method']}"
                )
                with st.expander("Inspect auditor package manifest"):
                    st.json(package_state["manifest"])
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
            if st.button("Re-verify against current law", type="primary"):
                try:
                    ensure_legal_database()
                    comparison = reevaluate_saved_audit(Path(selected_path), DEFAULT_DATABASE)
                except (FileNotFoundError, relate.Error, ValueError, json.JSONDecodeError, KeyError, OSError) as exc:
                    st.error(friendly_error_message(exc))
                else:
                    st.subheader(f"Evidence status: {comparison['verification_status'].title()}")
                    if comparison["unsupported_conclusions"]:
                        st.warning("Some saved conclusions could not be reproduced. Treat them as uncertain.")
                        st.dataframe(comparison["unsupported_conclusions"], hide_index=True, width="stretch")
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
