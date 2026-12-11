"""The blind run over all Commission guideline examples: case file, published totals and a fresh rerun agree."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

from actpath.api_models import AuditProfilePayload
from actpath.stats import with_ci
from scripts.run_commission_blind_all import CASES_PATH, DEFAULT_JSON, DEFAULT_OUTPUT, LEVELS, level_match, load_cases, run

ROOT = Path(__file__).resolve().parents[1]
REPORT = DEFAULT_OUTPUT.read_text(encoding="utf-8")
PUBLISHED = json.loads(DEFAULT_JSON.read_text(encoding="utf-8"))
SUMMARY_LINE = re.compile(r"^(Confirmed facts|Intake|Answered|Asked|Would also)[^:|]*: \d+/\d+.*$", re.MULTILINE)


def test_case_file_is_well_formed():
    data = load_cases()
    cases = data["cases"]
    assert data["written_before_run"] is True
    assert len({case["id"] for case in cases}) == len(cases) == PUBLISHED["summary"]["cases"]
    for case in cases:
        assert case["expected"]["level"] in LEVELS
        assert case["quote"] and case["scenario_text"] and case["conclusion"]
        assert (ROOT / case["source_file"]).is_file()
        AuditProfilePayload.model_validate(case["confirmed_facts"])


@lru_cache(maxsize=None)
def _pdf_text(path: str) -> str:
    out = subprocess.run(["pdftotext", str(ROOT / path), "-"], capture_output=True, text=True, check=True).stdout
    return re.sub(r"\s+", " ", out)


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext is not installed")
def test_quotes_are_verbatim_in_the_source_pdfs():
    for case in load_cases()["cases"]:
        for excerpt in case["quote"].split(" [...] "):
            assert excerpt in _pdf_text(case["source_file"]), case["id"]


def test_published_rows_follow_the_scoring_rules():
    cases = {case["id"]: case for case in load_cases()["cases"]}
    rows = PUBLISHED["cases"]
    assert [row["id"] for row in rows] == list(cases)
    for row in rows:
        level = cases[row["id"]]["expected"]["level"]
        assert row["expected"] == level
        assert row["confirmed_match"] == level_match(level, row["confirmed_verdict"])
        assert row["intake_match"] == level_match(level, row["intake_verdict"])


def test_published_totals_match_the_json():
    summary = PUBLISHED["summary"]
    rows = PUBLISHED["cases"]
    n = len(rows)
    confirmed = sum(row["confirmed_match"] for row in rows)
    intake = sum(row["intake_match"] for row in rows)
    assert tuple(summary["confirmed"]) == (confirmed, n)
    assert tuple(summary["intake"]) == (intake, n)
    clean = [row for row in rows if not row["conditional"] and not row["ambiguous"]]
    assert tuple(summary["confirmed_clean"]) == (sum(row["confirmed_match"] for row in clean), len(clean))
    assert tuple(summary["intake_clean"]) == (sum(row["intake_match"] for row in clean), len(clean))
    prudence = summary["prudence"]
    asked = [row for row in rows if row["asked"]]
    answered = [row for row in rows if not row["asked"]]
    assert prudence["asked"] == len(asked)
    assert prudence["answered_correct"] == sum(row["intake_match"] for row in answered)
    assert prudence["answered_wrong"] == sum(not row["intake_match"] for row in answered)
    assert prudence["answered_correct"] + prudence["answered_wrong"] + prudence["asked"] == n

    assert f"Confirmed facts, level match: {with_ci(confirmed, n)}" in REPORT
    assert f"Intake, level match: {with_ci(intake, n)}" in REPORT
    assert f"Answered without asking, correct: {prudence['answered_correct']}/{len(answered)}" in REPORT
    assert f"Answered without asking, wrong: {prudence['answered_wrong']}/{len(answered)}" in REPORT
    assert f"Asked a decisive question first: {len(asked)}/{n}" in REPORT
    every = REPORT.split("## Every example", 1)[1].split("\n## ", 1)[0]
    table_rows = [line for line in every.splitlines() if line.startswith("| `")]
    assert len(table_rows) == n
    misses = REPORT.split("## Confirmed-facts misses", 1)[1]
    confirmed_misses, intake_misses = misses.split("## Intake misses", 1)
    assert confirmed_misses.count("\n- `") == n - confirmed
    assert intake_misses.count("\n- `") == n - intake


@pytest.mark.slow
def test_fresh_run_reproduces_the_published_report(tmp_path):
    fresh = run(tmp_path / "commission_blind_all.md", tmp_path / "commission_blind_all.json", CASES_PATH)
    assert SUMMARY_LINE.findall(fresh) == SUMMARY_LINE.findall(REPORT)
    assert fresh == REPORT
