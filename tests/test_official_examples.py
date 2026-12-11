"""Pin the published official_examples totals to their JSON.

The fast tests recount every total from the per-case rows and check that the
markdown page prints exactly those numbers. The slow test rebuilds the page.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from actpath.stats import with_ci

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "submission" / "scale_eval" / "official_examples.md"
JSON_PATH = ROOT / "submission" / "scale_eval" / "official_examples.json"
BLIND_JSON = ROOT / "submission" / "commission_blind_all.json"

PUBLISHED = json.loads(JSON_PATH.read_text(encoding="utf-8"))
REPORT = REPORT_PATH.read_text(encoding="utf-8")

EXPECTED_SETS = {"commission_examples": 10, "commission_extra": 41, "commission_blind_all": 388}


def _count(rows: list[dict], key: str) -> tuple[int, int]:
    return sum(bool(row[key]) for row in rows), len(rows)


def test_every_case_is_sourced_and_dated() -> None:
    rows = PUBLISHED["cases"]
    assert len({row["id"] for row in rows}) == len(rows)
    by_set: dict[str, int] = {}
    for row in rows:
        by_set[row["set"]] = by_set.get(row["set"], 0) + 1
        assert row["source_file"].startswith("data/commission_benchmarks/")
        assert row["page"] or row["paragraph"], row["id"]
        assert row["expected"] in {"HIGH_RISK", "NOT_HIGH_RISK", "PROHIBITED", "NOT_PROHIBITED"}
    assert by_set == EXPECTED_SETS
    for name in EXPECTED_SETS:
        provenance = PUBLISHED["provenance"][name]
        assert provenance["commit"] and provenance["date"] and provenance["written_by"]


def test_new_cases_are_copied_from_their_single_pass() -> None:
    blind = {row["id"]: row for row in json.loads(BLIND_JSON.read_text(encoding="utf-8"))["cases"]}
    rows = [row for row in PUBLISHED["cases"] if row["set"] == "commission_blind_all"]
    assert {row["id"] for row in rows} == set(blind)
    for row in rows:
        for key in ("confirmed_verdict", "confirmed_match", "intake_verdict", "intake_match", "asked"):
            assert row[key] == blind[row["id"]][key], (row["id"], key)


def test_published_totals_match_the_json() -> None:
    rows = PUBLISHED["cases"]
    summary = PUBLISHED["summary"]
    n = len(rows)
    assert summary["cases"] == n
    assert tuple(summary["confirmed"]) == _count(rows, "confirmed_match")
    assert tuple(summary["intake"]) == _count(rows, "intake_match")
    clean = [row for row in rows if not row["conditional"] and not row["ambiguous"]]
    assert tuple(summary["confirmed_clean"]) == _count(clean, "confirmed_match")
    assert tuple(summary["intake_clean"]) == _count(clean, "intake_match")

    for name, count in EXPECTED_SETS.items():
        subset = [row for row in rows if row["set"] == name]
        assert PUBLISHED["by_set"][name]["cases"] == count
        assert tuple(PUBLISHED["by_set"][name]["confirmed"]) == _count(subset, "confirmed_match")
        assert tuple(PUBLISHED["by_set"][name]["intake"]) == _count(subset, "intake_match")

    prudence = summary["prudence"]
    asked = [row for row in rows if row["asked"]]
    answered = [row for row in rows if not row["asked"]]
    assert prudence["asked"] == len(asked)
    assert prudence["answered_correct"] == sum(row["intake_match"] for row in answered)
    assert prudence["answered_wrong"] == sum(not row["intake_match"] for row in answered)

    assert f"Cases: {n}" in REPORT
    assert f"Confirmed facts, level match: {with_ci(*summary['confirmed'])}" in REPORT
    assert f"Intake, level match: {with_ci(*summary['intake'])}" in REPORT
    assert f"Answered without asking, correct: {prudence['answered_correct']}/{len(answered)}" in REPORT
    assert f"Answered without asking, wrong: {prudence['answered_wrong']}/{len(answered)}" in REPORT
    assert f"Asked a decisive question first: {len(asked)}/{n}" in REPORT


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("pdftotext") is None,
                    reason="paragraph anchors in the published report are read with pdftotext")
def test_rebuild_matches_published(tmp_path: Path) -> None:
    from scripts.run_official_examples import build

    build(tmp_path / "o.md", tmp_path / "o.json")
    assert json.loads((tmp_path / "o.json").read_text(encoding="utf-8")) == PUBLISHED
