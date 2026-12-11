"""Run the authored 30-case evaluation against ActPath and a keyword baseline."""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.eval.baseline import load_legal_nodes, predict
from actpath.eval.reference_rules import evaluate as evaluate_reference
from actpath.presentation import key_application_date, verdict_for_result
from actpath.stats import INTERVAL_NOTE, format_ci, with_ci
from scripts.build_graph import DEFAULT_DATABASE, DEFAULT_SOURCE, create_database

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests" / "eval_traps.json"
REPORT_PATH = ROOT / "submission" / "eval_results.md"
EXHAUSTIVE_PATH = ROOT / "submission" / "exhaustive_parity.json"
TEMPORAL_PATH = ROOT / "submission" / "temporal_eval.json"


def _article_number(value: str) -> tuple[int, tuple[int, ...]]:
    match = re.search(r"Article\s+(\d+)(?:\(([^)]*)\))?", value, re.IGNORECASE)
    if not match:
        return (10_000, ())
    return int(match.group(1)), tuple(int(part) for part in re.findall(r"\d+", match.group(2) or ""))


def _verdict(result: Any) -> str:
    label = verdict_for_result(result)[0]
    return "NOT HIGH-RISK" if label == "NOT HIGH-RISK" else label


def _profile(case: dict[str, Any]) -> AuditProfile:
    values = dict(case["profile"])
    for key in ("annex_iii_points", "annex_iii_areas", "possible_prohibited_practices", "exception_task_codes"):
        if key in values:
            values[key] = tuple(values[key])
    return AuditProfile(case["name"], case["description"], case["description"], **values)


def _actual_articles(result: Any) -> set[str]:
    # Article assertions are obligations; Article 53(1)(b) informational notes are
    # assessed separately and must not be mistaken for an Article 53 provider duty.
    items = [*result.obligations, *result.transparency_obligations]
    return {str(item.get("article", "")) for item in items if item.get("article")}


@lru_cache(maxsize=4)
def _prohibition_codes(source: Path, stamp: tuple[int, int]) -> dict[str, str]:
    """ProhibitedPractice id -> intake code, read once per source file version."""
    legal_data = json.loads(source.read_text(encoding="utf-8"))
    return {node["id"]: node.get("intake_code") for node in legal_data["nodes"]
            if node.get("label") == "ProhibitedPractice"}


def _all_conclusion_articles(result: Any, profile: AuditProfile) -> set[str]:
    articles = _actual_articles(result)
    stat = DEFAULT_SOURCE.stat()
    practices = _prohibition_codes(DEFAULT_SOURCE, (stat.st_mtime_ns, stat.st_size))
    expected_prohibition_ids = {
        node_id for node_id, code in practices.items() if code in profile.possible_prohibited_practices
    }
    selected_prohibitions = {
        item["id"] for item in result.related_sources
        if item.get("id") in expected_prohibition_ids
    }
    articles.update(str(item.get("article", "")) for item in result.related_sources if item.get("id") in selected_prohibitions)
    if profile.uses_gpai_model or profile.uses_third_party_gpai_model:
        articles.update(str(item.get("article", "")) for item in result.related_sources
                        if item.get("id") == "gpai_downstream_information_right" and item.get("article"))
    return articles


def _article_assertions(case: dict[str, Any], result: Any) -> bool:
    articles = _actual_articles(result) | {
        str(item.get("article", "")) for item in result.related_sources if item.get("article")
    }
    obligation_articles = _actual_articles(result)
    required = case.get("required_articles", [])
    forbidden = case.get("forbidden_articles", [])
    return all(any(expected in actual for actual in articles) for expected in required) and not any(
        any(forbidden_article in actual for actual in obligation_articles) for forbidden_article in forbidden
    )


def _path_nodes(result: Any) -> list[dict[str, Any]]:
    return [node for path in result.paths for node in path.get("nodes", [])]


def _proof_claims(result: Any, expected_date: str | None) -> tuple[int, int, list[str]]:
    """Count displayed conclusion, obligation, and date claims backed by cited paths."""
    nodes = _path_nodes(result)
    ids = {str(node.get("id", "")) for node in nodes}
    types = {str(node.get("type", "")) for node in nodes}
    articles = {str(node.get("article", "")) for node in nodes}
    categories = " ".join(result.risk_categories).casefold()
    claims: list[tuple[str, bool]] = []
    if "prohibited" in categories:
        claims.append(("prohibited verdict", "ProhibitedPractice" in types))
    elif "general-purpose ai model provider" in categories:
        claims.append(("GPAI verdict", "ModelCategory" in types))
    elif "not high-risk under article 6(3)" in categories:
        claims.append(("Article 6(3) verdict", "Exception" in types and "AnnexIIIPoint" in types))
    elif "high-risk" in categories:
        claims.append(("high-risk verdict", "RiskCategory" in types and any(
            node.get("id") in {"high_risk_annex_iii", "high_risk_annex_i"} for node in nodes
        )))
    elif "transparency" in categories or result.transparency_obligations:
        claims.append(("transparency verdict", bool(result.transparency_obligations) and "Obligation" in types))
    else:
        claims.append(("minimal verdict", "ai_literacy" in ids or "Obligation" in types))
    for item in [*result.obligations, *result.transparency_obligations]:
        obligation_id = str(item.get("obligation_id", item.get("id", "")))
        claims.append((f"{obligation_id} obligation", obligation_id in ids))
        article = str(item.get("article", ""))
        claims.append((f"{article} article", any(article in value or value in article for value in articles if value)))
        applicable = item.get("applies_from")
        if applicable:
            claims.append((f"{obligation_id} application date", any(
                node.get("type") == "ApplicationDate" and node.get("effective_date") == applicable
                for node in nodes
            )))
    if expected_date:
        claims.append(("key application date", any(
            node.get("type") == "ApplicationDate" and node.get("effective_date") == expected_date
            for node in nodes
        )))
    failed = [name for name, supported in claims if not supported]
    return len(claims) - len(failed), len(claims), failed


def graph_key_date(result: Any) -> str | None:
    """ISO form of the key application date shown for the main conclusion."""
    key_date = key_application_date(result, today=date(2026, 7, 28))
    match = re.search(r"(\d{1,2}) ([A-Za-z]+) (\d{4})", key_date or "")
    if not match:
        return None
    return datetime.strptime(f"{match.group(1)} {match.group(2)} {match.group(3)}", "%d %B %Y").date().isoformat()


def parity_row(name: str, profile: AuditProfile, result: Any) -> dict[str, Any]:
    """Compare one graph (Cypher) result with the independent Python reference engine."""
    graph_verdict = _verdict(result)
    graph_articles = _all_conclusion_articles(result, profile)
    graph_date = graph_key_date(result)
    reference = evaluate_reference(profile, DEFAULT_SOURCE)
    return {
        "case": name, "verdict_ok": graph_verdict == reference.verdict,
        "articles_ok": graph_articles == set(reference.articles), "date_ok": graph_date == reference.key_date,
        "graph_verdict": graph_verdict, "reference_verdict": reference.verdict,
        "graph_articles": sorted(graph_articles), "reference_articles": sorted(reference.articles),
        "graph_date": graph_date, "reference_date": reference.key_date,
    }


def _case_result(case: dict[str, Any], database: Path) -> tuple[dict[str, Any], Any]:
    result = run_audit(_profile(case), database)
    return {"verdict": _verdict(result), "date": graph_key_date(result),
            "articles_ok": _article_assertions(case, result)}, result


def _rate(correct: int, total: int) -> str:
    rate = f"{(100 * correct / total if total else 0):.1f}% ({correct}/{total})"
    return f"{rate}, {format_ci(correct, total)}" if total else rate


def _evaluate(cases: list[dict[str, Any]], database: Path) -> tuple[str, dict[str, Any]]:
    if not database.exists():
        create_database(DEFAULT_SOURCE, database)
    nodes = load_legal_nodes(DEFAULT_SOURCE)
    rows: list[dict[str, Any]] = []
    parity_rows: list[dict[str, Any]] = []
    graph_proofs = graph_claims = traps_fallen = 0
    for case in cases:
        actual, result = _case_result(case, database)
        expected_verdict = case["expected_verdict"]
        expected_date = case.get("expected_date")
        parity_rows.append(parity_row(case["name"], _profile(case), result))
        proof_count, proof_total, failures = _proof_claims(result, expected_date)
        graph_proofs += proof_count
        graph_claims += proof_total
        verdict_ok = actual["verdict"] == expected_verdict
        articles_ok = actual["articles_ok"]
        date_ok = actual["date"] == expected_date
        trap_fell = bool(case.get("trap")) and not (verdict_ok and articles_ok and date_ok)
        traps_fallen += int(trap_fell)
        rows.append({"case": case["name"], "verdict_ok": verdict_ok, "articles_ok": articles_ok,
                     "date_ok": date_ok, "proof_failures": failures, "trap_fell": trap_fell})

    golden_cases = json.loads((ROOT / "tests" / "golden_cases.json").read_text(encoding="utf-8"))
    for golden in golden_cases:
        case = dict(golden)
        case["description"] = golden.get("description", golden["name"])
        parity_rows.append(parity_row(case["name"], _profile(case), run_audit(_profile(case), database)))
    actpath_correct = sum(row["verdict_ok"] and row["articles_ok"] and row["date_ok"] for row in rows)

    baseline_verdict = baseline_articles = 0
    for case in cases:
        guess = predict(case["description"], nodes)
        baseline_verdict += int(guess["verdict"] == case["expected_verdict"])
        expected = case.get("required_articles", [])
        baseline_articles += int(all(any(expected_article in hit for hit in guess["articles"]) for expected_article in expected))
    metrics = {
        "cases": len(cases), "actpath_correct": actpath_correct, "traps": sum(bool(c.get("trap")) for c in cases),
        "traps_fallen": traps_fallen, "graph_proof_percent": 100 * graph_proofs / graph_claims if graph_claims else 0,
        "graph_proofs": graph_proofs, "graph_claims": graph_claims,
        "baseline_verdict_correct": baseline_verdict, "baseline_article_assertions_correct": baseline_articles,
        "rows": rows, "parity_rows": parity_rows,
    }
    return _render_report(metrics), metrics


def _exhaustive_lines() -> list[str]:
    """Quote the committed output of scripts.exhaustive_parity (it takes minutes, so it is not rerun here)."""
    if not EXHAUSTIVE_PATH.exists():
        return []
    data = json.loads(EXHAUSTIVE_PATH.read_text(encoding="utf-8"))
    return [
        f"Exhaustive parity: {data['matching']}/{data['profiles']} profiles matching (every valid combination of "
        "Annex III point, Article 5 practice, role, public body, profiling, Article 6(3) exception and four as-of "
        "dates; no interval, because this enumerates the whole defined input space rather than sampling it). "
        "Generated by `python -m scripts.exhaustive_parity`; details in `submission/exhaustive_parity.md`.", "",
    ]


def _temporal_lines() -> list[str]:
    """Quote the committed output of scripts.temporal_eval (810 screenings, so it is not rerun here)."""
    if not TEMPORAL_PATH.exists():
        return []
    data = json.loads(TEMPORAL_PATH.read_text(encoding="utf-8"))
    return [
        f"Temporal evaluation: {data['pairs_matching']}/{data['pairs']} case-date pairs matching ({data['cases']} cases "
        f"on {len(data['as_of_dates'])} as-of dates, each with the law as known on that date, before and after the "
        f"Digital Omnibus; {data['runs_matching']}/{data['runs']} runs). The duties active on each date in the Relate "
        "engine equal those the independent reference engine dates from the law in force that day. No interval: the "
        "pairs reuse the same authored cases, so they are not independent samples. Generated by "
        "`python -m scripts.temporal_eval`; details in `submission/temporal_eval.md`.", "",
    ]


def _render_report(metrics: dict[str, Any]) -> str:
    cases = metrics["cases"]
    return "\n".join([
        "# Evaluation results", "", "Evaluation cases were authored by the ActPath project author.",
        "The keyword baseline searches legal JSON text only; it has no graph traversal or date logic.",
        "This script runs no LLM. Answers collected by hand from general-purpose models (tools off) are scored separately in `submission/llm_baseline.md`.", "",
        "| System | Verdict correctness | Article assertions | Exact application date | Traps fallen | Claims with graph proof |",
        "|---|---:|---:|---:|---:|---:|",
        f"| ActPath (Relate) | {_rate(metrics['actpath_correct'], cases)} | {_rate(sum(r['articles_ok'] for r in metrics['rows']), cases)} | {_rate(sum(r['date_ok'] for r in metrics['rows']), cases)} | {with_ci(metrics['traps_fallen'], metrics['traps'])} | {_rate(metrics['graph_proofs'], metrics['graph_claims'])} |",
        f"| Keyword JSON baseline | {_rate(metrics['baseline_verdict_correct'], cases)} | {_rate(metrics['baseline_article_assertions_correct'], cases)} | {_rate(0, cases)} | n/a | {_rate(0, cases)} |", "",
        INTERVAL_NOTE, "",
        "## Independent rule-engine parity", "",
        "The pure-Python reference engine reads `data/ai_act.json` directly and does not import Relate or execute Cypher. It is compared with graph outputs on the 30 evaluation profiles and the 15 golden profiles.", "",
        f"Parity: {_rate(sum(r['verdict_ok'] and r['articles_ok'] and r['date_ok'] for r in metrics['parity_rows']), len(metrics['parity_rows']))} across all verdict, article-set, and date comparisons.", "",
        *_exhaustive_lines(),
        *_temporal_lines(),
        "| Case | Verdict | Exact articles | Exact date | Discrepancy details |", "|---|---:|---:|---:|---|",
        *[f"| {r['case']} | {'pass' if r['verdict_ok'] else 'FAIL'} | {'pass' if r['articles_ok'] else 'FAIL'} | {'pass' if r['date_ok'] else 'FAIL'} | {('articles: graph=' + ', '.join(r['graph_articles']) + '; rules=' + ', '.join(r['reference_articles']) if not r['articles_ok'] else '') + ('; dates: graph=' + str(r['graph_date']) + '; rules=' + str(r['reference_date']) if not r['date_ok'] else '') or 'none'} |" for r in metrics["parity_rows"]], "",
        "## Per-case ActPath checks", "", "| Case | Verdict | Article assertions | Date | Graph proof gaps | Trap |",
        "|---|---:|---:|---:|---:|---:|",
        *[f"| {r['case']} | {'pass' if r['verdict_ok'] else 'FAIL'} | {'pass' if r['articles_ok'] else 'FAIL'} | {'pass' if r['date_ok'] else 'FAIL'} | {', '.join(r['proof_failures']) or 'none'} | {'FELL' if r['trap_fell'] else '—'} |" for r in metrics["rows"]],
        "",
    ])


def main() -> int:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    report, metrics = _evaluate(cases, DEFAULT_DATABASE)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)
    return 0 if metrics["actpath_correct"] >= 29 and metrics["traps_fallen"] == 0 and metrics["graph_proof_percent"] == 100 else 1


if __name__ == "__main__":
    raise SystemExit(main())
