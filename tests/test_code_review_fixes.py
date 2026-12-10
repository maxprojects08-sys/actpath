from __future__ import annotations

import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from actpath.audit_types import AuditProfile
from actpath.query_log import record_query_run
from scripts import build_graph as build_graph_module
from scripts.build_graph import DEFAULT_SOURCE


def test_cached_source_check_keys_on_file_stamps(tmp_path, monkeypatch):
    from actpath import audit as audit_module

    source = tmp_path / "source.json"
    database = tmp_path / "database.rl"
    source.write_text("{}", encoding="utf-8")
    database.write_text("db", encoding="utf-8")
    calls = []
    monkeypatch.setattr(
        audit_module, "database_matches_source", lambda src, db: calls.append((src, db)) or True
    )
    audit_module._cached_matches_source.cache_clear()
    source_stamp, database_stamp = audit_module._file_stamp(source), audit_module._file_stamp(database)
    assert audit_module._cached_matches_source(source_stamp, database_stamp)
    assert audit_module._cached_matches_source(source_stamp, database_stamp)
    assert len(calls) == 1
    source.write_text('{"nodes": []}', encoding="utf-8")
    assert audit_module._cached_matches_source(audit_module._file_stamp(source), database_stamp)
    assert len(calls) == 2


def test_rebuild_canonical_skips_current_database(tmp_path, monkeypatch):
    database = tmp_path / "ai_act.rl"
    database.write_text("graph", encoding="utf-8")
    monkeypatch.setattr(build_graph_module, "database_matches_source", lambda source, target: True)
    monkeypatch.setattr(build_graph_module, "create_database", lambda *args: pytest.fail("unexpected rebuild"))
    assert build_graph_module.rebuild_canonical(DEFAULT_SOURCE, database) is False


@pytest.mark.parametrize("value", [None, "", "2026-12-10", 42, []])
def test_screening_day_uses_today_for_invalid_values(value):
    from actpath.ui.screening import _screening_day

    assert _screening_day(value) == date.today()


def test_screening_day_preserves_a_date():
    from actpath.ui.screening import _screening_day

    assert _screening_day(date(2027, 12, 2)) == date(2027, 12, 2)


def test_normalize_legal_dates_repairs_cleared_values_and_clamps_known_date():
    from actpath.ui.screening import _normalize_legal_dates

    state = {"legal_as_of_date": None, "legal_as_known_on": date.today() + timedelta(days=1)}
    _normalize_legal_dates(state)
    assert state == {"legal_as_of_date": date.today(), "legal_as_known_on": date.today()}


def test_require_row_has_rebuild_guidance():
    from actpath.graph_audit import _require_row

    row = {"id": "example"}
    assert _require_row(row, "step") is row
    with pytest.raises(ValueError, match="python scripts/build_graph.py"):
        _require_row(None, "step")


class _BrokenConnection:
    def execute(self, cypher, params):
        raise RuntimeError("original Cypher failure")


def test_failed_query_persistence_does_not_mask_cypher_error(monkeypatch):
    from actpath import query_log

    def fail_persist(run, directory=None):
        raise OSError("read-only directory")

    monkeypatch.setattr(query_log, "persist_failed_query_run", fail_persist)
    runs = []
    with pytest.raises(RuntimeError, match="original Cypher failure"):
        record_query_run(_BrokenConnection(), "test", "MATCH (n) RETURN n", None, runs)
    assert "read-only directory" in runs[0]["persist_error"]


def test_advanced_role_index_handles_unexpected_values():
    from actpath.ui.wizard import _advanced_role_index

    for role in (None, "", "gpai_provider", " PROVIDER", 7):
        assert _advanced_role_index(role) == 0
    assert _advanced_role_index("deployer") == 1


def test_reference_rules_use_real_ensured_by_relation_and_keep_provider_duty():
    source = Path("actpath/eval/reference_rules.py").read_text(encoding="utf-8")
    graph = json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    relation_types = {edge["type"] for edge in graph["edges"]}
    assert '"ENSURES"' not in source
    assert "ENSURED_BY" in relation_types
    assert "ENSURES" not in relation_types
    from actpath.eval.reference_rules import evaluate

    profile = AuditProfile(
        system_name="Hiring provider", system_description="Ranks applicants.",
        intended_purpose="Recruitment.", annex_iii_points=("4(a)",), role="provider",
    )
    decision = evaluate(profile, DEFAULT_SOURCE)
    assert decision.verdict == "HIGH-RISK"
    assert "Article 16" in decision.articles


def test_show_graph_paths_flag_is_backward_compatible_and_cache_is_memoized():
    import inspect

    from actpath.ui.common import cached_screening, show_graph_paths

    parameter = inspect.signature(show_graph_paths).parameters["render_path_graphs"]
    assert parameter.default is True
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert hasattr(cached_screening, "clear")


def test_profile_subprocess_requests_utf8(monkeypatch, tmp_path):
    from actpath import explorer

    captured = {}

    def fake_run(args, **kwargs):
        captured.update(kwargs)
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps({"plan": {}, "timings": {}}), stderr="")

    monkeypatch.setattr(explorer.shutil, "which", lambda _: "relate")
    monkeypatch.setattr(explorer.subprocess, "run", fake_run)
    explorer.profile_read_only_query("MATCH (n:LegalNode) RETURN n.id LIMIT 5", tmp_path / "ai_act.rl")
    assert captured["encoding"] == "utf-8"
    assert captured["errors"] == "replace"
