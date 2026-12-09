"""Bind displayed claims to native Relate paths and verify those paths again."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import relate

from actpath.audit_types import AuditResult


def _signature(path: Any) -> tuple[frozenset[str], frozenset[tuple[str, str, str]]]:
    node_ids = {node.id: str(node.properties.get("id", "")) for node in path.nodes}
    ids = frozenset(node_ids.values())
    edges = frozenset((
        node_ids.get(edge.start_node, ""), edge.type, node_ids.get(edge.end_node, ""),
    ) for edge in path.relationships)
    return ids, edges


def _query_for_path(path: dict[str, Any], query_runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    expected_ids = {str(node.get("id", "")) for node in path.get("nodes", [])}
    candidates = [run for run in query_runs if run.get("cypher") == path.get("query")]
    if not candidates:
        candidates = query_runs
    ranked = sorted(candidates, key=lambda run: len(expected_ids & set(run.get("touched_ids", []))), reverse=True)
    if not ranked or not expected_ids:
        return None
    run = ranked[0]
    overlap = len(expected_ids & set(run.get("touched_ids", []))) / len(expected_ids)
    return run if overlap >= 0.5 else None


def _collect_paths(value: Any) -> list[Any]:
    if isinstance(value, relate.Path):
        return [value]
    if isinstance(value, (list, tuple)):
        return [path for item in value for path in _collect_paths(item)]
    return []


def _rerun_path(path: dict[str, Any], run: dict[str, Any], connection: Any) -> bool:
    try:
        params = json.loads(run.get("params_json") or "{}")
        rows = connection.execute(str(run["cypher"]), params).fetchall()
        actual_ids: set[str] = set()
        actual_edges: set[tuple[str, str, str]] = set()
        for row in rows:
            for key in row.keys():
                for native_path in _collect_paths(row[key]):
                    ids, edges = _signature(native_path)
                    actual_ids.update(ids)
                    actual_edges.update(edges)
        expected_ids = {str(node.get("id", "")) for node in path.get("nodes", [])}
        expected_edges = {
            (str(edge.get("from", "")), str(edge.get("type", "")), str(edge.get("to", "")))
            for edge in path.get("relationships", [])
        }
        return bool(expected_ids) and expected_ids <= actual_ids and expected_edges <= actual_edges
    except (relate.Error, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return False


def bind_and_verify_evidence(result: AuditResult, database: Path) -> AuditResult:
    """Assign evidence IDs, replay each cited Cypher query, and mark unsupported claims uncertain."""
    path_runs: dict[int, dict[str, Any]] = {}
    query_cache: dict[tuple[str, str], bool] = {}
    with relate.connect(str(Path(database).resolve()), read_only=True) as connection:
        for index, path in enumerate(result.paths):
            run = _query_for_path(path, result.query_runs)
            if run is None:
                path["query_run_id"] = None
                path["evidence_id"] = None
                path["verified"] = False
                continue
            path_runs[index] = run
            run_key = (str(run["id"]), str(run["params_json"]))
            if run_key not in query_cache:
                query_cache[run_key] = _rerun_path(path, run, connection)
            path["query_run_id"] = run["id"]
            canonical = json.dumps({
                "query_run_id": run["id"],
                "nodes": sorted(node.get("id", "") for node in path.get("nodes", [])),
                "relationships": sorted(
                    (edge.get("from", ""), edge.get("type", ""), edge.get("to", ""))
                    for edge in path.get("relationships", [])
                ),
            }, sort_keys=True)
            path["evidence_id"] = "ev_" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
            path["verified"] = query_cache[run_key]

    def evidence_for(predicate: Any) -> dict[str, Any] | None:
        for index, path in enumerate(result.paths):
            if predicate(path):
                return {
                    "evidence_id": path.get("evidence_id"),
                    "query_run_id": path.get("query_run_id"),
                    "path_index": index,
                    "certain": bool(path.get("verified") and path.get("evidence_id")),
                }
        return None

    claims: list[dict[str, Any]] = []

    def add_claim(kind: str, value: str, evidence: dict[str, Any] | None) -> None:
        bound = evidence or {"evidence_id": None, "query_run_id": None, "path_index": None, "certain": False}
        claims.append({"kind": kind, "value": value, **bound})

    for category in result.risk_categories:
        folded = category.casefold()
        if "prohibited" in folded:
            evidence = evidence_for(lambda path: any(node.get("type") == "ProhibitedPractice" for node in path.get("nodes", [])))
        elif "general-purpose ai model provider" in folded:
            evidence = evidence_for(lambda path: any(node.get("id") == "gpai_model" for node in path.get("nodes", [])))
        elif "not high-risk under article 6(3)" in folded:
            evidence = evidence_for(lambda path: "exception_applies" in path and not path["exception_applies"] and "article_6_3_exception" in {node.get("id") for node in path.get("nodes", [])})
            if evidence is None:
                evidence = evidence_for(lambda path: any(node.get("id") == "article_6_3_exception" for node in path.get("nodes", [])))
        elif "high-risk" in folded:
            evidence = evidence_for(lambda path: path.get("high_risk") is True or any(node.get("id", "").startswith("high_risk_annex_") for node in path.get("nodes", [])))
        elif "transparency" in folded:
            evidence = evidence_for(lambda path: path.get("obligation_id") in {item.get("obligation_id") for item in result.transparency_obligations})
        else:
            evidence = evidence_for(lambda path: path.get("obligation_id") == "ai_literacy")
        add_claim("category", category, evidence)

    primary_category = " ".join(result.risk_categories).casefold()
    dated_items: list[dict[str, Any]] = []
    if "prohibited" in primary_category:
        dated_items = [item for item in result.related_sources if item.get("label") == "ProhibitedPractice"]
    elif "high-risk product ai" in primary_category:
        dated_items = [item for item in result.obligations if item.get("risk_id") == "high_risk_annex_i"]
    elif "high-risk ai system" in primary_category:
        dated_items = [item for item in result.obligations if item.get("risk_id") == "high_risk_annex_iii"]
    elif "transparency" in primary_category:
        dated_items = result.transparency_obligations
    elif "general-purpose ai model provider" in primary_category:
        dated_items = [item for item in result.obligations if "Article 53" in item.get("article", "")]
    if dated_items:
        main_date = dated_items[0].get("applies_from") or dated_items[0].get("effective_date")
        if main_date:
            date_evidence = evidence_for(lambda path, day=main_date: any(
                node.get("type") == "ApplicationDate" and node.get("effective_date") == day
                for node in path.get("nodes", [])
            ))
            add_claim("key_date", str(main_date), date_evidence)

    for item in [*result.obligations, *result.transparency_obligations]:
        obligation_id = str(item.get("obligation_id", item.get("id", "")))
        ev = evidence_for(lambda path, oid=obligation_id: path.get("obligation_id") == oid)
        item["evidence_id"] = ev.get("evidence_id") if ev else None
        item["evidence_certain"] = bool(ev and ev["certain"])
        add_claim("obligation", obligation_id, ev)
        article = str(item.get("article", ""))
        article_ev = evidence_for(lambda path, art=article: any(
            art and art in str(node.get("article", "")) for node in path.get("nodes", [])
        ))
        item["article_evidence_id"] = article_ev.get("evidence_id") if article_ev else None
        add_claim("article", article, article_ev)
        app_date = str(item.get("applies_from", ""))
        if app_date:
            date_ev = evidence_for(lambda path, day=app_date: any(
                node.get("type") == "ApplicationDate" and node.get("effective_date") == day
                for node in path.get("nodes", [])
            ))
            item["date_evidence_id"] = date_ev.get("evidence_id") if date_ev else None
            add_claim("date", app_date, date_ev)
    result.conclusions = claims
    return result
