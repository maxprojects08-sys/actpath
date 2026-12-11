"""Recompute the LLM-baseline statistics from the committed answer files and check the published numbers."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

from scripts import score_llm_baseline as slb

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads(slb.JSON_PATH.read_text(encoding="utf-8"))


def _rebuild() -> dict[str, Any]:
    # ActPath's per-case results are taken from the committed json here (running ActPath takes
    # ~40 s); the slow test below re-derives them from ActPath itself.
    return slb.build(
        DATA["actpath"]["per_case"],
        DATA["actpath_listed_duties"]["per_case"],
        slb.keyword_baseline_verdicts(),
    )


def test_mcnemar_exact_matches_hand_computed_binomial_values() -> None:
    assert slb.mcnemar_exact(0, 0) == 1.0
    assert slb.mcnemar_exact(3, 3) == 1.0
    assert slb.mcnemar_exact(5, 0) == pytest.approx(0.0625)
    assert slb.mcnemar_exact(0, 8) == pytest.approx(2 / 256)
    assert slb.mcnemar_exact(6, 1) == pytest.approx(2 * (1 + 7) / 128)
    # Symmetric, and agrees with the direct definition for every split of 12 discordant cases.
    for b in range(13):
        c = 12 - b
        direct = min(1.0, 2 * sum(math.comb(12, k) for k in range(min(b, c) + 1)) / 2**12)
        assert slb.mcnemar_exact(b, c) == pytest.approx(direct)
        assert slb.mcnemar_exact(b, c) == slb.mcnemar_exact(c, b)


def test_weighted_score_formula() -> None:
    perfect = {"verdict": 30, "articles_strict": 30, "articles_lenient": 30, "date_dated": 25, "dated": 25,
               "traps": 17, "traps_fallen": 0}
    assert slb.weighted_score(perfect) == 100.0
    assert sum(slb.WEIGHTS.values()) == 100
    half = {**perfect, "verdict": 15, "articles_strict": 0, "traps_fallen": 17}
    assert slb.weighted_score(half) == pytest.approx(round(12.5 + 0 + 20 + 15 + 0, 1))


def test_forbidden_broad_entry_does_not_hit_a_required_sub_provision() -> None:
    case = {"required_articles": ["Article 53(1)(b)"], "forbidden_articles": ["Article 53"]}
    assert not slb._forbidden_hit(["Article 53(1)(b)"], case)
    assert slb._forbidden_hit(["Article 53(1)"], case)
    assert slb._forbidden_hit(["Article 53"], case)


def test_committed_json_and_report_match_the_answer_files() -> None:
    rebuilt = _rebuild()
    assert rebuilt == DATA
    assert slb.render_markdown(rebuilt) == slb.REPORT_PATH.read_text(encoding="utf-8")
    assert slb.WEB_JSON_PATH.read_text(encoding="utf-8") == slb.JSON_PATH.read_text(encoding="utf-8")


def test_published_mcnemar_numbers() -> None:
    runs = {run["id"]: run for run in DATA["runs"]}
    assert set(runs) == {"opus55_1", "opus55_2", "sonnet55_1", "haiku55_1", "gpt6astra_1"}
    assert DATA["actpath"]["totals"]["all_strict"] == 30 and DATA["actpath"]["totals"]["traps_fallen"] == 0
    for run in runs.values():
        for metric in ("strict", "lenient"):
            m = run["mcnemar"][metric]
            assert m["c"] == 0  # ActPath is right on every case under its published checks
            assert m["b"] == 30 - run["totals"]["all_" + metric]
            assert m["p"] == round(slb.mcnemar_exact(m["b"], m["c"]), 6)
            assert m["significant"] == (slb.mcnemar_exact(m["b"], m["c"]) < 0.05)
    assert runs["sonnet55_1"]["mcnemar"]["lenient"] == {"b": 5, "c": 0, "p": 0.0625, "significant": False}
    report = slb.REPORT_PATH.read_text(encoding="utf-8")
    assert "Not significant at 0.05:** Claude Sonnet 5.5 (lenient, b=5, c=0, p=0.0625)" in report
    assert "written by us" in report and "small" in report and "one run per model" in report.casefold()


def test_report_avoids_unmeasured_wording() -> None:
    report = slb.REPORT_PATH.read_text(encoding="utf-8").casefold()
    for phrase in ("they miss", "get it wrong", "llms are wrong", "llms get", "not checkable", "not stable"):
        assert phrase not in report


@pytest.mark.slow
def test_actpath_per_case_results_match_committed_json() -> None:
    rows, as_model = slb.actpath_case_results()
    assert [slb._per_case(r) for r in rows] == DATA["actpath"]["per_case"]
    assert [slb._per_case(r) for r in as_model] == DATA["actpath_listed_duties"]["per_case"]
