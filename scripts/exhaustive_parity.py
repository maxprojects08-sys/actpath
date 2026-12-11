"""Exhaustive parity: the Cypher screening engine vs the independent Python reference engine.

Every valid combination of the input facts below is screened twice:

- by ``actpath.audit.run_audit`` (the Relate/Cypher path behind ``/api/screen`` and ``run_eval``), and
- by ``actpath.eval.reference_rules.evaluate`` (pure Python over ``data/ai_act.json``, no Relate),

and compared field by field with the same comparison ``run_eval`` uses for its 45-case parity
(``scripts.run_eval.parity_row``: verdict label, exact article set, key application date).

Dimensions (Annex III points and Article 5 practices are read from the Relate graph with Cypher):

- Annex III point: each ``AnnexIIIPoint.point_code``, plus "none";
- Article 5 practice: each ``ProhibitedPractice.intake_code``, plus "none";
- role: provider or deployer;
- public body (``deployer_is_public_body``): yes or no;
- profiling of natural persons (``profiles_natural_persons``): yes or no;
- Article 6(3) exception claimed: yes or no ("yes" = both Article 6(3) conditions confirmed, the
  narrow-procedural task, and a human final decision; the same facts as the authored eval case
  "Art 6(3) narrow procedural exception");
- as_of date: 2025-03-01, 2026-09-01, 2027-12-03, 2028-08-03 (``as_known_on`` = ``as_of``).

VALID combination: profiling and the Article 6(3) exception are facts about an Annex III use
(Article 6(3) only derogates from Article 6(2)/Annex III), so with Annex III point "none" both must
be "no". Every other combination is valid and screened; nothing else is dropped.

Speed: workers share nothing; each keeps one read-only Relate connection open for all its
profiles (``actpath.db.cached_reads``). The free-text hybrid retrieval inside ``run_audit`` uses the
same query text for every profile here, so by default each worker runs it once and reuses the
result (it only adds "related sources" and never decides verdict, articles or dates); pass
``--no-retrieval-cache`` to run it for every profile.

Usage: ``python -m scripts.exhaustive_parity [--workers N] [--no-retrieval-cache]``
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
import multiprocessing
import os
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.audit_types import AuditProfile
from scripts.build_graph import DEFAULT_DATABASE

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "submission" / "exhaustive_parity.json"
BEFORE_FIX_PATH = ROOT / "submission" / "exhaustive_parity_before_fix.json"
REPORT_PATH = ROOT / "submission" / "exhaustive_parity.md"
WEB_PATH = ROOT / "web" / "public" / "exhaustive_parity.json"

AS_OF_DATES = ("2025-03-01", "2026-09-01", "2027-12-03", "2028-08-03")
ROLES = ("provider", "deployer")
NONE = "none"
EXCEPTION_FACTS: dict[str, Any] = {
    "exception_no_significant_risk": True,
    "exception_no_material_influence": True,
    "exception_task_codes": ("narrow_procedural",),
    "human_final_decision": True,
}
VALIDITY_RULE = (
    "Profiling and the Article 6(3) exception are facts about an Annex III use (Article 6(3) only "
    "derogates from Article 6(2) and Annex III), so with no Annex III point both must be 'no'. "
    "Every other combination is valid and screened."
)
FIELDS = ("verdict", "articles", "date")

POINTS_QUERY = "MATCH (p:AnnexIIIPoint) RETURN p.point_code AS code ORDER BY code"
PRACTICES_QUERY = "MATCH (p:ProhibitedPractice) RETURN p.intake_code AS code ORDER BY code"


def graph_dimensions(database: Path = DEFAULT_DATABASE) -> tuple[list[str], list[str]]:
    """Annex III point codes and Article 5 intake codes, read from the Relate graph."""
    from actpath.db import read_connection

    with read_connection(database) as connection:
        points = [row["code"] for row in connection.execute(POINTS_QUERY).fetchall() if row["code"]]
        practices = [row["code"] for row in connection.execute(PRACTICES_QUERY).fetchall() if row["code"]]
    return sorted(set(points), key=_point_sort), sorted(set(practices))


def _point_sort(code: str) -> tuple[int, str]:
    head, _, tail = code.partition("(")
    return int(head), tail


def is_valid(point: str, profiling: bool, exception: bool) -> bool:
    """See VALIDITY_RULE."""
    return point != NONE or not (profiling or exception)


def combinations(points: list[str], practices: list[str]) -> list[dict[str, Any]]:
    """Every valid combination, in a stable order."""
    rows = []
    for point, practice, role, public, profiling, exception, as_of in itertools.product(
        [*points, NONE], [*practices, NONE], ROLES, (False, True), (False, True), (False, True), AS_OF_DATES,
    ):
        if is_valid(point, profiling, exception):
            rows.append({"point": point, "practice": practice, "role": role, "public_body": public,
                         "profiling": profiling, "exception": exception, "as_of": as_of})
    return rows


def all_combinations_count(points: list[str], practices: list[str]) -> int:
    return (len(points) + 1) * (len(practices) + 1) * len(ROLES) * 2 * 2 * 2 * len(AS_OF_DATES)


def profile_for(combo: dict[str, Any]) -> AuditProfile:
    extra: dict[str, Any] = dict(EXCEPTION_FACTS) if combo["exception"] else {}
    return AuditProfile(
        "Exhaustive parity profile", "Exhaustive parity profile", "Exhaustive parity profile",
        annex_iii_points=() if combo["point"] == NONE else (combo["point"],),
        possible_prohibited_practices=() if combo["practice"] == NONE else (combo["practice"],),
        role=combo["role"], deployer_is_public_body=combo["public_body"],
        profiles_natural_persons=combo["profiling"], as_of_date=combo["as_of"], **extra,
    )


def combo_id(combo: dict[str, Any]) -> str:
    return " · ".join([combo["point"], combo["practice"], combo["role"],
                     "public" if combo["public_body"] else "private",
                     "profiling" if combo["profiling"] else "no-profiling",
                     "6(3)" if combo["exception"] else "no-6(3)", combo["as_of"]])


# --- worker -----------------------------------------------------------------------------------

def _init_worker(cache_retrieval: bool) -> None:
    from actpath import audit
    from actpath.db import _CACHE_READS

    _CACHE_READS.set(True)  # keep one read-only connection open in this worker
    if cache_retrieval:
        original = audit.retrieve_legal_nodes

        @lru_cache(maxsize=16)
        def _cached(query: str, database: str, limit: int) -> list[dict[str, Any]]:
            return original(query, Path(database), limit)

        def retrieve(query: str, database: Path, limit: int = 5, **_: Any) -> list[dict[str, Any]]:
            return copy.deepcopy(_cached(query, str(database), limit))

        audit.retrieve_legal_nodes = retrieve  # type: ignore[assignment]


def _check(chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from actpath.audit import run_audit
    from scripts.run_eval import parity_row

    rows = []
    for combo in chunk:
        profile = profile_for(combo)
        row = parity_row(combo_id(combo), profile, run_audit(profile, DEFAULT_DATABASE))
        rows.append({**combo, **row})
    return rows


def run(workers: int, cache_retrieval: bool = True) -> dict[str, Any]:
    from actpath.audit import run_audit

    run_audit(profile_for({"point": NONE, "practice": NONE, "role": "provider", "public_body": False,
                           "profiling": False, "exception": False, "as_of": AS_OF_DATES[0]}),
              DEFAULT_DATABASE)  # builds/validates the canonical store once before forking
    points, practices = graph_dimensions()
    combos = combinations(points, practices)
    chunks = [combos[index:index + 200] for index in range(0, len(combos), 200)]
    started = time.perf_counter()
    rows: list[dict[str, Any]] = []
    # spawn, not fork: the parent has already used the native Relate engine, whose threads do not survive fork.
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context, initializer=_init_worker,
                             initargs=(cache_retrieval,)) as pool:
        for part in pool.map(_check, chunks):
            rows.extend(part)
    elapsed = time.perf_counter() - started
    return summarise(rows, points, practices, elapsed, workers, cache_retrieval)


# --- summary and report -----------------------------------------------------------------------

FIX_NOTE = {
    "commit_before_fix": "80b04b8",
    "summary": (
        "All mismatches before the fix were in the article set: profiles with an Article 5 practice, an "
        "Annex III point and a claimed Article 6(3) exception without profiling. The reference engine added "
        "the Article 6(3) duties (Articles 6(4) and 49(2)) on top of the prohibition; the Cypher engine does "
        "not open the Annex III branch at all once a practice is selected (graph_audit only requests the "
        "annex_iii schedule when no practice is selected), so it lists neither Annex III nor Article 6(3) duties."
    ),
    "root_cause": (
        "Reference-engine gap: reference_rules.evaluate already cleared the Annex III high-risk points when a "
        "practice was selected (\"prohibited takes precedence\") but did not clear the Article 6(3) exception "
        "points, so the exception duties leaked into prohibited results. The verdict and date were already "
        "equal in both engines."
    ),
    "fix": (
        "actpath/eval/reference_rules.py: the Article 6(3) exception is evaluated only when no Article 5 practice "
        "is selected, the same precedence the reference engine already applied to Annex III high-risk points. "
        "No graph data, Cypher query or legal conclusion of the product changed."
    ),
}

OBSERVATIONS = [
    "Shared behaviour, not a parity failure: for a deployer that claims the Article 6(3) exception, both engines "
    "list Articles 6(4) and 49(2), although the graph binds both duties (`article_6_4_assessment_record`, "
    "`article_49_2_exception_registration`) only to `role_provider`. Neither engine filters the exception duties "
    "by role. Agreement between the engines does not settle this; it needs a legal review, and is left unchanged "
    "here.",
    "Shared behaviour, not a parity failure: an Article 5 practice gives the PROHIBITED verdict on every as-of "
    "date, including dates before the practice applies (Article 5(1)(ba) and (bb) apply from 2 December 2026, "
    "so the 2025-03-01 and 2026-09-01 profiles are affected); both engines then show the practice's application "
    "date as the key date.",
]


def _ok(row: dict[str, Any]) -> bool:
    return bool(row["verdict_ok"] and row["articles_ok"] and row["date_ok"])


def _mismatch(row: dict[str, Any]) -> dict[str, Any]:
    entry: dict[str, Any] = {"case": row["case"], "fields": [f for f in FIELDS if not row[f"{f}_ok"]]}
    if not row["verdict_ok"]:
        entry.update(graph_verdict=row["graph_verdict"], reference_verdict=row["reference_verdict"])
    if not row["articles_ok"]:
        entry.update(only_graph=sorted(set(row["graph_articles"]) - set(row["reference_articles"])),
                     only_reference=sorted(set(row["reference_articles"]) - set(row["graph_articles"])))
    if not row["date_ok"]:
        entry.update(graph_date=row["graph_date"], reference_date=row["reference_date"])
    return entry


def _pattern(row: dict[str, Any]) -> tuple[Any, ...]:
    graph, reference = set(row["graph_articles"]), set(row["reference_articles"])
    fields = tuple(field for field in FIELDS if not row[f"{field}_ok"])
    return (fields, row["practice"] != NONE, row["point"] != NONE, row["role"], row["profiling"],
            row["exception"], row["graph_verdict"], row["reference_verdict"],
            tuple(sorted(reference - graph)), tuple(sorted(graph - reference)),
            row["graph_date"] if not row["date_ok"] else None, row["reference_date"] if not row["date_ok"] else None)


def mismatch_patterns(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group mismatching profiles by what differs and the facts that drive it."""
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        if not _ok(row):
            groups.setdefault(_pattern(row), []).append(row)
    patterns = []
    for key, members in sorted(groups.items(), key=lambda item: -len(item[1])):
        (fields, practice, point, role, profiling, exception, graph_verdict, reference_verdict,
         only_reference, only_graph, graph_date, reference_date) = key
        patterns.append({
            "profiles": len(members), "fields": list(fields),
            "facts": {"article_5_practice": practice, "annex_iii_point": point, "role": role,
                      "profiling": profiling, "article_6_3_exception": exception},
            "graph_verdict": graph_verdict, "reference_verdict": reference_verdict,
            "articles_only_in_reference": list(only_reference), "articles_only_in_graph": list(only_graph),
            "graph_date": graph_date, "reference_date": reference_date,
            "examples": [row["case"] for row in members[:3]],
        })
    return patterns


def summarise(rows: list[dict[str, Any]], points: list[str], practices: list[str], elapsed: float,
              workers: int, cache_retrieval: bool) -> dict[str, Any]:
    mismatches = [row for row in rows if not _ok(row)]
    verdicts = Counter(row["graph_verdict"] for row in rows)
    return {
        "profiles": len(rows),
        "matching": len(rows) - len(mismatches),
        "field_matching": {field: sum(bool(row[f"{field}_ok"]) for row in rows) for field in FIELDS},
        "all_combinations": all_combinations_count(points, practices),
        "excluded_invalid": all_combinations_count(points, practices) - len(rows),
        "validity_rule": VALIDITY_RULE,
        "dimensions": {
            "annex_iii_points": [*points, NONE], "article_5_practices": [*practices, NONE],
            "roles": list(ROLES), "public_body": [False, True], "profiling": [False, True],
            "article_6_3_exception": [False, True], "as_of_dates": list(AS_OF_DATES),
        },
        "exception_facts": {key: list(value) if isinstance(value, tuple) else value
                            for key, value in EXCEPTION_FACTS.items()},
        "graph_verdicts": dict(sorted(verdicts.items())),
        "comparison": "scripts.run_eval.parity_row: verdict label, exact article set, key application date",
        "retrieval_cached_per_worker": cache_retrieval,
        "workers": workers,
        "seconds": round(elapsed, 1),
        "mismatch_patterns": mismatch_patterns(rows),
        # One compact entry per mismatching profile: id, failing fields, and only what differs.
        "mismatches": [_mismatch(row) for row in mismatches],
    }


def _before_fix() -> dict[str, Any] | None:
    if not BEFORE_FIX_PATH.exists():
        return None
    before: dict[str, Any] = json.loads(BEFORE_FIX_PATH.read_text(encoding="utf-8"))
    return before


def _pattern_lines(patterns: list[dict[str, Any]]) -> list[str]:
    lines = ["| Profiles | Field | Facts | Cypher engine | Reference engine | Example |", "|---:|---|---|---|---|---|"]
    for pattern in patterns:
        facts = pattern["facts"]
        described = ", ".join([
            "Article 5 practice" if facts["article_5_practice"] else "no Article 5 practice",
            "Annex III point" if facts["annex_iii_point"] else "no Annex III point",
            str(facts["role"]), "profiling" if facts["profiling"] else "no profiling",
            "6(3) claimed" if facts["article_6_3_exception"] else "no 6(3) claim",
        ])
        graph = [pattern["graph_verdict"]] + (["+ " + ", ".join(pattern["articles_only_in_graph"])]
                                              if pattern["articles_only_in_graph"] else [])
        reference = [pattern["reference_verdict"]] + (["+ " + ", ".join(pattern["articles_only_in_reference"])]
                                                      if pattern["articles_only_in_reference"] else [])
        if "date" in pattern["fields"]:
            graph.append(f"date {pattern['graph_date']}")
            reference.append(f"date {pattern['reference_date']}")
        lines.append(f"| {pattern['profiles']} | {', '.join(pattern['fields'])} | {described} | {' '.join(graph)} | "
                     f"{' '.join(reference)} | {pattern['examples'][0]} |")
    return lines


def render_report(summary: dict[str, Any], before: dict[str, Any] | None) -> str:
    dims = summary["dimensions"]
    n, total = summary["matching"], summary["profiles"]
    lines = [
        "# Exhaustive engine parity", "",
        f"**{n}/{total} profiles matching** (verdict, exact article set and key application date) between the "
        "Cypher screening engine and the independent Python reference engine.", "",
        "Generated by `python -m scripts.exhaustive_parity`. Legal information, not legal advice. Both engines "
        "encode the same reading of the modelled provisions, so parity shows that the two implementations agree, "
        "not that the reading is right.", "",
        "## What is compared", "",
        "- **Cypher engine:** `actpath.audit.run_audit` over the canonical Relate store, the same path used by "
        "`/api/screen` and `python -m scripts.run_eval`.",
        "- **Reference engine:** `actpath.eval.reference_rules.evaluate`, pure Python over `data/ai_act.json`, "
        "no Relate and no Cypher.",
        f"- **Comparison:** `{summary['comparison'].split(':')[0]}`, the function `run_eval` uses for its 45-case "
        "parity: verdict label, exact article set, key application date.", "",
        "## Input facts", "",
        f"- Annex III point, read from the graph with Cypher: {len(dims['annex_iii_points']) - 1} points plus \"none\".",
        f"- Article 5 practice, read from the graph with Cypher: {len(dims['article_5_practices']) - 1} practices "
        "plus \"none\".",
        "- Role: provider or deployer.",
        "- Public body (`deployer_is_public_body`): yes or no.",
        "- Profiling of natural persons (`profiles_natural_persons`): yes or no.",
        "- Article 6(3) exception: yes or no. \"Yes\" means "
        + ", ".join(f"`{key}={value}`" for key, value in summary["exception_facts"].items())
        + " (the facts of the authored eval case \"Art 6(3) narrow procedural exception\").",
        "- As-of date: " + ", ".join(dims["as_of_dates"]) + " (law as known on the same date).", "",
        "## Valid combinations", "",
        summary["validity_rule"], "",
        f"All combinations: {summary['all_combinations']}. Excluded as invalid: {summary['excluded_invalid']}. "
        f"Screened: {total}. No other profile is dropped.", "",
        "## Result", "",
        "| Field | Profiles matching |", "|---|---:|",
        *[f"| {field.capitalize()} | {summary['field_matching'][field]}/{total} |" for field in FIELDS],
        f"| All three | {n}/{total} |", "",
        "Cypher-engine verdicts across the screened profiles: "
        + ", ".join(f"{label} {count}" for label, count in summary["graph_verdicts"].items()) + ".", "",
        f"Run: {summary['workers']} worker processes, one read-only Relate connection each, "
        f"{summary['seconds']} s. Hybrid retrieval cached per worker: "
        f"{'yes' if summary['retrieval_cached_per_worker'] else 'no'} (the query text is the same for every profile "
        "and it only adds related sources; `--no-retrieval-cache` runs it for every profile).", "",
        "## Mismatches", "",
    ]
    lines += _pattern_lines(summary["mismatch_patterns"]) if summary["mismatch_patterns"] else ["None."]
    lines.append("")
    if before:
        lines += [
            "## Before and after the reference-engine fix", "",
            f"- Before (commit `{FIX_NOTE['commit_before_fix']}`, `submission/exhaustive_parity_before_fix.json`): "
            f"**{before['matching']}/{before['profiles']}** profiles matching (verdict "
            f"{before['field_matching']['verdict']}/{before['profiles']}, articles "
            f"{before['field_matching']['articles']}/{before['profiles']}, date "
            f"{before['field_matching']['date']}/{before['profiles']}).",
            f"- After: **{n}/{total}**.", "",
            "Mismatches before the fix:", "",
            *_pattern_lines(before["mismatch_patterns"]), "",
            f"**What differed.** {FIX_NOTE['summary']}", "",
            f"**Root cause.** {FIX_NOTE['root_cause']}", "",
            f"**Fix.** {FIX_NOTE['fix']}", "",
        ]
    lines += ["## Observations (both engines agree)", "", *[f"- {item}" for item in OBSERVATIONS], ""]
    return "\n".join(lines)


def web_summary(summary: dict[str, Any], before: dict[str, Any] | None) -> dict[str, Any]:
    """Judge-mode copy: no per-profile list, only counts, definitions and mismatch patterns."""
    slim = {key: value for key, value in summary.items() if key != "mismatches"}
    if before:
        slim["before_fix"] = {"profiles": before["profiles"], "matching": before["matching"],
                              "field_matching": before["field_matching"],
                              "commit": FIX_NOTE["commit_before_fix"], **{k: v for k, v in FIX_NOTE.items()
                                                                          if k != "commit_before_fix"}}
    slim["observations"] = OBSERVATIONS
    return slim


def write_outputs(summary: dict[str, Any], json_path: Path = JSON_PATH, report: bool = True) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    head = json.dumps({k: v for k, v in summary.items() if k != "mismatches"}, indent=1, ensure_ascii=False)
    rows = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in summary["mismatches"])
    body = head[:-2] + ',\n "mismatches": [' + (f"\n{rows}\n ]" if rows else "]") + "\n}\n"
    json.loads(body)  # the hand-joined layout must stay valid JSON
    json_path.write_text(body, encoding="utf-8")
    if not report:
        return
    before = _before_fix()
    WEB_PATH.parent.mkdir(parents=True, exist_ok=True)
    WEB_PATH.write_text(json.dumps(web_summary(summary, before), indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    REPORT_PATH.write_text(render_report(summary, before), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--no-retrieval-cache", action="store_true")
    parser.add_argument("--no-write", action="store_true", help="print the summary line only")
    parser.add_argument("--json", type=Path, default=None,
                        help="write only this JSON (no report, no web copy); used for the before-fix snapshot")
    args = parser.parse_args(argv)
    summary = run(max(1, args.workers), cache_retrieval=not args.no_retrieval_cache)
    if args.json:
        write_outputs(summary, args.json, report=False)
    elif not args.no_write:
        write_outputs(summary)
    fields = summary["field_matching"]
    print(f"Exhaustive parity: {summary['matching']}/{summary['profiles']} profiles matching "
          f"(verdict {fields['verdict']}, articles {fields['articles']}, date {fields['date']}; "
          f"{summary['seconds']} s)")
    return 0 if summary["matching"] == summary["profiles"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
