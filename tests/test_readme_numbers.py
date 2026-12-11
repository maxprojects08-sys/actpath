"""The numbers published in README.md and submission/*.md must equal what the evaluators produce.

Two layers:
- fast tests compare the published text with the committed evaluator outputs
  (submission/eval_results.md, heldout_eval.md/.json, commission_examples.md, llm_baseline.json)
  and with the size of the committed case files;
- slow tests rerun the evaluators in-process and compare with those committed outputs, so a
  stale report fails too.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "submission"
README = (ROOT / "README.md").read_text(encoding="utf-8")
DEVPOST = (SUBMISSION / "DEVPOST_FINAL.md").read_text(encoding="utf-8")
JUDGE_QA = (SUBMISSION / "JUDGE_QA.md").read_text(encoding="utf-8")
CHECKLIST = (SUBMISSION / "FRIDAY_CHECKLIST.md").read_text(encoding="utf-8")
EVAL_REPORT = (SUBMISSION / "eval_results.md").read_text(encoding="utf-8")
HELDOUT_REPORT = (SUBMISSION / "heldout_eval.md").read_text(encoding="utf-8")
HELDOUT_JSON: dict[str, Any] = json.loads((SUBMISSION / "heldout_eval.json").read_text(encoding="utf-8"))
COMMISSION_REPORT = (SUBMISSION / "commission_examples.md").read_text(encoding="utf-8")
LLM: dict[str, Any] = json.loads((SUBMISSION / "llm_baseline.json").read_text(encoding="utf-8"))

Fraction = tuple[int, int]


def _fraction(text: str) -> Fraction:
    match = re.search(r"(\d+)/(\d+)", text)
    assert match, f"no N/M number in {text!r}"
    return int(match.group(1)), int(match.group(2))


def _row(text: str, label: str) -> list[str]:
    """Cells of the markdown table row whose first cell starts with ``label``."""
    for line in text.splitlines():
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and cells[0].startswith(label):
                return cells
    raise AssertionError(f"no table row starting with {label!r}")


def _published(text: str, label: str) -> Fraction:
    return _fraction(_row(text, label)[1])


def _line(text: str, pattern: str) -> Fraction:
    match = re.search(pattern, text)
    assert match, f"pattern {pattern!r} not found"
    return int(match.group(1)), int(match.group(2))


# --- committed evaluator outputs (the truth for the fast layer) ------------------------------

def _eval_truth() -> dict[str, Fraction]:
    actpath = _row(EVAL_REPORT, "ActPath (Relate)")
    keyword = _row(EVAL_REPORT, "Keyword JSON baseline")
    return {
        "verdicts": _fraction(actpath[1]),
        "claims": _fraction(actpath[5]),
        "traps": _fraction(actpath[4]),
        "keyword": _fraction(keyword[1]),
        "parity": _line(EVAL_REPORT, r"Parity: [\d.]+% \((\d+)/(\d+)\)"),
    }


def _heldout_truth() -> dict[str, Any]:
    cases = HELDOUT_JSON["cases"]
    return {
        "before": (HELDOUT_JSON["verdict_match_before_questions"], cases),
        "after": (HELDOUT_JSON["verdict_match_after_questions"], cases),
        "questions": HELDOUT_JSON["questions_asked"],
        "unresolved": HELDOUT_JSON["unresolved_after_questions"],
        "wrong_after": cases - HELDOUT_JSON["verdict_match_after_questions"] - HELDOUT_JSON["unresolved_after_questions"],
        "points": _line(HELDOUT_REPORT, r"Exact Annex III point-set match, non-low-confidence: (\d+)/(\d+)"),
        "practices": _line(HELDOUT_REPORT, r"Exact Article 5 practice-set match, non-low-confidence: (\d+)/(\d+)"),
        "before_md": _line(HELDOUT_REPORT, r"Exact verdict match, all cases \(unresolved counts as a miss\): (\d+)/(\d+)"),
        "after_md": _line(HELDOUT_REPORT, r"Exact verdict match after answering questions from the case text: (\d+)/(\d+)"),
    }


def _commission_truth() -> Fraction:
    return _line(COMMISSION_REPORT, r"Reproduced: (\d+)/(\d+)")


def _pct(fraction: Fraction) -> str:
    value = 100 * fraction[0] / fraction[1]
    return f"{value:.1f}%" if value != 100 else "100%"


# --- fast: published text == committed outputs ----------------------------------------------

def test_readme_headline_table() -> None:
    truth = _eval_truth()
    held = _heldout_truth()
    assert _published(README, "Verdicts correct (authored set)") == truth["verdicts"]
    assert _published(README, "Claims backed by a re-checked graph path") == truth["claims"]
    assert _published(README, "Legal traps fallen into") == truth["traps"]
    assert _published(README, "Parity with an independent Python engine") == truth["parity"]
    assert _published(README, "Commission guidance examples") == _commission_truth()
    before = _row(README, "Held-out descriptions written by another model")[1]
    assert _fraction(before) == held["before"]
    after = _row(README, "Same 30 descriptions, measured as the app is used")[1]
    assert _fraction(after) == held["after"]
    assert re.search(rf"after {held['questions']} questions\b", after), after
    assert f"{held['unresolved']} still unresolved" in after and f"{held['wrong_after']} wrong" in after


def test_readme_evaluation_table() -> None:
    truth = _eval_truth()
    held = _heldout_truth()
    expected = {
        "ActPath 30-case evaluation": truth["verdicts"],
        "ActPath graph-backed claims": truth["claims"],
        "Qwen held-out verdicts": held["before"],
        "Qwen held-out Annex III point sets": held["points"],
        "Qwen held-out Article 5 practice sets": held["practices"],
        "Keyword JSON baseline verdicts": truth["keyword"],
        "Independent JSON rule engine parity": truth["parity"],
    }
    for label, fraction in expected.items():
        cells = _row(README, label)
        assert _fraction(cells[1]) == fraction, label
        assert cells[2].startswith(_pct(fraction)), (label, cells[2])
    natural = json.loads((ROOT / "tests" / "natural_language_cases.json").read_text(encoding="utf-8"))
    assert _published(README, "Natural-language descriptions, no API key") == (len(natural), len(natural))
    heldout_points = json.loads((ROOT / "tests" / "heldout_cases.json").read_text(encoding="utf-8"))
    assert _published(README, "Held-out point and prohibited-practice suggestions") == (len(heldout_points), len(heldout_points))


def test_readme_prose_numbers() -> None:
    truth = _eval_truth()
    claims = "{}/{}".format(*truth["claims"])
    parity = "{}/{}".format(*truth["parity"])
    assert f"**Graph evidence:** {claims} claims have graph paths, and independent rule-engine parity is {parity}" in README
    assert "**Commission draft examples:** {}/{} broad readings reproduced".format(*_commission_truth()) in README
    assert "{}/{}".format(*_eval_truth()["traps"]) == "0/17"


def test_readme_llm_baseline_sentence() -> None:
    runs = LLM["runs"]
    verdicts = sorted(run["totals"]["verdict"] for run in runs)
    strict = sorted(run["totals"]["all_strict"] for run in runs)
    span = lambda values: str(values[0]) if values[0] == values[-1] else f"{values[0]}-{values[-1]}"  # noqa: E731
    sentence = (f"every run returned the expected verdict in {span(verdicts)}/{LLM['cases']} cases and all expected "
                f"verdicts, provisions and dates in {span(strict)}/{LLM['cases']} (strict) against ActPath's "
                f"{LLM['actpath']['totals']['all_strict']}/{LLM['cases']}")
    assert sentence in README
    # The baseline report's ActPath and keyword rows use the same numbers as run_eval.
    truth = _eval_truth()
    assert (LLM["actpath"]["totals"]["all_strict"], LLM["cases"]) == truth["verdicts"]
    assert (LLM["actpath"]["totals"]["traps_fallen"], LLM["traps"]) == truth["traps"]
    assert (LLM["keyword_baseline"]["verdict"], LLM["cases"]) == truth["keyword"]
    assert "({}/{} in `submission/eval_results.md`)".format(*truth["claims"]) in (SUBMISSION / "llm_baseline.md").read_text(encoding="utf-8")


def test_devpost_and_judge_notes() -> None:
    truth = _eval_truth()
    assert _published(DEVPOST, "Verdicts correct (authored set)") == truth["verdicts"]
    assert _published(DEVPOST, "Claims backed by a graph path") == truth["claims"]
    assert _published(DEVPOST, "Legal traps fallen into") == truth["traps"]
    assert _published(DEVPOST, "Parity with an independent Python engine") == truth["parity"]
    assert _published(DEVPOST, "Commission guidance examples") == _commission_truth()
    assert _published(DEVPOST, "Keyword baseline, verdicts") == truth["keyword"]
    assert _published(DEVPOST, "Held-out descriptions written by another model, exact Annex III point set") == _heldout_truth()["points"]
    commission = "{}/{}".format(*_commission_truth())
    assert f"Why {commission} on Commission examples" in JUDGE_QA
    assert "What is the {}/{} parity?".format(*truth["parity"]) in JUDGE_QA
    assert "La landing mostra {}/{}, {}/{}, {}".format(*truth["verdicts"], *truth["claims"], commission) in CHECKLIST


def test_heldout_markdown_and_json_agree() -> None:
    held = _heldout_truth()
    assert held["before_md"] == held["before"]
    assert held["after_md"] == held["after"]


def test_wasm_parity_number_hook() -> None:
    # TODO(wasm-parity): another agent will publish a browser/WASM parity number "N/N" in README.md
    # (a line or table row mentioning WASM). Once its producer exists, replace the self-consistency
    # check below with a comparison against that producer's committed output (or rerun it in a slow test).
    match = re.search(r"WASM[^\n]*?(?<![\d/])(\d{1,3})/(\d{1,3})(?![\d/])", README, re.IGNORECASE)
    if not match:
        pytest.skip("no WASM parity number published in README.md yet")
    numerator, denominator = int(match.group(1)), int(match.group(2))
    assert denominator > 0 and numerator <= denominator


def test_official_text_coverage_numbers() -> None:
    """README and judge-mode coverage numbers equal submission/coverage.json (python -m scripts.coverage_report)."""
    from scripts.coverage_report import web_summary

    coverage = json.loads((SUBMISSION / "coverage.json").read_text(encoding="utf-8"))
    kinds = coverage["kinds"]
    obligations = coverage["grounding"]["obligations"]
    line = next(text for text in README.splitlines() if text.startswith("Official text coverage"))
    for key, noun in (("articles", "articles"), ("paragraphs", "numbered paragraphs"), ("annexes", "annexes"),
                      ("recitals", "recitals"), ("annex_points", "annex points")):
        assert f"{kinds[key]['present']} of {kinds[key]['official']} {noun}" in line, key
    for key in ("articles", "paragraphs", "annexes", "recitals"):
        assert kinds[key]["wording_exact"] == kinds[key]["present"] == kinds[key]["official"], key
    assert (f"{obligations['grounded_in_official_text']}/{obligations['total']} "
            f"({obligations['grounded_in_paragraph_or_point']} to a paragraph, "
            f"{len(obligations['grounded_at_article_level_only'])} to the whole article they cite)") in line
    web = json.loads((ROOT / "web" / "public" / "coverage.json").read_text(encoding="utf-8"))
    assert web == web_summary(coverage)
    report = (SUBMISSION / "coverage.md").read_text(encoding="utf-8")
    for value in kinds.values():
        assert f"- {value['present']} of {value['official']} {value['kind']} present." in report
    assert coverage["paragraph_hashes"]["graph_list_sha256"] in report

# --- slow: rerun the evaluators and compare with the committed outputs ------------------------

@pytest.mark.slow
def test_run_eval_output_matches_committed_report() -> None:
    from scripts.build_graph import DEFAULT_DATABASE
    from scripts.run_eval import CASES_PATH, _evaluate

    _, metrics = _evaluate(json.loads(CASES_PATH.read_text(encoding="utf-8")), DEFAULT_DATABASE)
    truth = _eval_truth()
    assert (metrics["actpath_correct"], metrics["cases"]) == truth["verdicts"]
    assert (metrics["graph_proofs"], metrics["graph_claims"]) == truth["claims"]
    assert (metrics["traps_fallen"], metrics["traps"]) == truth["traps"]
    assert (metrics["baseline_verdict_correct"], metrics["cases"]) == truth["keyword"]
    parity = metrics["parity_rows"]
    assert (sum(r["verdict_ok"] and r["articles_ok"] and r["date_ok"] for r in parity), len(parity)) == truth["parity"]


@pytest.mark.slow
def test_heldout_nl_eval_output_matches_committed_report() -> None:
    from scripts.build_graph import DEFAULT_DATABASE
    from scripts.run_heldout_nl_eval import CASES_PATH, answered_summary, evaluate_cases, evaluate_with_answers, load_answers

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    before = evaluate_cases(cases, DEFAULT_DATABASE)
    summary = answered_summary(before, evaluate_with_answers(cases, load_answers(), DEFAULT_DATABASE))
    for key in ("cases", "verdict_match_before_questions", "verdict_match_after_questions", "questions_asked",
                "cases_with_questions", "unresolved_after_questions"):
        assert summary[key] == HELDOUT_JSON[key], key
    confident = [row for row in before if row["confidence"].casefold() != "low"]
    held = _heldout_truth()
    assert (sum(bool(r["point_match"]) for r in confident), len(confident)) == held["points"]
    assert (sum(bool(r["practice_match"]) for r in confident), len(confident)) == held["practices"]
    asked = sum(row["actual_verdict"] == "NEEDS MORE FACTS" for row in before)
    wrong = len(before) - summary["verdict_match_before_questions"] - asked
    headline = _row(README, "Held-out descriptions written by another model")[1]
    assert f"({asked} ask a question instead, {wrong} wrong)" in headline


@pytest.mark.slow
def test_commission_examples_output_matches_committed_report(tmp_path: Path) -> None:
    from scripts.run_commission_examples import run

    content = run(tmp_path / "commission_examples.md")
    assert _line(content, r"Reproduced: (\d+)/(\d+)") == _commission_truth()


@pytest.mark.slow
def test_heldout_extraction_output_matches_readme(capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.run_heldout_eval import main

    assert main() == 0
    printed = capsys.readouterr().out
    assert _line(printed, r"Held-out point/practice detection: (\d+)/(\d+)") == _published(
        README, "Held-out point and prohibited-practice suggestions")
    assert "Incorrect confident detections: 0" in printed
