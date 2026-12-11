"""Compare the independent JSON rule engine against Relate over both authored sets."""

import pytest
import json
from pathlib import Path

from scripts.run_eval import CASES_PATH, _evaluate


@pytest.mark.slow
def test_reference_rules_match_graph_for_thirty_eval_and_fifteen_golden_cases(legal_database: Path) -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    _, metrics = _evaluate(cases, legal_database)

    assert len(metrics["parity_rows"]) == 45
    assert all(
        row["verdict_ok"] and row["articles_ok"] and row["date_ok"]
        for row in metrics["parity_rows"]
    ), metrics["parity_rows"]
