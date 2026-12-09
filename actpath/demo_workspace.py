"""Idempotent one-click demo workspace seeder for ActPath."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.portfolio import (
    DEFAULT_PORTFOLIO_DATABASE,
    list_portfolio_systems,
    register_system_in_portfolio,
)
from actpath.retrieval import DEFAULT_DATABASE
from actpath.storage import DEFAULT_AUDIT_DIRECTORY, list_saved_audits, save_audit

DEMO_WORKSPACE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "profile": AuditProfile(
            system_name="CandidateMatch",
            system_description="A recruitment tool ranks job applicants and recommends interview shortlists to HR staff.",
            intended_purpose="Support recruitment and selection of job applicants.",
            annex_iii_points=("4(a)",),
            deployer_is_employer=True,
            used_at_workplace=True,
            role="deployer",
        ),
        "depends_on": [],
        "model_name": None,
    },
    {
        "profile": AuditProfile(
            system_name="CreditLens",
            system_description="A bank deploys an AI system to evaluate a natural person's creditworthiness for a consumer loan.",
            intended_purpose="Support consumer credit decisions.",
            annex_iii_points=("5(b)",),
            role="deployer",
        ),
        "depends_on": [],
        "model_name": None,
    },
    {
        "profile": AuditProfile(
            system_name="VoteReach",
            system_description="A campaign system profiles voters and directly presents tailored messages designed to influence election choices.",
            intended_purpose="Influence voting behaviour through direct exposure to targeted messages.",
            annex_iii_points=("8(b)",),
            role="provider",
        ),
        "depends_on": [],
        "model_name": None,
    },
    {
        "profile": AuditProfile(
            system_name="HelpDesk AI",
            system_description="We provide a public-facing support chatbot built on a third-party GPT model; it answers customer questions about loan applications and generates synthetic text responses.",
            intended_purpose="Provide customer support and generate conversational text.",
            direct_human_interaction=True,
            generates_synthetic_content=True,
            uses_third_party_gpai_model=True,
            role="provider",
        ),
        "depends_on": ["CreditLens"],
        "model_name": "Shared LLM gateway",
    },
    {
        "profile": AuditProfile(
            system_name="InboxGuard",
            system_description="A mail service classifies incoming messages to move unwanted spam into a junk folder.",
            intended_purpose="Filter unwanted email for an inbox and support service.",
            role="provider",
        ),
        "depends_on": ["HelpDesk AI"],
        "model_name": None,
    },
)


def seed_demo_workspace(
    audit_dir: Path = DEFAULT_AUDIT_DIRECTORY,
    portfolio_db: Path = DEFAULT_PORTFOLIO_DATABASE,
    legal_database: Path = DEFAULT_DATABASE,
) -> dict[str, Any]:
    """Seed five realistic demo audits and portfolio dependencies idempotently."""
    audit_dir = Path(audit_dir)
    portfolio_db = Path(portfolio_db)
    audit_dir.mkdir(parents=True, exist_ok=True)
    portfolio_db.parent.mkdir(parents=True, exist_ok=True)

    existing_audits = list_saved_audits(audit_dir)
    audit_by_name = {item["system_name"]: item["path"] for item in existing_audits}
    existing_portfolio = {item["name"]: item for item in list_portfolio_systems(portfolio_db)}

    created_audits = 0
    registered_systems = 0
    for spec in DEMO_WORKSPACE_SPECS:
        profile: AuditProfile = spec["profile"]
        name = profile.system_name
        audit_path = audit_by_name.get(name, "")
        need_audit = not audit_path
        need_portfolio = name not in existing_portfolio
        if not need_audit and not need_portfolio:
            continue
        result = run_audit(profile, legal_database)
        if need_audit:
            audit_path = str(save_audit(profile, result, audit_dir))
            audit_by_name[name] = audit_path
            created_audits += 1
        if need_portfolio:
            register_system_in_portfolio(
                profile,
                result,
                portfolio_db=portfolio_db,
                audit_path=audit_path,
                depends_on=spec["depends_on"],
                model_name=spec["model_name"],
            )
            registered_systems += 1

    return {
        "created_audits": created_audits,
        "registered_systems": registered_systems,
        "total_audits": len(list_saved_audits(audit_dir)),
        "total_systems": len(list_portfolio_systems(portfolio_db)),
    }
