"""Offline natural-language screening flow and bounded question coverage."""

import json
from dataclasses import fields
from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.intake import suggest_analysis_facts
from actpath.presentation import verdict_for_result
from actpath.question_engine import apply_answer, next_question
from scripts.build_graph import create_database


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    database = tmp_path_factory.mktemp("natural-intake") / "ai_act.rl"
    create_database(Path(__file__).resolve().parents[1] / "data" / "ai_act.json", database)
    return database


@pytest.fixture(scope="module")
def natural_cases() -> list[dict]:
    source = Path(__file__).with_name("natural_language_cases.json")
    return json.loads(source.read_text(encoding="utf-8"))


def _answer_case(description: str, answers: list[dict], database: Path) -> tuple[dict, list[str]]:
    facts = suggest_analysis_facts(description, database)
    facts["description"] = description
    asked: list[str] = []
    answer_index = 0
    while True:
        question = next_question(facts, set(asked))
        if question is None:
            break
        assert len(asked) < 2, f"More than two questions for: {description}"
        assert answer_index < len(answers), f"Unexpected open question {question['id']} for: {description}"
        expected_answer = answers[answer_index]
        assert question["id"] == expected_answer["question"], description
        facts = apply_answer(facts, question, expected_answer["options"])
        asked.append(question["id"])
        answer_index += 1
    assert answer_index == len(answers), f"Unused answers for: {description}"
    if not facts.get("role"):
        facts["role"] = "provider"
        facts["role_defaulted"] = True
    return facts, asked


def test_forty_four_natural_language_cases_reach_expected_result(monkeypatch, legal_database, natural_cases):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    profile_fields = {item.name for item in fields(AuditProfile)}
    assert len(natural_cases) >= 30
    for case in natural_cases:
        facts, asked = _answer_case(case["description"], case["answers"], legal_database)
        assert len(asked) <= 2, case["name"]
        for key, expected in case["expected_facts"].items():
            actual = facts.get(key, []) if key in {"annex_iii_points", "possible_prohibited_practices"} else facts.get(key)
            assert (set(expected) <= set(actual) if isinstance(expected, list) else actual == expected), case["name"]
        profile_data = {key: value for key, value in facts.items() if key in profile_fields}
        for key in ("annex_iii_points", "possible_prohibited_practices", "exception_task_codes"):
            profile_data[key] = tuple(profile_data.get(key, []))
        profile = AuditProfile(case["name"], case["description"], case["description"], **profile_data)
        result = run_audit(profile, legal_database)
        assert verdict_for_result(result)[0] == case["expected_category"], case["name"]


def test_none_of_these_is_minimal_risk_and_keeps_article_4_path(legal_database):
    description = "I built my own automation that picks which clients I take on."
    facts, asked = _answer_case(
        description,
        [{"question": "area", "options": ["internal_business"]}],
        legal_database,
    )
    assert asked == ["area"]
    assert facts["annex_iii_points"] == []
    assert facts["possible_prohibited_practices"] == []
    profile = AuditProfile("Internal automation", description, description, role=facts["role"])
    result = run_audit(profile, legal_database)
    assert verdict_for_result(result)[0] == "MINIMAL"
    assert any(item.get("article") == "Article 4(1)" for item in result.obligations)


def test_nearest_annex_points_are_suggestions_not_automatic_selections(legal_database):
    facts = suggest_analysis_facts("We use an AI filter to classify unwanted email as junk.", legal_database)
    assert facts["nearby_annex_iii_points"]
    assert facts["annex_iii_points"] == []
