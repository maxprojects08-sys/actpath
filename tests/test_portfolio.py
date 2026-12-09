"""Tests for the company AI system portfolio graph and law-change blast radius."""

from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.portfolio import (
    law_change_blast_radius,
    law_change_blast_radius_graph,
    list_portfolio_systems,
    register_system_in_portfolio,
)
from actpath.visualization import graphviz_for_path
from scripts.build_graph import create_database

SOURCE = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"


@pytest.fixture
def legal_database(tmp_path: Path) -> Path:
    database = tmp_path / "legal.rl"
    create_database(SOURCE, database)
    return database


def test_portfolio_registers_systems_and_computes_law_change_blast_radius(legal_database, tmp_path):
    portfolio_db = tmp_path / "portfolio.rl"

    hiring = AuditProfile(
        "CandidateMatch", "Ranks job applicants", "Recruitment",
        annex_iii_points=("4(a)",), role="deployer", deployer_is_employer=True,
    )
    hiring_result = run_audit(hiring, legal_database)
    hiring_id = register_system_in_portfolio(hiring, hiring_result, portfolio_db=portfolio_db)

    # Downstream system depending on CandidateMatch without directly selecting Annex III.
    reporting = AuditProfile(
        "HR Analytics Dashboard", "Aggregates CandidateMatch scores into team reports",
        "Internal reporting", role="deployer",
    )
    reporting_result = run_audit(reporting, legal_database)
    register_system_in_portfolio(
        reporting,
        reporting_result,
        portfolio_db=portfolio_db,
        depends_on=["CandidateMatch"],
    )

    spam = AuditProfile("InboxGuard", "Filters unwanted spam", "Filter spam", role="provider")
    spam_result = run_audit(spam, legal_database)
    register_system_in_portfolio(spam, spam_result, portfolio_db=portfolio_db)

    systems = list_portfolio_systems(portfolio_db)
    assert len(systems) == 3
    assert hiring_id == "candidatematch"

    blast = law_change_blast_radius(["date_annex_iii"], portfolio_db)
    by_name = {item["name"]: item for item in blast}
    assert set(by_name) == {"CandidateMatch", "HR Analytics Dashboard"}
    assert by_name["CandidateMatch"]["impact_type"] == "direct"
    assert by_name["HR Analytics Dashboard"]["impact_type"] == "downstream"
    assert by_name["HR Analytics Dashboard"]["via_system"] == "CandidateMatch"

    graph = law_change_blast_radius_graph("Digital Omnibus", ["date_annex_iii"], portfolio_db)
    types_by_title = {node["title"]: node["type"] for node in graph["nodes"]}
    assert types_by_title["Digital Omnibus"] == "LawChange"
    assert types_by_title["CandidateMatch"] == "DirectSystem"
    assert types_by_title["HR Analytics Dashboard"] == "DownstreamSystem"
    dot = graphviz_for_path(graph)
    assert "#ddd6fe" in dot and "#fecaca" in dot and "#fed7aa" in dot
