"""Metamorphic robustness run over the variant set of ``scripts/metamorphic_variants.py``.

The set is regenerated and must match the committed manifest (count and SHA-256) before anything runs.
Each variant is then screened and compared with its source case:

- ``profile_invariance``: the Relate engine (``run_audit``) on the variant must give the SAME verdict,
  article set and key date as on the source profile (``scripts.run_eval.parity_row`` fields).
- ``text_invariance``: the free text goes through the local intake (``suggest_analysis_facts``); its facts
  become a profile (role taken from the case when the intake leaves it open, as if the user answered the
  role question; as-of date pinned like the source) and are screened by the Relate engine. The verdict must
  not change; the full outcome and the suggested intake facts are reported too.
- ``decisive``: the Relate engine's verdict, article set and key date must EQUAL the reference engine's
  decision stored with the variant at generation time ("decisive change detected").
- ``paraphrase``: the intake must suggest the same Annex III points, Article 5 practices and facts.

Usage: ``python -m scripts.metamorphic_eval [--workers N]``; ``--render-only`` rewrites the Markdown from the
committed JSON without running anything.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from actpath.stats import INTERVAL_NOTE, format_ci, with_ci
from scripts.build_graph import DEFAULT_DATABASE
from scripts.metamorphic_variants import (
    ANCHOR_DATE, IRRELEVANCE_RULES, MANIFEST_PATH, canonical_bytes, generate, manifest, to_profile,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "submission" / "scale_eval"
JSON_PATH = OUT_DIR / "metamorphic.json"
REPORT_PATH = OUT_DIR / "metamorphic.md"

KEY_FACTS = (
    "annex_iii_points", "possible_prohibited_practices", "role", "direct_human_interaction",
    "generates_synthetic_content", "emotion_recognition", "biometric_categorisation", "public_interest_text",
    "uses_gpai_model", "provides_gpai_model", "uses_third_party_gpai_model", "deployer_is_public_body",
    "deployer_is_employer", "used_at_workplace", "profiles_natural_persons", "annex_i_product",
    "exception_task_codes", "exception_no_significant_risk", "exception_no_material_influence",
    "human_final_decision",
)
OUTCOME = ("verdict", "articles", "date")
CHUNK = 60
ENGINE_ERROR = "ENGINE ERROR"

# Written after the single run, from the failures it published. No engine, intake or legal logic was changed.
ANALYSIS: dict[str, str] = {
    "Run history": (
        "The first run attempt stopped before producing any result: the Relate engine raised `ValueError` "
        "(\"No legal schedule is recorded for annex_iii as of 2024-07-12\") on a decisive date variant. The runner "
        "was changed to record such a refusal as an `ENGINE ERROR` outcome (commit dca35d2); the variant set and "
        "its pinned SHA-256 did not change. The numbers above come from the single complete run that followed."
    ),
    "Profile invariance holds everywhere": (
        "No documented irrelevant change (sector, size, Member State in the free-text fields; same-period dates; "
        "deployer-only facts for a provider; Annex III facts under an Article 5 practice) moved the verdict, "
        "an article or the key date. Two documented rules (`deployer_facts_outside_high_risk`, "
        "`deployer_facts_under_article_5`) generated no variant: no source case is a deployer outside the high-risk "
        "branch or a deployer with an Article 5 practice."
    ),
    "Text invariance: one intake bug explains every failure": (
        "Every text-level failure contains the marketing sentence \"The product launched three years ago.\" "
        "(alone, or inside the combined sentences). `actpath/extraction.py` computes "
        "`employment = stems(WORKPLACE_STEMS) or contains((\"hr\",))`, and `contains` is a substring test, so "
        "\"t-hr-ee\" sets the employment signal (the comment above it says \"hr\" must not match \"three\"). With "
        "\"monitor\", \"rank\", \"score\" or similar anywhere in the text, the intake then adds Annex III 4(b) (and, for "
        "\"Emotion monitoring at work\", 1(c) and the Article 5 workplace-emotion practice). The verdict changes when "
        "4(b) is the only point; otherwise only the suggested facts change. Not fixed here (no intake or legal-logic "
        "changes in this task); a whole-word match for \"hr\" would remove the whole group."
    ),
    "Decisive dates before the AI Act was recorded": (
        "Every as-of-date failure is an `ENGINE ERROR` on 2024-07-11 or 2024-07-12, before the first legal "
        "version the graph records as valid (valid from 2024-08-01). The Relate engine refuses to screen a "
        "high-risk profile on those dates, while the reference engine still returns a HIGH-RISK label with no key "
        "date. The refusal is the more cautious behaviour, but the two engines disagree and the API surfaces it as "
        "an error. Every as-of date from 2024-08-01 on matched."
    ),
    "Transparency label for a role that has no Article 50 duty": (
        "Role flipped to deployer for a chatbot or synthetic-content generator, or an emotion-recognition provider "
        "without the Article 5 practice: Article 50(1) and 50(2) bind providers and Article 50(3) binds deployers, "
        "so neither engine lists an Article 50 duty and the article sets agree. The labels differ: the reference "
        "engine says TRANSPARENCY with date 2026-08-02 because a transparency fact is selected, and the Relate "
        "engine says MINIMAL because no transparency duty binds the role. The run_eval parity cases and the "
        "exhaustive parity sweep never combine these facts. The Relate label follows the duties actually listed; "
        "the reference rule would need a role filter to agree."
    ),
    "Article 6(3) exception with an Article 50 duty": (
        "A hiring assistant that chats with candidates and claims the Article 6(3) exception: both engines say "
        "NOT HIGH-RISK with the same articles, but the Relate engine shows the Article 50(1) date (2026-08-02) as "
        "the key date and the reference engine shows none (it only dates a TRANSPARENCY verdict). A "
        "key-date convention gap, not a classification difference."
    ),
    "Key date taken from a retrieval hit": (
        "\"Cross-context social scoring\" mutated to the Article 5(1)(ba) or (bb) practices: same verdict and "
        "articles, but the Relate result shows 2025-02-02 instead of the practice's 2026-12-02. "
        "`actpath.presentation.key_application_date` takes the earliest date of every ProhibitedPractice in "
        "`related_sources`, and hybrid retrieval on the description adds the social-scoring practice node (dated "
        "2025-02-02) there, although its docstring says it never uses a retrieval hit. The same practice "
        "mutation on other descriptions shows 2026-12-02."
    ),
    "Paraphrase: a keyword intake is sensitive to wording": (
        "Filler, reordering and (mostly) voice changes keep every suggested fact. Typos and synonyms are the weak "
        "spot: a misspelt or replaced keyword (\"creditwrothiness\", \"credit standing\", \"deduces\" for "
        "\"infers\", \"external\" for \"third-party\", \"artificial\" for \"synthetic\", \"public body\" for "
        "\"public authority\") drops the Annex III point, the practice or the fact, and the vector fallback "
        "(threshold 0.72) does not recover it on these short descriptions. When the intake misses a fact it "
        "suggests less. The only paraphrases that ADD an Annex III point are typos that create the letters \"hr\" "
        "(\"hriing\", \"shrotlists\", \"thrid-party\", \"thrd-party\"): the same substring bug as above, giving 4(b). "
        "The three voice failures lose a fact carried by the active wording: the narrow-procedural task "
        "(\"is only checked by\"), profiling (\"are profiled by\") and the deployer role (\"AI is used by\" "
        "instead of \"uses AI\"). The user still confirms every fact before screening."
    ),
}


# --- worker -----------------------------------------------------------------------------------------

def _init(cache_retrieval: bool) -> None:
    from scripts.exhaustive_parity import _init_worker

    _init_worker(cache_retrieval)


def _facts(text: str) -> dict[str, Any]:
    from actpath.intake import suggest_analysis_facts

    facts = suggest_analysis_facts(text, DEFAULT_DATABASE)
    picked: dict[str, Any] = {}
    for key in KEY_FACTS:
        value = facts.get(key)
        picked[key] = sorted(value) if isinstance(value, (list, tuple, set)) else value
    return picked


def _screen(profile: Any) -> dict[str, Any]:
    from actpath.audit import run_audit
    from actpath.eval.reference_rules import evaluate
    from scripts.build_graph import DEFAULT_SOURCE
    from scripts.run_eval import parity_row

    try:
        result = run_audit(profile, DEFAULT_DATABASE)
    except ValueError as error:  # the engine refuses the profile: published as an outcome, not hidden
        decision = evaluate(profile, DEFAULT_SOURCE)
        return {"graph": {"verdict": ENGINE_ERROR, "articles": [], "date": None, "error": str(error)},
                "reference": {"verdict": decision.verdict, "articles": sorted(decision.articles),
                              "date": decision.key_date}}
    row = parity_row("variant", profile, result)
    return {"graph": {"verdict": row["graph_verdict"], "articles": row["graph_articles"], "date": row["graph_date"]},
            "reference": {"verdict": row["reference_verdict"], "articles": row["reference_articles"],
                          "date": row["reference_date"]}}


def _run_task(task: dict[str, Any]) -> dict[str, Any]:
    kind = task["kind"]
    if kind == "audit":
        return _screen(to_profile(task["profile"], "Metamorphic variant", task["description"]))
    facts = _facts(task["text"])
    if kind == "intake":
        return {"facts": facts}
    values = {key: value for key, value in facts.items() if value is not None}
    values["role"] = facts.get("role") or task["fallback_role"]
    values.update(task["dates"])
    screened = _screen(to_profile(values, "Metamorphic variant", task["text"]))
    return {"facts": facts, **screened}


def _run_chunk(chunk: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    return [(key, _run_task(task)) for key, task in chunk]


# --- tasks ------------------------------------------------------------------------------------------

def _key(task: dict[str, Any]) -> str:
    return json.dumps(task, sort_keys=True, ensure_ascii=False)


def _text_task(text: str, source: dict[str, Any]) -> dict[str, Any]:
    pinned = source["anchored_profile"]
    dates = {key: pinned[key] for key in ("as_of_date", "as_known_on") if pinned.get(key)}
    return {"kind": "screen_text", "text": text, "fallback_role": source["profile"].get("role", "provider"),
            "dates": dates}


def build_tasks(variant_set: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, str], dict[str, dict[str, str]]]:
    """Unique tasks, the task key of every variant, and the base task keys of every source case."""
    tasks: dict[str, dict[str, Any]] = {}
    sources = {source["case"]: source for source in variant_set["sources"]}

    def register(task: dict[str, Any]) -> str:
        key = _key(task)
        tasks.setdefault(key, task)
        return key

    bases: dict[str, dict[str, str]] = {}
    for case, source in sources.items():
        bases[case] = {
            "audit": register({"kind": "audit", "profile": source["anchored_profile"],
                               "description": source["description"]}),
            "text": register(_text_task(source["description"], source)),
        }
    by_variant: dict[str, str] = {}
    for variant in variant_set["variants"]:
        source = sources[variant["case"]]
        if variant["family"] in ("profile_invariance", "decisive"):
            task = {"kind": "audit", "profile": variant["profile"], "description": variant["description"]}
        elif variant["family"] == "text_invariance":
            task = _text_task(variant["text"], source)
        else:
            task = {"kind": "intake", "text": variant["text"]}
        by_variant[variant["id"]] = register(task)
    return tasks, by_variant, bases


def execute(tasks: dict[str, dict[str, Any]], workers: int, cache_retrieval: bool) -> dict[str, dict[str, Any]]:
    from actpath.audit import run_audit

    run_audit(to_profile({}, "warm-up", "warm-up"), DEFAULT_DATABASE)  # build/validate the store before spawning
    items = list(tasks.items())
    items.sort(key=lambda item: item[1]["kind"])  # interleave cost classes evenly across chunks
    chunks = [items[index::max(1, len(items) // CHUNK)] for index in range(max(1, len(items) // CHUNK))]
    results: dict[str, dict[str, Any]] = {}
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context, initializer=_init,
                             initargs=(cache_retrieval,)) as pool:
        for part in pool.map(_run_chunk, chunks):
            results.update(part)
    return results


# --- comparison -------------------------------------------------------------------------------------

def _diff_facts(base: dict[str, Any], variant: dict[str, Any]) -> dict[str, list[Any]]:
    return {key: [base.get(key), variant.get(key)] for key in KEY_FACTS if base.get(key) != variant.get(key)}


def _diff_outcome(base: dict[str, Any], variant: dict[str, Any]) -> dict[str, Any]:
    diff: dict[str, Any] = {}
    for field in OUTCOME:
        if base[field] != variant[field]:
            if field == "articles":
                diff["articles"] = {"lost": sorted(set(base["articles"]) - set(variant["articles"])),
                                    "gained": sorted(set(variant["articles"]) - set(base["articles"]))}
            else:
                diff[field] = [base[field], variant[field]]
    return diff


def evaluate_variant(variant: dict[str, Any], result: dict[str, Any], base: dict[str, dict[str, Any]]) -> dict[str, Any]:
    family = variant["family"]
    row: dict[str, Any] = {"id": variant["id"], "case": variant["case"], "family": family,
                           "mutation": variant["mutation"], "detail": variant["detail"]}
    if family == "profile_invariance":
        diff = _diff_outcome(base["audit"]["graph"], result["graph"])
        row.update(ok=not diff, verdict_ok="verdict" not in diff, diff=diff,
                   reference_ok=result["reference"] == base["audit"]["reference"])
    elif family == "decisive":
        expected = variant["expected"]
        diff = _diff_outcome(expected, result["graph"])
        row.update(ok=not diff, verdict_ok="verdict" not in diff, diff=diff,
                   reference_changed=variant["reference_changed"],
                   reference_reproduced=result["reference"] == expected,
                   expected=expected, graph=result["graph"])
    elif family == "text_invariance":
        diff = _diff_outcome(base["text"]["graph"], result["graph"])
        facts = _diff_facts(base["text"]["facts"], result["facts"])
        row.update(ok="verdict" not in diff, outcome_ok=not diff, facts_ok=not facts, diff=diff, facts_diff=facts)
    else:
        facts = _diff_facts(base["text"]["facts"], result["facts"])
        row.update(ok=not facts, facts_diff=facts,
                   points_ok="annex_iii_points" not in facts,
                   practices_ok="possible_prohibited_practices" not in facts)
    if "error" in result.get("graph", {}):
        row["engine_error"] = result["graph"]["error"]
    if not row["ok"] or not row.get("outcome_ok", True) or not row.get("facts_ok", True):
        row["input"] = variant.get("text") or variant.get("description")
        if family in ("profile_invariance", "decisive"):
            row["profile"] = variant["profile"]
    return row


def _rate(rows: list[dict[str, Any]], field: str = "ok") -> dict[str, Any]:
    passed = sum(1 for row in rows if row[field])
    total = len(rows)
    return {"passed": passed, "total": total, "ci": format_ci(passed, total) if total else None,
            "text": with_ci(passed, total) if total else "0/0"}


def _per_mutation(rows: list[dict[str, Any]], *fields: str) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["mutation"]].append(row)
    return {mutation: {field: _rate(items, field) for field in fields} for mutation, items in sorted(grouped.items())}


def _signature(row: dict[str, Any]) -> str:
    parts = []
    for field, value in row.get("diff", {}).items():
        if field == "articles":
            parts.append(f"articles lost {value['lost'] or '-'} gained {value['gained'] or '-'}")
        else:
            parts.append(f"{field} {value[0]} -> {value[1]}")
    for fact, (before, after) in row.get("facts_diff", {}).items():
        parts.append(f"{fact}: {before} -> {after}")
    return "; ".join(parts)


def failure_groups(rows: list[dict[str, Any]], check: str = "ok") -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if not row[check]:
            groups[(row["family"], row["mutation"], _signature(row))].append(row)
    ordered = sorted(groups.items(), key=lambda item: (item[0][0], -len(item[1]), item[0][1], item[0][2]))
    return [{"family": family, "mutation": mutation, "change": change, "count": len(members),
             "cases": sorted({member["case"] for member in members}),
             "examples": [{"id": m["id"], "case": m["case"], "detail": m["detail"], "input": m.get("input")}
                          for m in members[:3]]}
            for (family, mutation, change), members in ordered]


def summarise(rows: list[dict[str, Any]], info: dict[str, Any], seconds: float, workers: int,
              tasks: int, cache_retrieval: bool) -> dict[str, Any]:
    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_family[row["family"]].append(row)
    profile, text = by_family["profile_invariance"], by_family["text_invariance"]
    decisive, para = by_family["decisive"], by_family["paraphrase"]
    changed = [row for row in decisive if row["reference_changed"]]
    unchanged = [row for row in decisive if not row["reference_changed"]]
    invariances = profile + text
    failures = [row for row in rows if not row["ok"] or not row.get("outcome_ok", True) or not row.get("facts_ok", True)]
    return {
        "variant_set": {"sha256": info["sha256"], "variants": info["variants"], "sources": info["sources"],
                        "manifest": str(MANIFEST_PATH.relative_to(ROOT)), "anchor_date": ANCHOR_DATE},
        "headline": {
            "invariances_respected": _rate(invariances),
            "decisive_changes_detected": _rate(changed),
            "intake_paraphrase_invariance": _rate(para),
        },
        "profile_invariance": {"outcome": _rate(profile), "verdict": _rate(profile, "verdict_ok"),
                               "reference_unchanged": _rate(profile, "reference_ok"),
                               "per_mutation": _per_mutation(profile, "ok", "verdict_ok")},
        "text_invariance": {"verdict": _rate(text), "outcome": _rate(text, "outcome_ok"),
                            "intake_facts": _rate(text, "facts_ok"),
                            "per_mutation": _per_mutation(text, "ok", "outcome_ok", "facts_ok")},
        "decisive": {"reference_changed": _rate(changed), "reference_unchanged": _rate(unchanged),
                     "all": _rate(decisive), "verdict_all": _rate(decisive, "verdict_ok"),
                     "reference_reproduced": _rate(decisive, "reference_reproduced"),
                     "per_mutation": _per_mutation(decisive, "ok"),
                     "per_mutation_reference_changed": _per_mutation(changed, "ok")},
        "paraphrase": {"intake_facts": _rate(para), "annex_iii_points": _rate(para, "points_ok"),
                       "article_5_practices": _rate(para, "practices_ok"),
                       "per_mutation": _per_mutation(para, "ok", "points_ok", "practices_ok")},
        "irrelevance_rules": IRRELEVANCE_RULES,
        "run": {"workers": workers, "unique_tasks": tasks, "seconds": round(seconds, 1),
                "retrieval_cached_per_worker": cache_retrieval},
        "failure_groups": {
            "profile_invariance": failure_groups(profile),
            "text_invariance_verdict": failure_groups(text),
            "text_invariance_outcome": failure_groups(text, "outcome_ok"),
            "text_invariance_intake_facts": failure_groups(text, "facts_ok"),
            "decisive": failure_groups(decisive),
            "paraphrase": failure_groups(para),
        },
        "failures": failures,
    }


def run(workers: int, cache_retrieval: bool = True) -> dict[str, Any]:
    variant_set = generate()
    info = manifest(variant_set)
    pinned = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if (info["sha256"], info["variants"]) != (pinned["sha256"], pinned["variants"]):
        raise SystemExit(f"variant set {info['sha256']} ({info['variants']}) does not match the committed manifest "
                         f"{pinned['sha256']} ({pinned['variants']}); regenerate and commit the manifest first")
    assert canonical_bytes(variant_set)  # the hashed bytes are the set that runs
    tasks, by_variant, bases = build_tasks(variant_set)
    started = time.perf_counter()
    results = execute(tasks, workers, cache_retrieval)
    seconds = time.perf_counter() - started
    base = {case: {kind: results[key] for kind, key in keys.items()} for case, keys in bases.items()}
    rows = [evaluate_variant(variant, results[by_variant[variant["id"]]], base[variant["case"]])
            for variant in variant_set["variants"]]
    summary = summarise(rows, info, seconds, workers, len(tasks), cache_retrieval)
    summary["sources"] = [{"case": source["case"], "set": source["set"], "name": source["name"],
                           "graph": base[source["case"]]["audit"]["graph"],
                           "intake_verdict": base[source["case"]]["text"]["graph"]["verdict"],
                           "intake_facts": base[source["case"]]["text"]["facts"]}
                          for source in variant_set["sources"]]
    return summary


# --- report -----------------------------------------------------------------------------------------

def _table(per_mutation: dict[str, dict[str, Any]], columns: list[tuple[str, str]]) -> list[str]:
    lines = ["| Mutation | " + " | ".join(title for _, title in columns) + " |",
             "|---|" + "---:|" * len(columns)]
    for mutation, rates in per_mutation.items():
        lines.append(f"| {mutation} | " + " | ".join(rates[field]["text"] for field, _ in columns) + " |")
    return lines


def _groups(groups: list[dict[str, Any]], limit: int | None = None) -> list[str]:
    if not groups:
        return ["None.", ""]
    lines = ["| Variants | Mutation | What changed | Cases | Example |", "|---:|---|---|---|---|"]
    for group in groups[:limit]:
        example = group["examples"][0]
        shown = (example.get("input") or "").replace("|", "\\|")
        lines.append(f"| {group['count']} | {group['mutation']} | {group['change'].replace('|', '/')} | "
                     f"{', '.join(group['cases'][:6])}{' ...' if len(group['cases']) > 6 else ''} | "
                     f"`{example['id']}` {example['detail']}: {shown[:140]} |")
    if limit is not None and len(groups) > limit:
        lines.append(f"| ... | | {len(groups) - limit} more groups in the JSON | | |")
    return [*lines, ""]


def render_report(summary: dict[str, Any]) -> str:
    head, vs = summary["headline"], summary["variant_set"]
    profile, text = summary["profile_invariance"], summary["text_invariance"]
    decisive, para = summary["decisive"], summary["paraphrase"]
    groups = summary["failure_groups"]
    lines = [
        "# Metamorphic robustness at scale", "",
        f"- **{head['invariances_respected']['text']} invariances respected** (irrelevant profile facts and "
        "irrelevant sentences: the Relate engine's verdict must not change).",
        f"- **{head['decisive_changes_detected']['text']} decisive changes detected** (one decisive fact "
        "changed and the reference engine's decision changed; the Relate engine's verdict, exact article set and "
        "key date equal the independent reference engine's).",
        f"- **{head['intake_paraphrase_invariance']['text']} intake paraphrase invariance** (the free-text intake "
        "suggests the same Annex III points, Article 5 practices and facts for a rewritten description).", "",
        "Generated by `python -m scripts.metamorphic_eval`. Legal information, not legal advice. " + INTERVAL_NOTE,
        "", "## Protocol", "",
        f"- Variant set: {vs['variants']} variants of {vs['sources']} source cases (the 30 cases of "
        "`python -m scripts.run_eval` in `tests/eval_traps.json` and the 15 cases of `tests/golden_cases.json`), "
        "generated by `scripts/metamorphic_variants.py` from fixed templates, tables and seeded combinatorics. "
        "No LLM is used.",
        f"- The count and SHA-256 (`{vs['sha256']}`) were committed in `{vs['manifest']}` before the run; the "
        "run regenerates the set and refuses to start if either differs.",
        f"- Profile-level sources are pinned to an explicit as-of date ({vs['anchor_date']} when the case has "
        "none) so the set and the expectations do not depend on the day of the run.",
        "- Expected decisions for decisive changes come from `actpath/eval/reference_rules.py` (pure Python over "
        "`data/ai_act.json`), computed at generation time and stored in the set; never from Relate.",
        "- Comparison fields are those of `scripts.run_eval.parity_row`: verdict label, exact article set and "
        "key application date.",
        f"- Run: {summary['run']['workers']} worker processes, {summary['run']['unique_tasks']} unique screens, "
        f"{summary['run']['seconds']} s; read-only Relate connection kept open per worker and hybrid retrieval "
        "cached per query text (it only adds related sources).", "",
        "## 1. Irrelevant details (the verdict must not change)", "",
        "### Profile level", "",
        f"Relate engine, verdict + article set + key date unchanged: **{profile['outcome']['text']}** "
        f"(verdict alone {profile['verdict']['text']}). Reference engine unchanged on the same variants: "
        f"{profile['reference_unchanged']['text']} (checked at generation for every variant: a rule that changed "
        "the reference decision would stop the generator).", "",
        *_table(profile["per_mutation"], [("ok", "Outcome unchanged"), ("verdict_ok", "Verdict unchanged")]), "",
        "Why each change is irrelevant (checked in `actpath/graph_audit.py`, `actpath/audit.py` and "
        "`actpath/eval/reference_rules.py`):", "",
        *[f"- `{rule}`: {reason}" for rule, reason in summary["irrelevance_rules"].items()], "",
        "### Text level", "",
        f"Free text through the local intake, then the Relate engine: verdict unchanged **{text['verdict']['text']}**; "
        f"verdict + articles + date unchanged {text['outcome']['text']}; every suggested intake fact unchanged "
        f"{text['intake_facts']['text']}. The role comes from the case when the intake leaves it open (as if the "
        "user answered the role question); no other question is answered.", "",
        *_table(text["per_mutation"], [("ok", "Verdict"), ("outcome_ok", "Verdict + articles + date"),
                                       ("facts_ok", "Intake facts")]), "",
        "## 2. Decisive fact changed (the verdict must change the way the law says)", "",
        f"Reference decision changed by the mutation: **{decisive['reference_changed']['text']}** matched by the "
        f"Relate engine. Mutations that did not change the reference decision for that case (for example a "
        f"public-body flip for a provider): {decisive['reference_unchanged']['text']} matched. All decisive "
        f"mutations: {decisive['all']['text']}. The reference engine re-run at evaluation time reproduced the "
        f"stored expectation in {decisive['reference_reproduced']['text']}.", "",
        *_table(decisive["per_mutation"], [("ok", "Relate = reference (all)")]), "",
        "Only the mutations that changed the reference decision:", "",
        *_table(decisive["per_mutation_reference_changed"], [("ok", "Relate = reference")]), "",
        "## 3. Paraphrase of the free text (intake invariance)", "",
        f"Every suggested fact unchanged: **{para['intake_facts']['text']}**; Annex III points unchanged "
        f"{para['annex_iii_points']['text']}; Article 5 practices unchanged {para['article_5_practices']['text']}.",
        "",
        *_table(para["per_mutation"], [("ok", "All facts"), ("points_ok", "Annex III points"),
                                       ("practices_ok", "Article 5 practices")]), "",
        "## Failures, grouped", "",
        f"Every failing variant is listed in `{JSON_PATH.relative_to(ROOT)}` (`failures`); groups share the "
        "mutation type and exactly the same change.", "",
        "### Profile invariance", "", *_groups(groups["profile_invariance"]),
        "### Text invariance: verdict", "", *_groups(groups["text_invariance_verdict"]),
        "### Text invariance: articles or date (verdict unchanged or changed)", "",
        *_groups(groups["text_invariance_outcome"], 40),
        "### Text invariance: intake facts", "", *_groups(groups["text_invariance_intake_facts"], 40),
        "### Decisive changes", "", *_groups(groups["decisive"]),
        "### Paraphrase", "", *_groups(groups["paraphrase"], 60),
    ]
    if ANALYSIS:
        lines += ["## Analysis", "", *[f"- **{topic}.** {text_}" for topic, text_ in ANALYSIS.items()], ""]
    return "\n".join(lines)


def write_outputs(summary: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    head = json.dumps({key: value for key, value in summary.items() if key != "failures"}, indent=1,
                      ensure_ascii=False)
    rows = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in summary["failures"])
    body = head[:-2] + ',\n "failures": [' + (f"\n{rows}\n ]" if rows else "]") + "\n}\n"
    json.loads(body)
    JSON_PATH.write_text(body, encoding="utf-8")
    REPORT_PATH.write_text(render_report(summary), encoding="utf-8")


def headline_line(summary: dict[str, Any]) -> str:
    head = summary["headline"]
    return (f"Metamorphic: {head['invariances_respected']['text']} invariances respected; "
            f"{head['decisive_changes_detected']['text']} decisive changes detected; "
            f"{head['intake_paraphrase_invariance']['text']} intake paraphrase invariance")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--no-retrieval-cache", action="store_true")
    parser.add_argument("--render-only", action="store_true", help="rewrite the Markdown from the committed JSON")
    args = parser.parse_args(argv)
    if args.render_only:
        summary = json.loads(JSON_PATH.read_text(encoding="utf-8"))
        REPORT_PATH.write_text(render_report(summary), encoding="utf-8")
    else:
        summary = run(max(1, args.workers), cache_retrieval=not args.no_retrieval_cache)
        write_outputs(summary)
    print(headline_line(summary))
    counts = Counter(row["family"] for row in summary["failures"])
    print("failing variants per family:", dict(sorted(counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
