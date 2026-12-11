"""Score how well /api/intake understands free-text descriptions.

Runs POST /api/intake in-process (FastAPI TestClient, no server, no API keys) on every case of a case file and
decides, per case, whether the wizard can show the RIGHT confirmation without falling back to the area list.

Case schema::

    {id, lang, text, expected: {annex_iii: [...], art5: [...], art50: bool, gpai: bool, annex_i: bool, minimal: bool},
     ambiguous?: bool, lookalike?: bool}

What the wizard reads from the response (web/components/Wizard.tsx):

* confident uses U = suggested_facts.annex_iii_points whose fact_confidence is >= 0.8 (the wizard's SURE); the first
  three are offered in the confirmation "We read this as X. Is that right?";
* flagged practices B = suggested_facts.possible_prohibited_practices ("May be a banned practice");
* facts F = annex_i_product, provides_gpai_model, and the Article 50 facts direct_human_interaction,
  generates_synthetic_content, public_interest_text, emotion_recognition, biometric_categorisation;
* calm = at least one topic and no legal signal (no U, no B, none of the wizard's LEGAL_FLAGS true): the wizard then
  shows "We read it as no" instead of the area list.

Category (first that applies): art5 if expected.art5 is not empty; annex_iii if expected.annex_iii is not empty;
annex_i; gpai; art50; minimal. A case is UNDERSTOOD when:

* art5: at least one expected practice is in B;
* annex_iii: at least one expected point is among the first three of U;
* annex_i: annex_i_product is true;
* gpai: provides_gpai_model is true;
* art50: one of the Article 50 facts is true;
* minimal: calm is true;

and, in every category, no practice outside expected.art5 is flagged (a wrong PROHIBITED reading is never understood).

WRONG CONFIDENT DETECTIONS are counted separately, per case:

* false_prohibited: a practice in B that is not in expected.art5;
* false_high_risk: U is not empty although expected.annex_iii is empty, in a case that is neither art5 nor annex_i
  (an Article 5 practice or an Annex I product can legitimately come with an Annex III use as well);
* wrong_point: expected.annex_iii is not empty, U is not empty, and U shares no point with it.

Usage: python -m scripts.score_intake_understanding [--cases PATH] [--json OUT] [--quiet]
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "tests" / "intake_dev_200.json"
SURE = 0.8
ART50_FACTS = ("direct_human_interaction", "generates_synthetic_content", "public_interest_text", "emotion_recognition", "biometric_categorisation")
LEGAL_FLAGS = ("annex_i_product", "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
               "biometric_categorisation", "public_interest_text", "provides_gpai_model", "uses_gpai_model")
CATEGORIES = ("art5", "annex_iii", "annex_i", "gpai", "art50", "minimal")


def category(expected: dict[str, Any]) -> str:
    if expected.get("art5"):
        return "art5"
    if expected.get("annex_iii"):
        return "annex_iii"
    for key in ("annex_i", "gpai", "art50"):
        if expected.get(key):
            return key
    return "minimal"


def confident_uses(facts: dict[str, Any]) -> list[str]:
    conf = (facts.get("fact_confidence") or {}).get("annex_iii_points") or {}
    return [code for code in facts.get("annex_iii_points") or [] if float(conf.get(code, 1.0)) >= SURE]


def judge(case: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    """The verdict for one case from the intake's suggested facts."""
    expected = case["expected"]
    cat = category(expected)
    uses = confident_uses(facts)
    practices = list(facts.get("possible_prohibited_practices") or [])
    calm = bool(facts.get("topics")) and not uses and not practices and not any(facts.get(key) is True for key in LEGAL_FLAGS)
    if cat == "art5":
        hit = bool(set(expected["art5"]) & set(practices))
    elif cat == "annex_iii":
        hit = bool(set(expected["annex_iii"]) & set(uses[:3]))
    elif cat == "annex_i":
        hit = facts.get("annex_i_product") is True
    elif cat == "gpai":
        hit = facts.get("provides_gpai_model") is True
    elif cat == "art50":
        hit = any(facts.get(key) is True for key in ART50_FACTS)
    else:
        hit = calm
    false_prohibited = [code for code in practices if code not in expected.get("art5", [])]
    wrong = {
        "false_prohibited": false_prohibited,
        "false_high_risk": uses if cat != "art5" and not expected.get("annex_i") and not expected.get("annex_iii") and uses else [],
        "wrong_point": uses if expected.get("annex_iii") and uses and not set(uses) & set(expected["annex_iii"]) else [],
    }
    return {"id": case["id"], "lang": case.get("lang", "en"), "category": cat, "lookalike": bool(case.get("lookalike")),
            "understood": hit and not false_prohibited, "uses": uses, "practices": practices,
            "topics": [topic["id"] for topic in facts.get("topics") or []], "wrong": {k: v for k, v in wrong.items() if v},
            "text": case["text"], "expected": expected}


def run(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from fastapi.testclient import TestClient

    from api.index import app

    results = []
    with TestClient(app) as client:
        for case in cases:
            response = client.post("/api/intake", json={"description": case["text"]})
            response.raise_for_status()
            results.append(judge(case, response.json()["suggested_facts"]))
    return results


def summarise(results: list[dict[str, Any]]) -> dict[str, Any]:
    def rate(items: list[dict[str, Any]]) -> dict[str, Any]:
        good = sum(item["understood"] for item in items)
        return {"understood": good, "total": len(items), "pct": round(100.0 * good / len(items), 1) if items else 0.0}

    groups: dict[str, dict[str, list[dict[str, Any]]]] = {"category": defaultdict(list), "lang": defaultdict(list)}
    for item in results:
        groups["category"][item["category"]].append(item)
        groups["lang"][item["lang"]].append(item)
    lookalikes = [item for item in results if item["lookalike"]]
    wrong_counts = {kind: sum(bool(item["wrong"].get(kind)) for item in results) for kind in ("false_prohibited", "false_high_risk", "wrong_point")}
    return {
        "overall": rate(results),
        "by_category": {cat: rate(groups["category"][cat]) for cat in CATEGORIES if groups["category"][cat]},
        "by_language": {lang: rate(items) for lang, items in sorted(groups["lang"].items())},
        "lookalikes": rate(lookalikes),
        "lookalike_false_prohibited": sum(bool(item["wrong"].get("false_prohibited")) for item in lookalikes),
        "wrong_confident": wrong_counts,
        "failures": [item for item in results if not item["understood"]],
        "wrong_detections": [item for item in results if item["wrong"]],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--json", type=Path, help="write the summary as JSON")
    parser.add_argument("--quiet", action="store_true", help="omit the failure list")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    cases = cases["cases"] if isinstance(cases, dict) else cases
    summary = summarise(run(cases))
    o = summary["overall"]
    print(f"Cases: {args.cases.name}")
    print(f"Understood: {o['understood']}/{o['total']} ({o['pct']}%)")
    for title, key in (("By category", "by_category"), ("By language", "by_language")):
        print(f"{title}:")
        for name, r in summary[key].items():
            print(f"  {name:10s} {r['understood']}/{r['total']} ({r['pct']}%)")
    la = summary["lookalikes"]
    print(f"Look-alikes understood: {la['understood']}/{la['total']}; false PROHIBITED on look-alikes: {summary['lookalike_false_prohibited']}")
    w = summary["wrong_confident"]
    print(f"Wrong confident detections: false PROHIBITED {w['false_prohibited']}, false high-risk use {w['false_high_risk']}, wrong use {w['wrong_point']}")
    if not args.quiet:
        print("Failures:")
        for item in summary["failures"]:
            print(f"  {item['id']} [{item['category']}] {item['text']!r} expected={ {k: v for k, v in item['expected'].items() if v} } "
                  f"got uses={item['uses']} practices={item['practices']} topics={item['topics']}")
        print("Wrong confident detections:")
        for item in summary["wrong_detections"]:
            print(f"  {item['id']} {item['wrong']} {item['text']!r}")
    if args.json:
        slim = {k: v for k, v in summary.items() if k not in ("failures", "wrong_detections")}
        slim["cases_file"] = args.cases.name
        slim["failure_ids"] = [item["id"] for item in summary["failures"]]
        args.json.write_text(json.dumps(slim, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
