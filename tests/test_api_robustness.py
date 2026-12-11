"""The public API must answer odd input with a clean 4xx, never a 5xx."""

import pytest
from fastapi.testclient import TestClient

from api.index import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module", autouse=True)
def _keep_client_open():
    """One portal and worker thread for the module, so pooled store connections are reused."""
    with client:
        yield

ODD_TEXT = ["", " ", "a", "🙂" * 50, "x" * 5000, "<script>alert(1)</script>", "DROP TABLE x; MATCH (n) DETACH DELETE n",
            "Nuestra IA clasifica candidatos", "AND OR NOT ((", "\x00\x01"]


@pytest.mark.parametrize("text", ODD_TEXT)
def test_intake_never_crashes(text):
    response = client.post("/api/intake", json={"description": text})
    assert response.status_code < 500, response.text


@pytest.mark.parametrize("body", [
    {}, {"demo_id": "nope"}, {"profile": {}}, {"profile": {"role": "king"}},
    {"profile": {"annex_iii_points": ["99(z)"], "role": "deployer"}},
    {"demo_id": "recruitment-screening", "as_of": "not-a-date"},
    {"demo_id": "recruitment-screening", "as_of": "1999-01-01"},
    {"demo_id": "recruitment-screening", "as_of": "2099-12-31"},
])
def test_screen_never_crashes(body):
    response = client.post("/api/screen", json=body)
    assert response.status_code < 500, response.text


@pytest.mark.parametrize("path", [
    "/api/act/node?id=does_not_exist", "/api/duty/grounding?duty_id=nope", "/api/verify?claim_id=garbage",
    "/api/act/search?q=%22%22", "/api/checklist?demo_id=nope",
])
def test_lookups_never_crash(path):
    assert client.get(path).status_code < 500


def test_what_if_rejects_unknown_fact():
    response = client.post("/api/what-if", json={"demo_id": "cv-formatting-tool", "changes": {"evil": True}})
    assert 400 <= response.status_code < 500
