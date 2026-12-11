"""The "Connect with Neo4j tools" README section shows real query output; keep it equal to the store."""

from __future__ import annotations

import re
from pathlib import Path

import relate

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _section(title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## )", README, re.S | re.M)
    assert match, f"README section {title!r} not found"
    return match.group(1)


def test_neo4j_section_counts_and_article5_path_match_the_store() -> None:
    section = _section("Connect with Neo4j tools")
    connection = relate.connect(str(ROOT / "data" / "ai_act.rl"), read_only=True)
    try:
        nodes = connection.execute("MATCH (n) RETURN count(n) AS n").single()["n"]
        relationships = connection.execute("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]
        row = connection.execute(
            "MATCH p=(:RiskCategory {id: 'prohibited_practices'})-[:INCLUDES]->"
            "(practice:ProhibitedPractice {id: 'prohibited_article5_f'})-[:APPLIES_FROM]->(date:ApplicationDate) "
            "RETURN [n IN nodes(p) | n.id] AS path, practice.article AS article, date.effective_date AS applies_from"
        ).single()
    finally:
        connection.close()
    assert re.findall(r"^nodes\n(\d+)$", section, re.M) == [str(nodes)] * 2
    assert re.findall(r"^relationships\n(\d+)$", section, re.M) == [str(relationships)]
    assert f"[[{nodes}]]" in section
    assert f"# {nodes}" in section
    expected = (
        "[" + ", ".join(f'"{node_id}"' for node_id in row["path"]) + "]"
        f', "{row["article"]}", "{row["applies_from"]}"'
    )
    assert expected in section
