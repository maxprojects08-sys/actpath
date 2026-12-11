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
COMMISSION_EXTRA_REPORT = (SUBMISSION / "commission_extra.md").read_text(encoding="utf-8")
PARITY_WASM: dict[str, Any] = json.loads((SUBMISSION / "parity_wasm.json").read_text(encoding="utf-8"))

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
    from actpath.stats import with_ci

    claims_ci, parity_ci = with_ci(*truth["claims"]), with_ci(*truth["parity"])
    assert claims.startswith(claims_ci.split(" ")[0]) and parity_ci.startswith(parity)
    assert f"**Graph evidence:** {claims_ci} claims have graph paths, and independent rule-engine parity is {parity_ci}" in README
    assert "**Commission draft examples:** {} broad readings reproduced".format(with_ci(*_commission_truth())) in README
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


def _commission_extra_truth() -> dict[str, Fraction]:
    return {
        "screen": _line(COMMISSION_EXTRA_REPORT, r"Screen track: (\d+)/(\d+)"),
        "intake": _line(COMMISSION_EXTRA_REPORT, r"Intake track: (\d+)/(\d+)"),
        "prohibited": _line(COMMISSION_EXTRA_REPORT, r"Screen track, expected prohibited: (\d+)/(\d+)"),
    }


def _p_cell(p: float) -> str:
    """How the Devpost table rounds an exact McNemar p-value."""
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}".rstrip("0")


def test_devpost_and_judge_notes() -> None:
    truth = _eval_truth()
    held = _heldout_truth()
    assert _published(DEVPOST, "Verdicts correct, 30-case authored set") == truth["verdicts"]
    assert _published(DEVPOST, "Conclusion claims backed by a re-checked graph path") == truth["claims"]
    assert _published(DEVPOST, "Legal traps fallen into") == truth["traps"]
    assert _published(DEVPOST, "Parity with an independent pure-Python engine") == truth["parity"]
    assert _published(DEVPOST, "European Commission guidance examples") == _commission_truth()
    commission = "{}/{}".format(*_commission_truth())
    assert f"Why {commission} on Commission examples" in JUDGE_QA
    assert "What is the {}/{} parity?".format(*truth["parity"]) in JUDGE_QA
    assert "La landing mostra {}/{}, {}/{}, {}".format(*truth["verdicts"], *truth["claims"], commission) in CHECKLIST
    # Held-out rows and the Challenges sentence.
    before = _row(DEVPOST, "Held-out descriptions written by another model (Qwen)")[1]
    assert _fraction(before) == held["before"]
    asked = HELDOUT_JSON["cases_with_questions"]
    wrong_before = held["before"][1] - held["before"][0] - asked
    assert f"({asked} ask a question instead of guessing, {wrong_before} wrong)" in before
    after = _row(DEVPOST, "Same 30, answering the questions only from each case's own text")[1]
    assert _fraction(after) == held["after"]
    assert f"({held['unresolved']} still unresolved, {held['wrong_after']} wrong)" in after
    assert "verdict score before questions is low ({}/{})".format(*held["before"]) in DEVPOST


def test_devpost_new_rows() -> None:
    # Blind Commission prohibited-practice set.
    extra = _commission_extra_truth()
    cell = _row(DEVPOST, "Blind Commission prohibited-practice examples")[1]
    assert "{}/{} on the structured screen".format(*extra["screen"]) in cell
    assert "{}/{} expected prohibitions caught".format(*extra["prohibited"]) in cell
    assert "{}/{} from the raw text".format(*extra["intake"]) in cell
    assert f"({extra['screen'][1]}, written down before the first run)" in _row(DEVPOST, "Blind Commission")[0]
    # Native vs WASM parity, from the committed parity_wasm output.
    wasm = (PARITY_WASM["identical"], PARITY_WASM["total"])
    assert _published(DEVPOST, "Same Cypher, native Relate vs Relate WASM") == wasm
    assert "{}/{} queries identical to native Relate".format(*wasm) in DEVPOST
    assert "[OPTIONAL]" not in DEVPOST and "X/X" not in DEVPOST
    # Everyday topics named by the intake.
    from actpath.extraction import TOPICS

    assert f"names {len(TOPICS)} everyday uses" in DEVPOST


def test_devpost_llm_table() -> None:
    assert _row(DEVPOST, "ActPath")[1:4] == ["{}/{}".format(LLM["actpath"]["totals"]["verdict"], LLM["cases"]),
                                            "{}/{}".format(LLM["actpath"]["totals"]["all_strict"], LLM["cases"]),
                                            str(LLM["actpath"]["totals"]["traps_fallen"])]
    labels = {"Claude Opus 5.5 (run 1)": "Claude Opus 5.5 (run 1)", "Claude Opus 5.5 (run 2)": "Claude Opus 5.5 (run 2",
              "Claude Sonnet 5.5": "Claude Sonnet 5.5", "Claude Haiku 5.5": "Claude Haiku 5.5",
              "ChatGPT 6 Astra": "ChatGPT 6 Astra"}
    for run in LLM["runs"]:
        cells = _row(DEVPOST, labels[run["name"]])
        totals = run["totals"]
        assert cells[1] == "{}/{}".format(totals["verdict"], LLM["cases"]), run["name"]
        assert cells[2] == "{}/{}".format(totals["all_strict"], LLM["cases"]), run["name"]
        assert cells[3] == str(totals["traps_fallen"]), run["name"]
        assert cells[4] == _p_cell(run["mcnemar"]["strict"]["p"]), run["name"]
    # Prose under the table.
    consistency = LLM["consistency"][0]
    assert f"different article lists on {consistency['cases'] - consistency['same_articles']} of {consistency['cases']} cases" in DEVPOST
    not_significant = [(run, test) for run in LLM["runs"] for test in ("strict", "lenient")
                       if not run["mcnemar"][test]["significant"]]
    assert len(not_significant) == 1
    run, test = not_significant[0]
    assert run["name"] == "Claude Sonnet 5.5" and test == "lenient"
    p = run["mcnemar"]["lenient"]["p"]
    assert f"(Sonnet {run['totals']['all_lenient']}/{LLM['cases']}, p = {p:.2f}, the only gap not significant at 0.05)" in DEVPOST
    multiple = LLM["multiple_comparisons"]
    assert (f"Bonferroni correction for the {multiple['tests']} tests, "
            f"{len(multiple['significant_after_bonferroni'])} of them stay significant") in DEVPOST
    listed = LLM["actpath_listed_duties"]["totals"]
    assert f"(listed duties only) it gets {listed['all_strict']}/{LLM['cases']}" in DEVPOST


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

def test_coverage_wording_separates_full_text_from_point_nodes() -> None:
    """'Identical full text' and 'annex points as their own nodes' are two measures, both from coverage.json."""
    from scripts.coverage_report import reading_lines

    coverage = json.loads((SUBMISSION / "coverage.json").read_text(encoding="utf-8"))
    annexes, points = coverage["kinds"]["annexes"], coverage["kinds"]["annex_points"]
    # "Identical" is backed by the script's exact comparison, not only by presence.
    assert annexes["wording_exact"] == annexes["present"] == annexes["official"] == 14
    assert not annexes["wording_mismatches"] and "whitespace runs collapsed" in coverage["normalisation"]
    assert (points["present"], points["official"], points["present_in_annex_text"]) == (125, 187, 187)
    line = next(text for text in README.splitlines() if text.startswith("Official text coverage"))
    assert "**Full text, identical to the official text:**" in line
    assert f"**Annex points as their own nodes:** {points['present']} of {points['official']} annex points" in line
    assert f"the wording of {points['present_in_annex_text']} of {points['official']} official annex points" in line
    assert f"the {points['official'] - points['present']} not split out" in line
    report = (SUBMISSION / "coverage.md").read_text(encoding="utf-8")
    assert "\n".join(reading_lines(coverage)) in report
    assert f"Annex points not split out as their own nodes ({len(points['missing'])})" in report
    assert "Annex points missing" not in report
    assert (f"Full text, identical to the official text: {annexes['wording_exact']}/{annexes['official']} annexes"
            in DEVPOST)
    assert (f"Annex points as their own nodes: {points['present']}/{points['official']}; the wording of all "
            f"{points['present_in_annex_text']} is inside the full annex text") in DEVPOST
    panel = (ROOT / "web" / "components" / "judge" / "Coverage.tsx").read_text(encoding="utf-8")
    assert "present_in_annex_text" in panel and "Annexes with their full text, identical to the official text" in panel


# --- Wilson intervals and exhaustive parity ---------------------------------------------------

EXHAUSTIVE: dict[str, Any] = json.loads((SUBMISSION / "exhaustive_parity.json").read_text(encoding="utf-8"))
_CI = re.compile(r"(\d+)/(\d+)(?: [^\n|/()]{0,60}?)?\)?,? \(?95% CI ([\d.]+)–([\d.]+)%")


def test_wilson_interval_values() -> None:
    from actpath.stats import format_ci, wilson_interval, with_ci

    assert with_ci(30, 30) == "30/30 (95% CI 88.6–100%)"
    assert format_ci(0, 17) == "95% CI 0–18.4%"
    assert format_ci(22, 30) == "95% CI 55.6–85.8%"  # Wilson (0.5558, 0.8582)
    assert format_ci(9, 10) == "95% CI 59.6–98.2%"
    low, high = wilson_interval(5, 30)
    assert 0 < low < 5 / 30 < high < 1


@pytest.mark.parametrize("name", ["README.md", "submission/eval_results.md", "submission/DEVPOST_FINAL.md"])
def test_published_intervals_match_helper(name: str) -> None:
    from actpath.stats import format_ci

    text = (ROOT / name).read_text(encoding="utf-8")
    found = list(_CI.finditer(text))
    assert found, name
    # Every published interval sits next to its k/n (the explanatory note is the only other mention).
    assert len(found) == text.count("95% CI "), name
    for match in found:
        k, n = int(match.group(1)), int(match.group(2))
        expected = format_ci(k, n)
        assert f"95% CI {match.group(3)}–{match.group(4)}%" == expected, (name, match.group(0), expected)


def test_readme_result_tables_carry_intervals() -> None:
    from actpath.stats import INTERVAL_NOTE, format_ci

    labels = ["Verdicts correct (authored set)", "Claims backed by a re-checked graph path", "Legal traps fallen into",
              "Parity with an independent Python engine", "Commission guidance examples",
              "Held-out descriptions written by another model", "Same 30 descriptions, measured as the app is used",
              "Blind Commission prohibited-practice examples", "Same Cypher, native Relate vs Relate WASM",
              "ActPath 30-case evaluation", "ActPath graph-backed claims", "Qwen held-out verdicts",
              "Qwen held-out Annex III point sets", "Qwen held-out Article 5 practice sets",
              "Keyword JSON baseline verdicts", "Independent JSON rule engine parity", "Natural-language descriptions",
              "Held-out point and prohibited-practice suggestions"]
    for label in labels:
        cell = _row(README, label)[1]
        for k, n in re.findall(r"(?<![\d/])(\d+)/(\d+)(?![\d/])", cell):
            assert format_ci(int(k), int(n)) in cell, (label, cell)
    assert INTERVAL_NOTE in README and INTERVAL_NOTE in EVAL_REPORT and INTERVAL_NOTE in DEVPOST
    truth = _eval_truth()
    assert "Parity: 100.0% ({}/{}), {}".format(*truth["parity"], format_ci(*truth["parity"])) in EVAL_REPORT


def test_exhaustive_parity_numbers_match_json() -> None:
    """README, eval_results.md, Devpost, the report and judge-mode JSON all quote submission/exhaustive_parity.json."""
    total, matching = EXHAUSTIVE["profiles"], EXHAUSTIVE["matching"]
    fraction = f"{matching}/{total}"
    assert matching == total - len(EXHAUSTIVE["mismatches"])
    assert total == EXHAUSTIVE["all_combinations"] - EXHAUSTIVE["excluded_invalid"]
    assert _fraction(_row(README, "Exhaustive engine parity: every valid combination")[1]) == (matching, total)
    assert _fraction(_row(README, "Exhaustive engine parity (every valid input combination")[1]) == (matching, total)
    assert f"exhaustive parity over every valid input combination is {fraction}" in README
    assert f"Exhaustive parity: {fraction} profiles matching" in EVAL_REPORT
    assert _fraction(_row(DEVPOST, "Same parity over every valid combination")[1]) == (matching, total)
    report = (SUBMISSION / "exhaustive_parity.md").read_text(encoding="utf-8")
    assert f"**{fraction} profiles matching**" in report
    assert f"All combinations: {EXHAUSTIVE['all_combinations']}. Excluded as invalid: {EXHAUSTIVE['excluded_invalid']}." in report
    for field in ("verdict", "articles", "date"):
        assert f"| {field.capitalize()} | {EXHAUSTIVE['field_matching'][field]}/{total} |" in report
    # Before/after the reference-engine fix.
    before = json.loads((SUBMISSION / "exhaustive_parity_before_fix.json").read_text(encoding="utf-8"))
    assert before["profiles"] == total and before["matching"] < total
    assert f"**{before['matching']}/{before['profiles']}** profiles matching" in report
    assert f"({before['matching']}/{before['profiles']} before, {fraction} after" in README
    assert sum(pattern["profiles"] for pattern in before["mismatch_patterns"]) == total - before["matching"]
    web = json.loads((ROOT / "web" / "public" / "exhaustive_parity.json").read_text(encoding="utf-8"))
    for key in ("profiles", "matching", "field_matching", "all_combinations", "excluded_invalid", "graph_verdicts"):
        assert web[key] == EXHAUSTIVE[key], key
    assert web["before_fix"]["matching"] == before["matching"]


def test_temporal_eval_numbers_match_json() -> None:
    """README, eval_results.md, the report and judge-mode JSON all quote submission/temporal_eval.json."""
    temporal = json.loads((SUBMISSION / "temporal_eval.json").read_text(encoding="utf-8"))
    pairs = (temporal["pairs_matching"], temporal["pairs"])
    runs = "{}/{} runs".format(temporal["runs_matching"], temporal["runs"])
    assert pairs == (270, 270) and runs == "810/810 runs"
    cell = _row(README, "Temporal evaluation: duties active on")[1]
    assert cell == "{}/{} case-date pairs".format(*pairs)
    assert "Temporal evaluation" in _row(README, "Temporal evaluation")[0] and str(temporal["cases"]) in _row(README, "Temporal evaluation")[0]
    assert "{}/{} case-date pairs ({})".format(*pairs, runs) in README
    assert "Temporal evaluation: {}/{} case-date pairs matching".format(*pairs) in EVAL_REPORT
    assert f"; {runs})" in EVAL_REPORT
    report = (SUBMISSION / "temporal_eval.md").read_text(encoding="utf-8")
    assert "**{}/{} case-date pairs matching**".format(*pairs) in report and f"({runs} across" in report
    web = json.loads((ROOT / "web" / "public" / "temporal_eval.json").read_text(encoding="utf-8"))
    assert (web["pairs_matching"], web["pairs"]) == pairs and web["mismatch_count"] == len(temporal["mismatches"])


def test_prudence_numbers_match_outputs() -> None:
    """'ActPath asks instead of guessing' lines equal the counts in heldout_eval.json and commission_extra.md."""
    from actpath.stats import format_prudence, prudence

    before, after = HELDOUT_JSON["prudence_before_questions"], HELDOUT_JSON["prudence_after_answers"]
    assert (before["correct"], before["wrong"], before["asked"]) == (5, 1, 24)
    assert (after["correct"], after["wrong"], after["asked"]) == (22, 4, 4)
    cases = HELDOUT_JSON["cases"]
    # The same counts as the older headline numbers.
    assert before["correct"] == HELDOUT_JSON["verdict_match_before_questions"]
    assert before["asked"] == HELDOUT_JSON["cases_with_questions"]
    assert sum(before.values()) == sum(after.values()) == cases
    assert (after["correct"], after["asked"]) == (HELDOUT_JSON["verdict_match_after_questions"],
                                                  HELDOUT_JSON["unresolved_after_questions"])
    line_before = format_prudence(before["correct"], before["wrong"], before["asked"])
    line_after = format_prudence(after["correct"], after["wrong"], after["asked"], answered_label=f"of {cases}",
                                 asked_label="still asks")
    assert line_before == ("answered 6 without asking, 5/6 correct, precision 83.3% (95% CI 43.6–97.0%); "
                           "asked 24 times; wrong 1")
    assert round(float(prudence(5, 1, 24)["precision"]), 3) == 0.833
    for text in (HELDOUT_REPORT, README):
        assert line_before in text and line_after in text
    assert _row(README, "ActPath asks instead of guessing")[1] == line_before
    extra = _commission_extra_truth()
    for track, label in (("screen", "Screen track"), ("intake", "Intake track")):
        k, n = extra[track]
        line = format_prudence(k, n - k, 0)
        assert f"- {label}: {line}." in COMMISSION_EXTRA_REPORT, track
    assert format_prudence(extra["screen"][0], extra["screen"][1] - extra["screen"][0], 0) in README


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
    assert f"; {asked} ask a question instead, {wrong} wrong)" in headline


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


@pytest.mark.slow
def test_devpost_what_if_numbers() -> None:
    from fastapi.testclient import TestClient

    from api.index import app

    client = TestClient(app)
    response = client.post("/api/what-if", json={"demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True}})
    assert response.status_code == 200
    delta = response.json()["delta"]
    added, removed = len(delta["added_duties"]), len(delta["removed_duties"])
    assert f"{added} duties appear and {removed} exemption duties fall away" in DEVPOST
    assert f"its {added} duties apply" in DEVPOST
