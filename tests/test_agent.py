"""Tests for the offline-first Ask ActPath agent and Relate session trajectory."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import relate
from streamlit.testing.v1 import AppTest

from actpath.agent import ask_actpath, plan_with_optional_llm, read_agent_session
from actpath.demo_workspace import seed_demo_workspace
from scripts.build_graph import create_database

SOURCE = Path(__file__).resolve().parents[1] / "data" / "ai_act.json"
APP_FILE = SOURCE.parents[1] / "app.py"


@pytest.fixture
def legal_database(tmp_path: Path) -> Path:
    database = tmp_path / "legal.rl"
    create_database(SOURCE, database)
    return database


def test_ask_actpath_routes_offline_and_persists_session_trajectory(
    legal_database: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    audit_dir = tmp_path / "audits"
    portfolio_db = tmp_path / "portfolio.rl"
    sessions_dir = tmp_path / "sessions"
    seed_demo_workspace(audit_dir, portfolio_db, legal_database)

    step1 = ask_actpath(
        "Which saved audits used Article 26?",
        session_id="sess_demo",
        sessions_dir=sessions_dir,
        legal_database=legal_database,
        audit_dir=audit_dir,
        portfolio_db=portfolio_db,
    )
    assert step1["tool"] == "find_audits_using_article"
    assert step1["ok"] is True

    step2 = ask_actpath(
        "What is the Omnibus blast radius for the portfolio?",
        session_id="sess_demo",
        sessions_dir=sessions_dir,
        legal_database=legal_database,
        audit_dir=audit_dir,
        portfolio_db=portfolio_db,
    )
    assert step2["tool"] == "law_change_blast_radius"
    assert step2["ok"] is True

    step3 = ask_actpath(
        "What are the dates for Annex III point 4(a)?",
        session_id="sess_demo",
        sessions_dir=sessions_dir,
        legal_database=legal_database,
        audit_dir=audit_dir,
        portfolio_db=portfolio_db,
    )
    assert step3["tool"] == "read_only_explorer"
    assert step3["ok"] is True

    step4 = ask_actpath(
        "We deploy an AI tool at work to rank job applicants.",
        session_id="sess_demo",
        sessions_dir=sessions_dir,
        legal_database=legal_database,
        audit_dir=audit_dir,
        portfolio_db=portfolio_db,
    )
    assert step4["tool"] == "run_audit"
    assert step4["ok"] is True

    steps = read_agent_session(Path(step4["session_db"]))
    assert [step["order"] for step in steps] == [1, 2, 3, 4]
    assert [step["tool"] for step in steps] == [
        "find_audits_using_article",
        "law_change_blast_radius",
        "read_only_explorer",
        "run_audit",
    ]
    assert all(step["ok"] and step["ms"] >= 0 and step["touched_ids"] for step in steps)

    with relate.connect(step4["session_db"], read_only=True) as connection:
        rows = connection.execute(
            "MATCH (:AgentSession)-[:STEP]->(tc:ToolCall)-[:RAN]->(qr:QueryRun)-[:TOUCHED]->(r:LegalRef) "
            "RETURN count(DISTINCT tc) AS calls, count(DISTINCT r) AS refs"
        ).single()
        assert rows["calls"] == 4
        assert rows["refs"] >= 3
        statuses = connection.execute("MATCH (:ToolCall)-[:RAN]->(qr:QueryRun) RETURN collect(qr.status) AS statuses").single()
        assert statuses["statuses"] and set(statuses["statuses"]) == {"succeeded"}
        with pytest.raises(relate.Error):
            connection.execute("CREATE (:ToolCall {id: 'step_1_find_audits_using_article'})")


def test_ask_actpath_optional_llm_requires_opt_in_and_works_with_consent():
    with pytest.raises(PermissionError):
        plan_with_optional_llm("Which audits used Article 4?", user_opted_in=False, client=object())

    class FakeResponses:
        def create(self, **kwargs):
            return SimpleNamespace(output_text=json.dumps({"tool": "find_audits_using_article", "argument": "Article 4"}))

    class FakeClient:
        responses = FakeResponses()

    tool, args = plan_with_optional_llm("Which audits used Article 4?", user_opted_in=True, client=FakeClient())
    assert tool == "find_audits_using_article"
    assert args == {"article": "Article 4"}


def test_failed_agent_tool_call_is_recorded_as_rolled_back(monkeypatch, tmp_path: Path):
    import actpath.agent as agent_module

    def fail_tool(*args, **kwargs):
        raise relate.Error("simulated query failure")

    monkeypatch.setattr(agent_module, "_execute_tool", fail_tool)
    result = ask_actpath(
        "Look up Article 26", session_id="failed-session", sessions_dir=tmp_path / "sessions",
        legal_database=tmp_path / "missing.rl", audit_dir=tmp_path / "audits", portfolio_db=tmp_path / "portfolio.rl",
    )

    assert result["ok"] is False
    assert result["steps"][0]["query_statuses"] == ["rolled_back"]
    session_file = Path(result["session_db"])
    with relate.connect(str(session_file), read_only=True) as connection:
        query = connection.execute(
            "MATCH (:AgentSession)-[:STEP]->(tc:ToolCall)-[:RAN]->(qr:QueryRun) "
            "RETURN tc.error AS call_error, qr.status AS status, qr.error AS query_error"
        ).single()
        assert query["status"] == "rolled_back"
        assert "simulated query failure" in query["call_error"]
        assert "simulated query failure" in query["query_error"]
        assert connection.execute("MATCH (:LegalRef) RETURN count(*) AS n").single()["n"] == 0


def test_ask_actpath_tab_runs_a_legal_date_question_and_renders_saved_trajectory():
    app = AppTest.from_file(APP_FILE, default_timeout=60).run(timeout=60)
    agent_tab = next(tab for tab in app.tabs if tab.label == "Ask ActPath")

    agent_tab.text_input(key="agent_question_input").set_value(
        "What are the dates for Annex III point 4(a)?"
    )
    app.run(timeout=60)
    agent_tab = next(tab for tab in app.tabs if tab.label == "Ask ActPath")
    agent_tab.button[0].click()
    app.run(timeout=60)

    assert not app.exception
    assert any("read_only_explorer" in element.value for element in app.success)
    assert any("trajectory" in element.value.casefold() for element in app.subheader)
    assert any("Stored in" in element.value for element in app.caption)
