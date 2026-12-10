"""Keep the held-out set isolated and verify the external answer-file scorer."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.run_heldout_nl_eval import CASES_PATH
from scripts.score_llm_baseline import score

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
