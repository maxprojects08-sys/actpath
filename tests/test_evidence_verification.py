"""Verify that conclusion evidence IDs resolve to reproducible current Relate paths."""

import pytest
from pathlib import Path

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.evidence import bind_and_verify_evidence
from actpath.storage import reevaluate_saved_audit, save_audit
from scripts.build_graph import create_database


def _database(tmp_path: Path) -> Path:
    database = tmp_path / "legal.rl"
    source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    create_database(source, database)
    return database


@pytest.mark.slow
def test_verdict_obligation_article_and_date_claims_have_verified_evidence(tmp_path: Path) -> None:
    database = _database(tmp_path)
    result = run_audit(
        AuditProfile("Hiring", "AI ranks applicants", "Recruitment", annex_iii_points=("4(a)",), role="provider"),
        database,
    )

    assert result.conclusions
    assert all(claim["evidence_id"] and claim["query_run_id"] is not None and claim["certain"] for claim in result.conclusions)
    assert all(path["evidence_id"] and path["verified"] for path in result.paths)
    assert all(item["evidence_id"] and item["article_evidence_id"] for item in result.obligations)
    assert all(item["date_evidence_id"] for item in result.obligations if item.get("applies_from"))
    key_date = next(claim for claim in result.conclusions if claim["kind"] == "key_date")
    assert key_date["evidence_id"] and key_date["certain"]


@pytest.mark.slow
def test_verifier_rejects_a_fabricated_legal_node_citation(tmp_path: Path) -> None:
    database = _database(tmp_path)
    result = run_audit(
        AuditProfile("Hiring", "AI ranks applicants", "Recruitment", annex_iii_points=("4(a)",), role="provider"),
        database,
    )
    target = next(path for path in result.paths if path.get("high_risk") is True)
    target["nodes"][0]["id"] = "fabricated_legal_node"

    checked = bind_and_verify_evidence(result, database)

    assert target["evidence_id"] is not None
    assert target["verified"] is False
    category = next(claim for claim in checked.conclusions if claim["kind"] == "category")
    assert category["certain"] is False


@pytest.mark.slow
def test_saved_pre_omnibus_audit_is_marked_changed_and_has_current_paths(tmp_path: Path) -> None:
    database = _database(tmp_path)
    profile = AuditProfile(
        "Historical hiring system", "AI ranks applicants", "Recruitment", annex_iii_points=("4(a)",),
        role="provider", as_of_date="2026-09-02", as_known_on="2026-07-23",
    )
    historical = run_audit(profile, database)
    saved_file = save_audit(profile, historical, tmp_path / "audits")

    comparison = reevaluate_saved_audit(saved_file, database)

    assert comparison["verification_status"] == "changed"
    old_dates = {node.get("effective_date") for path in comparison["saved"]["snapshot"]["paths"] for node in path["nodes"] if node.get("type") == "ApplicationDate"}
    new_dates = {node.get("effective_date") for path in comparison["result"].paths for node in path["nodes"] if node.get("type") == "ApplicationDate"}
    assert "2026-08-02" in old_dates
    assert "2027-12-02" in new_dates
    assert comparison["result"].paths
    assert all(path["verified"] for path in comparison["result"].paths)
