"""Score saved plain-text LLM answers to the held-out NL cases without making or inventing model runs.

Usage: python -m scripts.score_heldout_llm_answers --cases tests/heldout_nl_cases.json --answers-dir PATH
"""

from __future__ import annotations

import argparse
import json
import re
from itertools import combinations
from pathlib import Path
from typing import Any

EXPECTED = {
    "prohibited": "PROHIBITED",
    "high-risk": "HIGH-RISK",
    "transparency": "TRANSPARENCY",
    "minimal": "MINIMAL",
}


def _canonical(text: str) -> str:
    value = re.sub(r"[^a-z]+", " ", text.casefold()).strip()
    for label in ("prohibited", "high risk", "transparency", "minimal"):
        if re.search(rf"\b{label}\b", value):
            if label == "high risk" and re.search(r"\bnot high risk\b", value):
                continue
            return label.upper().replace("HIGH RISK", "HIGH-RISK")
    return ""


def score(cases: list[dict[str, Any]], answers_dir: Path) -> dict[str, Any]:
    runs: dict[str, dict[str, str]] = {}
    for path in sorted(answers_dir.glob("**/*.txt")):
        run_name = path.parent.name if path.parent != answers_dir else "default"
        runs.setdefault(run_name, {})[path.stem] = path.read_text(encoding="utf-8")
    outputs = [
        (run_name, case, answers.get(str(case.get("id", case.get("name", "")))))
        for run_name, answers in sorted(runs.items())
        for case in cases
    ]
    available = [(run, case, text) for run, case, text in outputs if text is not None]
    strict_hits = 0
    lenient_hits = 0
    for _, case, text in available:
        expected = EXPECTED.get(str(case.get("expected_verdict", case.get("expected_category", ""))).casefold(), "")
        strict_hits += int(text.strip().casefold() == expected.casefold())
        lenient_hits += int(_canonical(text) == expected)
    by_case: dict[str, list[str]] = {}
    for _, case, text in available:
        case_id = str(case.get("id", case.get("name", "")))
        by_case.setdefault(case_id, []).append(_canonical(text))
    pairs = [pair for values in by_case.values() for pair in combinations(values, 2)]
    consistent = sum(left == right for left, right in pairs)
    return {
        "runs": sorted(runs),
        "available_answers": len(available),
        "expected_answers": len(runs) * len(cases),
        "strict": {"correct": strict_hits, "total": len(available)},
        "lenient": {"correct": lenient_hits, "total": len(available)},
        "consistency": {"matching_pairs": consistent, "pairs": len(pairs)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True, help="JSON cases with expected_verdict or expected_category")
    parser.add_argument("--answers-dir", type=Path, required=True, help="One directory per run, containing <case-id>.txt answers")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    result = score(cases, args.answers_dir)
    print(json.dumps(result, indent=2))
    if not result["available_answers"]:
        print("No answer files found; no LLM baseline scores were computed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
