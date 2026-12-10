"""Held-out local extraction quality, separate from authored intake training cases."""

import json
from pathlib import Path

import pytest

from actpath.intake import suggest_analysis_facts
from scripts.build_graph import create_database


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    database = tmp_path_factory.mktemp("heldout-intake") / "ai_act.rl"
    create_database(Path(__file__).resolve().parents[1] / "data" / "ai_act.json", database)
    return database


@pytest.fixture(scope="module")
def heldout_cases() -> list[dict]:
    path = Path(__file__).with_name("heldout_cases.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_heldout_extraction_meets_point_and_practice_target(legal_database: Path, heldout_cases: list[dict]) -> None:
    assert len(heldout_cases) >= 25
    detected = 0
    false_positives: list[dict[str, object]] = []
    other_misses: list[dict[str, object]] = []
    for case in heldout_cases:
        description = case["description"]
        facts = suggest_analysis_facts(description, legal_database)
        actual_points = sorted(facts["annex_iii_points"])
        expected_points = sorted(case["expected_points"])
        actual_practices = sorted(facts["possible_prohibited_practices"])
        expected_practices = sorted(case["expected_practices"])
        extra_points = sorted(set(actual_points) - set(expected_points))
        extra_practices = sorted(set(actual_practices) - set(expected_practices))
        missing_points = sorted(set(expected_points) - set(actual_points))
        missing_practices = sorted(set(expected_practices) - set(actual_practices))
        if extra_points or extra_practices:
            false_positives.append({"case": case["name"], "points": extra_points, "practices": extra_practices})
        if not missing_points and not missing_practices:
            detected += 1
        else:
            other_misses.append({"case": case["name"], "points": missing_points, "practices": missing_practices})
        role_issues: list[str] = []
        if "expected_role" in case and facts["role"] != case["expected_role"]:
            role_issues.append(f"role expected={case['expected_role']}, actual={facts['role']}")
        if "public_body" in case and facts.get("deployer_is_public_body", False) != case["public_body"]:
            role_issues.append("public-body fact was missed")
        if role_issues:
            other_misses.append({"case": case["name"], "role": role_issues})
    rate = detected / len(heldout_cases)
    assert rate >= 0.8, {"detected": detected, "total": len(heldout_cases), "rate": rate, "misses": other_misses}
    assert not false_positives, {"false_positives": false_positives}
    assert not other_misses, {"misses": other_misses}


def test_place_only_police_forecasts_are_not_personal_risk_profiles(legal_database: Path) -> None:
    description = "The police schedule patrols using a map of predicted crime hotspots rather than scores about named people."
    facts = suggest_analysis_facts(description, legal_database)
    assert facts["annex_iii_points"] == []
    assert facts["possible_prohibited_practices"] == []
    assert facts["open_questions"] and facts["open_questions"][0]["id"] == "area"
