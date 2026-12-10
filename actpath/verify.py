"""Verify the shipped Relate store and report the decision and legal-text layers."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import time
from typing import Any

from actpath.db import read_connection
from actpath.retrieval import hashed_embedding
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE, source_fingerprint

TEXT_LABELS = {"Definition", "ExternalReference", "OmnibusArticle", "Penalty"}
HEADLINE_QUERIES: tuple[tuple[str, str, dict[str, Any]], ...] = (
    (
        "annex_iii_classification",
        "MATCH (point:AnnexIIIPoint {point_code: $point_code})-[:PART_OF]->"
        "(area:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory) "
        "RETURN point.id AS point_id, risk.id AS risk_id, risk.title AS risk_title LIMIT 5",
        {"point_code": "4(a)"},
    ),
    (
        "annex_iii_deployer_duties",
        "MATCH (point:AnnexIIIPoint {point_code: $point_code})-[:PART_OF]->"
        "(:AnnexIIIArea)-[:CLASSIFIED_AS]->(:RiskCategory)-[:REQUIRES]->"
        "(duty:Obligation)-[:BINDS]->(role:Role {intake_code: $role}) "
        "RETURN duty.id AS duty_id, duty.article AS article, role.id AS role_id "
        "ORDER BY article LIMIT 10",
        {"point_code": "4(a)", "role": "deployer"},
    ),
    (
        "digital_omnibus_amendments",
        "MATCH (amendment:OmnibusArticle)-[:AMENDS]->(target:LegalNode) "
        "RETURN amendment.id AS amendment_id, target.id AS provision_id, "
        "target.article AS article LIMIT 10",
        {},
    ),
    (
        "decision_duty_grounding",
        "MATCH (duty:Obligation {id: $duty_id})-[:GROUNDED_IN]->(text:LegalNode) "
        "RETURN duty.id AS duty_id, text.id AS text_id, text.article AS article LIMIT 10",
        {"duty_id": "deployer_human_oversight"},
    ),
    (
        "text_layer_index_search",
        "CALL { MATCH (node:LegalNode) SEARCH node IN "
        "(VECTOR INDEX legal_node_embedding FOR $embedding LIMIT 5) SCORE AS score "
        "RETURN node.id AS id, 'vector' AS search_type, score AS score "
        "UNION ALL MATCH (node:LegalNode) SEARCH node IN "
        "(FULLTEXT INDEX legal_node_text FOR $text_query LIMIT 5) SCORE AS score "
        "RETURN node.id AS id, 'fulltext' AS search_type, score AS score } "
        "RETURN id, search_type, score ORDER BY search_type, score DESC LIMIT 10",
        {
            "embedding": hashed_embedding("human oversight for job recruitment"),
            "text_query": "human oversight recruitment",
        },
    ),
)


def _is_text_label(label: str) -> bool:
    return label.startswith("Text") or label in TEXT_LABELS


def _store_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _indexes(connection: Any) -> list[dict[str, Any]]:
    return sorted(
        [
            {
                "name": str(row["name"]),
                "type": str(row["type"]),
                "entity_type": str(row["entityType"]),
                "labels_or_types": list(row["labelsOrTypes"] or []),
                "properties": list(row["properties"] or []),
                "state": str(row["state"]),
            }
            for row in connection.execute("SHOW INDEXES").fetchall()
        ],
        key=lambda item: (item["entity_type"], item["name"]),
    )


def verify_store(database: Path = DEFAULT_DATABASE, source: Path = DEFAULT_SOURCE) -> dict[str, Any]:
    """Return a read-only integrity report; failed checks set ok=false."""
    database, source = Path(database).resolve(), Path(source).resolve()
    errors: list[str] = []
    if not database.is_file():
        return {"ok": False, "errors": [f"Relate store not found: {database}"], "store_path": str(database)}
    if not source.is_file():
        return {"ok": False, "errors": [f"Graph source not found: {source}"], "store_path": str(database)}
    graph_data = json.loads(source.read_text(encoding="utf-8"))
    expected_hash = source_fingerprint(source)
    source_nodes = {str(node["id"]): str(node["label"]) for node in graph_data["nodes"]}
    source_labels = Counter(source_nodes.values())
    source_edge_counts = Counter(
        (str(edge["from"]), str(edge["to"]), str(edge["type"])) for edge in graph_data["edges"]
    )
    source_relationships = Counter(str(edge["type"]) for edge in graph_data["edges"])
    decision_relationships: Counter[str] = Counter()
    text_relationships: Counter[str] = Counter()
    cross_relationships: Counter[str] = Counter()

    with read_connection(database) as connection:
        metadata_row = connection.execute(
            "MATCH (law:Law {id: 'ai_act'}) "
            "RETURN law.graph_version AS graph_version, law.source_sha256 AS source_sha256"
        ).single()
        metadata = {
            "graph_version": str(metadata_row["graph_version"]) if metadata_row else None,
            "source_sha256": str(metadata_row["source_sha256"]) if metadata_row else None,
        }
        store_node_map: dict[str, str] = {}
        store_id_counts: Counter[str] = Counter()
        for row in connection.execute(
            "MATCH (node:LegalNode) RETURN node.id AS id, node.kind AS label ORDER BY id"
        ).fetchall():
            node_id = str(row["id"])
            store_node_map[node_id] = str(row["label"])
            store_id_counts[node_id] += 1
        node_counts = Counter(store_node_map.values())
        relationship_counts: Counter[str] = Counter()
        store_edge_counts: Counter[tuple[str, str, str]] = Counter()
        for row in connection.execute(
            "MATCH (source:LegalNode)-[relationship]->(target:LegalNode) "
            "RETURN source.id AS source_id, target.id AS target_id, "
            "type(relationship) AS relationship_type, count(relationship) AS relationship_count"
        ).fetchall():
            kind = str(row["relationship_type"])
            count = int(row["relationship_count"])
            relationship_counts[kind] += count
            edge_key = (str(row["source_id"]), str(row["target_id"]), kind)
            store_edge_counts[edge_key] += count
            source_layer = "text" if _is_text_label(source_nodes.get(str(row["source_id"]), "")) else "decision"
            target_layer = "text" if _is_text_label(source_nodes.get(str(row["target_id"]), "")) else "decision"
            target_counter = (
                text_relationships if source_layer == target_layer == "text"
                else decision_relationships if source_layer == target_layer == "decision"
                else cross_relationships
            )
            target_counter[kind] += count
        indexes = _indexes(connection)
        duplicate_ids = int(connection.execute(
            "MATCH (node:LegalNode) WITH node.id AS id, count(*) AS copies "
            "WHERE copies > 1 RETURN count(id) AS duplicate_count"
        ).single()["duplicate_count"])
        headline_queries = []
        for name, query, params in HEADLINE_QUERIES:
            started = time.perf_counter()
            rows = connection.execute(query, params).fetchall()
            headline_queries.append({
                "name": name,
                "rows": [{key: row[key] for key in row.keys()} for row in rows],
                "row_count": len(rows),
                "ms": round((time.perf_counter() - started) * 1000, 3),
            })

    store_nodes, store_relationships = sum(node_counts.values()), sum(relationship_counts.values())
    if metadata["graph_version"] != graph_data.get("version"):
        errors.append("Store graph_version differs from the graph source.")
    if metadata["source_sha256"] != expected_hash:
        errors.append("Store source_sha256 differs from the normalized graph-source SHA-256.")
    if node_counts != source_labels or store_node_map != source_nodes or store_id_counts != Counter(source_nodes.keys()):
        errors.append("Store node identities or per-label counts differ from the graph source.")
    if (relationship_counts != source_relationships or store_relationships != len(graph_data["edges"])
            or store_edge_counts != source_edge_counts):
        errors.append("Store relationship identities or per-type counts differ from the graph source.")
    if duplicate_ids:
        errors.append(f"Relate store contains {duplicate_ids} duplicate legal node IDs.")

    required_indexes = {
        ("VECTOR", "LegalNode", "embedding"),
        ("FULLTEXT", "LegalNode", "title"),
        ("FULLTEXT", "LegalNode", "summary"),
        ("FULLTEXT", "LegalNode", "search_text"),
        ("RANGE", "LegalNode", "id"),
        ("RANGE", "LegalNode", "kind"),
    }
    found_indexes = {
        (item["type"], label, prop)
        for item in indexes for label in item["labels_or_types"] for prop in item["properties"]
    }
    if required_indexes - found_indexes:
        errors.append(f"Required indexes missing: {sorted(required_indexes - found_indexes)}")
    if any(item["state"] != "ONLINE" for item in indexes):
        errors.append("One or more Relate indexes are not ONLINE.")
    if any(not item["rows"] for item in headline_queries):
        errors.append("A headline query returned no rows.")
    try:
        relate_version = version("relate-db")
    except PackageNotFoundError:
        relate_version = "unknown"
        errors.append("Could not read the installed relate-db version.")
    decision_labels = {key: value for key, value in node_counts.items() if not _is_text_label(key)}
    text_labels = {key: value for key, value in node_counts.items() if _is_text_label(key)}
    return {
        "ok": not errors,
        "errors": errors,
        "store_path": str(database),
        "store_bytes": database.stat().st_size,
        "store_sha256": _store_sha256(database),
        "source_path": str(source),
        "source_sha256": expected_hash,
        "graph_version": metadata["graph_version"],
        "relate_version": relate_version,
        "nodes": {"total": store_nodes, "by_label": dict(sorted(node_counts.items()))},
        "relationships": {"total": store_relationships, "by_type": dict(sorted(relationship_counts.items()))},
        "decision_layer": {
            "nodes": sum(decision_labels.values()),
            "by_label": dict(sorted(decision_labels.items())),
            "relationships_by_type": dict(sorted(decision_relationships.items())),
            "relationship_total": sum(decision_relationships.values()),
        },
        "text_layer": {
            "nodes": sum(text_labels.values()),
            "by_label": dict(sorted(text_labels.items())),
            "relationships_by_type": dict(sorted(text_relationships.items())),
            "relationship_total": sum(text_relationships.values()),
        },
        "cross_layer_relationships": {
            "total": sum(cross_relationships.values()),
            "by_type": dict(sorted(cross_relationships.items())),
        },
        "indexes": indexes,
        "headline_queries": headline_queries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify the ActPath Relate store without writes.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    args = parser.parse_args(argv)
    report = verify_store(args.database, args.source)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
