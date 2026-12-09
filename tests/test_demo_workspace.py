"""Tests for one-click idempotent demo workspace seeding."""

from pathlib import Path

import pytest

from actpath.demo_workspace import seed_demo_workspace
from actpath.portfolio import law_change_blast_radius, list_portfolio_systems
from actpath.storage import list_saved_audits
from scripts.build_graph import create_database

SOURCE = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"


@pytest.fixture
def legal_database(tmp_path: Path) -> Path:
    database = tmp_path / "legal.rl"
    create_database(SOURCE, database)
    return database


def test_seed_demo_workspace_is_idempotent_and_shows_direct_and_downstream_blast_radius(
    legal_database: Path,
    tmp_path: Path,
):
    audit_dir = tmp_path / "audits"
    portfolio_db = tmp_path / "portfolio.rl"

    first = seed_demo_workspace(audit_dir, portfolio_db, legal_database)
    assert first["created_audits"] == 5
    assert first["registered_systems"] == 5

    second = seed_demo_workspace(audit_dir, portfolio_db, legal_database)
    assert second["created_audits"] == 0
    assert second["registered_systems"] == 0

    audits = list_saved_audits(audit_dir)
    systems = list_portfolio_systems(portfolio_db)
    assert len(audits) == 5
    assert len(systems) == 5

    chatbot = next(item for item in systems if item["name"] == "HelpDesk AI")
    assert "Shared LLM gateway" in chatbot["models"]
    assert "CreditLens" in chatbot["dependencies"]

    blast = law_change_blast_radius(["date_annex_iii", "date_annex_i"], portfolio_db)
    impact_types = {item["impact_type"] for item in blast}
    assert "direct" in impact_types
    assert "downstream" in impact_types
