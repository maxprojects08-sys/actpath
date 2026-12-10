"""Decisive unresolved facts must stop the result from guessing."""

from __future__ import annotations

from actpath.intake import needs_one_more_fact


def test_unclear_role_requires_a_direct_answer() -> None:
    pending = needs_one_more_fact({"role_unclear": True})
    assert pending == {
        "id": "role",
        "label": "Role",
        "question": "Did you build or provide the AI, or do you use an AI built by someone else?",
    }


def test_uncertain_human_decision_blocks_limited_task_verdict() -> None:
    pending = needs_one_more_fact({
        "annex_iii_points": ["4(a)"],
        "exception_task_codes": ["narrow_procedural"],
        "human_final_decision": None,
        "human_decision_unclear": True,
    })
    assert pending and pending["id"] == "human_final_decision"
    assert "Does a person make the final decision" in pending["question"]


def test_unclear_annex_area_and_contradiction_name_the_fact() -> None:
    area = needs_one_more_fact({"annex_iii_area_unclear": True})
    assert area and area["id"] == "annex_iii_area"
    conflict = needs_one_more_fact({
        "contradictory_facts": [{"id": "use_context", "label": "Use context", "question": "Is this used at work?"}]
    })
    assert conflict == {"id": "use_context", "label": "Use context", "question": "Is this used at work?"}


def test_answered_role_or_unambiguous_system_does_not_block() -> None:
    assert needs_one_more_fact({"role_unclear": True, "answered_questions": ["role"]}) is None
    assert needs_one_more_fact({"role": "provider", "annex_iii_points": ["4(a)"]}) is None
