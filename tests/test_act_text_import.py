from __future__ import annotations

from collections import Counter
import json

from scripts.build_graph import DEFAULT_DATABASE
from scripts.import_act_text import GRAPH, import_act_text, merge_graph


def test_import_contains_official_articles_recitals_annex_points_and_references() -> None:
    nodes, edges = import_act_text()
    labels = Counter(node["label"] for node in nodes)
    ids = {node["id"] for node in nodes}
    assert labels["TextArticle"] >= 113
    assert "text_art_4a" in ids and "text_art_75d" in ids
    assert labels["TextRecital"] == 180
    assert labels["TextParagraph"] >= 500
    assert labels["TextPoint"] >= 630
    assert any(node.get("article") == "Article 5(1), point ba" for node in nodes)
    assert any(node.get("article") == "Article 5(1), point bb" for node in nodes)
    assert labels["TextSection"] >= 20
    assert labels["Definition"] >= 65
    assert "definition_art_3_point_14b" in ids
    assert labels["Penalty"] == 6
    assert labels["ExternalReference"] >= 20
    assert "text_anx_iii_point_4_a" in ids
    assert any(edge["type"] == "CONTAINS" for edge in edges)
    assert any(edge["type"] == "REFERS_TO" and edge.get("matched_phrase") for edge in edges)
    assert any(edge["type"] == "REFERS_TO" and edge.get("matched_phrase", "").startswith("Regulation (") for edge in edges)
    assert any(edge["type"] == "REFERS_TO" and edge.get("matched_phrase", "").startswith("paragraph ") for edge in edges)
    assert "text_art_6_par_3" in ids
    assert any(edge["type"] == "RECITAL_EXPLAINS" and edge.get("matched_phrase") for edge in edges)
    assert any(edge["type"] == "AMENDS" and edge.get("matched_phrase") for edge in edges)
    assert any(edge["type"] == "PENALISED_BY" for edge in edges)
    assert not any(edge["type"] == "AMENDS" and edge["to"] == "text_art_30" and edge["matched_phrase"] == "the following Annex is added:" for edge in edges)


def test_importer_is_deterministic_and_every_text_node_has_an_official_source() -> None:
    first = import_act_text()
    second = import_act_text()
    assert first == second
    nodes, _edges = first
    assert all(node["source_url"].startswith("https://eur-lex.europa.eu/") for node in nodes)
    assert all(node["verbatim_text"] for node in nodes)


def test_relate_store_keeps_amendment_phrase_properties() -> None:
    import relate

    with relate.connect(str(DEFAULT_DATABASE), read_only=True) as connection:
        record = connection.execute(
            "MATCH (:OmnibusArticle)-[r:AMENDS]->(:TextArticle) "
            "RETURN r.matched_phrase AS phrase LIMIT 1"
        ).single()
    assert record is not None
    assert record["phrase"]


def test_merge_grounds_every_decision_node_and_is_repeatable(tmp_path) -> None:
    target = tmp_path / "ai_act.json"
    target.write_bytes(GRAPH.read_bytes())
    first_counts = merge_graph(target)
    first = json.loads(target.read_text(encoding="utf-8"))
    second_counts = merge_graph(target)
    second = json.loads(target.read_text(encoding="utf-8"))
    assert first_counts == second_counts
    assert len(first["nodes"]) == len(second["nodes"])
    assert len(first["edges"]) == len(second["edges"])
    grounded = {edge["from"] for edge in second["edges"] if edge["type"] == "GROUNDED_IN"}
    decision_labels = {"Obligation", "ProhibitedPractice", "AnnexIIIPoint", "Exception", "ApplicationDate"}
    assert all(node["id"] in grounded for node in second["nodes"] if node["label"] in decision_labels)
    assert {node["id"] for node in second["nodes"]} >= {
        "role_gpai_model_provider", "gpai_authorised_representative", "gpai_provider_outside_union",
    }
    triples = {(edge["from"], edge["type"], edge["to"]) for edge in second["edges"]}
    assert ("gpai_documentation", "BINDS", "role_gpai_model_provider") in triples
    assert ("gpai_systemic_risk", "BINDS", "role_gpai_model_provider") in triples
    assert ("gpai_authorised_representative", "ONLY_WHEN", "gpai_provider_outside_union") in triples
