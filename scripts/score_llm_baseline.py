"""Score plain LLM answers (no tools) on the 30 eval cases, the same way ActPath is scored.

Usage: python scripts/score_llm_baseline.py submission/llm_baseline/respostes_*.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests" / "eval_traps.json").read_text(encoding="utf-8"))


def load_answers(path: Path) -> dict[str, dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        raise ValueError(f"no JSON array in {path}")
    return {item["id"]: item for item in json.loads(match.group(0))}


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def score(answers: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out = {"verdict": 0, "articles_strict": 0, "articles_lenient": 0, "date_dated": 0, "dated": 0,
           "all_strict": 0, "all_lenient": 0, "traps": 0, "traps_fallen": 0}
    for index, case in enumerate(CASES, start=1):
        answer = answers.get(f"case_{index:02d}", {})
        articles = [_norm(item) for item in answer.get("articles", [])]
        verdict_ok = answer.get("verdict") == case["expected_verdict"]
        forbidden = any(any(f == a or a.startswith(f + "(") for a in articles)
                        for f in case.get("forbidden_articles", []))

        def has(required: str, lenient: bool) -> bool:
            base = re.match(r"Article \d+", required)
            return any(required in a or (lenient and base is not None and a == base.group(0)) for a in articles)

        strict_ok = all(has(r, False) for r in case.get("required_articles", [])) and not forbidden
        lenient_ok = all(has(r, True) for r in case.get("required_articles", [])) and not forbidden
        expected_date = case.get("expected_date")
        date_strict = answer.get("key_date") == expected_date
        if expected_date:
            out["dated"] += 1
            out["date_dated"] += int(date_strict)
        date_lenient = date_strict if expected_date else True
        all_strict = verdict_ok and strict_ok and date_strict
        out["verdict"] += int(verdict_ok)
        out["articles_strict"] += int(strict_ok)
        out["articles_lenient"] += int(lenient_ok)
        out["all_strict"] += int(all_strict)
        out["all_lenient"] += int(verdict_ok and lenient_ok and date_lenient)
        if case.get("trap"):
            out["traps"] += 1
            out["traps_fallen"] += int(not all_strict)
    return out


def consistency(first: dict[str, dict[str, Any]], second: dict[str, dict[str, Any]]) -> dict[str, int]:
    keys = sorted(first)
    same = lambda k, f: f(first[k]) == f(second.get(k, {}))  # noqa: E731
    return {
        "same_verdict": sum(same(k, lambda a: a.get("verdict")) for k in keys),
        "same_date": sum(same(k, lambda a: a.get("key_date")) for k in keys),
        "same_articles": sum(same(k, lambda a: sorted(a.get("articles", []))) for k in keys),
    }


def main(paths: list[str]) -> None:
    loaded = {Path(p).name: load_answers(Path(p)) for p in paths}
    for name, answers in loaded.items():
        print(name, json.dumps(score(answers)))
    names = sorted(loaded)
    for a in names:
        for b in names:
            if a < b and a.rsplit("_", 1)[0] == b.rsplit("_", 1)[0]:
                print("consistency", a, b, json.dumps(consistency(loaded[a], loaded[b])))


if __name__ == "__main__":
    main(sys.argv[1:])
