"""The blind Commission example set is well-formed and its published numbers match a fresh run."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from actpath.api_models import AuditProfilePayload
from scripts.run_commission_extra import CASES_PATH, DEFAULT_OUTPUT, load_cases, run

SUMMARY = re.compile(r"^(Screen track|Intake track|Secondary)[^:]*:\s*\d+/\d+$", re.MULTILINE)


def test_cases_are_well_formed():
    data = load_cases()
    cases = data["cases"]
    assert 20 <= len(cases) <= 45
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert case["expected"]["article5"] in {"PROHIBITED", "NOT_PROHIBITED"}
        assert (case["expected"]["point"] is not None) == (case["expected"]["article5"] == "PROHIBITED")
        assert case["quote"] and case["scenario_text"] and case["paragraph"]
        AuditProfilePayload.model_validate(case["profile"])


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext is not installed")
def test_quotes_are_verbatim_in_the_source_pdf():
    data = load_cases()
    pdf = CASES_PATH.parents[1] / data["source"]["file"]
    text = re.sub(r"\s+", " ", subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout)
    for case in data["cases"]:
        for excerpt in case["quote"].split(" [...] "):
            assert excerpt in text, case["id"]


@pytest.mark.slow
def test_scorer_runs_and_published_numbers_match(tmp_path):
    fresh = run(tmp_path / "commission_extra.md")
    published = DEFAULT_OUTPUT.read_text(encoding="utf-8")
    fresh_lines = [m.group(0) for m in SUMMARY.finditer(fresh)]
    assert len(fresh_lines) == 6
    assert fresh_lines == [m.group(0) for m in SUMMARY.finditer(published)]
    rows = [line for line in fresh.splitlines() if line.startswith("| `pp")]
    assert len(rows) == len(load_cases()["cases"])
    assert rows == [line for line in published.splitlines() if line.startswith("| `pp")]
