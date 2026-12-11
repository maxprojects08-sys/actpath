"""Fast tests for the deterministic semantic intake matcher (actpath.intent_match, actpath.concepts)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pytest

from actpath import concepts, intent_match

ROOT = Path(__file__).resolve().parents[1]
ART5_PRACTICES = {
    "manipulation_or_deception", "exploitation_of_vulnerability", "social_scoring", "predictive_crime_risk",
    "untargeted_facial_scraping", "emotion_workplace_or_school", "sensitive_biometric_inference",
    "real_time_remote_biometric", "nonconsensual_intimate_material",
}
ANNEX_III_POINTS = {
    "1(a)", "1(b)", "1(c)", "2", "3(a)", "3(b)", "3(c)", "3(d)", "4(a)", "4(b)", "5(a)", "5(b)", "5(c)", "5(d)",
    "6(a)", "6(b)", "6(c)", "6(d)", "6(e)", "7(a)", "7(b)", "7(c)", "7(d)", "8(a)", "8(b)",
}


def test_max_sentence_reads_as_exam_proctoring() -> None:
    result = intent_match.classify("an AI that watches kids don't copy")
    assert result["category"] == "annex_iii:3(d)"
    assert result["confidence"] >= intent_match.ABSTAIN_THRESHOLD
    top = result["candidates"][0]
    assert {"STUDENT", "CHEAT", "MONITOR"} <= set(top["concepts"])


def test_output_shape_and_top_three() -> None:
    out = intent_match.match_intent("chatbot that answers questions from our customers")
    assert 1 <= len(out) <= 3
    for item in out:
        assert set(item) >= {"category", "score", "matched_exemplar", "concepts"}
        assert 0.0 <= item["score"] <= 1.0
    assert [i["score"] for i in out] == sorted((i["score"] for i in out), reverse=True)


def test_deterministic() -> None:
    text = "keep an eye on employees and tell hr who to sack"
    assert intent_match.match_intent(text) == intent_match.match_intent(text)


@pytest.mark.parametrize(("text", "expected"), [
    ("proctering softwear that flags studnets cheating in exams", "annex_iii:3(d)"),
    ("software that sifts through resumes and bins the weak ones", "annex_iii:4(a)"),
    ("decides if people can get a loan", "annex_iii:5(b)"),
    ("app that makes nude pictures of anyone from a photo", "art5:nonconsensual_intimate_material"),
    ("we pretrain an llm and sell api access to developers", "gpai"),
])
def test_indirect_phrasing(text: str, expected: str) -> None:
    assert intent_match.classify(text)["category"] == expected


@pytest.mark.parametrize("text", [
    "mortgage calculator for home buyers",
    "timetable planner for students",
    "spam filter for my inbox",
    "helps me write a crime novel",
])
def test_lookalikes_are_not_flagged_high_risk(text: str) -> None:
    category = intent_match.classify(text)["category"]
    assert category in (None, "minimal")


def test_gibberish_abstains() -> None:
    assert intent_match.classify("zxqv blorp")["abstained"] is True


def test_latency_under_50ms() -> None:
    intent_match.default_index()
    start = time.perf_counter()
    for _ in range(20):
        intent_match.match_intent("our ministry uses an algorithm to cut welfare payments for some families")
    assert (time.perf_counter() - start) / 20 < 0.05


def test_concept_normaliser_morphology_typos_and_negation() -> None:
    assert concepts.concepts_in("kids pupils students") == ["MINOR", "STUDENT"]
    assert "CHEAT" in concepts.concepts_in("copying, cheated, plagiarising")
    assert "MONITOR" in concepts.concepts_in("keeping an eye on")
    assert "STUDENT" in concepts.concepts_in("studnets")  # typo repaired
    assert concepts.normalise("kids don't copy") == concepts.normalise("kids copy")
    assert concepts.mapping_count() >= 500


def test_exemplar_bank_covers_every_category() -> None:
    bank = intent_match.load_bank()
    cats = set(bank["categories"])
    assert {f"annex_iii:{p}" for p in ANNEX_III_POINTS} <= cats
    assert {f"art5:{p}" for p in ART5_PRACTICES} <= cats
    assert {"art50:chatbot", "art50:synthetic_content", "art50:deepfake", "art50:public_text", "gpai", "annex_i", "minimal"} <= cats
    for cat, entry in bank["categories"].items():
        assert len(entry["exemplars"]) >= 20, cat
        assert len(set(entry["exemplars"])) == len(entry["exemplars"]), cat


def test_art5_ids_match_extraction() -> None:
    from actpath.extraction import PROHIBITION_KEYWORDS
    assert ART5_PRACTICES <= set(PROHIBITION_KEYWORDS)


def test_exemplars_are_not_copied_from_the_dev_set() -> None:
    """Exemplars were written independently: no exemplar may be a near-duplicate of a dev sentence."""
    stop = {"a", "an", "the", "to", "of", "in", "on", "and", "that", "it", "our", "for", "is", "if", "ai", "who", "we", "from", "with"}

    def tok(s: str) -> set[str]:
        return set(re.findall(r"[a-z]+", s.lower())) - stop

    dev = [tok(c["text"]) for c in json.loads((ROOT / "tests" / "intake_dev_200.json").read_text())["cases"]]
    bank = intent_match.load_bank()
    for entry in bank["categories"].values():
        for text in entry["exemplars"]:
            t = tok(text)
            for d in dev:
                assert len(t & d) / max(1, len(t | d)) < 0.55, text


def test_facts_hint_uses_extraction_field_names() -> None:
    assert intent_match.facts_hint("annex_iii:3(d)") == {"annex_iii_points": ["3(d)"]}
    assert intent_match.facts_hint("art5:social_scoring") == {"possible_prohibited_practices": ["social_scoring"]}
    assert intent_match.facts_hint("minimal") == {}
    assert intent_match.facts_hint(None) == {}
