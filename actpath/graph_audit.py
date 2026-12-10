"""Run parameterized, read-only Cypher audits against the persistent legal graph."""

from __future__ import annotations

from datetime import date as dt_date
from pathlib import Path
from typing import Any

import relate

from actpath.audit_types import AuditProfile
from actpath.query_log import record_query_run
from scripts.build_graph import DEFAULT_DATABASE


def _require_row(row: Any, step: str) -> Any:
    if row is None:
        raise ValueError(
            f"The legal graph returned no row for '{step}'. "
            "Rebuild data/ai_act.rl with `python scripts/build_graph.py`."
        )
    return row

AREA_CODES = {
    "biometrics": "biometrics", "critical_infrastructure": "critical_infrastructure",
    "education": "education", "employment": "employment", "essential_services": "essential_services",
    "law_enforcement": "law_enforcement", "migration": "migration", "justice": "justice",
    "democratic_processes": "justice",
}
PROHIBITION_IDS = {
    "manipulation_or_deception": "prohibited_article5_a",
    "exploitation_of_vulnerability": "prohibited_article5_b",
    "social_scoring": "prohibited_article5_c",
    "predictive_crime_risk": "prohibited_article5_d",
    "untargeted_facial_scraping": "prohibited_article5_e",
    "emotion_workplace_or_school": "prohibited_article5_f",
    "sensitive_biometric_inference": "prohibited_article5_g",
    "real_time_remote_biometric": "prohibited_article5_h",
    "nonconsensual_intimate_material": "prohibited_nonconsensual_intimate_material",
    "child_sexual_abuse_material_generation": "prohibited_child_sexual_abuse_material",
}
TASK_CODES = {
    "narrow_procedural": "exception_narrow_procedural",
    "improve_human_work": "exception_improve_human_work",
    "pattern_detection": "exception_pattern_detection",
    "preparatory": "exception_preparatory",
}

APPLICATION_VERSION_QUERY = """
MATCH p=(version:LegalVersion)-[:GOVERNS_APPLICATION]->(application:ApplicationDate)
WHERE application.schedule = $schedule
  AND version.recorded_from <= $as_known_on
  AND version.valid_from <= $as_of
RETURN p, version, application
ORDER BY version.valid_from DESC, version.recorded_from DESC
LIMIT 1
""".strip()

CLASSIFICATION_QUERY = """
UNWIND $point_ids AS point_id
MATCH p=(point:AnnexIIIPoint {id: point_id})-[:PART_OF]->(area:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory)
MATCH date_path=(risk)-[:APPLIES_FROM]->(date:ApplicationDate {id: $annex_iii_date_id})
OPTIONAL MATCH (exception:Exception)-[:MAY_EXEMPT]->(point)
OPTIONAL MATCH (exception)-[:REQUIRES_ALL]->(all_condition:ExceptionCondition)
WITH p, date_path, point, area, risk, date, exception,
     collect(DISTINCT all_condition.id) AS required_all
OPTIONAL MATCH (exception)-[:REQUIRES_ANY]->(task:ExceptionTask)
WITH p, date_path, point, area, risk, date, exception, required_all,
     collect(DISTINCT task.id) AS required_any
WITH p, date_path, point, area, risk, date, exception, required_all, required_any,
     all(id IN required_all WHERE id IN $confirmed_ids)
       AND any(id IN required_any WHERE id IN $confirmed_ids) AS exception_conditions_met
RETURN p, date_path, point, area, risk, date, exception, required_all, required_any,
       exception_conditions_met,
       (exception_conditions_met AND NOT $profiling) AS exception_applies,
       (NOT exception_conditions_met OR $profiling) AS is_high_risk
ORDER BY area.id, point.id
""".strip()

OBLIGATION_QUERY = """
UNWIND $point_ids AS point_id
MATCH p=(point:AnnexIIIPoint {id: point_id})-[:PART_OF]->(area:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory)
      -[:REQUIRES]->(obligation:LegalNode)-[:BINDS]->(role:Role {id: $role_id})
WHERE risk.id = 'high_risk_annex_iii'
  AND (obligation.id <> 'deployer_explanation_right' OR $art86_applies)
  AND (obligation.id <> 'deployer_worker_notice' OR
       ($deployer_is_employer AND (point.point_code IN ['4(a)', '4(b)'] OR $used_at_workplace)))
  AND (obligation.id <> 'deployer_fundamental_rights_assessment'
       OR $art27_applies OR point.point_code IN $art27_points)
  AND (obligation.id <> 'deployer_fundamental_rights_assessment' OR point.point_code <> '2')
  AND (obligation.id <> 'deployer_explanation_right' OR point.point_code <> '2')
  AND (obligation.id <> 'deployer_public_registration' OR ($deployer_is_public_body AND point.point_code <> '2'))
  AND (obligation.id <> 'provider_registration' OR point.point_code <> '2')
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate {id: $annex_iii_date_id})
RETURN DISTINCT p, article_path, date_path, point, area, risk, obligation, role, article, date
ORDER BY risk.id, obligation.article, obligation.id
""".strip()

PROVIDER_ARTICLE_16_QUERY = """
UNWIND $point_ids AS point_id
MATCH p=(point:AnnexIIIPoint {id: point_id})-[:PART_OF]->(:AnnexIIIArea)-[:CLASSIFIED_AS]->
      (risk:RiskCategory)-[:REQUIRES]->(obligation:Obligation)-[:ENSURED_BY]->
      (provider_duties:Obligation)-[:DEFINED_IN]->(article_16:Article {id: 'article_16'})
MATCH (obligation)-[:BINDS]->(:Role {id: 'role_provider'})
RETURN DISTINCT p
""".strip()

ANNEX_I_OBLIGATION_QUERY = """
MATCH p=(risk:RiskCategory {id: 'high_risk_annex_i'})-[:REQUIRES]->(obligation:LegalNode)
      -[:BINDS]->(role:Role {id: $role_id})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate {id: $annex_i_date_id})
WHERE obligation.id <> 'deployer_worker_notice' OR ($deployer_is_employer AND $used_at_workplace)
RETURN p, article_path, date_path, risk, obligation, role, article, date
ORDER BY obligation.article, obligation.id
""".strip()

ANNEX_I_CLASSIFICATION_QUERY = """
MATCH p=(risk:RiskCategory {id: 'high_risk_annex_i'})-[:APPLIES_FROM]->
      (date:ApplicationDate {id: $annex_i_date_id})
RETURN p, risk, date
""".strip()

EXCEPTION_FOLLOW_UP_QUERY = """
UNWIND $point_ids AS point_id
MATCH p=(exception:Exception)-[:MAY_EXEMPT]->(point:AnnexIIIPoint {id: point_id})
MATCH duty_path=(exception)-[:REQUIRES]->(obligation:Obligation)-[:BINDS]->(role:Role {id: 'role_provider'})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate {id: $annex_iii_date_id})
RETURN p, duty_path, article_path, date_path, point, exception, obligation, role, article, date
ORDER BY obligation.article
""".strip()

GPAI_QUERY = """
MATCH p=(model:ModelCategory {id: 'gpai_model'})-[:REQUIRES]->(obligation:Obligation)
      -[:BINDS]->(role:Role {id: 'role_provider'})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate {id: 'date_gpai_application'})
OPTIONAL MATCH transition_path=(obligation)-[:HAS_TRANSITION_DATE]->(transition:ApplicationDate)
RETURN p, article_path, date_path, transition_path, model, obligation, role, article, date, transition
ORDER BY obligation.id
""".strip()

GPAI_SYSTEMIC_QUERY = """
MATCH p=(model:ModelCategory {id: 'gpai_model'})-[:MAY_REQUIRE]->(obligation:Obligation)
      -[:BINDS]->(role:Role {id: 'role_provider'})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
OPTIONAL MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN p, article_path, date_path, model, obligation, role, article, date
ORDER BY obligation.id
""".strip()

GPAI_DOWNSTREAM_INFORMATION_QUERY = """
MATCH p=(model:ModelCategory {id: 'third_party_gpai_model'})-[:PROVIDES_INFORMATION_FOR]->
      (note:LegalNote)-[:DEFINED_IN]->(article:Article)
MATCH date_path=(note)-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN p, date_path, model, note, article, date
""".strip()

PROHIBITION_QUERY = """
UNWIND $practice_ids AS practice_id
MATCH p=(umbrella:RiskCategory {id: 'prohibited_practices'})-[:INCLUDES]->
      (practice:ProhibitedPractice {id: practice_id})-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN p, umbrella, practice, date
ORDER BY practice.id
""".strip()

TRANSPARENCY_QUERY = """
UNWIND $obligation_ids AS obligation_id
MATCH p=(obligation:Obligation {id: obligation_id})-[:BINDS]->(role:Role {id: $role_id})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
OPTIONAL MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN p, article_path, date_path, obligation, role, article, date
ORDER BY obligation.article
""".strip()

MINIMAL_BASELINE_QUERY = """
MATCH p=(category:RiskCategory {id: 'minimal_risk_baseline'})-[:REQUIRES]->
      (obligation:Obligation {id: 'ai_literacy'})-[:BINDS]->(role:Role {id: $role_id})
MATCH article_path=(obligation)-[:DEFINED_IN]->(article:Article)
MATCH date_path=(obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
MATCH amended_path=(obligation)-[:AMENDED_FROM]->(amendment:ApplicationDate)
MATCH code_path=(category)-[:OFFERS_OPTIONAL_CODE]->(code:VoluntaryCode)-[:DEFINED_IN]->(code_article:Article)
RETURN p, article_path, date_path, amended_path, code_path, category, obligation,
       role, article, date, amendment, code, code_article
""".strip()

OMNIBUS_DATE_IMPACT_QUERY = """
MATCH p=(original:ApplicationDate {id: $original_date_id})-[:SUPERSEDED_BY]->
      (current:ApplicationDate)<-[:APPLIES_FROM]-(risk:RiskCategory {id: $risk_id})
RETURN p, original, current, risk
""".strip()

PROFILING_OVERRIDE_QUERY = """
MATCH p=(profiling:Profiling)-[:OVERRIDES]->(exception:Exception {id: 'article_6_3_exception'})
RETURN p
""".strip()

EXCEPTION_CLASSIFICATION_QUERY = """
UNWIND $point_ids AS point_id
MATCH p=(exception:Exception {id: 'article_6_3_exception'})-[:MAY_EXEMPT]->
      (point:AnnexIIIPoint {id: point_id})-[:PART_OF]->(:AnnexIIIArea)-[:CLASSIFIED_AS]->
      (:RiskCategory)-[:APPLIES_FROM]->(:ApplicationDate)
MATCH condition_path=(exception)-[:REQUIRES_ALL|REQUIRES_ANY]->(condition)
WHERE condition.id IN $confirmed_ids
RETURN p, condition_path
""".strip()

PROFILING_CLASSIFICATION_QUERY = """
UNWIND $point_ids AS point_id
MATCH p=(profiling:Profiling)-[:OVERRIDES]->(exception:Exception {id: 'article_6_3_exception'})
      -[:MAY_EXEMPT]->(point:AnnexIIIPoint {id: point_id})-[:PART_OF]->(:AnnexIIIArea)
      -[:CLASSIFIED_AS]->(:RiskCategory)-[:APPLIES_FROM]->(:ApplicationDate)
RETURN p
""".strip()


def _node(node: Any) -> dict[str, Any]:
    """Serialize a Relate node without its embedding or internal engine id."""
    props = node.properties
    labels = [label for label in node.labels if label != "LegalNode"]
    data = {
        key: props[key]
        for key in ("id", "title", "name", "plain_title", "plain_summary", "source", "source_url", "article",
                    "effective_date", "recorded_from", "recorded_to", "valid_from", "valid_to", "schedule")
        if key in props
    }
    if "title" not in data and "name" in data:
        data["title"] = data["name"]
    return data | {"type": labels[0] if labels else props.get("kind", "LegalNode")}


def _native_path(path: Any, query: str, **extra: Any) -> dict[str, Any]:
    """Build the response from Relate's native Cypher Path value."""
    native_nodes = path.nodes
    nodes = [_node(node) for node in native_nodes]
    legal_ids = {node.id: item["id"] for node, item in zip(native_nodes, nodes)}
    relationships = [{
        "from": legal_ids[relationship.start_node],
        "type": relationship.type,
        "to": legal_ids[relationship.end_node],
    } for relationship in path.relationships]
    return {"nodes": nodes, "relationships": relationships, "query": query, **extra}


def _combined_native_path(paths: list[Any], query: str, **extra: Any) -> dict[str, Any]:
    """Present connected native Cypher path components as one legal conclusion."""
    nodes: dict[str, dict[str, Any]] = {}
    relationships: dict[tuple[str, str, str], dict[str, str]] = {}
    for path in paths:
        if path is None:
            continue
        serialized = _native_path(path, query)
        nodes.update({node["id"]: node for node in serialized["nodes"]})
        relationships.update({
            (edge["from"], edge["type"], edge["to"]): edge
            for edge in serialized["relationships"]
        })
    return {
        "nodes": list(nodes.values()), "relationships": list(relationships.values()),
        "query": query, **extra,
    }


def _record_node(row: Any, name: str) -> dict[str, Any]:
    return _node(row[name])


def _selected_point_ids(
    profile: AuditProfile,
    connection: Any,
    query_runs: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Resolve selected point or legacy area inputs using parameterized Cypher."""
    if profile.annex_iii_points:
        point_codes = sorted(set(profile.annex_iii_points))
    else:
        requested_areas = sorted({AREA_CODES[code] for code in profile.annex_iii_areas if code in AREA_CODES})
        if not requested_areas:
            return []
        rows = record_query_run(
            connection,
            "resolve_annex_iii_areas",
            "MATCH (point:AnnexIIIPoint) WHERE point.area_code IN $area_codes RETURN point.id AS id ORDER BY point.id",
            {"area_codes": requested_areas},
            query_runs,
        )
        return [row["id"] for row in rows]
    rows = record_query_run(
        connection,
        "resolve_annex_iii_points",
        "MATCH (point:AnnexIIIPoint) WHERE point.point_code IN $point_codes RETURN point.id AS id ORDER BY point.id",
        {"point_codes": point_codes},
        query_runs,
    )
    return [row["id"] for row in rows]


def _append_path(output: dict[str, Any], row: Any, column: str, query: str,
                 conclusion: str, **extra: Any) -> None:
    output["paths"].append(_native_path(row[column], query, conclusion=conclusion, **extra))


def graph_audit(profile: AuditProfile, database: Path = DEFAULT_DATABASE, *,
                as_of_date: dt_date | str | None = None,
                as_known_on: dt_date | str | None = None,
                query_runs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Query the canonical on-disk Relate graph in read-only mode.

    User facts remain query parameters (for example ``UNWIND $point_ids``); they
    are not written into or reconstructed alongside the legal database.
    """
    if database.suffix.lower() == ".json":
        raise ValueError("Audits require a built Relate .rl database; build it once with scripts/build_graph.py")
    as_of = dt_date.fromisoformat(as_of_date) if isinstance(as_of_date, str) else as_of_date or dt_date.today()
    known_on = dt_date.fromisoformat(as_known_on) if isinstance(as_known_on, str) else as_known_on or as_of
    runs = query_runs if query_runs is not None else []
    output: dict[str, Any] = {
        "paths": [], "risks": [], "obligations": [], "transparency": [],
        "prohibitions": [], "related_sources": [], "exception_applies": False,
        "application_versions": [], "query_runs": runs,
    }
    role_id = "role_deployer" if profile.role.lower() == "deployer" else "role_provider"
    confirmed_ids = []
    if profile.exception_no_significant_risk:
        confirmed_ids.append("exception_no_significant_risk")
    if profile.exception_no_material_influence:
        confirmed_ids.append("exception_no_material_influence")
    confirmed_ids.extend(TASK_CODES[code] for code in profile.exception_task_codes if code in TASK_CODES)
    selected_practices = sorted({PROHIBITION_IDS[code] for code in profile.possible_prohibited_practices if code in PROHIBITION_IDS})
    selected_transparency = list(profile.transparency_ids)

    with relate.connect(str(database.resolve()), read_only=True) as connection:
        point_ids = _selected_point_ids(profile, connection, runs)
        selected_dates: dict[str, dict[str, Any]] = {}
        requested_schedules = []
        if point_ids and not selected_practices:
            requested_schedules.append("annex_iii")
        if profile.annex_i_eligible and not selected_practices:
            requested_schedules.append("annex_i")
        for schedule in requested_schedules:
            version_row = record_query_run(
                connection,
                f"application_version_{schedule}",
                APPLICATION_VERSION_QUERY,
                {"schedule": schedule, "as_of": as_of.isoformat(), "as_known_on": known_on.isoformat()},
                runs,
                single=True,
            )
            if not version_row:
                raise ValueError(f"No legal schedule is recorded for {schedule} as of {as_of} and as known on {known_on}.")
            version = _record_node(version_row, "version")
            application = _record_node(version_row, "application")
            selected_dates[schedule] = {"version": version, "application": application}
            output["application_versions"].append({
                "schedule": schedule, "version_id": version["id"],
                "version_title": version["title"], "application_date_id": application["id"],
                "effective_date": application.get("effective_date"),
                "recorded_from": version.get("recorded_from"),
                "valid_from": version.get("valid_from"),
            })
            output["paths"].append(_native_path(
                version_row["p"], APPLICATION_VERSION_QUERY,
                conclusion=f"{schedule.replace('_', ' ').title()} schedule as of {as_of.isoformat()} (known on {known_on.isoformat()})",
                group_title=version["title"],
            ))
        annex_iii_date_id = selected_dates.get("annex_iii", {}).get("application", {}).get("id", "date_annex_iii")
        annex_i_date_id = selected_dates.get("annex_i", {}).get("application", {}).get("id", "date_annex_i")
        annex_high_ids: set[str] = set()
        annex_exempt_point_ids: list[str] = []
        classification_components: list[Any] = []
        annex_result_rows = record_query_run(
            connection,
            "annex_iii_classification",
            CLASSIFICATION_QUERY,
            {
                "point_ids": point_ids,
                "annex_iii_date_id": annex_iii_date_id,
                "confirmed_ids": sorted(set(confirmed_ids)),
                "profiling": bool(profile.profiles_natural_persons),
            },
            runs,
        ) if point_ids and not selected_practices else []
        for row in annex_result_rows:
            risk = _record_node(row, "risk")
            point = _record_node(row, "point")
            area = _record_node(row, "area")
            date_path = row["date_path"]
            is_high = bool(row["is_high_risk"])
            if is_high:
                annex_high_ids.add(risk["id"])
            elif bool(row["exception_applies"]):
                annex_exempt_point_ids.append(point["id"])
            classification_components.extend((row["p"], date_path))
            output["risks"].append({
                "id": risk["id"], "risk_id": risk["id"], "title": risk["title"],
                "source": risk["source"], "article": risk.get("article", ""),
                "is_high_risk": is_high, "area_id": area["id"],
                "point_id": point["id"], "point_code": row["point"]["point_code"],
            })
        exception_evidence_rows = record_query_run(
            connection,
            "exception_classification",
            EXCEPTION_CLASSIFICATION_QUERY,
            {"point_ids": annex_exempt_point_ids or point_ids, "confirmed_ids": sorted(set(confirmed_ids))},
            runs,
        ) if confirmed_ids and point_ids else []
        classification_components.extend(
            component
            for evidence_row in exception_evidence_rows
            for component in (evidence_row["p"], evidence_row["condition_path"])
        )
        if profile.profiles_natural_persons and point_ids and not selected_practices:
            override_rows = record_query_run(
                connection,
                "profiling_override",
                PROFILING_CLASSIFICATION_QUERY,
                {"point_ids": point_ids},
                runs,
            )
            classification_components.extend(row["p"] for row in override_rows)

        if classification_components:
            has_exception = bool(annex_exempt_point_ids)
            output["exception_applies"] = has_exception and not profile.profiles_natural_persons
            output["paths"].append(_combined_native_path(
                classification_components,
                CLASSIFICATION_QUERY + "\n" + EXCEPTION_CLASSIFICATION_QUERY + "\n" + PROFILING_CLASSIFICATION_QUERY,
                conclusion="Article 6(3) exception conditions met" if has_exception else
                           ("High-risk Annex III classification" if annex_high_ids else "Annex III risk screening"),
                high_risk=bool(annex_high_ids),
                point_codes=sorted({row["point"]["point_code"] for row in annex_result_rows}),
            ))

        selected_risk_ids = set(annex_high_ids)
        if profile.annex_i_eligible and not selected_practices:
            selected_risk_ids.add("high_risk_annex_i")
            row = record_query_run(
                connection,
                "annex_i_classification",
                ANNEX_I_CLASSIFICATION_QUERY,
                {"annex_i_date_id": annex_i_date_id},
                runs,
                single=True,
            )
            row = _require_row(row, "annex_i_classification")
            risk = _record_node(row, "risk")
            output["paths"].append(_native_path(row["p"], ANNEX_I_CLASSIFICATION_QUERY,
                                                conclusion="High-risk Annex I application date", high_risk=True))
            output["risks"].append({"id": risk["id"], "risk_id": risk["id"], "title": risk["title"],
                                    "source": risk["source"], "article": risk.get("article", ""), "is_high_risk": True})

        for risk_id, original_date_id in (("high_risk_annex_iii", "date_annex_iii_original"),
                                          ("high_risk_annex_i", "date_annex_i_original")):
            if risk_id not in selected_risk_ids:
                continue
            schedule = "annex_iii" if risk_id == "high_risk_annex_iii" else "annex_i"
            selected_version = selected_dates[schedule]["version"]["id"]
            if selected_version != "law_version_omnibus_2026":
                continue
            impact_row = record_query_run(
                connection,
                f"omnibus_date_impact_{schedule}",
                OMNIBUS_DATE_IMPACT_QUERY,
                {"risk_id": risk_id, "original_date_id": original_date_id},
                runs,
                single=True,
            )
            impact_row = _require_row(impact_row, f"omnibus_date_impact_{schedule}")
            original = _record_node(impact_row, "original")
            current = _record_node(impact_row, "current")
            impact_path = _native_path(impact_row["p"], OMNIBUS_DATE_IMPACT_QUERY,
                                       conclusion="Digital Omnibus application-date change", risk_id=risk_id)
            output["paths"].append(impact_path)
            original_date = dt_date.fromisoformat(original["effective_date"])
            current_date = dt_date.fromisoformat(current["effective_date"])
            output.setdefault("date_impacts", []).append({
                "risk_id": risk_id, "original_date": original["effective_date"],
                "current_date": current["effective_date"], "path": impact_path,
                "message": (f"The high-risk application date moved from {original_date.day} {original_date.strftime('%B %Y')} "
                            f"to {current_date.day} {current_date.strftime('%B %Y')} under Regulation (EU) 2026/1744."),
            })

        if selected_risk_ids:
            if "high_risk_annex_iii" in selected_risk_ids:
                parameters = {
                    "point_ids": point_ids, "role_id": role_id,
                    "annex_iii_date_id": annex_iii_date_id,
                    "art27_applies": profile.deployer_is_public_body or profile.deployer_provides_public_services,
                    "deployer_is_public_body": profile.deployer_is_public_body,
                    "art86_applies": profile.affected_person_explanation_trigger,
                    "deployer_is_employer": profile.deployer_is_employer,
                    "used_at_workplace": profile.used_at_workplace,
                    "art27_points": sorted((set(profile.annex_iii_points) or {
                        row["point"]["point_code"] for row in annex_result_rows
                    }) & {"5(b)", "5(c)"}) if not (profile.deployer_is_public_body or profile.deployer_provides_public_services)
                    else sorted(set(profile.annex_iii_points) - {"2"}),
                }
                obligation_rows = record_query_run(
                    connection,
                    "annex_iii_obligations",
                    OBLIGATION_QUERY,
                    parameters,
                    runs,
                )
                seen_annex_obligations: set[str] = set()
                for row in obligation_rows:
                    obligation = _record_node(row, "obligation")
                    if obligation["id"] in seen_annex_obligations:
                        continue
                    seen_annex_obligations.add(obligation["id"])
                    risk = _record_node(row, "risk")
                    role = _record_node(row, "role")
                    article = _record_node(row, "article")
                    date = _record_node(row, "date")
                    output["paths"].append(_combined_native_path(
                        [row["p"], row["article_path"], row["date_path"]], OBLIGATION_QUERY,
                        conclusion="Applicable obligation", obligation_id=obligation["id"],
                        group_title=obligation["title"],
                    ))
                    output["obligations"].append({
                        "id": obligation["id"], "label": "Obligation", "obligation_id": obligation["id"],
                        "title": obligation["title"], "summary": row["obligation"].properties["summary"],
                        "article": row["obligation"].properties.get("article", article["title"]), "source": obligation["source"],
                        "applies_from": date.get("effective_date"), "risk_id": risk["id"], "role_id": role["id"],
                    })
                if role_id == "role_provider":
                    provider_16_rows = record_query_run(
                        connection,
                        "provider_article_16",
                        PROVIDER_ARTICLE_16_QUERY,
                        {"point_ids": point_ids},
                        runs,
                    )
                    if provider_16_rows:
                        output["paths"].append(_combined_native_path(
                            [row["p"] for row in provider_16_rows], PROVIDER_ARTICLE_16_QUERY,
                            conclusion="Provider responsibility under Article 16",
                            group_title="Provider responsibility under Article 16",
                        ))
            if "high_risk_annex_i" in selected_risk_ids:
                seen_annex_i_obligations: set[str] = set()
                for row in record_query_run(
                    connection,
                    "annex_i_obligations",
                    ANNEX_I_OBLIGATION_QUERY,
                    {
                        "role_id": role_id, "deployer_is_employer": profile.deployer_is_employer,
                        "used_at_workplace": profile.used_at_workplace, "annex_i_date_id": annex_i_date_id,
                    },
                    runs,
                ):
                    obligation = _record_node(row, "obligation")
                    if obligation["id"] in seen_annex_i_obligations:
                        continue
                    seen_annex_i_obligations.add(obligation["id"])
                    risk = _record_node(row, "risk")
                    role = _record_node(row, "role")
                    date = _record_node(row, "date")
                    output["paths"].append(_combined_native_path(
                        [row["p"], row["article_path"], row["date_path"]], ANNEX_I_OBLIGATION_QUERY,
                        conclusion="Applicable Annex I obligation", obligation_id=obligation["id"],
                        group_title=obligation["title"],
                    ))
                    output["obligations"].append({
                        "id": obligation["id"], "label": "Obligation", "obligation_id": obligation["id"],
                        "title": obligation["title"], "summary": row["obligation"].properties["summary"],
                        "article": row["obligation"].properties.get("article", ""), "source": obligation["source"],
                        "applies_from": date.get("effective_date"), "risk_id": risk["id"], "role_id": role["id"],
                    })

        if annex_exempt_point_ids and not profile.profiles_natural_persons:
            seen_exception_obligations: set[str] = set()
            for row in record_query_run(
                connection,
                "exception_follow_up",
                EXCEPTION_FOLLOW_UP_QUERY,
                {"point_ids": annex_exempt_point_ids, "annex_iii_date_id": annex_iii_date_id},
                runs,
            ):
                obligation = _record_node(row, "obligation")
                if obligation["id"] in seen_exception_obligations:
                    continue
                seen_exception_obligations.add(obligation["id"])
                date = _record_node(row, "date")
                output["paths"].append(_combined_native_path(
                    [row["p"], row["duty_path"], row["article_path"], row["date_path"]], EXCEPTION_FOLLOW_UP_QUERY,
                    conclusion="Article 6(3) provider follow-up obligation",
                    obligation_id=obligation["id"], group_title=obligation["title"],
                ))
                output["obligations"].append({
                    "id": obligation["id"], "label": "Obligation", "obligation_id": obligation["id"],
                    "title": obligation["title"], "summary": row["obligation"].properties["summary"],
                    "article": row["obligation"].properties.get("article", ""), "source": obligation["source"],
                    "applies_from": date.get("effective_date"), "role_id": "role_provider",
                })

        if profile.provides_gpai_model:
            gpai_queries = [("gpai_obligations", GPAI_QUERY, "Applicable GPAI provider obligation")]
            if profile.gpai_systemic_risk:
                gpai_queries.append(("gpai_systemic_obligations", GPAI_SYSTEMIC_QUERY, "Systemic-risk GPAI provider obligation"))
            for q_name, query, conclusion in gpai_queries:
                for row in record_query_run(connection, q_name, query, None, runs):
                    obligation = _record_node(row, "obligation")
                    date = row["date"]
                    output["paths"].append(_combined_native_path(
                        [row["p"], row["article_path"], row["date_path"],
                         row["transition_path"] if "transition_path" in row else None],
                        query, conclusion=conclusion, obligation_id=obligation["id"],
                        group_title=obligation["title"],
                    ))
                    output["obligations"].append({
                        "id": obligation["id"], "label": "Obligation", "obligation_id": obligation["id"],
                        "title": obligation["title"], "summary": row["obligation"].properties["summary"],
                        "article": row["obligation"].properties.get("article", ""), "source": obligation["source"],
                        "applies_from": date.properties.get("effective_date") if date else None, "role_id": "role_provider",
                        "transition_date": row["transition"].properties.get("effective_date") if "transition" in row and row["transition"] else None,
                    })

        if profile.uses_gpai_model or profile.uses_third_party_gpai_model:
            for row in record_query_run(
                connection,
                "gpai_downstream_information",
                GPAI_DOWNSTREAM_INFORMATION_QUERY,
                None,
                runs,
            ):
                note = _record_node(row, "note")
                date = _record_node(row, "date")
                output["paths"].append(_combined_native_path(
                    [row["p"], row["date_path"]], GPAI_DOWNSTREAM_INFORMATION_QUERY,
                    conclusion="Third-party GPAI model information supplied to downstream provider",
                    group_title=note["title"],
                ))
                output["related_sources"].append({
                    "id": note["id"], "label": "LegalNote", "title": note["title"],
                    "summary": row["note"].properties["summary"], "article": note.get("article", "Article 53(1)(b)"),
                    "source": note["source"], "effective_date": date.get("effective_date"),
                })

        prohibition_components = []
        prohibition_rows = record_query_run(
            connection,
            "prohibited_practices",
            PROHIBITION_QUERY,
            {"practice_ids": selected_practices},
            runs,
        ) if selected_practices else []
        for row in prohibition_rows:
            practice = _record_node(row, "practice")
            prohibition_components.append(row["p"])
            output["prohibitions"].append({
                "id": practice["id"], "label": "ProhibitedPractice", "title": practice["title"],
                "summary": row["practice"]["summary"], "source": practice["source"],
                "article": practice.get("article", ""), "effective_date": practice.get("effective_date"),
                "date_id": row["date"]["id"], "date_title": row["date"]["title"],
                "date_source": row["date"]["source"],
            })
        if prohibition_components:
            output["paths"].append(_combined_native_path(
                prohibition_components, PROHIBITION_QUERY,
                conclusion="Potentially prohibited Article 5 practice",
                group_title="Potentially prohibited practices",
            ))

        transparency_rows = record_query_run(
            connection,
            "transparency_obligations",
            TRANSPARENCY_QUERY,
            {"obligation_ids": selected_transparency, "role_id": role_id},
            runs,
        ) if selected_transparency else []
        for row in transparency_rows:
            obligation = _record_node(row, "obligation")
            date = row["date"]
            output["paths"].append(_combined_native_path(
                [row["p"], row["article_path"], row["date_path"]], TRANSPARENCY_QUERY,
                conclusion="Article 50 transparency obligation", obligation_id=obligation["id"],
                group_title=obligation["title"],
            ))
            output["transparency"].append({
                "id": obligation["id"], "label": "Obligation", "obligation_id": obligation["id"],
                "title": obligation["title"], "summary": row["obligation"].properties["summary"],
                "article": obligation.get("article", ""), "source": obligation["source"],
                "role_id": role_id,
                "applies_from": date.properties.get("effective_date") if date else None,
            })

        baseline = record_query_run(
            connection,
            "minimal_baseline",
            MINIMAL_BASELINE_QUERY,
            {"role_id": role_id},
            runs,
            single=True,
        )
        baseline = _require_row(baseline, "minimal_baseline")
        literacy = _record_node(baseline, "obligation")
        date = _record_node(baseline, "date")
        code = _record_node(baseline, "code")
        output["paths"].append(_combined_native_path(
            [baseline[col] for col in ("p", "article_path", "date_path", "amended_path", "code_path")],
            MINIMAL_BASELINE_QUERY,
            conclusion="Article 4 AI literacy baseline and voluntary Article 95 code",
            obligation_id=literacy["id"], group_title=literacy["title"],
        ))
        output["obligations"].append({
            "id": literacy["id"], "label": "Obligation", "obligation_id": literacy["id"],
            "title": literacy["title"], "summary": baseline["obligation"]["summary"],
            "article": literacy.get("article", ""), "source": literacy["source"],
            "applies_from": date.get("effective_date"), "role_id": role_id,
        })
        output["related_sources"].append({
            "id": code["id"], "label": "VoluntaryCode", "title": code["title"],
            "summary": baseline["code"]["summary"], "article": code.get("article", ""), "source": code["source"],
        })
    deduplicated_paths = []
    seen_obligation_paths: set[str] = set()
    for path in output["paths"]:
        obligation_id = path.get("obligation_id")
        if obligation_id and obligation_id in seen_obligation_paths:
            continue
        if obligation_id:
            seen_obligation_paths.add(obligation_id)
        deduplicated_paths.append(path)
    output["paths"] = deduplicated_paths
    return output
