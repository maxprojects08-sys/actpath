"""Compare the independent JSON rule engine against Relate over both authored sets."""

import json
from pathlib import Path

from scripts.build_graph import create_database
from scripts.run_eval import CASES_PATH, _evaluate


def test_reference_rules_match_graph_for_thirty_eval_and_fifteen_golden_cases(tmp_path: Path) -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    database = tmp_path / "reference-compare.rl"
    source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    create_database(source, database)

    _, metrics = _evaluate(cases, database)

    assert len(metrics["parity_rows"]) == 45
    assert all(
        row["verdict_ok"] and row["articles_ok"] and row["date_ok"]
        for row in metrics["parity_rows"]
    ), metrics["parity_rows"]
