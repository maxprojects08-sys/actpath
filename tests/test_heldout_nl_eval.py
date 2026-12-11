"""Keep the held-out set isolated and verify the external answer-file scorer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.run_heldout_nl_eval import CASES_PATH
from scripts.score_heldout_llm_answers import score

ROOT = Path(__file__).resolve().parents[1]


def test_qwen_heldout_cases_are_30_distinct_from_authored_cases() -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    authored = json.loads((ROOT / "tests" / "natural_language_cases.json").read_text(encoding="utf-8"))
    assert len(cases) == 30
    assert len({case["id"] for case in cases}) == 30
    authored_descriptions = {case["description"] for case in authored}
    assert not authored_descriptions.intersection(case["description"] for case in cases)


def test_llm_answer_scorer_reports_only_saved_answers(tmp_path: Path) -> None:
    cases = [
        {"id": "case_a", "expected_verdict": "prohibited"},
        {"id": "case_b", "expected_verdict": "high-risk"},
    ]
    first = tmp_path / "run_one"
    second = tmp_path / "run_two"
    first.mkdir()
    second.mkdir()
    (first / "case_a.txt").write_text("PROHIBITED", encoding="utf-8")
    (first / "case_b.txt").write_text("This is minimal risk.", encoding="utf-8")
    (second / "case_a.txt").write_text("The result is prohibited.", encoding="utf-8")
    (second / "case_b.txt").write_text("HIGH-RISK", encoding="utf-8")

    result = score(cases, tmp_path)
    assert result["runs"] == ["run_one", "run_two"]
    assert result["available_answers"] == 4
    assert result["strict"] == {"correct": 2, "total": 4}
    assert result["lenient"] == {"correct": 3, "total": 4}
    assert result["consistency"] == {"matching_pairs": 1, "pairs": 2}


def test_llm_answer_scorer_does_not_invent_scores_without_files(tmp_path: Path) -> None:
    result = score([{"id": "case_a", "expected_verdict": "minimal"}], tmp_path)
    assert result["available_answers"] == 0
    assert result["strict"] == {"correct": 0, "total": 0}
    assert result["lenient"] == {"correct": 0, "total": 0}
    assert result["consistency"] == {"matching_pairs": 0, "pairs": 0}


def test_heldout_answers_quote_only_their_own_case_text() -> None:
    from actpath.question_engine import AREA_OPTIONS, ROLE_OPTIONS
    from scripts.run_heldout_nl_eval import ANSWERS_PATH

    cases = {case["id"]: case for case in json.loads(CASES_PATH.read_text(encoding="utf-8"))}
    data = json.loads(ANSWERS_PATH.read_text(encoding="utf-8"))
    valid = {
        "area": {option["id"] for option in AREA_OPTIONS},
        "role": {option["id"] for option in ROLE_OPTIONS},
        "human": {"yes", "no", "unsure"},
    }
    assert "never used" in data["rule"]
    for case_id, answers in data["cases"].items():
        description = cases[case_id]["description"]
        for question_id, answer in answers.items():
            assert set(answer) == {"answer", "evidence"}, (case_id, question_id)
            assert answer["evidence"] and answer["evidence"] in description, (case_id, question_id)
            assert set(answer["answer"]) <= valid[question_id], (case_id, question_id)


def test_heldout_endpoint_reports_both_measurements_separately() -> None:
    from fastapi.testclient import TestClient

    from api.index import app

    body = TestClient(app).get("/api/heldout").json()
    labels = {metric["label"]: (metric["count"], metric["total"]) for metric in body["metrics"]}
    assert labels["Exact verdict match, all cases (unresolved counts as a miss)"] == (3, 30)
    answered = body["with_answers"]
    assert answered["verdict_match_before_questions"] == 3
    assert answered["cases"] == 30
    assert answered["verdict_match_after_questions"] + len(answered["misses"]) == 30
    assert all(miss["reason"] for miss in answered["misses"])


@pytest.mark.slow
def test_heldout_answered_run_matches_the_committed_report() -> None:
    from scripts.run_heldout_nl_eval import (
        JSON_REPORT_PATH, answered_summary, evaluate_cases, evaluate_with_answers, load_answers,
    )

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    summary = answered_summary(evaluate_cases(cases), evaluate_with_answers(cases, load_answers()))
    committed = json.loads(JSON_REPORT_PATH.read_text(encoding="utf-8"))
    assert summary == committed
