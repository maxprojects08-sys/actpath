"""Independent, pure-Python AI Act screening rules over the canonical JSON graph data."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from actpath.audit_types import AuditProfile



@dataclass(frozen=True)
class ReferenceDecision:
    verdict: str
    articles: frozenset[str]
    key_date: str | None


def _day(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _application_date(
    schedule: str, profile: AuditProfile, nodes: dict[str, dict[str, Any]], edges: list[dict[str, str]],
) -> dict[str, Any] | None:
    as_of = _day(profile.as_of_date)
    known_on = _day(profile.as_known_on or profile.as_of_date)
    versions = {
        edge["to"] for edge in edges
        if edge["type"] == "GOVERNS_APPLICATION"
        and nodes.get(edge["to"], {}).get("schedule") == schedule
        and date.fromisoformat(nodes.get(edge["from"], {}).get("recorded_from", "1900-01-01")) <= known_on
        and date.fromisoformat(nodes.get(edge["from"], {}).get("valid_from", "1900-01-01")) <= as_of
    }
    return max(
        (nodes[node_id] for node_id in versions),
        key=lambda item: (item.get("valid_from", ""), item.get("recorded_from", "")),
        default=None,
    )


@lru_cache(maxsize=4)
def _load(source: Path, stamp: tuple[int, int]) -> dict[str, Any]:
    """Parse the canonical JSON once per file version (path, mtime, size); callers must not mutate it."""
    return json.loads(source.read_text(encoding="utf-8"))


def evaluate(profile: AuditProfile, source: Path) -> ReferenceDecision:
    """Apply explicit rules without Relate, Cypher, or the graph-audit implementation."""
    return _evaluate(profile, source)[0]


def _evaluate(profile: AuditProfile, source: Path) -> tuple[ReferenceDecision, dict[str, set[str]]]:
    """The decision plus, for every listed obligation, the branches that list it (see ``duties``)."""
    stat = source.stat()
    data = _load(Path(source), (stat.st_mtime_ns, stat.st_size))
    nodes = {node["id"]: node for node in data["nodes"]}
    edges = data["edges"]
    outgoing: dict[tuple[str, str], list[str]] = {}
    incoming: dict[tuple[str, str], list[str]] = {}
    for edge in edges:
        outgoing.setdefault((edge["from"], edge["type"]), []).append(edge["to"])
        incoming.setdefault((edge["to"], edge["type"]), []).append(edge["from"])

    selected_practices = {
        node_id for node_id, node in nodes.items()
        if node.get("label") == "ProhibitedPractice"
        and node.get("intake_code") in profile.possible_prohibited_practices
    }
    selected_points: set[str] = set()
    if profile.annex_iii_points:
        selected_points = {
            node_id for node_id, node in nodes.items()
            if node.get("label") == "AnnexIIIPoint" and node.get("point_code") in profile.annex_iii_points
        }
    elif profile.annex_iii_areas:
        selected_areas = {
            node_id for node_id, node in nodes.items()
            if node.get("label") == "AnnexIIIArea"
            and set(node.get("intake_code", [])) & set(profile.annex_iii_areas)
        }
        selected_points = {
            edge["from"] for edge in edges if edge["type"] == "PART_OF" and edge["to"] in selected_areas
        }

    exception_ok = (
        profile.exception_no_significant_risk
        and profile.exception_no_material_influence
        and any(
            node.get("label") == "ExceptionTask" and node.get("intake_code") in profile.exception_task_codes
            for node in nodes.values()
        )
        and not profile.profiles_natural_persons
    )
    is_prohibited = bool(selected_practices)
    # A selected Article 5 practice takes precedence over the whole Annex III branch, including the
    # Article 6(3) derogation: no Annex III or Article 6(3) duties are listed for a prohibited practice.
    exception_points = {
        point for point in selected_points
        if exception_ok and not is_prohibited
        and "article_6_3_exception" in incoming.get((point, "MAY_EXEMPT"), [])
    }
    high_points = selected_points - exception_points if not is_prohibited else set()
    high_i = profile.annex_i_eligible and not is_prohibited
    is_high = bool(high_points or high_i)
    is_gpai_provider = profile.provides_gpai_model

    transparency_codes = set(profile.transparency_codes)
    transparency_ids = {
        node_id for node_id, node in nodes.items()
        if node.get("label") == "Obligation"
        and (node.get("intake_code") in transparency_codes
             or set(node.get("intake_aliases", [])) & transparency_codes)
    }
    # Article 50 duties are surfaced even when a prohibited/high-risk category also applies.

    if is_prohibited:
        verdict = "PROHIBITED"
    elif is_gpai_provider:
        verdict = "GPAI"
    elif exception_points and not is_high:
        verdict = "NOT HIGH-RISK"
    elif is_high:
        verdict = "HIGH-RISK"
    elif transparency_ids:
        verdict = "TRANSPARENCY"
    else:
        verdict = "MINIMAL"

    role_id = next(
        (node_id for node_id, node in nodes.items()
         if node.get("label") == "Role" and node.get("intake_code") == profile.role.lower()),
        "",
    )
    provider_role_id = next(
        (node_id for node_id, node in nodes.items()
         if node.get("label") == "Role" and node.get("intake_code") == "provider"),
        "",
    )
    obligation_ids: set[str] = set()
    branches: dict[str, set[str]] = {}
    branch = ""

    def add_obligation(obligation_id: str) -> None:
        obligation = nodes.get(obligation_id)
        if not obligation:
            return
        obligation_ids.add(obligation_id)
        branches.setdefault(obligation_id, set()).add(branch)

    branch = "annex_iii"
    if high_points:
        risk = "high_risk_annex_iii"
        point_codes = {nodes[point].get("point_code") for point in high_points}
        for obligation_id in outgoing.get((risk, "REQUIRES"), []):
            if role_id not in outgoing.get((obligation_id, "BINDS"), []):
                continue
            if obligation_id == "deployer_explanation_right" and not profile.affected_person_explanation_trigger:
                continue
            if obligation_id == "deployer_worker_notice" and not (
                profile.deployer_is_employer and (point_codes & {"4(a)", "4(b)"} or profile.used_at_workplace)
            ):
                continue
            if obligation_id == "deployer_fundamental_rights_assessment":
                permitted = profile.deployer_is_public_body or profile.deployer_provides_public_services
                permitted = permitted or bool(point_codes & {"5(b)", "5(c)"})
                if "2" in point_codes or not permitted:
                    continue
            if obligation_id == "deployer_public_registration" and not (
                profile.deployer_is_public_body and "2" not in point_codes
            ):
                continue
            if obligation_id == "provider_registration" and "2" in point_codes:
                continue
            add_obligation(obligation_id)
        if role_id == provider_role_id:
            for obligation_id in outgoing.get(("high_risk_annex_iii", "REQUIRES"), []):
                if obligation_id == "provider_obligations":
                    add_obligation(obligation_id)
                    for ensured in outgoing.get((obligation_id, "ENSURED_BY"), []):
                        if role_id in outgoing.get((ensured, "BINDS"), []):
                            add_obligation(ensured)

    branch = "annex_i"
    if high_i:
        for obligation_id in outgoing.get(("high_risk_annex_i", "REQUIRES"), []):
            if role_id not in outgoing.get((obligation_id, "BINDS"), []):
                continue
            if obligation_id == "deployer_worker_notice" and not (
                profile.deployer_is_employer and profile.used_at_workplace
            ):
                continue
            add_obligation(obligation_id)

    branch = "annex_iii"  # the Article 6(3) follow-up duties belong to the Annex III schedule
    if exception_points and not profile.profiles_natural_persons:
        for exception_id in outgoing.get(("article_6_3_exception", "REQUIRES"), []):
            add_obligation(exception_id)

    branch = "own_date"
    if profile.provides_gpai_model:
        for obligation_id in outgoing.get(("gpai_model", "REQUIRES"), []):
            if provider_role_id in outgoing.get((obligation_id, "BINDS"), []):
                add_obligation(obligation_id)

    if transparency_ids:
        for obligation_id in transparency_ids:
            if role_id in outgoing.get((obligation_id, "BINDS"), []):
                add_obligation(obligation_id)

    # Article 4(1) is the baseline duty returned for every screened role.
    add_obligation("ai_literacy")
    articles = {
        str(nodes[obligation].get("article", "")) for obligation in obligation_ids
        if nodes.get(obligation, {}).get("article") and outgoing.get((obligation, "DEFINED_IN"))
    }
    articles.update(str(nodes[node].get("article", "")) for node in selected_practices if nodes.get(node, {}).get("article"))
    if profile.uses_gpai_model or profile.uses_third_party_gpai_model:
        downstream = nodes.get("gpai_downstream_information_right")
        if downstream and downstream.get("article"):
            articles.add(str(downstream["article"]))

    main_date: str | None = None
    if is_prohibited:
        values = [nodes[node_id].get("effective_date") for node_id in selected_practices if node_id in nodes]
        valid = [value for value in values if value]
        main_date = min(valid) if valid else None
    elif high_i:
        schedule = _application_date("annex_i", profile, nodes, edges)
        main_date = schedule.get("effective_date") if schedule else None
    elif high_points:
        schedule = _application_date("annex_iii", profile, nodes, edges)
        main_date = schedule.get("effective_date") if schedule else None
    elif verdict == "TRANSPARENCY":
        values = [nodes[item].get("effective_date") for item in transparency_ids if item in nodes]
        valid = [value for value in values if value]
        main_date = min(valid) if valid else None
    elif is_gpai_provider:
        values = [nodes[node].get("effective_date") for node in obligation_ids if node in nodes and "Article 53" in nodes[node].get("article", "")]
        valid = [value for value in values if value]
        main_date = min(valid) if valid else None

    practice_branches = {practice: {"prohibition"} for practice in selected_practices}
    return ReferenceDecision(verdict, frozenset(articles), main_date), {**branches, **practice_branches}


@dataclass(frozen=True)
class ReferenceDuty:
    """One listed duty (obligation or Article 5 prohibition) and the date it applies from."""

    id: str
    applies_from: str | None

    def active_on(self, day: date) -> bool:
        return self.applies_from is not None and date.fromisoformat(self.applies_from) <= day


def duties(profile: AuditProfile, source: Path) -> tuple[ReferenceDuty, ...]:
    """Every duty the reference engine lists, with the date the law in force gives it.

    Pure Python over the canonical JSON, like ``evaluate``. Date rule, per duty:

    - a duty listed through the Annex III or Annex I high-risk branch (including the Article 6(3)
      follow-up duties) applies from the application date of that schedule in the law version in
      force on ``profile.as_of_date`` as known on ``profile.as_known_on`` (``_application_date``,
      the same bitemporal rule ``evaluate`` uses for its key date), provided the duty carries an
      ``APPLIES_FROM`` edge to that date;
    - every other duty (Article 4, Article 5 practices, Article 50, Chapter V) applies from the date
      its own ``APPLIES_FROM`` edge points to, counting only date nodes already recorded on the
      as-known-on day;
    - a duty listed through several branches applies from the earliest of their dates.
    """
    _, branches = _evaluate(profile, source)
    stat = source.stat()
    data = _load(Path(source), (stat.st_mtime_ns, stat.st_size))
    nodes = {node["id"]: node for node in data["nodes"]}
    applies_from: dict[str, list[str]] = {}
    for edge in data["edges"]:
        if edge["type"] == "APPLIES_FROM":
            applies_from.setdefault(edge["from"], []).append(edge["to"])
    known_on = _day(profile.as_known_on or profile.as_of_date)
    schedules = {
        name: _application_date(name, profile, nodes, data["edges"]) for name in ("annex_iii", "annex_i")
    }
    listed = []
    for duty_id, via in sorted(branches.items()):
        dates: list[str] = []
        for name in via:
            if name in schedules:
                schedule = schedules[name]
                if schedule and schedule["id"] in applies_from.get(duty_id, []):
                    dates.append(schedule["effective_date"])
                continue
            dates.extend(
                nodes[target]["effective_date"] for target in applies_from.get(duty_id, [])
                if target in nodes and not nodes[target].get("schedule") and nodes[target].get("effective_date")
                and _day(nodes[target].get("recorded_from", "1900-01-01")) <= known_on
            )
        listed.append(ReferenceDuty(duty_id, min(dates) if dates else None))
    return tuple(listed)
