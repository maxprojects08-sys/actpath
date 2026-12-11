"""Tests for the source-grounded, deterministic legal graph build."""

import json
from pathlib import Path
import subprocess
import sys

import pytest
import relate

from scripts.build_graph import create_database, database_matches_source, load_graph_data


DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"


def test_legal_data_has_sources_and_valid_relationships():
    data = load_graph_data(DATA_FILE)
    node_ids = {node["id"] for node in data["nodes"]}
    assert len(node_ids) == len(data["nodes"])
    assert all(node["source"] and node["article"] for node in data["nodes"])
    assert all(edge["from"] in node_ids and edge["to"] in node_ids for edge in data["edges"])
    new_prohibitions = {node["id"]: node for node in data["nodes"]}
    assert new_prohibitions["prohibited_nonconsensual_intimate_material"]["effective_date"] == "2026-12-02"
    assert new_prohibitions["prohibited_child_sexual_abuse_material"]["effective_date"] == "2026-12-02"
    assert new_prohibitions["preexisting_synthetic_content_transition"]["effective_date"] == "2026-12-02"
    legacy = new_prohibitions["legacy_high_risk_system_transition"]
    assert legacy["article"] == "Article 111(2), as replaced by Regulation (EU) 2026/1744"
    assert legacy["effective_date"] == "2030-08-02"
    assert "significant changes in their design" in legacy["summary"]
    assert "public authorities" in legacy["summary"]
    assert {
        (edge["from"], edge["to"], edge["type"])
        for edge in data["edges"]
        if edge["to"] == "legacy_high_risk_system_transition"
    } == {
        ("high_risk_annex_i", "legacy_high_risk_system_transition", "HAS_TRANSITION"),
        ("high_risk_annex_iii", "legacy_high_risk_system_transition", "HAS_TRANSITION"),
    }


def test_legal_audit_citations_and_scope_notes_are_precise():
    data = load_graph_data(DATA_FILE)
    by_id = {node["id"]: node for node in data["nodes"]}
    expected_exception_articles = {
        "exception_narrow_procedural": "Article 6(3)(a)",
        "exception_improve_human_work": "Article 6(3)(b)",
        "exception_pattern_detection": "Article 6(3)(c)",
        "exception_preparatory": "Article 6(3)(d)",
    }
    assert {node_id: by_id[node_id]["article"] for node_id in expected_exception_articles} == expected_exception_articles
    assert by_id["date_gpai_transition"]["article"] == "Article 111(3)"
    assert by_id["prohibited_child_sexual_abuse_material"]["article"] == "Article 5(1)(bb), (1a)"
    assert "Article 5(1b) applies only to point (ba)" in by_id["prohibited_child_sexual_abuse_material"]["summary"]
    assert by_id["prohibited_nonconsensual_intimate_material"]["article"] == "Article 5(1)(ba), (1a), (1b)"
    assert "does not increase exposure" in by_id["prohibited_nonconsensual_intimate_material"]["summary"]
    assert "suspend use" in by_id["deployer_monitoring_and_notice"]["summary"]
    assert "2018/1725" in by_id["emotion_biometric_notice"]["summary"]
    deferred_ids = {
        "provider_post_market_monitoring", "provider_serious_incidents", "deployer_explanation_right",
        "provider_conformity_assessment", "provider_eu_declaration", "provider_ce_marking",
        "provider_registration", "article_49_2_exception_registration", "deployer_public_registration",
    }
    for node_id in deferred_ids:
        assert by_id[node_id]["needs_review"] is True
        assert "do not treat 2 August 2026 as the operative date" in by_id[node_id]["review_note"]
        assert by_id[node_id]["effective_date"] == "2027-12-02"

def test_every_obligation_has_a_plain_language_title_and_summary():
    data = load_graph_data(DATA_FILE)
    obligations = [node for node in data["nodes"] if node["label"] == "Obligation"]
    assert len(obligations) == 39
    assert all(node.get("plain_title", "").strip() for node in obligations)
    assert all(node.get("plain_summary", "").strip() for node in obligations)
    assert len({node["plain_title"] for node in obligations}) == len(obligations)


def test_expanded_statutory_graph_has_all_annex_iii_points_and_exception_paths():
    data = load_graph_data(DATA_FILE)
    by_id = {node["id"]: node for node in data["nodes"]}
    points = [node for node in data["nodes"] if node["label"] == "AnnexIIIPoint"]
    areas = [node for node in data["nodes"] if node["label"] == "AnnexIIIArea"]
    practices = [node for node in data["nodes"] if node["label"] == "ProhibitedPractice"]
    assert len(data["nodes"]) >= 1500
    assert len(data["edges"]) >= 3000
    assert len([node for node in data["nodes"] if node["label"] == "TextRecital"
                and node.get("instrument") == "AI_ACT"]) == 180
    assert len([node for node in data["nodes"] if node["label"] == "TextArticle"]) >= 113
    assert len(areas) == 8
    assert len(points) == 25
    assert all(node.get("search_text") for node in points)
    assert by_id["role_deployer"]["article"] == "Article 3(4)"
    assert by_id["high_risk_annex_i"]["article"] == "Article 6(1), (1a)-(1c); Annex I"
    assert {node["practice_code"] for node in practices} >= {"a", "b", "c", "d", "e", "f", "g", "h", "ba", "bb"}
    relations = {(edge["from"], edge["type"], edge["to"]) for edge in data["edges"]}
    assert not any(
        edge["from"] == "high_risk_annex_i" and edge["type"] == "REQUIRES"
        and edge["to"] in {"deployer_fundamental_rights_assessment", "deployer_explanation_right", "deployer_affected_person_notice"}
        for edge in data["edges"]
    )
    assert ("deployer_fundamental_rights_assessment", "ONLY_WHEN", "deployer_public_body_or_public_service") in relations
    assert all((point["id"], "PART_OF", f"annex_iii_area_{point['area_code']}") in relations for point in points)
    assert ("article_6_3_exception", "MAY_EXEMPT", "annex_iii_4a") in relations
    assert ("profiling_natural_persons", "OVERRIDES", "article_6_3_exception") in relations
    assert ("article_6_3_exception", "REQUIRES_ALL", "exception_no_significant_risk") in relations
    assert ("article_6_3_exception", "CONSIDERED_WITH", "exception_no_material_influence") in relations
    assert ("article_6_3_exception", "REQUIRES_ALL", "exception_no_material_influence") not in relations
    assert ("deployer_use_as_instructed", "BINDS", "role_deployer") in relations
    assert ("deployer_use_as_instructed", "DEFINED_IN", "article_26") in relations
    assert not any(
        edge["type"] == "BINDS" and edge["to"] == "role_deployer"
        and by_id[edge["from"]].get("article", "").split("(")[0] in {
            "Article 9", "Article 10", "Article 11", "Article 12", "Article 13", "Article 14", "Article 15"
        }
        for edge in data["edges"]
    )
    expected_role_duties = {
        "provider_quality_management", "provider_documentation_retention", "provider_logs_retention",
        "provider_corrective_action", "provider_conformity_assessment", "provider_eu_declaration",
        "provider_ce_marking", "provider_registration", "provider_post_market_monitoring",
        "provider_serious_incidents", "deployer_use_as_instructed", "deployer_human_oversight",
        "deployer_input_data", "deployer_monitoring_and_notice", "deployer_log_retention",
        "deployer_worker_notice", "deployer_affected_person_notice", "deployer_fundamental_rights_assessment",
        "deployer_explanation_right",
    }
    assert expected_role_duties <= set(by_id)
    assert "date_article5_new" in by_id
    assert all(node["source"] for node in points + practices)
    point_by_code = {node["point_code"]: node for node in points}
    assert "biometric categorisation" in point_by_code["1(b)"]["summary"].casefold()
    assert "emotion-recognition" in point_by_code["1(c)"]["summary"].casefold()
    assert "verify" in point_by_code["1(a)"]["summary"].casefold()
    assert "not solely" in point_by_code["6(d)"]["summary"].casefold()
    assert "healthcare" in point_by_code["5(a)"]["summary"].casefold()
    assert "alternative dispute resolution" in point_by_code["8(a)"]["summary"].casefold()
    assert all("/2026-07-27/oj/eng" not in node["source"] for node in data["nodes"])
    assert by_id["deployer_public_body_or_public_service"]["label"] == "ScopeCondition"
    practice_by_code = {node["practice_code"]: node for node in practices}
    assert "informed choice" in practice_by_code["a"]["summary"].casefold()
    assert "freely given, specific, informed, unambiguous and explicit consent" in practice_by_code["ba"]["summary"].casefold()
    assert "without-right defence" in practice_by_code["bb"]["summary"].casefold()
    assert "reasonably foreseeable" in practice_by_code["ba"]["summary"].casefold()
    dates = {node["id"]: node for node in data["nodes"] if node["label"] == "ApplicationDate"}
    assert dates["date_annex_iii"]["effective_date"] == "2027-12-02"
    assert "Article 113" in dates["date_annex_iii"]["article"]
    assert "2026/1744" in dates["date_annex_iii"]["source"]
    assert dates["date_annex_iii_original"]["effective_date"] == "2026-08-02"
    assert dates["date_annex_i_original"]["effective_date"] == "2027-08-02"
    assert dates["date_annex_i"]["effective_date"] == "2028-08-02"
    assert "2024/1689/oj/eng" in dates["date_annex_iii_original"]["source"]
    assert "2026/1744/oj/eng" in dates["date_annex_iii"]["source"]
    assert "1(40)(b)" in dates["date_annex_iii"]["source"]
    assert "1(5)" in dates["date_article4_amended"]["source"]
    assert "1(39)(b)" in dates["date_art50_transition"]["source"]
    assert "1(40)(a)" in dates["date_article5_new"]["source"]
    assert ("date_annex_iii_original", "SUPERSEDED_BY", "date_annex_iii") in relations
    assert ("date_annex_i_original", "SUPERSEDED_BY", "date_annex_i") in relations
    assert dates["date_article4"]["effective_date"] == "2025-02-02"
    assert dates["date_article4_amended"]["effective_date"] == "2026-07-27"
    duties = {node["id"]: node for node in data["nodes"] if node["label"] == "Obligation"}
    assert duties["provider_obligations"]["article"] == "Article 16"
    assert duties["provider_authority_cooperation"]["article"] == "Article 21"


@pytest.mark.slow
def test_builder_creates_queryable_graph(tmp_path):
    database = tmp_path / "ai_act.rl"
    node_count, edge_count = create_database(DATA_FILE, database)
    assert database.exists()

    with relate.connect(str(database)) as connection:
        counts = connection.execute("MATCH (n) RETURN count(n) AS count").single()
        indexes = connection.execute("SHOW INDEXES").fetchall()
        rule = connection.execute(
            "MATCH (risk:RiskCategory {id: 'high_risk_annex_iii'}) "
            "-[:REQUIRES]->(obligation:Obligation {id: 'human_oversight'}) "
            "RETURN risk.effective_date AS applies, obligation.article AS article"
        ).single()

    assert counts["count"] == node_count
    assert edge_count > 0
    assert rule["applies"] == "2027-12-02"
    assert rule["article"] == "Article 14"
    index_specs = {
        (row["name"], row["type"], tuple(row["labelsOrTypes"] or []), tuple(row["properties"] or []))
        for row in indexes
    }
    assert ("legal_node_embedding", "VECTOR", ("LegalNode",), ("embedding",)) in index_specs
    assert ("legal_node_text", "FULLTEXT", ("LegalNode",), ("title", "summary", "search_text")) in index_specs
    assert ("legal_node_kind", "RANGE", ("LegalNode",), ("kind",)) in index_specs
    assert database_matches_source(DATA_FILE, database)


@pytest.mark.slow
def test_documented_builder_command_runs_from_project_root(tmp_path):
    database = tmp_path / "cli.rl"
    script = Path(__file__).resolve().parents[1] / "scripts" / "build_graph.py"
    completed = subprocess.run(
        [sys.executable, str(script), "--source", str(DATA_FILE), "--output", str(database)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "nodes and" in completed.stdout
    assert database.exists()


def test_read_only_mcp_smoke_when_relate_cli_is_installed(tmp_path):
    import json

    from scripts.check_mcp import check_mcp, find_relate, read_cypher_via_mcp

    if not find_relate():
        pytest.skip("Relate CLI is an optional system binary; scripts/check_mcp.py verifies it when installed.")
    database = tmp_path / "mcp.rl"
    create_database(DATA_FILE, database)
    assert set(check_mcp(database)) == {"get_schema", "read_cypher"}
    response = read_cypher_via_mcp(database, "MATCH (article:Article {id:'article_4'}) RETURN article.title AS title LIMIT 1")
    payload = json.loads(response["content"][0]["text"])
    assert payload["rows"] and "Article 4" in payload["rows"][0]["title"]


def test_validation_rejects_dangling_edges(tmp_path):
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    data["edges"].append({"from": "missing", "to": "ai_act", "type": "LINKS"})
    invalid_file = tmp_path / "invalid.json"
    invalid_file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown node"):
        load_graph_data(invalid_file)


@pytest.mark.slow
def test_uniqueness_constraints_reject_duplicate_legal_ids(tmp_path):
    database = tmp_path / "unique.rl"
    create_database(DATA_FILE, database)
    with relate.connect(str(database)) as connection:
        with pytest.raises(relate.IntegrityError, match="ConstraintValidationFailed"):
            connection.execute("CREATE (:Article:LegalNode {id: 'article_4', title: 'Duplicate'})")
        with pytest.raises(relate.IntegrityError, match="ConstraintValidationFailed"):
            connection.execute("CREATE (:ApplicationDate:LegalNode {id: 'date_annex_iii', title: 'Duplicate'})")


@pytest.mark.slow
def test_database_is_stale_when_source_json_changes_without_version_bump(tmp_path):
    source = tmp_path / "ai_act.json"
    source.write_text(DATA_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    database = tmp_path / "graph.rl"
    create_database(source, database)
    assert database_matches_source(source, database)

    data = json.loads(source.read_text(encoding="utf-8"))
    data["nodes"][0]["summary"] += " (edited)"
    source.write_text(json.dumps(data), encoding="utf-8")
    assert not database_matches_source(source, database)


def test_committed_canonical_graph_matches_source():
    from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE

    assert DEFAULT_DATABASE.is_file(), "data/ai_act.rl must be committed for judges"
    assert database_matches_source(DEFAULT_SOURCE, DEFAULT_DATABASE)
