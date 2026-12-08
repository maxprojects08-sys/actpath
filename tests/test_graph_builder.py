"""Tests for the source-grounded, deterministic legal graph build."""

import json
from pathlib import Path

import pytest
import relate

from scripts.build_graph import create_database, load_graph_data


DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"


def test_legal_data_has_sources_and_valid_relationships():
    data = load_graph_data(DATA_FILE)
    node_ids = {node["id"] for node in data["nodes"]}
    assert len(node_ids) == len(data["nodes"])
    assert all(node["source"] and node["article"] for node in data["nodes"])
    assert all(edge["from"] in node_ids and edge["to"] in node_ids for edge in data["edges"])


def test_builder_creates_queryable_graph(tmp_path):
    database = tmp_path / "ai_act.rl"
    node_count, edge_count = create_database(DATA_FILE, database)
    assert database.exists()

    with relate.connect(str(database)) as connection:
        counts = connection.execute("MATCH (n) RETURN count(n) AS count").single()
        rule = connection.execute(
            "MATCH (risk:RiskCategory {id: 'high_risk_annex_iii'}) "
            "-[:REQUIRES]->(obligation:Obligation {id: 'human_oversight'}) "
            "RETURN risk.effective_date AS applies, obligation.article AS article"
        ).single()

    assert counts["count"] == node_count
    assert edge_count > 0
    assert rule["applies"] == "2027-12-02"
    assert rule["article"] == "Article 14"


def test_validation_rejects_dangling_edges(tmp_path):
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    data["edges"].append({"from": "missing", "to": "ai_act", "type": "LINKS"})
    invalid_file = tmp_path / "invalid.json"
    invalid_file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown node"):
        load_graph_data(invalid_file)
