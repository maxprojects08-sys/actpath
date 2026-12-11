"""Commission scenario reports are generated from live graph-backed screens."""

from __future__ import annotations

import re

import pytest

from scripts.run_commission_examples import SCENARIOS, run


@pytest.mark.slow
def test_commission_report_counts_live_results_and_shows_graph_paths(tmp_path):
    report = run(tmp_path / "commission_examples.md")
    match = re.search(r"^Reproduced:\s*(\d+)\s*/\s*(\d+)\s*$", report, re.MULTILINE)
    assert match is not None
    reproduced, total = map(int, match.groups())
    rows = [line for line in report.splitlines() if line.startswith("| `guidance_")]
    assert total == len(SCENARIOS) == len(rows) == 10
    assert reproduced == sum(row.count("| yes |") for row in rows)
    assert all("No graph relationship returned." not in row for row in rows)
    assert "not an independent benchmark" in report

