from datetime import date
from pathlib import Path

import pytest

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.presentation import key_application_date
from scripts.build_graph import create_database


@pytest.fixture(scope="module")
def legal_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    database = tmp_path_factory.mktemp("bitemporal-law") / "ai_act.rl"
    create_database(Path(__file__).resolve().parents[1] / "data" / "ai_act.json", database)
    return database


def hiring_profile(as_of: str, as_known_on: str) -> AuditProfile:
    return AuditProfile(
        system_name="Hiring ranker",
        system_description="A deployer uses a model to rank job applicants at work.",
        intended_purpose="Rank job applicants for interviews",
        annex_iii_points=("4(a)",),
        role="deployer",
        deployer_is_employer=True,
        used_at_workplace=True,
        as_of_date=as_of,
        as_known_on=as_known_on,
    )


def deployer_worker_duty(result):
    return next(item for item in result.obligations if item["obligation_id"] == "deployer_worker_notice")


def test_as_known_on_publication_boundary_selects_original_then_amended_schedule(legal_database):
    before_publication = run_audit(hiring_profile("2026-09-02", "2026-07-23"), legal_database)
    on_publication = run_audit(hiring_profile("2026-09-02", "2026-07-24"), legal_database)

    assert deployer_worker_duty(before_publication)["applies_from"] == "2026-08-02"
    assert deployer_worker_duty(before_publication)["applicability_status"] == "in force"
    assert deployer_worker_duty(on_publication)["applies_from"] == "2027-12-02"
    assert deployer_worker_duty(on_publication)["applicability_status"] == "not yet applicable"
    assert "2 August 2026" in key_application_date(before_publication, today=date(2026, 9, 2))
    assert "2 December 2027" in key_application_date(on_publication, today=date(2026, 9, 2))
    assert before_publication.application_versions[0]["version_id"] == "law_version_ai_act_2024"
    assert on_publication.application_versions[0]["version_id"] == "law_version_omnibus_2026"


@pytest.mark.parametrize(
    ("as_of", "expected_date", "expected_version"),
    [
        ("2026-07-26", "2026-08-02", "law_version_ai_act_2024"),
        ("2026-07-27", "2027-12-02", "law_version_omnibus_2026"),
        ("2027-12-01", "2027-12-02", "law_version_omnibus_2026"),
        ("2027-12-02", "2027-12-02", "law_version_omnibus_2026"),
    ],
)
def test_valid_time_boundaries_select_the_law_version_in_force(legal_database, as_of, expected_date, expected_version):
    result = run_audit(hiring_profile(as_of, "2026-09-02"), legal_database)

    assert deployer_worker_duty(result)["applies_from"] == expected_date
    assert result.application_versions[0]["version_id"] == expected_version


def test_every_legal_node_has_record_and_valid_time_metadata():
    import json

    graph = json.loads((Path(__file__).resolve().parents[1] / "data" / "ai_act.json").read_text(encoding="utf-8"))
    assert all(node.get("recorded_from") and node.get("valid_from") for node in graph["nodes"])
    versions = {node["id"]: node for node in graph["nodes"] if node["label"] == "LegalVersion"}
    assert versions["law_version_omnibus_2026"]["recorded_from"] == "2026-07-24"
    assert versions["law_version_omnibus_2026"]["valid_from"] == "2026-07-27"


def test_stale_canonical_graph_is_rebuilt_from_the_current_legal_source(tmp_path, monkeypatch):
    import actpath.audit as audit_module
    import json

    stale_source = tmp_path / "stale.json"
    current_source = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
    data = json.loads(current_source.read_text(encoding="utf-8"))
    data["version"] = "older-version"
    stale_source.write_text(json.dumps(data), encoding="utf-8")
    database = tmp_path / "canonical.rl"
    create_database(stale_source, database)
    monkeypatch.setattr(audit_module, "DEFAULT_DATABASE", database)

    result = audit_module.run_audit(hiring_profile("2026-09-02", "2026-09-02"), database)

    assert deployer_worker_duty(result)["applies_from"] == "2027-12-02"
    assert audit_module.database_matches_source(audit_module.DEFAULT_SOURCE, database)
