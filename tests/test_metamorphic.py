"""Metamorphic robustness run (scripts/metamorphic_variants.py, scripts/metamorphic_eval.py)."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

from actpath.stats import with_ci
from scripts.metamorphic_eval import JSON_PATH, REPORT_PATH, headline_line, render_report
from scripts.metamorphic_variants import (
    MANIFEST_PATH, period_of, reorderings, same_period_dates, substitute_all, to_passive,
)

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = json.loads(JSON_PATH.read_text(encoding="utf-8"))
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
REPORT = REPORT_PATH.read_text(encoding="utf-8")


def test_published_totals_match_the_json() -> None:
    head = SUMMARY["headline"]
    for key, label in (("invariances_respected", "invariances respected"),
                       ("decisive_changes_detected", "decisive changes detected"),
                       ("intake_paraphrase_invariance", "intake paraphrase invariance")):
        rate = head[key]
        assert rate["text"] == with_ci(rate["passed"], rate["total"])
        assert f"**{rate['text']} {label}**" in REPORT
    assert render_report(SUMMARY) == REPORT
    assert headline_line(SUMMARY).startswith("Metamorphic: ")


def test_totals_add_up_to_the_pinned_variant_set() -> None:
    assert SUMMARY["variant_set"]["sha256"] == MANIFEST["sha256"]
    assert SUMMARY["variant_set"]["variants"] == MANIFEST["variants"]
    families = MANIFEST["families"]
    head = SUMMARY["headline"]
    assert head["invariances_respected"]["total"] == families["profile_invariance"] + families["text_invariance"]
    assert head["intake_paraphrase_invariance"]["total"] == families["paraphrase"]
    assert head["decisive_changes_detected"]["total"] == MANIFEST["decisive_reference_changed"]
    decisive = SUMMARY["decisive"]
    assert decisive["all"]["total"] == families["decisive"]
    assert decisive["reference_changed"]["passed"] + decisive["reference_unchanged"]["passed"] == decisive["all"]["passed"]
    assert head["invariances_respected"]["passed"] == (SUMMARY["profile_invariance"]["outcome"]["passed"]
                                                        + SUMMARY["text_invariance"]["verdict"]["passed"])
    for family, block, field in (("profile_invariance", "profile_invariance", "per_mutation"),
                                 ("text_invariance", "text_invariance", "per_mutation"),
                                 ("decisive", "decisive", "per_mutation"),
                                 ("paraphrase", "paraphrase", "per_mutation")):
        per = SUMMARY[block][field]
        assert sum(next(iter(rates.values()))["total"] for rates in per.values()) == families[family]
        for mutation, rates in per.items():
            assert next(iter(rates.values()))["total"] == MANIFEST["mutations"][f"{family}/{mutation}"]


def test_every_failure_is_listed_and_grouped() -> None:
    failing = [row for row in SUMMARY["failures"] if not row["ok"]]
    for family, block, field in (("profile_invariance", "profile_invariance", "outcome"),
                                 ("text_invariance", "text_invariance", "verdict"),
                                 ("decisive", "decisive", "all"),
                                 ("paraphrase", "paraphrase", "intake_facts")):
        rate = SUMMARY[block][field]
        assert sum(1 for row in failing if row["family"] == family) == rate["total"] - rate["passed"]
    groups = SUMMARY["failure_groups"]
    assert sum(group["count"] for group in groups["paraphrase"]) == sum(
        1 for row in failing if row["family"] == "paraphrase")


def test_rewrites_are_deterministic_and_grammatical() -> None:
    assert to_passive("AI ranks CVs and shortlists candidates for hiring") == (
        "CVs are ranked and candidates are shortlisted by AI for hiring")
    assert to_passive("A school exam system also infers student emotions") == (
        "Student emotions are also inferred by a school exam system")
    assert to_passive("A hiring assistant ranks applicants and chats directly with candidates") is None
    assert substitute_all("ranks applicants and chats with candidates",
                          [("applicants", "candidates"), ("candidates", "applicants")]) == (
        "ranks candidates and chats with applicants")
    assert substitute_all("uses a third party model", [("third party", "external")]) == "uses an external model"
    assert ("trailing phrase fronted", "For hiring, AI ranks CVs") in reorderings("AI ranks CVs for hiring")


def test_same_period_dates_never_cross_a_legal_date() -> None:
    marks = [date(2026, 8, 2), date(2026, 12, 2), date(2027, 12, 2)]
    shifted = same_period_dates(date(2026, 12, 11), marks)
    assert shifted and all(date(2026, 12, 2) <= date.fromisoformat(day) < date(2027, 12, 2) for day in shifted)
    assert period_of(date(2026, 12, 2), marks) == (date(2026, 12, 2), date(2027, 12, 2))


@pytest.mark.slow
def test_generator_reproduces_the_pinned_set() -> None:
    from scripts.metamorphic_variants import generate, manifest

    info = manifest(generate())
    assert (info["sha256"], info["variants"], info["families"]) == (
        MANIFEST["sha256"], MANIFEST["variants"], MANIFEST["families"])
    assert re.fullmatch(r"[0-9a-f]{64}", info["sha256"])
