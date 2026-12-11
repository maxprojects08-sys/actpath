"""Publish the one registry run: submission/scale_eval/registry.md and registry.json.

Reads the run output written by scripts/run_registry_eval.py (submission/scale_eval/registry_run.json) and the
cases file; it does not run ActPath again. Every number on the page is printed from those two files.

Every case where ActPath's verdict differs from the expected answer is listed with a one-line explanation and
sorted into one of three buckets by fixed rules (written before reading the discrepancies):

1. "label debatable": NL only, the register's own filing and the blind agent's reading disagree, and ActPath's
   verdict is the blind agent's reading;
2. "entry text lacks the deciding fact": otherwise, the blind agent that read the entry (UK: the labeller; NL: the
   second opinion) marked the deciding fact as missing from the text;
3. "ActPath wrong": everything else.

Usage: python -m scripts.report_registry_eval
"""

from __future__ import annotations

import json
from pathlib import Path
from collections import Counter
from typing import Any

from actpath.stats import format_ci

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "registry_cases.json"
OUT_DIR = ROOT / "submission" / "scale_eval"
RUN_PATH = OUT_DIR / "registry_run.json"
BUCKETS = ("ActPath wrong", "label debatable", "entry text lacks the deciding fact")
GROUPS = (
    ("published_all", "All entries, text as published (NL in Dutch, UK in English)"),
    ("best_text_all", "All entries in English (UK as published, NL blind machine translation)"),
    ("published_uk", "UK ATRS, as published (agent-labelled)"),
    ("published_nl", "NL register, Dutch as published (register-labelled)"),
    ("nl_english", "NL register, English translation (register-labelled)"),
)
TRACK_NAMES = {"published": "as published", "nl_english": "NL English translation"}


def _agent(case: dict[str, Any]) -> dict[str, Any] | None:
    return case.get("agent_label") or case.get("agent_second_opinion")


def _short(text: str, limit: int = 170) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def bucket(case: dict[str, Any], row: dict[str, Any]) -> str:
    agent = _agent(case) or {}
    if case["label_source"] == "register" and agent.get("label") and agent["label"] != case["expected"] \
            and row["verdict"] == agent["label"]:
        return BUCKETS[1]
    if agent.get("deciding_fact_missing"):
        return BUCKETS[2]
    return BUCKETS[0]


def explain(case: dict[str, Any], row: dict[str, Any]) -> str:
    agent = _agent(case) or {}
    if row["verdict"] == "ERROR":
        said = f"ActPath's screen raised {str(row.get('error') or '').split(':')[0]} (full-text query too long)"
    elif row["verdict"] == "HIGH_RISK":
        said = f"ActPath screened Annex III {', '.join(row['screen_points']) or '?'}"
    elif row["verdict"] == "PROHIBITED":
        said = f"ActPath flagged Article 5 {', '.join(row['practices']) or ''}".rstrip()
    elif row["reading"] == "asks":
        said = "ActPath found no listed use and would ask" + (
            " (Dutch text; the intake's keyword rules are English)" if row["track"] == "published" and case["lang"] == "nl" else "")
    else:
        said = "ActPath read no listed use"
    if case["label_source"] == "register":
        label = f"register filed it as '{case['register_label']}'"
        if agent.get("label"):
            label += f"; blind agent read {agent['label']}" + (f" {agent['annex_iii_point']}" if agent.get("annex_iii_point") else "")
    else:
        label = f"agent: {agent.get('label')}" + (f" {agent['annex_iii_point']}" if agent.get("annex_iii_point") else "")
    return _short(f"{said}; {label} — {agent.get('justification', '')}", 260)


def discrepancies(cases: dict[str, dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        if row["agree"]:
            continue
        case = cases[row["id"]]
        out.append({"id": row["id"], "track": row["track"], "register": row["register"], "title": case["title"],
                    "source_url": case["source_url"], "expected": row["expected"], "verdict": row["verdict"],
                    "reading": row["reading"], "bucket": bucket(case, row), "explanation": explain(case, row)})
    return out


def analysis(rows: list[dict[str, Any]], cases: list[dict[str, Any]]) -> list[str]:
    """Counts behind the reading of the result; the prose was written after the run, the numbers are computed."""
    false_hr = [r for r in rows if r["verdict"] == "HIGH_RISK" and r["expected"] != "HIGH_RISK"]
    by_point = Counter(point for r in false_hr for point in r["screen_points"])
    missed = [r for r in rows if r["expected"] == "HIGH_RISK" and r["verdict"] != "HIGH_RISK"]
    missed_nl_dutch = sum(r["track"] == "published" and r["register"] != "UK ATRS" for r in missed)
    errors = [r for r in rows if r["verdict"] == "ERROR"]
    filed = [c for c in cases if c.get("register_label") == "Hoog-risico AI-systeem"]
    agent_agrees = sum((c.get("agent_second_opinion") or {}).get("label") == "HIGH_RISK" for c in filed)
    top = ", ".join(f"{point} {count}" for point, count in by_point.most_common(4))
    return [
        "## Reading the result (written after the run)",
        "",
        f"- **Over-flagging.** Across both tracks ActPath screened {len(false_hr)} entries as high-risk that the expected "
        f"answer calls not high-risk. Annex III points involved: {top}. Point 4(b) (decisions on workers: task allocation, "
        "monitoring, evaluation) is often triggered by workplace vocabulary (for example the word \"employee\") in tools "
        "that are internal chatbots, triage or document search; the screen has no way to tell that the tool's output concerns "
        "documents or companies rather than decisions about natural persons.",
        f"- **Under-flagging.** {len(missed)} expected high-risk verdicts were missed ({missed_nl_dutch} of them on the Dutch "
        "text as published, where the English keyword intake mostly finds no use and asks). Translating the Dutch entries raises "
        "high-risk recall on the NL entries, as the results table shows, but most Dutch register entries filed as high-risk "
        "are still not recognised.",
        f"- **Crashes.** {len(errors)} screens raised a Relate full-text error on long descriptions "
        "(\"more than 1024 clauses\"); a real user pasting the same text would get an error. Not fixed here (engine code).",
        f"- **Labels.** The blind agent read only {agent_agrees} of the {len(filed)} Dutch entries filed as \"Hoog-risico "
        "AI-systeem\" as high-risk (see `agent_second_opinion` in the cases file): many filed entries are fixed-rule calculators, office "
        "copilots, translation or redaction tools, or 1:1 face verification, which Annex III point 1(a) excludes. Register "
        "labels are therefore a noisy target for HIGH_RISK.",
        "- **Code under test.** The run used the intake on this branch at the commit above; later intake work on other "
        "branches is not reflected. Re-running needs only `python -m scripts.run_registry_eval` and the report script.",
        "",
    ]


def _pct(item: dict[str, Any]) -> str:
    return f"{item['k']}/{item['n']} ({item['ci']})" if item["n"] else "0/0"


def render(run: dict[str, Any], data: dict[str, Any], found: list[dict[str, Any]]) -> str:
    cases = data["cases"]
    summary = run["summary"]
    n_register = sum(case["label_source"] == "register" for case in cases)
    n_agent = sum(case["label_source"] == "agent" for case in cases)
    lines = [
        "# Real public-sector systems from public algorithm registers: one blind run",
        "",
        f"N = {len(cases)} entries we did not write: {n_register} from the Dutch Algorithm Register "
        f"(algoritmes.overheid.nl) and {n_agent} UK Algorithmic Transparency Recording Standard records (GOV.UK). "
        "The expected answer of every entry was fixed and committed, with the cases file's SHA-256, before ActPath "
        "was run on any of them. This page is printed by `python -m scripts.report_registry_eval` from the one run "
        "(`python -m scripts.run_registry_eval`), published as it came out.",
        "",
        f"- Cases file: `tests/registry_cases.json`, SHA-256 `{run['cases_sha256']}`.",
        f"- Code commit of the run: `{run['code_commit']}`; screening date {run['as_of']}.",
        "- Raw snapshots and their SHA-256: `submission/scale_eval/registry_raw/` (official hosts were refused by the "
        "container's proxy; the snapshots are byte-for-byte copies of the official downloads from public GitHub mirrors, "
        "see `SOURCES.json`). The Amsterdam and Helsinki registers could not be reached and are not included.",
        "",
        "**Invocation history.** The first invocation of the runner (code commit 7473ac6) aborted on a long UK entry: the "
        "screen's full-text search raised a Relate error (\"more than 1024 clauses\") and the script wrote no output, so no "
        "result was seen. The runner was changed only to record a failing screen as verdict ERROR (commit ca12d21) and run "
        "again; this page is that run. ERROR verdicts count as disagreements. "
        f"Screens that raised in this run: {sum(row['verdict'] == 'ERROR' for row in run['rows'])}.",
        "",
        "## Expected answers",
        "",
        f"- **Register-labelled ({n_register}, NL).** The publishing organisation files each entry under a publication "
        "category. Mapping: `Hoog-risico AI-systeem` -> HIGH_RISK; `Impactvolle algoritmes` and `Overige algoritmes` -> "
        "NOT_HIGH_RISK. The non-high-risk categories only say the organisation did not file the entry as a high-risk AI "
        "system; many of them are not AI at all. Sample: all "
        f"{sum(case.get('register_label') == 'Hoog-risico AI-systeem' for case in cases)} high-risk entries plus "
        f"{data['meta']['nl_per_other_category']} drawn at random (seed {data['meta']['seed']}) from each other category.",
        f"- **Agent-labelled ({n_agent}, UK).** ATRS records carry no AI Act classification. A separate Claude process "
        "that never saw ActPath's code or outputs read only the entry text and the AI Act text (Articles 3(1), 5, 6, 50, "
        "Annex III) and fixed the answer with a one-sentence justification "
        "(`submission/scale_eval/registry_labels/`). The same blind agent also read every NL entry; that second "
        "opinion is not the expected answer and is used only to sort discrepancies.",
        "- **Input text.** NL: name, short description and goal; UK: name and Tier 1 description. NL entries were also "
        "translated into English by a separate process that saw only the Dutch text (ActPath's intake rules are English).",
        "",
        "Expected-answer counts: " + ", ".join(f"{key} {value}" for key, value in summary["published_all"]["expected"].items()) + ".",
        "",
        "## How ActPath was run",
        "",
        "Each text goes through `POST /api/intake` in-process (no server, no API keys, no LLM). ActPath **answers** when "
        "the wizard would show a reading: an Article 5 practice flagged, an Annex III use it is sure of (confidence >= 0.8), "
        "or the calm \"we read it as no\". Otherwise it **asks** (the wizard shows the list of areas). The suggested facts "
        "are then screened as if accepted, and the screen's result is mapped to PROHIBITED / HIGH_RISK / NOT_HIGH_RISK. "
        "Agreement compares that verdict with the expected answer; precision when answered counts only cases where "
        "ActPath did not ask.",
        "",
        "## Results",
        "",
        "| Set | N | Verdict agreement | Asks | Precision when answered | High-risk found (recall) | High-risk calls right (precision) | Always-NOT_HIGH_RISK baseline |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, label in GROUPS:
        item = summary[key]
        baseline = item["expected"]["NOT_HIGH_RISK"]
        lines.append(
            f"| {label} | {item['n']} | {_pct(item['agreement'])} | {item['asks']['k']}/{item['n']} | "
            f"{_pct(item['precision_when_answered'])} | {_pct(item['high_risk_recall'])} | "
            f"{_pct(item['high_risk_precision'])} | {baseline}/{item['n']} ({format_ci(baseline, item['n'])}) |")
    lines += [
        "",
        "95% CI: Wilson score interval (`actpath/stats.py`). The always-NOT_HIGH_RISK column is what a screener that never "
        "flags anything would score; most register entries are not high-risk, so agreement alone flatters a screener that "
        "says little. Recall and precision on HIGH_RISK are the more telling numbers.",
        "",
        "Readings (published / English): " + "; ".join(
            f"{name} " + ", ".join(f"{kind} {count}" for kind, count in summary[name]["readings"].items())
            for name in ("published_all", "best_text_all")) + ".",
        "",
    ]
    lines += analysis(run["rows"], cases)
    lines += [
        "## Discrepancies",
        "",
        "Sorted by fixed rules written before the run (see the script's docstring): NL register filing and the blind "
        "agent disagree and ActPath gave the agent's reading -> *label debatable*; otherwise, the blind agent marked the "
        "deciding fact missing from the text -> *entry text lacks the deciding fact*; otherwise -> *ActPath wrong*. "
        "Counts per track:",
        "",
        "| Track | ActPath wrong | Label debatable | Entry text lacks the deciding fact | Total |",
        "|---|---|---|---|---|",
    ]
    for track, name in TRACK_NAMES.items():
        items = [item for item in found if item["track"] == track]
        lines.append(f"| {name} | " + " | ".join(str(sum(item["bucket"] == b for item in items)) for b in BUCKETS) + f" | {len(items)} |")
    for track, name in TRACK_NAMES.items():
        for b in BUCKETS:
            items = [item for item in found if item["track"] == track and item["bucket"] == b]
            lines += ["", f"### {name}: {b} ({len(items)})", ""]
            if not items:
                lines.append("None.")
                continue
            lines += ["| Entry | Expected | ActPath | Why |", "|---|---|---|---|"]
            for item in items:
                title = _short(item["title"], 60).replace("|", "/")
                lines.append(f"| [{title}]({item['source_url']}) | {item['expected']} | {item['verdict']} ({item['reading']}) | "
                             f"{item['explanation'].replace('|', '/')} |")
    lines += [
        "",
        "## Limits",
        "",
        "- Register labels are the publishing organisation's own filing, not a legal determination. Agent labels are one "
        "model's reading of short texts. Neither is ground truth; the buckets above show where they are doubtful.",
        "- The input is the register's short text, not a full system description; a real user would answer the wizard's "
        "questions. The verdicts here are what ActPath gives from the text alone.",
        "- Legal information, not legal advice.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    run = json.loads(RUN_PATH.read_text(encoding="utf-8"))
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in data["cases"]}
    found = discrepancies(cases, run["rows"])
    (OUT_DIR / "registry.md").write_text(render(run, data, found), encoding="utf-8")
    published = {
        "n": len(cases), "cases_sha256": run["cases_sha256"], "code_commit": run["code_commit"], "as_of": run["as_of"],
        "label_sources": {source: sum(case["label_source"] == source for case in cases.values()) for source in ("register", "agent")},
        "summary": run["summary"],
        "discrepancy_buckets": {track: {b: sum(item["bucket"] == b and item["track"] == track for item in found) for b in BUCKETS}
                                for track in TRACK_NAMES},
        "discrepancies": found,
    }
    (OUT_DIR / "registry.json").write_text(json.dumps(published, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for track in TRACK_NAMES:
        print(track, published["discrepancy_buckets"][track])


if __name__ == "__main__":
    main()
