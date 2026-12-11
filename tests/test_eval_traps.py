"""Keep the adversarial evaluation reproducible and evidence-backed."""

import pytest
import json
from pathlib import Path

from scripts.build_graph import create_database
from scripts.run_eval import CASES_PATH, _evaluate


@pytest.mark.slow
def test_thirty_case_evaluation_meets_prompt_9_thresholds(tmp_path: Path) -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    assert len(cases) == 30
    assert sum(bool(case.get("trap")) for case in cases) >= 15
    database = tmp_path / "evaluation.rl"
    create_database(Path(__file__).resolve().parents[1] / "data" / "ai_act.json", database)

    report, metrics = _evaluate(cases, database)

    assert metrics["actpath_correct"] >= 29
    assert metrics["traps_fallen"] == 0
    assert metrics["graph_proof_percent"] == 100
    assert "Keyword JSON baseline" in report
