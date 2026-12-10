"""Pure JSON-ready serialization for the shared ActPath audit engine."""

from __future__ import annotations

from datetime import date
from typing import Any

from actpath.audit_types import AuditProfile, AuditResult
from actpath.presentation import article_sort_key, official_article_url, verdict_for_result


MAIN_NODE_TYPES = {
    "AnnexIIIArea", "AnnexIIIPoint", "RiskCategory", "Obligation", "Role", "Article",
    "ApplicationDate", "ProhibitedPractice", "Exception", "ExceptionCondition", "ExceptionTask",
    "Profiling", "ModelCategory", "LegalNote", "VoluntaryCode",
}


def _why(result: AuditResult) -> str:
    categories = " ".join(result.risk_categories).casefold()
    if "prohibited" in categories:
        return "The confirmed facts match a practice that may be prohibited under Article 5."
    if "general-purpose ai model provider" in categories:
        return "You indicated that you provide the general-purpose AI model itself, so Chapter V duties may apply."
    if "high-risk product ai" in categories:
        return "You indicated that the AI is part of a regulated product covered by Annex I."
    if "high-risk ai system" in categories:
        return "The confirmed use matches a high-impact activity listed in Annex III."
    if "article 6(3)" in categories:
        return "The confirmed facts meet the limited Article 6(3) exception conditions for the selected activity."
    if "transparency" in categories:
        return "The confirmed facts trigger one or more transparency duties under Article 50."
    return "No higher-risk trigger was selected from the supplied facts. Other Act requirements may still apply."


def _evidence_graph(paths: list[dict[str, Any]], *, main_chain: bool) -> dict[str, list[dict[str, Any]]]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[tuple[str, str, str], dict[str, str]] = {}
    for path in paths:
        for node in path.get("nodes", []):
            if main_chain and node.get("type") not in MAIN_NODE_TYPES:
                continue
            node_id = str(node.get("id", ""))
            if not node_id:
                continue
            article = str(node.get("article", "") or "")
            nodes[node_id] = {
                "id": node_id,
                "type": str(node.get("type", "LegalNode")),
                "title": str(node.get("title", "")),
                "plain_title": str(node.get("plain_title") or node.get("title", "")),
                "article": article,
                "effective_date": node.get("effective_date"),
                "eurlex_url": node.get("source_url") or official_article_url(article),
            }
        for relationship in path.get("relationships", []):
            edge = {
                "from": str(relationship.get("from", "")),
                "to": str(relationship.get("to", "")),
                "type": str(relationship.get("type", "")),
            }
            if edge["from"] and edge["to"]:
                edges[(edge["from"], edge["to"], edge["type"])] = edge
    kept_edges = [edge for edge in edges.values() if edge["from"] in nodes and edge["to"] in nodes]
    return {"nodes": list(nodes.values()), "edges": kept_edges}


def _duties(result: AuditResult, as_of: date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    unique: dict[str, dict[str, Any]] = {}
    verified_ids = {
        node.get("id")
        for path in result.paths if path.get("verified")
        for node in path.get("nodes", []) if node.get("type") == "Obligation"
    }
    original_by_current = {
        str(impact.get("current_date")): str(impact.get("original_date"))
        for impact in result.date_impacts
        if impact.get("current_date") and impact.get("original_date")
    }
    for item in [*result.obligations, *result.transparency_obligations]:
        duty_id = str(item.get("obligation_id") or item.get("id") or "")
        if not duty_id:
            continue
        article = str(item.get("article", ""))
        raw_effective = item.get("applies_from") or item.get("effective_date") or ""
        effective = str(raw_effective)
        try:
            effective_date = date.fromisoformat(effective) if effective else None
        except ValueError:
            effective_date = None
        unique.setdefault(duty_id, {
            "id": duty_id,
            "plain_title": str(item.get("plain_title") or item.get("title", "Applicable duty")),
            "plain_summary": str(item.get("plain_summary") or item.get("summary", "Review the cited provision.")),
            "article": article,
            "eurlex_url": item.get("source_url") or official_article_url(article),
            "applies_from": effective if effective_date else None,
            "applies_from_all": [effective] if effective_date else [],
            "original_applies_from": original_by_current.get(effective),
            "in_force_on_as_of": bool(effective_date and effective_date <= as_of),
            "role_id": item.get("role_id"),
            "verified": bool(item.get("evidence_certain") and duty_id in verified_ids),
        })
    duties = sorted(unique.values(), key=article_sort_key)
    groups: dict[str, list[dict[str, Any]]] = {}
    for duty in duties:
        groups.setdefault(duty["applies_from"] or "unspecified", []).append(duty)
    by_deadline = []
    for due, items in sorted(groups.items(), key=lambda pair: (pair[0] == "unspecified", pair[0])):
        parsed = date.fromisoformat(due) if due != "unspecified" else None
        days = (parsed - as_of).days if parsed else None
        status = "unspecified" if parsed is None else "in_force" if days is not None and days <= 0 else "upcoming"
        heading = "Date not specified" if parsed is None else "In force now" if days is not None and days <= 0 else f"Starts in {days} days"
        by_deadline.append({"date": due if parsed else None, "heading": heading,
                            "countdown_days": days, "status": status,
                            "duty_ids": [item["id"] for item in items]})
    return duties, by_deadline


def serialize_audit(
    result: AuditResult,
    profile: AuditProfile,
    *,
    graph_version: str = "unknown",
    node_count: int = 0,
    relationship_count: int = 0,
    relate_version: str = "unknown",
    needs_more_fact: dict[str, Any] | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Return the stable transport contract used by both FastAPI and Streamlit."""
    reference_day = today or date.fromisoformat(profile.as_of_date) if profile.as_of_date else today or date.today()
    label, _, _ = verdict_for_result(result)
    headline = result.risk_categories[0] if result.risk_categories else result.screening_status
    category_claim = next((claim for claim in result.conclusions
                           if claim.get("kind") == "category" and claim.get("value") == headline), None)
    verified = bool(category_claim.get("certain")) if category_claim else bool(result.conclusions)
    colors = {"PROHIBITED": "red", "HIGH-RISK": "orange", "TRANSPARENCY": "yellow",
              "MINIMAL": "green", "NOT HIGH-RISK": "green", "GPAI": "blue"}
    duties, duties_by_deadline = _duties(result, reference_day)
    cited_articles = [*result.obligations, *result.transparency_obligations, *result.related_sources]
    cited_articles.extend(node for path in result.paths for node in path.get("nodes", []))
    articles = sorted({str(item.get("article", "")) for item in cited_articles if item.get("article")},
                      key=lambda value: article_sort_key({"article": value}))
    date_changes = []
    for impact in result.date_impacts:
        path_nodes = impact.get("path", {}).get("nodes", [])
        by_id = {node.get("id"): node for node in path_nodes}
        original = next((node for node in path_nodes if str(node.get("id", "")).endswith("_original")), None)
        current = next((node for node in path_nodes if node.get("id") not in by_id or
                        not str(node.get("id", "")).endswith("_original") and node.get("type") == "ApplicationDate"), None)
        if original and current:
            date_changes.append({"duty_id": impact.get("risk_id", ""),
                                "original_date": original.get("effective_date"),
                                "current_date": current.get("effective_date")})
    return {
        "verdict": {"label": label, "plain_label": headline, "why": _why(result),
                    "legal_basis": articles, "colour_key": colors.get(label, "green"), "verified": verified},
        "needs_more_fact": needs_more_fact,
        "duties": duties,
        "duties_by_deadline": duties_by_deadline,
        "omnibus_changes": date_changes,
        "evidence_graph": {"main_chain": _evidence_graph(result.paths, main_chain=True),
                           "full": _evidence_graph(result.paths, main_chain=False)},
        "provenance": {"query_count": len(result.query_runs),
                       "total_ms": round(sum(float(item.get("duration_ms", 0)) for item in result.query_runs), 3),
                       "queries": [{"name": item.get("name", ""), "rows": item.get("row_count", 0),
                                    "ms": float(item.get("duration_ms", 0)), "cypher": item.get("cypher", "")}
                                   for item in result.query_runs]},
        "meta": {"graph_version": graph_version, "nodes": node_count,
                 "relationships": relationship_count, "as_of_date": result.as_of_date,
                 "as_known_on": result.as_known_on, "relate_version": relate_version},
        "cypher_queries": len(result.query_runs),
    }
