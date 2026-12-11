"""Deliberately simple keyword-only baseline; it uses no graph traversal or dates."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def load_legal_nodes(path: Path) -> list[dict[str, Any]]:
    """Load legal text nodes from the canonical JSON graph source."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    # Keep the authored AI Act baseline comparable after adding other instruments
    # to the same graph source. GDPR text is not part of this EU AI Act keyword baseline.
    return [node for node in payload["nodes"] if node.get("instrument") != "GDPR"]


def keyword_search(description: str, nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank legal nodes by shared terms, without Relate, Cypher, or temporal logic."""
    terms = set(re.findall(r"[a-z0-9]+", description.casefold())) - {
        "ai", "system", "use", "uses", "using", "the", "and", "for", "with", "from"
    }
    ranked: list[tuple[int, dict[str, Any]]] = []
    for node in nodes:
        text = " ".join(str(node.get(key, "")) for key in ("title", "summary", "article", "search_text")).casefold()
        overlap = len(terms.intersection(re.findall(r"[a-z0-9]+", text)))
        if overlap:
            ranked.append((overlap, node))
    ranked.sort(key=lambda item: (-item[0], str(item[1].get("id", ""))))
    return [node for _, node in ranked[:8]]


def predict(description: str, nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a naive verdict and article mentions from the best lexical hits."""
    hits = keyword_search(description, nodes)
    labels = [str(node.get("label", "")) for node in hits]
    if "ProhibitedPractice" in labels:
        verdict = "PROHIBITED"
    elif "AnnexIIIPoint" in labels or "RiskCategory" in labels:
        verdict = "HIGH-RISK"
    elif any("Article 50" in str(node.get("article", "")) for node in hits):
        verdict = "TRANSPARENCY"
    else:
        verdict = "MINIMAL"
    articles = {str(node["article"]) for node in hits if node.get("article")}
    return {"verdict": verdict, "articles": articles, "hits": hits, "date": None}
