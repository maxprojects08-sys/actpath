"""Shared constants, cached database setup, and evidence renderers for the UI."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
from typing import Any

import relate
import streamlit as st

from actpath.demo_workspace import seed_demo_workspace
from actpath.audit import run_audit
from actpath.audit_types import AuditProfile, AuditResult
from actpath.portfolio import DEFAULT_PORTFOLIO_DATABASE
from actpath.storage import DEFAULT_AUDIT_DIRECTORY, list_saved_audits
from actpath.visualization import graphviz_for_path
from actpath.ui.copy_text import WIZARD_COPY
from scripts.build_graph import (
    DEFAULT_DATABASE,
    DEFAULT_SOURCE,
    rebuild_canonical,
)

ANNEX_III_POINT_DATA: list[dict[str, Any]] = [
    node
    for node in json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))["nodes"]
    if node["label"] == "AnnexIIIPoint"
]
ANNEX_III_POINTS: dict[str, str] = {
    node["point_code"]: f"{node['point_code']} — {node['summary']}"
    for node in ANNEX_III_POINT_DATA
}
POINT_CODE_BY_ID: dict[str, str] = {
    node["id"]: node["point_code"] for node in ANNEX_III_POINT_DATA
}
PROHIBITIONS: dict[str, str] = {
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

DEMOS: dict[str, dict[str, Any]] = {
    "Ambiguous hiring role": {
        "system_name": "CandidateMatch",
        "description": "An AI screens and ranks job applicants, but we have not confirmed whether our organisation provides the AI or uses a vendor's system.",
        "purpose": "Screen applicants and rank candidates for interview.",
        "annex_iii_points": ["4(a)"],
        "role_unclear": True,
        "profiles_natural_persons": True,
    },
    "Recruitment screening": {
        "system_name": "CandidateMatch",
        "description": "A recruitment tool ranks job applicants and recommends interview shortlists to HR staff.",
        "purpose": "Support recruitment and selection of job applicants.",
        "role": "deployer",
        "annex_iii_points": ["4(a)"],
        "deployer_is_employer": True,
        "used_at_workplace": True,
        # Applicant ranking evaluates candidates' personal data and is treated
        # as profiling; Article 6(3) cannot exempt this hiring use.
        "profiles_natural_persons": True,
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
    "CV formatting tool": {
        "system_name": "CV Formatter",
        "description": "A tool reformats and anonymises CVs without scoring or ranking; a person reads every CV and makes all recruitment decisions.",
        "purpose": "Reformat and anonymise CV documents as a narrow preparatory task.",
        "role": "provider",
        "annex_iii_points": ["4(a)"],
        "exception_no_significant_risk": True,
        "exception_no_material_influence": True,
        "exception_task_codes": ["narrow_procedural"],
        "human_final_decision": True,
        "profiles_natural_persons": False,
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


def load_demo(name: str) -> None:
    """Populate session state with one of the prepared demo scenarios."""
    defaults: dict[str, Any] = {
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
        "role_unclear": False,
    }
    for key, value in defaults.items():
        st.session_state[f"form_{key}"] = value
    for key, value in DEMOS[name].items():
        if key == "description":
            st.session_state["intake_description"] = value
        else:
            st.session_state[f"form_{key}"] = value
            if key == "role":
                st.session_state["form_role_selection"] = value
    st.session_state["analysis_ready"] = True
    st.session_state["wizard_step"] = 4
    st.session_state["pending_role_question"] = False
    st.session_state["pending_human_question"] = False
    st.session_state.pop("intake_facts", None)
    st.session_state.pop("question_answers", None)
    st.session_state.pop("current_question", None)
    st.session_state.pop("assumption_chips", None)
    st.session_state.pop("last_result", None)
    st.session_state.pop("last_profile", None)


def show_evidence(items: list[dict[str, Any]], title: str) -> None:
    """Render cited legal items in expandable panels."""
    if not items:
        return
    if title:
        st.subheader(title)
    for item in items:
        with st.expander(f"{item.get('title', 'Legal source')} · {item.get('article', '')}"):
            if "evidence_certain" in item:
                if item["evidence_certain"]:
                    st.caption(f"Verified evidence: {item.get('evidence_id')} · article evidence: {item.get('article_evidence_id') or 'not verified'}")
                else:
                    st.warning("Uncertain: the cited legal path could not be reproduced from the current graph.")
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


def show_role_grouped_evidence(items: list[dict[str, Any]], title: str) -> None:
    """Group obligation items by Provider, Deployer, or other operator role."""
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


def show_graph_paths(
    paths: list[dict[str, Any]], title: str = "Evidence paths", *, render_path_graphs: bool = True
) -> None:
    """Render combined and per-conclusion Graphviz evidence graphs."""
    if not paths:
        return
    st.subheader("Evidence graph")
    evidence: dict[str, dict[Any, Any]] = {"nodes": {}, "relationships": {}}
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
    groups: dict[str, list[dict[str, Any]]] = {}
    for path in paths:
        key = path.get("obligation_id") or path.get("group_title") or path.get("conclusion", "Graph conclusion")
        groups.setdefault(key, []).append(path)
    for key, group in groups.items():
        heading = group[0].get("group_title") or group[0].get("conclusion", key)
        with st.expander(heading, expanded=False):
            for path in group:
                caption = path.get("conclusion", "Graph conclusion")
                st.markdown(f"**{caption}**")
                status = "Verified" if path.get("verified") else "UNCERTAIN — could not be reproduced"
                st.caption(f"{status} · evidence {path.get('evidence_id') or 'unavailable'} · QueryRun {path.get('query_run_id') or 'unavailable'}")
                if render_path_graphs:
                    st.graphviz_chart(graphviz_for_path(path), width="stretch")
                with st.expander("Query"):
                    st.code(path.get("query", ""), language="cypher")


def friendly_error_message(exc: Exception, context: str = "") -> str:
    """Turn database, missing-file, and Cypher exceptions into clear recovery advice."""
    message = str(exc).strip()
    lower = message.casefold()
    if isinstance(exc, FileNotFoundError) or "database not found" in lower:
        return (
            WIZARD_COPY["result"]["errors"]["graph_unreachable"] + " "
            + "Run `python scripts/build_graph.py` "
            "or click **Load demo workspace** in the sidebar, then try again."
        )
    if isinstance(exc, relate.Error):
        if "syntax" in lower or "parse" in lower or "unexpected" in lower or (context == "explorer" and "not a relate" not in lower):
            return (
                f"Invalid Cypher query: {message}. Check node labels, property names, "
                "and read-only syntax (`MATCH ... RETURN ... LIMIT ...`) and run again."
            )
        return (
            f"Could not read the Relate `.rl` database (it may be corrupted: {message}). "
            "Rebuild `data/ai_act.rl` with `python scripts/build_graph.py` or remove the damaged `.rl` file under `data/audits/`."
        )
    if isinstance(exc, (ValueError, json.JSONDecodeError, KeyError)):
        return f"Action could not be completed: {message}. Verify the selected inputs or rebuild the database."
    return f"{WIZARD_COPY['result']['errors']['generic']} ({message})"


@st.cache_resource(show_spinner="Building the local legal graph…")
def ensure_legal_database() -> str:
    """Build or validate the canonical Relate graph once per server lifecycle."""
    rebuild_canonical(DEFAULT_SOURCE, DEFAULT_DATABASE)
    return str(DEFAULT_DATABASE)


def legal_graph_stamp() -> str:
    parts = []
    for path in (DEFAULT_SOURCE, DEFAULT_DATABASE):
        try:
            info = path.stat()
        except OSError:
            parts.append(f"{path.name}:missing")
        else:
            parts.append(f"{path.name}:{info.st_mtime_ns}:{info.st_size}")
    return "|".join(parts)


@st.cache_data(show_spinner=False, max_entries=32, ttl=600)
def cached_screening(profile: AuditProfile, database_path: str, graph_stamp: str) -> AuditResult:
    """Memoize pure screening results for unchanged facts and legal graph."""
    del graph_stamp
    return run_audit(profile, Path(database_path))


@st.cache_resource(show_spinner="Preparing demo workspace…")
def ensure_demo_workspace() -> None:
    """Auto-seed the demo audits and portfolio once when data/audits is empty."""
    if not list_saved_audits(DEFAULT_AUDIT_DIRECTORY):
        ensure_legal_database()
        seed_demo_workspace(DEFAULT_AUDIT_DIRECTORY, DEFAULT_PORTFOLIO_DATABASE, DEFAULT_DATABASE)
