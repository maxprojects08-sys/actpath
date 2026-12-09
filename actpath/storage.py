"""Persist and re-evaluate one user-requested audit per isolated Relate store."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import relate

from actpath.audit_types import AuditProfile, AuditResult

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIT_DIRECTORY = ROOT / "data" / "audits"


def _legal_references(result: AuditResult) -> dict[str, dict[str, str]]:
    refs: dict[str, dict[str, str]] = {}
    for path in result.paths:
        for node in path.get("nodes", []):
            if not node.get("id"):
                continue
            refs[node["id"]] = {
                "id": node["id"], "type": node.get("type", "LegalNode"),
                "title": node.get("title", ""), "source": node.get("source", ""),
                "article": node.get("article", ""),
            }
    for item in result.related_sources:
        if item.get("id"):
            refs.setdefault(item["id"], {
                "id": item["id"], "type": item.get("label", "LegalNode"),
                "title": item.get("title", ""), "source": item.get("source", ""),
                "article": item.get("article", ""),
            })
    return refs


def _snapshot(result: AuditResult) -> dict[str, Any]:
    obligations = result.obligations + result.transparency_obligations
    return {
        "screening_status": result.screening_status,
        "risk_categories": result.risk_categories,
        "findings": result.findings,
        "conclusions": result.conclusions,
        "obligations": [
            {key: item.get(key, "") for key in ("id", "obligation_id", "title", "article", "source", "applies_from")}
            for item in obligations
        ],
        "references": list(_legal_references(result).values()),
        "paths": result.paths,
    }


def save_audit(profile: AuditProfile, result: AuditResult, directory: Path = DEFAULT_AUDIT_DIRECTORY) -> Path:
    """Create a distinct graph file containing facts, findings, paths and legal IDs."""
    directory.mkdir(parents=True, exist_ok=True)
    audit_id = str(uuid4())
    destination = directory / f"{audit_id}.rl"
    snapshot = _snapshot(result)
    try:
        with relate.connect(str(destination)) as connection:
            connection.autocommit = False
            try:
                connection.execute(
                    "CREATE (audit:Audit {id: $id, created_at: $created_at, system_name: $system_name, "
                    "profile_json: $profile_json, snapshot_json: $snapshot_json, status: $status, legal_notice: $legal_notice})",
                    {
                        "id": audit_id,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "system_name": result.system_name,
                        "profile_json": json.dumps(asdict(profile), sort_keys=True),
                        "snapshot_json": json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
                        "status": result.screening_status,
                        "legal_notice": result.legal_notice,
                    },
                )
                for index, path in enumerate(result.paths):
                    connection.execute(
                        "MATCH (audit:Audit {id: $id}) CREATE (audit)-[:HAS_PATH]->(:AuditPath {index: $index, "
                        "conclusion: $conclusion, query: $query, nodes_json: $nodes, relationships_json: $relationships})",
                        {
                            "id": audit_id, "index": index, "conclusion": path.get("conclusion", ""),
                            "query": path.get("query", ""),
                            "nodes": json.dumps(path.get("nodes", []), ensure_ascii=False, sort_keys=True),
                            "relationships": json.dumps(path.get("relationships", []), ensure_ascii=False, sort_keys=True),
                        },
                    )
                for ref in snapshot["references"]:
                    connection.execute(
                        "MATCH (audit:Audit {id: $id}) CREATE (audit)-[:REFERENCES]->(:LegalReference {id: $legal_id, "
                        "kind: $kind, title: $title, source: $source, article: $article})",
                        {
                            "id": audit_id, "legal_id": ref["id"], "kind": ref["type"],
                            "title": ref["title"], "source": ref["source"], "article": ref["article"],
                        },
                    )
                for finding in result.findings:
                    connection.execute(
                        "MATCH (audit:Audit {id: $id}) CREATE (audit)-[:HAS_FINDING]->(:AuditFinding {text: $text})",
                        {"id": audit_id, "text": finding},
                    )
                refs_by_id = _legal_references(result)
                for order, run in enumerate(result.query_runs, start=1):
                    connection.execute(
                        "MATCH (audit:Audit {id: $id}) "
                        "CREATE (audit)-[:RAN {order: $order}]->(qr:QueryRun {id: $qr_id, name: $name, cypher: $cypher, "
                        "params_json: $params_json, started_at: $started_at, duration_ms: $duration_ms, "
                        "row_count: $row_count, status: $status, error: $error})",
                        {
                            "id": audit_id,
                            "order": order,
                            "qr_id": run["id"],
                            "name": run["name"],
                            "cypher": run["cypher"],
                            "params_json": run["params_json"],
                            "started_at": run["started_at"],
                            "duration_ms": float(run["duration_ms"]),
                            "row_count": int(run["row_count"]),
                            "status": run.get("status", "rolled_back" if run.get("error") else "succeeded"),
                            "error": run.get("error"),
                        },
                    )
                    run_refs = run.get("touched_refs", {})
                    for legal_id in run.get("touched_ids", []):
                        meta = run_refs.get(legal_id) or refs_by_id.get(legal_id) or {}
                        connection.execute(
                            "MATCH (qr:QueryRun {id: $qr_id}) "
                            "MERGE (ref:LegalRef {id: $legal_id}) "
                            "ON CREATE SET ref.article = $article, ref.title = $title, ref.kind = $kind "
                            "SET ref.article = CASE WHEN coalesce(ref.article, '') = '' THEN $article ELSE ref.article END, "
                            "ref.title = CASE WHEN coalesce(ref.title, '') = '' THEN $title ELSE ref.title END, "
                            "ref.kind = CASE WHEN coalesce(ref.kind, '') = '' THEN $kind ELSE ref.kind END "
                            "CREATE (qr)-[:TOUCHED]->(ref)",
                            {
                                "qr_id": run["id"],
                                "legal_id": legal_id,
                                "article": meta.get("article", ""),
                                "title": meta.get("title", ""),
                                "kind": meta.get("kind", meta.get("type", "")),
                            },
                        )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
    except Exception:
        for artifact in destination.parent.glob(f"{destination.name}*"):
            artifact.unlink(missing_ok=True)
        raise
    return destination


def list_saved_audits(directory: Path = DEFAULT_AUDIT_DIRECTORY) -> list[dict[str, str]]:
    """List valid per-audit Relate files without modifying them."""
    if not directory.exists():
        return []
    audits: list[dict[str, str]] = []
    for path in sorted(directory.glob("*.rl"), key=lambda item: item.stat().st_mtime, reverse=True):
        try:
            with relate.connect(str(path.resolve()), read_only=True) as connection:
                row = connection.execute(
                    "MATCH (audit:Audit) RETURN audit.id AS id, audit.created_at AS created_at, "
                    "audit.system_name AS system_name, audit.status AS status LIMIT 1"
                ).single()
            if not row:
                continue
            audits.append({"path": str(path), "id": row["id"], "created_at": row["created_at"],
                           "system_name": row["system_name"], "status": row["status"]})
        except relate.Error:
            continue
    return audits


def read_saved_audit(path: Path) -> dict[str, Any]:
    """Read a saved audit's profile and immutable snapshot from its own graph."""
    resolved = Path(path).resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Saved audit file not found: {path}. Refresh the Saved audits list and try again.")
    with relate.connect(str(resolved), read_only=True) as connection:
        row = connection.execute(
            "MATCH (audit:Audit) RETURN audit.id AS id, audit.created_at AS created_at, "
            "audit.system_name AS system_name, audit.profile_json AS profile_json, "
            "audit.snapshot_json AS snapshot_json, audit.status AS status LIMIT 1"
        ).single()
        if not row:
            raise ValueError(f"Saved audit file {Path(path).name} does not contain an Audit record.")
        query_rows = connection.execute(
            "MATCH (audit:Audit)-[ran:RAN]->(qr:QueryRun) "
            "OPTIONAL MATCH (qr)-[:TOUCHED]->(ref:LegalRef) "
            "RETURN ran.order AS query_order, qr.id AS id, qr.name AS name, qr.cypher AS cypher, "
            "qr.params_json AS params_json, qr.started_at AS started_at, qr.duration_ms AS duration_ms, "
            "qr.row_count AS row_count, qr.status AS status, qr.error AS error, collect(DISTINCT ref.id) AS touched_ids "
            "ORDER BY query_order, started_at"
        ).fetchall()
    profile_values = json.loads(row["profile_json"])
    for key in ("annex_iii_areas", "annex_iii_points", "possible_prohibited_practices", "exception_task_codes"):
        profile_values[key] = tuple(profile_values.get(key, ()))
    query_runs = [
        {
            "order": item["query_order"],
            "id": item["id"],
            "name": item["name"],
            "cypher": item["cypher"],
            "params_json": item["params_json"],
            "started_at": item["started_at"],
            "duration_ms": item["duration_ms"],
            "row_count": item["row_count"],
            "status": item["status"] or ("rolled_back" if item["error"] else "succeeded"),
            "error": item["error"],
            "touched_ids": sorted(ref_id for ref_id in item["touched_ids"] if ref_id),
        }
        for item in query_rows
    ]
    return {
        "id": row["id"], "created_at": row["created_at"], "system_name": row["system_name"],
        "profile": AuditProfile(**profile_values),
        "snapshot": json.loads(row["snapshot_json"]), "status": row["status"], "path": str(path),
        "query_runs": query_runs,
    }


def find_audits_using_article(article_query: str, directory: Path = DEFAULT_AUDIT_DIRECTORY) -> list[dict[str, Any]]:
    """Scan saved audit .rl files read-only for QueryRun provenance touching Article X."""
    raw = article_query.strip()
    if not raw or not directory.exists():
        return []
    norm = raw.casefold()
    short = norm[len("article "):].strip() if norm.startswith("article ") else norm
    if short.startswith("article_"):
        short = short[len("article_"):].replace("_", " ").strip()
    exact_article = f"article {short}"
    exact_id = "article_" + re.sub(r"[^a-z0-9]+", "_", short).strip("_")
    params = {
        "exact_id": exact_id,
        "exact_article": exact_article,
        "prefix_paren": f"{exact_article}(",
        "prefix_space": f"{exact_article} ",
        "prefix_comma": f"{exact_article},",
    }
    matches: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.rl"), key=lambda item: item.stat().st_mtime, reverse=True):
        try:
            with relate.connect(str(path.resolve()), read_only=True) as connection:
                rows = connection.execute(
                    "MATCH (audit:Audit)-[ran:RAN]->(qr:QueryRun)-[:TOUCHED]->(ref:LegalRef) "
                    "WHERE toLower(ref.id) = $exact_id "
                    "   OR toLower(coalesce(ref.article, '')) = $exact_article "
                    "   OR toLower(coalesce(ref.article, '')) STARTS WITH $prefix_paren "
                    "   OR toLower(coalesce(ref.article, '')) STARTS WITH $prefix_space "
                    "   OR toLower(coalesce(ref.article, '')) STARTS WITH $prefix_comma "
                    "   OR toLower(coalesce(ref.title, '')) = $exact_article "
                    "RETURN audit.id AS audit_id, audit.system_name AS system_name, "
                    "       audit.created_at AS created_at, audit.status AS status, "
                    "       qr.name AS query_name, ref.id AS ref_id, ref.article AS ref_article "
                    "ORDER BY ran.order, ref.id",
                    params,
                ).fetchall()
        except relate.Error:
            continue
        if not rows:
            continue
        first = rows[0]
        matches.append({
            "path": str(path),
            "audit_id": first["audit_id"],
            "system_name": first["system_name"],
            "created_at": first["created_at"],
            "status": first["status"],
            "queries": sorted({row["query_name"] for row in rows}),
            "matched_refs": sorted({row["ref_id"] for row in rows}),
            "matched_articles": sorted({row["ref_article"] for row in rows if row["ref_article"]}),
        })
    return matches


def reevaluate_saved_audit(path: Path, legal_database: Path) -> dict[str, Any]:
    """Run the original facts against the current legal graph and compare snapshots."""
    saved = read_saved_audit(path)
    from actpath.audit import run_audit

    from datetime import date

    current = run_audit(
        saved["profile"], legal_database,
        as_of_date=saved["profile"].as_of_date or date.today(),
        as_known_on=date.today(),
    )
    old = saved["snapshot"]
    new = _snapshot(current)
    old_refs = {item["id"]: item for item in old.get("references", [])}
    new_refs = {item["id"]: item for item in new["references"]}
    changed_refs = [
        {"id": legal_id, "before": old_refs[legal_id], "after": new_refs[legal_id]}
        for legal_id in old_refs.keys() & new_refs.keys() if old_refs[legal_id] != new_refs[legal_id]
    ]
    old_duties = {item.get("obligation_id") or item.get("id") for item in old.get("obligations", [])}
    new_duties = {item.get("obligation_id") or item.get("id") for item in new["obligations"]}
    removed_conclusions = sorted(set(old.get("risk_categories", [])) - set(new["risk_categories"]))
    removed_obligations = sorted(old_duties - new_duties)
    unsupported = [claim for claim in current.conclusions if not claim.get("certain")]
    if removed_conclusions or removed_obligations or unsupported:
        verification_status = "no longer supported"
    elif (old.get("risk_categories") != new["risk_categories"]
          or old_duties != new_duties
          or old_refs != new_refs):
        verification_status = "changed"
    else:
        verification_status = "still holds"
    return {
        "saved": saved, "result": current, "snapshot": new,
        "verification_status": verification_status,
        "unsupported_conclusions": unsupported,
        "added_conclusions": sorted(set(new["risk_categories"]) - set(old.get("risk_categories", []))),
        "removed_conclusions": removed_conclusions,
        "added_obligations": sorted(new_duties - old_duties),
        "removed_obligations": removed_obligations,
        "added_legal_references": sorted(new_refs.keys() - old_refs.keys()),
        "removed_legal_references": sorted(old_refs.keys() - new_refs.keys()),
        "changed_legal_references": changed_refs,
    }
