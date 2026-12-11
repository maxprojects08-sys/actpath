"""Run ActPath once on real entries from public algorithm registers and publish the result as it comes out.

Cases: tests/registry_cases.json (built by scripts/build_registry_cases.py and committed, with its SHA-256,
before this script was first run). Expected answers come from the register (NL) or from a separate blind
agent (UK); see the cases file's meta.

Per case and track this script does what a user of the app would do with the entry text:

1. POST /api/intake in-process (FastAPI TestClient, no server, no API keys, no LLM);
2. reads the response as the wizard does: the uses it is sure of (annex_iii_points with fact_confidence
   >= 0.8), the flagged Article 5 practices, and the "calm" reading (a topic and no legal signal). The intake
   ANSWERS when it flags a practice, is sure of a use, or is calm; otherwise it ASKS (the wizard shows the
   area list instead of a reading);
3. screens the suggested facts as if the user accepted them (as scripts/run_commission_extra.py does) and maps
   the screen's risk categories to PROHIBITED / HIGH_RISK / NOT_HIGH_RISK.

Tracks: ``published`` is the entry text as published (Dutch for NL, English for UK); ``nl_english`` is the
blind machine translation of the Dutch entries. ActPath's intake has English keyword rules only.

A screen that raises is recorded as verdict ERROR (a disagreement) with its message. The first invocation of this
script, before that was handled, aborted on a long UK entry (the screen's full-text search raised "more than 1024
clauses") and wrote no output; see submission/scale_eval/registry.md.

Usage: python -m scripts.run_registry_eval [--json OUT] [--md OUT]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from dataclasses import fields
from pathlib import Path
from typing import Any

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile, AuditResult
from actpath.stats import format_ci, wilson_interval

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "registry_cases.json"
OUT_DIR = ROOT / "submission" / "scale_eval"
AS_OF = "2026-12-11"
SURE = 0.8
LEGAL_FLAGS = ("annex_i_product", "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
               "biometric_categorisation", "public_interest_text", "provides_gpai_model", "uses_gpai_model")
TRACKS = ("published", "nl_english")
VERDICTS = ("PROHIBITED", "HIGH_RISK", "NOT_HIGH_RISK")
BUCKETS = ("ActPath wrong", "label debatable", "entry text lacks the deciding fact")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def track_text(case: dict[str, Any], track: str) -> str | None:
    if track == "published":
        return str(case["text"])
    return case.get("text_en_machine")


def reading(facts: dict[str, Any]) -> dict[str, Any]:
    conf = (facts.get("fact_confidence") or {}).get("annex_iii_points") or {}
    uses = [code for code in facts.get("annex_iii_points") or [] if float(conf.get(code, 1.0)) >= SURE]
    practices = list(facts.get("possible_prohibited_practices") or [])
    calm = bool(facts.get("topics")) and not uses and not practices and not any(facts.get(k) is True for k in LEGAL_FLAGS)
    kind = "prohibited" if practices else "high_risk" if uses else "not_high_risk" if calm else "asks"
    return {"kind": kind, "uses": uses, "practices": practices,
            "topics": [topic["id"] for topic in facts.get("topics") or []]}


def _profile(case_id: str, text: str, facts: dict[str, Any]) -> AuditProfile:
    allowed = {item.name for item in fields(AuditProfile)}
    values = {key: value for key, value in facts.items() if key in allowed and value is not None}
    for key in ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes"):
        values[key] = tuple(values.get(key, ()))
    values.update(system_name=case_id, system_description=text, intended_purpose=text)
    return AuditProfile(**values)


def screen_verdict(result: AuditResult) -> str:
    categories = result.risk_categories
    if any(category.startswith("Potentially prohibited") for category in categories):
        return "PROHIBITED"
    if any(category.startswith("Potential high-risk") for category in categories):
        return "HIGH_RISK"
    return "NOT_HIGH_RISK"


def run(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from fastapi.testclient import TestClient

    from api.index import app

    rows = []
    with TestClient(app) as client:
        for case in cases:
            for track in TRACKS:
                text = track_text(case, track)
                if text is None:
                    continue
                response = client.post("/api/intake", json={"description": text})
                response.raise_for_status()
                body = response.json()
                facts = body["suggested_facts"]
                read = reading(facts)
                error = None
                try:
                    result = run_audit(_profile(case["id"], text, facts), as_of_date=AS_OF)
                    verdict, categories = screen_verdict(result), result.risk_categories
                except Exception as exc:  # noqa: BLE001 - a screen failure is a result, recorded as ERROR
                    verdict, categories, error = "ERROR", [], f"{type(exc).__name__}: {str(exc)[:160]}"
                rows.append({
                    "id": case["id"], "track": track, "register": case["register"], "label_source": case["label_source"],
                    "expected": case["expected"], "verdict": verdict, "agree": verdict == case["expected"],
                    "reading": read["kind"], "asks": read["kind"] == "asks", "sure_uses": read["uses"],
                    "practices": read["practices"], "topics": read["topics"],
                    "screen_points": sorted(facts.get("annex_iii_points") or []),
                    "next_questions": [str(q.get("id")) for q in body.get("next_questions") or [] if isinstance(q, dict)],
                    "risk_categories": categories, "error": error,
                })
    return rows


def rate(rows: list[dict[str, Any]], key: str = "agree") -> dict[str, Any]:
    k, n = sum(bool(row[key]) for row in rows), len(rows)
    out: dict[str, Any] = {"k": k, "n": n}
    if n:
        low, high = wilson_interval(k, n)
        out.update(pct=round(100 * k / n, 1), ci_low=round(100 * low, 1), ci_high=round(100 * high, 1), ci=format_ci(k, n))
    return out


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    groups = {
        "published_all": [r for r in rows if r["track"] == "published"],
        "published_uk": [r for r in rows if r["track"] == "published" and r["register"] == "UK ATRS"],
        "published_nl": [r for r in rows if r["track"] == "published" and r["register"] != "UK ATRS"],
        "nl_english": [r for r in rows if r["track"] == "nl_english"],
        "best_text_all": [r for r in rows if (r["track"] == "published" and r["register"] == "UK ATRS") or r["track"] == "nl_english"],
    }
    for name, items in groups.items():
        answered = [r for r in items if not r["asks"]]
        flagged = [r for r in items if r["verdict"] == "HIGH_RISK"]
        expected_hr = [r for r in items if r["expected"] == "HIGH_RISK"]
        summary[name] = {
            "n": len(items),
            "agreement": rate(items),
            "asks": {"k": sum(r["asks"] for r in items), "n": len(items)},
            "answered": len(answered),
            "precision_when_answered": rate(answered),
            "high_risk_recall": rate(expected_hr, "agree"),
            "high_risk_precision": rate(flagged, "agree"),
            "expected": {v: sum(r["expected"] == v for r in items) for v in VERDICTS},
            "verdicts": {v: sum(r["verdict"] == v for r in items) for v in VERDICTS},
            "readings": {kind: sum(r["reading"] == kind for r in items) for kind in ("prohibited", "high_risk", "not_high_risk", "asks")},
        }
    return summary


def _code_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", type=Path, default=CASES_PATH)
    parser.add_argument("--json", type=Path, default=OUT_DIR / "registry_run.json")
    args = parser.parse_args()
    data = json.loads(args.cases.read_text(encoding="utf-8"))
    rows = run(data["cases"])
    out = {"cases_sha256": sha256(args.cases), "code_commit": _code_commit(), "as_of": AS_OF,
           "summary": summarise(rows), "rows": rows}
    args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, item in out["summary"].items():
        print(f"{name}: n={item['n']} agreement {item['agreement']['k']}/{item['n']} ({item['agreement'].get('ci')}); "
              f"asks {item['asks']['k']}; precision when answered {item['precision_when_answered']['k']}/"
              f"{item['precision_when_answered']['n']} ({item['precision_when_answered'].get('ci')})")


if __name__ == "__main__":
    main()
