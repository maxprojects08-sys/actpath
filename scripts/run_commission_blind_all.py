"""Run ActPath once on every Commission guideline example in tests/commission_blind_all.json.

The expectations were written and committed (commit d717905) before ActPath was run on any of
these texts. This script runs two tracks per case and publishes the result as it comes out:

* confirmed facts: the case's ``confirmed_facts`` profile through the graph-backed screen used by
  /api/screen (the facts the guideline itself establishes);
* intake: the case's ``scenario_text`` (the quote without its conclusion sentences) through the
  local free-text intake (no LLM), then the same screen.

For the intake track it also records whether the intake would ask a decisive question before
answering (the prudence split). Scoring rules are stated in the case file's ``method``.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from actpath.api_models import AuditProfilePayload
from actpath.audit import run_audit
from actpath.audit_types import AuditResult
from actpath.intake import needs_one_more_fact, suggest_analysis_facts
from actpath.presentation import verdict_for_result
from actpath.question_engine import next_question
from actpath.stats import INTERVAL_NOTE, with_ci
from scripts.run_commission_extra import _intake_profile, _points

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "commission_blind_all.json"
DEFAULT_OUTPUT = ROOT / "submission" / "commission_blind_all.md"
DEFAULT_JSON = ROOT / "submission" / "commission_blind_all.json"
EXPECTATIONS_COMMIT = "d717905"
AS_OF = "2026-12-11"
NOT_HIGH = {"MINIMAL", "TRANSPARENCY", "NOT HIGH-RISK", "GPAI"}
LEVELS = ("HIGH_RISK", "NOT_HIGH_RISK", "PROHIBITED", "NOT_PROHIBITED")
DECISIVE_QUESTIONS = {"area", "human"}


def load_cases(path: Path = CASES_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def level_match(level: str, verdict: str) -> bool:
    if level == "HIGH_RISK":
        return verdict == "HIGH-RISK"
    if level == "NOT_HIGH_RISK":
        return verdict in NOT_HIGH
    if level == "PROHIBITED":
        return verdict == "PROHIBITED"
    if level == "NOT_PROHIBITED":
        return verdict != "PROHIBITED"
    raise ValueError(level)


def point_match(expected: dict[str, Any], result: AuditResult, points_used: list[str]) -> bool | None:
    """Secondary check of the legal basis; None where the expectation names no point."""
    if expected["level"] == "HIGH_RISK":
        point = expected.get("annex_iii_point")
        if point == "Annex I":
            return any("annex i" in category.casefold() and "annex iii" not in category.casefold()
                       for category in result.risk_categories)
        return point in points_used if point else None
    if expected["level"] == "PROHIBITED":
        return bool(set(expected.get("article5_point", [])) & set(_points(result)))
    return None


def _asked(facts: dict[str, Any]) -> tuple[str, bool]:
    """(decisive question id or '', whether the role question would also be asked)."""
    question = next_question(facts, {"role"})
    missing = needs_one_more_fact({**facts, "role_defaulted": False, "role_unclear": False})
    decisive = ""
    if question and question.get("id") in DECISIVE_QUESTIONS:
        decisive = str(question["id"])
    elif missing:
        decisive = str(missing["id"])
    role_missing = needs_one_more_fact(facts)
    role_question = next_question(facts, set())
    role_asked = bool((role_missing and role_missing["id"] == "role") or (role_question and role_question.get("id") == "role"))
    return decisive, role_asked


def score_case(case: dict[str, Any]) -> dict[str, Any]:
    expected = case["expected"]
    confirmed_payload = AuditProfilePayload.model_validate(case["confirmed_facts"])
    confirmed = run_audit(confirmed_payload.to_audit_profile(), as_of_date=AS_OF)
    confirmed_verdict = verdict_for_result(confirmed)[0]

    facts = suggest_analysis_facts(case["scenario_text"])
    intake_profile = _intake_profile(case)
    intake = run_audit(intake_profile, as_of_date=AS_OF)
    intake_verdict = verdict_for_result(intake)[0]
    asked, role_asked = _asked(facts)

    return {
        "id": case["id"],
        "source_file": case["source_file"],
        "page": case["page"],
        "expected": expected["level"],
        "expected_point": expected.get("annex_iii_point") or ", ".join(expected.get("article5_point", [])) or "",
        "conditional": bool(case.get("conditional")),
        "ambiguous": bool(case.get("ambiguous")),
        "confirmed_verdict": confirmed_verdict,
        "confirmed_match": level_match(expected["level"], confirmed_verdict),
        "confirmed_point_match": point_match(expected, confirmed, list(confirmed_payload.annex_iii_points)),
        "confirmed_categories": list(confirmed.risk_categories),
        "intake_verdict": intake_verdict,
        "intake_match": level_match(expected["level"], intake_verdict),
        "intake_point_match": point_match(expected, intake, list(intake_profile.annex_iii_points)),
        "intake_points": sorted(intake_profile.annex_iii_points),
        "intake_practices": sorted(intake_profile.possible_prohibited_practices),
        "intake_annex_i": bool(intake_profile.annex_i_product),
        "intake_prohibitions": _points(intake),
        "asked": asked,
        "role_asked": role_asked,
    }


def run_cases(path: Path = CASES_PATH) -> list[dict[str, Any]]:
    return [score_case(case) for case in load_cases(path)["cases"]]


def _k(rows: list[dict[str, Any]], key: str) -> tuple[int, int]:
    return sum(bool(row[key]) for row in rows), len(rows)


def _ci(pair: tuple[int, int]) -> str:
    return with_ci(*pair) if pair[1] else "0/0"


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    clean = [row for row in rows if not row["conditional"] and not row["ambiguous"]]
    answered = [row for row in rows if not row["asked"]]
    asked = [row for row in rows if row["asked"]]
    by_source: dict[str, Any] = {}
    for source in sorted({row["source_file"] for row in rows}):
        part = [row for row in rows if row["source_file"] == source]
        by_source[source] = {"confirmed": _k(part, "confirmed_match"), "intake": _k(part, "intake_match")}
    by_level: dict[str, Any] = {}
    for level in LEVELS:
        part = [row for row in rows if row["expected"] == level]
        by_level[level] = {"confirmed": _k(part, "confirmed_match"), "intake": _k(part, "intake_match")}
    point_rows_c = [row for row in rows if row["confirmed_point_match"] is not None]
    point_rows_i = [row for row in rows if row["intake_point_match"] is not None]
    return {
        "cases": len(rows),
        "confirmed": _k(rows, "confirmed_match"),
        "intake": _k(rows, "intake_match"),
        "confirmed_clean": _k(clean, "confirmed_match"),
        "intake_clean": _k(clean, "intake_match"),
        "confirmed_point": _k(point_rows_c, "confirmed_point_match"),
        "intake_point": _k(point_rows_i, "intake_point_match"),
        "by_source": by_source,
        "by_level": by_level,
        "prudence": {
            "answered_correct": sum(bool(row["intake_match"]) for row in answered),
            "answered_wrong": sum(not row["intake_match"] for row in answered),
            "asked": len(asked),
            "asked_forced_correct": sum(bool(row["intake_match"]) for row in asked),
            "asked_by_question": dict(Counter(row["asked"] for row in asked)),
            "role_also_asked": sum(bool(row["role_asked"]) for row in rows),
        },
    }


def _miss_reason_confirmed(row: dict[str, Any]) -> str:
    return f"confirmed-facts screen returned {row['confirmed_verdict']} ({'; '.join(row['confirmed_categories'])})"


def _miss_reason_intake(row: dict[str, Any]) -> str:
    detected = []
    detected.append(f"Annex III points {', '.join(row['intake_points']) or 'none'}")
    detected.append(f"Article 5 practices {', '.join(row['intake_practices']) or 'none'}")
    detected.append(f"Annex I product {'yes' if row['intake_annex_i'] else 'no'}")
    asked = f"; the intake would first ask '{row['asked']}'" if row["asked"] else "; answered without asking"
    return f"intake returned {row['intake_verdict']}; detected {', '.join(detected)}{asked}"


def _cell(value: object) -> str:
    return str(value).replace("|", "&#124;").replace("\n", " ")


def render(rows: list[dict[str, Any]], summary: dict[str, Any], data: dict[str, Any]) -> str:
    p = summary["prudence"]
    answered_n = p["answered_correct"] + p["answered_wrong"]
    lines = [
        "# Commission guideline examples, all of them, blind: one pass",
        "",
        "Sources (draft or interpretive, non-binding Commission guidance):",
        "",
    ]
    for source in data["sources"]:
        lines.append(f"- `{source['file']}`: {source['title']}. {source['status']}")
    lines.extend([
        "",
        f"The {summary['cases']} examples and their expected answers in `tests/commission_blind_all.json` were written and committed "
        f"(commit {EXPECTATIONS_COMMIT}) before ActPath was run on any of them. This page is the output of "
        "`python -m scripts.run_commission_blind_all`, one pass, published as it came out; no rule, profile, text or "
        "expectation was changed after the run. It is a consistency check against non-binding guidance, not legal validation.",
        "",
        "Two tracks per example. **Confirmed facts**: the facts the guideline itself establishes, as a structured profile, "
        "through the graph-backed screen used by `/api/screen`. **Intake**: the example's own text with its conclusion "
        "sentences removed, through the local free-text intake (no LLM, no API key), then the same screen. "
        "A level match means the ActPath verdict is the guideline's conclusion as a risk level "
        "(HIGH_RISK needs HIGH-RISK; NOT_HIGH_RISK accepts MINIMAL, TRANSPARENCY, NOT HIGH-RISK; PROHIBITED needs PROHIBITED; "
        "NOT_PROHIBITED accepts anything but PROHIBITED). The full method is in the case file.",
        "",
        "## Totals",
        "",
        f"Confirmed facts, level match: {_ci(summary['confirmed'])}",
        f"Intake, level match: {_ci(summary['intake'])}",
        f"Confirmed facts, level match, excluding conditional or ambiguous examples: {_ci(summary['confirmed_clean'])}",
        f"Intake, level match, excluding conditional or ambiguous examples: {_ci(summary['intake_clean'])}",
        f"Confirmed facts, expected point also matched (high-risk and prohibited examples): {_ci(summary['confirmed_point'])}",
        f"Intake, expected point also matched (high-risk and prohibited examples): {_ci(summary['intake_point'])}",
        "",
        INTERVAL_NOTE,
        "",
        "For out-of-scope Annex III examples the confirmed-facts profile carries no trigger, so that track is close to "
        "tautological there by construction; the intake track is the informative one.",
        "",
        "### By source and by expected level",
        "",
        "| Group | Confirmed facts | Intake |",
        "|---|---|---|",
    ])
    for source, values in summary["by_source"].items():
        lines.append(f"| `{source}` | {_ci(tuple(values['confirmed']))} | {_ci(tuple(values['intake']))} |")
    for level, values in summary["by_level"].items():
        lines.append(f"| expected {level} | {_ci(tuple(values['confirmed']))} | {_ci(tuple(values['intake']))} |")
    lines.extend([
        "",
        "### Prudence split (intake track)",
        "",
        "'Asked' means the intake would ask a decisive question (what the system decides or influences, whether a person "
        "makes the final decision, or another missing fact) before giving a verdict. The provider/deployer role question is "
        "not counted because it does not change the risk level.",
        "",
        f"Answered without asking, correct: {p['answered_correct']}/{answered_n}",
        f"Answered without asking, wrong: {p['answered_wrong']}/{answered_n}",
        f"Asked a decisive question first: {p['asked']}/{summary['cases']}",
        f"Asked, verdict if forced without the answer still correct: {p['asked_forced_correct']}/{p['asked']}",
        f"Would also ask the provider/deployer role: {p['role_also_asked']}/{summary['cases']}",
        "",
        "Questions asked: " + (", ".join(f"{key} {value}" for key, value in sorted(p["asked_by_question"].items())) or "none") + ".",
        "",
        "## Every example",
        "",
        "| id | file p. | expected | confirmed facts | match | intake | match | asked | flags |",
        "|---|---|---|---|---|---|---|---|---|",
    ])
    short = {"data/commission_benchmarks/annex_i.pdf": "annex_i", "data/commission_benchmarks/annex_iii.pdf": "annex_iii",
             "data/commission_benchmarks/prohibited_practices.pdf": "prohibited"}
    for row in rows:
        flags = ", ".join(flag for flag in ("conditional", "ambiguous") if row[flag])
        expected = row["expected"] + (f" {row['expected_point']}" if row["expected_point"] else "")
        lines.append(
            f"| `{row['id']}` | {short.get(row['source_file'], row['source_file'])} {row['page']} | {_cell(expected)} | "
            f"{row['confirmed_verdict']} | {'yes' if row['confirmed_match'] else 'no'} | {row['intake_verdict']} | "
            f"{'yes' if row['intake_match'] else 'no'} | {row['asked'] or '-'} | {flags} |"
        )
    lines.extend(["", "## Confirmed-facts misses", ""])
    misses = [row for row in rows if not row["confirmed_match"]]
    lines.extend([f"- `{row['id']}` (expected {row['expected']} {row['expected_point']}): {_cell(_miss_reason_confirmed(row))}." for row in misses] or ["None."])
    lines.extend(["", "## Intake misses", ""])
    misses = [row for row in rows if not row["intake_match"]]
    lines.extend([f"- `{row['id']}` (expected {row['expected']} {row['expected_point']}): {_cell(_miss_reason_intake(row))}." for row in misses] or ["None."])
    lines.append("")
    return "\n".join(lines)


def run(output: Path = DEFAULT_OUTPUT, json_output: Path = DEFAULT_JSON, cases_path: Path = CASES_PATH) -> str:
    if os.environ.get("VERCEL") == "1" and output.resolve() == DEFAULT_OUTPUT.resolve():
        raise RuntimeError("Refusing to write benchmark output into the repository on Vercel.")
    data = load_cases(cases_path)
    rows = run_cases(cases_path)
    summary = summarise(rows)
    content = render(rows, summary, data)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    payload = {"expectations_commit": EXPECTATIONS_COMMIT, "as_of_date": AS_OF, "summary": summary, "cases": rows}
    json_output.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    args = parser.parse_args()
    content = run(args.output, args.json_output)
    for line in content.splitlines():
        if ": " in line and "/" in line and line.split(":")[0] and not line.startswith(("|", "-", "#")) and len(line) < 160:
            print(line)
    print(f"Wrote {args.output} and {args.json_output}")


if __name__ == "__main__":
    main()
