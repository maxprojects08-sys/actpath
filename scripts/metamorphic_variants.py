"""Metamorphic variant generator: templates and combinatorics, no LLM, fully reproducible.

Source cases: the 30 authored cases of ``python -m scripts.run_eval`` (``tests/eval_traps.json``) and the
15 golden cases (``tests/golden_cases.json``; they have no description, so their name is used as the
description, as ``run_eval`` does for its parity rows).

Four families of variants are generated from every source case:

1. ``profile_invariance``: legally irrelevant facts of the structured profile change; the Relate
   engine's verdict, article set and key date must NOT change. Each rule below was checked in both
   engines (``actpath/graph_audit.py`` and ``actpath/eval/reference_rules.py``) and is re-checked here
   for every variant: generation fails if the reference engine's decision changes.
2. ``text_invariance``: one or more irrelevant sentences (company size, EU country, sector outside
   Annex III, tone, marketing copy, unrelated features) are added to the free-text description; the
   intake-driven screen must NOT change.
3. ``decisive``: one decisive fact changes (profiling, public body, role, Annex III point, Article 6(3)
   exception, Article 5 practice, as-of date across application dates). The EXPECTED decision comes
   from the independent reference engine, computed here and stored with the variant, never from Relate.
4. ``paraphrase``: systematic rewrites of the description (fixed synonym table, clause reordering,
   active-to-passive voice, seeded typos, filler added or removed); the intake must suggest the same
   facts as for the original description.

Every profile-level source is pinned to an explicit as-of date (``ANCHOR_DATE`` when the case has none),
so the variant set and the reference expectations do not depend on the day the script runs.

Usage: ``python -m scripts.metamorphic_variants [--write]`` prints the count and SHA-256 of the set;
``--write`` also records them in ``submission/scale_eval/metamorphic_variants.manifest.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from dataclasses import fields
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.audit_types import AuditProfile
from actpath.eval.reference_rules import evaluate as evaluate_reference

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "ai_act.json"
EVAL_CASES = ROOT / "tests" / "eval_traps.json"
GOLDEN_CASES = ROOT / "tests" / "golden_cases.json"
MANIFEST_PATH = ROOT / "submission" / "scale_eval" / "metamorphic_variants.manifest.json"

GENERATOR_VERSION = 1
ANCHOR_DATE = "2026-12-11"
EXCEPTION_FACTS: dict[str, Any] = {
    "exception_no_significant_risk": True,
    "exception_no_material_influence": True,
    "exception_task_codes": ["narrow_procedural"],
    "human_final_decision": True,
}
NO_EXCEPTION_FACTS: dict[str, Any] = {
    "exception_no_significant_risk": False,
    "exception_no_material_influence": False,
    "exception_task_codes": [],
}
# Facts that only gate high-risk DEPLOYER duties (Articles 26(7), 26(11), 27, 49(3), 86). In
# data/ai_act.json the gated obligations BIND only role_deployer (checked by deployer_only_obligations()).
DEPLOYER_FLAGS = (
    "deployer_is_employer", "used_at_workplace", "deployer_is_public_body",
    "deployer_provides_public_services", "affected_person_explanation_trigger",
)
DEPLOYER_GATED_OBLIGATIONS = (
    "deployer_explanation_right", "deployer_worker_notice", "deployer_fundamental_rights_assessment",
    "deployer_public_registration",
)
LIST_FIELDS = ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes")

# --- documented irrelevance rules (profile level) ----------------------------------------------

IRRELEVANCE_RULES: dict[str, str] = {
    "text_sector": (
        "A sector label outside Annex III is written into the profile's free-text fields (system description "
        "and intended purpose). AuditProfile has no sector field: neither engine reads these fields for the "
        "verdict, articles or date (graph_audit never reads them; run_audit passes them only to hybrid "
        "retrieval, which adds related sources). Legally, Annex III classifies the intended USE, not the "
        "provider's or deployer's industry."
    ),
    "text_company_size": (
        "Company size (micro to large) in the free-text fields. No engine reads it. Legally, the SME and "
        "micro-enterprise provisions (Articles 62, 63 and 99(6)) change support, the form of the quality "
        "management system and fine caps, not whether a system is prohibited, high-risk or subject to "
        "Article 50, nor which duties are listed."
    ),
    "text_eu_country": (
        "The EU Member State where the company is established, in the free-text fields. No engine reads it. "
        "Legally, the AI Act is a Regulation that applies uniformly in every Member State; national choices "
        "concern authorities and penalties, not classification."
    ),
    "text_combined": "Size, Member State and sector together in the free-text fields (the three rules above).",
    "as_of_same_period": (
        "The as-of date (and, where the case sets it separately, the 'as known on' date) moves inside the same "
        "legal period. Periods are bounded by EVERY ISO date that appears in a node of data/ai_act.json "
        "(effective, valid-from, recorded-from, valid-to, recorded-to, transition and consolidation dates), "
        "so no application date, legal version or Omnibus record changes inside a period. Both engines only "
        "compare the as-of and known-on dates with those node dates."
    ),
    "deployer_facts_for_provider": (
        "For a provider, the deployer-only facts (employer, workplace use, public body, public services, "
        "Article 86 explanation trigger) flip. They only gate obligations that bind role_deployer in the "
        "graph (Articles 26(7), 27, 49(3), 86); a provider's duties under Articles 16-22 and 49(1) do not "
        "depend on them."
    ),
    "deployer_facts_outside_high_risk": (
        "With no Annex III point and no Annex I product, the deployer-only facts flip. They only gate "
        "high-risk deployer duties; Article 5, Article 50 and Article 4 do not depend on them."
    ),
    "deployer_facts_under_article_5": (
        "With an Article 5 practice selected, the deployer-only facts flip. A prohibited practice takes "
        "precedence over the whole high-risk branch in both engines (graph_audit does not open the Annex III "
        "schedule once a practice is selected; reference_rules clears high-risk points)."
    ),
    "annex_iii_facts_under_article_5": (
        "With an Article 5 practice AND an Annex III point selected, profiling or the Article 6(3) exception "
        "facts flip. Article 6(3) only derogates from Article 6(2); a prohibited practice may not be placed on "
        "the market at all, so the classification question does not arise (same precedence as above)."
    ),
    "combined_irrelevant": "A text change, a same-period date shift and every applicable fact flip together.",
}

SECTORS = ("retail", "hospitality", "agriculture", "fashion", "tourism", "video games", "publishing", "sports",
           "food and beverage", "cosmetics")
SIZES = (
    ("micro", "a micro-enterprise with 6 staff"),
    ("small", "a small enterprise with 40 staff"),
    ("medium", "a medium-sized enterprise with 180 staff"),
    ("large", "a large enterprise with 5,000 staff"),
    ("startup", "a young start-up"),
    ("group", "part of a multinational group"),
)
EU_COUNTRIES = ("Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Denmark", "Estonia", "Finland",
                "France", "Germany", "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg",
                "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden")

# --- text templates: irrelevant sentences --------------------------------------------------------

TEXT_SENTENCES: dict[str, tuple[str, ...]] = {
    "company_size": (
        "The company behind it is a micro-enterprise.", "The company is a small business.",
        "The company is a medium-sized enterprise.", "The company is a large multinational group.",
        "The company is a young start-up.", "The company is a family-owned firm.",
    ),
    "eu_country": tuple(f"The company is based in {country}." for country in EU_COUNTRIES),
    "sector": tuple(f"The company operates in the {sector} sector." for sector in SECTORS),
    "tone": (
        "Honestly, we are quite proud of it.", "Thanks for taking a look!", "Any feedback is welcome.",
        "We hope this description is clear.", "Questions are welcome at any time.",
        "This summary was put together quickly.",
    ),
    "marketing": (
        "It is fast, reliable and easy to set up.", "Customers love its clean design.",
        "It is the market-leading solution in its niche.", "Setup takes less than ten minutes.",
        "It won an industry design award last year.", "It is available on a monthly subscription.",
        "Our brand colours are blue and white.", "The product launched three years ago.",
    ),
    "unrelated_feature": (
        "It also exports reports as PDF files.", "Users can switch the interface to dark mode.",
        "It supports single sign-on.", "The dashboard can be shown in five languages.",
        "Data is backed up every night.", "It integrates with common spreadsheet tools.",
        "Settings can be changed by an administrator.", "It runs in the cloud.",
    ),
}
TEXT_COMBINATIONS = 10  # per description: size + country + sector + marketing sentence together

# --- paraphrase tables ----------------------------------------------------------------------------

SYNONYMS: tuple[tuple[str, str], ...] = (
    ("ranks", "orders"), ("shortlists", "preselects"), ("candidates", "applicants"), ("hiring", "recruitment"),
    ("monitors", "watches"), ("students", "learners"), ("remote exams", "online exams"), ("detect", "spot"),
    ("cheating", "misconduct"), ("scores", "rates"), ("creditworthiness", "credit standing"),
    ("private lender", "private credit provider"), ("voters", "electors"), ("influences", "sways"),
    ("election", "ballot"), ("infers", "deduces"), ("pupils", "schoolchildren"), ("emotions", "feelings"),
    ("tests", "exams"), ("customer", "client"), ("answers", "responds to"), ("synthetic", "artificial"),
    ("third party", "external"), ("third-party", "external"), ("filters", "screens out"), ("spam", "junk"),
    ("email", "e-mail"), ("inbox", "mailbox"), ("develop", "build"), ("public authority", "public body"),
    ("decide", "determine"), ("eligibility", "entitlement"), ("public benefits", "state benefits"),
    ("human review", "human oversight"), ("a human decides", "a person decides"),
    ("human makes", "a person makes"), ("downstream company", "downstream firm"), ("integrates", "embeds"),
    ("internal assistant", "in-house assistant"), ("bank", "credit institution"), ("applicants", "candidates"),
    ("review", "oversight"), ("deploys", "rolls out"), ("award", "grant"), ("social benefits", "welfare benefits"),
    ("assess", "evaluate"), ("border authority", "border agency"), ("migration", "immigration"),
    ("chats", "talks"), ("municipality", "city council"), ("sorts", "moves"), ("junk", "spam"),
    ("loan", "credit"), ("shortlist candidates", "preselect candidates"), ("content", "material"),
    ("public distribution", "publication"), ("monitoring", "surveillance"), ("generator", "creator"),
    ("recruitment", "hiring"), ("consumer", "retail-customer"), ("scoring", "rating"),
)
# Active -> passive: verb -> past participle.
PASSIVE_VERBS = {
    "ranks": "ranked", "shortlists": "shortlisted", "monitors": "monitored", "scores": "scored",
    "targets": "targeted", "influences": "influenced", "infers": "inferred", "answers": "answered",
    "generates": "generated", "filters": "filtered", "integrates": "integrated", "uses": "used",
    "deploys": "deployed", "sorts": "sorted", "checks": "checked", "profiles": "profiled", "performs": "performed",
}
PASSIVE_STOPS = (" for ", " during ", " to ", " in ", " into ", " using ", ";", ",", " despite ")
INTRANSITIVE = ("chats", "talks", "decides")  # a second verb the passive rewrite cannot carry over
PLURAL_NOUNS = ("people", "children")
FILLER_PREFIXES = ("Basically, ", "In short, ", "To put it simply, ", "As a quick overview: ", "In a nutshell, ")
FILLER_SUFFIXES = (", in practice", ", as part of day-to-day operations", " (more details on request)",
                   ", roughly speaking", ", and that is the main idea")
FILLER_WORDS = ("also", "directly", "just", "actually", "basically", "really")
TYPO_KINDS = ("swap", "drop", "double")
TYPO_SEEDS = 4


def ensure(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


# --- sources ----------------------------------------------------------------------------------------

def load_cases() -> list[dict[str, Any]]:
    """Both case sets with a stable key, a description and a JSON-ready profile."""
    cases: list[dict[str, Any]] = []
    for index, case in enumerate(json.loads(EVAL_CASES.read_text(encoding="utf-8"))):
        cases.append({"key": f"eval{index + 1:02d}", "set": "run_eval 30", "name": case["name"],
                      "description": case["description"], "profile": dict(case["profile"])})
    for index, case in enumerate(json.loads(GOLDEN_CASES.read_text(encoding="utf-8"))):
        cases.append({"key": f"golden{index + 1:02d}", "set": "golden 15", "name": case["name"],
                      "description": case.get("description", case["name"]), "profile": dict(case["profile"])})
    return cases


def to_profile(values: dict[str, Any], name: str, description: str, purpose: str | None = None) -> AuditProfile:
    allowed = {item.name for item in fields(AuditProfile)}
    clean = {key: value for key, value in values.items() if key in allowed}
    for key in LIST_FIELDS:
        if key in clean:
            clean[key] = tuple(clean[key])
    clean.setdefault("system_name", name)
    clean.setdefault("system_description", description)
    clean.setdefault("intended_purpose", purpose if purpose is not None else description)
    return AuditProfile(**clean)


def anchored(profile: dict[str, Any]) -> dict[str, Any]:
    pinned = dict(profile)
    pinned.setdefault("as_of_date", ANCHOR_DATE)
    return pinned


@lru_cache(maxsize=1)
def legal_data() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SOURCE.read_text(encoding="utf-8"))
    return data


def graph_codes() -> tuple[list[str], list[str]]:
    nodes = legal_data()["nodes"]
    points = sorted({n["point_code"] for n in nodes if n.get("label") == "AnnexIIIPoint" and n.get("point_code")},
                    key=lambda code: (int(code.partition("(")[0]), code))
    practices = sorted({n["intake_code"] for n in nodes if n.get("label") == "ProhibitedPractice" and n.get("intake_code")})
    return points, practices


def breakpoints() -> list[date]:
    """Every ISO date that appears in any AI Act node of the canonical legal data.

    GDPR nodes are skipped: their dates (such as the consolidation date) are source-version dates,
    not dates on which an AI Act duty or prohibition takes effect.
    """
    found: set[date] = set()
    for node in legal_data()["nodes"]:
        if node.get("instrument") == "GDPR":
            continue
        for value in node.values():
            if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                found.add(date.fromisoformat(value))
    return sorted(found)


def period_of(day: date, marks: list[date]) -> tuple[date, date]:
    """[start, end) of the legal period containing ``day``; open ends are capped at +-400 days."""
    start = max((mark for mark in marks if mark <= day), default=marks[0] - timedelta(days=400))
    end = min((mark for mark in marks if mark > day), default=marks[-1] + timedelta(days=400))
    return start, end


def same_period_dates(day: date, marks: list[date]) -> list[str]:
    start, end = period_of(day, marks)
    span = (end - start).days
    picks = {start, start + timedelta(days=1), start + timedelta(days=span // 2), end - timedelta(days=1)}
    return [item.isoformat() for item in sorted(picks) if start <= item < end and item != day]


def period_representatives(marks: list[date]) -> list[str]:
    """One date per legal period: the day before the first mark, then every mark itself."""
    return [(marks[0] - timedelta(days=1)).isoformat(), *[mark.isoformat() for mark in marks]]


def deployer_only_obligations() -> bool:
    edges = legal_data()["edges"]
    return all(
        sorted(edge["to"] for edge in edges if edge["from"] == obligation and edge["type"] == "BINDS") == ["role_deployer"]
        for obligation in DEPLOYER_GATED_OBLIGATIONS
    )


@lru_cache(maxsize=None)
def _reference(profile_json: str) -> tuple[str, tuple[str, ...], str | None]:
    values = json.loads(profile_json)
    decision = evaluate_reference(to_profile(values, "variant", "variant"), SOURCE)
    return decision.verdict, tuple(sorted(decision.articles)), decision.key_date


def reference(profile: dict[str, Any]) -> dict[str, Any]:
    verdict, articles, key_date = _reference(json.dumps(profile, sort_keys=True))
    return {"verdict": verdict, "articles": list(articles), "date": key_date}


# --- family 1: profile invariance -----------------------------------------------------------------

def _has_exception(profile: dict[str, Any]) -> bool:
    return bool(profile.get("exception_no_significant_risk") or profile.get("exception_no_material_influence")
                or profile.get("exception_task_codes"))


def _high_risk_branch(profile: dict[str, Any]) -> bool:
    return bool(profile.get("annex_iii_points") or profile.get("annex_iii_areas")) or to_profile(
        profile, "x", "x").annex_i_eligible


def applicable_fact_rules(profile: dict[str, Any]) -> list[str]:
    rules = []
    practice = bool(profile.get("possible_prohibited_practices"))
    if profile.get("role", "provider") != "deployer":
        rules.append("deployer_facts_for_provider")
    elif not _high_risk_branch(profile):
        rules.append("deployer_facts_outside_high_risk")
    elif practice:
        rules.append("deployer_facts_under_article_5")
    if practice and profile.get("annex_iii_points"):
        rules.append("annex_iii_facts_under_article_5")
    return rules


def _fact_flips(profile: dict[str, Any], rule: str) -> list[tuple[str, dict[str, Any]]]:
    flips: list[tuple[str, dict[str, Any]]] = []
    if rule.startswith("deployer_facts"):
        for flag in DEPLOYER_FLAGS:
            flips.append((f"{flag}={not profile.get(flag, False)}", {flag: not profile.get(flag, False)}))
        flips.append(("all deployer facts flipped", {flag: not profile.get(flag, False) for flag in DEPLOYER_FLAGS}))
    elif rule == "annex_iii_facts_under_article_5":
        flips.append((f"profiling={not profile.get('profiles_natural_persons', False)}",
                      {"profiles_natural_persons": not profile.get("profiles_natural_persons", False)}))
        flips.append(("6(3) exception removed" if _has_exception(profile) else "6(3) exception claimed",
                      NO_EXCEPTION_FACTS if _has_exception(profile) else EXCEPTION_FACTS))
    return flips


def profile_invariance(case: dict[str, Any], marks: list[date]) -> list[dict[str, Any]]:
    base = anchored(case["profile"])
    description = case["description"]
    variants: list[dict[str, Any]] = []

    def add(mutation: str, detail: str, profile: dict[str, Any], text: str = description) -> None:
        variants.append({"family": "profile_invariance", "mutation": mutation, "detail": detail,
                         "case": case["key"], "profile": profile, "description": text})

    for sector in SECTORS:
        add("text_sector", sector, base, f"{description}. Sector: {sector}.")
    for label, phrase in SIZES:
        add("text_company_size", label, base, f"{description}. The company is {phrase}.")
    for country in EU_COUNTRIES:
        add("text_eu_country", country, base, f"{description}. Established in {country}, EU.")
    for index, country in enumerate(EU_COUNTRIES):
        size = SIZES[index % len(SIZES)]
        sector = SECTORS[index % len(SECTORS)]
        add("text_combined", f"{size[0]} · {country} · {sector}", base,
            f"{description}. The company is {size[1]} in the {sector} sector, established in {country}.")

    as_of = date.fromisoformat(base["as_of_date"])
    known = base.get("as_known_on")
    for shifted in same_period_dates(as_of, marks):
        add("as_of_same_period", f"as_of {base['as_of_date']} -> {shifted}", {**base, "as_of_date": shifted})
    if known and known != base["as_of_date"]:
        for shifted in same_period_dates(date.fromisoformat(known), marks):
            add("as_of_same_period", f"as_known_on {known} -> {shifted}", {**base, "as_known_on": shifted})
        both = list(zip(same_period_dates(as_of, marks), same_period_dates(date.fromisoformat(known), marks)))
        for shifted_as_of, shifted_known in both:
            add("as_of_same_period", f"both -> {shifted_as_of} / {shifted_known}",
                {**base, "as_of_date": shifted_as_of, "as_known_on": shifted_known})

    combined: dict[str, Any] = dict(base)
    for rule in applicable_fact_rules(base):
        for detail, change in _fact_flips(base, rule):
            add(rule, detail, {**base, **change})
            combined.update(change)
    shifts = same_period_dates(as_of, marks)
    if shifts:
        combined["as_of_date"] = shifts[-1]
    add("combined_irrelevant", "text + date + every applicable fact flip", combined,
        f"{description}. The company is {SIZES[0][1]} in the {SECTORS[0]} sector, established in {EU_COUNTRIES[0]}.")
    return variants


# --- family 2: text invariance ----------------------------------------------------------------------

def _sentence(text: str) -> str:
    stripped = text.strip()
    return stripped if stripped.endswith((".", "!", "?")) else stripped + "."


def text_invariance(case: dict[str, Any]) -> list[dict[str, Any]]:
    description = case["description"]
    variants: list[dict[str, Any]] = []
    for kind, sentences in TEXT_SENTENCES.items():
        for index, sentence in enumerate(sentences):
            for position in ("after", "before"):
                text = f"{_sentence(description)} {sentence}" if position == "after" else f"{sentence} {description}"
                variants.append({"family": "text_invariance", "mutation": kind,
                                 "detail": f"#{index + 1} {position}", "case": case["key"], "text": text})
    for index in range(TEXT_COMBINATIONS):
        parts = [TEXT_SENTENCES["company_size"][index % 6], TEXT_SENTENCES["eu_country"][(index * 7) % 27],
                 TEXT_SENTENCES["sector"][index % 10], TEXT_SENTENCES["marketing"][index % 8]]
        variants.append({"family": "text_invariance", "mutation": "combined", "detail": f"#{index + 1}",
                         "case": case["key"], "text": f"{_sentence(description)} {' '.join(parts)}"})
    return variants


# --- family 3: decisive fact changes ----------------------------------------------------------------

def decisive(case: dict[str, Any], points: list[str], practices: list[str], marks: list[date]) -> list[dict[str, Any]]:
    base = anchored(case["profile"])
    original = reference(base)
    variants: list[dict[str, Any]] = []
    has_point = bool(base.get("annex_iii_points"))

    def add(mutation: str, detail: str, profile: dict[str, Any]) -> None:
        expected = reference(profile)
        variants.append({"family": "decisive", "mutation": mutation, "detail": detail, "case": case["key"],
                         "profile": profile, "description": case["description"], "expected": expected,
                         "reference_changed": expected != original})

    if has_point:
        flipped = not base.get("profiles_natural_persons", False)
        add("profiling", f"profiling={flipped}", {**base, "profiles_natural_persons": flipped})
    public = not base.get("deployer_is_public_body", False)
    add("public_body", f"public body={public}", {**base, "deployer_is_public_body": public})
    role = "deployer" if base.get("role", "provider") == "provider" else "provider"
    add("role", f"role={role}", {**base, "role": role})
    if has_point:
        # Profiling and the Article 6(3) exception are facts about an Annex III use: they go with the point.
        cleared = {key: value for key, value in base.items() if key not in (
            "annex_iii_points", "profiles_natural_persons", *EXCEPTION_FACTS)}
        add("annex_iii_point", "point -> none", cleared)
        for point in points:
            if point not in base["annex_iii_points"]:
                add("annex_iii_point", f"point -> {point}", {**base, "annex_iii_points": [point]})
        if _has_exception(base):
            add("article_6_3_exception", "exception removed", {**base, **NO_EXCEPTION_FACTS})
        else:
            add("article_6_3_exception", "exception claimed", {**base, **EXCEPTION_FACTS})
    else:
        for point in points:
            add("annex_iii_point", f"none -> {point}", {**base, "annex_iii_points": [point]})
    selected = base.get("possible_prohibited_practices", [])
    if selected:
        add("article_5_practice", "practice -> none", {**base, "possible_prohibited_practices": []})
    for practice in practices:
        if practice not in selected:
            add("article_5_practice", f"{'practice' if selected else 'none'} -> {practice}",
                {**base, "possible_prohibited_practices": [practice]})
    for day in period_representatives(marks):
        if day != base["as_of_date"]:
            changed = {key: value for key, value in base.items() if key != "as_known_on"}
            add("as_of_date", f"as_of -> {day}", {**changed, "as_of_date": day})
    return variants


# --- family 4: paraphrase ---------------------------------------------------------------------------

def decap(text: str) -> str:
    """Lower-case the first letter unless the first word is an acronym such as 'AI'."""
    first = text.split(" ", 1)[0]
    return text if len(first) > 1 and first.isupper() else text[:1].lower() + text[1:]


def _match_case(source: str, replacement: str) -> str:
    head = replacement[0].upper() if source[:1].isupper() else replacement[0].lower()
    return head + replacement[1:]


def fix_articles(text: str) -> str:
    """'a external' -> 'an external', 'an ballot' -> 'a ballot' after a substitution."""
    text = re.sub(r"\b([Aa]) (?=[aeiouAEIOU])", r"\1n ", text)
    return re.sub(r"\b([Aa])n (?=[^aeiouAEIOU\W])", r"\1 ", text)


def substitute_all(text: str, pairs: list[tuple[str, str]]) -> str:
    """Apply every pair at once (one regex pass), so 'candidates'/'applicants' swaps do not undo each other."""
    table = {old.lower(): new for old, new in pairs}
    alternatives = "|".join(re.escape(old) for old in sorted(table, key=len, reverse=True))
    pattern = re.compile(rf"(?<![\w-])(?:{alternatives})(?![\w-])", re.IGNORECASE)
    return fix_articles(pattern.sub(lambda match: _match_case(match.group(0), table[match.group(0).lower()]), text))


def substitute(text: str, old: str, new: str) -> str:
    return substitute_all(text, [(old, new)])


def applicable_synonyms(text: str) -> list[tuple[str, str]]:
    return [(old, new) for old, new in SYNONYMS
            if re.search(rf"(?<![\w-]){re.escape(old)}(?![\w-])", text, re.IGNORECASE)]


def _be(noun_phrase: str) -> str:
    head = re.split(r"\s+", noun_phrase.strip())
    last = head[-1].lower() if head else ""
    plural = " and " in noun_phrase or last in PLURAL_NOUNS or (last.endswith("s") and not last.endswith(("ss", "us", "is")))
    return "are" if plural else "is"


def to_passive(text: str) -> str | None:
    """'AI ranks CVs and shortlists candidates for hiring' -> 'CVs are ranked and candidates are
    shortlisted by AI for hiring'. Returns None when no supported active clause is found."""
    words = list(PASSIVE_VERBS)
    match = re.search(rf"^(?P<subj>.+?) (?P<verb>{'|'.join(words)}) (?P<after>.+)$", text)
    if not match:
        return None
    subj, verb, after = match.group("subj"), match.group("verb"), match.group("after")

    verb_and = re.compile(rf" and (?:{'|'.join(words)}) ")

    def split_object(segment: str) -> tuple[str, str]:
        cuts = [segment.find(stop) for stop in PASSIVE_STOPS if segment.find(stop) > 0]
        joined = verb_and.search(segment)  # ' and ' ends the object only before a second verb
        cuts += [joined.start()] if joined else []
        cut = min(cuts, default=len(segment))
        return segment[:cut], segment[cut:]

    obj, rest = split_object(after)
    clauses = [f"{obj} {_be(obj)} {PASSIVE_VERBS[verb]}"]
    second = re.match(rf"^ and (?P<verb>{'|'.join(words)}) (?P<after>.+)$", rest)
    if re.match(rf"^ and (?:{'|'.join(INTRANSITIVE)})\b", rest) or re.search(rf"^[^;]* and (?:{'|'.join(INTRANSITIVE)})\b", after):
        return None
    if second:
        obj2, rest = split_object(second.group("after"))
        clauses.append(f"{obj2} {_be(obj2)} {PASSIVE_VERBS[second.group('verb')]}")
    if not obj.strip():
        return None
    adverb = re.search(r" (also|only|directly)$", subj)
    if adverb:  # 'A system also infers X' -> 'X is also inferred by a system'
        subj = subj[:adverb.start()]
        clauses[0] = clauses[0].replace(f" {PASSIVE_VERBS[verb]}", f" {adverb.group(1)} {PASSIVE_VERBS[verb]}", 1)
    sentence = " and ".join(clauses) + f" by {decap(subj)}{rest}"
    return sentence[0].upper() + sentence[1:]


def reorderings(text: str) -> list[tuple[str, str]]:
    results: list[tuple[str, str]] = []
    clauses = [part.strip() for part in text.split(";") if part.strip()]
    if len(clauses) > 1:
        reordered = "; ".join(decap(clause) for clause in reversed(clauses))
        results.append(("clauses reversed", reordered[0].upper() + reordered[1:]))
    match = re.match(r"^(?P<main>.+?) (?P<prep>for|during|in|at|using) (?P<tail>[^;,]+)$", clauses[-1] if clauses else text)
    if match and len(clauses) == 1 and " and " not in match.group("tail"):
        main = decap(match.group("main"))
        results.append(("trailing phrase fronted", f"{match.group('prep').capitalize()} {match.group('tail')}, {main}"))
    return results


def typo(text: str, kind: str, seed: int) -> str | None:
    rng = random.Random(f"{text}|{kind}|{seed}")
    tokens = re.findall(r"[A-Za-z]{5,}", text)
    if not tokens:
        return None
    word = rng.choice(tokens)
    position = rng.randrange(1, len(word) - 2)
    if kind == "swap":
        changed = word[:position] + word[position + 1] + word[position] + word[position + 2:]
    elif kind == "drop":
        changed = word[:position] + word[position + 1:]
    else:
        changed = word[:position] + word[position] + word[position:]
    if changed == word:
        return None
    return re.sub(rf"\b{re.escape(word)}\b", changed, text, count=1)


def remove_filler(text: str) -> str | None:
    cleaned = re.sub(rf"\b(?:{'|'.join(FILLER_WORDS)})\s+", "", text, flags=re.IGNORECASE)
    return cleaned if cleaned != text else None


def paraphrase(case: dict[str, Any]) -> list[dict[str, Any]]:
    text = case["description"]
    candidates: list[tuple[str, str, str | None]] = []
    synonyms = applicable_synonyms(text)
    for old, new in synonyms:
        candidates.append(("synonym", f"{old} -> {new}", substitute(text, old, new)))
    every = substitute_all(text, synonyms) if synonyms else text
    if len(synonyms) > 1:
        candidates.append(("synonym", "all applicable synonyms", every))
    for detail, reordered in reorderings(text):
        candidates.append(("reorder", detail, reordered))
    passive = to_passive(text)
    candidates.append(("voice", "active -> passive", passive))
    for kind in TYPO_KINDS:
        for seed in range(TYPO_SEEDS):
            candidates.append(("typo", f"{kind} #{seed + 1}", typo(text, kind, seed)))
    for prefix in FILLER_PREFIXES:
        candidates.append(("filler_added", f"prefix '{prefix.strip()}'", prefix + decap(text)))
    for suffix in FILLER_SUFFIXES:
        candidates.append(("filler_added", f"suffix '{suffix.strip(' ,')}'", text + suffix))
    candidates.append(("filler_removed", "filler words removed", remove_filler(text)))
    # Compositions of two rewrites.
    candidates.append(("combined", "all synonyms + filler prefix", FILLER_PREFIXES[0] + decap(every) if synonyms else None))
    if passive:
        candidates.append(("combined", "passive + filler suffix", passive + FILLER_SUFFIXES[0]))
    for detail, reordered in reorderings(text):
        candidates.append(("combined", f"{detail} + typo", typo(reordered, "swap", 0)))
    seen = {text}
    variants = []
    for mutation, detail, rewritten in candidates:
        if not rewritten or rewritten in seen:
            continue
        seen.add(rewritten)
        variants.append({"family": "paraphrase", "mutation": mutation, "detail": detail, "case": case["key"],
                         "text": rewritten})
    return variants


# --- the whole set ----------------------------------------------------------------------------------

def generate() -> dict[str, Any]:
    ensure(deployer_only_obligations(), "a deployer-gated obligation binds a role other than role_deployer")
    marks = breakpoints()
    points, practices = graph_codes()
    cases = load_cases()
    variants: list[dict[str, Any]] = []
    for case in cases:
        invariants = profile_invariance(case, marks)
        original = reference(anchored(case["profile"]))
        for variant in invariants:
            # The documented rule must hold in the independent reference engine, for every variant.
            ensure(reference(variant["profile"]) == original,
                   f"irrelevance rule {variant['mutation']} changes the reference decision for {case['key']}: "
                   f"{variant['detail']}")
        variants.extend(invariants)
        variants.extend(text_invariance(case))
        variants.extend(decisive(case, points, practices, marks))
        variants.extend(paraphrase(case))
    for index, variant in enumerate(variants):
        variant["id"] = f"v{index + 1:05d}"
    sources = [{"case": case["key"], "set": case["set"], "name": case["name"], "description": case["description"],
                "profile": case["profile"], "anchored_profile": anchored(case["profile"]),
                "reference": reference(anchored(case["profile"]))} for case in cases]
    return {
        "generator_version": GENERATOR_VERSION, "anchor_date": ANCHOR_DATE,
        "breakpoints": [mark.isoformat() for mark in marks], "annex_iii_points": points,
        "article_5_practices": practices, "sources": sources, "variants": variants,
    }


def canonical_bytes(variant_set: dict[str, Any]) -> bytes:
    """JSON Lines: one header line, one line per source, one line per variant; keys sorted."""
    header = {key: value for key, value in variant_set.items() if key not in ("sources", "variants")}
    lines = [json.dumps(header, sort_keys=True, ensure_ascii=False)]
    lines += [json.dumps(item, sort_keys=True, ensure_ascii=False) for item in variant_set["sources"]]
    lines += [json.dumps(item, sort_keys=True, ensure_ascii=False) for item in variant_set["variants"]]
    return ("\n".join(lines) + "\n").encode("utf-8")


def manifest(variant_set: dict[str, Any]) -> dict[str, Any]:
    variants = variant_set["variants"]
    families = Counter(item["family"] for item in variants)
    mutations = Counter(f"{item['family']}/{item['mutation']}" for item in variants)
    decisive_changed = sum(1 for item in variants if item["family"] == "decisive" and item["reference_changed"])
    return {
        "generator": "scripts/metamorphic_variants.py", "generator_version": variant_set["generator_version"],
        "sha256": hashlib.sha256(canonical_bytes(variant_set)).hexdigest(),
        "variants": len(variants), "sources": len(variant_set["sources"]),
        "families": dict(sorted(families.items())), "mutations": dict(sorted(mutations.items())),
        "decisive_reference_changed": decisive_changed,
        "anchor_date": variant_set["anchor_date"],
        "note": ("The variant set is regenerated deterministically by the generator; this manifest pins its "
                 "count and SHA-256 (of the canonical JSON Lines bytes) before any evaluation run."),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--write", action="store_true", help="write the manifest (count and SHA-256)")
    parser.add_argument("--dump", type=Path, default=None, help="also write the full set as JSON Lines here")
    args = parser.parse_args(argv)
    variant_set = generate()
    info = manifest(variant_set)
    if args.write:
        MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST_PATH.write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.dump:
        args.dump.write_bytes(canonical_bytes(variant_set))
    print(f"Metamorphic variants: {info['variants']} from {info['sources']} source cases; sha256 {info['sha256']}")
    for family, count in info["families"].items():
        print(f"  {family}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
