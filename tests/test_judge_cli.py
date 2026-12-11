"""The judge smoke command: read-only, fast, and consistent with the app's own answers."""

from pathlib import Path
import subprocess
import sys
import time

import pytest
from fastapi.testclient import TestClient

from actpath.db import read_connection
from actpath.judge import JUDGE_QUERIES, integrity_seal, run_judge, seal_summary
from api.index import app

ROOT = Path(__file__).resolve().parents[1]


def test_judge_script_exits_zero_in_under_30_seconds_and_prints_the_seal() -> None:
    store = ROOT / "data" / "ai_act.rl"
    before = store.stat().st_mtime_ns
    started = time.perf_counter()
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "judge_smoke.py")],
        cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
    )
    elapsed = time.perf_counter() - started

    assert result.returncode == 0, result.stdout + result.stderr
    assert elapsed < 30
    assert store.stat().st_mtime_ns == before  # opened read-only
    for marker in ("sha256", "relate-db       1.5.0", "decision layer", "text layer",
                   "seal            OK: store", *(name for name, *_ in JUDGE_QUERIES), "OK in"):
        assert marker in result.stdout


def test_judge_queries_agree_with_the_screen_and_what_if_endpoints() -> None:
    result = run_judge()
    assert result["ok"], result["errors"]
    queries = {query["name"]: query for query in result["queries"]}
    assert result["decision_layer"]["nodes"] + result["text_layer"]["nodes"] == result["nodes_total"]

    client = TestClient(app)
    screen = client.post("/api/screen", json={"demo_id": "recruitment-screening"}).json()
    hiring = queries["hiring_verdict_path"]["rows"]
    assert screen["verdict"]["label"] == "HIGH-RISK"
    assert [row["verdict"] for row in hiring] == ["High-risk AI systems listed in Annex III"]
    assert hiring[0]["path"][0] == "annex_iii_4a"
    assert hiring[0]["applies_from"] in {duty["applies_from"] for duty in screen["duties"]}

    what_if = client.post(
        "/api/what-if",
        json={"demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True}},
    ).json()
    flip = queries["what_if_profiling_flip"]["rows"]
    assert [row["exception_applies"] for row in flip] == [True, False]
    assert what_if["before"]["verdict"]["label"] == "NOT HIGH-RISK"
    assert what_if["after"]["verdict"]["label"] == "HIGH-RISK"

    hits = queries["whole_act_human_oversight"]["rows"]
    assert hits[0]["reference"] == "Article 14"


def test_judge_seal_matches_the_api_and_breaks_on_a_foreign_source_or_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    store, source = ROOT / "data" / "ai_act.rl", ROOT / "data" / "ai_act.json"
    result = run_judge()
    seal = result["seal"]
    assert seal["sealed"] and seal["sealed_source_sha256"] == seal["committed_source_sha256"]
    with TestClient(app) as client:
        provenance = client.post("/api/screen", json={"demo_id": "recruitment-screening"}).json()["provenance"]
    assert provenance["store_sha256"] == seal["store_sha256"] == result["store_sha256"]
    assert provenance["graph_version"] == seal["graph_version"]
    assert seal_summary(seal).startswith("OK: store " + seal["store_sha256"][:12])

    foreign = tmp_path / "ai_act.json"
    foreign.write_bytes(source.read_bytes() + b"\n")
    with read_connection(store) as connection:
        broken = integrity_seal(connection, foreign, seal["store_sha256"])
        monkeypatch.setenv("ACTPATH_EXPECTED_STORE_SHA256", "0" * 64)
        pinned = integrity_seal(connection, source, seal["store_sha256"])
    assert not broken["sealed"] and "sealed source SHA-256" in broken["problems"][0]
    assert seal_summary(broken).startswith("BROKEN: ")
    assert not pinned["sealed"] and pinned["problems"] == ["store SHA-256 differs from ACTPATH_EXPECTED_STORE_SHA256"]
