"""Coverage for ActPath's read-only MCP tools and human-gated proposals."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.demo_workspace import seed_demo_workspace
from actpath.proposals import (
    decide_proposal,
    list_proposals,
)
from actpath.storage import save_audit
from scripts import actpath_mcp


@pytest.fixture(scope="module")
def _seeded_mcp_workspace(tmp_path_factory: pytest.TempPathFactory, legal_database: Path) -> dict[str, Path]:
    """Seed once per module: the tools below only read the audits and the portfolio."""
    tmp_path = tmp_path_factory.mktemp("mcp-workspace")
    legal = legal_database
    audit_dir = tmp_path / "audits"
    portfolio = tmp_path / "portfolio.rl"
    seed_demo_workspace(audit_dir, portfolio, legal)
    profile = AuditProfile(
        system_name="MCP hiring demo",
        system_description="Ranks job applicants for a recruiter",
        intended_purpose="Hiring",
        role="deployer",
        annex_iii_points=("4(a)",),
        deployer_is_employer=True,
        used_at_workplace=True,
    )
    result = run_audit(profile, legal)
    audit_path = save_audit(profile, result, audit_dir)
    return {"legal": legal, "audits": audit_dir, "portfolio": portfolio, "audit": audit_path}


@pytest.fixture
def mcp_workspace(
    _seeded_mcp_workspace: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Path]:
    monkeypatch.setattr(actpath_mcp, "LEGAL_DATABASE", _seeded_mcp_workspace["legal"])
    monkeypatch.setattr(actpath_mcp, "AUDIT_DIRECTORY", _seeded_mcp_workspace["audits"])
    monkeypatch.setattr(actpath_mcp, "PORTFOLIO_DATABASE", _seeded_mcp_workspace["portfolio"])
    return {**_seeded_mcp_workspace, "proposals": tmp_path / "proposals.rl"}


def test_mcp_registers_the_documented_tool_surface() -> None:
    tools = asyncio.run(actpath_mcp.mcp.list_tools())
    assert {tool.name for tool in tools} == {
        "screen_system",
        "explain_obligation",
        "obligations_as_of",
        "what_changed_between",
        "blast_radius",
        "verify_audit",
        "find_audits_using_article",
        "propose_fact_correction",
        "propose_portfolio_system",
    }


def test_read_only_mcp_tools_return_live_graph_results(mcp_workspace: dict[str, Path]) -> None:
    screened = actpath_mcp.screen_system(
        "Hiring demo", "Ranks job applicants", "Recruitment", "deployer", ["4(a)"]
    )
    assert screened["risk_categories"]
    assert screened["paths"]

    explanation = actpath_mcp.explain_obligation("Article 26")
    assert explanation["rows"] and explanation["paths"]

    duties = actpath_mcp.obligations_as_of("deployer", "2027-12-03")
    assert duties["rows"]
    assert any("26" in str(row.get("article", "")) for row in duties["rows"])

    changes = actpath_mcp.what_changed_between("2026-07-24", "2027-12-02")
    assert changes["rows"]
    assert changes["paths"]

    impacts = actpath_mcp.blast_radius(["high_risk_annex_iii"])
    assert impacts
    assert any(item["impact_type"] == "direct" for item in impacts)
    assert any(item["impact_type"] == "downstream" for item in impacts)

    verified = actpath_mcp.verify_audit(str(mcp_workspace["audit"]))
    assert verified["verification_status"] in {"still holds", "changed"}
    assert verified["paths"]

    matches = actpath_mcp.find_audits_using_article_tool("Article 26")
    assert matches
    assert any("MCP hiring demo" in str(row) for row in matches)


def test_audit_lookup_rejects_paths_outside_the_configured_audit_directory(
    mcp_workspace: dict[str, Path], tmp_path: Path,
) -> None:
    outside = tmp_path / "outside.rl"
    outside.touch()
    with pytest.raises(ValueError, match="inside the configured"):
        actpath_mcp.verify_audit(str(outside))


def test_proposals_are_human_gated_and_rejected_duplicates_are_blocked(
    mcp_workspace: dict[str, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = mcp_workspace["proposals"]
    monkeypatch.setattr(actpath_mcp, "PROPOSALS_DATABASE", database)

    original_legal_size = mcp_workspace["legal"].stat().st_size
    fact = actpath_mcp.propose_fact_correction(
        "audit_123", {"role": "provider"}, {"role": "deployer"}, "User confirms role"
    )
    assert fact["status"] == "pending"
    assert list_proposals(database)[0]["payload"]["proposed_facts"] == {"role": "deployer"}

    rejected = decide_proposal(fact["id"], "rejected", "Confirmed with reviewer", database)
    assert rejected["status"] == "rejected"
    repeated = actpath_mcp.propose_fact_correction(
        "audit_123", {"role": "provider"}, {"role": "deployer"}, "User confirms role"
    )
    assert repeated["blocked"] is True
    assert repeated["duplicate"] is True
    assert len(list_proposals(database)) == 1

    portfolio = actpath_mcp.propose_portfolio_system(
        "Review queue demo", "A proposed system", "provider", "Test human approval"
    )
    assert portfolio["status"] == "pending"
    assert decide_proposal(portfolio["id"], "approved", "Reviewed", database)["status"] == "approved"
    assert len(list_proposals(database)) == 2
    assert mcp_workspace["legal"].stat().st_size == original_legal_size

