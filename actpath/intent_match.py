"""Deterministic semantic matcher for plain-English intake descriptions (no LLM, no API key).

The input text is concept-normalised (``actpath.concepts``), turned into TF-IDF features (concept and
word unigrams plus order-insensitive word pairs within a short window), and compared by cosine
similarity with a bank of hand-written exemplars (``actpath/intake_exemplars.json``). The k nearest
exemplars vote per category; the vote share times a similarity ramp gives a calibrated confidence.
Below the abstain threshold (higher for Article 5 practices) the matcher abstains.

The output is a suggestion for the intake wizard, never a legal conclusion.

Category ids: ``annex_iii:<point>`` (e.g. ``annex_iii:3(d)``), ``art5:<practice id>``,
``art50:chatbot|synthetic_content|deepfake|public_text``, ``gpai``, ``annex_i`` and ``minimal``.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.concepts import Vocabulary, lexicon_vocabulary, normalise, raw_tokens, stem, STOP_WORDS

EXEMPLARS_PATH = Path(__file__).resolve().parent / "intake_exemplars.json"

# Chosen with `python -m scripts.eval_intent_match --grid` (stratified 10-fold cross-validation over
# the exemplar bank), then checked on tests/intake_dev_200.json. Confidence is monotone with
# precision in cross-validation; the script prints the table. Raise ABSTAIN_THRESHOLD to trade
# coverage for precision.
K_NEIGHBOURS = 5
PAIR_WINDOW = 3
PAIR_WEIGHT = 0.3
CONCEPT_WEIGHT = 1.5
KEEP_WORDS = True  # also keep the surface stems of words mapped to concepts
SIMILARITY_FLOOR = 0.08  # below this best similarity the confidence ramps down linearly to 0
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


# When an Article 5 practice tops the list but is below PROHIBITED_THRESHOLD, the matcher falls back
# to the neighbouring high-risk or transparency reading of the same description (never the reverse).
PROHIBITED_FALLBACK: dict[str, str] = {
    "art5:real_time_remote_biometric": "annex_iii:1(a)",
    "art5:untargeted_facial_scraping": "annex_iii:1(a)",
    "art5:sensitive_biometric_inference": "annex_iii:1(b)",
    "art5:emotion_workplace_or_school": "annex_iii:1(c)",
    "art5:predictive_crime_risk": "annex_iii:6(d)",
    "art5:nonconsensual_intimate_material": "art50:deepfake",
}


# Legal elements an Article 5 reading needs before it may be reported: each inner tuple is an OR-group,
# all groups must be present among the description's concepts. Without them the description cannot
# describe that practice, however close the wording, so the fallback above (or abstention) applies.
PROHIBITED_ELEMENTS: dict[str, tuple[tuple[str, ...], ...]] = {
    "art5:nonconsensual_intimate_material": (("NUDE",),),
    "art5:child_sexual_abuse_material_generation": (("NUDE",), ("MINOR",)),
    "art5:real_time_remote_biometric": (("FACE", "BIOMETRIC", "IDENTIFY"), ("LIVE",), ("POLICE",)),
    "art5:sensitive_biometric_inference": (("SENSITIVE",), ("FACE", "BIOMETRIC", "CAMERA")),
    "art5:emotion_workplace_or_school": (("EMOTION",), ("WORKER", "EMPLOYER", "STUDENT", "SCHOOL", "INTERVIEW")),
    "art5:untargeted_facial_scraping": (("FACE", "BIOMETRIC"), ("SCRAPE",)),
    "art5:predictive_crime_risk": (("CRIME", "FRAUD"), ("PERSONALITY", "PROFILE", "PREDICT")),
    "art5:manipulation_or_deception": (("MANIPULATE", "HARM"),),
    "art5:exploitation_of_vulnerability": (("MINOR", "VULNERABLE", "STUDENT"), ("EXPLOIT", "HARM", "MANIPULATE")),
    "art5:social_scoring": (("SCORE_PEOPLE", "BEHAVIOUR", "PENALISE"),),
}


# Core element the fallback reading itself needs.
FALLBACK_ELEMENTS: dict[str, tuple[str, ...]] = {
    "annex_iii:1(a)": ("FACE", "BIOMETRIC", "IDENTIFY", "WATCHLIST"),
    "annex_iii:1(b)": ("FACE", "BIOMETRIC"),
    "annex_iii:1(c)": ("EMOTION",),
    "annex_iii:6(d)": ("CRIME", "FRAUD"),
    "art50:deepfake": ("FAKE", "GENERATE", "NUDE"),
}


def has_prohibited_elements(category: str, concepts: set[str]) -> bool:
    groups = PROHIBITED_ELEMENTS.get(category, ())
    return all(concepts & set(group) for group in groups)


def decide(candidates: list[dict[str, Any]], concepts: set[str] | None = None) -> dict[str, Any]:
    """Apply the abstain thresholds (and the Article 5 fallback) to ranked candidates."""
    def answer(category: str | None, confidence: float, *, fallback: bool = False) -> dict[str, Any]:
        return {"category": category, "confidence": confidence, "abstained": category is None,
                "fallback_from_prohibited": fallback, "candidates": candidates}

    if not candidates:
        return answer(None, 0.0)
    top = candidates[0]
    gated = concepts is not None and top["category"].startswith("art5:") and not has_prohibited_elements(top["category"], concepts)
    if top["score"] >= threshold_for(top["category"]) and not gated:
        return answer(top["category"], top["score"])
    sibling = PROHIBITED_FALLBACK.get(top["category"])
    sibling_ok = sibling is not None and (concepts is None or bool(concepts & set(FALLBACK_ELEMENTS.get(sibling, ()))))
    if sibling and sibling_ok and top["score"] >= ABSTAIN_THRESHOLD:
        return answer(sibling, top["score"], fallback=True)
    if gated and len(candidates) > 1 and not candidates[1]["category"].startswith("art5:"):
        second = candidates[1]
        if second["score"] >= threshold_for(second["category"]):
            return answer(second["category"], second["score"])
    return answer(None, top["score"])


def classify(text: str) -> dict[str, Any]:
    """``{"category": str | None, "confidence", "abstained", "fallback_from_prohibited", "candidates": top 3}``.

    ``category`` is None when the matcher abstains; ``"minimal"`` means it recognised an everyday use.
    """
    return classify_with(text, default_index())


# Clause-level reading of long descriptions: the text is split into sentences and clauses, each is
# classified on its own, and a confident non-minimal clause may override the whole-text reading.
# Clauses that say what the system decides or does to people weigh more than background context.
LONG_TEXT_WORDS = 18  # shorter texts are read whole only
MIN_CLAUSE_WORDS = 3
CLAUSE_WEIGHT = 0.85  # weight of a background clause
DECISION_CLAUSE_WEIGHT = 1.0  # weight of a clause with a decision or action on people
CLAUSE_OVER_MINIMAL = 0.65  # a clause beats a whole-text "minimal" when weighted confidence * this >= it
DECISION_CONCEPTS = frozenset({
    "DECISION_ABOUT_PERSON", "DENIAL", "ACCESS_TO_SERVICE", "SCREEN", "ADMIT", "GRADE", "STREAM", "FIRE", "PROMOTE",
    "ALLOCATE", "MONITOR", "IDENTIFY", "INFER", "PREDICT", "SCORE_PEOPLE", "PENALISE", "REVOKE", "EXPLOIT",
    "MANIPULATE", "GENERATE", "CONTROL",
})
_CLAUSE_SPLIT = re.compile(
    r"[.!?;:\n]+(?:\s|$)|\s+-+\s+|,\s*(?=(?:and|but|so|because|which|then|while|whereas|plus|also)\b)"
    r"|\s(?=(?:but|because|so that|and then|plus|whereas)\s)"
)


def clauses(text: str) -> list[str]:
    """Sentences and clauses of a description (only those with at least MIN_CLAUSE_WORDS words)."""
    parts = [p.strip(" ,") for p in _CLAUSE_SPLIT.split(text)]
    return [p for p in parts if len(p.split()) >= MIN_CLAUSE_WORDS]


def classify_with(text: str, index: _Index) -> dict[str, Any]:
    """:func:`classify` against an explicit index (used by cross-validation)."""
    tokens, ranked = _rank(text, index)
    concepts = {t[1:] for t in tokens if t.startswith("#")}
    out = decide(ranked[:3], concepts)
    merged = {r["category"]: dict(r) for r in ranked}
    parts = clauses(text) if len(text.split()) >= LONG_TEXT_WORDS else []
    out["clause"] = None
    if len(parts) >= 2:
        for part in parts:
            ctoks, cranked = _rank(part, index)
            cconcepts = {t[1:] for t in ctoks if t.startswith("#")}
            weight = DECISION_CLAUSE_WEIGHT if cconcepts & DECISION_CONCEPTS else CLAUSE_WEIGHT
            for r in cranked:
                if r["category"] == "minimal":
                    continue
                score = round(r["score"] * weight, 4)
                if r["category"] not in merged or merged[r["category"]]["score"] < score:
                    merged[r["category"]] = {**r, "score": score}
            dec = decide(cranked[:3], cconcepts)
            cat = dec["category"]
            if not cat or cat == "minimal":
                continue
            conf = round(dec["confidence"] * weight, 4)
            if conf < threshold_for(cat) and not dec["fallback_from_prohibited"]:
                continue
            current = out["category"]
            if current is None or (current == "minimal" and conf * CLAUSE_OVER_MINIMAL >= out["confidence"]) or (
                current != "minimal" and conf > out["confidence"]
            ):
                out.update({"category": cat, "confidence": conf, "abstained": False,
                            "fallback_from_prohibited": dec["fallback_from_prohibited"], "clause": part})
        ranked = sorted(merged.values(), key=lambda r: (-r["score"], r["category"]))
        out["candidates"] = ranked[:3]
    out["ranked"] = ranked
    return out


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
