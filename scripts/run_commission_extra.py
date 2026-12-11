"""Score ActPath once against the blind Commission prohibited-practice examples.

The cases in tests/eval_commission_extra.json were written and committed before
ActPath was run on them. This script runs two tracks per case and publishes the
result as it comes out:

* screen: the structured profile through the same graph-backed screen as /api/screen;
* intake: the verbatim factual excerpt through the local free-text intake, then the screen.

Only the Article 5 outcome is scored (prohibited under the expected point, or not
prohibited). Where the quoted text also states that a system is high-risk, that
statement is checked separately and is not part of the headline score.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import fields
from pathlib import Path
from typing import Any

from actpath.api_models import AuditProfilePayload
from actpath.audit import run_audit
from actpath.audit_types import AuditProfile, AuditResult
from actpath.intake import suggest_analysis_facts

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "eval_commission_extra.json"
DEFAULT_OUTPUT = ROOT / "submission" / "commission_extra.md"
AS_OF = "2026-12-11"
PROHIBITED = "PROHIBITED"
NOT_PROHIBITED = "NOT_PROHIBITED"


def load_cases(path: Path = CASES_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _points(result: AuditResult) -> list[str]:
    """Article 5(1) points of the prohibitions the screen returned, e.g. ['5(1)(f)']."""
    points = []
    for source in result.related_sources:
        node_id = str(source.get("id", ""))
        if source.get("label") == "ProhibitedPractice" and node_id.startswith("prohibited_article5_"):
            points.append(f"5(1)({node_id.removeprefix('prohibited_article5_')})")
        elif source.get("label") == "ProhibitedPractice":
            points.append(node_id)
    return sorted(set(points))


def _high_risk(result: AuditResult) -> bool:
    return any("high-risk" in category.casefold() and "prohibited" not in category.casefold()
               for category in result.risk_categories)


def _intake_profile(case: dict[str, Any]) -> AuditProfile:
    facts = suggest_analysis_facts(case["scenario_text"])
    allowed = {item.name for item in fields(AuditProfile)}
    values = {key: value for key, value in facts.items() if key in allowed and value is not None}
    for key in ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes"):
        values[key] = tuple(values.get(key, ()))
    values.update(system_name=case["id"], system_description=case["scenario_text"], intended_purpose=case["scenario_text"])
    return AuditProfile(**values)


def _outcome(points: list[str]) -> str:
    return f"{PROHIBITED} {', '.join(points)}" if points else NOT_PROHIBITED


def _match(expected: dict[str, Any], points: list[str]) -> bool:
    if expected["article5"] == PROHIBITED:
        return expected["point"] in points
    return not points


def score_case(case: dict[str, Any]) -> dict[str, Any]:
    expected = case["expected"]
    screen = run_audit(AuditProfilePayload.model_validate(case["profile"]).to_audit_profile(), as_of_date=AS_OF)
    intake = run_audit(_intake_profile(case), as_of_date=AS_OF)
    screen_points, intake_points = _points(screen), _points(intake)
    row: dict[str, Any] = {
        "id": case["id"],
        "paragraph": case["paragraph"],
        "expected": PROHIBITED + " " + expected["point"] if expected["article5"] == PROHIBITED else NOT_PROHIBITED,
        "screen": _outcome(screen_points),
        "screen_match": _match(expected, screen_points),
        "intake": _outcome(intake_points),
        "intake_match": _match(expected, intake_points),
        "also_states": expected.get("also_states"),
        "screen_high_risk": _high_risk(screen),
        "options": [option["id"] for option in case["profile_options"]],
        "ambiguous": bool(case.get("ambiguous")),
        "conditional": bool(case.get("conditional")),
        "note": case.get("note", ""),
    }
    return row


def run_cases(path: Path = CASES_PATH) -> list[dict[str, Any]]:
    return [score_case(case) for case in load_cases(path)["cases"]]


def _cell(value: object) -> str:
    return str(value).replace("|", "&#124;").replace("\n", " ")


def render(rows: list[dict[str, Any]], data: dict[str, Any]) -> str:
    total = len(rows)
    screen_ok = sum(row["screen_match"] for row in rows)
    intake_ok = sum(row["intake_match"] for row in rows)
    expected_p = [row for row in rows if row["expected"].startswith(PROHIBITED)]
    expected_n = [row for row in rows if not row["expected"].startswith(PROHIBITED)]
    clean = [row for row in rows if not row["ambiguous"]]
    secondary = [row for row in rows if row["also_states"] == "HIGH-RISK"]
    lines = [
        "# Commission prohibited-practice examples: blind one-pass run",
        "",
        f"Source: {data['source']['title']}, {data['source']['reference']}; file `{data['source']['file']}`. {data['source']['status']}",
        "",
        f"{data['not_used']}",
        "",
        "The cases in `tests/eval_commission_extra.json` were committed before ActPath was run on any of them. "
        "This page is the output of `python -m scripts.run_commission_extra`, published as it came out. "
        "It is a consistency check against non-binding guidance, not legal validation.",
        "",
        "Two tracks per case: **screen** sends the structured profile through the graph-backed screen used by `/api/screen`; "
        "**intake** sends the verbatim factual excerpt (`scenario_text`) through the local free-text intake and then the same screen. "
        "Only the Article 5 outcome is scored: an expected prohibition must come back under the expected Article 5(1) point; "
        "an expected non-prohibition must come back with no Article 5 prohibition.",
        "",
        f"Screen track: {screen_ok}/{total}",
        f"Intake track: {intake_ok}/{total}",
        f"Screen track, expected prohibited: {sum(r['screen_match'] for r in expected_p)}/{len(expected_p)}",
        f"Screen track, expected not prohibited: {sum(r['screen_match'] for r in expected_n)}/{len(expected_n)}",
        f"Screen track, excluding cases marked ambiguous: {sum(r['screen_match'] for r in clean)}/{len(clean)}",
        f"Secondary (quote also states high-risk; screen returned high-risk): {sum(r['screen_high_risk'] for r in secondary)}/{len(secondary)}",
        "",
        "| id | paragraph | expected (Commission text) | ActPath screen | match | ActPath intake | intake match | note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        flags = [flag for flag in ("ambiguous", "conditional") if row[flag]]
        note = []
        if flags:
            note.append(f"[{', '.join(flags)}]")
        note.append(f"Profile options: {', '.join(row['options']) or 'none'}.")
        if row["also_states"]:
            note.append(f"Text also states {row['also_states']}; screen high-risk: {'yes' if row['screen_high_risk'] else 'no'}.")
        if row["note"]:
            note.append(row["note"])
        lines.append(
            f"| `{row['id']}` | {_cell(row['paragraph'])} | {_cell(row['expected'])} | {_cell(row['screen'])} | "
            f"{'yes' if row['screen_match'] else 'no'} | {_cell(row['intake'])} | {'yes' if row['intake_match'] else 'no'} | "
            f"{_cell(' '.join(note))} |"
        )
    lines.extend(["", "## Screen-track misses", ""])
    misses = [row for row in rows if not row["screen_match"]]
    if not misses:
        lines.append("None.")
    for row in misses:
        lines.append(f"- `{row['id']}` (para. {row['paragraph']}): expected {row['expected']}, screen returned {row['screen']}; "
                     f"profile options {', '.join(row['options']) or 'none'}.")
    lines.extend(["", "## Intake-track misses", ""])
    intake_misses = [row for row in rows if not row["intake_match"]]
    if not intake_misses:
        lines.append("None.")
    for row in intake_misses:
        lines.append(f"- `{row['id']}` (para. {row['paragraph']}): expected {row['expected']}, intake returned {row['intake']}.")
    lines.append("")
    return "\n".join(lines)


def run(output: Path = DEFAULT_OUTPUT, cases_path: Path = CASES_PATH) -> str:
    if os.environ.get("VERCEL") == "1" and output.resolve() == DEFAULT_OUTPUT.resolve():
        raise RuntimeError("Refusing to write benchmark output into the repository on Vercel.")
    data = load_cases(cases_path)
    content = render(run_cases(cases_path), data)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    return content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    content = run(args.output)
    for line in content.splitlines():
        if line.startswith(("Screen track", "Intake track", "Secondary")):
            print(line)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
