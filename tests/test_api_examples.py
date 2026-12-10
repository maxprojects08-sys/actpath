"""Check that published API examples are real, useful handler responses."""

from __future__ import annotations

import json
from pathlib import Path


EXAMPLES = Path(__file__).resolve().parents[1] / "web" / "contract" / "examples"


def _read(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def test_real_api_example_set_covers_the_requested_frontend_flows():
    today_screen = _read("recruitment-screening-today")
    deferred_screen = _read("recruitment-screening-2027-12-02")
    what_if = _read("cv-formatting-profiling-off-to-on")
    timeline = _read("timeline-recruitment")
    benchmark = _read("benchmark")
    verification = _read("verify-recruitment-verdict")
    intake = _read("intake-ranks-job-applicants")

    assert today_screen["verdict"]["label"] == deferred_screen["verdict"]["label"] == "HIGH-RISK"
    assert today_screen["meta"]["as_of_date"]
    assert deferred_screen["meta"]["as_of_date"] == "2027-12-02"
    assert what_if["before"]["verdict"]["label"] == "NOT HIGH-RISK"
    assert what_if["after"]["verdict"]["label"] == "HIGH-RISK"
    assert any(item["date"] == "2027-12-02" for item in timeline["dates"])
    assert benchmark["commission_examples"] == {"count": 9, "total": 10, "percentage": 90.0}
    assert verification["evidence"]["verified"] is True
    assert len(intake["matching"]["candidates"]) == 3

    for endpoint_example in (
        "health", "demos", "explore-queries", "explore-run", "graph-stats",
    ):
        assert isinstance(_read(endpoint_example), dict)
    assert (EXAMPLES / "checklist-recruitment.md").is_file()
