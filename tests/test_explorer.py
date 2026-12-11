"""Tests for the bounded read-only Cypher console."""

import shutil

import pytest

from actpath.explorer import (
    SHORTEST_SYSTEM_OBLIGATION_QUERY,
    explain_conclusion,
    graph_schema,
    portfolio_dependency_chains,
    profile_read_only_query,
    prepare_read_only_query,
    run_read_only_query,
)
from actpath.ui.explorer import QUERY_EXAMPLES
def test_explorer_returns_table_and_native_paths(legal_database):
    result = run_read_only_query(
        "MATCH p=(point:AnnexIIIPoint {id: 'annex_iii_4a'})-[:PART_OF]->(area:AnnexIIIArea) "
        "RETURN p, nodes(p) AS graph_nodes, relationships(p) AS graph_relationships LIMIT 5",
        legal_database,
    )
    assert result["rows"]
    assert result["paths"]
    assert [node["id"] for node in result["paths"][0]["nodes"]] == ["annex_iii_4a", "annex_iii_area_employment"]
    assert result["paths"][0]["relationships"][0]["type"] == "PART_OF"
    assert {"p", "graph_nodes", "graph_relationships"} <= set(result["columns"])


def test_explorer_gdpr_example_traverses_deployer_duty_to_cited_gdpr_article(legal_database):
    query = QUERY_EXAMPLES["Deployer duty through the AI Act to GDPR Article 35"]
    result = run_read_only_query(query, legal_database)
    assert result["rows"] and result["paths"]
    node_ids = [node["id"] for node in result["paths"][0]["nodes"]]
    assert node_ids[0] == "deployer_fundamental_rights_assessment"
    assert node_ids[-1] == "gdpr_text_art_35"
    assert any(rel["type"] == "CITES" for rel in result["paths"][0]["relationships"])


@pytest.mark.parametrize("query", [
    "CREATE (:Probe)",
    "MATCH (n) DELETE n RETURN n",
    "MATCH (n) SET n.x = 1 RETURN n",
    "CALL db.labels() YIELD label RETURN label",
    "MATCH (n) RETURN n; CREATE (:Probe)",
    "LOAD CSV FROM 'file:///secret' AS row RETURN row",
])
def test_explorer_blocks_writes_procedures_and_multiple_statements(query):
    with pytest.raises(ValueError):
        prepare_read_only_query(query)


def test_explorer_allows_mutating_words_inside_a_value_and_caps_rows():
    query = prepare_read_only_query("MATCH (n) WHERE n.title = 'CREATE a setting' RETURN n LIMIT 9999")
    assert query.endswith("LIMIT 200")
    query_without_limit = prepare_read_only_query("MATCH (n) RETURN n")
    assert query_without_limit.endswith("LIMIT 200")


def test_explorer_shows_node_and_relationship_type_counts(legal_database):
    schema = graph_schema(legal_database)
    node_counts = {item["label"]: item["node_count"] for item in schema["nodes"]}
    relation_counts = {item["relationship_type"]: item["relationship_count"] for item in schema["relationships"]}
    assert node_counts["AnnexIIIPoint"] == 25
    assert relation_counts["PART_OF"] == 25


def test_explain_conclusion_traverses_variable_length_paths_to_dates(legal_database):
    result = explain_conclusion("4(a)", legal_database)
    assert result["rows"]
    assert result["paths"]
    assert all(path["nodes"][0]["id"] == "annex_iii_4a" for path in result["paths"])
    assert all(path["nodes"][-1]["type"] == "ApplicationDate" for path in result["paths"])
    assert {"2026-08-02", "2027-12-02"} <= {row["effective_date"] for row in result["rows"]}


def test_explorer_runs_variable_length_dependency_query_on_portfolio_read_only(demo_workspace):
    portfolio_db = demo_workspace["portfolio"]
    result = portfolio_dependency_chains(portfolio_db)
    assert result["rows"]
    assert result["paths"]
    assert any(row["system"] == "HelpDesk AI" and row["upstream_system"] == "CreditLens" for row in result["rows"])
    assert any(
        rel["type"] == "DEPENDS_ON"
        for path in result["paths"] for rel in path["relationships"]
    )


def test_shortest_path_and_quantified_patterns_run_on_the_portfolio_graph(demo_workspace):
    portfolio_db = demo_workspace["portfolio"]
    shortest = run_read_only_query(SHORTEST_SYSTEM_OBLIGATION_QUERY, portfolio_db)
    assert shortest["rows"] and shortest["paths"]
    assert all(
        len(path["relationships"]) == 1 and path["relationships"][0]["type"] == "APPLIES_RULE"
        for path in shortest["paths"]
    )

    shortest_function = run_read_only_query(
        "MATCH p = shortestPath((s:AISystem {name: 'CandidateMatch'})"
        "-[:APPLIES_RULE]->(r:LegalRef {kind: 'Obligation'})) "
        "RETURN p, r.article AS article LIMIT 5",
        portfolio_db,
    )
    assert shortest_function["rows"] and shortest_function["paths"]

    quantified = run_read_only_query(
        "MATCH p=(s:AISystem {name: 'CandidateMatch'})-[:APPLIES_RULE]->{1,3}"
        "(r:LegalRef {kind: 'Obligation'}) RETURN p, r.article AS article LIMIT 5",
        portfolio_db,
    )
    assert quantified["rows"] and quantified["paths"]


def test_profile_statement_runs_read_only_and_cli_returns_plan(legal_database):
    import relate

    with relate.connect(str(legal_database.resolve()), read_only=True) as connection:
        rows = connection.execute("PROFILE MATCH (n:LegalNode) RETURN n.id AS id LIMIT 2").fetchall()
    assert len(rows) == 2
    if not shutil.which("relate"):
        pytest.skip("Relate CLI is not installed; Python Relate still executes PROFILE read-only.")
    profile = profile_read_only_query("MATCH (n:LegalNode) RETURN n.id AS id LIMIT 2", legal_database)
    assert profile["query_type"] == "r"
    assert profile["plan"]["operatorType"]
    assert profile["timings"]["elapsed_ms"] >= 0


def test_friendly_error_messages_cover_missing_corrupt_and_invalid_cypher(tmp_path):
    import relate

    from actpath.storage import read_saved_audit
    from actpath.ui.common import friendly_error_message

    missing_msg = friendly_error_message(FileNotFoundError("data/ai_act.rl"))
    assert "scripts/build_graph.py" in missing_msg

    corrupt_file = tmp_path / "corrupt.rl"
    corrupt_file.write_text("not a relate bundle", encoding="utf-8")
    with pytest.raises(relate.Error) as exc_info:
        run_read_only_query("MATCH (n) RETURN n LIMIT 1", corrupt_file)
    corrupt_msg = friendly_error_message(exc_info.value)
    assert "corrupted" in corrupt_msg.casefold()

    with pytest.raises(FileNotFoundError):
        run_read_only_query("MATCH (n) RETURN n LIMIT 1", tmp_path / "missing.rl")

    with pytest.raises(FileNotFoundError):
        read_saved_audit(tmp_path / "missing_audit.rl")

    invalid_msg = friendly_error_message(relate.ProgrammingError("syntax error at line 1"), context="explorer")
    assert "Invalid Cypher query" in invalid_msg
