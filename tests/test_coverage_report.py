"""Official text coverage report (scripts/coverage_report.py)."""

from __future__ import annotations

import json
from hashlib import sha256

import pytest

from scripts.coverage_report import JSON_REPORT, MD_REPORT, WEB_JSON, build_report, render_markdown, web_summary


def test_committed_reports_are_consistent() -> None:
    report = json.loads(JSON_REPORT.read_text(encoding="utf-8"))
    assert MD_REPORT.read_text(encoding="utf-8") == render_markdown(report)
    assert json.loads(WEB_JSON.read_text(encoding="utf-8")) == web_summary(report)
    rows = report["paragraph_hashes"]["rows"]
    assert len(rows) == report["paragraph_hashes"]["count"] == report["kinds"]["paragraphs"]["official"]
    lines = "".join(f"{row['citation']}\t{row['graph_sha256'] or '-'}\n" for row in rows)
    assert sha256(lines.encode("utf-8")).hexdigest() == report["paragraph_hashes"]["graph_list_sha256"]
    for value in report["kinds"].values():
        assert value["present"] + len(value["missing"]) == value["official"]


def test_annex_points_are_reported_as_187_first_class_nodes() -> None:
    report = json.loads(JSON_REPORT.read_text(encoding="utf-8"))
    points = report["kinds"]["annex_points"]
    assert (points["present"], points["official"]) == (187, 187)
    assert "Annex points as nodes: 187/187." in MD_REPORT.read_text(encoding="utf-8")


@pytest.mark.slow
def test_rerun_matches_committed_report() -> None:
    committed = json.loads(JSON_REPORT.read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(build_report(), ensure_ascii=False))
    # Relate builds are not byte-for-byte reproducible: the store hash alone may differ after a rebuild.
    committed["graph"].pop("store_sha256")
    fresh["graph"].pop("store_sha256")
    assert fresh == committed
