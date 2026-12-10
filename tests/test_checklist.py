"""Tests for the downloadable, human-readable compliance checklist."""

from actpath.audit_types import AuditProfile, AuditResult
from actpath.checklist import build_compliance_checklist


def test_checklist_contains_obligations_citations_dates_and_graph_evidence():
    profile = AuditProfile("Hiring ranker", "Ranks applicants", "Recruitment", role="deployer")
    result = AuditResult(
        system_name="Hiring ranker",
        screening_status="Screening complete",
        as_of_date="2026-12-09",
        as_known_on="2026-12-09",
        risk_categories=["Potential high-risk AI system — Annex III"],
        obligations=[{
            "id": "deployer_human_oversight", "obligation_id": "deployer_human_oversight",
            "title": "Competent human oversight", "summary": "Assign competent human oversight.",
            "article": "Article 26(2)", "applies_from": "2027-12-02", "role_id": "role_deployer",
            "risk_id": "high_risk_annex_iii", "risk_schedule": "annex_iii",
            "applicability_status": "not yet applicable",
            "source": "Regulation (EU) 2024/1689",
        }],
        paths=[{
            "conclusion": "Applicable obligation", "group_title": "Competent human oversight",
            "obligation_id": "deployer_human_oversight", "query": "MATCH p RETURN p",
            "nodes": [
                {"id": "annex_iii_4a", "title": "Recruitment and selection", "type": "AnnexIIIPoint", "article": "Annex III, point 4(a)"},
                {"id": "deployer_human_oversight", "title": "Competent human oversight", "type": "Obligation", "article": "Article 26(2)"},
                {"id": "role_deployer", "title": "Deployer", "type": "Role", "article": "Article 3(4)"},
                {"id": "article_26", "title": "Article 26", "type": "Article", "article": "Article 26"},
                {"id": "date_annex_iii", "title": "Annex III application date", "type": "ApplicationDate", "article": "Article 113", "effective_date": "2027-12-02"},
            ],
            "relationships": [
                {"from": "annex_iii_4a", "type": "REQUIRES", "to": "deployer_human_oversight"},
                {"from": "deployer_human_oversight", "type": "BINDS", "to": "role_deployer"},
            ],
        }],
    )

    markdown = build_compliance_checklist(profile, result)
    assert "Competent human oversight" in markdown
    assert "Article 26(2)" in markdown
    assert "2027-12-02" in markdown
    assert "**Status:** HIGH-RISK — Screening complete" in markdown
    assert "**Key deadline:** Key date: 2 December 2027" in markdown
    assert "Status: not yet applicable" in markdown
    assert "Deadline: 2027-12-02 (358 days remaining)" in markdown
    assert "Annex III, point 4(a)" in markdown
    assert "MATCH p RETURN p" in markdown
    assert "deployer_human_oversight" not in markdown
    assert "role_deployer" not in markdown
