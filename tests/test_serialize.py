from __future__ import annotations

from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.serialize import serialize_audit
from scripts.build_graph import DEFAULT_SOURCE, create_database


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    database = tmp_path_factory.mktemp("serialize") / "ai_act.rl"
    create_database(DEFAULT_SOURCE, database)
    return database


def _serialized(profile: AuditProfile, database: Path) -> dict:
    result = run_audit(profile, database)
    return serialize_audit(result, profile, graph_version="test-v1", node_count=164,
                           relationship_count=490, relate_version="1.5.0")


def test_serialized_recruitment_has_deduplicated_duties_and_connected_paths(legal_database):
    profile = AuditProfile(
        system_name="Recruitment", system_description="Ranks applicants", intended_purpose="Hiring",
        annex_iii_points=("4(a)",), role="deployer", deployer_is_employer=True, used_at_workplace=True,
        profiles_natural_persons=True,
    )
    payload = _serialized(profile, legal_database)
    assert payload["verdict"]["label"] == "HIGH-RISK"
    assert payload["verdict"]["colour_key"] == "orange"
    ids = [duty["id"] for duty in payload["duties"]]
    assert len(ids) == len(set(ids))
    assert all(duty["eurlex_url"] for duty in payload["duties"])
    assert payload["evidence_graph"]["main_chain"]["nodes"]
    assert payload["evidence_graph"]["full"]["edges"]
    assert payload["provenance"]["query_count"] == payload["cypher_queries"]
    assert payload["meta"]["graph_version"] == "test-v1"


def test_serialized_prohibited_case_exposes_article_five_basis(legal_database):
    profile = AuditProfile(
        system_name="Emotion monitor", system_description="Infers pupils' feelings", intended_purpose="Monitor exams",
        annex_iii_points=("1(c)",), possible_prohibited_practices=("emotion_workplace_or_school",),
        emotion_recognition=True,
    )
    payload = _serialized(profile, legal_database)
    assert payload["verdict"]["label"] == "PROHIBITED"
    assert "Article 5(1)(f)" in payload["verdict"]["legal_basis"]


def test_serialized_omnibus_deadline_has_original_and_current_date(legal_database):
    profile = AuditProfile(
        system_name="Recruitment", system_description="Ranks applicants", intended_purpose="Hiring",
        annex_iii_points=("4(a)",), role="deployer", profiles_natural_persons=True,
        as_of_date="2026-12-10", as_known_on="2026-12-10",
    )
    payload = _serialized(profile, legal_database)
    assert any(item["original_date"] == "2026-08-02" and item["current_date"] == "2027-12-02"
               for item in payload["omnibus_changes"])
    assert any(group["date"] == "2027-12-02" for group in payload["duties_by_deadline"])
