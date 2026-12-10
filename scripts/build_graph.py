"""Build the deterministic Relate graph from the reviewed legal JSON source."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

import relate

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from actpath.retrieval import VECTOR_DIMENSIONS, hashed_embedding  # noqa: E402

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


def source_fingerprint(path: Path = DEFAULT_SOURCE) -> str:
    """Return a SHA-256 of the legal JSON, line endings normalised for Windows/Linux checkouts."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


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
        connection.autocommit = False
        labels = sorted({node["label"] for node in data["nodes"]})
        for label in ["LegalNode", *labels]:
            connection.execute(
                f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE"
            )
        for node in data["nodes"]:
            properties = {key: value for key, value in node.items() if key != "label"}
            properties["kind"] = node["label"]
            if node["id"] == "ai_act":
                properties["graph_version"] = data.get("version", "unknown")
                properties["source_sha256"] = source_fingerprint(source)
            properties["embedding"] = hashed_embedding(" ".join((node["title"], node["summary"], node["article"], node.get("search_text", ""))))
            rendered = []
            for key, value in properties.items():
                literal = cypher_literal(value)
                if key == "embedding":
                    literal = f"vector({literal}, {VECTOR_DIMENSIONS}, FLOAT32)"
                rendered.append(f"{key}: {literal}")
            props = ", ".join(rendered)
            connection.execute(f"CREATE (n:{node['label']}:LegalNode {{{props}}})")
        for edge in data["edges"]:
            edge_properties = {key: value for key, value in edge.items() if key not in {"from", "type", "to"}}
            rendered_edge = ", ".join(f"{key}: {cypher_literal(value)}" for key, value in edge_properties.items())
            property_map = f" {{{rendered_edge}}}" if rendered_edge else ""
            connection.execute(
                "MATCH (source {id: " + cypher_literal(edge["from"]) + "}), "
                "(target {id: " + cypher_literal(edge["to"]) + "}) "
                f"CREATE (source)-[:{edge['type']}{property_map}]->(target)"
            )
        connection.execute(
            "CREATE VECTOR INDEX legal_node_embedding IF NOT EXISTS "
            "FOR (n:LegalNode) ON (n.embedding) "
            f"OPTIONS {{indexConfig: {{'vector.dimensions': {VECTOR_DIMENSIONS}, "
            "'vector.similarity_function': 'cosine'}}"
        )
        connection.execute(
            "CREATE FULLTEXT INDEX legal_node_text IF NOT EXISTS "
            "FOR (n:LegalNode) ON EACH [n.title, n.summary, n.search_text] "
            "OPTIONS {indexConfig: {'fulltext.analyzer': 'standard-folding'}}"
        )
        connection.execute(
            "CREATE INDEX legal_node_kind IF NOT EXISTS FOR (n:LegalNode) ON (n.kind)"
        )
        connection.commit()
    return len(data["nodes"]), len(data["edges"])


def database_matches_source(source: Path = DEFAULT_SOURCE, destination: Path = DEFAULT_DATABASE) -> bool:
    """Return whether an existing database was built from exactly this legal source.

    Both the declared data version and a SHA-256 of the JSON must match, so a
    committed `.rl` file can never silently drift from an edited source.
    """
    if not destination.exists():
        return False
    expected_version = load_graph_data(source).get("version")
    expected_hash = source_fingerprint(source)
    try:
        with relate.connect(str(destination), read_only=True) as connection:
            row = connection.execute(
                "MATCH (law:Law {id: 'ai_act'}) "
                "RETURN law.graph_version AS version, law.source_sha256 AS source_sha256"
            ).single()
        return (
            bool(row)
            and row["version"] == expected_version
            and row["source_sha256"] == expected_hash
        )
    except relate.Error:
        return False


def rebuild_canonical(source: Path = DEFAULT_SOURCE, destination: Path = DEFAULT_DATABASE) -> bool:
    """Rebuild the canonical Relate database only when it is missing or stale."""
    if destination.is_file() and database_matches_source(source, destination):
        return False
    create_database(source, destination)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    node_count, edge_count = create_database(args.source, args.output)
    print(f"Built {args.output} with {node_count} nodes and {edge_count} relationships.")


if __name__ == "__main__":
    main()
