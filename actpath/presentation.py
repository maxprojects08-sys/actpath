"""Small presentation helpers for verdict labels and conclusion dates."""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from actpath.audit_types import AuditResult


def verdict_for_result(result: AuditResult) -> tuple[str, str, str]:
    categories = " ".join(result.risk_categories).casefold()
    if "prohibited" in categories:
        return "PROHIBITED", "#b91c1c", "#fee2e2"
    if "general-purpose ai model provider" in categories:
        return "GPAI", "#1d4ed8", "#dbeafe"
    if "not high-risk under article 6(3)" in categories:
        return "NOT HIGH-RISK", "#15803d", "#dcfce7"
    if "high-risk" in categories or "high risk" in categories:
        return "HIGH-RISK", "#c2410c", "#ffedd5"
    if "transparency" in categories or result.transparency_obligations:
        return "TRANSPARENCY", "#a16207", "#fef9c3"
    return "MINIMAL", "#15803d", "#dcfce7"


def official_article_url(article: str) -> str | None:
    """Link an article citation to its heading in the EUR-Lex consolidated text."""
    match = re.search(r"\bArticle\s+(\d+)\b", article, re.IGNORECASE)
    if not match:
        return None
    return (
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri="
        f"CELEX%3A02024R1689-20260727#art_{match.group(1)}"
    )


def _date_values(items: list[dict], *keys: str) -> list[date]:
    dates = []
    for item in items:
        for key in keys:
            value = item.get(key)
            if value:
                try:
                    dates.append(date.fromisoformat(value))
                except (TypeError, ValueError):
                    pass
                break
    return dates


def key_application_date(result: AuditResult, today: date | None = None) -> str | None:
    """Show a date attached to the main conclusion, never a retrieval hit or superseded date."""
    categories = " ".join(result.risk_categories).casefold()
    candidates: list[date] = []
    if "prohibited" in categories:
        # Only the practices the screen selected, not practices a text search happened to return.
        prefix = "Potentially prohibited practice selected: "
        selected = {finding[len(prefix):].rstrip(".") for finding in result.findings if finding.startswith(prefix)}
        candidates = _date_values(
            [item for item in result.related_sources
             if item.get("label") == "ProhibitedPractice" and (not selected or item.get("title") in selected)],
            "effective_date",
        )
    elif "high-risk product ai" in categories:
        candidates = _date_values(
            [item for item in result.obligations if item.get("risk_schedule") == "annex_i"],
            "applies_from",
        )
    elif "high-risk ai system" in categories:
        candidates = _date_values(
            [item for item in result.obligations if item.get("risk_schedule") == "annex_iii"],
            "applies_from",
        )
    elif "transparency" in categories or result.transparency_obligations:
        candidates = _date_values(result.transparency_obligations, "applies_from")
    elif "general-purpose ai model provider" in categories:
        candidates = _date_values(
            [item for item in result.obligations if "Article 53" in item.get("article", "")],
            "applies_from",
        )
    if not candidates:
        return None

    selected = min(candidates)
    reference_day = today or date.today()
    formatted = f"{selected.day} {selected.strftime('%B %Y')}"
    if selected > reference_day:
        remaining = (selected - reference_day).days
        return f"Key date: {formatted} · {remaining} days remaining"
    return f"Key date: {formatted} · already in force"


def article_sort_key(item: dict) -> tuple[int, tuple[int, ...], str]:
    """Sort citations numerically (Article 9 before 10 and 26(1) before 26(11))."""
    text = str(item.get("article", ""))
    match = re.search(r"Article\s+(\d+)(?:\(([^)]*)\))?", text, re.IGNORECASE)
    if not match:
        return (10_000, (), text.casefold())
    article_number = int(match.group(1))
    subsection = tuple(int(part) for part in re.findall(r"\d+", match.group(2) or ""))
    return (article_number, subsection, text.casefold())
