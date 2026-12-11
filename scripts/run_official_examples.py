"""One benchmark over every official Commission example ActPath has expectations for ("official_examples").

Three case sets, each with expectations written and committed before ActPath was run on it:

* ``commission_examples``: the 10 guidance-node scenarios in scripts/run_commission_examples.py
  (commit 695427c, 2026-12-10, written by the project owner);
* ``commission_extra``: the 41 prohibited-practice examples in tests/eval_commission_extra.json
  (commit 5784c35, 2026-12-11, written by a Claude agent session);
* ``commission_blind_all``: the 388 Annex I / Annex III / prohibited-practice examples in
  tests/commission_blind_all.json (commit d717905, 2026-12-11, written by a Claude agent session).

The two older sets are scored here with the same rules and tracks as the new one
(scripts/run_commission_blind_all.py). The new set is not rerun: its single published pass
(submission/commission_blind_all.json) is read as it is, so it is scored once and never tuned on.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.stats import INTERVAL_NOTE, with_ci
from scripts.run_commission_blind_all import DEFAULT_JSON as BLIND_JSON
from scripts.run_commission_blind_all import load_cases as load_blind_cases
from scripts.run_commission_blind_all import score_case, summarise
from scripts.run_commission_examples import SCENARIOS
from scripts.run_commission_extra import load_cases as load_extra_cases

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "submission" / "scale_eval"
DEFAULT_OUTPUT = OUT_DIR / "official_examples.md"
DEFAULT_JSON = OUT_DIR / "official_examples.json"
PROVENANCE = {
    "commission_examples": {"file": "scripts/run_commission_examples.py", "commit": "695427c", "date": "2026-12-10",
                            "written_by": "project owner (maxprojects08-sys)"},
    "commission_extra": {"file": "tests/eval_commission_extra.json", "commit": "5784c35", "date": "2026-12-11",
                         "written_by": "Claude agent session"},
    "commission_blind_all": {"file": "tests/commission_blind_all.json", "commit": "d717905", "date": "2026-12-11",
                             "written_by": "Claude agent session"},
}
OLD_LEVEL = {"HIGH-RISK": "HIGH_RISK", "NO HIGHER-RISK TRIGGER": "NOT_HIGH_RISK",
             "CONDITIONAL ARTICLE 6(3)": "NOT_HIGH_RISK", "PROHIBITED": "PROHIBITED"}
OLD_SOURCE = {"guidance_annex_i": "data/commission_benchmarks/annex_i.pdf",
              "guidance_annex_iii": "data/commission_benchmarks/annex_iii.pdf",
              "guidance_prohibited": "data/commission_benchmarks/prohibited_practices.pdf"}
# The same example appears in two sets; both expectations are kept and scored, and listed here.
KNOWN_OVERLAPS = [
    ("guidance_annex_i_robot_safety_stop", "a1_p9_robot_cell_safe_stop",
     "different expectations: NOT_HIGH_RISK (para. 45 does not establish third-party conformity assessment) vs HIGH_RISK, conditional (safety component)"),
    ("guidance_annex_i_connected_toy_recommendation", "a1_p10_toy_music_recommender", "same expectation"),
]
OLD_POINT = {"guidance_annex_iii_emotion_education": "5(1)(f)", "guidance_prohibited_social_scoring": "5(1)(c)",
             "guidance_prohibited_crime_prediction": "5(1)(d)"}
PARA = re.compile(r"(?m)^\((\d{1,3})\)\s")


def _old_cases() -> list[dict[str, Any]]:
    cases = []
    for scenario in SCENARIOS:
        prefix = next(key for key in OLD_SOURCE if scenario["id"].startswith(key))
        profile = dict(scenario["profile"])
        expected: dict[str, Any] = {"level": OLD_LEVEL[scenario["expected"]]}
        if expected["level"] == "PROHIBITED":
            expected["article5_point"] = [OLD_POINT[scenario["id"]]]
        cases.append({
            "id": scenario["id"], "set": "commission_examples", "source_file": OLD_SOURCE[prefix],
            "page": None, "paragraph": scenario["paragraph"], "expected": expected,
            # These scenarios have no verbatim excerpt; the intake reads their authored one-line summary.
            "scenario_text": profile["system_description"], "confirmed_facts": profile,
            "conditional": scenario["expected"] == "CONDITIONAL ARTICLE 6(3)", "ambiguous": False,
            "intake_text_note": "authored summary, not a verbatim excerpt",
        })
    data = load_extra_cases()
    for case in data["cases"]:
        expected = {"level": "PROHIBITED", "article5_point": [case["expected"]["point"]]} \
            if case["expected"]["article5"] == "PROHIBITED" else {"level": "NOT_PROHIBITED"}
        cases.append({
            "id": case["id"], "set": "commission_extra", "source_file": data["source"]["file"], "page": None,
            "paragraph": case["paragraph"], "expected": expected, "scenario_text": case["scenario_text"],
            "confirmed_facts": case["profile"], "conditional": bool(case.get("conditional")),
            "ambiguous": bool(case.get("ambiguous")),
        })
    return cases


@lru_cache(maxsize=None)
def _pdf(path: str) -> str:
    return subprocess.run(["pdftotext", str(ROOT / path), "-"], capture_output=True, text=True, check=True).stdout


def paragraph_anchor(source_file: str, quote: str, stated: str | None) -> str:
    """The guideline paragraph of an example: as stated, else the numbered paragraph it sits in or follows."""
    if stated:
        return f"para. {stated}"
    if shutil.which("pdftotext") is None:
        return "n/a"
    text = _pdf(source_file)
    words = quote.split(" [...] ")[0].split()[:12]
    match = re.search(r"\s+".join(re.escape(word) for word in words), text)
    if not match:
        return "n/a"
    numbers = [m.group(1) for m in PARA.finditer(text, 0, match.start())]
    return f"para. {numbers[-1]} or the list after it" if numbers else "n/a"


def build(output: Path = DEFAULT_OUTPUT, json_output: Path = DEFAULT_JSON) -> str:
    old = _old_cases()
    old_rows = []
    for case in old:
        row = score_case(case)
        row.update(set=case["set"], paragraph=f"{case['paragraph']}")
        old_rows.append(row)
    published = json.loads(BLIND_JSON.read_text(encoding="utf-8"))
    blind_cases = {case["id"]: case for case in load_blind_cases()["cases"]}
    new_rows = []
    for row in published["cases"]:
        case = blind_cases[row["id"]]
        new_rows.append({**row, "set": "commission_blind_all",
                         "paragraph": paragraph_anchor(case["source_file"], case["quote"], case.get("paragraph"))})
    rows = old_rows + new_rows
    summary = summarise(rows)
    by_set = {name: summarise([row for row in rows if row["set"] == name]) for name in PROVENANCE}
    lines = [
        "# Official examples: one benchmark over every Commission example with a written-in-advance expectation",
        "",
        "Every case is an example from the Commission's (draft or interpretive, non-binding) guidance whose expected answer was "
        "written and committed before ActPath was run on it. Output of `python -m scripts.run_official_examples`.",
        "",
        "| Set | Cases | Expectations written | Commit | By |",
        "|---|---|---|---|---|",
    ]
    for name, prov in PROVENANCE.items():
        lines.append(f"| `{prov['file']}` | {by_set[name]['cases']} | {prov['date']} | {prov['commit']} | {prov['written_by']} |")
    lines.extend([
        "",
        "The 388 new examples are read from their single published pass (`submission/commission_blind_all.json`); they are not "
        "rerun or tuned here. The 51 older examples are scored again with the same two tracks and rules (confirmed facts and "
        "intake, level match as defined in `tests/commission_blind_all.json`), so their numbers can differ from the older "
        "reports, which used other rules (Article 5 point match for the 41; a broad reading for the 10). For the 10 older "
        "scenarios the intake reads their authored one-line summary, not a verbatim excerpt.",
        "",
        "The Commission guidelines on the AI system definition (C(2025) 924) are not in the repository, and their host "
        "(digital-strategy.ec.europa.eu) is refused by this environment's network proxy, so no definition examples are included.",
        "",
        "## Totals",
        "",
        f"Cases: {summary['cases']}",
        f"Confirmed facts, level match: {with_ci(*summary['confirmed'])}",
        f"Intake, level match: {with_ci(*summary['intake'])}",
        f"Confirmed facts, level match, excluding conditional or ambiguous examples: {with_ci(*summary['confirmed_clean'])}",
        f"Intake, level match, excluding conditional or ambiguous examples: {with_ci(*summary['intake_clean'])}",
        "",
        INTERVAL_NOTE,
        "",
        "| Set | Confirmed facts | Intake |",
        "|---|---|---|",
    ])
    for name, part in by_set.items():
        lines.append(f"| `{name}` | {with_ci(*part['confirmed'])} | {with_ci(*part['intake'])} |")
    p = summary["prudence"]
    answered = p["answered_correct"] + p["answered_wrong"]
    lines.extend([
        "",
        "### Prudence split (intake track)",
        "",
        f"Answered without asking, correct: {p['answered_correct']}/{answered}",
        f"Answered without asking, wrong: {p['answered_wrong']}/{answered}",
        f"Asked a decisive question first: {p['asked']}/{summary['cases']}",
        f"Asked, verdict if forced without the answer still correct: {p['asked_forced_correct']}/{p['asked']}",
        "",
        "## Known overlaps between sets",
        "",
    ])
    lines.extend(f"- `{a}` and `{b}`: {note}." for a, b, note in KNOWN_OVERLAPS)
    lines.extend(["", "## Misses of the 51 older examples under the unified rules", ""])
    for row in old_rows:
        if not row["confirmed_match"] or not row["intake_match"]:
            lines.append(f"- `{row['id']}` (expected {row['expected']}): confirmed facts {row['confirmed_verdict']}, "
                         f"intake {row['intake_verdict']}" + (f", asks '{row['asked']}'" if row["asked"] else "") + ".")
    lines.extend(["", "Misses of the 388 new examples, each with its reason, are listed in `submission/commission_blind_all.md`.", ""])
    content = "\n".join(lines)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    payload = {"provenance": PROVENANCE, "summary": summary, "by_set": by_set,
               "known_overlaps": [list(item) for item in KNOWN_OVERLAPS], "cases": rows}
    json_output.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    args = parser.parse_args()
    content = build(args.output, args.json_output)
    print("\n".join(line for line in content.splitlines() if re.match(r"^(Cases|Confirmed|Intake|Answered|Asked)", line)))
    print(f"Wrote {args.output} and {args.json_output}")


if __name__ == "__main__":
    main()
