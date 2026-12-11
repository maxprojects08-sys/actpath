"""Evaluate actpath.intent_match: 10-fold cross-validation over the exemplar bank and the 200-case dev set.

Usage: python -m scripts.eval_intent_match [--json PATH] [--grid] [--failures]

Dev-set rule: a case is correct when the top-1 category is confident (score >= its threshold) and maps to one of
the expected labels; for expected-minimal cases, abstaining or answering "minimal" is also correct.
High-risk/prohibited cases are those with expected annex_iii or art5 labels; "wrong-confident" there means a
confident answer that is not one of the expected labels (abstaining is a miss, not wrong-confident).
"False prohibited" = a confident art5 answer on a case whose expected art5 list does not contain it.
Every number here is printed by this script; nothing is hand-typed.
"""

from __future__ import annotations

import argparse
import itertools
import json
import time
from pathlib import Path
from typing import Any

from actpath import intent_match as im

ROOT = Path(__file__).resolve().parents[1]
DEV_PATH = ROOT / "tests" / "intake_dev_200.json"
FOLDS = 10


def expected_labels(expected: dict[str, Any]) -> set[str]:
    labels = {f"annex_iii:{p}" for p in expected.get("annex_iii") or []}
    labels |= {f"art5:{p}" for p in expected.get("art5") or []}
    if expected.get("art50"):
        labels |= {"art50:chatbot", "art50:synthetic_content", "art50:deepfake", "art50:public_text"}
    if expected.get("gpai"):
        labels.add("gpai")
    if expected.get("annex_i"):
        labels.add("annex_i")
    if expected.get("minimal"):
        labels.add("minimal")
    return labels


def score_dev(cases: list[dict[str, Any]], index: Any, *, failures: bool = False) -> dict[str, Any]:
    correct = hr_total = hr_wrong = hr_correct = minimal_total = minimal_correct = 0
    false_prohibited = non_art5_total = 0
    for case in cases:
        labels = expected_labels(case["expected"])
        tokens, ranked = im._rank(case["text"], index)
        decision = im.decide(ranked[:3], {t[1:] for t in tokens if t.startswith("#")})
        cat = decision["category"]
        is_minimal = case["expected"].get("minimal")
        ok = (cat in labels) if cat else bool(is_minimal)
        correct += ok
        high = bool(case["expected"].get("annex_iii") or case["expected"].get("art5"))
        if high:
            hr_total += 1
            hr_correct += ok
            hr_wrong += bool(cat and cat not in labels)
        if is_minimal:
            minimal_total += 1
            minimal_correct += ok
        if cat and cat.startswith("art5:") and cat not in labels:
            false_prohibited += 1
        if not case["expected"].get("art5"):
            non_art5_total += 1
        if failures and not ok:
            top = decision["candidates"][0] if decision["candidates"] else {}
            print(f"  FAIL {case['id']} exp={sorted(labels)[:2]} got={cat} top={top.get('category')}:{top.get('score')} | {case['text'][:90]}")
    n = len(cases)
    return {
        "cases": n, "correct": correct, "accuracy": round(correct / n, 4),
        "high_risk_or_prohibited_cases": hr_total, "high_risk_correct": hr_correct,
        "high_risk_wrong_confident": hr_wrong, "high_risk_wrong_confident_rate": round(hr_wrong / max(1, hr_total), 4),
        "minimal_cases": minimal_total, "minimal_correct": minimal_correct,
        "false_prohibited": false_prohibited, "non_art5_cases": non_art5_total,
        "false_prohibited_rate": round(false_prohibited / max(1, non_art5_total), 4),
    }


def cross_validate(bank: dict[str, Any]) -> dict[str, Any]:
    """Stratified 10-fold CV: exemplar i of each category goes to fold i % 10; the index is rebuilt per fold."""
    correct = confident = confident_correct = total = false_prohibited = 0
    bins = [(0.3, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01)]
    reliability = {f"{lo:.1f}-{min(hi, 1.0):.1f}": [0, 0] for lo, hi in bins}
    for fold in range(FOLDS):
        train: dict[str, Any] = {"categories": {}}
        held: list[tuple[str, str]] = []
        for cat, entry in bank["categories"].items():
            keep = []
            for i, text in enumerate(entry["exemplars"]):
                (held.append((cat, text)) if i % FOLDS == fold else keep.append(text))
            train["categories"][cat] = {"label": entry.get("label", cat), "exemplars": keep}
        index = im.build_index(train)
        for cat, text in held:
            tokens, ranked = im._rank(text, index)
            decision = im.decide(ranked[:3], {t[1:] for t in tokens if t.startswith("#")})
            got = decision["category"]
            total += 1
            correct += (got == cat) or (got is None and cat == "minimal")
            if got:
                for lo, hi in bins:
                    if lo <= decision["confidence"] < hi:
                        reliability[f"{lo:.1f}-{min(hi, 1.0):.1f}"][0] += 1
                        reliability[f"{lo:.1f}-{min(hi, 1.0):.1f}"][1] += got == cat
                confident += 1
                confident_correct += got == cat
                false_prohibited += got.startswith("art5:") and got != cat
    return {
        "folds": FOLDS, "exemplars": total, "accuracy": round(correct / total, 4),
        "coverage": round(confident / total, 4), "precision_when_confident": round(confident_correct / max(1, confident), 4),
        "false_prohibited": false_prohibited,
        "precision_by_confidence": {b: {"answers": n, "correct": c, "precision": round(c / n, 4) if n else None} for b, (n, c) in reliability.items()},
    }


def latency_ms(cases: list[dict[str, Any]]) -> float:
    im.default_index()
    start = time.perf_counter()
    for case in cases:
        im.match_intent(case["text"])
    return round((time.perf_counter() - start) * 1000 / len(cases), 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="write the results to this JSON file")
    parser.add_argument("--grid", action="store_true", help="grid-search the tunable parameters (cross-validation only)")
    parser.add_argument("--failures", action="store_true", help="print the dev cases the matcher gets wrong")
    args = parser.parse_args()
    bank = im.load_bank()
    cases = json.loads(DEV_PATH.read_text(encoding="utf-8"))["cases"]
    if args.grid:
        grid = itertools.product((False, True), (5, 7, 9), (0.3, 0.6), (1.0, 1.5), (0.08,), (0.35, 0.4), (0.25, 0.3))
        for keep, k, pw, cw, floor, full, thr in grid:
            im.KEEP_WORDS, im.K_NEIGHBOURS, im.PAIR_WEIGHT, im.CONCEPT_WEIGHT = keep, k, pw, cw
            im.SIMILARITY_FLOOR, im.SIMILARITY_FULL, im.ABSTAIN_THRESHOLD = floor, full, thr
            cv = cross_validate(bank)
            print(keep, k, pw, cw, floor, full, thr, cv["accuracy"], cv["precision_when_confident"], cv["false_prohibited"], flush=True)
        return
    cv = cross_validate(bank)
    dev = score_dev(cases, im.default_index(), failures=args.failures)
    result = {
        "parameters": {
            "keep_words": im.KEEP_WORDS, "concept_weight": im.CONCEPT_WEIGHT, "k_neighbours": im.K_NEIGHBOURS, "pair_window": im.PAIR_WINDOW, "pair_weight": im.PAIR_WEIGHT,
            "similarity_floor": im.SIMILARITY_FLOOR, "similarity_full": im.SIMILARITY_FULL,
            "abstain_threshold": im.ABSTAIN_THRESHOLD, "prohibited_threshold": im.PROHIBITED_THRESHOLD,
        },
        "bank": {"categories": len(bank["categories"]), "exemplars": sum(len(c["exemplars"]) for c in bank["categories"].values())},
        "cross_validation": cv,
        "dev_200": dev,
        "mean_latency_ms": latency_ms(cases),
    }
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
