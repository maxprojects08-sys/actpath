"""web/lib/summary.json (the no-JavaScript summary on the home page) must match the committed evaluator outputs."""

from __future__ import annotations

from scripts.export_web_summary import main


def test_web_summary_is_current() -> None:
    assert main(["--check"]) == 0
