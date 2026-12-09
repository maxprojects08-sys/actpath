"""Ask ActPath tab: offline-first router with optional OpenAI mode and Relate memory."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import relate
import streamlit as st

from actpath.agent import ask_actpath, read_agent_session
from actpath.extraction import openai_key_available
from actpath.ui.common import ensure_legal_database, friendly_error_message
from actpath.visualization import graphviz_for_path


def _trajectory_graph(session_id: str, steps: list[dict]) -> dict:
    """Serialize AgentSession -> ToolCall -> LegalRef steps for Graphviz display."""
    nodes: dict[str, dict] = {
        session_id: {
            "id": session_id,
            "type": "LawChange",
            "title": "Ask ActPath session",
            "article": f"{len(steps)} step(s)",
        }
    }
    relationships: list[dict[str, str]] = []
    for step in steps:
        tc_id = f"step_{step['order']}_{step['tool']}"
        nodes[tc_id] = {
            "id": tc_id,
            "type": "DirectSystem" if not step["ok"] else "Obligation",
            "title": f"{step['order']}. {step['tool']}",
            "article": f"{step['ms']:.1f} ms",
        }
        relationships.append({"from": session_id, "type": f"STEP {step['order']}", "to": tc_id})
        for ref_id in step["touched_ids"][:6]:
            nodes.setdefault(ref_id, {"id": ref_id, "type": "LegalRef", "title": ref_id, "article": ""})
            relationships.append({"from": tc_id, "type": "TOUCHED", "to": ref_id})
    return {"nodes": list(nodes.values()), "relationships": relationships}


def render_agent_tab() -> None:
    """Render the Ask ActPath agent console and Relate trajectory."""
    st.header("Ask ActPath")
    st.write(
        "Ask about an AI system, search which saved audits used an article, inspect portfolio blast radius, "
        "or query the legal graph. Offline deterministic routing runs by default without an API key."
    )
    session_id = st.session_state.setdefault("agent_session_id", str(uuid4()))
    question = st.text_input(
        "Question",
        placeholder="e.g. Which saved audits used Article 26? | What is the Omnibus blast radius? | We deploy an AI hiring tool at work",
        key="agent_question_input",
    )
    use_llm = False
    if openai_key_available():
        use_llm = st.checkbox(
            "Use optional OpenAI routing (requires explicit consent)",
            key="agent_llm_consent",
        )
    if st.button("Ask", type="primary"):
        if not question.strip():
            st.warning("Enter a question before running Ask ActPath.")
        else:
            try:
                ensure_legal_database()
                response = ask_actpath(
                    question,
                    session_id=session_id,
                    use_llm=use_llm,
                    user_opted_in=use_llm,
                )
                st.session_state["agent_last_response"] = response
            except (FileNotFoundError, relate.Error, ValueError, OSError, PermissionError, RuntimeError) as exc:
                st.error(friendly_error_message(exc))

    last = st.session_state.get("agent_last_response")
    if last:
        if last["ok"]:
            st.success(f"[{last['tool']}] {last['summary']}")
        else:
            st.error(f"[{last['tool']}] {last['summary']}")
        payload = last.get("payload", {})
        if payload.get("matches"):
            st.dataframe(payload["matches"], hide_index=True, width="stretch")
        elif payload.get("impacts"):
            st.dataframe(payload["impacts"], hide_index=True, width="stretch")
        elif payload.get("rows"):
            st.dataframe(payload["rows"], hide_index=True, width="stretch")

        steps = last.get("steps") or read_agent_session(Path(last["session_db"]))
        if steps:
            st.subheader("Agent session trajectory (Relate)")
            st.caption(f"Stored in `{last['session_db']}` as `(:AgentSession)-[:STEP]->(:ToolCall)-[:TOUCHED]->(:LegalRef)`.")
            st.dataframe(
                [
                    {
                        "Order": step["order"],
                        "Tool": step["tool"],
                        "ms": step["ms"],
                        "ok": step["ok"],
                        "Summary": step["summary"],
                        "Touched legal IDs": ", ".join(step["touched_ids"][:8]),
                    }
                    for step in steps
                ],
                hide_index=True,
                width="stretch",
            )
            st.graphviz_chart(graphviz_for_path(_trajectory_graph(session_id, steps)), width="stretch")
