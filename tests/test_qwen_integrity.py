"""Tests for the ActPath graph integrity checker (owned by the qwen-code lane)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from actpath.integrity import (
    DEFAULT_DATABASE,
    DEFAULT_SOURCE,
    check_json,
    format_report,
    load_source,
    validate,
)
from scripts.validate_graph import main as validate_main


@pytest.fixture(scope="module")
def source_data() -> dict:
    return load_source(DEFAULT_SOURCE)


def test_real_source_has_no_errors(source_data: dict) -> None:
    findings = check_json(source_data)
    errors = [item for item in findings if item["severity"] == "error"]
    assert not errors, f"Unexpected integrity errors: {errors}"


def test_every_obligation_is_wired(source_data: dict) -> None:
    nodes = {node["id"]: node for node in source_data["nodes"]}
    outgoing: dict[str, list[tuple[str, str]]] = {}
    for edge in source_data["edges"]:
        outgoing.setdefault(edge["from"], []).append((edge["type"], edge["to"]))
    obligations = [node for node in source_data["nodes"] if node["label"] == "Obligation"]
    assert obligations, "The legal graph must contain Obligations"
    for obligation in obligations:
        links = outgoing.get(obligation["id"], [])
        assert any(kind == "BINDS" and nodes[target]["label"] == "Role" for kind, target in links), obligation["id"]
        assert any(
            kind == "APPLIES_FROM" and nodes[target]["label"] == "ApplicationDate" for kind, target in links
        ), obligation["id"]
        assert str(obligation.get("source", "")).strip(), obligation["id"]
        assert str(obligation.get("article", "")).strip(), obligation["id"]


def test_no_duplicate_ids_or_dangling_edges(source_data: dict) -> None:
    ids = [node["id"] for node in source_data["nodes"]]
    assert len(ids) == len(set(ids))
    id_set = set(ids)
    for edge in source_data["edges"]:
        assert edge["from"] in id_set and edge["to"] in id_set, edge


def test_duplicate_id_detected() -> None:
    data = copy.deepcopy(load_source(DEFAULT_SOURCE))
    data["nodes"].append(dict(data["nodes"][0]))
    findings = check_json(data)
    assert any(item["check"] == "duplicate_ids" and item["severity"] == "error" for item in findings)


def test_dangling_edge_detected() -> None:
    data = copy.deepcopy(load_source(DEFAULT_SOURCE))
    data["edges"].append({"from": "ai_act", "type": "REQUIRES", "to": "nonexistent_node"})
    findings = check_json(data)
    assert any(item["check"] == "dangling_edges" and item["severity"] == "error" for item in findings)


def test_unwired_obligation_detected() -> None:
    data = copy.deepcopy(load_source(DEFAULT_SOURCE))
    target = next(node for node in data["nodes"] if node["label"] == "Obligation")
    data["edges"] = [edge for edge in data["edges"] if edge["from"] != target["id"]]
    findings = check_json(data)
    checks = {item["check"] for item in findings if item["severity"] == "error"}
    assert "obligation_role_binding" in checks
    assert "obligation_date" in checks


def test_missing_needs_review_on_duty_is_error() -> None:
    data = copy.deepcopy(load_source(DEFAULT_SOURCE))
    target = next(node for node in data["nodes"] if node["label"] == "Obligation")
    del target["needs_review"]
    findings = check_json(data)
    assert any(
        item["check"] == "needs_review" and item["severity"] == "error" and target["id"] in item["message"]
        for item in findings
    )


def test_validate_reports_no_known_data_observations(source_data: dict) -> None:
    """The known orphan/count/review observations have been corrected."""
    report = validate(DEFAULT_SOURCE, database=None)
    messages = " | ".join(item["message"] for item in report["findings"])
    assert "gpai_preexisting_model_transition" not in messages
    assert "law_version_ai_act_2024" not in messages
    assert "README update needed" not in messages
    assert not report["warnings"]
    assert report["ok"] is True


@pytest.mark.skipif(not Path(DEFAULT_DATABASE).is_file(), reason="canonical Relate store not built")
def test_relate_store_matches_source() -> None:
    report = validate(DEFAULT_SOURCE, DEFAULT_DATABASE)
    store_findings = [item for item in report["findings"] if item["check"] == "relate_store"]
    assert store_findings, "Expected a relate_store finding"
    assert not [item for item in store_findings if item["severity"] == "error"], store_findings


def test_cli_exit_code_zero_on_clean_source(capsys: pytest.CaptureFixture[str]) -> None:
    code = validate_main(["--json-only"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Result: PASSED" in captured.out


def test_cli_json_output(capsys: pytest.CaptureFixture[str]) -> None:
    import json

    code = validate_main(["--json-only", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    graph = json.loads((Path(__file__).resolve().parents[1] / "data" / "ai_act.json").read_text(encoding="utf-8"))
    assert payload["counts"]["nodes"] == len(graph["nodes"])
    assert payload["counts"]["relationships"] == len(graph["edges"])


def test_format_report_is_readable() -> None:
    report = validate(DEFAULT_SOURCE, database=None)
    text = format_report(report)
    assert "ActPath graph integrity report" in text
    assert "Result:" in text
