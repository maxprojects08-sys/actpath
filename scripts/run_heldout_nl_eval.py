"""Run the untouched Qwen-written natural-language set as a separate evaluation."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import fields
from pathlib import Path
from typing import Any

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.intake import suggest_analysis_facts
from actpath.presentation import verdict_for_result
from actpath.question_engine import next_question
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "heldout_nl_cases.json"
REPORT_PATH = ROOT / "submission" / "heldout_eval.md"
VERDICTS = {
    "prohibited": "PROHIBITED",
    "high-risk": "HIGH-RISK",
    "transparency": "TRANSPARENCY",
    "minimal": "MINIMAL",
}


def _expected_targets(case: dict[str, Any], practice_by_article: dict[str, set[str]]) -> tuple[set[str], set[str]]:
    basis = str(case.get("legal_basis", ""))
    points = set(re.findall(r"\b(?:point\s+|also\s+)(\d+[a-z]?(?:\([a-z]\))?)", basis, re.IGNORECASE))
    points.update(re.findall(r"\bAnnex III\s+(\d+[a-z]?(?:\([a-z]\))?)", basis, re.IGNORECASE))
    articles = set(re.findall(r"Art\.\s*(\d+\(1\)\([a-z]+\)|\d+\(1\))", basis, re.IGNORECASE))
    practices = set().union(*(practice_by_article.get(article, set()) for article in articles)) if articles else set()
    if str(case.get("expected_verdict", "")).casefold() != "prohibited":
        practices = set()
    return points, practices


def _make_profile(case: dict[str, Any], facts: dict[str, Any]) -> AuditProfile:
    allowed = {item.name for item in fields(AuditProfile)}
    values = {key: value for key, value in facts.items() if key in allowed}
    for key in ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes"):
        values[key] = tuple(values.get(key, ()))
    return AuditProfile(
        system_name=str(case["id"]),
        system_description=str(case["description"]),
        intended_purpose=str(case["description"]),
        **values,
    )


def evaluate_cases(cases: list[dict[str, Any]], database: Path = DEFAULT_DATABASE) -> list[dict[str, Any]]:
    legal = json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    practice_by_article: dict[str, set[str]] = {}
    practice_ids = {node.get("intake_code") for node in legal["nodes"] if node.get("label") == "ProhibitedPractice"}
    for node in legal["nodes"]:
        if node.get("label") != "ProhibitedPractice" or node.get("intake_code") not in practice_ids:
            continue
        for article in re.findall(r"Art(?:icle)?\.?\s*(\d+\(1\)\([a-z]+\)|\d+\(1\))", str(node.get("article", "")), re.IGNORECASE):
            practice_by_article.setdefault(article, set()).add(str(node["intake_code"]))

    evaluated: list[dict[str, Any]] = []
    for case in cases:
        facts = suggest_analysis_facts(str(case["description"]), database)
        facts["description"] = str(case["description"])
        expected_points, expected_practices = _expected_targets(case, practice_by_article)
        detected_points = set(facts.get("annex_iii_points", []))
        detected_practices = set(facts.get("possible_prohibited_practices", []))
        first_question = next_question(facts, set())
        blocker = None
        if not facts.get("role"):
            blocker = first_question or {"id": "role", "prompt": "Who provides or uses this AI system?"}
        elif first_question and first_question.get("id") in {"area", "role", "human"}:
            blocker = first_question

        actual_verdict = "NEEDS MORE FACTS"
        if blocker is None:
            result = run_audit(_make_profile(case, facts), database)
            actual_verdict = verdict_for_result(result)[0]
        expected_verdict = VERDICTS.get(str(case.get("expected_verdict", "")).casefold(), "UNKNOWN")
        evaluated.append(
            {
                "id": str(case["id"]),
                "confidence": str(case.get("confidence", "unspecified")),
                "expected_verdict": expected_verdict,
                "actual_verdict": actual_verdict,
                "verdict_match": actual_verdict == expected_verdict,
                "question": str(blocker.get("prompt", "")) if blocker else "",
                "expected_points": sorted(expected_points),
                "detected_points": sorted(detected_points),
                "point_match": expected_points == detected_points,
                "expected_practices": sorted(expected_practices),
                "detected_practices": sorted(detected_practices),
                "practice_match": expected_practices == detected_practices,
            }
        )
    return evaluated


def _rate(rows: list[dict[str, Any]], key: str) -> str:
    hits = sum(bool(row[key]) for row in rows)
    return f"{hits}/{len(rows)} ({100 * hits / len(rows):.1f}%)" if rows else "n/a (no cases)"


def render_report(rows: list[dict[str, Any]]) -> str:
    high_medium = [row for row in rows if row["confidence"].casefold() != "low"]
    lines = [
        "# Held-out natural-language evaluation",
        "",
        "This is a separate, untouched set of 30 Qwen-written descriptions. It was not added to the authored training/evaluation corpus, and no extraction rules were tuned against it. The offline intake was run without an API key; unresolved decisive facts are reported as questions instead of guessed.",
        "",
        f"- Cases: {len(rows)} ({len(high_medium)} non-low-confidence)",
        f"- Exact verdict match, all cases (unresolved counts as a miss): {_rate(rows, 'verdict_match')}",
        f"- Exact verdict match, non-low-confidence: {_rate(high_medium, 'verdict_match')}",
        f"- Exact Annex III point-set match, non-low-confidence: {_rate(high_medium, 'point_match')}",
        f"- Exact Article 5 practice-set match, non-low-confidence: {_rate(high_medium, 'practice_match')}",
        "",
        "| Case | Expected | Intake result | Point set: expected -> detected | Article 5 set: expected -> detected |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        points = f"{', '.join(row['expected_points']) or 'none'} -> {', '.join(row['detected_points']) or 'none'}"
        practices = f"{', '.join(row['expected_practices']) or 'none'} -> {', '.join(row['detected_practices']) or 'none'}"
        result = row["actual_verdict"]
        if row["question"]:
            result += f" (asks: {row['question']})"
        lines.append(f"| {row['id']} | {row['expected_verdict']} | {result} | {points} | {practices} |")
    misses = [row for row in rows if not row["verdict_match"] or not row["point_match"] or not row["practice_match"]]
    lines.extend(["", "## Misses and unresolved cases", ""])
    if misses:
        for row in misses:
            details = []
            if not row["verdict_match"]:
                details.append(f"verdict expected {row['expected_verdict']}, got {row['actual_verdict']}")
            if not row["point_match"]:
                details.append(f"Annex III expected {row['expected_points']}, detected {row['detected_points']}")
            if not row["practice_match"]:
                details.append(f"Article 5 expected {row['expected_practices']}, detected {row['detected_practices']}")
            lines.append(f"- **{row['id']}**: " + "; ".join(details) + (f". Intake question: {row['question']}" if row["question"] else "."))
    else:
        lines.append("No misses in this run.")
    lines.extend(["", "Reproduce with `python -m scripts.run_heldout_nl_eval`.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=CASES_PATH)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output", type=Path, default=REPORT_PATH)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    rows = evaluate_cases(cases, args.database)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_report(rows), encoding="utf-8")
    print(render_report(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
