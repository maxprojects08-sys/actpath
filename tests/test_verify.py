"""Tests for the read-only store inspector."""

import json
from pathlib import Path
import subprocess
import sys

from actpath.verify import verify_store


def test_store_verifier_reports_both_layers_indexes_and_headline_queries(legal_database):
    report = verify_store(legal_database)

    assert report["ok"], report["errors"]
    assert report["store_bytes"] > 30_000_000
    assert len(report["store_sha256"]) == 64
    assert report["relate_version"] == "1.5.0"
    assert report["decision_layer"]["nodes"] + report["text_layer"]["nodes"] == report["nodes"]["total"]
    assert (
        report["decision_layer"]["relationship_total"]
        + report["text_layer"]["relationship_total"]
        + report["cross_layer_relationships"]["total"]
        == report["relationships"]["total"]
    )
    assert len(report["headline_queries"]) == 5
    assert all(query["row_count"] > 0 and query["ms"] >= 0 for query in report["headline_queries"])
    assert {item["type"] for item in report["indexes"]} >= {"VECTOR", "FULLTEXT", "RANGE"}


def test_store_verifier_fails_for_a_missing_file(tmp_path):
    report = verify_store(tmp_path / "missing.rl")

    assert report["ok"] is False
    assert "not found" in report["errors"][0]


def test_store_verifier_script_emits_json_and_succeeds(legal_database):
    script = Path(__file__).resolve().parents[1] / "scripts" / "verify_store.py"
    result = subprocess.run(
        [sys.executable, str(script), "--database", str(legal_database)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout)["ok"] is True
