"""Judge smoke test: open the shipped Relate store read-only and run three headline queries.

Run with ``python -m actpath.judge`` (or ``make judge``). It prints the store path, SHA-256,
Relate version, node and relationship counts for the decision and official-text layers, then
three named Cypher queries with their rows and timings, plus a one-line integrity seal (the source
SHA-256 sealed in the store matches the committed data/ai_act.json). It never writes to the store.
"""

from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

from actpath.db import read_connection
from actpath.verify import verify_store
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE, load_graph_data, source_fingerprint

# 1. Recruitment-screening demo (CandidateMatch, Annex III point 4(a)): classification path to the
#    current Annex III application date. The full duty list is what POST /api/screen returns.
HIRING_VERDICT_PATH = """
MATCH p=(point:AnnexIIIPoint {point_code: $point_code})-[:PART_OF]->(area:AnnexIIIArea)
      -[:CLASSIFIED_AS]->(risk:RiskCategory)-[:APPLIES_FROM]->(date:ApplicationDate {schedule: 'annex_iii'})
WHERE NOT EXISTS { MATCH (date)-[:SUPERSEDED_BY]->(:ApplicationDate) }
OPTIONAL MATCH (original:ApplicationDate)-[:SUPERSEDED_BY]->(date)
RETURN [n IN nodes(p) | n.id] AS path, risk.title AS verdict, date.effective_date AS applies_from,
       original.effective_date AS original_date
""".strip()

# 2. What-if for the cv-formatting-tool demo: the same Article 6(3) facts with profiling off and on.
WHAT_IF_PROFILING_FLIP = """
UNWIND [false, true] AS profiling
MATCH (exception:Exception {id: 'article_6_3_exception'})-[:MAY_EXEMPT]->(point:AnnexIIIPoint {point_code: $point_code})
MATCH (point)-[:PART_OF]->(:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory)
MATCH (override:Profiling)-[:OVERRIDES]->(exception)
OPTIONAL MATCH (exception)-[:REQUIRES_ALL]->(condition:ExceptionCondition)
WITH profiling, exception, risk, override, collect(DISTINCT condition.intake_code) AS required_all
OPTIONAL MATCH (exception)-[:REQUIRES_ANY]->(task:ExceptionTask)
WITH profiling, exception, risk, override, required_all, collect(DISTINCT task.intake_code) AS required_any
WITH profiling, exception, risk, override,
     all(code IN required_all WHERE code IN $confirmed_codes)
       AND any(code IN required_any WHERE code IN $confirmed_codes) AS conditions_met
RETURN profiling, conditions_met, conditions_met AND NOT profiling AS exception_applies,
       CASE WHEN conditions_met AND NOT profiling THEN 'not high-risk (Article 6(3) exception)'
            ELSE risk.title END AS verdict,
       CASE WHEN profiling THEN override.id + ' -[:OVERRIDES]-> ' + exception.id ELSE null END AS flipped_by
ORDER BY profiling
""".strip()

# 3. Whole-Act question over the official text layer (full-text index on every provision and recital).
WHOLE_ACT_TEXT_SEARCH = """
CALL db.index.fulltext.queryNodes('legal_node_text', $query) YIELD node, score
WHERE node:TextArticle OR node:TextParagraph OR node:TextPoint OR node:TextRecital OR node:TextAnnex
RETURN node.id AS id, node.article AS reference,
       left(coalesce(node.verbatim_text, node.summary, ''), 90) AS snippet, round(score * 1000) / 1000 AS score
ORDER BY score DESC LIMIT 5
""".strip()

JUDGE_QUERIES: tuple[tuple[str, str, str, dict[str, Any]], ...] = (
    (
        "hiring_verdict_path",
        "Recruitment-screening demo: why is a CV-ranking tool high-risk, and from when?",
        HIRING_VERDICT_PATH,
        {"point_code": "4(a)"},
    ),
    (
        "what_if_profiling_flip",
        "cv-formatting-tool demo: Article 6(3) exception holds until profiling is switched on",
        WHAT_IF_PROFILING_FLIP,
        {"point_code": "4(a)",
         "confirmed_codes": ["no_significant_risk", "no_material_influence", "narrow_procedural"]},
    ),
    (
        "whole_act_human_oversight",
        "Whole-Act text question: where does the Act talk about human oversight?",
        WHOLE_ACT_TEXT_SEARCH,
        {"query": "human oversight"},
    ),
)


SEAL_QUERY = (
    "MATCH (law:Law {id: 'ai_act'}) "
    "RETURN law.graph_version AS graph_version, law.source_sha256 AS source_sha256"
)


def integrity_seal(connection: Any, source: Path, store_sha256: str | None) -> dict[str, Any]:
    """The same seal the API puts in every answer: the store's sealed source hash vs the committed JSON."""
    row = connection.execute(SEAL_QUERY).single()
    sealed_hash = str(row["source_sha256"]) if row and row["source_sha256"] else ""
    sealed_version = str(row["graph_version"]) if row and row["graph_version"] else ""
    committed_hash = source_fingerprint(source)
    committed_version = str(load_graph_data(source).get("version", ""))
    problems = []
    if sealed_hash != committed_hash:
        problems.append(f"sealed source SHA-256 {sealed_hash[:12] or 'is missing'} differs from {Path(source).name}")
    if sealed_version != committed_version:
        problems.append(f"sealed graph_version {sealed_version or 'is missing'} differs from {committed_version}")
    pinned = os.getenv("ACTPATH_EXPECTED_STORE_SHA256", "").strip().lower()
    if pinned and pinned != (store_sha256 or ""):
        problems.append("store SHA-256 differs from ACTPATH_EXPECTED_STORE_SHA256")
    return {
        "sealed": not problems, "problems": problems, "store_sha256": store_sha256,
        "sealed_source_sha256": sealed_hash, "committed_source_sha256": committed_hash,
        "graph_version": sealed_version, "pinned_store_sha256": pinned or None, "source_name": Path(source).name,
    }


def run_judge(database: Path = DEFAULT_DATABASE, source: Path = DEFAULT_SOURCE) -> dict[str, Any]:
    """Return the store summary and the three timed headline queries (read-only)."""
    started = time.perf_counter()
    report = verify_store(database, source)
    try:
        relate_version = version("relate-db")
    except PackageNotFoundError:  # pragma: no cover - relate-db is a hard dependency
        relate_version = "unknown"
    queries: list[dict[str, Any]] = []
    seal: dict[str, Any] = {"sealed": False, "problems": ["store or source not found"]}
    if Path(database).is_file() and Path(source).is_file():
        with read_connection(database) as connection:
            seal = integrity_seal(connection, source, report.get("store_sha256"))
            for name, question, cypher, params in JUDGE_QUERIES:
                query_started = time.perf_counter()
                rows = [dict(row) for row in connection.execute(cypher, params).fetchall()]
                queries.append({
                    "name": name, "question": question, "cypher": cypher, "params": params,
                    "rows": rows, "row_count": len(rows),
                    "ms": round((time.perf_counter() - query_started) * 1000, 3),
                })
    ok = bool(report.get("ok")) and seal["sealed"] and len(queries) == len(JUDGE_QUERIES) and all(q["rows"] for q in queries)
    return {
        "ok": ok,
        "errors": [*report.get("errors", []), *(f"Integrity seal: {problem}" for problem in seal["problems"])],
        "store_path": report.get("store_path"),
        "store_sha256": report.get("store_sha256"),
        "graph_version": report.get("graph_version"),
        "relate_version": relate_version,
        "nodes_total": report.get("nodes", {}).get("total"),
        "relationships_total": report.get("relationships", {}).get("total"),
        "decision_layer": {key: report.get("decision_layer", {}).get(key) for key in ("nodes", "relationship_total")},
        "text_layer": {key: report.get("text_layer", {}).get(key) for key in ("nodes", "relationship_total")},
        "cross_layer_relationships": report.get("cross_layer_relationships", {}).get("total"),
        "seal": seal,
        "queries": queries,
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


def seal_summary(seal: dict[str, Any]) -> str:
    """One line: does the store carry the committed source hash it was built from?"""
    if not seal["sealed"]:
        return "BROKEN: " + "; ".join(seal["problems"])
    pinned = ", pinned store SHA-256 matches" if seal.get("pinned_store_sha256") else ""
    return (f"OK: store {str(seal['store_sha256'])[:12]}… seals source SHA-256 "
            f"{seal['sealed_source_sha256'][:12]}… = {seal['source_name']}, graph_version {seal['graph_version']}{pinned}")


def _print_report(result: dict[str, Any]) -> None:
    print("ActPath judge smoke (read-only)")
    print(f"  store           {result['store_path']}")
    print(f"  sha256          {result['store_sha256']}")
    print(f"  graph_version   {result['graph_version']}")
    print(f"  relate-db       {result['relate_version']}")
    print(f"  total           {result['nodes_total']} nodes, {result['relationships_total']} relationships")
    print(f"  decision layer  {result['decision_layer']['nodes']} nodes, "
          f"{result['decision_layer']['relationship_total']} relationships")
    print(f"  text layer      {result['text_layer']['nodes']} nodes, "
          f"{result['text_layer']['relationship_total']} relationships")
    print(f"  cross-layer     {result['cross_layer_relationships']} relationships")
    print(f"  seal            {seal_summary(result['seal'])}")
    for index, query in enumerate(result["queries"], start=1):
        print()
        print(f"[{index}] {query['name']}: {query['question']}")
        print(f"    params {json.dumps(query['params'])}")
        for line in query["cypher"].splitlines():
            print(f"    {line}")
        print(f"    -> {query['row_count']} row(s) in {query['ms']} ms")
        for row in query["rows"]:
            print(f"       {json.dumps(row, ensure_ascii=False, default=str)}")
    print()
    for error in result["errors"]:
        print(f"ERROR: {error}")
    print(f"{'OK' if result['ok'] else 'FAILED'} in {result['elapsed_s']} s")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only judge smoke test for the ActPath Relate store.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--json", action="store_true", help="Print the result as JSON.")
    args = parser.parse_args(argv)
    result = run_judge(args.database, args.source)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    else:
        _print_report(result)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
