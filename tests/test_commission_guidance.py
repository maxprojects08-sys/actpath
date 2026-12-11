"""Commission examples stay visibly separate from binding statutory rules."""

from __future__ import annotations

import pytest

from pathlib import Path

import relate

from scripts.build_graph import DEFAULT_SOURCE, create_database, load_graph_data


@pytest.mark.slow
def test_commission_guidance_nodes_are_cited_and_link_to_statutory_rules(tmp_path: Path) -> None:
    data = load_graph_data(DEFAULT_SOURCE)
    guidance = [node for node in data["nodes"] if node["label"] == "CommissionGuidance"]
    assert len(guidance) == 10
    assert all(node.get("document_status") == "non_binding_guidance" for node in guidance)
    assert all(node.get("needs_review") is False for node in guidance)
    assert all(node.get("search_text") for node in guidance)

    edges = {(edge["from"], edge["type"], edge["to"]) for edge in data["edges"]}
    expected = {
        ("guidance_annex_iii_cv_format_conversion", "EXEMPLIFIES_BOUNDARY", "annex_iii_4a"),
        ("guidance_annex_iii_job_suitability_scoring", "EXEMPLIFIES", "annex_iii_4a"),
        ("guidance_annex_iii_emotion_education", "GUIDES", "prohibited_article5_f"),
        ("guidance_annex_iii_emotion_high_risk", "GUIDES", "annex_iii_1c"),
        ("guidance_annex_iii_election_neutral_information", "EXEMPLIFIES_BOUNDARY", "annex_iii_8b"),
        ("guidance_prohibited_social_scoring", "GUIDES", "prohibited_article5_c"),
        ("guidance_prohibited_crime_prediction", "GUIDES", "prohibited_article5_d"),
    }
    assert expected <= edges
    assert all("non-binding" in node["source"] for node in guidance)
    assert all("digital-strategy.ec.europa.eu" in node["source"] for node in guidance)

    database = tmp_path / "commission-guidance.rl"
    node_count, edge_count = create_database(DEFAULT_SOURCE, database)
    assert (node_count, edge_count) == (len(data["nodes"]), len(data["edges"]))
    with relate.connect(str(database), read_only=True) as connection:
        paths = connection.execute(
            "MATCH p=(guidance:CommissionGuidance)-[r]->(legal:LegalNode) "
            "WHERE guidance.id = $guidance_id "
            "RETURN [n IN nodes(p) | n.id] AS node_ids, type(r) AS relation",
            {"guidance_id": "guidance_annex_iii_job_suitability_scoring"},
        ).data()
    assert paths == [{"node_ids": ["guidance_annex_iii_job_suitability_scoring", "annex_iii_4a"], "relation": "EXEMPLIFIES"}]
