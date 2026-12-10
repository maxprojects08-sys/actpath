"""Obligation cards and verdict cards link to the cited EUR-Lex article."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from streamlit.testing.v1 import AppTest

from actpath.presentation import official_article_url

ROOT = Path(__file__).resolve().parents[1]


def test_every_obligation_has_a_valid_official_article_link() -> None:
    graph = json.loads((ROOT / "data" / "ai_act.json").read_text(encoding="utf-8"))
    obligations = [node for node in graph["nodes"] if node["label"] == "Obligation"]
    assert len(obligations) == 38
    for node in obligations:
        url = urlparse(node.get("source_url", ""))
        assert url.scheme == "https", node["id"]
        assert url.netloc == "eur-lex.europa.eu", node["id"]
        assert url.path == "/legal-content/EN/TXT/", node["id"]
        assert parse_qs(url.query).get("uri") == ["CELEX:02024R1689-20260727"], node["id"]
        assert url.fragment == f"art_{node['article'].split('Article ', 1)[1].split('(', 1)[0].split(';', 1)[0].split(',', 1)[0]}", node["id"]
        assert node["source_url"] == official_article_url(node["article"])


def test_recruitment_result_cards_render_article_links() -> None:
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run(timeout=90)
    picker = next(item for item in app.selectbox if item.label == "Choose a demo scenario")
    picker.set_value("Recruitment screening")
    app.run(timeout=90)
    next(button for button in app.button if button.label == "Load demo result").click()
    app.run(timeout=90)

    assert not app.exception
    rendered = "\n".join(item.value for item in app.markdown)
    assert "View the article" in rendered
    for duty in app.session_state["last_result"].obligations:
        assert duty["source_url"] in rendered
