"""The scripted MCP agent demo transcript is real, labelled honestly and reproducible."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from scripts import actpath_mcp
from scripts.agent_demo import CASES, FULL_JSON, MARKDOWN, render_markdown, run


def test_committed_markdown_is_rendered_from_the_committed_json():
    data = json.loads(FULL_JSON.read_text(encoding="utf-8"))
    assert MARKDOWN.read_text(encoding="utf-8") == render_markdown(data)
    assert [case["id"] for case in data["cases"]] == [case.id for case in CASES]
    for case, spec in zip(data["cases"], CASES):
        assert case["tool_calls"] == len(case["calls"]) == len(spec.steps)
        assert [call["tool"] for call in case["calls"]] == [step.tool for step in spec.steps]
        assert not any(call["is_error"] for call in case["calls"])


def test_markdown_says_it_is_a_scripted_demo_not_an_evaluation():
    head = MARKDOWN.read_text(encoding="utf-8")[:1200]
    assert "NOT an A/B test and NOT an evaluation" in head
    assert "No LLM is involved" in head
    assert "scripted" in head


def test_screen_system_passes_the_optional_facts(legal_database: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(actpath_mcp, "LEGAL_DATABASE", legal_database)
    plain = actpath_mcp.screen_system("Chat", "Customer chatbot", "Support", "provider")
    chatbot = actpath_mcp.screen_system("Chat", "Customer chatbot", "Support", "provider",
                                        direct_human_interaction=True)
    assert not plain["transparency_obligations"]
    assert chatbot["transparency_obligations"]


# The screening call has no fixed date, so its schedule conclusion names the day the demo was run.
_RUN_DAY = re.compile(r"as of \d{4}-\d{2}-\d{2} \(known on \d{4}-\d{2}-\d{2}\)")


def _undated(text: str) -> str:
    return _RUN_DAY.sub("as of <run day> (known on <run day>)", text)


@pytest.mark.slow
def test_agent_demo_matches_a_fresh_mcp_run():
    data = run()
    assert _undated(MARKDOWN.read_text(encoding="utf-8")) == _undated(render_markdown(data)), "Run python -m scripts.agent_demo"
    full = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    assert _undated(FULL_JSON.read_text(encoding="utf-8")) == _undated(full), "Run python -m scripts.agent_demo"
