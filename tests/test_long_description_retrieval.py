"""Long system descriptions must not exceed Relate's 1024-clause full-text query limit."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from actpath.db import clear_read_connections
from api import index as api

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.retrieval import (
    MAX_FULLTEXT_TERMS,
    TOKEN_PATTERN,
    annex_iii_match_provenance,
    fulltext_query_text,
    retrieve_legal_nodes,
)

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "ai_act.rl"

# A public-sector inspection-prioritisation description in the style of a transparency-record
# entry; repeated to roughly 600 words so purpose + description together exceed 1024 terms.
_PARAGRAPH = (
    "The food hygiene rating scheme model helps local authority officers prioritise which food "
    "business establishments to inspect first. It uses registration data, previous inspection "
    "outcomes, complaints received, business type and trading history to estimate the likelihood "
    "that an establishment is not compliant with food hygiene law. Officers review the ranked list, "
    "apply their professional judgement and decide every inspection themselves; the model does not "
    "issue ratings, sanctions or enforcement notices. Outputs are monitored monthly for drift, and "
    "the council publishes a transparency record describing data sources, accountability and the "
    "human oversight arrangements that govern how the tool is used in day-to-day regulatory work. "
)
LONG_DESCRIPTION = (_PARAGRAPH * 6).strip()


def test_long_description_is_over_the_engine_limit_when_doubled() -> None:
    doubled = " ".join((LONG_DESCRIPTION, LONG_DESCRIPTION))
    assert len(LONG_DESCRIPTION.split()) >= 550
    assert len(TOKEN_PATTERN.findall(doubled.casefold())) > 1024


def test_fulltext_query_text_passes_short_queries_through_unchanged() -> None:
    tokens = ["human", "oversight", "human", "recruitment"]
    assert fulltext_query_text(tokens) == "human oversight human recruitment"


def test_fulltext_query_text_dedupes_and_caps_long_queries() -> None:
    repeated = ["food", "hygiene", "food"] * 600
    assert fulltext_query_text(repeated) == "food hygiene"
    distinct = [f"term{index}" for index in range(3000)]
    capped = fulltext_query_text(distinct).split()
    assert len(capped) == MAX_FULLTEXT_TERMS
    assert capped == distinct[:MAX_FULLTEXT_TERMS]


def test_retrieval_accepts_long_doubled_descriptions() -> None:
    doubled = " ".join((LONG_DESCRIPTION, LONG_DESCRIPTION, "EU AI Act risk obligations"))
    for fusion in ("native", "hand_written"):
        runs: list[dict] = []
        retrieve_legal_nodes(doubled, STORE, 5, query_runs=runs, fusion=fusion)
        assert runs and not runs[-1].get("error")
        assert len(json.loads(runs[-1]["params_json"])["query"].split()) <= MAX_FULLTEXT_TERMS
    provenance = annex_iii_match_provenance(doubled, STORE)
    assert provenance["index_names_used"] == ["legal_node_embedding", "legal_node_text"]


def test_run_audit_accepts_long_description_and_purpose() -> None:
    profile = AuditProfile(
        "Food Hygiene Rating Scheme (FHRS) AI",
        LONG_DESCRIPTION,
        LONG_DESCRIPTION,
    )
    result = run_audit(profile, STORE)
    assert result.screening_status
    assert any(run["name"] == "hybrid_retrieval" for run in result.query_runs)


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory):
    os.environ["ACTPATH_DATA_DIR"] = str(tmp_path_factory.mktemp("actpath-long-description"))
    api.legal_graph_snapshot.cache_clear()
    with TestClient(api.app, raise_server_exceptions=False) as test_client:
        yield test_client
    clear_read_connections()
    api.legal_graph_snapshot.cache_clear()
    api._graph_metadata.cache_clear()
    api._cached_screen_payload.cache_clear()
    os.environ.pop("ACTPATH_DATA_DIR", None)


def test_screen_endpoint_accepts_long_description(client: TestClient) -> None:
    response = client.post("/api/screen", json={"profile": {
        "system_name": "Food Hygiene Rating Scheme (FHRS) AI",
        "system_description": LONG_DESCRIPTION,
        "intended_purpose": LONG_DESCRIPTION,
        "role": "deployer",
    }})
    assert response.status_code == 200, response.text[:500]
    body = response.json()
    assert body["needs_more_fact"] is None and body["verdict"] is not None
