"""Run the graph-backed screen against documented, non-binding Commission examples."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from actpath.api_models import AuditProfilePayload
from actpath.audit import run_audit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "submission" / "commission_examples.md"

# Each profile contains only the concrete facts described by the corresponding
# CommissionGuidance node. These are illustrative translations, not legal rules.
SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "guidance_annex_i_cumulative_conditions",
        "paragraph": "Annex I, paragraph 27",
        "expected": "HIGH-RISK",
        "reading": "Covered product safety component requiring third-party conformity assessment.",
        "profile": {
            "system_name": "Covered product safety component",
            "system_description": "AI safety component of a product covered by Annex I; third-party conformity assessment is required.",
            "intended_purpose": "Perform a safety function in a covered product.",
            "annex_i_product": True,
        },
    },
    {
        "id": "guidance_annex_i_robot_safety_stop",
        "paragraph": "Annex I, paragraph 45",
        "expected": "NO HIGHER-RISK TRIGGER",
        "reading": "The example establishes a safety function/safety-component illustration; the paragraph does not itself establish both Article 6(1) classification conditions.",
        "profile": {
            "system_name": "Robot-cell safety stop",
            "system_description": "Machine vision detects a person in a robot cell and triggers a safe stop or speed reduction to prevent injury.",
            "intended_purpose": "Prevent injury in a robot cell.",
        },
    },
    {
        "id": "guidance_annex_i_connected_toy_recommendation",
        "paragraph": "Annex I, paragraph 47",
        "expected": "NO HIGHER-RISK TRIGGER",
        "reading": "A connected toy recommends music; the function is not safety-related and failure does not create a safety hazard.",
        "profile": {
            "system_name": "Connected toy music recommender",
            "system_description": "A connected toy recommends music; the function is not safety-related and failure does not create a safety hazard.",
            "intended_purpose": "Recommend music in a connected toy.",
            "annex_i_product": True,
            "annex_i_non_safety_only_use": True,
            "annex_i_failure_endangers_safety": False,
        },
    },
    {
        "id": "guidance_annex_iii_cv_format_conversion",
        "paragraph": "Annex III, paragraph 253 (preparatory task example)",
        "expected": "CONDITIONAL ARTICLE 6(3)",
        "reading": "Descriptive CV conversion without evaluative weighting may be preparatory under Article 6(3)(d); the paragraph does not itself confirm the other cumulative exception conditions.",
        "profile": {
            "system_name": "Descriptive CV file conversion",
            "system_description": "Reformats application files and categorises degrees without evaluative weighting; it does not score or filter applicants.",
            "intended_purpose": "Prepare CV files for human review.",
            "annex_iii_points": ["4(a)"],
            "exception_task_codes": ["preparatory"],
            "human_final_decision": True,
        },
    },
    {
        "id": "guidance_annex_iii_job_suitability_scoring",
        "paragraph": "Annex III, paragraph 253 (suitability scoring example)",
        "expected": "HIGH-RISK",
        "reading": "Suitability scores and compatibility assessments condition shortlisting under point 4(a).",
        "profile": {
            "system_name": "Candidate suitability scoring",
            "system_description": "AI suitability scores and candidate-profile compatibility assessments condition job shortlisting.",
            "intended_purpose": "Evaluate and shortlist job applicants.",
            "annex_iii_points": ["4(a)"],
            "profiles_natural_persons": True,
        },
    },
    {
        "id": "guidance_annex_iii_emotion_education",
        "paragraph": "Annex III, paragraph 126 (education emotion example)",
        "expected": "PROHIBITED",
        "reading": "Emotion recognition in education is within Article 5(1)(f) absent the stated medical-or-safety exception.",
        "profile": {
            "system_name": "Education emotion recognition",
            "system_description": "An education system infers students' emotions.",
            "intended_purpose": "Infer students' emotions in an education context.",
            "annex_iii_points": ["1(c)"],
            "emotion_recognition": True,
            "possible_prohibited_practices": ["emotion_workplace_or_school"],
        },
    },
    {
        "id": "guidance_annex_iii_emotion_high_risk",
        "paragraph": "Annex III, paragraph 126 (non-prohibited emotion example)",
        "expected": "HIGH-RISK",
        "reading": "Emotion recognition outside the Article 5(1)(f) prohibition may still fall under point 1(c).",
        "profile": {
            "system_name": "Non-prohibited emotion recognition",
            "system_description": "An AI system detects natural persons' emotions in a context outside work and education.",
            "intended_purpose": "Detect natural persons' emotions outside work and education.",
            "annex_iii_points": ["1(c)"],
            "emotion_recognition": True,
            "profiles_natural_persons": True,
        },
    },
    {
        "id": "guidance_annex_iii_election_neutral_information",
        "paragraph": "Annex III, points 8(b) practical examples",
        "expected": "NO HIGHER-RISK TRIGGER",
        "reading": "Objective, transparent election information that does not seek to influence an election or referendum is outside point 8(b).",
        "profile": {
            "system_name": "Neutral election information",
            "system_description": "An information service presents objective, transparent election information and does not seek to influence an election or referendum outcome.",
            "intended_purpose": "Present neutral election information.",
        },
    },
    {
        "id": "guidance_prohibited_social_scoring",
        "paragraph": "Prohibited practices guidance, section 4",
        "expected": "PROHIBITED",
        "reading": "Social scoring over time leads to the detrimental or unfavourable treatment specified in Article 5(1)(c).",
        "profile": {
            "system_name": "Cross-context social scoring",
            "system_description": "An AI system evaluates and classifies people over time from their behaviour in unrelated contexts, leading to detrimental or unfavourable treatment.",
            "intended_purpose": "Score people across unrelated contexts.",
            "possible_prohibited_practices": ["social_scoring"],
        },
    },
    {
        "id": "guidance_prohibited_crime_prediction",
        "paragraph": "Prohibited practices guidance, section 5",
        "expected": "PROHIBITED",
        "reading": "Individual criminal-offence risk is assessed solely from profiling or personality traits, subject to statutory scope and exceptions.",
        "profile": {
            "system_name": "Individual crime-risk prediction",
            "system_description": "An AI assesses or predicts an individual's risk of committing a crime solely from profiling or personality traits.",
            "intended_purpose": "Assess an individual's risk of criminal offending.",
            "possible_prohibited_practices": ["predictive_crime_risk"],
        },
    },
)


def _result_key(categories: list[str]) -> str:
    joined = " ".join(categories).casefold()
    if "prohibited" in joined:
        return "PROHIBITED"
    if "article 6(3)" in joined:
        return "NOT HIGH-RISK"
    if "high-risk" in joined:
        return "HIGH-RISK"
    return "NO HIGHER-RISK TRIGGER"


def _graph_path(paths: list[dict[str, Any]], categories: list[str]) -> str:
    joined = " ".join(categories).casefold()
    if "prohibited" in joined:
        target = "prohibited_article5_"
    elif "high-risk product" in joined:
        target = "high_risk_annex_i"
    elif "high-risk ai system" in joined:
        target = "high_risk_annex_iii"
    elif "article 6(3)" in joined:
        target = "article_6_3_exception"
    else:
        target = "minimal_risk_baseline"
    relevant = [
        path for path in paths
        if any(target in str(node.get("id", "")) for node in path.get("nodes", []))
        and path.get("relationships")
    ]
    if not relevant:
        return "No graph relationship returned."
    rendered = []
    for path in relevant[:2]:
        rendered.append(" ; ".join(
            f"{edge.get('from')} -[{edge.get('type')}]-> {edge.get('to')}"
            for edge in path["relationships"]
        ))
    return " / ".join(rendered)


def run(output: Path = DEFAULT_OUTPUT) -> str:
    if os.environ.get("VERCEL") == "1" and output.resolve() == DEFAULT_OUTPUT.resolve():
        raise RuntimeError("Refusing to write benchmark output into the repository on Vercel.")
    rows: list[dict[str, str]] = []
    for example in SCENARIOS:
        profile = AuditProfilePayload.model_validate(example["profile"])
        # Run the same graph rules as the API. A default actor is needed internally
        # for duty queries, but only role-independent risk categories and their paths
        # are reported because these guidance examples do not specify an actor.
        result = run_audit(profile.to_audit_profile())
        actual = _result_key(result.risk_categories)
        reproduced = actual == example["expected"]
        rows.append({
            "id": example["id"],
            "paragraph": example["paragraph"],
            "expected": example["expected"],
            "reading": example["reading"],
            "actual": actual,
            "same": "yes" if reproduced else "no",
            "path": _graph_path(result.paths, result.risk_categories),
        })

    count = sum(row["same"] == "yes" for row in rows)
    lines = [
        "# Commission guidance scenario run",
        "",
        "These ten Commission examples are draft or interpretive non-binding guidance. This is a transparent consistency check, not an independent benchmark, legal validation, or a tuning target. The profiles include only facts stated in each cited example summary; ActPath's ordinary graph-backed screening produced the results below.",
        "",
        f"{count} of {len(rows)} Commission examples reproduced.",
        f"Reproduced: {count}/{len(rows)}",
        "",
        "| Guidance node | Paragraph | Expected reading | ActPath result | Same reading? | Graph path returned by Relate |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        safe = {key: value.replace("|", "&#124;").replace("\n", " ") for key, value in row.items()}
        lines.append(
            f"| `{safe['id']}` | {safe['paragraph']} | {safe['expected']}: {safe['reading']} | {safe['actual']} | {safe['same']} | `{safe['path']}` |"
        )
    misses = [row for row in rows if row["same"] != "yes"]
    lines.extend(["", "## Misses", ""])
    if misses:
        for row in misses:
            if row["id"] == "guidance_annex_iii_cv_format_conversion":
                explanation = (
                    "Only the preparatory-task fact is stated. Article 6(3) also requires the other cumulative conditions "
                    "(no significant risk and no material influence), which this example summary does not establish."
                )
            else:
                explanation = "The scenario translation did not produce the guidance reading."
            lines.append(
                f"- `{row['id']}` expected **{row['expected']}** from {row['paragraph']}; ActPath returned **{row['actual']}**. "
                f"{explanation} No rule was changed to force a match."
            )
    else:
        lines.append("All ten scenario translations produced the same broad risk reading as the cited guidance example.")
    lines.extend([
        "",
        "The Commission materials remain non-binding; statutory text and the user's actual deployment facts control. Scenario translations are intentionally narrow and do not establish completeness.",
        "",
    ])
    content = "\n".join(lines)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    return content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    content = run(args.output)
    summary = next(line for line in content.splitlines() if line.startswith("Reproduced:"))
    print(summary)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
