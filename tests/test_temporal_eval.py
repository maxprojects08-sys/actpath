"""Temporal evaluation: duties active on a date, Relate engine vs the independent reference engine."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from actpath.audit_types import AuditProfile
from actpath.eval import reference_rules
from actpath.eval.reference_rules import duties, evaluate
from scripts import temporal_eval
from scripts.build_graph import DEFAULT_SOURCE

ROOT = Path(__file__).resolve().parents[1]
SUMMARY: dict[str, Any] = json.loads((ROOT / "submission" / "temporal_eval.json").read_text(encoding="utf-8"))
PROVIDER = AuditProfile("Hiring", "Ranks applicants.", "Recruitment.", annex_iii_points=("4(a)",), role="provider")


def test_omnibus_day_is_read_from_the_graph() -> None:
    assert temporal_eval.omnibus_recorded().isoformat() == "2026-07-24"
    assert temporal_eval.known_on("known_before_omnibus", "2027-12-03", temporal_eval.omnibus_recorded()) == "2026-07-23"


def test_reference_dates_follow_the_law_as_known() -> None:
    before = temporal_eval.reference_sets(dataclasses.replace(PROVIDER, as_of_date="2026-09-01", as_known_on="2026-07-23"))
    after = temporal_eval.reference_sets(dataclasses.replace(PROVIDER, as_of_date="2026-09-01", as_known_on="2026-07-24"))
    # Original Annex III date (2 August 2026) when the Omnibus is not yet known; 2 December 2027 once it is.
    assert "risk_management" in before["active"] and "risk_management" in after["pending"]
    assert "ai_literacy" in before["active"] and "ai_literacy" in after["active"]
    early = temporal_eval.reference_sets(dataclasses.replace(PROVIDER, as_of_date="2025-01-15", as_known_on="2025-01-15"))
    assert not early["active"]


def test_duties_do_not_change_the_reference_decision() -> None:
    """duties() reuses evaluate()'s selection; evaluate's verdict, articles and date are unchanged by it."""
    profile = dataclasses.replace(PROVIDER, as_of_date="2028-08-03")
    decision = evaluate(profile, DEFAULT_SOURCE)
    listed = {duty.id for duty in duties(profile, DEFAULT_SOURCE)}
    assert decision.verdict == "HIGH-RISK" and decision.key_date == "2027-12-02"
    assert {"ai_literacy", "risk_management", "provider_registration"} <= listed


def test_relate_matches_reference_on_one_case_and_catches_a_wrong_reference(monkeypatch: pytest.MonkeyPatch) -> None:
    case = next(c for c in temporal_eval.load_cases() if c["id"] == "eval: Recruitment shortlist")
    summary = temporal_eval.evaluate(workers=1, cases=[case], dates=("2026-09-01",))
    assert (summary["runs_matching"], summary["runs"]) == (3, 3)
    assert (summary["pairs_matching"], summary["pairs"]) == (1, 1)

    # Negative control: a reference engine that ignores as_known_on must be caught.
    real = reference_rules.duties
    monkeypatch.setattr(reference_rules, "duties", lambda profile, source: real(
        dataclasses.replace(profile, as_known_on=profile.as_of_date), source))
    broken = temporal_eval.evaluate(workers=1, cases=[case], dates=("2026-09-01",))
    assert broken["pairs_matching"] == 0
    assert [row["mode"] for row in broken["mismatches"]] == ["known_before_omnibus"]


def test_committed_summary_is_consistent() -> None:
    cases = temporal_eval.load_cases()
    assert SUMMARY["cases"] == len(cases) == 45
    assert SUMMARY["as_of_dates"] == list(temporal_eval.AS_OF_DATES)
    assert SUMMARY["pairs"] == len(cases) * len(temporal_eval.AS_OF_DATES)
    assert SUMMARY["runs"] == SUMMARY["pairs"] * len(temporal_eval.MODES)
    assert SUMMARY["runs_matching"] == SUMMARY["runs"] - len(SUMMARY["mismatches"])
    assert SUMMARY["pairs_matching"] == sum(item["pairs_matching"] for item in SUMMARY["per_date"])
    assert SUMMARY["omnibus"]["recorded_from"] == temporal_eval.omnibus_recorded().isoformat()
    web = json.loads((ROOT / "web" / "public" / "temporal_eval.json").read_text(encoding="utf-8"))
    assert web == temporal_eval.web_summary(SUMMARY)
    report = (ROOT / "submission" / "temporal_eval.md").read_text(encoding="utf-8")
    assert f"**{temporal_eval.headline(SUMMARY)} matching**" in report
