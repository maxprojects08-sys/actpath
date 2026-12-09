"""Company AI system inventory (portfolio .rl) and law-change blast-radius queries."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any

import relate

from actpath.audit_types import AuditProfile, AuditResult

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PORTFOLIO_DATABASE = ROOT / "data" / "audits" / "portfolio.rl"


def _applied_legal_references(result: AuditResult) -> dict[str, dict[str, str]]:
    """Extract legal nodes from the actual evidence paths and obligations applied to this system."""
    refs: dict[str, dict[str, str]] = {}
    for path in result.paths:
        for node in path.get("nodes", []):
            node_id = node.get("id")
            if not node_id:
                continue
            refs[node_id] = {
                "id": node_id,
                "type": node.get("type", "LegalNode"),
                "title": node.get("title", ""),
                "article": node.get("article", ""),
            }
    for item in [*result.obligations, *result.transparency_obligations]:
        item_id = item.get("obligation_id") or item.get("id")
        if item_id and item_id not in refs:
            refs[item_id] = {
                "id": item_id,
                "type": item.get("label", "Obligation"),
                "title": item.get("title", ""),
                "article": item.get("article", ""),
            }
    return refs


def _system_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", (name or "unnamed_system").casefold()).strip("_")
    return slug or "unnamed_system"


def _cleanup_on_new_failure(database: Path, existed_before: bool) -> None:
    if not existed_before:
        for artifact in database.parent.glob(f"{database.name}*"):
            artifact.unlink(missing_ok=True)


def register_system_in_portfolio(
    profile: AuditProfile,
    result: AuditResult,
    *,
    portfolio_db: Path = DEFAULT_PORTFOLIO_DATABASE,
    audit_path: str = "",
    depends_on: list[str] | None = None,
    model_name: str | None = None,
) -> str:
    """Register or update an AI system and its applied legal refs in portfolio .rl."""
    portfolio_db.parent.mkdir(parents=True, exist_ok=True)
    existed_before = portfolio_db.exists()
    system_name = result.system_name or profile.system_name.strip() or "Unnamed AI system"
    system_id = _system_id(system_name)
    refs = _applied_legal_references(result)
    status = result.risk_categories[0] if result.risk_categories else result.screening_status
    inferred_model = model_name or (
        "Third-party GPAI model" if profile.uses_third_party_gpai_model
        else "General-purpose AI model" if (profile.uses_gpai_model or profile.provides_gpai_model)
        else ""
    )

    try:
        with relate.connect(str(portfolio_db.resolve())) as connection:
            connection.autocommit = False
            try:
                connection.execute(
                    "CREATE CONSTRAINT IF NOT EXISTS FOR (s:AISystem) REQUIRE s.id IS UNIQUE"
                )
                connection.execute(
                    "CREATE CONSTRAINT IF NOT EXISTS FOR (r:LegalRef) REQUIRE r.id IS UNIQUE"
                )
                connection.execute(
                    "MERGE (s:AISystem {id: $id}) "
                    "SET s.name = $name, s.role = $role, s.description = $description, "
                    "    s.intended_purpose = $intended_purpose, s.status = $status, "
                    "    s.last_screened_at = $screened_at, s.audit_path = $audit_path",
                    {
                        "id": system_id,
                        "name": system_name,
                        "role": profile.role,
                        "description": profile.system_description,
                        "intended_purpose": profile.intended_purpose,
                        "status": status,
                        "screened_at": datetime.now(timezone.utc).isoformat(),
                        "audit_path": audit_path,
                    },
                )
                connection.execute(
                    "MATCH (s:AISystem {id: $id})-[rel:APPLIES_RULE]->() DELETE rel",
                    {"id": system_id},
                )
                for ref in refs.values():
                    connection.execute(
                        "MATCH (s:AISystem {id: $id}) "
                        "MERGE (r:LegalRef {id: $ref_id}) "
                        "SET r.article = CASE WHEN coalesce(r.article, '') = '' THEN $article ELSE r.article END, "
                        "    r.title = CASE WHEN coalesce(r.title, '') = '' THEN $title ELSE r.title END, "
                        "    r.kind = CASE WHEN coalesce(r.kind, '') = '' THEN $kind ELSE r.kind END "
                        "CREATE (s)-[:APPLIES_RULE]->(r)",
                        {
                            "id": system_id,
                            "ref_id": ref["id"],
                            "article": ref.get("article", ""),
                            "title": ref.get("title", ""),
                            "kind": ref.get("type", "LegalNode"),
                        },
                    )
                if inferred_model:
                    connection.execute(
                        "MATCH (s:AISystem {id: $id}) "
                        "MERGE (m:VendorModel {name: $model_name}) "
                        "MERGE (s)-[:USES_MODEL]->(m)",
                        {"id": system_id, "model_name": inferred_model},
                    )
                for upstream_name in depends_on or []:
                    upstream_id = _system_id(upstream_name)
                    if upstream_id != system_id:
                        connection.execute(
                            "MATCH (s:AISystem {id: $id}), (up:AISystem {id: $up_id}) "
                            "MERGE (s)-[:DEPENDS_ON]->(up)",
                            {"id": system_id, "up_id": upstream_id},
                        )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
    except Exception:
        _cleanup_on_new_failure(portfolio_db, existed_before)
        raise
    return system_id


def list_portfolio_systems(portfolio_db: Path = DEFAULT_PORTFOLIO_DATABASE) -> list[dict[str, Any]]:
    """List AI systems stored in the company portfolio graph in read-only mode."""
    if not portfolio_db.exists():
        return []
    with relate.connect(str(portfolio_db.resolve()), read_only=True) as connection:
        rows = connection.execute(
            "MATCH (s:AISystem) "
            "OPTIONAL MATCH (s)-[:APPLIES_RULE]->(r:LegalRef) "
            "OPTIONAL MATCH (s)-[:USES_MODEL]->(m:VendorModel) "
            "OPTIONAL MATCH (s)-[:DEPENDS_ON]->(up:AISystem) "
            "RETURN s.id AS id, s.name AS name, s.role AS role, s.status AS status, "
            "       s.last_screened_at AS last_screened_at, "
            "       count(DISTINCT r) AS rule_count, "
            "       collect(DISTINCT m.name) AS models, "
            "       collect(DISTINCT up.name) AS dependencies "
            "ORDER BY s.name"
        ).fetchall()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "role": row["role"],
            "status": row["status"],
            "last_screened_at": row["last_screened_at"],
            "rule_count": row["rule_count"],
            "models": [name for name in row["models"] if name],
            "dependencies": [name for name in row["dependencies"] if name],
        }
        for row in rows
    ]


def law_change_blast_radius(
    changed_legal_ids: list[str],
    portfolio_db: Path = DEFAULT_PORTFOLIO_DATABASE,
) -> list[dict[str, Any]]:
    """Find directly and downstream impacted AI systems for changed legal node IDs."""
    if not changed_legal_ids or not portfolio_db.exists():
        return []
    impacted: dict[str, dict[str, Any]] = {}
    with relate.connect(str(portfolio_db.resolve()), read_only=True) as connection:
        direct_rows = connection.execute(
            "MATCH (s:AISystem)-[:APPLIES_RULE]->(r:LegalRef) "
            "WHERE r.id IN $changed_ids "
            "RETURN s.id AS id, s.name AS name, s.role AS role, s.status AS status, "
            "       collect(DISTINCT r.id) AS matched_legal_ids, "
            "       collect(DISTINCT r.article) AS matched_articles "
            "ORDER BY s.name",
            {"changed_ids": sorted(set(changed_legal_ids))},
        ).fetchall()
        for row in direct_rows:
            impacted[row["id"]] = {
                "id": row["id"],
                "name": row["name"],
                "role": row["role"],
                "status": row["status"],
                "impact_type": "direct",
                "matched_legal_ids": sorted(item for item in row["matched_legal_ids"] if item),
                "matched_articles": sorted(item for item in row["matched_articles"] if item),
                "via_system": "",
            }
        downstream_rows = connection.execute(
            "MATCH (dep:AISystem)-[:DEPENDS_ON*1..3]->(direct:AISystem)-[:APPLIES_RULE]->(r:LegalRef) "
            "WHERE r.id IN $changed_ids "
            "RETURN dep.id AS id, dep.name AS name, dep.role AS role, dep.status AS status, "
            "       collect(DISTINCT direct.name) AS upstream_names, "
            "       collect(DISTINCT r.id) AS matched_legal_ids, "
            "       collect(DISTINCT r.article) AS matched_articles "
            "ORDER BY dep.name",
            {"changed_ids": sorted(set(changed_legal_ids))},
        ).fetchall()
        for row in downstream_rows:
            if row["id"] in impacted:
                continue
            impacted[row["id"]] = {
                "id": row["id"],
                "name": row["name"],
                "role": row["role"],
                "status": row["status"],
                "impact_type": "downstream",
                "matched_legal_ids": sorted(item for item in row["matched_legal_ids"] if item),
                "matched_articles": sorted(item for item in row["matched_articles"] if item),
                "via_system": ", ".join(sorted(item for item in row["upstream_names"] if item)),
            }
    return sorted(impacted.values(), key=lambda item: (0 if item["impact_type"] == "direct" else 1, item["name"]))


def law_change_blast_radius_graph(
    law_title: str,
    changed_legal_ids: list[str],
    portfolio_db: Path = DEFAULT_PORTFOLIO_DATABASE,
) -> dict[str, Any]:
    """Build a graph payload connecting a law change, affected provisions, direct systems, and DEPENDS_ON chains."""
    if not changed_legal_ids or not portfolio_db.exists():
        return {"nodes": [], "relationships": []}
    nodes: dict[str, dict[str, Any]] = {}
    relationships: dict[tuple[str, str, str], dict[str, str]] = {}
    with relate.connect(str(portfolio_db.resolve()), read_only=True) as connection:
        direct_rows = connection.execute(
            "MATCH (s:AISystem)-[:APPLIES_RULE]->(r:LegalRef) "
            "WHERE r.id IN $changed_ids "
            "RETURN s.id AS sys_id, s.name AS sys_name, s.role AS sys_role, "
            "       r.id AS ref_id, r.title AS ref_title, r.article AS ref_article",
            {"changed_ids": sorted(set(changed_legal_ids))},
        ).fetchall()
        if not direct_rows:
            return {"nodes": [], "relationships": []}
        nodes["law_change"] = {
            "id": "law_change",
            "type": "LawChange",
            "title": law_title,
            "article": "Law amendment",
        }
        direct_ids: set[str] = set()
        for row in direct_rows:
            ref_id = row["ref_id"]
            sys_id = row["sys_id"]
            direct_ids.add(sys_id)
            nodes.setdefault(ref_id, {
                "id": ref_id,
                "type": "LegalRef",
                "title": row["ref_title"] or ref_id,
                "article": row["ref_article"] or "",
            })
            nodes.setdefault(sys_id, {
                "id": sys_id,
                "type": "DirectSystem",
                "title": row["sys_name"],
                "article": f"Direct impact ({row['sys_role']})",
            })
            relationships[("law_change", "AFFECTS", ref_id)] = {
                "from": "law_change", "type": "AFFECTS", "to": ref_id,
            }
            relationships[(ref_id, "IMPACTS", sys_id)] = {
                "from": ref_id, "type": "IMPACTS", "to": sys_id,
            }
        chain_rows = connection.execute(
            "MATCH p=(dep:AISystem)-[:DEPENDS_ON*1..3]->(direct:AISystem)-[:APPLIES_RULE]->(r:LegalRef) "
            "WHERE r.id IN $changed_ids "
            "RETURN p",
            {"changed_ids": sorted(set(changed_legal_ids))},
        ).fetchall()
        for row in chain_rows:
            path = row["p"]
            path_nodes = path.nodes
            for node in path_nodes:
                props = node.properties
                nid = props.get("id", "")
                if not nid or nid in nodes:
                    continue
                nodes[nid] = {
                    "id": nid,
                    "type": "DirectSystem" if nid in direct_ids else "DownstreamSystem",
                    "title": props.get("name", nid),
                    "article": f"Downstream via DEPENDS_ON ({props.get('role', '')})",
                }
            id_by_engine = {node.id: node.properties.get("id", "") for node in path_nodes}
            for rel in path.relationships:
                src = id_by_engine.get(rel.start_node, "")
                dst = id_by_engine.get(rel.end_node, "")
                if src and dst and src != dst and (rel.type == "DEPENDS_ON"):
                    relationships[(dst, "DOWNSTREAM_IMPACTS", src)] = {
                        "from": dst, "type": "DEPENDS_ON (upstream)", "to": src,
                    }
    return {"nodes": list(nodes.values()), "relationships": list(relationships.values())}
