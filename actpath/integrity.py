"""Graph integrity checks for the canonical ActPath legal graph.

Validates ``data/ai_act.json`` (the reviewed source of truth) and, when the
Relate store is available, cross-checks that ``data/ai_act.rl`` contains the
same nodes and relationships. Read-only: this module never mutates data.

Findings are classified as:
- ``error``   -> structural problems that must be fixed in the source data;
- ``warning`` -> policy observations worth reviewing (e.g. orphan nodes);
- ``info``    -> informational notes (e.g. README count claims).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data" / "ai_act.json"
DEFAULT_DATABASE = ROOT / "data" / "ai_act.rl"

# Labels whose nodes carry a concrete legal duty (must cite an article + source).
DUTY_LABELS = ("Obligation", "ProhibitedPractice")

# README.md claims these counts; keep in sync with Codex-owned edits to the README.
README_NODE_CLAIM = 1838
README_EDGE_CLAIM = 4199


def load_source(path: Path = DEFAULT_SOURCE) -> dict[str, Any]:
    """Load the reviewed legal JSON graph source."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _finding(findings: list[dict[str, Any]], severity: str, check: str, message: str) -> None:
    findings.append({"severity": severity, "check": check, "message": message})


def check_json(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Run every structural check on the JSON graph source and return findings."""
    findings: list[dict[str, Any]] = []
    nodes = data.get("nodes", [])
    edges = data.get("edges", [])
    node_ids = [node.get("id") for node in nodes]
    id_set = set(node_ids)

    # --- duplicate ids -----------------------------------------------------
    duplicates = sorted(id_ for id_, count in Counter(node_ids).items() if count > 1)
    for duplicate in duplicates:
        _finding(findings, "error", "duplicate_ids", f"Duplicate node id: {duplicate!r}")
    if not duplicates:
        _finding(findings, "pass", "duplicate_ids", f"No duplicate ids among {len(node_ids)} nodes.")

    # --- dangling edges ----------------------------------------------------
    dangling = [
        edge for edge in edges
        if edge.get("from") not in id_set or edge.get("to") not in id_set
    ]
    for edge in dangling:
        _finding(
            findings, "error", "dangling_edges",
            f"Edge {edge.get('type')} references unknown node: {edge.get('from')!r} -> {edge.get('to')!r}",
        )
    if not dangling:
        _finding(findings, "pass", "dangling_edges", f"All {len(edges)} edges reference known nodes.")

    index = {node["id"]: node for node in nodes if node.get("id") in id_set}
    outgoing: dict[str, list[tuple[str, str]]] = {}
    incoming: dict[str, list[tuple[str, str]]] = {}
    for edge in edges:
        outgoing.setdefault(edge["from"], []).append((edge["type"], edge["to"]))
        incoming.setdefault(edge["to"], []).append((edge["from"], edge["type"]))

    # --- citation fields ---------------------------------------------------
    missing_citation = [
        node["id"] for node in nodes
        if node.get("label") in DUTY_LABELS
        and (not str(node.get("source", "")).strip() or not str(node.get("article", "")).strip())
    ]
    for node_id in missing_citation:
        _finding(findings, "error", "citations", f"{node_id}: duty node without a non-empty source/article citation.")
    if not missing_citation:
        _finding(findings, "pass", "citations", "Every Obligation and ProhibitedPractice cites a source and an article.")

    # --- links from decision data to verbatim legal text ------------------
    grounded_labels = {"Obligation", "ProhibitedPractice", "AnnexIIIPoint", "Exception", "ApplicationDate"}
    ungrounded = [
        node["id"] for node in nodes
        if node.get("label") in grounded_labels
        and not any(kind == "GROUNDED_IN" for kind, _target in outgoing.get(node["id"], []))
    ]
    for node_id in ungrounded:
        _finding(findings, "error", "grounded_in", f"Decision node {node_id} has no GROUNDED_IN link to official text.")
    if not ungrounded:
        _finding(findings, "pass", "grounded_in", "Every decision node links to official text.")

    # --- obligation wiring -------------------------------------------------
    obligations = [node for node in nodes if node.get("label") == "Obligation"]
    no_binds = [
        node["id"] for node in obligations
        if not any(kind == "BINDS" and index.get(target, {}).get("label") == "Role"
                   for kind, target in outgoing.get(node["id"], []))
    ]
    for node_id in no_binds:
        _finding(findings, "error", "obligation_role_binding", f"Obligation {node_id} has no BINDS edge to a Role.")
    no_date = [
        node["id"] for node in obligations
        if not any(kind == "APPLIES_FROM" and index.get(target, {}).get("label") == "ApplicationDate"
                   for kind, target in outgoing.get(node["id"], []))
    ]
    for node_id in no_date:
        _finding(findings, "error", "obligation_date", f"Obligation {node_id} has no APPLIES_FROM edge to an ApplicationDate.")
    if not no_binds and not no_date:
        _finding(findings, "pass", "obligation_wiring", f"All {len(obligations)} Obligations bind a Role and have an APPLIES_FROM date.")

    # --- needs_review flag -------------------------------------------------
    missing_review = [node["id"] for node in nodes if "needs_review" not in node]
    for node_id in missing_review:
        label = index.get(node_id, {}).get("label", "?")
        severity = "error" if label in DUTY_LABELS else "warning"
        _finding(
            findings, severity, "needs_review",
            f"Node {node_id} ({label}) does not declare needs_review explicitly.",
        )
    flagged = [node["id"] for node in nodes if node.get("needs_review") is True]
    _finding(
        findings, "pass", "needs_review_summary",
        f"{len(flagged)} node(s) flagged needs_review=true: {', '.join(flagged) if flagged else 'none'}.",
    )

    # --- orphan nodes ------------------------------------------------------
    orphans = [node_id for node_id in id_set if not outgoing.get(node_id) and not incoming.get(node_id)]
    for node_id in sorted(orphans):
        label = index[node_id].get("label", "?")
        _finding(findings, "warning", "orphan_nodes", f"Orphan node {node_id} ({label}) has no edges at all.")
    if not orphans:
        _finding(findings, "pass", "orphan_nodes", "No orphan nodes.")

    # --- counts vs README claims -------------------------------------------
    actual_nodes, actual_edges = len(nodes), len(edges)
    if actual_nodes != README_NODE_CLAIM:
        _finding(findings, "info", "readme_counts",
                 f"README claims {README_NODE_CLAIM} nodes but ai_act.json has {actual_nodes}; README update needed.")
    if actual_edges != README_EDGE_CLAIM:
        _finding(findings, "info", "readme_counts",
                 f"README claims {README_EDGE_CLAIM} relationships but ai_act.json has {actual_edges}; README update needed.")
    if actual_nodes == README_NODE_CLAIM and actual_edges == README_EDGE_CLAIM:
        _finding(findings, "pass", "readme_counts",
                 f"Counts match README claims: {actual_nodes} nodes, {actual_edges} relationships.")

    return findings


def check_relate_store(database: Path = DEFAULT_DATABASE, data: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Cross-check the built Relate store against the JSON source (read-only)."""
    findings: list[dict[str, Any]] = []
    database = Path(database)
    if not database.is_file():
        _finding(findings, "warning", "relate_store",
                 f"Relate store not found at {database}; run `python scripts/build_graph.py`.")
        return findings
    try:
        import relate
    except ImportError:  # pragma: no cover - environment without relate-db
        _finding(findings, "warning", "relate_store", "relate-db is not installed; skipped store cross-check.")
        return findings

    data = data if data is not None else load_source()
    expected_nodes = len(data["nodes"])
    expected_edges = len(data["edges"])
    try:
        with relate.connect(str(database.resolve()), read_only=True) as connection:
            node_count = _scalar(connection, "MATCH (n) RETURN count(n) AS total")
            rel_count = _scalar(connection, "MATCH ()-[r]->() RETURN count(r) AS total")
            sample = _scalar(
                connection,
                "MATCH (o:Obligation) WHERE NOT (o)-[:BINDS]->(:Role) RETURN count(o) AS total",
            )
            dup = _scalar(
                connection,
                "MATCH (n) WITH n.id AS id, count(*) AS c WHERE c > 1 RETURN count(id) AS total",
            )
            ungrounded = _scalar(
                connection,
                "MATCH (n) WHERE (n:Obligation OR n:ProhibitedPractice OR n:AnnexIIIPoint "
                "OR n:Exception OR n:ApplicationDate) AND NOT (n)-[:GROUNDED_IN]->() "
                "RETURN count(n) AS total",
            )
    except Exception as exc:  # pragma: no cover - depends on engine errors
        _finding(findings, "error", "relate_store", f"Could not query the Relate store: {exc}")
        return findings

    if node_count != expected_nodes:
        _finding(findings, "error", "relate_store",
                 f"Store has {node_count} nodes but ai_act.json declares {expected_nodes}; rebuild required.")
    if rel_count != expected_edges:
        _finding(findings, "error", "relate_store",
                 f"Store has {rel_count} relationships but ai_act.json declares {expected_edges}; rebuild required.")
    if sample:
        _finding(findings, "error", "relate_store",
                 f"Store contains {sample} Obligation node(s) without a BINDS edge to a Role.")
    if dup:
        _finding(findings, "error", "relate_store",
                 f"Store contains {dup} duplicated node id(s) despite uniqueness constraints.")
    if ungrounded:
        _finding(findings, "error", "relate_store",
                 f"Store contains {ungrounded} decision node(s) without GROUNDED_IN edges.")
    if node_count == expected_nodes and rel_count == expected_edges and not sample and not dup and not ungrounded:
        _finding(findings, "pass", "relate_store",
                 f"Relate store matches the source: {node_count} nodes, {rel_count} relationships, "
                 "no unbound obligations, no duplicate ids.")
    return findings


def _scalar(connection: Any, query: str) -> int:
    cursor = connection.execute(query, {})
    for record in cursor.fetch(1):
        for key in cursor.keys():
            value = record[key]
            if isinstance(value, bool):
                continue
            if isinstance(value, int):
                return value
    return 0


def validate(source: Path = DEFAULT_SOURCE, database: Path | None = DEFAULT_DATABASE) -> dict[str, Any]:
    """Run all checks and return a structured report."""
    data = load_source(source)
    findings = check_json(data)
    if database is not None:
        findings.extend(check_relate_store(database, data))
    errors = [item for item in findings if item["severity"] == "error"]
    warnings = [item for item in findings if item["severity"] == "warning"]
    labels = Counter(node["label"] for node in data["nodes"])
    relations = Counter(edge["type"] for edge in data["edges"])
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "findings": findings,
        "counts": {
            "nodes": len(data["nodes"]),
            "relationships": len(data["edges"]),
            "labels": dict(labels),
            "relationship_types": dict(relations),
        },
    }


SEVERITY_ICONS = {"error": "ERROR  ", "warning": "WARN   ", "pass": "OK     ", "info": "INFO   "}


def format_report(report: dict[str, Any]) -> str:
    """Render a human-readable report for terminals and CI logs."""
    lines: list[str] = []
    counts = report["counts"]
    lines.append("ActPath graph integrity report")
    lines.append("=" * 40)
    lines.append(f"Source nodes: {counts['nodes']} | relationships: {counts['relationships']}")
    lines.append(f"Labels: {', '.join(f'{k}={v}' for k, v in sorted(counts['labels'].items()))}")
    lines.append("")
    ordered = {"error": 0, "warning": 1, "info": 2, "pass": 3}
    for finding in sorted(report["findings"], key=lambda item: ordered.get(item["severity"], 9)):
        icon = SEVERITY_ICONS.get(finding["severity"], "?")
        lines.append(f"[{icon}] {finding['check']}: {finding['message']}")
    lines.append("")
    error_count = len(report["errors"])
    warning_count = len(report["warnings"])
    verdict = "PASSED" if report["ok"] else "FAILED"
    lines.append(f"Result: {verdict} — {error_count} error(s), {warning_count} warning(s).")
    return "\n".join(lines)
