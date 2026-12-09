"""Offline natural-language smoke evaluation for the eight demos and GPAI provider flow."""

import json
from dataclasses import fields
from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.intake import suggest_analysis_facts
from actpath.presentation import verdict_for_result
from scripts.build_graph import create_database


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    database = tmp_path_factory.mktemp("natural-intake") / "ai_act.rl"
    create_database(Path(__file__).resolve().parents[1] / "data" / "ai_act.json", database)
    return database


@pytest.fixture(scope="module")
def natural_cases() -> list[dict]:
    source = Path(__file__).with_name("natural_language_cases.json")
    return json.loads(source.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def variant_cases() -> list[dict]:
    source = Path(__file__).with_name("natural_language_variant_cases.json")
    return json.loads(source.read_text(encoding="utf-8"))


def test_natural_language_demo_descriptions_classify_without_api_key(monkeypatch, legal_database, natural_cases):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    profile_fields = {item.name for item in fields(AuditProfile)}
    for case in natural_cases:
        facts = suggest_analysis_facts(case["description"], legal_database)
        assert not facts["role_unclear"], case["name"]
        assert not facts["human_decision_unclear"], case["name"]
        if case["name"] == "Customer support chatbot":
            assert facts["uses_third_party_gpai_model"]
        if case["name"] == "Deepfake generator for public-interest content":
            assert "8(b)" not in facts["annex_iii_points"]
        if case["name"] == "Electoral microtargeting":
            assert "8(b)" in facts["annex_iii_points"]
        profile_data = {key: value for key, value in facts.items() if key in profile_fields}
        profile_data["annex_iii_points"] = tuple(profile_data.get("annex_iii_points", []))
        profile_data["possible_prohibited_practices"] = tuple(profile_data.get("possible_prohibited_practices", []))
        profile_data["exception_task_codes"] = tuple(profile_data.get("exception_task_codes", []))
        profile = AuditProfile(case["name"], case["description"], case["description"], **profile_data)
        result = run_audit(profile, legal_database)
        assert verdict_for_result(result)[0] == case["expected_category"], case["name"]


def test_nearest_annex_points_need_a_high_score_or_direct_keyword(legal_database):
    facts = suggest_analysis_facts(
        "We use an AI filter to classify unwanted email as junk.",
        legal_database,
    )
    assert facts["nearby_annex_iii_points"]
    assert facts["annex_iii_points"] == []


def test_thirty_reworded_descriptions_classify_offline(legal_database, variant_cases):
    """Check differently worded scenarios through local extraction and Relate."""
    profile_fields = {item.name for item in fields(AuditProfile)}
    for case in variant_cases:
        facts = suggest_analysis_facts(case["description"], legal_database)
        assert facts["role"] == case["expected_role"], case["name"]
        assert set(case.get("expected_points", [])) <= set(facts["annex_iii_points"]), case["name"]
        assert set(case.get("expected_prohibition", [])) <= set(facts["possible_prohibited_practices"]), case["name"]
        for expected_key, expected_value in case.items():
            if expected_key.startswith("expected_") and expected_key not in {
                "expected_category", "expected_role", "expected_points", "expected_prohibition",
                "expected_related_articles",
            }:
                assert facts.get(expected_key.removeprefix("expected_")) == expected_value, case["name"]
        profile_data = {key: value for key, value in facts.items() if key in profile_fields}
        profile_data["annex_iii_points"] = tuple(profile_data.get("annex_iii_points", []))
        profile_data["possible_prohibited_practices"] = tuple(profile_data.get("possible_prohibited_practices", []))
        profile_data["exception_task_codes"] = tuple(profile_data.get("exception_task_codes", []))
        profile = AuditProfile(case["name"], case["description"], case["description"], **profile_data)
        result = run_audit(profile, legal_database)
        assert verdict_for_result(result)[0] == case["expected_category"], case["name"]
        expected_articles = case.get("expected_related_articles", [])
        actual_related_articles = {item.get("article") for item in result.related_sources}
        assert set(expected_articles) <= actual_related_articles, case["name"]
