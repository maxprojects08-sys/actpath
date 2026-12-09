"""Persist and re-evaluate one user-requested audit per isolated Relate store."""

from __future__ import annotations

import json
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
            audits.append({"path": str(path), "id": row["id"], "created_at": row["created_at"],
                           "system_name": row["system_name"], "status": row["status"]})
        except relate.Error:
            continue
    return audits


def read_saved_audit(path: Path) -> dict[str, Any]:
    """Read a saved audit's profile and immutable snapshot from its own graph."""
    with relate.connect(str(path.resolve()), read_only=True) as connection:
        row = connection.execute(
            "MATCH (audit:Audit) RETURN audit.id AS id, audit.created_at AS created_at, "
            "audit.system_name AS system_name, audit.profile_json AS profile_json, "
            "audit.snapshot_json AS snapshot_json, audit.status AS status LIMIT 1"
        ).single()
    profile_values = json.loads(row["profile_json"])
    for key in ("annex_iii_areas", "annex_iii_points", "possible_prohibited_practices", "exception_task_codes"):
        profile_values[key] = tuple(profile_values.get(key, ()))
    return {
        "id": row["id"], "created_at": row["created_at"], "system_name": row["system_name"],
        "profile": AuditProfile(**profile_values),
        "snapshot": json.loads(row["snapshot_json"]), "status": row["status"], "path": str(path),
    }


def reevaluate_saved_audit(path: Path, legal_database: Path) -> dict[str, Any]:
    """Run the original facts against the current legal graph and compare snapshots."""
    saved = read_saved_audit(path)
    from actpath.audit import run_audit

    current = run_audit(saved["profile"], legal_database)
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
    return {
        "saved": saved, "result": current, "snapshot": new,
        "added_conclusions": sorted(set(new["risk_categories"]) - set(old.get("risk_categories", []))),
        "removed_conclusions": sorted(set(old.get("risk_categories", [])) - set(new["risk_categories"])),
        "added_obligations": sorted(new_duties - old_duties),
        "removed_obligations": sorted(old_duties - new_duties),
        "added_legal_references": sorted(new_refs.keys() - old_refs.keys()),
        "removed_legal_references": sorted(old_refs.keys() - new_refs.keys()),
        "changed_legal_references": changed_refs,
    }
