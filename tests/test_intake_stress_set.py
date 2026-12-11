"""The 300-case intake stress set is well formed, and the failure analysis publishes the numbers its scripts printed."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASES: list[dict[str, Any]] = json.loads((ROOT / "tests" / "intake_stress_300.json").read_text(encoding="utf-8"))["cases"]
DEV: list[dict[str, Any]] = json.loads((ROOT / "tests" / "intake_dev_200.json").read_text(encoding="utf-8"))["cases"]
SCORE: dict[str, Any] = json.loads((ROOT / "submission" / "intake_stress_score.json").read_text(encoding="utf-8"))
ANALYSIS: dict[str, Any] = json.loads((ROOT / "submission" / "intake_stress_analysis.json").read_text(encoding="utf-8"))
REPORT = (ROOT / "submission" / "intake_failure_analysis.md").read_text(encoding="utf-8")

ANNEX_III = {"1(a)", "1(b)", "1(c)", "2", "3(a)", "3(b)", "3(c)", "3(d)", "4(a)", "4(b)", "5(a)", "5(b)", "5(c)", "5(d)",
             "6(a)", "6(b)", "6(c)", "6(d)", "6(e)", "7(a)", "7(b)", "7(c)", "7(d)", "8(a)", "8(b)"}
ART5 = {"manipulation_or_deception", "exploitation_of_vulnerability", "social_scoring", "predictive_crime_risk", "untargeted_facial_scraping",
        "emotion_workplace_or_school", "sensitive_biometric_inference", "real_time_remote_biometric", "nonconsensual_intimate_material",
        "child_sexual_abuse_material_generation"}
KEYS = {"annex_iii", "art5", "art50", "gpai", "annex_i", "minimal"}


def test_stress_set_shape_and_coverage() -> None:
    assert len(CASES) == 300
    assert len({case["id"] for case in CASES}) == 300
    assert len({case["text"] for case in CASES}) == 300
    assert not {case["text"].casefold() for case in CASES} & {case["text"].casefold() for case in DEV}
    for case in CASES:
        assert set(case["expected"]) == KEYS, case["id"]
        assert set(case["expected"]["annex_iii"]) <= ANNEX_III, case["id"]
        assert set(case["expected"]["art5"]) <= ART5, case["id"]
        assert any(case["expected"][key] for key in KEYS), case["id"]
        if case["expected"]["minimal"]:
            assert not any(case["expected"][key] for key in KEYS - {"minimal"}), case["id"]
    assert {point for case in CASES for point in case["expected"]["annex_iii"]} == ANNEX_III
    assert {code for case in CASES for code in case["expected"]["art5"]} == ART5
    assert sum(bool(case.get("ambiguous")) for case in CASES) <= 20
    assert sum(bool(case.get("lookalike")) for case in CASES) == 30
    assert len({case["persona"] for case in CASES}) == 14


def test_report_numbers_match_the_committed_outputs() -> None:
    o = SCORE["overall"]
    assert f"**{o['understood']}/{o['total']} ({o['pct']}%)**" in REPORT
    labels = {"art5": "Article 5", "annex_iii": "Annex III", "annex_i": "Annex I", "gpai": "GPAI", "art50": "Article 50", "minimal": "Minimal"}
    for key, label in labels.items():
        r = SCORE["by_category"][key]
        assert f"| {label} | {r['understood']}/{r['total']} ({r['pct']}%) |" in REPORT
    la = SCORE["lookalikes"]
    assert f"| Look-alikes | {la['understood']}/{la['total']}; false PROHIBITED on look-alikes: {SCORE['lookalike_false_prohibited']} |" in REPORT
    w = SCORE["wrong_confident"]
    assert f"false PROHIBITED {w['false_prohibited']}, false high-risk use {w['false_high_risk']}, wrong use {w['wrong_point']}" in REPORT
    assert ANALYSIS["understood"] == o["understood"] and ANALYSIS["total"] == o["total"]
    assert f"## Root causes of the {ANALYSIS['failures']} failures" in REPORT
    names = {"false_positive": "false positive", "typo": "typo (understood once spelling is fixed)",
             "topic_not_mapped": "topic found but not mapped to a point", "vector_threshold_miss": "vector threshold miss (right point is nearest, below 0.72)",
             "missing_synonym": "missing synonym or concept (a word swap fixes it)", "indirect_phrasing": "indirect phrasing (needs a pattern, not a word)"}
    for cause, name in names.items():
        assert f"| {name} | {ANALYSIS['primary_cause'][cause]} | {ANALYSIS['any_cause'][cause]} |" in REPORT
    for row in ANALYSIS["vector_top1"]:
        assert f"| {row['threshold']:.2f} | {row['top1_right']} | {row['top1_wrong']} |" in REPORT
    assert f"the highest nearest-point score on any of the 300 cases is {ANALYSIS['vector_max_score']}" in REPORT
    personas = {"parent": "parent", "phone": "phone", "nonnative": "non-native", "teacher": "teacher", "teen": "teen", "police_it": "police IT",
                "rambling": "rambling", "city": "city", "founder": "founder", "marketing": "marketing", "oneliner": "one-liner", "hospital": "hospital",
                "hr": "HR", "bank": "bank"}
    for key, label in personas.items():
        r = ANALYSIS["by_persona"][key]
        assert re.search(rf"\b{re.escape(label)} {r['understood']}/{r['total']}\b", REPORT), key
