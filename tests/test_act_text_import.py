from __future__ import annotations

from collections import Counter
import json

from scripts.build_graph import DEFAULT_DATABASE
from scripts.import_act_text import GRAPH, import_act_text, import_gdpr_text, merge_graph


def test_import_contains_official_articles_recitals_annex_points_and_references() -> None:
    nodes, edges = import_act_text()
    labels = Counter(node["label"] for node in nodes)
    ids = {node["id"] for node in nodes}
    assert labels["TextArticle"] >= 113
    assert "text_art_4a" in ids and "text_art_75d" in ids
    assert sum(node["label"] == "TextRecital" and node.get("instrument") == "AI_ACT"
               for node in nodes) == 180
    assert labels["TextParagraph"] >= 500
    assert labels["TextPoint"] >= 630
    assert any(node.get("article") == "Article 5(1), point ba" for node in nodes)
    assert any(node.get("article") == "Article 5(1), point bb" for node in nodes)
    assert labels["TextSection"] >= 20
    assert labels["Definition"] >= 65
    assert "definition_art_3_point_14b" in ids
    assert labels["Penalty"] == 6
    assert labels["ExternalReference"] >= 20
    assert any(node["id"] == "text_anx_iii_point_012" and node.get("article") == "Annex III, point 4(a)"
               for node in nodes)
    assert any(edge["type"] == "CONTAINS" for edge in edges)
    assert any(edge["type"] == "REFERS_TO" and edge.get("matched_phrase") for edge in edges)
    assert any(edge["type"] == "REFERS_TO" and edge.get("matched_phrase", "").startswith("Regulation (") for edge in edges)
    assert any(edge["type"] == "REFERS_TO" and edge.get("matched_phrase", "").startswith("paragraph ") for edge in edges)
    assert "text_art_6_par_3" in ids
    assert any(edge["type"] == "RECITAL_EXPLAINS" and edge.get("matched_phrase") for edge in edges)
    assert any(edge["type"] == "AMENDS" and edge.get("matched_phrase") for edge in edges)
    assert any(edge["type"] == "PENALISED_BY" for edge in edges)
    assert not any(edge["type"] == "AMENDS" and edge["to"] == "text_art_30" and edge["matched_phrase"] == "the following Annex is added:" for edge in edges)


def test_all_187_official_annex_points_are_unique_nodes_contained_by_their_annex() -> None:
    nodes, edges = import_act_text()
    points = [node for node in nodes if node["label"] == "TextPoint"
              and str(node.get("article", "")).startswith("Annex ")]
    contained = {(edge["from"], edge["to"]) for edge in edges if edge["type"] == "CONTAINS"}
    assert len(points) == 187
    assert len({node["id"] for node in points}) == 187
    assert all(node["verbatim_text"] and node["section"] is not None for node in points)
    assert all((f"text_anx_{node['article'].split()[1].rstrip(',').lower()}", node["id"]) in contained
               for node in points)
    assert all(node["source_url"].startswith("https://eur-lex.europa.eu/") for node in points)


def test_gdpr_text_layer_is_instrument_scoped_and_official() -> None:
    nodes, edges = import_gdpr_text()
    labels = Counter(node["label"] for node in nodes)
    ids = {node["id"] for node in nodes}
    assert labels["TextArticle"] == 99
    assert labels["TextRecital"] == 173
    assert labels["TextParagraph"] > 200
    assert labels["TextPoint"] > 0
    assert "gdpr_text_art_9" in ids and "gdpr_text_art_35" in ids
    assert "gdpr_text_art_9_point_g_par_2" in ids
    assert all(node["instrument"] == "GDPR" for node in nodes)
    assert all(node["id"].startswith("gdpr_text_") for node in nodes)
    assert all(node["source_url"].startswith("https://eur-lex.europa.eu/") for node in nodes)
    assert any(edge["type"] == "CONTAINS" for edge in edges)


def test_ai_act_cites_link_only_to_explicit_gdpr_provisions() -> None:
    nodes, edges = import_act_text()
    by_id = {node["id"]: node for node in nodes}
    cites = [edge for edge in edges if edge["type"] == "CITES"]
    triples = {(edge["from"], edge["to"]) for edge in cites}
    assert ("text_art_26_par_9", "gdpr_text_art_35") in triples
    assert ("text_art_27_par_4", "gdpr_text_art_35") in triples
    assert ("text_recital_70", "gdpr_text_art_9_point_g_par_2") in triples
    assert all(by_id[edge["from"]]["instrument"].startswith("AI_ACT") for edge in cites)
    assert all(by_id[edge["to"]]["instrument"] == "GDPR" for edge in cites)
    for edge in cites:
        assert edge["matched_phrase"] in by_id[edge["from"]]["verbatim_text"]
        assert edge["to"] in by_id
    # In the original Official Journal Art. 10(5) names the GDPR but does not
    # explicitly cite Article 9; keep the historical text without fabricating a CITES edge.
    assert by_id["text_ai_act_original_art_10_par_5"]["instrument"] == "AI_ACT_ORIGINAL"
    assert not any(edge["from"] == "text_ai_act_original_art_10_par_5" for edge in cites)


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
