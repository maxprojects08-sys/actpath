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
from actpath.intake import needs_one_more_fact, suggest_analysis_facts
from actpath.presentation import verdict_for_result
from actpath.question_engine import apply_answer, next_question
from actpath.stats import format_prudence
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "heldout_nl_cases.json"
REPORT_PATH = ROOT / "submission" / "heldout_eval.md"
ANSWERS_PATH = ROOT / "tests" / "heldout_nl_answers.json"
JSON_REPORT_PATH = ROOT / "submission" / "heldout_eval.json"
MAX_QUESTIONS = 4
# needs_one_more_fact() ids -> the wizard question that resolves them (same ids as next_question()).
_MISSING_FACT_QUESTION = {"role": "role", "human_final_decision": "human", "annex_iii_area": "area"}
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


def _blocker(facts: dict[str, Any], answered: set[str]) -> dict[str, Any] | None:
    """The question the intake asks before it will give a verdict (None when it can answer)."""
    first_question = next_question(facts, answered)
    if not facts.get("role"):
        return first_question or {"id": "role", "prompt": "Who provides or uses this AI system?"}
    if first_question and first_question.get("id") in {"area", "role", "human"}:
        return first_question
    return None


def _question_by_id(question_id: str) -> dict[str, Any] | None:
    """Return the wizard's own definition of a question (options and fact mappings)."""
    probes: dict[str, dict[str, Any]] = {
        "area": {},
        "role": {"annex_iii_points": ["4(a)"]},
        "human": {"annex_iii_points": ["4(a)"], "role": "provider", "fact_confidence": {"role": 1.0},
                  "exception_task_codes": ["narrow_procedural"]},
    }
    probe = probes.get(question_id)
    question = next_question(probe, set()) if probe is not None else None
    return question if question and question.get("id") == question_id else None


def _pending_question(facts: dict[str, Any], answered: set[str]) -> dict[str, Any] | None:
    """Intake blockers first (as above), then the decisive fact /api/intake would still ask for."""
    blocker = _blocker(facts, answered)
    if blocker is not None:
        return blocker
    missing = needs_one_more_fact(facts)
    question_id = _MISSING_FACT_QUESTION.get(str(missing["id"])) if missing else None
    if question_id and question_id not in answered:
        return _question_by_id(question_id)
    return None


def load_answers(path: Path = ANSWERS_PATH) -> dict[str, dict[str, dict[str, Any]]]:
    """Per-case answers taken only from each case's own description (see submission/heldout_eval.md)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(case_id): dict(answers) for case_id, answers in data["cases"].items()}


def evaluate_with_answers(
    cases: list[dict[str, Any]],
    answers: dict[str, dict[str, dict[str, Any]]],
    database: Path = DEFAULT_DATABASE,
) -> list[dict[str, Any]]:
    """Run each case through the intake and answer its questions from that case's own text.

    A question the description does not answer stays unanswered and the case is reported as
    unresolved. Expected verdicts are read only after the run, to score it.
    """
    rows: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case["id"])
        case_answers = answers.get(case_id, {})
        facts = suggest_analysis_facts(str(case["description"]), database)
        facts["description"] = str(case["description"])
        answered: set[str] = set()
        asked: list[dict[str, Any]] = []
        unresolved = ""
        question = _pending_question(facts, answered)
        while question is not None and len(asked) < MAX_QUESTIONS:
            question_id = str(question["id"])
            answer = case_answers.get(question_id)
            asked.append({
                "id": question_id,
                "prompt": str(question.get("prompt", "")),
                "answer": list(answer["answer"]) if answer else [],
                "evidence": str(answer.get("evidence", "")) if answer else "",
            })
            if not answer or "options" not in question:
                unresolved = f"The description does not state the answer to: {question.get('prompt', question_id)}"
                break
            facts = apply_answer(facts, question, list(answer["answer"]))
            answered.add(question_id)
            question = _pending_question(facts, answered)
        if question is not None and not unresolved:
            unresolved = f"Still unresolved after {MAX_QUESTIONS} questions."
        actual_verdict = "NEEDS MORE FACTS"
        if not unresolved:
            result = run_audit(_make_profile(case, facts), database)
            actual_verdict = verdict_for_result(result)[0]
        expected_verdict = VERDICTS.get(str(case.get("expected_verdict", "")).casefold(), "UNKNOWN")
        reason = ""
        if actual_verdict != expected_verdict:
            reason = unresolved or (
                f"Intake facts after answers led to {actual_verdict}; detected Annex III "
                f"{sorted(facts.get('annex_iii_points', [])) or 'none'}, Article 5 "
                f"{sorted(facts.get('possible_prohibited_practices', [])) or 'none'}, role {facts.get('role') or 'none'}."
            )
        rows.append({
            "id": case_id,
            "expected_verdict": expected_verdict,
            "actual_verdict": actual_verdict,
            "verdict_match": actual_verdict == expected_verdict,
            "questions": asked,
            "question_count": len(asked),
            "reason": reason,
        })
    return rows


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
        blocker = _blocker(facts, set())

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


def prudence_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    """ActPath asks instead of guessing: answers given without a pending question, right or wrong, and questions."""
    asked = sum(1 for row in rows if row["actual_verdict"] == "NEEDS MORE FACTS")
    correct = sum(1 for row in rows if row["verdict_match"] and row["actual_verdict"] != "NEEDS MORE FACTS")
    return {"correct": correct, "wrong": len(rows) - asked - correct, "asked": asked}


def prudence_lines(summary: dict[str, Any]) -> list[str]:
    """The prudence metric, computed from the summary JSON's prudence counts."""
    before, after = summary["prudence_before_questions"], summary["prudence_after_answers"]
    return [
        "## ActPath asks instead of guessing",
        "",
        "Of the verdicts given without a pending question, how many are right (precision), how often the intake"
        " asks a question instead, and how many are wrong. A question is not counted as a wrong answer: the"
        " tool says which fact it still needs instead of guessing a verdict.",
        "",
        "- Before any question is answered: " + format_prudence(before["correct"], before["wrong"], before["asked"])
        + ".",
        "- After its questions are answered from each case's own text: "
        + format_prudence(after["correct"], after["wrong"], after["asked"], answered_label=f"of {summary['cases']}",
                          asked_label="still asks") + ".",
        "",
    ]


def answered_summary(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, Any]:
    """Machine-readable summary of both measurements (served by GET /api/heldout)."""
    return {
        "cases": len(after),
        "verdict_match_before_questions": sum(bool(row["verdict_match"]) for row in before),
        "verdict_match_after_questions": sum(bool(row["verdict_match"]) for row in after),
        "questions_asked": sum(int(row["question_count"]) for row in after),
        "cases_with_questions": sum(1 for row in after if row["question_count"]),
        "unresolved_after_questions": sum(1 for row in after if row["actual_verdict"] == "NEEDS MORE FACTS"),
        "prudence_before_questions": prudence_counts(before),
        "prudence_after_answers": prudence_counts(after),
        "misses": [
            {"id": row["id"], "expected": row["expected_verdict"], "actual": row["actual_verdict"],
             "reason": row["reason"]}
            for row in after if not row["verdict_match"]
        ],
        "cases_detail": after,
    }


def render_answered_section(summary: dict[str, Any]) -> str:
    total = summary["cases"]
    lines = [
        "## Measured as the app is used: questions answered from each case's own text",
        "",
        "The run above stops at the first question. The app does not: `/api/intake` and the wizard ask"
        " up to a few multiple-choice questions and then screen. This second, separately labelled"
        " measurement runs each case through the same intake (`suggest_analysis_facts`, the wizard's"
        " `next_question`, then `needs_one_more_fact`) and, when a question is asked, answers it with"
        " the fact stated in that case's own description. The answers are fixed in"
        " `tests/heldout_nl_answers.json`.",
        "",
        "Rule for the answers: each one is what the author of the description would truthfully pick,"
        " using only facts stated in that description, and each quotes its evidence verbatim (a test"
        " checks that every quote occurs in the case text). Expected verdicts and legal-basis notes"
        " were never used to choose an answer. When the description does not state a fact, such as"
        " who built the system, the question stays unanswered and the case counts as unresolved."
        " No extraction rule was changed for this set.",
        "",
        "Examples:",
        "",
        "- nl_09 asks *What does it decide or influence?*; answer `education`, quoting \"ranks master's"
        " applications and decides who gets one of the 200 places\".",
        "- nl_11 asks *Who built or provides the AI?*; answer `deployer`, quoting \"We're testing a vendor model\".",
        "- nl_17 asks *Who built or provides the AI?*; \"We put a support chatbot on our webshop\" does not"
        " say who built it, so the question stays unanswered and the case is unresolved.",
        "",
        f"- Exact verdict match before questions (same as above): {summary['verdict_match_before_questions']}/{total}",
        f"- Exact verdict match after answering questions from the case text: {summary['verdict_match_after_questions']}/{total}",
        f"- Questions asked: {summary['questions_asked']} across {summary['cases_with_questions']} cases",
        f"- Still unresolved after answers: {summary['unresolved_after_questions']}/{total}",
        "",
        "| Case | Expected | Result after answers | Questions and answers (evidence from the case text) |",
        "|---|---|---|---|",
    ]
    for row in summary["cases_detail"]:
        asked = "; ".join(
            f"{item['id']} = {', '.join(item['answer']) or 'not stated'}"
            + (f" (\"{item['evidence']}\")" if item["evidence"] else "")
            for item in row["questions"]
        ) or "none"
        lines.append(f"| {row['id']} | {row['expected_verdict']} | {row['actual_verdict']} | {asked.replace('|', '/')} |")
    lines.extend(["", "### Misses after answers", ""])
    for miss in summary["misses"]:
        lines.append(f"- **{miss['id']}**: expected {miss['expected']}, got {miss['actual']}. {miss['reason']}")
    if not summary["misses"]:
        lines.append("No misses in this run.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=CASES_PATH)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output", type=Path, default=REPORT_PATH)
    parser.add_argument("--answers", type=Path, default=ANSWERS_PATH)
    parser.add_argument("--json-output", type=Path, default=JSON_REPORT_PATH)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    rows = evaluate_cases(cases, args.database)
    answered = evaluate_with_answers(cases, load_answers(args.answers), args.database)
    summary = answered_summary(rows, answered)
    report = render_report(rows) + "\n" + render_answered_section(summary) + "\n" + "\n".join(prudence_lines(summary))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    args.json_output.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
