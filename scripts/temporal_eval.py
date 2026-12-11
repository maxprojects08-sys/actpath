"""Temporal evaluation: the duties active on a date, Relate engine vs the independent reference engine.

Every case in ``tests/eval_traps.json`` and ``tests/golden_cases.json`` is screened on each as-of date
in ``AS_OF_DATES`` under three law-knowledge settings:

- ``as_of``: the law as known on the as-of date itself (``as_known_on`` = ``as_of``);
- ``known_before_omnibus``: the law as known the day before the Digital Omnibus (Regulation (EU)
  2026/1744) was recorded in the graph;
- ``known_after_omnibus``: the law as known on the day it was recorded.

The Omnibus day is read from ``data/ai_act.json``: the ``recorded_from`` of the ``LegalVersion`` whose
source cites Regulation (EU) 2026/1744.

For every run, two sets are compared:

- ACTUAL: ``actpath.audit.run_audit`` (Cypher over the Relate store, the path behind ``/api/screen``).
  Each listed obligation, Article 50 duty and selected Article 5 practice carries the status the app
  shows ("in force" or "not yet applicable" on the as-of date);
- EXPECTED: ``actpath.eval.reference_rules.duties`` (pure Python over ``data/ai_act.json``, no Relate,
  no Cypher), which lists the same kinds of duties and dates each one from the law in force on the
  as-of date as known on the as-known-on date.

A run matches when the ACTIVE duties, the NOT-YET-APPLICABLE duties and the undated duties are the same
sets in both engines. A case-date pair (case, as-of date) matches when all three knowledge settings match.

Usage: ``python -m scripts.temporal_eval [--workers N] [--no-write]``
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from actpath.audit_types import AuditProfile
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE

ROOT = Path(__file__).resolve().parents[1]
CASE_FILES = (("eval", ROOT / "tests" / "eval_traps.json"), ("golden", ROOT / "tests" / "golden_cases.json"))
JSON_PATH = ROOT / "submission" / "temporal_eval.json"
REPORT_PATH = ROOT / "submission" / "temporal_eval.md"
WEB_PATH = ROOT / "web" / "public" / "temporal_eval.json"

AS_OF_DATES = ("2025-01-15", "2025-03-01", "2025-09-01", "2026-09-01", "2027-12-03", "2028-08-03")
MODES = ("as_of", "known_before_omnibus", "known_after_omnibus")
STATUSES = ("active", "pending", "undated")
OMNIBUS = "2026/1744"


# --- inputs -----------------------------------------------------------------------------------

def omnibus_recorded(source: Path = DEFAULT_SOURCE) -> date:
    """The day the Digital Omnibus law version was recorded, read from the canonical JSON."""
    data = json.loads(source.read_text(encoding="utf-8"))
    days = [date.fromisoformat(node["recorded_from"]) for node in data["nodes"]
            if node.get("label") == "LegalVersion" and OMNIBUS in node.get("source", "")]
    if len(days) != 1:
        raise ValueError(f"expected one LegalVersion citing {OMNIBUS}, found {len(days)}")
    return days[0]


def known_on(mode: str, as_of: str, omnibus: date) -> str:
    if mode == "as_of":
        return as_of
    if mode == "known_before_omnibus":
        return (omnibus - timedelta(days=1)).isoformat()
    if mode == "known_after_omnibus":
        return omnibus.isoformat()
    raise ValueError(mode)


def load_cases() -> list[dict[str, Any]]:
    cases = []
    for prefix, path in CASE_FILES:
        for case in json.loads(path.read_text(encoding="utf-8")):
            cases.append({"id": f"{prefix}: {case['name']}", "name": case["name"],
                          "description": case.get("description", case["name"]), "profile": case["profile"]})
    return cases


def profile_for(case: dict[str, Any], as_of: str, known: str) -> AuditProfile:
    values = dict(case["profile"])
    for key in ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes"):
        if key in values:
            values[key] = tuple(values[key])
    profile = AuditProfile(case["name"], case["description"], case["description"], **values)
    return dataclasses.replace(profile, as_of_date=as_of, as_known_on=known)


def runs(cases: list[dict[str, Any]], omnibus: date) -> list[dict[str, Any]]:
    return [{"case": case["id"], "as_of": as_of, "mode": mode, "as_known_on": known_on(mode, as_of, omnibus),
             "_case": case}
            for case in cases for as_of in AS_OF_DATES for mode in MODES]


# --- the two engines --------------------------------------------------------------------------

def graph_sets(result: Any) -> dict[str, set[str]]:
    """ACTUAL: what the Relate engine lists, by the status the app shows on the as-of date."""
    items = [*result.obligations, *result.transparency_obligations,
             # The selected Article 5 practices (graph_audit's prohibitions carry their date node id).
             *[item for item in result.related_sources if item.get("label") == "ProhibitedPractice" and "date_id" in item]]
    sets: dict[str, set[str]] = {status: set() for status in STATUSES}
    for item in items:
        duty = str(item.get("obligation_id") or item["id"])
        status = item.get("applicability_status")
        sets["active" if status == "in force" else "pending" if status == "not yet applicable" else "undated"].add(duty)
    return sets


def reference_sets(profile: AuditProfile) -> dict[str, set[str]]:
    """EXPECTED: the independent reference engine's duties, by the date the law in force gives them."""
    from actpath.eval.reference_rules import duties

    day = date.fromisoformat(str(profile.as_of_date))
    sets: dict[str, set[str]] = {status: set() for status in STATUSES}
    for duty in duties(profile, DEFAULT_SOURCE):
        if duty.applies_from is None:
            sets["undated"].add(duty.id)
        else:
            sets["active" if duty.active_on(day) else "pending"].add(duty.id)
    return sets


def compare(run: dict[str, Any], result: Any) -> dict[str, Any]:
    profile = profile_for(run["_case"], run["as_of"], run["as_known_on"])
    actual, expected = graph_sets(result), reference_sets(profile)
    row = {key: value for key, value in run.items() if not key.startswith("_")}
    row["match"] = actual == expected
    row["active"] = sorted(actual["active"])
    row["pending"] = len(actual["pending"])
    if not row["match"]:
        row["differences"] = {
            status: {"only_relate": sorted(actual[status] - expected[status]),
                     "only_reference": sorted(expected[status] - actual[status])}
            for status in STATUSES if actual[status] != expected[status]
        }
    return row


def _check(chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from actpath.audit import run_audit

    rows = []
    for run in chunk:
        profile = profile_for(run["_case"], run["as_of"], run["as_known_on"])
        rows.append(compare(run, run_audit(profile, DEFAULT_DATABASE)))
    return rows


def evaluate(workers: int = 1, cases: list[dict[str, Any]] | None = None,
             dates: tuple[str, ...] = AS_OF_DATES) -> dict[str, Any]:
    from actpath.audit import run_audit

    omnibus = omnibus_recorded()
    selected = cases if cases is not None else load_cases()
    todo = [run for run in runs(selected, omnibus) if run["as_of"] in dates]
    started = time.perf_counter()
    if workers <= 1:
        rows = _check(todo)
    else:
        from scripts.exhaustive_parity import _init_worker

        run_audit(profile_for(selected[0], dates[0], dates[0]), DEFAULT_DATABASE)  # validate the store before spawning
        chunks = [todo[index:index + 30] for index in range(0, len(todo), 30)]
        context = multiprocessing.get_context("spawn")  # the native Relate engine's threads do not survive fork
        rows = []
        with ProcessPoolExecutor(max_workers=workers, mp_context=context, initializer=_init_worker,
                                 initargs=(True,)) as pool:
            for part in pool.map(_check, chunks):
                rows.extend(part)
    return summarise(rows, selected, omnibus, dates, time.perf_counter() - started, workers)


# --- summary and report -----------------------------------------------------------------------

def summarise(rows: list[dict[str, Any]], cases: list[dict[str, Any]], omnibus: date, dates: tuple[str, ...],
              seconds: float, workers: int) -> dict[str, Any]:
    pairs: dict[tuple[str, str], bool] = {}
    for row in rows:
        key = (row["case"], row["as_of"])
        pairs[key] = pairs.get(key, True) and row["match"]
    per_date = []
    for as_of in dates:
        date_rows = [row for row in rows if row["as_of"] == as_of]
        per_date.append({
            "as_of": as_of,
            "pairs": sum(1 for key in pairs if key[1] == as_of),
            "pairs_matching": sum(ok for key, ok in pairs.items() if key[1] == as_of),
            "runs_matching": {mode: sum(row["match"] for row in date_rows if row["mode"] == mode) for mode in MODES},
            "active_duties": {mode: sum(len(row["active"]) for row in date_rows if row["mode"] == mode)
                              for mode in MODES},
            "pending_duties": {mode: sum(row["pending"] for row in date_rows if row["mode"] == mode)
                               for mode in MODES},
        })
    return {
        "generated_by": "python -m scripts.temporal_eval",
        "cases": len(cases),
        "case_files": [str(path.relative_to(ROOT)) for _, path in CASE_FILES],
        "as_of_dates": list(dates),
        "omnibus": {"regulation": "Regulation (EU) 2026/1744", "recorded_from": omnibus.isoformat(),
                    "known_before": known_on("known_before_omnibus", "", omnibus),
                    "known_after": known_on("known_after_omnibus", "", omnibus)},
        "modes": list(MODES),
        "pairs": len(pairs),
        "pairs_matching": sum(pairs.values()),
        "runs": len(rows),
        "runs_matching": sum(row["match"] for row in rows),
        "per_date": per_date,
        "actual": "actpath.audit.run_audit (Relate, Cypher): obligations, Article 50 duties and selected Article 5 "
                  "practices with the status the app shows on the as-of date",
        "expected": "actpath.eval.reference_rules.duties (pure Python over data/ai_act.json, no Relate)",
        "match_rule": "active, not-yet-applicable and undated duty sets equal; a case-date pair matches when all "
                      "three knowledge settings match",
        "workers": workers,
        "seconds": round(seconds, 1),
        "mismatches": [row for row in rows if not row["match"]],
    }


def headline(summary: dict[str, Any]) -> str:
    return f"{summary['pairs_matching']}/{summary['pairs']} case-date pairs"


MODE_LABELS = {
    "as_of": "law as known on the as-of date",
    "known_before_omnibus": "law as known before the Omnibus",
    "known_after_omnibus": "law as known after the Omnibus",
}


def render_report(summary: dict[str, Any]) -> str:
    omnibus = summary["omnibus"]
    lines = [
        "# Temporal evaluation", "",
        f"**{headline(summary)} matching**: the duties active on each date in the Relate engine equal the duties "
        "the law in force that day gives them in the independent Python reference engine "
        f"({summary['runs_matching']}/{summary['runs']} runs across three law-knowledge settings).", "",
        f"Generated by `{summary['generated_by']}`. Legal information, not legal advice. Both engines encode the "
        "same reading of the modelled provisions, so agreement shows that the Relate engine's dates follow that "
        "reading on every date, not that the reading is right.", "",
        "## Method", "",
        f"- **Cases:** all {summary['cases']} cases in " + " and ".join(f"`{f}`" for f in summary["case_files"])
        + " (each case's own as-of and as-known-on dates are replaced by the ones below).",
        "- **As-of dates:** " + ", ".join(summary["as_of_dates"]) + ".",
        f"- **Law-knowledge settings** for each date: the law as known on the as-of date; as known on "
        f"{omnibus['known_before']} (the day before {omnibus['regulation']}, the Digital Omnibus, was recorded); "
        f"and as known on {omnibus['known_after']} (the day it was recorded). The Omnibus day is the "
        "`recorded_from` of the graph's `LegalVersion` that cites the regulation.",
        f"- **Actual:** {summary['actual']}.",
        f"- **Expected:** {summary['expected']}. Annex III and Annex I duties take the application date of their "
        "schedule in the law version valid on the as-of date and recorded by the as-known-on date; every other "
        "duty takes the date of its own `APPLIES_FROM` edge. A duty is active when that date is on or before the "
        "as-of date. Relate is never compared with itself.",
        f"- **Match:** {summary['match_rule']}.", "",
        "## Result per date", "",
        "| As of | Case-date pairs matching | Runs matching (as of / before Omnibus / after Omnibus) "
        "| Active duties, all cases (as of / before / after) |",
        "|---|---:|---|---|",
    ]
    for item in summary["per_date"]:
        runs_matching = " / ".join(str(item["runs_matching"][mode]) for mode in MODES)
        active = " / ".join(str(item["active_duties"][mode]) for mode in MODES)
        lines.append(f"| {item['as_of']} | {item['pairs_matching']}/{item['pairs']} | {runs_matching} | {active} |")
    lines += [
        f"| **All** | **{summary['pairs_matching']}/{summary['pairs']}** | "
        f"{summary['runs_matching']}/{summary['runs']} runs | |", "",
        "Active duties are summed over all cases from the Relate engine's output; they rise as the Article 5, "
        "Chapter V, Article 50 and high-risk dates pass, and on 2026-09-01 and 2027-12-03 they depend on whether "
        "the Omnibus is known (the Annex III date moves from 2 August 2026 to 2 December 2027, Annex I from "
        "2 August 2027 to 2 August 2028).", "",
        f"Run: {summary['workers']} worker processes, {summary['seconds']} s.", "",
        "## Mismatches", "",
    ]
    if not summary["mismatches"]:
        lines.append("None.")
    for row in summary["mismatches"]:
        parts = []
        for status, diff in row["differences"].items():
            if diff["only_relate"]:
                parts.append(f"{status} only in Relate: {', '.join(diff['only_relate'])}")
            if diff["only_reference"]:
                parts.append(f"{status} only in reference: {', '.join(diff['only_reference'])}")
        lines.append(f"- {row['case']} · {row['as_of']} · {MODE_LABELS[row['mode']]} "
                     f"(known on {row['as_known_on']}): {'; '.join(parts)}")
    lines += ["", "## Observations (both engines agree; not changed here)", "", *[f"- {o}" for o in OBSERVATIONS], ""]
    return "\n".join(lines)


OBSERVATIONS = [
    "Article 5 practices: a selected practice gives the PROHIBITED verdict on every date; before 2 February 2025 "
    "it is listed as not yet applicable, as the dates in the graph say. The verdict label itself does not change "
    "with the date (also noted in `submission/exhaustive_parity.md`).",
    "Article 4 AI literacy is dated 2 February 2025 in both engines. The graph records the Omnibus replacement of "
    "Article 4 (in force 27 July 2026) as a separate `AMENDED_FROM` date, and the node is marked `needs_review`; "
    "neither engine changes the duty's status on that date.",
]


def web_summary(summary: dict[str, Any]) -> dict[str, Any]:
    """Judge-mode copy: counts and definitions only."""
    keys = ("generated_by", "cases", "as_of_dates", "omnibus", "modes", "pairs", "pairs_matching", "runs",
            "runs_matching", "per_date", "actual", "expected", "match_rule")
    return {key: summary[key] for key in keys} | {"mismatch_count": len(summary["mismatches"])}


def write_outputs(summary: dict[str, Any]) -> None:
    JSON_PATH.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    REPORT_PATH.write_text(render_report(summary), encoding="utf-8")
    WEB_PATH.write_text(json.dumps(web_summary(summary), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--no-write", action="store_true", help="print the summary line only")
    args = parser.parse_args(argv)
    summary = evaluate(max(1, args.workers))
    if not args.no_write:
        write_outputs(summary)
    print(f"Temporal evaluation: {headline(summary)} matching "
          f"({summary['runs_matching']}/{summary['runs']} runs; {summary['seconds']} s)")
    return 0 if summary["pairs_matching"] == summary["pairs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
