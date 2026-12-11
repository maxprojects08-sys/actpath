"""The what-if runs on a disposable copy, inside a Relate transaction that is always rolled back."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest
import relate

import api.index as api
from actpath.db import clear_read_connections, read_connection
from actpath.retrieval import DEFAULT_DATABASE
from actpath.what_if import PROBE_LABEL, WhatIfExecution, run_rolled_back

TIMING_KEYS = {"ms", "total_ms", "elapsed_ms"}
EXPECTED_EXECUTION = {"transaction": "rolled_back", "store": "disposable copy", "write_probe": "discarded"}


def _sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _without_timing(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_timing(item) for key, item in value.items() if key not in TIMING_KEYS}
    if isinstance(value, list):
        return [_without_timing(item) for item in value]
    return value


def _demo_cases() -> list[tuple[str, dict[str, Any]]]:
    """Every demo with a known role: flip profiling, and flip the role."""
    cases = []
    for demo_id, demo in api.DEMO_BY_ID.items():
        role = demo["profile"].get("role")
        if role is None:
            continue
        cases.append((demo_id, {"profiles_natural_persons": not bool(demo["profile"].get("profiles_natural_persons"))}))
        cases.append((demo_id, {"role": "deployer" if role == "provider" else "provider"}))
    return cases


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory):
    os.environ["ACTPATH_DATA_DIR"] = str(tmp_path_factory.mktemp("actpath-what-if-data"))
    api.legal_graph_snapshot.cache_clear()
    with TestClient(api.app, raise_server_exceptions=False) as test_client:
        yield test_client
    clear_read_connections()
    api.legal_graph_snapshot.cache_clear()
    api._graph_metadata.cache_clear()
    os.environ.pop("ACTPATH_DATA_DIR", None)


def _passthrough(source: Path, work: Any) -> tuple[Any, WhatIfExecution]:
    """The pre-transaction behaviour: run the same work directly on the read-only snapshot."""
    return work(Path(source)), WhatIfExecution(transaction="rolled_back", write_probe="not_run")


def _compare_paths(client: TestClient, monkeypatch: pytest.MonkeyPatch, demo_id: str, changes: dict[str, Any]) -> None:
    request = {"demo_id": demo_id, "changes": changes}
    transactional = client.post("/api/what-if", json=request)
    with monkeypatch.context() as patch:
        patch.setattr(api, "run_rolled_back", _passthrough)
        direct = client.post("/api/what-if", json=request)
    assert transactional.status_code == direct.status_code == 200, (demo_id, changes, transactional.text)
    left, right = transactional.json(), direct.json()
    assert left.pop("execution") == EXPECTED_EXECUTION
    right.pop("execution")
    assert left["delta"] == right["delta"], (demo_id, changes)
    assert _without_timing(left) == _without_timing(right), (demo_id, changes)


def test_what_if_reports_rollback_and_leaves_the_canonical_store_untouched(client):
    snapshot, _ = api.legal_graph_snapshot()
    canonical_before, snapshot_before = _sha(DEFAULT_DATABASE), _sha(snapshot)
    response = client.post("/api/what-if", json={"demo_id": "cv-formatting-tool",
                                                  "changes": {"profiles_natural_persons": True}})
    assert response.status_code == 200, response.text
    assert response.json()["execution"] == EXPECTED_EXECUTION
    assert _sha(DEFAULT_DATABASE) == canonical_before
    assert _sha(snapshot) == snapshot_before
    with relate.connect(str(snapshot), read_only=True) as connection:
        assert connection.execute(f"MATCH (p:{PROBE_LABEL}) RETURN count(p) AS n").single()["n"] == 0


def test_what_if_execution_is_in_the_openapi_contract():
    schema = api.app.openapi()["components"]["schemas"]
    assert "execution" in schema["WhatIfResponse"]["required"]
    assert schema["WhatIfExecution"]["properties"]["transaction"]["const"] == "rolled_back"
    contract = json.loads((Path(__file__).resolve().parents[1] / "web" / "contract" / "openapi.json").read_text())
    assert "WhatIfExecution" in contract["components"]["schemas"]


def test_writes_inside_the_transaction_are_discarded(client):
    snapshot, _ = api.legal_graph_snapshot()

    def write_then_count(store: Path) -> int:
        with read_connection(store) as connection:  # routed to the open transaction
            connection.execute("CREATE (:WhatIfScratch {id: 'scratch'})").fetchall()
            return int(connection.execute("MATCH (n:WhatIfScratch) RETURN count(n) AS n").single()["n"])

    inside, execution = run_rolled_back(snapshot, write_then_count)
    assert inside == 1
    assert execution.as_dict() == EXPECTED_EXECUTION

    def count(store: Path) -> int:
        with read_connection(store) as connection:
            return int(connection.execute("MATCH (n:WhatIfScratch) RETURN count(n) AS n").single()["n"])

    after, _ = run_rolled_back(snapshot, count)
    assert after == 0


def test_a_failed_rollback_fails_closed(client, monkeypatch):
    snapshot, _ = api.legal_graph_snapshot()
    monkeypatch.setattr(relate.Connection, "rollback", lambda self: None)
    with pytest.raises(RuntimeError, match="not rolled back"):
        run_rolled_back(snapshot, lambda store: None)
    monkeypatch.undo()
    _, execution = run_rolled_back(snapshot, lambda store: None)  # a fresh copy replaces the discarded one
    assert execution.as_dict() == EXPECTED_EXECUTION


def test_transaction_returns_the_same_what_if_as_before_for_the_cv_demo(client, monkeypatch):
    _compare_paths(client, monkeypatch, "cv-formatting-tool", {"profiles_natural_persons": True})


@pytest.mark.slow
@pytest.mark.parametrize(("demo_id", "changes"), _demo_cases(), ids=lambda value: json.dumps(value, sort_keys=True))
def test_transaction_returns_the_same_what_if_as_before_for_every_demo(client, monkeypatch, demo_id, changes):
    _compare_paths(client, monkeypatch, demo_id, changes)


def test_judge_mode_record_matches_a_fresh_run(client):
    from scripts.export_what_if_transaction import OUTPUTS, build, render

    web_copy, submission_copy = (path.read_text(encoding="utf-8") for path in OUTPUTS)
    assert web_copy == submission_copy
    recorded = json.loads(web_copy)
    assert recorded["execution"] == EXPECTED_EXECUTION
    assert recorded["canonical_store"]["sha256_unchanged"] is True
    assert render(build()) == web_copy, "Run python -m scripts.export_what_if_transaction"
