"""Group the intake understanding failures of a case file by root cause.

Runs POST /api/intake in-process (as scripts/score_intake_understanding.py does), judges every case with the same
rules, and gives every failure ONE primary root cause, the first that applies in this order:

1. false_positive          a wrong confident reading: a practice outside expected.art5, a confident Annex III use the case
                           does not have, or (for a minimal case) a legal flag that stops the calm "no" reading;
2. typo                    the case is understood once the known misspellings and informal spellings in TYPO_MAP are fixed
                           (checked by running the intake again on the corrected text);
3. topic_not_mapped        the intake found a topic that belongs to the expected target (TARGET_TOPICS) but set no point,
                           practice or fact from it;
4. vector_threshold_miss   the expected Annex III point is the nearest local point (rank 1), but below the vector threshold;
5. missing_synonym         the text contains one of the WORDS proposed in SYNONYM_FIXES for the expected target (for a
                           minimal case: in TOPIC_SYNONYMS), which no rule reads today;
6. indirect_phrasing       none of the above: the use is described by a paraphrase (examples in INDIRECT_PATTERNS) that
                           needs a pattern rule, not a word.

The word lists were written while reading the failures of this file (they are the proposed fixes), so the split between
missing_synonym and indirect_phrasing is a judgement encoded in two lists, not an independent measurement.

Every failure also lists ALL the causes that apply (multi-label), so a fix list can be read per cause. The word lists
below are the proposed fixes in submission/intake_failure_analysis.md; this script does not change extraction.

Usage: python -m scripts.analyse_intake_failures [--cases PATH] [--json OUT]
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from scripts.score_intake_understanding import judge

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "tests" / "intake_stress_300.json"
CAUSES = ("false_positive", "typo", "topic_not_mapped", "vector_threshold_miss", "missing_synonym", "indirect_phrasing")

# Topics the intake already detects (actpath/extraction.py TOPICS) and the target each one should lead to.
TARGET_TOPICS: dict[str, tuple[str, ...]] = {
    "1(a)": ("face_recognition",), "1(b)": ("biometric_categorisation",), "1(c)": ("emotion_detection",),
    "2": ("traffic_control", "energy_grid", "water_gas_network"),
    "3(a)": ("admissions",), "3(b)": ("grading",), "3(c)": ("admissions",), "3(d)": ("exam_proctoring",),
    "4(a)": ("hiring",), "4(b)": ("employee_monitoring",),
    "5(a)": ("benefits_eligibility",), "5(b)": ("credit_scoring",), "5(c)": ("insurance_pricing",), "5(d)": ("emergency_triage",),
    "6(a)": ("law_enforcement", "predictive_policing"), "6(b)": ("law_enforcement",), "6(c)": ("law_enforcement",),
    "6(d)": ("law_enforcement", "predictive_policing"), "6(e)": ("law_enforcement",),
    "7(a)": ("border_control",), "7(b)": ("border_control",), "7(c)": ("border_control",), "7(d)": ("border_control",),
    "8(a)": ("justice",), "8(b)": ("elections",),
    "real_time_remote_biometric": ("face_recognition",), "untargeted_facial_scraping": ("face_recognition",),
    "emotion_workplace_or_school": ("emotion_detection",), "predictive_crime_risk": ("predictive_policing",),
    "art50": ("customer_chatbot", "image_generation", "music_generation", "speech_synthesis", "voice_cloning", "deepfake", "news_generation"),
    "gpai": ("general_ai_tools",),
    "annex_i": ("medical_imaging", "medical_diagnosis", "driving_assist", "machine_safety", "toys"),
}

# Proposed new trigger WORDS per target (a lexical gap: adding the word to the target's keyword list is the fix). Each occurs in
# a failing case and is read by no rule today. Paraphrases that need a pattern rule are in INDIRECT_PATTERNS instead.
SYNONYM_FIXES: dict[str, tuple[str, ...]] = {
    "1(a)": ("mugshot", "face lookup", "id card register", "flagged individuals"),
    "1(b)": ("age group", "age band", "age bracket", "gender", "disability", "apparent age"),
    "1(c)": ("micro-expressions", "anxious", "distress", "nervous", "upset", "scared", "delight"),
    "2": ("traffic lights", "chlorine", "disinfectant", "drinking water", "gas distribution", "substations", "district heating", "power grid"),
    "3(a)": ("admissions", "application forms", "uni application"),
    "3(b)": ("final mark", "report card", "certificate", "speaking test", "assignment", "pass or fail"),
    "3(c)": ("academic track", "gifted class", "school level", "school stream"),
    "3(d)": ("cheating", "cheat", "invigilation", "proctor"),
    "4(a)": ("vacancy", "talent", "job ads", "video interview"),
    "4(b)": ("sales reps", "riders", "senior associate", "bonus"),
    "5(a)": ("child benefit", "housing help", "unemployment claims", "welfare payments", "free treatment"),
    "5(b)": ("underwriting", "default probability", "pay-later", "borrow"),
    "5(c)": ("health-cover", "health insurance", "term life", "life policy", "life policies"),
    "5(d)": ("112", "fire dept", "dispatch"),
    "6(a)": ("victim", "victims"),
    "6(b)": ("voice-stress", "lying", "untruthful", "deception"),
    "6(c)": ("reliable", "reliability", "tampered"),
    "6(d)": ("reoffending", "bail", "parole"),
    "6(e)": ("suspect profiles", "profiles suspects", "persons of interest", "profiling suspects"),
    "7(a)": ("lying", "lie detector", "deception"),
    "7(b)": ("risk score", "security risk", "irregular-migration"),
    "7(c)": ("visa file", "asylum requests", "asylum claims", "residence permit", "work permit"),
    "7(d)": ("fingerprints",),
    "8(a)": ("arbitration", "arbitrator", "mediation", "mediator", "magistrates", "verdicts", "statutes"),
    "8(b)": ("swing voter", "undecided voters", "first time voters"),
    "manipulation_or_deception": ("subliminal", "neuro-triggers", "deceive", "cognitive biases"),
    "exploitation_of_vulnerability": ("impressionable", "financial distress", "mental illness"),
    "social_scoring": ("good citizen", "trustworthiness score"),
    "predictive_crime_risk": ("character traits", "personality test", "personality"),
    "untargeted_facial_scraping": ("insta", "bulk-collect"),
    "sensitive_biometric_inference": ("political affiliation", "gay", "muslim", "jewish"),
    "real_time_remote_biometric": ("realtime", "metro", "football match", "downtown"),
    "nonconsensual_intimate_material": ("pic", "pics", "explicit adult videos", "undresses"),
    "child_sexual_abuse_material_generation": ("sexual images of minors", "child sexual abuse imagery"),
    "emotion_workplace_or_school": ("tone of voice", "burnout", "confused"),
    "art50": ("ai friend", "phone bot", "whatsapp bot", "robot voice", "photorealistic", "ai-written", "dubbing"),
    "gpai": ("pretraining", "pre-training", "foundation model", "general-purpose ai model", "open-weights", "large language model", "gpt-like"),
    "annex_i": ("infusion", "teddy", "elevator", "trams", "tuberculosis", "saw", "stethoscope", "surgical robot", "ferry", "retinal"),
}

# Paraphrases in failing cases that no single word captures: they need a pattern rule (indirect phrasing).
INDIRECT_PATTERNS: tuple[str, ...] = (
    "who it might be", "by the face", "get in", "turned down", "places", "let go", "kicks out", "promotion or exit", "how much u can borrow",
    "attacked again", "at risk of being targeted", "seriously hurt", "do crime again", "commit a new crime", "tell the truth", "trust the evidence",
    "staying illegally", "arriving by boat", "crossing the green border", "hiding in lorries", "how the law applies", "vote for",
    "below conscious perception", "pretend to be", "sad and lonely", "points for every person", "low points", "only from the personality",
    "downloads everyone's", "all the photos from internet", "look naked", "into u", "gauge", "drive itself", "brake alone", "level each child",
    "which truck", "looking away", "stops the payments", "eligible for free treatment", "best-fit talent", "next round", "allocates nurses",
    "bonus or a warning", "officers get an alert", "decides which", "pick which", "who gets", "who should",
)

# Proposed new topic words for everyday (minimal) uses that found no topic, so the wizard could not say "no".
TOPIC_SYNONYMS: tuple[str, ...] = (
    "large-print", "recipes", "holiday pictures", "brush their teeth", "flashcards", "noise cancelling", "soldered", "accounts-payable",
    "duplicated code", "bird", "outfits", "my heating", "genre classifier", "worksheets", "e-gate", "spell checker", "snapchat filter",
    "baby monitor", "anti-money-laundering", "engagement survey", "fingerprint lock", "sales leads", "favourite songs",
)

# Misspellings and informal spellings in the cases, with the standard form.
TYPO_MAP: dict[str, str] = {
    "automaticaly": "automatically", "univeristy": "university", "replys": "replies", "babys": "babies", "sugests": "suggests",
    "actualy": "actually", "ppl": "people", "ur": "your", "u": "you", "r": "are", "theyre": "they're", "theres": "there's", "whos": "who's",
    "someones": "someone's", "theyll": "they'll", "govt": "government", "cops": "police", "realtime": "real-time", "pic": "picture",
    "pics": "pictures", "insta": "instagram", "gonna": "going to", "uni": "university", "dept": "department", "there ratings": "their ratings",
    "there orders": "their orders", "its safe": "it's safe",
}

ART50_FACTS = ("direct_human_interaction", "generates_synthetic_content", "public_interest_text", "emotion_recognition", "biometric_categorisation")


def targets(expected: dict[str, Any]) -> list[str]:
    if expected.get("art5"):
        return list(expected["art5"])
    if expected.get("annex_iii"):
        return list(expected["annex_iii"])
    return [key for key in ("annex_i", "gpai", "art50") if expected.get(key)]


def fix_typos(text: str) -> str:
    fixed = text
    for wrong, right in TYPO_MAP.items():
        fixed = re.sub(rf"(?i)\b{re.escape(wrong)}\b", right, fixed)
    return fixed


def found_words(text: str, words: tuple[str, ...]) -> list[str]:
    lowered = text.casefold()
    return [word for word in words if re.search(rf"(?<![\w-]){re.escape(word)}(?![\w])", lowered)]


def causes_for(case: dict[str, Any], verdict: dict[str, Any], facts: dict[str, Any], fixed_ok: bool | None) -> tuple[list[str], dict[str, Any]]:
    expected = case["expected"]
    cat = verdict["category"]
    causes: list[str] = []
    detail: dict[str, Any] = {}
    legal_flag = any(facts.get(key) is True for key in ("annex_i_product", "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
                                                         "biometric_categorisation", "public_interest_text", "provides_gpai_model", "uses_gpai_model"))
    if verdict["wrong"] or (cat == "minimal" and (verdict["uses"] or verdict["practices"] or legal_flag)):
        causes.append("false_positive")
        detail["wrong"] = verdict["wrong"] or {"legal_flags": [key for key in ("annex_i_product", "direct_human_interaction", "generates_synthetic_content",
                                                                                "public_interest_text", "uses_gpai_model") if facts.get(key) is True]}
    if fixed_ok:
        causes.append("typo")
    if cat == "minimal":
        words = found_words(case["text"], TOPIC_SYNONYMS)
        if not verdict["topics"] and words:
            causes.append("missing_synonym")
            detail["words"] = words
    else:
        wanted = targets(expected)
        topics = [topic for target in wanted for topic in TARGET_TOPICS.get(target, ()) if topic in verdict["topics"]]
        if topics:
            causes.append("topic_not_mapped")
            detail["topics"] = sorted(set(topics))
        nearby = facts.get("nearby_annex_iii_points") or []
        if cat == "annex_iii" and nearby and nearby[0]["point_code"] in expected["annex_iii"]:
            causes.append("vector_threshold_miss")
            detail["vector"] = [nearby[0]["point_code"], round(float(nearby[0].get("vector_score") or 0), 3)]
        words = sorted({word for target in wanted for word in found_words(case["text"], SYNONYM_FIXES.get(target, ()))})
        if words:
            causes.append("missing_synonym")
            detail["words"] = words
        phrases = found_words(case["text"], INDIRECT_PATTERNS)
        if phrases:
            detail["phrases"] = phrases
    if not causes:
        causes.append("indirect_phrasing")
    return causes, detail


def vector_table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Precision and recall of the nearest local point alone, at several thresholds (what lowering the threshold would do)."""
    table = []
    for threshold in (0.50, 0.55, 0.60, 0.65, 0.72):
        right = wrong = 0
        annex_total = sum(1 for row in rows if row["category"] == "annex_iii")
        for row in rows:
            top = row["nearby"][0] if row["nearby"] else None
            if not top or top[1] < threshold:
                continue
            if top[0] in row["expected"].get("annex_iii", []):
                right += 1
            else:
                wrong += 1
        table.append({"threshold": threshold, "top1_right": right, "top1_wrong": wrong, "annex_iii_cases": annex_total})
    return table


def run(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from fastapi.testclient import TestClient

    from api.index import app

    rows = []
    with TestClient(app) as client:
        def facts_of(text: str) -> dict[str, Any]:
            response = client.post("/api/intake", json={"description": text})
            response.raise_for_status()
            return dict(response.json()["suggested_facts"])

        for case in cases:
            facts = facts_of(case["text"])
            verdict = judge(case, facts)
            fixed_ok = None
            if not verdict["understood"]:
                fixed = fix_typos(case["text"])
                if fixed != case["text"]:
                    fixed_ok = bool(judge({**case, "text": fixed}, facts_of(fixed))["understood"])
            causes, detail = causes_for(case, verdict, facts, fixed_ok) if not verdict["understood"] else ([], {})
            rows.append({
                "id": case["id"], "persona": case.get("persona", ""), "category": verdict["category"], "understood": verdict["understood"],
                "lookalike": bool(case.get("lookalike")), "ambiguous": bool(case.get("ambiguous")),
                "expected": {k: v for k, v in case["expected"].items() if v}, "uses": verdict["uses"], "practices": verdict["practices"],
                "topics": verdict["topics"], "wrong": verdict["wrong"],
                "nearby": [[item["point_code"], round(float(item.get("vector_score") or 0), 3)] for item in facts.get("nearby_annex_iii_points") or []],
                "primary_cause": causes[0] if causes else None, "causes": causes, "detail": detail, "text": case["text"],
            })
    return rows


def summarise(rows: list[dict[str, Any]], cases_name: str) -> dict[str, Any]:
    failures = [row for row in rows if not row["understood"]]
    personas = sorted({row["persona"] for row in rows})
    by_persona = {p: {"understood": sum(r["understood"] for r in rows if r["persona"] == p), "total": sum(r["persona"] == p for r in rows)} for p in personas}
    words: Counter[str] = Counter(word for row in failures if "missing_synonym" in row["causes"] for word in row["detail"].get("words", []))
    return {
        "cases_file": cases_name,
        "understood": sum(row["understood"] for row in rows), "total": len(rows), "failures": len(failures),
        "primary_cause": {cause: sum(row["primary_cause"] == cause for row in failures) for cause in CAUSES},
        "any_cause": {cause: sum(cause in row["causes"] for row in failures) for cause in CAUSES},
        "by_persona": by_persona,
        "wrong_confident_cases": sum(bool(row["wrong"]) for row in rows),
        "vector_top1": vector_table(rows),
        "vector_max_score": max((row["nearby"][0][1] for row in rows if row["nearby"]), default=0.0),
        "missing_words": dict(words.most_common()),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--json", type=Path, help="write the full analysis as JSON")
    args = parser.parse_args()
    data = json.loads(args.cases.read_text(encoding="utf-8"))
    cases = data["cases"] if isinstance(data, dict) else data
    summary = summarise(run(cases), args.cases.name)
    print(f"Cases: {summary['cases_file']}")
    print(f"Understood: {summary['understood']}/{summary['total']}; failures: {summary['failures']}")
    print("Primary root cause (one per failure):")
    for cause, count in summary["primary_cause"].items():
        print(f"  {cause:22s} {count}")
    print("Any root cause (a failure can have several):")
    for cause, count in summary["any_cause"].items():
        print(f"  {cause:22s} {count}")
    print("By persona:")
    for persona, r in summary["by_persona"].items():
        print(f"  {persona:12s} {r['understood']}/{r['total']}")
    print(f"Cases with a wrong confident detection: {summary['wrong_confident_cases']}")
    print(f"Highest nearest-point vector score on any case: {summary['vector_max_score']}")
    print("Nearest local point alone, by threshold (top-1 right / wrong, of all cases):")
    for item in summary["vector_top1"]:
        print(f"  >= {item['threshold']:.2f}: right {item['top1_right']}, wrong {item['top1_wrong']} (Annex III cases: {item['annex_iii_cases']})")
    print("Failures:")
    for row in summary["rows"]:
        if not row["understood"]:
            print(f"  {row['id']} [{row['category']}] {row['primary_cause']} {row['causes']} {row['detail']} {row['text'][:80]!r}")
    if args.json:
        args.json.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
