"""Deterministic semantic matcher for plain-English intake descriptions (no LLM, no API key).

The input text is concept-normalised (``actpath.concepts``), turned into TF-IDF features (concept and
word unigrams plus order-insensitive word pairs within a short window), and compared by cosine
similarity with a bank of hand-written exemplars (``data/intake_exemplars.json``). The k nearest
exemplars vote per category; the vote share times a similarity ramp gives a calibrated confidence.
Below the abstain threshold (higher for Article 5 practices) the matcher abstains.

The output is a suggestion for the intake wizard, never a legal conclusion.

Category ids: ``annex_iii:<point>`` (e.g. ``annex_iii:3(d)``), ``art5:<practice id>``,
``art50:chatbot|synthetic_content|deepfake|public_text``, ``gpai``, ``annex_i`` and ``minimal``.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.concepts import Vocabulary, lexicon_vocabulary, normalise, raw_tokens, stem, STOP_WORDS

ROOT = Path(__file__).resolve().parents[1]
EXEMPLARS_PATH = ROOT / "data" / "intake_exemplars.json"

# Tuned by scripts/eval_intent_match.py (10-fold cross-validation over the exemplar bank, then
# checked on tests/intake_dev_200.json). See that script for the printed numbers.
K_NEIGHBOURS = 7
PAIR_WINDOW = 3
PAIR_WEIGHT = 0.6
CONCEPT_WEIGHT = 1.0
KEEP_WORDS = False  # also keep the surface stems of words mapped to concepts
SIMILARITY_FLOOR = 0.12  # below this best similarity the confidence ramps down linearly to 0
SIMILARITY_FULL = 0.40  # at or above this best similarity the ramp is 1
ABSTAIN_THRESHOLD = 0.30  # minimum confidence to report any category
PROHIBITED_THRESHOLD = 0.45  # minimum confidence to report an Article 5 practice


@dataclass(frozen=True)
class _Index:
    categories: tuple[str, ...]
    labels: dict[str, str]
    texts: tuple[str, ...]
    owners: tuple[int, ...]  # exemplar -> category position
    vectors: tuple[dict[str, float], ...]
    postings: dict[str, tuple[tuple[int, float], ...]]
    idf: dict[str, float]
    default_idf: float
    vocabulary: Vocabulary


def _features(tokens: list[str]) -> dict[str, float]:
    counts: dict[str, float] = {}
    for tok in tokens:
        counts[tok] = counts.get(tok, 0.0) + (CONCEPT_WEIGHT if tok.startswith("#") else 1.0)
    for i, left in enumerate(tokens):
        for right in tokens[i + 1:i + PAIR_WINDOW]:
            if left == right:
                continue
            a, b = sorted((left, right))
            key = f"{a}|{b}"
            counts[key] = counts.get(key, 0.0) + PAIR_WEIGHT
    return counts


def _weigh(counts: dict[str, float], idf: dict[str, float], default_idf: float) -> dict[str, float]:
    vec = {f: (1.0 + math.log(c) if c >= 1 else c) * idf.get(f, default_idf) for f, c in counts.items()}
    norm = math.sqrt(sum(v * v for v in vec.values()))
    return {f: v / norm for f, v in vec.items()} if norm else {}


def build_index(bank: dict[str, Any]) -> _Index:
    """Build the TF-IDF index from an exemplar bank ``{"categories": {id: {label, exemplars}}}``."""
    categories = tuple(sorted(bank["categories"]))
    labels = {c: bank["categories"][c].get("label", c) for c in categories}
    texts: list[str] = []
    owners: list[int] = []
    for pos, cat in enumerate(categories):
        for text in bank["categories"][cat]["exemplars"]:
            texts.append(text)
            owners.append(pos)
    words = set(lexicon_vocabulary().words)
    for text in texts:
        words.update(stem(w) for w in raw_tokens(text) if w not in STOP_WORDS)
    vocabulary = Vocabulary(words)
    feature_counts = [_features(normalise(t, vocabulary, keep_words=KEEP_WORDS)) for t in texts]
    df: dict[str, int] = {}
    for counts in feature_counts:
        for f in counts:
            df[f] = df.get(f, 0) + 1
    n = len(texts)
    idf = {f: math.log((n + 1) / (d + 1)) + 1.0 for f, d in df.items()}
    default_idf = math.log(n + 1) + 1.0
    vectors = tuple(_weigh(c, idf, default_idf) for c in feature_counts)
    postings: dict[str, list[tuple[int, float]]] = {}
    for i, vec in enumerate(vectors):
        for f, w in vec.items():
            postings.setdefault(f, []).append((i, w))
    return _Index(categories, labels, tuple(texts), tuple(owners), vectors,
                  {f: tuple(p) for f, p in postings.items()}, idf, default_idf, vocabulary)


@lru_cache(maxsize=1)
def load_bank(path: str = str(EXEMPLARS_PATH)) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        bank: dict[str, Any] = json.load(handle)
    return bank


@lru_cache(maxsize=1)
def default_index() -> _Index:
    return build_index(load_bank())


def _ramp(similarity: float) -> float:
    if similarity <= SIMILARITY_FLOOR:
        return 0.0
    if similarity >= SIMILARITY_FULL:
        return 1.0
    return (similarity - SIMILARITY_FLOOR) / (SIMILARITY_FULL - SIMILARITY_FLOOR)


def _rank(text: str, index: _Index, exclude: frozenset[int] = frozenset()) -> tuple[list[str], list[dict[str, Any]]]:
    tokens = normalise(text, index.vocabulary, keep_words=KEEP_WORDS)
    query = _weigh(_features(tokens), index.idf, index.default_idf)
    scores: dict[int, float] = {}
    for f, qw in query.items():
        for doc, dw in index.postings.get(f, ()):
            scores[doc] = scores.get(doc, 0.0) + qw * dw
    ranked = sorted(((s, d) for d, s in scores.items() if d not in exclude and s > 0), key=lambda x: (-x[0], x[1]))
    neighbours = ranked[:K_NEIGHBOURS]
    votes: dict[int, float] = {}
    best: dict[int, tuple[float, int]] = {}
    for sim, doc in neighbours:
        cat = index.owners[doc]
        votes[cat] = votes.get(cat, 0.0) + sim
        if cat not in best:
            best[cat] = (sim, doc)
    total = sum(votes.values())
    query_concepts = {t for t in tokens if t.startswith("#")}
    results: list[dict[str, Any]] = []
    for cat, vote in sorted(votes.items(), key=lambda x: (-x[1], index.categories[x[0]])):
        sim, doc = best[cat]
        shared = sorted(c[1:] for c in query_concepts & set(index.vectors[doc]))
        results.append({
            "category": index.categories[cat],
            "label": index.labels[index.categories[cat]],
            "score": round((vote / total) * _ramp(sim), 4),
            "similarity": round(sim, 4),
            "matched_exemplar": index.texts[doc],
            "concepts": shared,
        })
    results.sort(key=lambda r: (-r["score"], r["category"]))
    return tokens, results


def match_intent(text: str, *, top: int = 3) -> list[dict[str, Any]]:
    """Top candidate categories for a plain-English description.

    Each item: ``{"category", "label", "score", "similarity", "matched_exemplar", "concepts"}``.
    ``score`` is the calibrated confidence in [0, 1]; compare it with :data:`ABSTAIN_THRESHOLD`
    (and :data:`PROHIBITED_THRESHOLD` for ``art5:*``), or use :func:`classify`. Deterministic.
    """
    return _rank(text, default_index())[1][:top]


def threshold_for(category: str) -> float:
    return PROHIBITED_THRESHOLD if category.startswith("art5:") else ABSTAIN_THRESHOLD


def decide(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply the abstain thresholds to ranked candidates."""
    for cand in candidates[:1]:
        if cand["score"] >= threshold_for(cand["category"]):
            return {"category": cand["category"], "confidence": cand["score"], "abstained": False, "candidates": candidates}
    return {"category": None, "confidence": candidates[0]["score"] if candidates else 0.0, "abstained": True, "candidates": candidates}


def classify(text: str) -> dict[str, Any]:
    """``{"category": str | None, "confidence": float, "abstained": bool, "candidates": top 3}``.

    ``category`` is None when the matcher abstains; ``"minimal"`` means it recognised an everyday use.
    """
    return decide(match_intent(text))


def facts_hint(category: str | None) -> dict[str, Any]:
    """Translate a category id into the intake fact it suggests (names as in actpath.extraction)."""
    if not category or category == "minimal":
        return {}
    if category.startswith("annex_iii:"):
        return {"annex_iii_points": [category.split(":", 1)[1]]}
    if category.startswith("art5:"):
        return {"possible_prohibited_practices": [category.split(":", 1)[1]]}
    if category == "art50:chatbot":
        return {"direct_human_interaction": True}
    if category == "art50:synthetic_content":
        return {"generates_synthetic_content": True}
    if category == "art50:deepfake":
        return {"generates_synthetic_content": True}
    if category == "art50:public_text":
        return {"generates_synthetic_content": True, "public_interest_text": True}
    if category == "gpai":
        return {"provides_gpai_model": True}
    if category == "annex_i":
        return {"annex_i_product": True}
    return {}
