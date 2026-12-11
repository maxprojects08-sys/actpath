"""The 'What if...?' panel: change one fact and watch the legal chain rewire.

Every comparison is executed by actpath.what_if.compare_what_if (inside a rolled-back
Relate transaction on a disposable copy, see compare_what_if_rolled_back), which reruns
the real graph-backed audit. Nothing here recomputes a verdict, a duty or a
date; the panel only renders what Relate returned for the two fact sets.
"""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
from html import escape
from pathlib import Path
import json
from typing import Any

import relate
import streamlit as st

from actpath.audit_types import AuditProfile, AuditResult
from actpath.presentation import verdict_for_result
from actpath.ui.common import ensure_legal_database, friendly_error_message
from actpath.visualization import combine_paths, graphviz_diff, graphviz_for_path
from actpath.what_if import compare_what_if_rolled_back

NARROW_TASK = "narrow_procedural"

TOGGLE_HELP = {
    "human": "Records that a person checks every final decision. On its own this does not remove any duty.",
    "narrow": (
        "Article 6(3) limited task. Together with a human final decision this asserts "
        "no significant risk of harm and no material influence, exactly as the intake form does."
    ),
    "profiling": "Profiling of natural persons keeps an Annex III system high-risk even when the limited task applies.",
    "role": "Screen the other role. Provider and deployer duties are different sets of obligations.",
}


def build_what_if_changes(
    profile: AuditProfile,
    *,
    human_review: bool,
    narrow_task: bool,
    profiling: bool,
    other_role: bool,
) -> dict[str, Any]:
    """Translate the four toggles into AuditProfile field changes.

    The coupling `human_review and narrow_task -> both exception conditions`
    mirrors actpath/ui/screening.py::_build_profile. No other field is touched,
    and previously asserted facts are never silently cleared.
    """
    tasks = set(profile.exception_task_codes)
    if narrow_task:
        tasks.add(NARROW_TASK)
    else:
        tasks.discard(NARROW_TASK)
    limited = bool(human_review and narrow_task)
    changes: dict[str, Any] = {
        "human_final_decision": bool(human_review),
        "exception_task_codes": tuple(sorted(tasks)),
        "exception_no_significant_risk": bool(profile.exception_no_significant_risk or limited),
        "exception_no_material_influence": bool(profile.exception_no_material_influence or limited),
        "profiles_natural_persons": bool(profiling),
    }
    if other_role:
        changes["role"] = "deployer" if profile.role.casefold() == "provider" else "provider"
    return changes


def _profile_signature(profile: AuditProfile) -> str:
    payload = json.dumps(asdict(profile), sort_keys=True, default=str)
    return sha256(payload.encode("utf-8")).hexdigest()[:16]


def _verdict(result: AuditResult) -> tuple[str, str, str, str]:
    """Return (label, foreground, background, headline) for a result card."""
    label, foreground, background = verdict_for_result(result)
    headline = result.risk_categories[0] if result.risk_categories else result.screening_status
    claim = next(
        (item for item in result.conclusions
         if item.get("kind") == "category" and item.get("value") == headline),
        None,
    )
    if claim and not claim.get("certain"):
        return "UNCERTAIN", "#374151", "#e5e7eb", headline
    return label, foreground, background, headline


def _duty_titles(result: AuditResult) -> dict[str, str]:
    titles: dict[str, str] = {}
    for item in [*result.obligations, *result.transparency_obligations]:
        identifier = str(item.get("obligation_id") or item.get("id") or "")
        if identifier:
            titles[identifier] = str(item.get("plain_title") or item.get("title") or identifier)
    return titles


def _card(column: Any, caption: str, result: AuditResult) -> None:
    label, foreground, background, headline = _verdict(result)
    column.markdown(
        f"<div style='padding:1rem 1.1rem;border-radius:14px;background:{background};"
        f"color:{foreground};margin-bottom:.4rem'>"
        f"<div style='font-size:.72rem;font-weight:700;letter-spacing:.08em'>{escape(caption)}</div>"
        f"<div style='font-size:1.4rem;font-weight:700;margin:.15rem 0'>{escape(label)}</div>"
        f"<div style='font-size:.82rem;line-height:1.3'>{escape(headline)}</div></div>",
        unsafe_allow_html=True,
    )


def _duty_list(column: Any, heading: str, identifiers: list[str],
               titles: dict[str, str], colour: str, sign: str) -> None:
    column.markdown(f"**{heading}**")
    if not identifiers:
        column.caption("None")
        return
    for identifier in identifiers:
        text = escape(titles.get(identifier, identifier))
        column.markdown(
            f"<div style='color:{colour};font-weight:600;margin:.1rem 0'>{sign} {text}</div>",
            unsafe_allow_html=True,
        )


def _render_comparison(before: AuditResult, after: AuditResult, delta: dict[str, list[str]]) -> None:
    before_titles = _duty_titles(before)
    after_titles = _duty_titles(after)

    left, right = st.columns(2)
    _card(left, "BEFORE - your answers", before)
    _card(right, "AFTER - one fact changed", after)

    changed = any(delta.values())
    if not changed:
        st.info(
            "The graph returned exactly the same duties and the same verdict. "
            "A human final decision on its own does not remove a duty: Article 6(3) also "
            "needs a limited task and no significant risk of harm, and profiling overrides it."
        )
    else:
        st.caption(
            f"{len(delta['added_obligations'])} duty(ies) added, "
            f"{len(delta['removed_obligations'])} removed."
        )

    added_col, removed_col = st.columns(2)
    _duty_list(added_col, "Duties added", delta["added_obligations"], after_titles, "#15803d", "+")
    _duty_list(removed_col, "Duties removed", delta["removed_obligations"], before_titles, "#b91c1c", "-")

    if delta["added_risk_categories"] or delta["removed_risk_categories"]:
        st.caption(
            "Category added: " + (", ".join(delta["added_risk_categories"]) or "none")
            + " | Category removed: " + (", ".join(delta["removed_risk_categories"]) or "none")
        )

    st.markdown("#### What rewired in the evidence graph")
    st.caption("Green and bold = added by this change. Red and dashed = removed. Grey = unchanged.")
    before_graph = combine_paths(before.paths)
    after_graph = combine_paths(after.paths)
    st.graphviz_chart(graphviz_diff(before_graph, after_graph), width="stretch", height=520)

    with st.expander("See the two chains side by side"):
        first, second = st.columns(2)
        with first:
            st.caption("Before")
            st.graphviz_chart(graphviz_for_path(before_graph), width="stretch", height=380)
        with second:
            st.caption("After")
            st.graphviz_chart(graphviz_for_path(after_graph), width="stretch", height=380)

    with st.expander("Exact facts sent to the graph"):
        st.write(
            "Both runs use the same legal database and the same evaluation date. "
            "Only the fields below differ."
        )
        st.json(delta)


def render_what_if_panel(
    profile: AuditProfile,
    result: AuditResult,
    database: Path,
    *,
    key: str = "what_if",
    expanded: bool = True,
) -> None:
    """Render the four-toggle what-if comparison for the current screening.

    profile  : the AuditProfile that produced `result`.
    result   : the already-computed screening result (used for the initial state).
    database : the canonical Relate legal graph, queried read-only by run_audit.
    """
    signature = _profile_signature(profile)
    stored = st.session_state.get(f"{key}_comparison")
    if stored and stored.get("signature") != signature:
        st.session_state.pop(f"{key}_comparison", None)
        stored = None

    with st.expander("What if...? Change one fact and watch the chain rewire", expanded=expanded):
        st.caption(
            "Each comparison reruns the real audit on the same legal graph. "
            "Nothing is edited in the database."
        )

        first, second = st.columns(2)
        with first:
            human_review = st.toggle(
                "A person reviews every final decision",
                value=profile.human_final_decision is True,
                key=f"{key}_human",
                help=TOGGLE_HELP["human"],
            )
            narrow_task = st.toggle(
                "It only performs a narrow procedural task",
                value=NARROW_TASK in profile.exception_task_codes,
                key=f"{key}_narrow",
                help=TOGGLE_HELP["narrow"],
            )
        with second:
            profiling = st.toggle(
                "It profiles people",
                value=profile.profiles_natural_persons,
                key=f"{key}_profiling",
                help=TOGGLE_HELP["profiling"],
            )
            other_role = st.toggle(
                "Screen the other role instead",
                value=False,
                key=f"{key}_role",
                help=TOGGLE_HELP["role"],
            )

        changes = build_what_if_changes(
            profile,
            human_review=human_review,
            narrow_task=narrow_task,
            profiling=profiling,
            other_role=other_role,
        )
        target_role = str(changes.get("role", profile.role))
        st.caption(
            f"Comparing {profile.role} -> {target_role}. "
            "Article 6(3) needs a limited task and no significant risk of harm; "
            "profiling always keeps the system high-risk."
        )

        if st.button("Rewire the graph", type="primary", key=f"{key}_run"):
            try:
                ensure_legal_database()
                # Same envelope as the API: a /tmp copy, one Relate transaction, rolled back.
                before, after, delta, _execution = compare_what_if_rolled_back(profile, changes, Path(database))
            except (FileNotFoundError, relate.Error, ValueError, OSError, RuntimeError) as exc:
                st.error(friendly_error_message(exc))
            else:
                st.session_state[f"{key}_comparison"] = {
                    "signature": signature,
                    "before": before,
                    "after": after,
                    "delta": delta,
                }
                stored = st.session_state[f"{key}_comparison"]

        if stored:
            _render_comparison(stored["before"], stored["after"], stored["delta"])
        else:
            if profile.profiles_natural_persons:
                st.caption(
                    "Applicant ranking profiles people, so the narrow-task exception cannot apply. "
                    "Keep 'It profiles people' on and press Rewire the graph to confirm the system stays high-risk."
                )
            else:
                st.caption(
                    "CV formatting demo: with a narrow procedural task and a human reading every CV, "
                    "the result can be not high-risk. Turn on 'It profiles people' and press "
                    "Rewire the graph to see profiling override Article 6(3)."
                )
