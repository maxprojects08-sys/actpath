"""Persist one user-requested audit per isolated Relate store."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import relate

from actpath.audit_types import AuditProfile, AuditResult

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIT_DIRECTORY = ROOT / "data" / "audits"


def save_audit(profile: AuditProfile, result: AuditResult, directory: Path = DEFAULT_AUDIT_DIRECTORY) -> Path:
    """Create a distinct local graph file; never mix audit nodes into legal data."""
    directory.mkdir(parents=True, exist_ok=True)
    audit_id = str(uuid4())
    destination = directory / f"{audit_id}.rl"
    with relate.connect(str(destination)) as connection:
        connection.execute(
            "CREATE (audit:Audit {id: $id, created_at: $created_at, system_name: $system_name, "
            "profile_json: $profile_json, status: $status, legal_notice: $legal_notice})",
            {
                "id": audit_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "system_name": result.system_name,
                "profile_json": json.dumps(asdict(profile), sort_keys=True),
                "status": result.screening_status,
                "legal_notice": result.legal_notice,
            },
        )
        for finding in result.findings:
            connection.execute(
                "MATCH (audit:Audit {id: $id}) CREATE (audit)-[:HAS_FINDING]->(:AuditFinding {text: $text})",
                {"id": audit_id, "text": finding},
            )
        for evidence in result.obligations + result.transparency_obligations + result.related_sources:
            connection.execute(
                "MATCH (audit:Audit {id: $id}) CREATE (audit)-[:CITES]->(:AuditEvidence {title: $title, "
                "article: $article, source: $source, summary: $summary})",
                {
                    "id": audit_id,
                    "title": evidence.get("title", "Related legal text"),
                    "article": evidence.get("article", ""),
                    "source": evidence.get("source", ""),
                    "summary": evidence.get("summary", ""),
                },
            )
    return destination
