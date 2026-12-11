"""Native Relate hybrid fusion (SEARCH ... COMBINE ... USING WRRF) against the hand-written RRF oracle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from actpath.retrieval import retrieve_legal_nodes

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "ai_act.rl"
SAMPLE = [
    "A recruitment tool ranks job applicants and recommends interview shortlists to HR staff.",
    "human oversight recruitment",
    "general-purpose AI model documentation systemic risk duties pre-existing model transition Article 53 55 111(3)",
    "synthetic content Article 50(2) pre-existing systems transition deadline 2 December 2026 Article 111(4)",
    "A bank scores loan applicants for creditworthiness.",
]


def _descriptions() -> list[str]:
    texts: list[str] = []
    for name in ("heldout_nl_cases.json", "natural_language_cases.json", "heldout_cases.json"):
        for case in json.loads((ROOT / "tests" / name).read_text(encoding="utf-8")):
            texts.append(str(case["description"]))
    return texts + SAMPLE


def _selection(text: str, fusion: str) -> list[str]:
    return [item["id"] for item in retrieve_legal_nodes(text, STORE, 5, fusion=fusion)]


def test_retrieval_uses_native_wrrf_and_records_the_query() -> None:
    runs: list[dict] = []
    native = retrieve_legal_nodes(SAMPLE[1], STORE, 5, query_runs=runs)
    assert native and "USING WRRF" in runs[0]["cypher"] and not runs[0].get("error")
    top = native[0]
    expected = sum(1.0 / (61 + rank) for rank in (top["vector_rank"], top["fulltext_rank"]) if rank is not None)
    assert top["rrf_score"] == pytest.approx(expected)


@pytest.mark.parametrize("text", SAMPLE)
def test_native_fusion_selects_the_same_sources_as_the_oracle(text: str) -> None:
    assert _selection(text, "native") == _selection(text, "hand_written")


@pytest.mark.slow
def test_native_fusion_matches_the_oracle_on_every_natural_language_description() -> None:
    mismatches = [text for text in _descriptions() if _selection(text, "native") != _selection(text, "hand_written")]
    assert mismatches == []


def test_unknown_fusion_mode_is_rejected() -> None:
    with pytest.raises(ValueError):
        retrieve_legal_nodes("human oversight", STORE, 5, fusion="weighted-guess")
