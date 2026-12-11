"""Score plain LLM answers (no tools) on the 30 eval cases and compare them with ActPath.

Usage:
    python -m scripts.score_llm_baseline            # writes the .json, the .md report and the web copy
    python -m scripts.score_llm_baseline --print    # print per-run totals only

Answers are read from ``submission/llm_baseline/respostes_<model>_<run>.json``. ActPath's per-case
results come from the same checks ``scripts/run_eval.py`` publishes (30/30). The statistics are an
exact two-sided McNemar test per model run (binomial on the discordant cases, no continuity
approximation) and a weighted 0-100 score; both are defined below and in the report.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "eval_traps.json"
CASES: list[dict[str, Any]] = json.loads(CASES_PATH.read_text(encoding="utf-8"))
ANSWERS_DIR = ROOT / "submission" / "llm_baseline"
JSON_PATH = ROOT / "submission" / "llm_baseline.json"
REPORT_PATH = ROOT / "submission" / "llm_baseline.md"
WEB_JSON_PATH = ROOT / "web" / "public" / "llm_baseline.json"

ALPHA = 0.05
WEIGHTS = {"verdict": 25, "articles_strict": 20, "articles_lenient": 20, "date": 15, "traps": 20}
MODEL_NAMES = {
    "opus55": "Claude Opus 5.5",
    "sonnet55": "Claude Sonnet 5.5",
    "haiku55": "Claude Haiku 5.5",
    "gpt6astra": "ChatGPT 6 Astra",
}
RUN_DATE = "11 December 2026"
SCREENING_DATE = "10 December 2026"
CAVEATS = [
    "The 30 test cases and their expected answers were written by the ActPath author; ActPath is scored against the same expected answers, so the set favours the system it was written for.",
    "The set is small (30 cases, 17 of them traps). A p-value on 30 paired cases can only detect large differences, and none of these numbers generalise beyond this set.",
    "One run per model, except Claude Opus 5.5 (two runs). The two Opus runs differ, so a single run is a sample, not the model's fixed score.",
    "Some expected answers are debatable (for example whether a date applies under the Article 6(3) exception, or whether Article 53(1)(b) is a duty of the downstream user); this is why strict and lenient scores are both shown.",
]


# --- scoring ---------------------------------------------------------------------------------

def load_answers(path: Path) -> dict[str, dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        raise ValueError(f"no JSON array in {path}")
    return {item["id"]: item for item in json.loads(match.group(0))}


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def _lists(listed: str, provision: str) -> bool:
    """True when a listed provision is the given provision or one of its sub-provisions."""
    return listed == provision or listed.startswith(provision + "(")


def _has(articles: list[str], required: str, lenient: bool) -> bool:
    base = re.match(r"Article \d+", required)
    return any(required in a or (lenient and base is not None and a == base.group(0)) for a in articles)


def _forbidden_hit(articles: list[str], case: dict[str, Any]) -> bool:
    # A listed provision that is itself a required one (e.g. the downstream right in
    # Article 53(1)(b)) is not a hit on a broader forbidden entry (e.g. the provider duty "Article 53").
    required = case.get("required_articles", [])
    return any(
        _lists(a, f) and not any(_lists(a, r) for r in required)
        for f in case.get("forbidden_articles", [])
        for a in articles
    )


def case_results(answers: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-case booleans for one model run, in case order."""
    rows = []
    for index, case in enumerate(CASES, start=1):
        answer = answers.get(f"case_{index:02d}", {})
        articles = [_norm(item) for item in answer.get("articles", [])]
        forbidden = _forbidden_hit(articles, case)
        required = case.get("required_articles", [])
        expected_date = case.get("expected_date")
        verdict_ok = answer.get("verdict") == case["expected_verdict"]
        strict_ok = all(_has(articles, r, False) for r in required) and not forbidden
        lenient_ok = all(_has(articles, r, True) for r in required) and not forbidden
        date_strict = answer.get("key_date") == expected_date
        date_lenient = date_strict if expected_date else True
        all_strict = verdict_ok and strict_ok and date_strict
        rows.append({
            "id": f"case_{index:02d}", "trap": bool(case.get("trap")), "dated": bool(expected_date),
            "verdict": verdict_ok, "articles_strict": strict_ok, "articles_lenient": lenient_ok,
            "date": date_strict, "forbidden_listed": forbidden,
            "required_listed": {r: _has(articles, r, False) for r in required},
            "all_strict": all_strict, "all_lenient": verdict_ok and lenient_ok and date_lenient,
        })
    return rows


def totals(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "verdict": sum(r["verdict"] for r in rows),
        "articles_strict": sum(r["articles_strict"] for r in rows),
        "articles_lenient": sum(r["articles_lenient"] for r in rows),
        "date_dated": sum(r["date"] for r in rows if r["dated"]),
        "dated": sum(r["dated"] for r in rows),
        "all_strict": sum(r["all_strict"] for r in rows),
        "all_lenient": sum(r["all_lenient"] for r in rows),
        "traps": sum(r["trap"] for r in rows),
        "traps_fallen": sum(r["trap"] and not r["all_strict"] for r in rows),
        "forbidden_listed": sum(r["forbidden_listed"] for r in rows),
    }


def score(answers: dict[str, dict[str, Any]]) -> dict[str, int]:
    return totals(case_results(answers))


def consistency(first: dict[str, dict[str, Any]], second: dict[str, dict[str, Any]]) -> dict[str, int]:
    keys = sorted(first)

    def same(key: str, field: Any) -> bool:
        return bool(field(first[key]) == field(second.get(key, {})))

    return {
        "same_verdict": sum(same(k, lambda a: a.get("verdict")) for k in keys),
        "same_date": sum(same(k, lambda a: a.get("key_date")) for k in keys),
        "same_articles": sum(same(k, lambda a: sorted(a.get("articles", []))) for k in keys),
        "cases": len(keys),
    }


# --- statistics ------------------------------------------------------------------------------

def mcnemar_exact(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value: binomial test of min(b, c) out of b + c with p = 1/2."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n
    return min(1.0, 2 * tail)


def weighted_score(t: dict[str, int]) -> float:
    """0-100: verdict 25, articles strict 20, articles lenient 20, date 15, traps 20 (shares of cases)."""
    cases = len(CASES)
    value = (
        WEIGHTS["verdict"] * t["verdict"] / cases
        + WEIGHTS["articles_strict"] * t["articles_strict"] / cases
        + WEIGHTS["articles_lenient"] * t["articles_lenient"] / cases
        + WEIGHTS["date"] * (t["date_dated"] / t["dated"] if t["dated"] else 0)
        + WEIGHTS["traps"] * ((t["traps"] - t["traps_fallen"]) / t["traps"] if t["traps"] else 0)
    )
    return round(value, 1)


def compare(actpath: list[dict[str, Any]], model: list[dict[str, Any]], metric: str) -> dict[str, Any]:
    b = sum(a[metric] and not m[metric] for a, m in zip(actpath, model, strict=True))
    c = sum(m[metric] and not a[metric] for a, m in zip(actpath, model, strict=True))
    p = mcnemar_exact(b, c)
    return {"b": b, "c": c, "p": round(p, 6), "significant": p < ALPHA}


# --- ActPath per-case results ----------------------------------------------------------------

def actpath_case_results() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run ActPath on the 30 cases (slow: ~40 s).

    Returns the per-case results of the checks in scripts/run_eval.py (the published 30/30), and,
    as a sensitivity check, ActPath's listed duties scored with the model scorer above.
    """
    from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE, create_database
    from scripts.run_eval import _all_conclusion_articles, _case_result, _profile

    if not DEFAULT_DATABASE.exists():
        create_database(DEFAULT_SOURCE, DEFAULT_DATABASE)
    rows = []
    as_answers: dict[str, dict[str, Any]] = {}
    for index, case in enumerate(CASES, start=1):
        actual, result = _case_result(case, DEFAULT_DATABASE)
        expected_date = case.get("expected_date")
        verdict_ok = actual["verdict"] == case["expected_verdict"]
        date_ok = actual["date"] == expected_date
        rows.append({
            "id": f"case_{index:02d}", "trap": bool(case.get("trap")), "dated": bool(expected_date),
            "verdict": verdict_ok, "articles_strict": actual["articles_ok"], "articles_lenient": actual["articles_ok"],
            "date": date_ok, "forbidden_listed": False,
            "all_strict": verdict_ok and actual["articles_ok"] and date_ok,
            "all_lenient": verdict_ok and actual["articles_ok"] and (date_ok or not expected_date),
        })
        as_answers[f"case_{index:02d}"] = {
            "verdict": actual["verdict"], "key_date": actual["date"],
            "articles": sorted(_all_conclusion_articles(result, _profile(case))),
        }
    return rows, case_results(as_answers)


def keyword_baseline_verdicts() -> int:
    from actpath.eval.baseline import load_legal_nodes, predict
    from scripts.build_graph import DEFAULT_SOURCE

    nodes = load_legal_nodes(DEFAULT_SOURCE)
    return sum(predict(case["description"], nodes)["verdict"] == case["expected_verdict"] for case in CASES)


# --- report ----------------------------------------------------------------------------------

def _run_label(path: Path) -> tuple[str, str, int]:
    match = re.fullmatch(r"respostes_(.+)_(\d+)\.json", path.name)
    if not match:
        raise ValueError(f"unexpected answer file name {path.name}")
    return match.group(1), MODEL_NAMES.get(match.group(1), match.group(1)), int(match.group(2))


def answer_files() -> list[Path]:
    return sorted(ANSWERS_DIR.glob("respostes_*.json"))


def build(actpath_rows: list[dict[str, Any]], actpath_as_model: list[dict[str, Any]], keyword_verdicts: int,
          paths: list[Path] | None = None) -> dict[str, Any]:
    paths = paths if paths is not None else answer_files()
    labels = [_run_label(p) for p in paths]
    run_counts: dict[str, int] = {}
    for model, _, _ in labels:
        run_counts[model] = run_counts.get(model, 0) + 1
    loaded = {p.name: load_answers(p) for p in paths}
    actpath_totals = totals(actpath_rows)
    runs: list[dict[str, Any]] = []
    order = sorted(zip(paths, labels, strict=True), key=lambda item: (list(MODEL_NAMES).index(item[1][0])
                                                                     if item[1][0] in MODEL_NAMES else 99, item[1][2]))
    for path, (model, name, run) in order:
        rows = case_results(loaded[path.name])
        t = totals(rows)
        runs.append({
            "id": f"{model}_{run}", "file": f"submission/llm_baseline/{path.name}",
            "name": name if run_counts[model] == 1 else f"{name} (run {run})",
            "totals": t, "weighted_score": weighted_score(t),
            "mcnemar": {"strict": compare(actpath_rows, rows, "all_strict"),
                        "lenient": compare(actpath_rows, rows, "all_lenient")},
            "mcnemar_vs_actpath_listed_duties": {"strict": compare(actpath_as_model, rows, "all_strict"),
                                                 "lenient": compare(actpath_as_model, rows, "all_lenient")},
            "required_listed": _required_listed(rows),
        })
    consistency_rows: list[dict[str, Any]] = []
    for model, count in run_counts.items():
        if count > 1:
            files = sorted(p for p in paths if _run_label(p)[0] == model)
            consistency_rows.append({"model": MODEL_NAMES.get(model, model), "runs": [f.name for f in files[:2]],
                                     **consistency(loaded[files[0].name], loaded[files[1].name])})
    tests = [(r["name"], metric, r["mcnemar"][metric]["p"]) for r in runs for metric in ("strict", "lenient")]
    bonferroni = ALPHA / len(tests) if tests else ALPHA
    return {
        "source": "scripts/score_llm_baseline.py",
        "cases": len(CASES), "traps": actpath_totals["traps"], "dated_cases": actpath_totals["dated"],
        "run_date": RUN_DATE, "screening_date": SCREENING_DATE,
        "alpha": ALPHA,
        "weights": WEIGHTS,
        "weighted_formula": ("25*verdict/30 + 20*articles_strict/30 + 20*articles_lenient/30 "
                             "+ 15*dates_correct/25 + 20*(17 - traps_fallen)/17"),
        "mcnemar_definition": ("Exact two-sided McNemar test per run, paired by case over the 30 cases. "
                               "b = cases ActPath gets right and the model run gets wrong; c = the reverse. "
                               "p = min(1, 2 * sum_{k<=min(b,c)} C(b+c, k) / 2^(b+c))."),
        "metrics": {
            "strict": "verdict, required provisions (exact, e.g. Article 27(1)) with no forbidden provision, and key date all correct",
            "lenient": "as strict, but the whole article counts (Article 27 for Article 27(1)) and the date is only checked on the 25 dated cases",
        },
        "actpath": {"name": "ActPath (graph)", "totals": actpath_totals, "weighted_score": weighted_score(actpath_totals),
                    "per_case": [_per_case(r) for r in actpath_rows]},
        "actpath_listed_duties": {
            "description": ("ActPath's listed duties (obligations, selected prohibitions and the Article 53(1)(b) note) "
                            "scored with the same function as the model answers. run_eval also credits a required "
                            "provision that ActPath cites as a source for the case."),
            "totals": totals(actpath_as_model),
            "not_credited": [r["id"] for r in actpath_as_model if not r["all_strict"]],
            "per_case": [_per_case(r) for r in actpath_as_model],
        },
        "keyword_baseline": {"name": "Keyword baseline (no graph)", "verdict": keyword_verdicts},
        "runs": runs,
        "consistency": consistency_rows,
        "multiple_comparisons": {
            "tests": len(tests), "bonferroni_alpha": round(bonferroni, 6),
            "significant_after_bonferroni": [f"{name} ({metric})" for name, metric, p in tests if p < bonferroni],
        },
        "caveats": CAVEATS,
    }


def _per_case(row: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in row.items() if key != "required_listed"}


def _required_listed(rows: list[dict[str, Any]]) -> dict[str, list[int]]:
    """For each required provision: [cases where this run listed it, cases that require it]."""
    out: dict[str, list[int]] = {}
    for row in rows:
        for provision, listed in row["required_listed"].items():
            hit, total = out.get(provision, [0, 0])
            out[provision] = [hit + int(listed), total + 1]
    return dict(sorted(out.items(), key=lambda item: _article_key(item[0])))


def _article_key(value: str) -> tuple[int, str]:
    match = re.match(r"Article (\d+)", value)
    return (int(match.group(1)) if match else 10_000, value)


def _p(value: float) -> str:
    return "1.000" if value >= 1 else (f"{value:.4f}" if value >= 0.0001 else "<0.0001")


def render_markdown(data: dict[str, Any]) -> str:
    cases, traps, dated = data["cases"], data["traps"], data["dated_cases"]
    a = data["actpath"]
    lines = [
        "# AI alone vs ActPath (LLM baseline)", "",
        f"**Question:** on our {cases} EU AI Act screening cases, how often does a general-purpose AI model, used on its own with no tools, return the expected verdict, provisions and date?", "",
        "> **Read this first.** The test set was written by us (the ActPath author) and is small: "
        f"{cases} cases, {traps} of them traps. ActPath is scored against the same expected answers it was built with. "
        "There is one run per model, except Claude Opus 5.5 (two runs). These are measured results on this set only, not a general ranking of the models.", "",
        "**Method**",
        f"- Same {cases} cases as `tests/eval_traps.json` ({traps} traps), given with their description and confirmed facts only; case names were removed because they hint at the answer.",
        "- Each model was asked in a fresh, temporary chat with web search and tools off, to return JSON: verdict, articles, key date, reason, confidence. "
        f"Prompt: `submission/llm_baseline/prompt.txt`. Raw answers: `submission/llm_baseline/respostes_*.json`. Screening date {data['screening_date']}.",
        "- Scored by `python -m scripts.score_llm_baseline` against the same expected answers ActPath is scored on (`expected_verdict`, `required_articles`, `forbidden_articles`, `expected_date`). "
        "ActPath's per-case results are the checks published by `scripts/run_eval.py`.",
        f"- **Strict** = the exact provision required (e.g. \"Article 27(1)\"). **Lenient** = the whole article also counts (e.g. \"Article 27\"), and the date is only checked on the {dated} cases that have one. "
        "Listing a forbidden provision (e.g. a provider duty for a deployer) fails the case in both; a listed provision that is itself required (e.g. Article 53(1)(b)) does not count as the broader forbidden entry (\"Article 53\").",
        f"- A trap is fallen when the case is not correct under the strict metric. Run on {data['run_date']}.", "",
        "## Results", "",
        "| System | Verdict | Articles (strict) | Articles (lenient) | Date (dated cases) | All three, strict | All three, lenient | Traps fallen | Weighted score (0-100) |",
        "|---|---|---|---|---|---|---|---|---|",
        _result_row(f"**{a['name']}**", a["totals"], a["weighted_score"], cases),
        *[_result_row(r["name"], r["totals"], r["weighted_score"], cases) for r in data["runs"]],
        f"| {data['keyword_baseline']['name']} | {data['keyword_baseline']['verdict']}/{cases} | - | - | - | - | - | - | - |", "",
        "**Weighted score.** " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in data["weights"].items())
        + f" points; each component is a share of cases: `{data['weighted_formula']}`. "
        "Verdict, articles and date use the per-component columns above; traps use the share of the "
        f"{traps} traps not fallen. The weights are our choice; the per-component columns are the primary result.", "",
        "## Is the difference larger than chance on this set? (exact McNemar test)", "",
        data["mcnemar_definition"].replace("b = ", "**b** = ").replace("c = ", "**c** = "), "",
        "| Model run | Strict: b | Strict: c | Strict: p | Lenient: b | Lenient: c | Lenient: p |",
        "|---|---|---|---|---|---|---|",
        *[_mcnemar_row(r) for r in data["runs"]], "",
    ]
    not_sig = _not_significant(data)
    mc = data["multiple_comparisons"]
    lines += [
        f"**Not significant at {data['alpha']}:** " + ("; ".join(not_sig) if not_sig else "none") + ". "
        "For these, the difference on this set is compatible with chance.",
        f"All other differences are significant at {data['alpha']} (marked *), one test at a time. "
        f"With {mc['tests']} tests, a Bonferroni-corrected threshold is {mc['bonferroni_alpha']:.4f}; at that threshold "
        + (f"these remain significant: {'; '.join(mc['significant_after_bonferroni'])}."
           if mc["significant_after_bonferroni"] else "none remain significant."),
        "With 30 cases and c = 0, the smallest possible p-value comes from b alone (p = 2 x 0.5^b), so b = 5 or fewer can never reach 0.05.", "",
        *_sensitivity(data),
        "## Provisions listed, per run", "",
        "Cases in which each run listed the required provision exactly (strict), out of the cases that require it.", "",
    ]
    provisions = list(data["runs"][0]["required_listed"]) if data["runs"] else []
    lines += [
        "| Required provision | " + " | ".join(r["name"] for r in data["runs"]) + " |",
        "|---|" + "---|" * len(data["runs"]),
        *[f"| {prov} | " + " | ".join(f"{r['required_listed'][prov][0]}/{r['required_listed'][prov][1]}" for r in data["runs"]) + " |"
          for prov in provisions], "",
        "Cases where a run listed a forbidden provision (for example a provider duty for a deployer, or Article 49(3) public registration for a private or border-control deployer): "
        + ", ".join(f"{r['name']} {r['totals']['forbidden_listed']}/{cases}" for r in data["runs"]) + ".", "",
    ]
    for c in data["consistency"]:
        lines += [
            f"**Run-to-run consistency ({c['model']}, same prompt, two fresh chats):** same verdict in {c['same_verdict']}/{c['cases']} cases, "
            f"same date in {c['same_date']}/{c['cases']}, identical article list in {c['same_articles']}/{c['cases']}. "
            "ActPath runs the same Cypher over the same file, so it returns the same answer on every run.", "",
        ]
    lines += [
        "## What this measures on this set", "",
        "- Verdict: every model run returned the expected verdict in "
        + _range([r["totals"]["verdict"] for r in data["runs"]]) + f"/{cases} cases; ActPath in {a['totals']['verdict']}/{cases}.",
        "- Provisions (strict): model runs listed all required provisions, with no forbidden one, in "
        + _range([r["totals"]["articles_strict"] for r in data["runs"]]) + f"/{cases} cases; ActPath in {a['totals']['articles_strict']}/{cases}. "
        "The per-provision table above shows where the runs differ from the expected answers.",
        *([f"- No model run listed {' or '.join(zero)} in any of the cases that require {'it' if len(zero) == 1 else 'them'} on this set."]
          if (zero := _never_listed(data["runs"])) else []),
        "- ActPath additionally cites a graph path for every claim it shows (808/808 in `submission/eval_results.md`); the model answers carry a short reason but no path to check.", "",
        "## Caveats", "",
        *[f"- {c}" for c in data["caveats"]], "",
        f"Model names are as displayed in each app on {data['run_date']}. Machine-readable numbers: `submission/llm_baseline.json`.", "",
    ]
    return "\n".join(lines)


def _never_listed(runs: list[dict[str, Any]]) -> list[str]:
    if not runs:
        return []
    return [prov for prov in runs[0]["required_listed"]
            if all(r["required_listed"][prov][0] == 0 for r in runs)]


def _sensitivity(data: dict[str, Any]) -> list[str]:
    s = data["actpath_listed_duties"]
    t = s["totals"]
    return [
        "**Sensitivity: ActPath scored exactly like the models.** `scripts/run_eval.py` credits a required provision when ActPath "
        "cites it as a source for the case. If instead only ActPath's listed duties go through the model scorer, ActPath is correct in "
        f"{t['all_strict']}/{data['cases']} cases (strict) and {t['all_lenient']}/{data['cases']} (lenient)"
        + (f"; not credited: {', '.join(s['not_credited'])}" if s["not_credited"] else "") + ". The tests then give:", "",
        "| Model run | Strict: b | Strict: c | Strict: p | Lenient: b | Lenient: c | Lenient: p |",
        "|---|---|---|---|---|---|---|",
        *[_mcnemar_row(r, "mcnemar_vs_actpath_listed_duties") for r in data["runs"]], "",
        f"Under this scoring, not significant at {data['alpha']}: "
        + ("; ".join(_not_significant(data, "mcnemar_vs_actpath_listed_duties")) or "none") + ".", "",
    ]


def _not_significant(data: dict[str, Any], key: str = "mcnemar") -> list[str]:
    return [f"{r['name']} ({metric}, b={r[key][metric]['b']}, c={r[key][metric]['c']}, p={_p(r[key][metric]['p'])})"
            for r in data["runs"] for metric in ("strict", "lenient") if not r[key][metric]["significant"]]


def _range(values: list[int]) -> str:
    if not values:
        return "0"
    low, high = min(values), max(values)
    return str(low) if low == high else f"{low}-{high}"


def _result_row(name: str, t: dict[str, int], weighted: float, cases: int) -> str:
    return (f"| {name} | {t['verdict']}/{cases} | {t['articles_strict']}/{cases} | {t['articles_lenient']}/{cases} | "
            f"{t['date_dated']}/{t['dated']} | {t['all_strict']}/{cases} | {t['all_lenient']}/{cases} | "
            f"{t['traps_fallen']}/{t['traps']} | {weighted:.1f} |")


def _mcnemar_row(run: dict[str, Any], key: str = "mcnemar") -> str:
    cells = []
    for metric in ("strict", "lenient"):
        m = run[key][metric]
        cells += [str(m["b"]), str(m["c"]), _p(m["p"]) + (" *" if m["significant"] else "")]
    return f"| {run['name']} | " + " | ".join(cells) + " |"


def write_outputs(data: dict[str, Any]) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    JSON_PATH.write_text(text, encoding="utf-8")
    WEB_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    WEB_JSON_PATH.write_text(text, encoding="utf-8")
    REPORT_PATH.write_text(render_markdown(data), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", type=Path, help="answer files (default: submission/llm_baseline/respostes_*.json)")
    parser.add_argument("--print", dest="print_only", action="store_true", help="print per-run totals; write nothing")
    args = parser.parse_args(argv)
    paths = args.paths or answer_files()
    if args.print_only:
        for path in paths:
            print(path.name, json.dumps(score(load_answers(path))))
        return 0
    actpath_rows, actpath_as_model = actpath_case_results()
    data = build(actpath_rows, actpath_as_model, keyword_baseline_verdicts(), paths)
    write_outputs(data)
    print(render_markdown(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
