"""Report local point/practice extraction on the separate held-out set."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from actpath.intake import suggest_analysis_facts  # noqa: E402


def main() -> int:
    cases = json.loads((ROOT / "tests" / "heldout_cases.json").read_text(encoding="utf-8"))
    detected = 0
    false_positives: list[dict[str, object]] = []
    misses: list[dict[str, object]] = []
    for case in cases:
        facts = suggest_analysis_facts(case["description"])
        expected_points = set(case["expected_points"])
        expected_practices = set(case["expected_practices"])
        actual_points = set(facts["annex_iii_points"])
        actual_practices = set(facts["possible_prohibited_practices"])
        extras = {
            "case": case["name"],
            "points": sorted(actual_points - expected_points),
            "practices": sorted(actual_practices - expected_practices),
        }
        missing = {
            "case": case["name"],
            "points": sorted(expected_points - actual_points),
            "practices": sorted(expected_practices - actual_practices),
        }
        if extras["points"] or extras["practices"]:
            false_positives.append(extras)
        if missing["points"] or missing["practices"]:
            misses.append(missing)
        else:
            detected += 1
    rate = detected / len(cases) if cases else 0.0
    print(f"Held-out point/practice detection: {detected}/{len(cases)} ({rate:.1%})")
    print(f"Incorrect confident detections: {len(false_positives)}")
    if misses:
        print(f"Misses: {json.dumps(misses, ensure_ascii=False)}")
    if false_positives:
        print(f"False positives: {json.dumps(false_positives, ensure_ascii=False)}")
    return 0 if rate >= 0.8 and not false_positives and not misses else 1


if __name__ == "__main__":
    raise SystemExit(main())
