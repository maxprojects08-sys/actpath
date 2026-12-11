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
    return "|".join([combo["point"], combo["practice"], combo["role"],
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

def _ok(row: dict[str, Any]) -> bool:
    return bool(row["verdict_ok"] and row["articles_ok"] and row["date_ok"])


def summarise(rows: list[dict[str, Any]], points: list[str], practices: list[str], elapsed: float,
              workers: int, cache_retrieval: bool) -> dict[str, Any]:
    mismatches = [row for row in rows if not _ok(row)]
    verdicts = Counter(row["graph_verdict"] for row in rows)
    field_fail = {field: sum(not row[f"{field}_ok"] for row in rows) for field in FIELDS}
    return {
        "profiles": len(rows),
        "matching": len(rows) - len(mismatches),
        "field_mismatches": field_fail,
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
        "mismatches": [
            {key: row[key] for key in ("case", "verdict_ok", "articles_ok", "date_ok", "graph_verdict",
                                       "reference_verdict", "graph_articles", "reference_articles",
                                       "graph_date", "reference_date")}
            for row in mismatches
        ],
    }


def render_report(summary: dict[str, Any]) -> str:
    dims = summary["dimensions"]
    n, total = summary["matching"], summary["profiles"]
    lines = [
        "# Exhaustive engine parity", "",
        f"**{n}/{total} profiles matching** (verdict, exact article set and key application date) between the "
        "Cypher screening engine and the independent Python reference engine.", "",
        "Generated by `python -m scripts.exhaustive_parity`. Legal information, not legal advice; both engines "
        "encode the same reading of the modelled provisions, so parity shows the two implementations agree, "
        "not that the reading is right.", "",
        "## What is compared", "",
        "- **Cypher engine:** `actpath.audit.run_audit` over the canonical Relate store, the same path used by "
        "`/api/screen` and `python -m scripts.run_eval`.",
        "- **Reference engine:** `actpath.eval.reference_rules.evaluate`, pure Python over `data/ai_act.json`, "
        "no Relate and no Cypher.",
        f"- **Comparison:** {summary['comparison']} (the function `run_eval` uses for its 45-case parity).", "",
        "## Input facts", "",
        f"- Annex III point, read from the graph: {len(dims['annex_iii_points']) - 1} points plus \"none\".",
        f"- Article 5 practice, read from the graph: {len(dims['article_5_practices']) - 1} practices plus \"none\".",
        "- Role: provider or deployer.",
        "- Public body: yes or no.",
        "- Profiling of natural persons: yes or no.",
        "- Article 6(3) exception: yes or no. \"Yes\" means "
        + ", ".join(f"`{key}={value}`" for key, value in summary["exception_facts"].items()) + ".",
        "- As-of date: " + ", ".join(dims["as_of_dates"]) + " (law as known on the same date).", "",
        "## Valid combinations", "",
        summary["validity_rule"], "",
        f"All combinations: {summary['all_combinations']}. Excluded as invalid: {summary['excluded_invalid']}. "
        f"Screened: {summary['profiles']}.", "",
        "## Result", "",
        "| Field | Profiles matching |", "|---|---:|",
        *[f"| {field.capitalize()} | {total - summary['field_mismatches'][field]}/{total} |" for field in FIELDS],
        f"| All three | {n}/{total} |", "",
        "Graph verdicts across the screened profiles: "
        + ", ".join(f"{label} {count}" for label, count in summary["graph_verdicts"].items()) + ".", "",
        f"Run: {summary['workers']} worker processes, one read-only Relate connection each, "
        f"{summary['seconds']} s. Hybrid retrieval cached per worker: "
        f"{'yes' if summary['retrieval_cached_per_worker'] else 'no'} (same query text for every profile; "
        "it only adds related sources).", "",
    ]
    if summary["mismatches"]:
        lines += ["## Mismatches", "", "| Profile | Field | Cypher engine | Reference engine |", "|---|---|---|---|"]
        for row in summary["mismatches"]:
            for field, graph_key, ref_key in (("verdict", "graph_verdict", "reference_verdict"),
                                              ("articles", "graph_articles", "reference_articles"),
                                              ("date", "graph_date", "reference_date")):
                if not row[f"{field}_ok"]:
                    lines.append(f"| {row['case']} | {field} | {row[graph_key]} | {row[ref_key]} |")
        lines.append("")
    else:
        lines += ["## Mismatches", "", "None.", ""]
    return "\n".join(lines)


def write_outputs(summary: dict[str, Any]) -> None:
    payload = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    for path in (JSON_PATH, WEB_PATH):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload, encoding="utf-8")
    REPORT_PATH.write_text(render_report(summary), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--no-retrieval-cache", action="store_true")
    parser.add_argument("--no-write", action="store_true", help="print the summary only")
    args = parser.parse_args(argv)
    summary = run(max(1, args.workers), cache_retrieval=not args.no_retrieval_cache)
    if not args.no_write:
        write_outputs(summary)
    print(f"Exhaustive parity: {summary['matching']}/{summary['profiles']} profiles matching "
          f"(verdict {summary['profiles'] - summary['field_mismatches']['verdict']}, "
          f"articles {summary['profiles'] - summary['field_mismatches']['articles']}, "
          f"date {summary['profiles'] - summary['field_mismatches']['date']}; {summary['seconds']} s)")
    return 0 if summary["matching"] == summary["profiles"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
