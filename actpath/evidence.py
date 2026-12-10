"""Read-only graph-path evidence for API claims."""

from __future__ import annotations

import base64
import relate
from pathlib import Path
import hashlib
import json
import time
import zlib
from typing import Any

from actpath.audit_types import AuditProfile, AuditResult
from actpath.explorer import prepare_read_only_query
from actpath.graph_audit import _native_path


def _encode_claim(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(zlib.compress(raw, level=9)).decode("ascii").rstrip("=")


def decode_claim(claim_id: str) -> dict[str, Any]:
    """Decode a compact claim token; it contains legal facts only, never free text."""
    if not claim_id or len(claim_id) > 16_384:
        raise ValueError("Invalid claim_id.")
    try:
        padded = claim_id + "=" * (-len(claim_id) % 4)
        decompressor = zlib.decompressobj()
        raw = decompressor.decompress(base64.urlsafe_b64decode(padded), max_length=65_536)
        if decompressor.unconsumed_tail:
            raise ValueError("Claim payload is too large.")
        value = json.loads(raw.decode("utf-8"))
    except (ValueError, zlib.error, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("Invalid claim_id.") from exc
    if not isinstance(value, dict) or set(value) != {"query_name", "cypher", "params", "path_node_ids", "path_relationships"}:
        raise ValueError("Invalid claim_id payload.")
    if not isinstance(value["cypher"], str) or not isinstance(value["params"], dict):
        raise ValueError("Invalid claim query.")
    return value


def _path_ids(path: dict[str, Any]) -> tuple[list[str], list[dict[str, str]]]:
    node_ids = [str(node.get("id", "")) for node in path.get("nodes", []) if node.get("id")]
    relationships = [
        {"from": str(edge.get("from", "")), "type": str(edge.get("type", "")), "to": str(edge.get("to", ""))}
        for edge in path.get("relationships", [])
        if edge.get("from") and edge.get("to") and edge.get("type")
    ]
    return node_ids, relationships


def _claim_token(path: dict[str, Any], query_run: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    params = json.loads(query_run.get("params_json") or "{}")
    node_ids, relationships = _path_ids(path)
    payload = {
        "query_name": str(query_run.get("name", "")),
        "cypher": str(query_run.get("cypher") or path.get("query", "")),
        "params": params,
        "path_node_ids": node_ids,
        "path_relationships": relationships,
    }
    return _encode_claim(payload), payload


def _verified_paths(result: dict[str, Any], node_ids: list[str], relationships: list[dict[str, str]]) -> bool:
    actual_nodes = {
        str(node_id)
        for path in result.get("paths", [])
        for node_id in (
            path.get("node_ids", [])
            or [node.get("id") for node in path.get("nodes", []) if node.get("id")]
        )
    }
    actual_relationships = {
        (edge.get("from"), edge.get("type"), edge.get("to"))
        for path in result.get("paths", []) for edge in path.get("relationships", [])
    }
    expected_relationships = {(edge["from"], edge["type"], edge["to"]) for edge in relationships}
    return bool(node_ids) and set(node_ids) <= actual_nodes and expected_relationships <= actual_relationships


def _replay_query(cypher: str, params: dict[str, Any], database: Any) -> dict[str, Any]:
    query = prepare_read_only_query(cypher)
    paths: list[dict[str, Any]] = []
    with relate.connect(str(database), read_only=True) as connection:
        connection.statement_timeout = 5
        cursor = connection.execute(query, params)
        rows = cursor.fetchall()
        for row in rows:
            for key in row.keys():
                value = row[key]
                if isinstance(value, relate.Path):
                    paths.append(_native_path(value, query, conclusion="Verified evidence path"))
                elif isinstance(value, (list, tuple)):
                    for part in value:
                        if isinstance(part, relate.Path):
                            paths.append(_native_path(part, query, conclusion="Verified evidence path"))
    return {"query": query, "paths": paths, "rows": len(rows)}


def decorate_screen(
    serialized: dict[str, Any], result: AuditResult, profile: AuditProfile, database: Any
) -> dict[str, Any]:
    """Re-run each unique audit query on the read-only legal store and attach proof."""
    query_runs = {item.get("id"): item for item in result.query_runs}
    query_cache: dict[str, tuple[dict[str, Any] | None, float]] = {}
    verification_rows: dict[str, int] = {}
    evidence_by_path: dict[int, dict[str, Any]] = {}
    for path in result.paths:
        query_run = query_runs.get(path.get("query_run_id"))
        if not query_run:
            evidence_by_path[id(path)] = {
                "claim_id": "", "query_name": "", "cypher": path.get("query", ""), "params": {},
                "path_node_ids": [node["id"] for node in path.get("nodes", [])],
                "verified": False, "ms": 0.0,
            }
            continue
        claim_id, payload = _claim_token(path, query_run)
        cache_key = str(query_run.get("id"))
        if cache_key not in query_cache:
            started = time.perf_counter()
            try:
                replay = _replay_query(payload["cypher"], payload["params"], database)
            except (ValueError, RuntimeError, OSError, relate.Error):
                replay = None
            query_cache[cache_key] = (replay, round((time.perf_counter() - started) * 1000, 3))
            verification_rows[cache_key] = int(replay.get("rows", 0)) if replay else 0
        replay, elapsed = query_cache[cache_key]
        node_ids = payload["path_node_ids"]
        relationships = payload["path_relationships"]
        evidence_by_path[id(path)] = {
            "claim_id": claim_id, "query_name": payload["query_name"], "cypher": payload["cypher"],
            "params": payload["params"], "path_node_ids": node_ids,
            "verified": bool(replay and _verified_paths(replay, node_ids, relationships)), "ms": elapsed,
        }

    provenance = serialized.get("provenance", {})
    for query_run in result.query_runs:
        cache_key = str(query_run.get("id"))
        if cache_key not in query_cache:
            continue
        _, elapsed = query_cache[cache_key]
        provenance.setdefault("queries", []).append({
            "name": f"verify:{query_run.get('name', 'evidence')}",
            "rows": verification_rows.get(cache_key, 0), "ms": elapsed,
            "cypher": str(query_run.get("cypher", "")),
        })
        provenance["total_ms"] = round(float(provenance.get("total_ms", 0)) + elapsed, 3)
    if query_cache:
        provenance["query_count"] = int(provenance.get("query_count", 0)) + len(query_cache)
        serialized["cypher_queries"] = int(serialized.get("cypher_queries", 0)) + len(query_cache)

    duties = serialized.get("duties", [])
    for duty in duties:
        matched_path: dict[str, Any] = next(
            (item for item in result.paths if item.get("obligation_id") == duty.get("id")), {}
        )
        duty["evidence"] = evidence_by_path.get(id(matched_path)) if matched_path else None
        duty["verified"] = bool(duty["evidence"] and duty["evidence"]["verified"])

    verdict = serialized.get("verdict")
    if verdict:
        label = verdict.get("label", "")
        def preferred_path(item: dict[str, Any]) -> bool:
            conclusion = str(item.get("conclusion", ""))
            if label == "PROHIBITED":
                return "prohibited" in conclusion.casefold()
            if label in {"HIGH-RISK", "HIGH RISK"}:
                return "classification" in conclusion.casefold() and any(
                    node.get("type") == "RiskCategory" for node in item.get("nodes", [])
                )
            if label == "NOT HIGH-RISK":
                return "Article 6(3)" in conclusion
            if label == "TRANSPARENCY":
                return "Article 50" in conclusion
            if label == "GPAI":
                return "GPAI" in conclusion
            return "Article 4 AI literacy" in conclusion

        candidate: dict[str, Any] | None = next(
            (item for item in result.paths if preferred_path(item)), {}
        )
        if not candidate:
            candidate = None
        if candidate is None:
            candidate = next(iter(result.paths), None)
        verdict["evidence"] = evidence_by_path.get(id(candidate)) if candidate else None
        verdict["verified"] = bool(verdict["evidence"] and verdict["evidence"]["verified"])
    return serialized


def verify_claim(claim_id: str, database: Any) -> dict[str, Any]:
    """Re-run one claim's parameterized Cypher and return the live supporting path."""
    payload = decode_claim(claim_id)
    started = time.perf_counter()
    replay = _replay_query(payload["cypher"], payload["params"], database)
    elapsed = round((time.perf_counter() - started) * 1000, 3)
    verified = _verified_paths(replay, payload["path_node_ids"], payload["path_relationships"])
    expected = set(payload["path_node_ids"])
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[tuple[str, str, str], dict[str, str]] = {}
    for path in replay.get("paths", []):
        for node in path.get("nodes", []):
            if node.get("id") in expected:
                nodes[node["id"]] = node
        for edge in path.get("relationships", []):
            key = (edge.get("from", ""), edge.get("type", ""), edge.get("to", ""))
            if key in {(item["from"], item["type"], item["to"]) for item in payload["path_relationships"]}:
                edges[key] = edge
    evidence = {
        "claim_id": claim_id, "query_name": payload["query_name"], "cypher": replay["query"],
        "params": payload["params"], "path_node_ids": payload["path_node_ids"],
        "verified": verified, "ms": elapsed,
    }
    return {"evidence": evidence, "path": {"nodes": list(nodes.values()), "edges": [
        {"from": edge["from"], "to": edge["to"], "type": edge["type"]} for edge in edges.values()
    ]}}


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
