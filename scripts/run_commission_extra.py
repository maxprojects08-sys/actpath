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
from actpath.stats import format_prudence

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "eval_commission_extra.json"
DEFAULT_OUTPUT = ROOT / "submission" / "commission_extra.md"
# Verbatim copy of the first published pass (commit 3f7d09a), produced by scorer v1.
FIRST_PASS = ROOT / "submission" / "commission_extra_first_pass.md"
SUMMARY_PREFIXES = ("Screen track", "Intake track", "Secondary")
# Written after the first pass, from its output; it explains misses and changes no result.
ANALYSIS = """## Reading the misses (written after the run)

**Screen track.** Every example the Commission calls prohibited came back prohibited under the expected point (17/17).
All five screen misses are examples the Commission calls not prohibited where the structured form has no field for
the fact the Commission relies on, so the profile (translated literally from the wizard labels before any run) ticks the practice:

- No field for the Article 5(1)(f) medical-or-safety exception: `pp263_autism_accessibility_medical`.
- No field for the Article 5(1)(d) exclusion for AI that supports a human assessment based on objective and verifiable facts: `pp214_early_release_support`.
- The live remote-identification option does not ask whether the use is for law enforcement, so private live identification (supermarket, hotel) is screened as Article 5(1)(h): `pp426_supermarket_live_frt_private`, `pp10_8_hotel_vip_rbi`. The supermarket case is also the secondary high-risk miss: the Commission places it in Annex III point 1(a); ActPath stops at the potential prohibition.
- Marked ambiguous before the run: `pp235_fictitious_face_generation` (faces harvested indiscriminately, but to train an image generator, not a recognition database).

These are over-inclusive screening results (urgent legal review recommended) rather than missed prohibitions. They are left as they are: closing them needs new intake questions about law-enforcement purpose and the statutory exceptions, which is a change to legal rules and graph data outside this task.

**Intake track.** The local keyword intake reads the Commission's factual excerpts without the conclusion sentence. It misses most prohibitions phrased in the guidance's own vocabulary (for example `RBI`, `hybrid work teams`, `recruitment process`, `unrelated personal characteristics`, older-people scams), and its composite phrase rules fire on wording that describes an exclusion: `the untargeted scraping of biometric data other than facial images` matches the facial-scraping rule, and `only support the human assessment` satisfies the word `only` in the crime-risk rule. These are limits of keyword matching rather than isolated defects; no intake rule was changed, so the 30/30, 0/17, 808/808 and 45/45 evaluation results are untouched.
"""
AS_OF = "2026-12-11"
PROHIBITED = "PROHIBITED"
NOT_PROHIBITED = "NOT_PROHIBITED"


def load_cases(path: Path = CASES_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _points(result: AuditResult) -> list[str]:
    """Article 5(1) points of the prohibitions the screen returned, e.g. ['5(1)(f)'].

    Only the screen's own prohibition matches count. ``related_sources`` also holds
    text-retrieval hits, which can include ProhibitedPractice nodes that the screen
    did not select; the first published pass counted those by mistake (scorer v1).
    Prohibition matches are the entries carrying the practice's application date.
    """
    if not any(category.startswith("Potentially prohibited practice") for category in result.risk_categories):
        return []
    points = []
    for source in result.related_sources:
        node_id = str(source.get("id", ""))
        if source.get("label") != "ProhibitedPractice" or "date_id" not in source:
            continue
        if node_id.startswith("prohibited_article5_"):
            points.append(f"5(1)({node_id.removeprefix('prohibited_article5_')})")
        else:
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


def _first_pass_summary(text: str) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    """Summary numbers and per-case (screen, intake) match cells of the first published pass."""
    numbers = {}
    for line in text.splitlines():
        if line.startswith(SUMMARY_PREFIXES) and ":" in line:
            label, value = line.rsplit(":", 1)
            numbers[label.strip()] = value.strip()
    matches = {}
    for line in text.splitlines():
        if line.startswith("| `pp"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            matches[cells[0].strip("`")] = (cells[4], cells[6])
    return numbers, matches


def _history(rows: list[dict[str, Any]], current: list[str], first_pass_text: str) -> list[str]:
    numbers, matches = _first_pass_summary(first_pass_text)
    lines = [
        "## First pass and scorer correction",
        "",
        "The one blind pass was published unedited in commit 3f7d09a; a verbatim copy is in "
        "`submission/commission_extra_first_pass.md`. Its scorer (v1) read Article 5 points from every "
        "`ProhibitedPractice` node in the result's `related_sources`. That list also contains free-text retrieval "
        "hits, so a case whose screen selected no prohibition could be counted as prohibited (for example, "
        "the voice-sample case retrieved the Article 5(1)(e) node while the screen returned the minimum-risk baseline). "
        "Scorer v2 counts only the prohibitions the screen itself matched. No case, profile, expectation, legal rule, "
        "graph data or engine code changed between the two runs.",
        "",
        "| Metric | First pass (scorer v1) | Scorer v2 (this page) |",
        "|---|---|---|",
    ]
    for line in current:
        label, value = line.rsplit(":", 1)
        lines.append(f"| {label.strip()} | {numbers.get(label.strip(), 'n/a')} | {value.strip()} |")
    changed = []
    for row in rows:
        before = matches.get(row["id"])
        after = ("yes" if row["screen_match"] else "no", "yes" if row["intake_match"] else "no")
        if before and before != after:
            changed.append(f"- `{row['id']}`: screen match {before[0]} -> {after[0]}, intake match {before[1]} -> {after[1]}.")
    lines.extend(["", "Cases whose match changed between scorer v1 and v2:", ""])
    lines.extend(changed or ["None."])
    lines.append("")
    return lines


def prudence_counts(rows: list[dict[str, Any]], track: str) -> dict[str, int]:
    """Answers given without asking, right or wrong. Neither track can ask: both screen directly."""
    correct = sum(bool(row[f"{track}_match"]) for row in rows)
    return {"correct": correct, "wrong": len(rows) - correct, "asked": 0}


def prudence_lines(rows: list[dict[str, Any]]) -> list[str]:
    screen, intake = prudence_counts(rows, "screen"), prudence_counts(rows, "intake")
    return [
        "ActPath asks instead of guessing, measured on this set: neither track runs the intake's follow-up "
        "questions (the screen track sends a complete profile; the intake track screens whatever the free-text "
        "intake extracted), so no question can be asked here and precision equals the track score.",
        "",
        "- Screen track: " + format_prudence(screen["correct"], screen["wrong"], screen["asked"]) + ".",
        "- Intake track: " + format_prudence(intake["correct"], intake["wrong"], intake["asked"]) + ".",
        "",
    ]


def render(rows: list[dict[str, Any]], data: dict[str, Any], first_pass_text: str | None = None) -> str:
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
        *prudence_lines(rows),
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
    if first_pass_text:
        current = [line for line in lines if line.startswith(SUMMARY_PREFIXES)]
        lines.extend([""] + _history(rows, current, first_pass_text)[:-1])
    lines.extend(["", ANALYSIS.rstrip(), "", "## Screen-track misses", ""])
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
    first_pass = FIRST_PASS.read_text(encoding="utf-8") if FIRST_PASS.is_file() else None
    content = render(run_cases(cases_path), data, first_pass)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    return content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    content = run(args.output)
    for line in content.splitlines():
        if line.startswith(SUMMARY_PREFIXES):
            print(line)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
