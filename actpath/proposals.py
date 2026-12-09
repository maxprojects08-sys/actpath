"""Human-reviewed proposals stored outside the canonical legal graph."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import relate

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROPOSALS_DATABASE = ROOT / "data" / "proposals.rl"


def _proposal_key(kind: str, payload: dict[str, Any]) -> str:
    raw = json.dumps({"kind": kind, "payload": payload}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def propose(kind: str, payload: dict[str, Any], database: Path = DEFAULT_PROPOSALS_DATABASE) -> dict[str, Any]:
    """Create a pending proposal, blocking exact repeats that were previously rejected."""
    if kind not in {"fact_correction", "portfolio_system"}:
        raise ValueError(f"Unsupported proposal kind: {kind}")
    db = Path(database)
    db.parent.mkdir(parents=True, exist_ok=True)
    key = _proposal_key(kind, payload)
    with relate.connect(str(db.resolve())) as connection:
        connection.autocommit = False
        try:
            connection.execute("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Proposal) REQUIRE p.id IS UNIQUE")
            connection.execute("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Proposal) REQUIRE p.proposal_key IS UNIQUE")
            existing_rows = connection.execute(
                "MATCH (p:Proposal {proposal_key: $key}) "
                "RETURN p.id AS id, p.status AS status, p.kind AS kind, p.payload_json AS payload_json LIMIT 1",
                {"key": key},
            ).fetchall()
            existing = existing_rows[0] if existing_rows else None
            if existing:
                connection.commit()
                status = str(existing["status"])
                return {
                    "id": existing["id"], "kind": existing["kind"], "status": status,
                    "blocked": status == "rejected", "duplicate": True,
                    "message": "This exact proposal was rejected and is blocked." if status == "rejected"
                    else f"This proposal already exists with status {status}.",
                }
            proposal_id = f"proposal_{uuid4()}"
            connection.execute(
                "CREATE (p:Proposal {id: $id, proposal_key: $key, kind: $kind, status: 'pending', "
                "payload_json: $payload, created_at: $created_at, decided_at: null, decision_note: null})",
                {"id": proposal_id, "key": key, "kind": kind,
                 "payload": json.dumps(payload, sort_keys=True, ensure_ascii=False),
                 "created_at": datetime.now(timezone.utc).isoformat()},
            )
            connection.commit()
            return {"id": proposal_id, "kind": kind, "status": "pending", "blocked": False, "duplicate": False}
        except Exception:
            connection.rollback()
            raise


def propose_fact_correction(
    audit_id: str, current_facts: dict[str, Any], proposed_facts: dict[str, Any],
    rationale: str, database: Path = DEFAULT_PROPOSALS_DATABASE,
) -> dict[str, Any]:
    """Submit an agent-suggested fact correction for human review."""
    if not audit_id.strip() or not rationale.strip() or not proposed_facts:
        raise ValueError("An audit ID, proposed facts, and rationale are required.")
    return propose("fact_correction", {
        "audit_id": audit_id.strip(), "current_facts": current_facts,
        "proposed_facts": proposed_facts, "rationale": rationale.strip(),
    }, database)


def propose_portfolio_system(
    name: str, description: str, role: str, intended_purpose: str,
    database: Path = DEFAULT_PROPOSALS_DATABASE,
) -> dict[str, Any]:
    """Submit a proposed portfolio entry for human review."""
    if not name.strip() or not description.strip() or not intended_purpose.strip():
        raise ValueError("System name, description, and intended purpose are required.")
    if role.casefold() not in {"provider", "deployer"}:
        raise ValueError("Role must be provider or deployer.")
    return propose("portfolio_system", {
        "name": name.strip(), "description": description.strip(),
        "role": role.casefold(), "intended_purpose": intended_purpose.strip(),
    }, database)


def list_proposals(database: Path = DEFAULT_PROPOSALS_DATABASE) -> list[dict[str, Any]]:
    """Return pending, approved, and rejected proposals in creation order."""
    db = Path(database)
    if not db.is_file():
        return []
    with relate.connect(str(db.resolve()), read_only=True) as connection:
        rows = connection.execute(
            "MATCH (p:Proposal) RETURN p.id AS id, p.kind AS kind, p.status AS status, "
            "p.payload_json AS payload_json, p.created_at AS created_at, "
            "p.decided_at AS decided_at, p.decision_note AS decision_note ORDER BY created_at"
        ).fetchall()
    return [{
        "id": row["id"], "kind": row["kind"], "status": row["status"],
        "payload": json.loads(row["payload_json"]), "created_at": row["created_at"],
        "decided_at": row["decided_at"], "decision_note": row["decision_note"],
    } for row in rows]


def decide_proposal(
    proposal_id: str, decision: str, note: str = "", database: Path = DEFAULT_PROPOSALS_DATABASE,
) -> dict[str, Any]:
    """Approve or reject one pending proposal; decisions never mutate the legal graph."""
    status = decision.strip().casefold()
    if status not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected.")
    with relate.connect(str(Path(database).resolve())) as connection:
        connection.autocommit = False
        try:
            row = connection.execute(
                "MATCH (p:Proposal {id: $id}) RETURN p.status AS status", {"id": proposal_id},
            ).single()
            if not row:
                raise ValueError(f"Proposal not found: {proposal_id}")
            if row["status"] != "pending":
                raise ValueError(f"Proposal is already {row['status']} and cannot be changed.")
            connection.execute(
                "MATCH (p:Proposal {id: $id, status: 'pending'}) "
                "SET p.status = $status, p.decided_at = $decided_at, p.decision_note = $note",
                {"id": proposal_id, "status": status,
                 "decided_at": datetime.now(timezone.utc).isoformat(), "note": note.strip()},
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
    return {"id": proposal_id, "status": status, "decision_note": note.strip()}
