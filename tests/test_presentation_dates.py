"""The headline date follows the main conclusion, not legal-text retrieval hits."""

from datetime import date
from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.presentation import article_sort_key, key_application_date, verdict_for_result
from scripts.build_graph import create_database


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    destination = tmp_path_factory.mktemp("headline-date") / "ai_act.rl"
    create_database(Path(__file__).resolve().parents[1] / "data" / "ai_act.json", destination)
    return destination


def audit(legal_database: Path, **facts):
    return run_audit(
        AuditProfile("Demo", "Demo", "Demo", **facts),
        legal_database,
    )


@pytest.mark.parametrize(
    ("name", "facts", "expected"),
    [
        ("Recruitment screening", {"annex_iii_points": ("4(a)",), "role": "deployer", "deployer_is_employer": True, "used_at_workplace": True}, "2 December 2027"),
        ("Customer support chatbot", {"direct_human_interaction": True, "generates_synthetic_content": True, "uses_third_party_gpai_model": True}, "2 August 2026"),
        ("Biometric policing scenario", {"possible_prohibited_practices": ("real_time_remote_biometric",)}, "2 February 2025"),
        ("School exam emotion monitoring", {"emotion_recognition": True, "possible_prohibited_practices": ("emotion_workplace_or_school",)}, "2 February 2025"),
        ("Credit scoring", {"annex_iii_points": ("5(b)",), "role": "deployer"}, "2 December 2027"),
        ("Deepfake generator", {"generates_synthetic_content": True, "public_interest_text": True}, "2 August 2026"),
        ("Electoral microtargeting", {"annex_iii_points": ("8(b)",)}, "2 December 2027"),
        ("Spam filter", {}, None),
    ],
)
def test_each_demo_key_date_matches_its_primary_conclusion(legal_database, name, facts, expected):
    result = audit(legal_database, **facts)
    actual = key_application_date(result, today=date(2026, 12, 9))
    if expected is None:
        assert actual is None, name
    else:
        assert actual is not None and expected in actual, (name, actual)
    if name == "Recruitment screening":
        assert "2027" in actual
        assert "2026" not in actual


def test_annex_i_headline_uses_current_product_date(legal_database):
    result = audit(
        legal_database,
        annex_i_product=True,
        annex_i_failure_endangers_safety=True,
        annex_i_non_safety_only_use=False,
    )
    assert "2 August 2028" in key_application_date(result, today=date(2026, 12, 9))


def test_gp_ai_provider_has_its_own_blue_verdict_and_application_date(legal_database):
    result = audit(legal_database, provides_gpai_model=True)
    assert "General-purpose AI model provider — Chapter V" in result.risk_categories
    assert verdict_for_result(result) == ("GPAI", "#1d4ed8", "#dbeafe")
    assert "2 August 2025" in key_application_date(result, today=date(2026, 12, 9))


def test_articles_sort_numerically_and_by_subsection():
    items = [{"article": value} for value in ("Article 26(11)", "Article 10", "Article 9", "Article 26(1)")]
    ordered = [item["article"] for item in sorted(items, key=article_sort_key)]
    assert ordered == ["Article 9", "Article 10", "Article 26(1)", "Article 26(11)"]


def test_missing_custom_database_has_clear_build_command(tmp_path):
    missing = tmp_path / "missing.rl"
    with pytest.raises(FileNotFoundError, match=r"python scripts/build_graph\.py"):
        audit(missing)
