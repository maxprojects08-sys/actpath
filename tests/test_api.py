from __future__ import annotations

import os
import json
import subprocess
import sys
import time

import pytest
from fastapi.testclient import TestClient

from actpath.audit import run_audit
from actpath.api_models import AuditProfilePayload
from actpath.db import clear_read_connections
from actpath.demos import DEMOS
from api import index as api
from scripts.export_openapi import OPENAPI_PATH, openapi_json
from scripts.build_graph import DEFAULT_SOURCE, load_graph_data


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory):
    api_dir = tmp_path_factory.mktemp("actpath-api-data")
    os.environ["ACTPATH_DATA_DIR"] = str(api_dir)
    api.legal_graph_snapshot.cache_clear()
    with TestClient(api.app, raise_server_exceptions=False) as test_client:
        yield test_client
    clear_read_connections()
    api.legal_graph_snapshot.cache_clear()
    api._graph_metadata.cache_clear()
    api._cached_screen_payload.cache_clear()
    os.environ.pop("ACTPATH_DATA_DIR", None)


def test_health_and_demos_endpoints(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True
    graph_data = load_graph_data(DEFAULT_SOURCE)
    assert health.json()["nodes"] == len(graph_data["nodes"])
    assert health.json()["relationships"] == len(graph_data["edges"])
    assert health.json()["graph_version"]
    assert health.json()["relate_version"]
    assert health.json()["api_version"]
    assert health.json()["cypher_queries"] == 1

    demos = client.get("/api/demos").json()
    assert demos["cypher_queries"] == 0
    by_id = {item["id"]: item for item in demos["demos"]}
    assert "recruitment-screening" in by_id
    assert "cv-formatting-tool" in by_id


def test_warm_recruitment_screen_stays_under_one_second(client):
    request = {"demo_id": "recruitment-screening"}
    warmup = client.post("/api/screen", json=request)
    assert warmup.status_code == 200
    started = time.perf_counter()
    response = client.post("/api/screen", json=request)
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert elapsed < 1.0, f"Warm /api/screen took {elapsed:.3f}s (limit: 1.000s)."


def test_intake_returns_local_points_and_questions(client):
    response = client.post("/api/intake", json={"description": "Our AI screens and ranks job candidates."})
    assert response.status_code == 200
    payload = response.json()
    assert payload["cypher_queries"] == 2
    assert payload["annex_iii_points"]
    assert all(0 <= item["confidence"] <= 1 for item in payload["annex_iii_points"])
    matching = payload["matching"]
    assert len(matching["candidates"]) == 3
    assert matching["index_names_used"] == ["legal_node_embedding", "legal_node_text"]
    assert "determine the legal risk verdict" in matching["note"]
    assert [item["combined_rank"] for item in matching["candidates"]] == [1, 2, 3]
    assert all(item["vector_score"] is not None for item in matching["candidates"])
    assert any(item["fulltext_score"] is not None for item in matching["candidates"])
    assert len(payload["next_questions"]) <= 2
    assert payload["why_we_ask"]


def test_intake_handles_description_without_follow_up_questions(client):
    response = client.post("/api/intake", json={"description": "We use an AI that ranks job applicants"})
    assert response.status_code == 200, response.text
    assert response.json()["matching"]["candidates"]


@pytest.mark.parametrize(
    ("demo_id", "label"),
    [
        ("recruitment-screening", "HIGH-RISK"),
        ("cv-formatting-tool", "NOT HIGH-RISK"),
        ("school-exam-emotion-monitoring", "PROHIBITED"),
        ("deepfake-generator-for-public-interest-content", "TRANSPARENCY"),
        ("spam-filter", "MINIMAL"),
    ],
)
def test_screen_endpoint_classifies_demo_scenarios(client, demo_id, label):
    response = client.post("/api/screen", json={"demo_id": demo_id})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["verdict"]["label"] == label
    assert payload["cypher_queries"] == payload["provenance"]["query_count"] + 1
    assert payload["meta"]["graph_version"]
    assert payload["meta"]["nodes"] == len(load_graph_data(DEFAULT_SOURCE)["nodes"])
    assert all(isinstance(item["in_force_on_as_of"], bool) for item in payload["duties"])


def test_hiring_duty_dates_and_timeline_follow_omnibus_schedule(client):
    before = client.post("/api/screen", json={
        "demo_id": "recruitment-screening", "as_of": "2027-12-01",
    })
    after = client.post("/api/screen", json={
        "demo_id": "recruitment-screening", "as_of": "2027-12-02",
    })
    assert before.status_code == after.status_code == 200
    high_risk_ids = {
        duty["id"] for duty in after.json()["duties"]
        if duty["applies_from"] == "2027-12-02"
    }
    assert high_risk_ids
    before_by_id = {duty["id"]: duty for duty in before.json()["duties"]}
    after_by_id = {duty["id"]: duty for duty in after.json()["duties"]}
    assert all(not before_by_id[duty_id]["in_force_on_as_of"] for duty_id in high_risk_ids)
    assert all(after_by_id[duty_id]["in_force_on_as_of"] for duty_id in high_risk_ids)
    assert all(after_by_id[duty_id]["original_applies_from"] == "2026-08-02" for duty_id in high_risk_ids)

    timeline = client.post("/api/timeline", json={"demo_id": "recruitment-screening"})
    assert timeline.status_code == 200
    points = {item["date"]: set(item["duty_ids"]) for item in timeline.json()["dates"]}
    assert "2027-12-02" in points and "2028-08-02" in points
    assert high_risk_ids.isdisjoint(points["2027-12-01"]) if "2027-12-01" in points else True
    assert high_risk_ids <= points["2027-12-02"]


def test_screen_rejects_non_iso_as_of_date(client):
    response = client.post("/api/screen", json={"demo_id": "recruitment-screening", "as_of": "next Friday"})
    assert response.status_code == 422


def test_hiring_and_cv_claims_replay_against_read_only_relate_paths(client):
    for demo_id in ("recruitment-screening", "cv-formatting-tool"):
        response = client.post("/api/screen", json={"demo_id": demo_id})
        assert response.status_code == 200, response.text
        payload = response.json()
        claims = [payload["verdict"]["evidence"], *(duty["evidence"] for duty in payload["duties"])]
        assert claims and all(claim and claim["verified"] for claim in claims)
        assert all(claim["path_node_ids"] and claim["cypher"] for claim in claims)
        for claim in claims:
            verified = client.get("/api/verify", params={"claim_id": claim["claim_id"]})
            assert verified.status_code == 200, verified.text
            checked = verified.json()
            assert checked["evidence"]["verified"] is True
            assert checked["evidence"]["query_name"] == claim["query_name"]
            assert set(claim["path_node_ids"]) <= {node["id"] for node in checked["path"]["nodes"]}


def test_verify_rejects_invalid_claim_token(client):
    response = client.get("/api/verify", params={"claim_id": "not-a-claim"})
    assert response.status_code == 400


def test_benchmark_reads_generated_evaluation_and_commission_reports(client):
    response = client.get("/api/benchmark")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["commission_examples"]["total"] == 10
    assert payload["evaluation"]["verdict_correctness"]["count"] == 30
    assert payload["evaluation"]["verdict_correctness"]["total"] == 30
    assert payload["evaluation"]["traps_fallen"]["count"] == 0
    assert payload["evaluation"]["traps_fallen"]["total"] == 17
    assert payload["evaluation"]["graph_backed_claims"]["count"] == 808
    assert payload["evaluation"]["graph_backed_claims"]["total"] == 808
    assert payload["evaluation"]["independent_engine_parity"]["count"] == 45
    assert payload["evaluation"]["independent_engine_parity"]["total"] == 45
    assert payload["cypher_queries"] == 0


def test_checklist_exports_demo_as_markdown_with_paths_and_articles(client):
    response = client.get("/api/checklist", params={"demo_id": "cv-formatting-tool"})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/markdown")
    assert "CV Formatter" in response.text
    assert "provider" in response.text
    assert "not high-risk under article 6(3)" in response.text.casefold()
    assert "Article 6(4)" in response.text
    assert "Art. 49(2)" in response.text
    assert "eur-lex.europa.eu" in response.text
    assert "Evidence query" in response.text
    assert "Evidence path" in response.text


def test_checklist_accepts_profile_and_as_of_query(client):
    profile = {
        "system_name": "Hiring shortlist",
        "system_description": "A system screens and ranks applicants.",
        "intended_purpose": "Support recruitment selection.",
        "role": "deployer",
        "annex_iii_points": ["4(a)"],
        "profiles_natural_persons": True,
        "deployer_is_employer": True,
        "used_at_workplace": True,
    }
    response = client.get("/api/checklist", params={"profile": json.dumps(profile), "as_of": "2027-01-01"})
    assert response.status_code == 200, response.text
    assert "Hiring shortlist" in response.text
    assert "deployer" in response.text
    assert "2027-01-01" in response.text
    assert "Article 26" in response.text
    assert "not yet in force" in response.text


def test_checklist_requires_exactly_one_input(client):
    response = client.get("/api/checklist")
    assert response.status_code == 422


def test_ambiguous_demo_returns_needs_more_fact_without_classifying(client):
    payload = client.post("/api/screen", json={"demo_id": "ambiguous-hiring-role"}).json()
    assert payload["verdict"] is None
    assert payload["needs_more_fact"]["missing_fact"] == "role"
    assert payload["needs_more_fact"]["options"] == ["provider", "deployer"]
    assert payload["cypher_queries"] == 1


def test_cv_formatting_what_if_changes_real_graph_verdict_and_duties(client):
    response = client.post("/api/what-if", json={
        "demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True},
        "as_of": "2027-12-02",
    })
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["before"]["verdict"]["label"] == "NOT HIGH-RISK"
    assert payload["after"]["verdict"]["label"] == "HIGH-RISK"
    assert payload["delta"]["verdict_changed"] is True
    assert all(item["in_force_on_as_of"] for item in payload["after"]["duties"]
               if item["applies_from"] == "2027-12-02")
    assert payload["delta"]["added_duties"]
    assert payload["delta"]["removed_duties"]
    assert {node["status"] for node in payload["diff_graph"]["nodes"]} >= {"added", "removed", "unchanged"}
    assert payload["cypher_queries"] == payload["before"]["provenance"]["query_count"] + payload["after"]["provenance"]["query_count"] + 1


def test_explore_queries_stats_and_read_only_guard(client):
    queries = client.get("/api/explore/queries").json()
    assert queries["cypher_queries"] == 0
    assert queries["queries"]
    example = client.post("/api/explore/run", json={"query_id": "annex_iii_deployer_duties"})
    assert example.status_code == 200, example.text
    assert example.json()["cypher_queries"] == 1
    assert example.json()["rows"]
    assert example.json()["graph"]["nodes"]

    write_attempt = client.post("/api/explore/run", json={"query_id": "write", "query": "CREATE (n)"})
    assert write_attempt.status_code == 422
    unknown = client.post("/api/explore/run", json={"query_id": "MATCH (n) CREATE (x) RETURN x"})
    assert unknown.status_code == 400
    assert unknown.json()["cypher_queries"] == 0

    stats = client.get("/api/graph/stats")
    assert stats.status_code == 200
    assert stats.json()["cypher_queries"] == 10
    assert any(item["label"] == "Obligation" for item in stats.json()["nodes"])
    assert stats.json()["store"]["ok"] is True
    assert stats.json()["decision_layer"]["nodes"] + stats.json()["text_layer"]["nodes"] == sum(
        item["node_count"] for item in stats.json()["nodes"]
    )
    assert len(stats.json()["headline_queries"]) == 5
    assert {item["type"] for item in stats.json()["indexes"]} >= {"VECTOR", "FULLTEXT", "RANGE"}


def test_api_payload_matches_the_shared_audit_engine(client):
    demo = DEMOS["Recruitment screening"]
    profile_payload = AuditProfilePayload.model_validate({
        **{key: value for key, value in demo.items() if key not in {"description", "purpose", "role_unclear"}},
        "system_description": demo["description"], "intended_purpose": demo["purpose"],
    })
    profile = profile_payload.to_audit_profile()
    database, _ = api.legal_graph_snapshot()
    expected = run_audit(profile, database)
    actual = client.post("/api/screen", json={"demo_id": "recruitment-screening"}).json()
    assert actual["verdict"]["label"] == "HIGH-RISK"
    assert {item["id"] for item in actual["duties"]} == {
        item["obligation_id"] for item in [*expected.obligations, *expected.transparency_obligations]
    }
    assert actual["duties_by_deadline"]
    assert actual["meta"]["as_of_date"] == expected.as_of_date
    assert actual["meta"]["as_known_on"] == expected.as_known_on


def test_api_cors_and_import_do_not_load_streamlit(client):
    preflight = client.options("/api/health", headers={
        "Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET",
    })
    assert preflight.headers["access-control-allow-origin"] == "*"
    result = subprocess.run(
        [sys.executable, "-c", "import api.index, sys; print('streamlit' in sys.modules)"],
        check=True, capture_output=True, text=True,
    )
    assert result.stdout.strip() == "False"


def test_api_cors_origins_are_configurable():
    assert api.configured_cors_origins("https://judge.example, http://localhost:3000") == [
        "https://judge.example", "http://localhost:3000",
    ]
    assert api.configured_cors_origins("") == ["*"]


def test_api_errors_are_json_and_graph_snapshot_is_cached(client, monkeypatch):
    not_found = client.get("/not-an-api-route")
    assert not_found.status_code == 404
    assert not_found.headers["content-type"].startswith("application/json")
    assert not_found.json()["error"]["message"]

    invalid = client.post("/api/screen", json={})
    assert invalid.status_code == 422
    assert invalid.headers["content-type"].startswith("application/json")
    assert invalid.json()["error"]["message"]

    monkeypatch.setattr(api, "_benchmark_from_generated_files", lambda: (_ for _ in ()).throw(RuntimeError()))
    internal = client.get("/api/benchmark")
    assert internal.status_code == 500
    assert internal.headers["content-type"].startswith("application/json")
    assert internal.json()["error"]["message"] == "Internal API error."

    api.legal_graph_snapshot.cache_clear()
    first = api.legal_graph_snapshot()
    hits_before = api.legal_graph_snapshot.cache_info().hits
    second = api.legal_graph_snapshot()
    assert second == first
    assert api.legal_graph_snapshot.cache_info().hits == hits_before + 1
    api.legal_graph_snapshot.cache_clear()


def test_exported_openapi_matches_the_live_api_schema():
    assert OPENAPI_PATH.read_text(encoding="utf-8") == openapi_json()
