"""Build the deterministic Relate graph from the reviewed legal JSON source."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

import relate
from actpath.retrieval import VECTOR_DIMENSIONS, hashed_embedding

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data" / "ai_act.json"
DEFAULT_DATABASE = ROOT / "data" / "ai_act.rl"
SAFE_IDENTIFIER = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
REQUIRED_NODE_FIELDS = {"id", "label", "title", "summary", "source", "article"}


def load_graph_data(path: Path = DEFAULT_SOURCE) -> dict[str, Any]:
    """Load and validate graph source data before writing anything."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data.get("nodes"), list) or not isinstance(data.get("edges"), list):
        raise ValueError("Graph source must contain node and edge lists")

    node_ids: set[str] = set()
    for node in data["nodes"]:
        missing = REQUIRED_NODE_FIELDS - node.keys()
        if missing:
            raise ValueError(f"Node is missing required fields: {sorted(missing)}")
        if not SAFE_IDENTIFIER.fullmatch(node["id"]):
            raise ValueError(f"Unsafe node id: {node['id']!r}")
        if not SAFE_IDENTIFIER.fullmatch(node["label"]):
            raise ValueError(f"Unsafe node label: {node['label']!r}")
        if not node["source"].strip():
            raise ValueError(f"Node {node['id']} has no legal source")
        if node["id"] in node_ids:
            raise ValueError(f"Duplicate node id: {node['id']}")
        node_ids.add(node["id"])

    for edge in data["edges"]:
        if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
            raise ValueError(f"Edge references an unknown node: {edge}")
        if not SAFE_IDENTIFIER.fullmatch(edge.get("type", "")):
            raise ValueError(f"Unsafe edge type: {edge.get('type')!r}")
    return data


def cypher_literal(value: Any) -> str:
    """Return a safe Cypher literal for the JSON scalar types used in this graph."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(cypher_literal(item) for item in value) + "]"
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"
    raise TypeError(f"Unsupported graph property value: {type(value).__name__}")


def create_database(source: Path = DEFAULT_SOURCE, destination: Path = DEFAULT_DATABASE) -> tuple[int, int]:
    """Rebuild the database from scratch, in stable source order."""
    data = load_graph_data(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()

    with relate.connect(str(destination)) as connection:
        for node in data["nodes"]:
            properties = {key: value for key, value in node.items() if key != "label"}
            properties["kind"] = node["label"]
            properties["embedding"] = hashed_embedding(" ".join((node["title"], node["summary"], node["article"])))
            rendered = []
            for key, value in properties.items():
                literal = cypher_literal(value)
                if key == "embedding":
                    literal = f"vector({literal}, {VECTOR_DIMENSIONS}, FLOAT32)"
                rendered.append(f"{key}: {literal}")
            props = ", ".join(rendered)
            connection.execute(f"CREATE (n:{node['label']}:LegalNode {{{props}}})")
        for edge in data["edges"]:
            connection.execute(
                "MATCH (source {id: " + cypher_literal(edge["from"]) + "}), "
                "(target {id: " + cypher_literal(edge["to"]) + "}) "
                f"CREATE (source)-[:{edge['type']}]->(target)"
            )
        connection.execute(
            "CREATE VECTOR INDEX legal_node_embedding IF NOT EXISTS "
            "FOR (n:LegalNode) ON (n.embedding) "
            f"OPTIONS {{indexConfig: {{'vector.dimensions': {VECTOR_DIMENSIONS}, "
            "'vector.similarity_function': 'cosine'}}"
        )
        connection.execute(
            "CREATE FULLTEXT INDEX legal_node_text IF NOT EXISTS "
            "FOR (n:LegalNode) ON EACH [n.title, n.summary] "
            "OPTIONS {indexConfig: {'fulltext.analyzer': 'standard-folding'}}"
        )
    return len(data["nodes"]), len(data["edges"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    node_count, edge_count = create_database(args.source, args.output)
    print(f"Built {args.output} with {node_count} nodes and {edge_count} relationships.")


if __name__ == "__main__":
    main()
