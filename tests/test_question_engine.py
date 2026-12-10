"""The intake planner asks only high-impact questions and caps the flow at two."""

from actpath.question_engine import apply_answer, next_question, would_change_if


def test_unknown_use_starts_with_area_question_including_internal_task():
    question = next_question({"role": "provider", "fact_confidence": {"role": 0.9}}, set())
    assert question is not None
    assert question["id"] == "area"
    assert question["kind"] == "multi_select"
    assert any(option["id"] == "internal_business" for option in question["options"])


def test_role_precedes_human_and_public_body_questions():
    facts = {
        "annex_iii_points": ["5(b)"],
        "role": None,
        "fact_confidence": {"role": 0.0},
    }
    role_question = next_question(facts, set())
    assert role_question is not None and role_question["id"] == "role"
    facts = apply_answer(facts, role_question, ["deployer"])
    public_question = next_question(facts, {"role"})
    assert public_question is not None and public_question["id"] == "public_body"
    assert "Article 27(1)" in public_question["article"]


def test_human_review_is_asked_before_public_body_when_exception_is_possible():
    facts = {
        "annex_iii_points": ["4(a)"],
        "exception_task_codes": ["narrow_procedural"],
        "human_final_decision": None,
        "role": None,
        "fact_confidence": {"role": 0.0},
    }
    role_question = next_question(facts, set())
    assert role_question is not None and role_question["id"] == "role"
    facts = apply_answer(facts, role_question, ["provider"])
    human_question = next_question(facts, {"role"})
    assert human_question is not None and human_question["id"] == "human"


def test_would_change_if_explains_unselected_legal_categories():
    lines = would_change_if(
        {"annex_iii_points": ["4(a)"]},
        ["credit", "social_scoring", "chatbot", "internal_business"],
    )
    assert any("Annex III 5(b)" in line and "high-risk" in line for line in lines)
    assert any("Article 5" in line and "prohibit" in line for line in lines)
    assert any("Article 50" in line and "transparency" in line for line in lines)


def test_answered_question_is_not_repeated():
    initial = {"role": "provider", "fact_confidence": {"role": 0.9}}
    question = next_question(initial, set())
    assert question is not None and question["id"] == "area"
    updated = apply_answer(initial, question, ["internal_business"])
    assert next_question(updated, {"area"}) is None
