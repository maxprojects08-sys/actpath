"""Every screen, what-if and verify answer names the store it came from; verify refuses a foreign store."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api.index as api_index
from api.index import app

STORE = Path(__file__).resolve().parents[1] / "data" / "ai_act.rl"
client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def _keep_client_open():
    """One portal and worker thread for the module, so pooled store connections are reused."""
    with client:
        yield


@pytest.fixture(autouse=True)
def fresh_seal():
    api_index._integrity_seal.cache_clear()
    yield
    api_index._integrity_seal.cache_clear()


def _store_hash() -> str:
    return sha256(STORE.read_bytes()).hexdigest()


def _claim_id() -> str:
    body = client.post("/api/screen", json={"demo_id": "recruitment-screening"}).json()
    return body["verdict"]["evidence"]["claim_id"]


def test_screen_and_what_if_provenance_carry_the_store_seal() -> None:
    screen = client.post("/api/screen", json={"demo_id": "recruitment-screening"}).json()
    assert screen["provenance"]["store_sha256"] == _store_hash()
    assert screen["provenance"]["graph_version"] == screen["meta"]["graph_version"]

    what_if = client.post(
        "/api/what-if", json={"demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True}},
    ).json()
    for side in ("before", "after"):
        assert what_if[side]["provenance"]["store_sha256"] == _store_hash()
        assert what_if[side]["provenance"]["graph_version"] == screen["meta"]["graph_version"]

    unresolved = client.post("/api/screen", json={"demo_id": "ambiguous-hiring-role"}).json()
    assert unresolved["provenance"]["store_sha256"] == _store_hash()


def test_verify_reports_a_sealed_store() -> None:
    response = client.get("/api/verify", params={"claim_id": _claim_id()})
    assert response.status_code == 200, response.text
    seal = response.json()["provenance"]
    assert seal["sealed"] is True
    assert seal["store_sha256"] == _store_hash()
    assert seal["source_sha256"] == seal["committed_source_sha256"]
    assert seal["graph_version"] == seal["committed_graph_version"]


def test_verify_fails_loudly_when_the_store_does_not_match_the_committed_source(monkeypatch) -> None:
    claim_id = _claim_id()
    monkeypatch.setattr(api_index, "source_fingerprint", lambda _path: "0" * 64)
    api_index._integrity_seal.cache_clear()
    response = client.get("/api/verify", params={"claim_id": claim_id})
    assert response.status_code == 409
    message = response.json()["error"]["message"]
    assert "Store integrity check failed" in message and "data/ai_act.json" in message


def test_verify_fails_when_a_pinned_store_hash_differs(monkeypatch) -> None:
    claim_id = _claim_id()
    monkeypatch.setenv("ACTPATH_EXPECTED_STORE_SHA256", "f" * 64)
    api_index._integrity_seal.cache_clear()
    response = client.get("/api/verify", params={"claim_id": claim_id})
    assert response.status_code == 409
    assert "ACTPATH_EXPECTED_STORE_SHA256" in response.json()["error"]["message"]
