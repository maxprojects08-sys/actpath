"""Evaluate curated screening examples against the reviewed expectations."""

import json
from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from scripts.build_graph import create_database


@pytest.fixture
def legal_database(tmp_path: Path) -> Path:
    source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    database = tmp_path / "legal.rl"
    create_database(source, database)
    return database


def _verdict(result) -> str:
    categories = " ".join(result.risk_categories).casefold()
    if "prohibited" in categories:
        return "PROHIBITED"
    if "not high-risk under article 6(3)" in categories:
        return "NOT HIGH-RISK"
    if "high-risk" in categories or "high risk" in categories:
        return "HIGH-RISK"
    if result.transparency_obligations:
        return "TRANSPARENCY"
    return "MINIMAL"


def test_golden_screening_cases(legal_database):
    path = Path(__file__).with_name("golden_cases.json")
    cases = json.loads(path.read_text(encoding="utf-8"))
    assert len(cases) == 15
    passed = 0
    failures = []
    for case in cases:
        profile_data = dict(case["profile"])
        for field in ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes"):
            if field in profile_data:
                profile_data[field] = tuple(profile_data[field])
        profile = AuditProfile(case["name"], case["name"], case["name"], **profile_data)
        result = run_audit(profile, legal_database)
        actual = _verdict(result)
        obligations = result.obligations + result.transparency_obligations
        article_text = [item.get("article", "") for item in obligations + result.related_sources]
        missing_articles = [article for article in case.get("required_articles", []) if not any(article in value for value in article_text)]
        present_articles = [article for article in case.get("forbidden_articles", []) if any(article in item.get("article", "") for item in obligations)]
        related_ids = {item.get("id") for item in result.related_sources}
        missing_ids = set(case.get("required_source_ids", [])) - related_ids
        if actual != case["expected_category"] or missing_articles or present_articles or missing_ids:
            failures.append({
                "case": case["name"], "expected": case["expected_category"], "actual": actual,
                "missing_articles": missing_articles, "forbidden_articles_present": present_articles,
                "missing_source_ids": sorted(missing_ids),
            })
        else:
            passed += 1
    assert passed == len(cases), failures
