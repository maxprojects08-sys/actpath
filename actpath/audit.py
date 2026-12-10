"""Graph-query driven EU AI Act screening with traceable legal evidence."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from actpath.audit_types import AuditProfile, AuditResult
from actpath.evidence import bind_and_verify_evidence
from actpath.graph_audit import graph_audit
from actpath.presentation import article_sort_key, official_article_url
from actpath.retrieval import DEFAULT_DATABASE, retrieve_legal_nodes, transition_sources
from scripts.build_graph import DEFAULT_SOURCE, database_matches_source, rebuild_canonical


def _file_stamp(path: Path) -> tuple[str, int, int]:
    try:
        info = path.stat()
    except OSError:
        return str(path), -1, -1
    return str(path), info.st_mtime_ns, info.st_size


@lru_cache(maxsize=16)
def _cached_matches_source(
    source_stamp: tuple[str, int, int], database_stamp: tuple[str, int, int]
) -> bool:
    return database_matches_source(Path(source_stamp[0]), Path(database_stamp[0]))


def run_audit(profile: AuditProfile, database: Path = DEFAULT_DATABASE, *,
              as_of_date: date | str | None = None,
              as_known_on: date | str | None = None) -> AuditResult:
    """Pass selected facts as Cypher parameters and derive conclusions from Relate paths."""
    database = Path(database)
    is_canonical_database = database.resolve() == DEFAULT_DATABASE.resolve()
    missing = not database.is_file()
    stale = is_canonical_database and not missing and not _cached_matches_source(
        _file_stamp(DEFAULT_SOURCE), _file_stamp(database)
    )
    if missing or stale:
        if is_canonical_database:
            rebuild_canonical(DEFAULT_SOURCE, database)
        else:
            raise FileNotFoundError(
                f"Relate database not found: {database}. Build it with `python scripts/build_graph.py` first."
            )
    as_of = _coerce_day(as_of_date or profile.as_of_date) or date.today()
    known_on = _coerce_day(as_known_on or profile.as_known_on) or as_of
    query_runs: list[dict] = []
    graph = graph_audit(profile, database, as_of_date=as_of, as_known_on=known_on, query_runs=query_runs)
    result = AuditResult(
        system_name=profile.system_name.strip() or "Unnamed AI system",
        screening_status="Urgent legal review recommended" if graph["prohibitions"] else "Screening complete — verify with a qualified reviewer",
        paths=graph["paths"],
        as_of_date=as_of.isoformat(),
        as_known_on=known_on.isoformat(),
        application_versions=graph.get("application_versions", []),
        date_impacts=graph.get("date_impacts", []),
        query_runs=query_runs,
    )
    result.assumptions.append(
        "Classification is returned by Cypher paths over the legal graph and facts supplied by the user; it does not independently verify the deployment context."
    )
    result.findings.extend(item["message"] for item in graph.get("date_impacts", []))

    if graph["prohibitions"]:
        result.risk_categories.append("Potentially prohibited practice — Article 5")
        result.findings.extend(f"Potentially prohibited practice selected: {item['title']}." for item in graph["prohibitions"])
        result.related_sources.extend(graph["prohibitions"])

    if not graph["prohibitions"]:
        high_risk_rows = [item for item in graph["risks"] if item["is_high_risk"]]
        if any(item["risk_id"] == "high_risk_annex_iii" for item in high_risk_rows):
            result.risk_categories.append("Potential high-risk AI system — Article 6(2) and Annex III")
            result.findings.append("The selected Annex III point(s) returned a high-risk path. Verify intended purpose and facts before relying on this screening.")
            if profile.profiles_natural_persons:
                result.findings.append("The system profiles natural persons, which remains high-risk under the Article 6(3) profiling rule.")
        if any(item["risk_id"] == "high_risk_annex_iii" and not item["is_high_risk"] for item in graph["risks"]):
            result.findings.append("The supplied facts meet an Article 6(3) exception condition. The provider must document the assessment and register the system before placing it on the market or putting it into service.")
        if any(item["risk_id"] == "high_risk_annex_i" for item in graph["risks"]):
            result.risk_categories.append("Potential high-risk product AI — Article 6(1) and Annex I")
            result.findings.append("The system was marked as a safety component or product covered by Annex I. Verify applicable product legislation and conformity route.")

    if profile.provides_gpai_model:
        result.risk_categories.append("General-purpose AI model provider — Chapter V")

    if not result.risk_categories:
        if graph.get("exception_applies"):
            result.risk_categories.append(
                "Not high-risk under Article 6(3) — assessment must be documented (Art. 6(4)) and registered (Art. 49(2))"
            )
        elif graph["transparency"]:
            result.risk_categories.append("Transparency duties selected — Article 50")
        else:
            result.risk_categories.append("Minimum-risk screening baseline — no higher-risk trigger selected")
        result.findings.append("This screening does not establish that the system is outside the AI Act or legally low-risk; review all applicable definitions, scope rules and use cases.")

    result.obligations = list({item["obligation_id"]: item for item in graph["obligations"]}.values())
    result.transparency_obligations = list({item["obligation_id"]: item for item in graph["transparency"]}.values())
    graph_obligations = {
        node["id"]: node
        for path in result.paths
        for node in path.get("nodes", [])
        if node.get("type") == "Obligation"
    }
    for item in [*result.obligations, *result.transparency_obligations]:
        node = graph_obligations.get(item["obligation_id"], {})
        item["plain_title"] = node.get("plain_title", item["title"])
        item["plain_summary"] = node.get("plain_summary", item["summary"])
        item["source_url"] = node.get("source_url") or official_article_url(str(item.get("article", "")))
    result.related_sources.extend(result.obligations)
    result.related_sources.extend(result.transparency_obligations)
    result.related_sources.extend(graph["related_sources"])

    for item in [*result.obligations, *result.transparency_obligations, *result.related_sources]:
        effective = item.get("applies_from") or item.get("effective_date")
        if not effective:
            continue
        try:
            item["applicability_status"] = "in force" if date.fromisoformat(effective) <= as_of else "not yet applicable"
        except (TypeError, ValueError):
            continue
    pending = sum(item.get("applicability_status") == "not yet applicable"
                  for item in [*result.obligations, *result.transparency_obligations])
    if pending:
        result.findings.append(
            f"{pending} listed duties are not yet applicable as of {as_of.isoformat()} under the law known on {known_on.isoformat()}."
        )

    if profile.uses_gpai_model:
        result.related_sources.extend(retrieve_legal_nodes("general-purpose AI model documentation systemic risk duties pre-existing model transition Article 53 55 111(3)", database, 5, query_runs=query_runs))
    if profile.generates_synthetic_content:
        result.related_sources.extend(retrieve_legal_nodes("synthetic content Article 50(2) pre-existing systems transition deadline 2 December 2026 Article 111(4)", database, 4, query_runs=query_runs))
    result.related_sources.extend(transition_sources(
        profile, database, query_runs=query_runs, as_known_on=known_on
    ))

    query = " ".join((profile.intended_purpose, profile.system_description, "EU AI Act risk obligations"))
    result.related_sources.extend(retrieve_legal_nodes(query, database, 5, query_runs=query_runs))
    seen: set[str] = set()
    unique_sources: list[dict] = []
    for item in result.related_sources:
        item_id = item["id"]
        if item_id not in seen:
            seen.add(item_id)
            unique_sources.append(item)
    result.related_sources = unique_sources
    result.obligations.sort(key=article_sort_key)
    result.transparency_obligations.sort(key=article_sort_key)
    result.related_sources.sort(key=article_sort_key)
    return bind_and_verify_evidence(result, database)


def _coerce_day(value: date | str | None) -> date | None:
    if value is None:
        return None
    return value if isinstance(value, date) else date.fromisoformat(value)
