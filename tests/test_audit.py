"""Tests for screening decisions and graph-backed evidence retrieval."""

from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.retrieval import required_obligations, retrieve_legal_nodes, transparency_obligations
from scripts.build_graph import create_database


@pytest.fixture
def legal_database(tmp_path: Path) -> Path:
    source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    database = tmp_path / "legal.rl"
    create_database(source, database)
    return database


def test_annex_iii_profile_returns_graph_linked_obligations(legal_database):
    profile = AuditProfile(
        system_name="Hiring ranker",
        system_description="Ranks job applicants for recruitment",
        intended_purpose="Employment candidate selection",
        annex_iii_areas=("employment",),
        role="deployer",
    )
    result = run_audit(profile, legal_database)
    assert any("high-risk" in category for category in result.risk_categories)
    assert {item["article"] for item in result.obligations} >= {"Article 9", "Article 14", "Article 26"}
    assert all(item["source"].startswith("Regulation (EU) 2024/1689") for item in result.obligations)


def test_transparency_profile_returns_article_50_paths(legal_database):
    profile = AuditProfile(
        system_name="Public chatbot",
        system_description="A chatbot that also creates synthetic text",
        intended_purpose="Answer questions from members of the public",
        direct_human_interaction=True,
        generates_synthetic_content=True,
    )
    duties = transparency_obligations(profile, legal_database)
    assert {item["article"] for item in duties} == {"Article 50(1)", "Article 50(2)"}


def test_vector_retrieval_returns_cited_sources(legal_database):
    results = retrieve_legal_nodes("human oversight of employment high-risk AI", legal_database, limit=4)
    assert results
    assert any("Article 14" in result["article"] for result in results)
    assert all(result["source"].startswith("Regulation (EU) 2024/1689") for result in results)


def test_possible_prohibited_practice_triggers_urgent_review(legal_database):
    profile = AuditProfile(
        system_name="Example system",
        system_description="Social scoring service",
        intended_purpose="Rank people using behavior over time",
        possible_prohibited_practices=("social_scoring",),
    )
    result = run_audit(profile, legal_database)
    assert result.screening_status == "Urgent legal review recommended"
    assert "Potentially prohibited practice — Article 5" in result.risk_categories
