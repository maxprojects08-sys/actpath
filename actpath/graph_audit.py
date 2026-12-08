"""Run audit classification and evidence queries against an isolated Relate graph."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import relate

from actpath.audit_types import AuditProfile
from scripts.build_graph import DEFAULT_SOURCE, cypher_literal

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

CLASSIFICATION_QUERY = """
MATCH (fact:AuditFact)-[:SELECTS_POINT]->(point:AnnexIIIPoint)-[:PART_OF]->(area:AnnexIIIArea)
MATCH (area)-[:CLASSIFIED_AS]->(risk:RiskCategory)
OPTIONAL MATCH (exception:Exception)-[:MAY_EXEMPT]->(point)
OPTIONAL MATCH (exception)-[:REQUIRES_ALL]->(all_condition:ExceptionCondition)
WITH fact, area, point, risk, exception, collect(DISTINCT all_condition.id) AS required_all
OPTIONAL MATCH (exception)-[:REQUIRES_ANY]->(task:ExceptionTask)
WITH fact, area, point, risk, exception, required_all, collect(DISTINCT task.id) AS required_any
OPTIONAL MATCH (fact)-[:CONFIRMS]->(confirmed)
WITH fact, area, point, risk, exception, required_all, required_any,
     collect(DISTINCT confirmed.id) AS confirmed_ids
OPTIONAL MATCH (fact)-[:ASSERTS]->(profiling:Profiling)-[:OVERRIDES]->(exception)
WITH fact, area, point, risk, exception, required_all, required_any, confirmed_ids, profiling,
     all(id IN required_all WHERE id IN confirmed_ids)
       AND any(id IN required_any WHERE id IN confirmed_ids) AS exception_conditions_met
MATCH (risk)-[:APPLIES_FROM]->(application_date:ApplicationDate)
RETURN fact.id AS fact_id, area.id AS area_id, area.title AS area_title, area.source AS area_source,
       point.id AS point_id, point.point_code AS point_code,
       point.title AS point_title, point.summary AS point_summary,
       point.source AS point_source, point.article AS point_article,
       risk.id AS risk_id, risk.title AS risk_title, risk.source AS risk_source,
       risk.article AS risk_article, application_date.id AS date_id,
       application_date.title AS date_title, application_date.source AS date_source,
       application_date.effective_date AS date,
       exception.id AS exception_id, exception.title AS exception_title,
       exception.source AS exception_source, exception.article AS exception_article,
       required_all, required_any, confirmed_ids, exception_conditions_met,
       profiling IS NOT NULL AS profiling_override,
       CASE WHEN exception_conditions_met AND profiling IS NULL THEN false ELSE true END AS is_high_risk
ORDER BY area.id, point.id
""".strip()

EXCEPTION_FOLLOW_UP_QUERY = """
MATCH (fact:AuditFact)-[:SELECTS_POINT]->(point:AnnexIIIPoint)
MATCH (exception:Exception)-[:MAY_EXEMPT]->(point)
MATCH (exception)-[:REQUIRES]->(obligation:Obligation)-[:BINDS]->(role:Role {id: 'role_provider'})
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
WHERE point.id = $point_id
RETURN fact.id AS fact_id, point.id AS point_id, exception.id AS exception_id,
       obligation.id AS obligation_id, obligation.title AS title, obligation.summary AS summary,
       obligation.article AS article_text, obligation.source AS source,
       role.id AS role_id, article.id AS article_id, date.id AS date_id,
       date.effective_date AS applies_from
ORDER BY obligation.article
""".strip()

OBLIGATION_QUERY = """
MATCH (fact:AuditFact)-[:SELECTS_POINT]->(point:AnnexIIIPoint)-[:PART_OF]->(area:AnnexIIIArea)-[:CLASSIFIED_AS]->(risk:RiskCategory)
      -[:REQUIRES]->(obligation:LegalNode)
      -[:BINDS]->(role:Role {id: $role_id})
WHERE risk.id IN $risk_ids
  AND (obligation.id <> 'deployer_explanation_right' OR $art86_applies)
  AND (obligation.id <> 'deployer_fundamental_rights_assessment'
       OR $art27_applies OR point.point_code IN $art27_points)
  AND (obligation.id <> 'deployer_fundamental_rights_assessment' OR point.point_code <> '2')
  AND (obligation.id <> 'deployer_explanation_right' OR point.point_code <> '2')
  AND (obligation.id <> 'provider_registration' OR point.point_code <> '2')
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
WHERE (risk.id = 'high_risk_annex_iii' AND date.id = 'date_annex_iii')
   OR (risk.id = 'high_risk_annex_i' AND date.id = 'date_annex_i')
RETURN DISTINCT fact.id AS fact_id, point.id AS point_id, point.point_code AS point_code,
       point.title AS point_title, point.source AS point_source, point.article AS point_article,
       area.id AS area_id, risk.id AS risk_id, risk.title AS risk_title, risk.source AS risk_source,
       obligation.id AS obligation_id, obligation.title AS title, obligation.summary AS summary,
       obligation.source AS source, obligation.article AS article_text,
       role.id AS role_id, role.title AS role_title, role.source AS role_source,
       article.id AS article_id, article.title AS article_title, article.source AS article_source,
       date.id AS date_id, date.title AS date_title, date.source AS date_source,
       date.effective_date AS applies_from
ORDER BY risk_id, article_text, obligation_id
""".strip()

ANNEX_I_OBLIGATION_QUERY = """
MATCH (fact:AuditFact)-[:SELECTS_CATEGORY]->(risk:RiskCategory)-[:REQUIRES]->(obligation:LegalNode)
      -[:BINDS]->(role:Role {id: $role_id})
WHERE risk.id = 'high_risk_annex_i'
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate {id: 'date_annex_i'})
RETURN DISTINCT fact.id AS fact_id, risk.id AS risk_id, risk.title AS risk_title, risk.source AS risk_source,
       obligation.id AS obligation_id, obligation.title AS title, obligation.summary AS summary,
       obligation.source AS source, obligation.article AS article_text,
       role.id AS role_id, role.title AS role_title, role.source AS role_source,
       article.id AS article_id, article.title AS article_title, article.source AS article_source,
       date.id AS date_id, date.title AS date_title, date.source AS date_source,
       date.effective_date AS applies_from
ORDER BY risk_id, article_text, obligation_id
""".strip()

GPAI_DOCUMENTATION_QUERY = """
MATCH (fact:AuditFact)-[:USES_MODEL]->(model:ModelCategory)-[:REQUIRES]->(obligation:Obligation)
      -[:BINDS]->(role:Role {id: 'role_provider'})
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
OPTIONAL MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN fact.id AS fact_id, model.id AS model_id, obligation.id AS obligation_id,
       obligation.title AS title, obligation.summary AS summary, obligation.source AS source,
       obligation.article AS article_text, role.id AS role_id, article.id AS article_id,
       date.id AS date_id, date.effective_date AS applies_from
ORDER BY obligation.id
""".strip()

GPAI_SYSTEMIC_QUERY = """
MATCH (fact:AuditFact)-[:USES_MODEL]->(model:ModelCategory)-[:MAY_REQUIRE]->(obligation:Obligation)
MATCH (fact)-[:ASSERTS_SYSTEMIC_RISK]->(obligation)
MATCH (obligation)-[:BINDS]->(role:Role {id: 'role_provider'})
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
OPTIONAL MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN fact.id AS fact_id, model.id AS model_id, obligation.id AS obligation_id,
       obligation.title AS title, obligation.summary AS summary, obligation.source AS source,
       obligation.article AS article_text, role.id AS role_id, article.id AS article_id,
       date.id AS date_id, date.effective_date AS applies_from
ORDER BY obligation.id
""".strip()

PROHIBITION_QUERY = """
MATCH (fact:AuditFact)-[:SELECTS_PRACTICE]->(practice:ProhibitedPractice)
      -[:APPLIES_FROM]->(date:ApplicationDate)
MATCH (umbrella:RiskCategory)-[:INCLUDES]->(practice)
RETURN fact.id AS fact_id, practice.id AS practice_id, practice.title AS title,
       practice.summary AS summary, practice.source AS source, practice.article AS article,
       practice.effective_date AS effective_date, date.id AS date_id,
       date.title AS date_title, date.source AS date_source
ORDER BY practice.id
""".strip()

TRANSPARENCY_QUERY = """
MATCH (fact:AuditFact)-[:TRIGGERS]->(obligation:Obligation)
      -[:BINDS]->(role:Role {id: $role_id})
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
OPTIONAL MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
RETURN DISTINCT fact.id AS fact_id, fact.title AS fact_title,
       obligation.id AS obligation_id, obligation.title AS title,
       obligation.summary AS summary, obligation.source AS source,
       obligation.article AS article_text, role.id AS role_id,
       article.id AS article_id, date.id AS date_id, date.effective_date AS applies_from
ORDER BY article_text
""".strip()

MINIMAL_BASELINE_QUERY = """
MATCH (fact:AuditFact)-[:SCREENED_AS]->(category:RiskCategory {id: 'minimal_risk_baseline'})
MATCH (category)-[:REQUIRES]->(obligation:Obligation)-[:BINDS]->(role:Role {id: $role_id})
MATCH (obligation)-[:DEFINED_IN]->(article:Article)
MATCH (obligation)-[:APPLIES_FROM]->(date:ApplicationDate)
MATCH (obligation)-[:AMENDED_FROM]->(amendment:ApplicationDate)
MATCH (category)-[:OFFERS_OPTIONAL_CODE]->(code:VoluntaryCode)-[:DEFINED_IN]->(code_article:Article)
RETURN fact.id AS fact_id, category.id AS category_id, obligation.id AS obligation_id,
       obligation.title AS title, obligation.summary AS summary, obligation.source AS source,
       obligation.article AS article_text, role.id AS role_id, article.id AS article_id,
       date.id AS date_id, date.effective_date AS applies_from,
       amendment.id AS amendment_date_id, amendment.effective_date AS amendment_date,
       code.id AS code_id, code.title AS code_title, code.summary AS code_summary,
       code.source AS code_source, code.article AS code_article, code_article.id AS code_article_id
""".strip()


def _nprops(properties: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in properties.items() if key != "label"}


def _add_node(connection, node: dict[str, Any]) -> None:
    props = dict(_nprops(node))
    props["kind"] = node["label"]
    rendered = ", ".join(f"{key}: {cypher_literal(value)}" for key, value in props.items())
    connection.execute(f"CREATE (n:{node['label']}:LegalNode {{{rendered}}})")


def _relationship(connection, source: str, rel: str, target: str) -> None:
    connection.execute(
        f"MATCH (source {{id: {cypher_literal(source)}}}), (target {{id: {cypher_literal(target)}}}) "
        f"CREATE (source)-[:{rel}]->(target)"
    )


def _path(nodes: list[dict[str, Any]], relationships: list[tuple[str, str, str]], query: str, **extra) -> dict:
    return {
        "nodes": [{key: value for key, value in n.items() if key in {"id", "type", "title", "source", "article", "effective_date"}} for n in nodes],
        "relationships": [{"from": a, "type": rel, "to": b} for a, rel, b in relationships],
        "query": query,
        **extra,
    }


def graph_audit(profile: AuditProfile, database: Path = DEFAULT_SOURCE) -> dict[str, Any]:
    """Materialize source data and user facts in an ephemeral database and query only graph paths."""
    source_path = DEFAULT_SOURCE
    # A caller may provide a JSON source (test/tooling use); ordinary audits receive the Relate DB.
    if database.suffix.lower() == ".json":
        source_path = database
    source_data = json.loads(source_path.read_text(encoding="utf-8"))
    output: dict[str, Any] = {"paths": [], "risks": [], "obligations": [], "transparency": [], "prohibitions": [], "related_sources": []}
    with relate.connect(":memory:") as connection:
        for node in source_data["nodes"]:
            _add_node(connection, node)
        for edge in source_data["edges"]:
            _relationship(connection, edge["from"], edge["type"], edge["to"])

        role_id = "role_deployer" if profile.role.lower() == "deployer" else "role_provider"
        fact = {
            "id": "audit_facts",
            "title": f"User facts: {profile.intended_purpose.strip() or profile.system_description.strip() or profile.system_name.strip() or 'AI system use'}",
            "source": "User-provided screening facts",
            "article": "",
        }
        connection.execute(
            "CREATE (f:AuditFact {id: $id, title: $title, source: $source, article: $article, role_id: $role})",
            {**fact, "role": role_id},
        )
        _relationship(connection, "audit_facts", "SCREENED_AS", "minimal_risk_baseline")
        points = [n for n in source_data["nodes"] if n["label"] == "AnnexIIIPoint"]
        if profile.annex_iii_points:
            requested_codes = set(profile.annex_iii_points)
            selected_points = [n for n in points if n.get("point_code") in requested_codes]
        else:
            requested_areas = {AREA_CODES[code] for code in profile.annex_iii_areas if code in AREA_CODES}
            selected_points = [n for n in points if n.get("area_code") in requested_areas]
        selected_point_codes = {n["point_code"] for n in selected_points}
        for point in selected_points:
            _relationship(connection, "audit_facts", "SELECTS_POINT", point["id"])
        for prohibition in sorted(set(profile.possible_prohibited_practices)):
            practice_id = PROHIBITION_IDS.get(prohibition)
            if practice_id:
                _relationship(connection, "audit_facts", "SELECTS_PRACTICE", practice_id)
        if profile.annex_i_eligible:
            _relationship(connection, "audit_facts", "SELECTS_CATEGORY", "high_risk_annex_i")
        if profile.direct_human_interaction:
            _relationship(connection, "audit_facts", "TRIGGERS", "ai_interaction_notice")
        if profile.generates_synthetic_content:
            _relationship(connection, "audit_facts", "TRIGGERS", "synthetic_content_marking")
        if profile.emotion_recognition or profile.biometric_categorisation:
            _relationship(connection, "audit_facts", "TRIGGERS", "emotion_biometric_notice")
        if profile.public_interest_text:
            _relationship(connection, "audit_facts", "TRIGGERS", "deepfake_disclosure")
        if profile.uses_gpai_model:
            _relationship(connection, "audit_facts", "USES_MODEL", "gpai_model")
            if profile.gpai_systemic_risk:
                _relationship(connection, "audit_facts", "ASSERTS_SYSTEMIC_RISK", "gpai_systemic_risk")
        if profile.exception_no_significant_risk:
            _relationship(connection, "audit_facts", "CONFIRMS", "exception_no_significant_risk")
        if profile.exception_no_material_influence:
            _relationship(connection, "audit_facts", "CONFIRMS", "exception_no_material_influence")
        for code in profile.exception_task_codes:
            task_id = TASK_CODES.get(code)
            if task_id:
                _relationship(connection, "audit_facts", "CONFIRMS", task_id)
        if profile.profiles_natural_persons:
            connection.execute(
                "CREATE (p:Profiling:LegalNode {id: 'audit_profiling', kind: 'Profiling', title: 'The system profiles natural persons', source: 'User-provided screening facts', article: 'Article 6(3)'})"
            )
            _relationship(connection, "audit_facts", "ASSERTS", "audit_profiling")
            _relationship(connection, "audit_profiling", "OVERRIDES", "article_6_3_exception")

        annex_rows = [dict(row) for row in connection.execute(CLASSIFICATION_QUERY).fetchall()]
        annex_high_ids: set[str] = set()
        annex_has_exemption: dict[str, bool] = {}
        for row in annex_rows:
            is_high = bool(row["is_high_risk"])
            annex_has_exemption[row["area_id"]] = not is_high
            if is_high:
                annex_high_ids.add("high_risk_annex_iii")
            nodes = [fact | {"type": "AuditFact"}]
            rels: list[tuple[str, str, str]] = [("audit_facts", "SELECTS_POINT", row["point_id"])]
            if row["exception_id"]:
                ex = next(n for n in source_data["nodes"] if n["id"] == row["exception_id"])
                area = next(n for n in source_data["nodes"] if n["id"] == row["area_id"])
                point = next(n for n in source_data["nodes"] if n["id"] == row["point_id"])
                risk = next(n for n in source_data["nodes"] if n["id"] == row["risk_id"])
                date = next(n for n in source_data["nodes"] if n["id"] == row["date_id"])
                nodes = [fact | {"type": "AuditFact"}, area | {"type": "AnnexIIIArea"}, point | {"type": "AnnexIIIPoint"}, risk | {"type": "RiskCategory"}, date | {"type": "ApplicationDate"}]
                rels = [("audit_facts", "SELECTS_POINT", point["id"]), (point["id"], "PART_OF", area["id"]), (area["id"], "CLASSIFIED_AS", risk["id"]), (risk["id"], "APPLIES_FROM", date["id"])]
                if row["exception_conditions_met"]:
                    nodes.append(ex | {"type": "Exception"})
                    rels.append((ex["id"], "MAY_EXEMPT", point["id"]))
                    for cid in row["confirmed_ids"] or []:
                        condition = next(n for n in source_data["nodes"] if n["id"] == cid)
                        nodes.append(condition | {"type": condition["label"]})
                        reltype = "REQUIRES_ANY" if condition["label"] == "ExceptionTask" else (
                            "CONSIDERED_WITH" if cid == "exception_no_material_influence" else "REQUIRES_ALL"
                        )
                        rels.extend([(ex["id"], reltype, cid), ("audit_facts", "CONFIRMS", cid)])
                    if row["profiling_override"]:
                        profiling_node = {"id": "audit_profiling", "label": "Profiling", "type": "Profiling", "title": "The system profiles natural persons", "source": "User-provided screening facts", "article": "Article 6(3)"}
                        nodes.append(profiling_node)
                        rels.extend([("audit_facts", "ASSERTS", "audit_profiling"), ("audit_profiling", "OVERRIDES", ex["id"])])
                output["paths"].append(_path(nodes, rels, CLASSIFICATION_QUERY, conclusion="High-risk Annex III classification" if is_high else "Article 6(3) exception conditions met", high_risk=is_high))
                output["risks"].append({"id": row["risk_id"], "risk_id": row["risk_id"], "title": row["risk_title"], "source": row["risk_source"], "article": row["risk_article"], "is_high_risk": is_high, "area_id": row["area_id"], "point_id": row["point_id"], "point_code": row["point_code"]})
                if not is_high and row["exception_conditions_met"] and not row["profiling_override"]:
                    follow_ups = connection.execute(EXCEPTION_FOLLOW_UP_QUERY, {"point_id": row["point_id"]}).fetchall()
                    for record in follow_ups:
                        duty_row = dict(record)
                        duty = next(n for n in source_data["nodes"] if n["id"] == duty_row["obligation_id"])
                        provider = next(n for n in source_data["nodes"] if n["id"] == duty_row["role_id"])
                        article_node = next(n for n in source_data["nodes"] if n["id"] == duty_row["article_id"])
                        date_node = next(n for n in source_data["nodes"] if n["id"] == duty_row["date_id"])
                        exception_node = next(n for n in source_data["nodes"] if n["id"] == duty_row["exception_id"])
                        point_node = next(n for n in source_data["nodes"] if n["id"] == duty_row["point_id"])
                        follow_nodes = [fact | {"type": "AuditFact"}, point_node | {"type": "AnnexIIIPoint"}, exception_node | {"type": "Exception"}, duty | {"type": "Obligation"}, provider | {"type": "Role"}, article_node | {"type": "Article"}, date_node | {"type": "ApplicationDate"}]
                        follow_rels = [
                            ("audit_facts", "SELECTS_POINT", point_node["id"]),
                            (exception_node["id"], "MAY_EXEMPT", point_node["id"]),
                            (exception_node["id"], "REQUIRES", duty["id"]),
                            (duty["id"], "BINDS", provider["id"]),
                            (duty["id"], "DEFINED_IN", article_node["id"]),
                            (duty["id"], "APPLIES_FROM", date_node["id"]),
                        ]
                        output["paths"].append(_path(follow_nodes, follow_rels, EXCEPTION_FOLLOW_UP_QUERY, conclusion="Article 6(3) provider follow-up obligation"))
                        output["obligations"].append({
                            "id": duty_row["obligation_id"], "label": "Obligation", "obligation_id": duty_row["obligation_id"],
                            "title": duty_row["title"], "summary": duty_row["summary"], "article": duty_row["article_text"],
                            "source": duty_row["source"], "applies_from": duty_row["applies_from"], "role_id": duty_row["role_id"],
                        })

        selected_risk_ids = set(annex_high_ids)
        if profile.annex_i_eligible:
            selected_risk_ids.add("high_risk_annex_i")
            category = next(n for n in source_data["nodes"] if n["id"] == "high_risk_annex_i")
            dateid = "date_annex_i"
            date = next(n for n in source_data["nodes"] if n["id"] == dateid)
            output["paths"].append(_path([fact | {"type": "AuditFact"}, category | {"type": "RiskCategory"}, date | {"type": "ApplicationDate"}], [("audit_facts", "SELECTS_CATEGORY", category["id"]), (category["id"], "APPLIES_FROM", dateid)], CLASSIFICATION_QUERY, conclusion="High-risk Annex I product classification", high_risk=True))
            output["risks"].append({"id": category["id"], "risk_id": category["id"], "title": category["title"], "source": category["source"], "article": category["article"], "is_high_risk": True})

        if selected_risk_ids:
            obligation_rows: list[tuple[dict[str, Any], str]] = []
            if "high_risk_annex_iii" in selected_risk_ids:
                obligation_rows.extend(
                    (dict(row), OBLIGATION_QUERY)
                    for row in connection.execute(OBLIGATION_QUERY, {
                        "role_id": role_id,
                        "risk_ids": sorted(selected_risk_ids),
                        "art27_applies": profile.deployer_is_public_body or profile.deployer_provides_public_services,
                        "art86_applies": profile.affected_person_explanation_trigger,
                        "art27_points": sorted(
                            (selected_point_codes - {"2"})
                            if (profile.deployer_is_public_body or profile.deployer_provides_public_services)
                            else (selected_point_codes & {"5(b)", "5(c)"})
                        ),
                    }).fetchall()
                )
            if "high_risk_annex_i" in selected_risk_ids:
                obligation_rows.extend(
                    (dict(row), ANNEX_I_OBLIGATION_QUERY)
                    for row in connection.execute(ANNEX_I_OBLIGATION_QUERY, {"role_id": role_id}).fetchall()
                )
            for row, obligation_query in obligation_rows:
                obligation = next(n for n in source_data["nodes"] if n["id"] == row["obligation_id"])
                risk = next(n for n in source_data["nodes"] if n["id"] == row["risk_id"])
                role = next(n for n in source_data["nodes"] if n["id"] == row["role_id"])
                article = next(n for n in source_data["nodes"] if n["id"] == row["article_id"])
                date = next((n for n in source_data["nodes"] if n["id"] == row["date_id"]), None)
                path_nodes = [fact | {"type": "AuditFact"}]
                if row.get("area_id"):
                    area = next(n for n in source_data["nodes"] if n["id"] == row["area_id"])
                    point = next(n for n in source_data["nodes"] if n["id"] == row["point_id"])
                    path_nodes.extend([point | {"type": "AnnexIIIPoint"}, area | {"type": "AnnexIIIArea"}])
                    rels = [("audit_facts", "SELECTS_POINT", point["id"]), (point["id"], "PART_OF", area["id"]), (area["id"], "CLASSIFIED_AS", risk["id"])]
                else:
                    rels = [("audit_facts", "SELECTS_CATEGORY", risk["id"])]
                path_nodes.extend([risk | {"type": "RiskCategory"}, obligation | {"type": "Obligation"}, role | {"type": "Role"}, article | {"type": "Article"}])
                rels.extend([(risk["id"], "REQUIRES", obligation["id"]), (obligation["id"], "BINDS", role["id"]), (obligation["id"], "DEFINED_IN", article["id"])])
                if date:
                    path_nodes.append(date | {"type": "ApplicationDate"})
                    rels.append((obligation["id"], "APPLIES_FROM", date["id"]))
                output["paths"].append(_path(path_nodes, rels, obligation_query, conclusion="Applicable obligation"))
                output["obligations"].append({"id": row["obligation_id"], "label": "Obligation", "obligation_id": row["obligation_id"], "title": row["title"], "summary": row["summary"], "article": row["article_text"], "source": row["source"], "applies_from": row["applies_from"], "risk_id": row["risk_id"]})

        gpai_queries = [(GPAI_DOCUMENTATION_QUERY, "Applicable GPAI provider obligation")] if profile.uses_gpai_model else []
        if profile.uses_gpai_model and profile.gpai_systemic_risk:
            gpai_queries.append((GPAI_SYSTEMIC_QUERY, "Systemic-risk GPAI provider obligation"))
        for gpai_query, conclusion in gpai_queries:
            for record in connection.execute(gpai_query).fetchall():
                row = dict(record)
                model = next(n for n in source_data["nodes"] if n["id"] == row["model_id"])
                obligation = next(n for n in source_data["nodes"] if n["id"] == row["obligation_id"])
                role = next(n for n in source_data["nodes"] if n["id"] == row["role_id"])
                article = next(n for n in source_data["nodes"] if n["id"] == row["article_id"])
                date = next((n for n in source_data["nodes"] if n["id"] == row["date_id"]), None)
                path_nodes = [fact | {"type": "AuditFact"}, model | {"type": "ModelCategory"}, obligation | {"type": "Obligation"}, role | {"type": "Role"}, article | {"type": "Article"}]
                reltype = "MAY_REQUIRE" if conclusion.startswith("Systemic-risk") else "REQUIRES"
                rels = [("audit_facts", "USES_MODEL", model["id"]), (model["id"], reltype, obligation["id"])]
                if reltype == "MAY_REQUIRE":
                    rels.append(("audit_facts", "ASSERTS_SYSTEMIC_RISK", obligation["id"]))
                rels.extend([(obligation["id"], "BINDS", role["id"]), (obligation["id"], "DEFINED_IN", article["id"])])
                if date:
                    path_nodes.append(date | {"type": "ApplicationDate"})
                    rels.append((obligation["id"], "APPLIES_FROM", date["id"]))
                output["paths"].append(_path(path_nodes, rels, gpai_query, conclusion=conclusion))
                output["obligations"].append({"id": row["obligation_id"], "label": "Obligation", "obligation_id": row["obligation_id"], "title": row["title"], "summary": row["summary"], "article": row["article_text"], "source": row["source"], "applies_from": row["applies_from"], "risk_id": row["model_id"]})

        prohibition_rows = [dict(row) for row in connection.execute(PROHIBITION_QUERY).fetchall()]
        for row in prohibition_rows:
            practice = next(n for n in source_data["nodes"] if n["id"] == row["practice_id"])
            date = next(n for n in source_data["nodes"] if n["id"] == row["date_id"])
            umbrella = next(n for n in source_data["nodes"] if n["id"] == "prohibited_practices")
            output["paths"].append(_path([fact | {"type": "AuditFact"}, umbrella | {"type": "RiskCategory"}, practice | {"type": "ProhibitedPractice"}, date | {"type": "ApplicationDate"}], [("audit_facts", "SELECTS_PRACTICE", practice["id"]), (umbrella["id"], "INCLUDES", practice["id"]), (practice["id"], "APPLIES_FROM", date["id"])], PROHIBITION_QUERY, conclusion="Potentially prohibited Article 5 practice"))
            output["prohibitions"].append({"id": row["practice_id"], "label": "ProhibitedPractice", **row})

        transparency_rows = [dict(row) for row in connection.execute(TRANSPARENCY_QUERY, {"role_id": role_id}).fetchall()]
        for row in transparency_rows:
            duty = next(n for n in source_data["nodes"] if n["id"] == row["obligation_id"])
            role = next(n for n in source_data["nodes"] if n["id"] == role_id)
            article = next(n for n in source_data["nodes"] if n["id"] == row["article_id"])
            date = next((n for n in source_data["nodes"] if n["id"] == row["date_id"]), None)
            nodes = [fact | {"type": "AuditFact"}, duty | {"type": "Obligation"}, role | {"type": "Role"}, article | {"type": "Article"}]
            rels = [("audit_facts", "TRIGGERS", duty["id"]), (duty["id"], "BINDS", role_id), (duty["id"], "DEFINED_IN", article["id"])]
            if date:
                nodes.append(date | {"type": "ApplicationDate"})
                rels.append((duty["id"], "APPLIES_FROM", date["id"]))
            output["paths"].append(_path(nodes, rels, TRANSPARENCY_QUERY, conclusion="Article 50 transparency obligation"))
            output["transparency"].append({"id": row["obligation_id"], "label": "Obligation", "obligation_id": row["obligation_id"], "title": row["title"], "summary": row["summary"], "article": row["article_text"], "source": row["source"], "applies_from": row["applies_from"]})

        baseline = dict(connection.execute(MINIMAL_BASELINE_QUERY, {"role_id": role_id}).single())
        baseline_category = next(n for n in source_data["nodes"] if n["id"] == baseline["category_id"])
        literacy = next(n for n in source_data["nodes"] if n["id"] == baseline["obligation_id"])
        baseline_role = next(n for n in source_data["nodes"] if n["id"] == baseline["role_id"])
        literacy_article = next(n for n in source_data["nodes"] if n["id"] == baseline["article_id"])
        literacy_date = next(n for n in source_data["nodes"] if n["id"] == baseline["date_id"])
        amendment_date = next(n for n in source_data["nodes"] if n["id"] == baseline["amendment_date_id"])
        voluntary_code = next(n for n in source_data["nodes"] if n["id"] == baseline["code_id"])
        code_article = next(n for n in source_data["nodes"] if n["id"] == baseline["code_article_id"])
        baseline_nodes = [fact | {"type": "AuditFact"}, baseline_category | {"type": "RiskCategory"}, literacy | {"type": "Obligation"}, baseline_role | {"type": "Role"}, literacy_article | {"type": "Article"}, literacy_date | {"type": "ApplicationDate"}, amendment_date | {"type": "ApplicationDate"}, voluntary_code | {"type": "VoluntaryCode"}, code_article | {"type": "Article"}]
        baseline_rels = [
            ("audit_facts", "SCREENED_AS", baseline_category["id"]),
            (baseline_category["id"], "REQUIRES", literacy["id"]),
            (literacy["id"], "BINDS", baseline_role["id"]),
            (literacy["id"], "DEFINED_IN", literacy_article["id"]),
            (literacy["id"], "APPLIES_FROM", literacy_date["id"]),
            (literacy["id"], "AMENDED_FROM", amendment_date["id"]),
            (baseline_category["id"], "OFFERS_OPTIONAL_CODE", voluntary_code["id"]),
            (voluntary_code["id"], "DEFINED_IN", code_article["id"]),
        ]
        output["paths"].append(_path(baseline_nodes, baseline_rels, MINIMAL_BASELINE_QUERY, conclusion="Article 4 AI literacy baseline and voluntary Article 95 code"))
        output["obligations"].append({
            "id": baseline["obligation_id"], "label": "Obligation", "obligation_id": baseline["obligation_id"],
            "title": baseline["title"], "summary": baseline["summary"], "article": baseline["article_text"],
            "source": baseline["source"], "applies_from": baseline["applies_from"], "role_id": baseline["role_id"],
        })
        output["related_sources"].append({
            "id": baseline["code_id"], "label": "VoluntaryCode", "title": baseline["code_title"],
            "summary": baseline["code_summary"], "article": baseline["code_article"], "source": baseline["code_source"],
        })
    return output
