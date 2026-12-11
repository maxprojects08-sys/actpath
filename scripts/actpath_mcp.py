"""Read-only ActPath legal tools and human-gated proposals exposed over MCP stdio."""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from actpath.audit import run_audit  # noqa: E402
from actpath.audit_types import AuditProfile  # noqa: E402
from actpath.explorer import run_read_only_query  # noqa: E402
from actpath.portfolio import DEFAULT_PORTFOLIO_DATABASE, law_change_blast_radius  # noqa: E402
from actpath.proposals import propose_fact_correction as _propose_fact_correction  # noqa: E402
from actpath.proposals import propose_portfolio_system as _propose_portfolio_system  # noqa: E402
from actpath.storage import DEFAULT_AUDIT_DIRECTORY, find_audits_using_article, reevaluate_saved_audit  # noqa: E402
from scripts.build_graph import DEFAULT_DATABASE  # noqa: E402

mcp = FastMCP("ActPath")
LEGAL_DATABASE = Path(os.environ.get("ACTPATH_DATABASE", str(DEFAULT_DATABASE)))
AUDIT_DIRECTORY = Path(os.environ.get("ACTPATH_AUDIT_DIR", str(DEFAULT_AUDIT_DIRECTORY)))
PORTFOLIO_DATABASE = Path(os.environ.get("ACTPATH_PORTFOLIO_DATABASE", str(DEFAULT_PORTFOLIO_DATABASE)))
PROPOSALS_DATABASE = Path(os.environ.get("ACTPATH_PROPOSALS_DATABASE", str(ROOT / "data" / "proposals.rl")))


def screen_system(
    system_name: str,
    system_description: str,
    intended_purpose: str,
    role: str = "provider",
    annex_iii_points: list[str] | None = None,
    profiles_natural_persons: bool = False,
    direct_human_interaction: bool = False,
    generates_synthetic_content: bool = False,
    deployer_is_employer: bool = False,
) -> dict[str, Any]:
    """Screen one described system and return its verified graph conclusions.

    The optional facts default to False: profiling of natural persons (Article 6(3) last
    subparagraph), direct interaction with people and synthetic content (Article 50), and a
    deployer that is the employer of the affected workers (Article 26(7)).
    """
    if role.casefold() not in {"provider", "deployer"}:
        raise ValueError("Role must be provider or deployer.")
    result = run_audit(AuditProfile(
        system_name=system_name, system_description=system_description,
        intended_purpose=intended_purpose, role=role.casefold(),
        annex_iii_points=tuple(annex_iii_points or ()),
        profiles_natural_persons=profiles_natural_persons,
        direct_human_interaction=direct_human_interaction,
        generates_synthetic_content=generates_synthetic_content,
        deployer_is_employer=deployer_is_employer,
    ), LEGAL_DATABASE)
    return {
        "system_name": result.system_name,
        "risk_categories": result.risk_categories,
        "obligations": result.obligations,
        "transparency_obligations": result.transparency_obligations,
        "key_date": next((claim["value"] for claim in result.conclusions if claim["kind"] == "key_date"), None),
        "conclusions": result.conclusions,
        "paths": result.paths,
    }


def explain_obligation(article: str) -> dict[str, Any]:
    """Find obligations and native graph paths for an article citation."""
    if not article.strip():
        raise ValueError("Provide an article citation, such as Article 26(1).")
    query = (
        "MATCH p=(obligation:Obligation)-[:DEFINED_IN]->(article:Article) "
        "WHERE toLower(obligation.article) CONTAINS toLower($article) "
        "   OR toLower(article.title) CONTAINS toLower($article) "
        "RETURN p, obligation.id AS obligation_id, obligation.title AS title, "
        "obligation.article AS citation ORDER BY citation, obligation.id LIMIT 50"
    )
    return run_read_only_query(query, LEGAL_DATABASE, {"article": article.strip()})


def obligations_as_of(role: str, as_of_date: str) -> dict[str, Any]:
    """List duties bound to a provider/deployer whose application date has arrived."""
    role_name = role.casefold()
    if role_name not in {"provider", "deployer"}:
        raise ValueError("Role must be provider or deployer.")
    as_of = date.fromisoformat(as_of_date).isoformat()
    query = (
        "MATCH duty_path=(obligation:Obligation)-[:BINDS]->(role:Role {id: $role_id}) "
        "MATCH date_path=(obligation)-[:APPLIES_FROM]->(application:ApplicationDate) "
        "WHERE application.effective_date <= $as_of "
        "RETURN duty_path, date_path, obligation.id AS obligation_id, obligation.title AS title, "
        "obligation.article AS article, application.effective_date AS applies_from "
        "ORDER BY application.effective_date, obligation.article LIMIT 200"
    )
    return run_read_only_query(query, LEGAL_DATABASE, {
        "role_id": f"role_{role_name}", "as_of": as_of,
    })


def what_changed_between(earlier_date: str, later_date: str) -> dict[str, Any]:
    """Show superseded application dates whose old/current dates span the given range."""
    earlier = date.fromisoformat(earlier_date).isoformat()
    later = date.fromisoformat(later_date).isoformat()
    if later < earlier:
        raise ValueError("later_date must be on or after earlier_date.")
    query = (
        "MATCH p=(old:ApplicationDate)-[:SUPERSEDED_BY]->(current:ApplicationDate) "
        "WHERE old.effective_date >= $earlier AND current.effective_date <= $later "
        "RETURN p, old.schedule AS schedule, old.effective_date AS previous_date, "
        "current.effective_date AS current_date ORDER BY schedule LIMIT 20"
    )
    return run_read_only_query(query, LEGAL_DATABASE, {"earlier": earlier, "later": later})


def blast_radius(changed_legal_ids: list[str]) -> dict[str, Any]:
    """Find direct and dependent portfolio systems affected by changed legal IDs."""
    ids = sorted(set(item.strip() for item in changed_legal_ids if item.strip()))
    if not ids:
        raise ValueError("Provide at least one changed legal graph ID.")
    return law_change_blast_radius(ids, PORTFOLIO_DATABASE)


def verify_audit(audit_path: str) -> dict[str, Any]:
    """Re-evaluate an audit file from the configured audit directory against current law."""
    path = Path(audit_path).resolve()
    root = AUDIT_DIRECTORY.resolve()
    if not path.is_relative_to(root):
        raise ValueError("The audit path must be inside the configured data/audits directory.")
    comparison = reevaluate_saved_audit(path, LEGAL_DATABASE)
    return {
        "verification_status": comparison["verification_status"],
        "added_conclusions": comparison["added_conclusions"],
        "removed_conclusions": comparison["removed_conclusions"],
        "added_obligations": comparison["added_obligations"],
        "removed_obligations": comparison["removed_obligations"],
        "unsupported_conclusions": comparison["unsupported_conclusions"],
        "paths": comparison["result"].paths,
    }


def find_audits_using_article_tool(article: str) -> list[dict[str, Any]]:
    """Find saved audit QueryRuns that touched the requested article."""
    return find_audits_using_article(article, AUDIT_DIRECTORY)


def propose_fact_correction(
    audit_id: str, current_facts: dict[str, Any], proposed_facts: dict[str, Any], rationale: str,
) -> dict[str, Any]:
    """Create a pending fact-correction proposal; it never edits legal data."""
    return _propose_fact_correction(
        audit_id, current_facts, proposed_facts, rationale, PROPOSALS_DATABASE,
    )


def propose_portfolio_system(
    name: str, description: str, role: str, intended_purpose: str,
) -> dict[str, Any]:
    """Create a pending AI portfolio proposal for a human to approve or reject."""
    return _propose_portfolio_system(
        name, description, role, intended_purpose, PROPOSALS_DATABASE,
    )


for _tool in (
    screen_system, explain_obligation, obligations_as_of, what_changed_between,
    blast_radius, verify_audit, find_audits_using_article_tool,
    propose_fact_correction, propose_portfolio_system,
):
    mcp.tool(name=_tool.__name__.removesuffix("_tool"))(_tool)


if __name__ == "__main__":
    mcp.run(transport="stdio")
