"""Native vs WebAssembly parity for the Relate decision layer.

Generates several hundred read-only Cypher queries over the decision layer (every Annex III point, every
Obligation, Article, Role, risk class, prohibited practice and application date; as-of date filters around
each AI Act milestone; aggregations, ORDER BY, OPTIONAL MATCH, variable-length and shortest paths, temporal,
string, list and float functions) and runs each one on:

* native relate-db (Python) over an in-memory store loaded from web/public/decision.cypher;
* the vendored WebAssembly build (web/public/relate-wasm) in Node, loaded the way
  web/components/RelateConsole.tsx loads it, over the same decision.cypher;
* native relate-db over the real data/ai_act.rl (read-only) for the queries that only project scalar
  properties of decision-layer labels (the .rl also holds the official-text layer, embeddings and
  search_text, so whole nodes and unlabelled patterns legitimately differ there).

Results are canonicalised (rows sorted when the query has no ORDER BY, node/relationship/path values
reduced to labels + properties + ids, temporal values to ISO-8601 strings, int and float kept distinct)
and compared. Writes submission/parity_wasm.json and submission/parity_wasm.md.

    python -m scripts.parity_wasm            # full run
    python -m scripts.parity_wasm --limit 40 # first 40 queries only (used by the fast test)
"""

from __future__ import annotations

import argparse
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable

import relate

ROOT = Path(__file__).resolve().parents[1]
DECISION_CYPHER = ROOT / "web" / "public" / "decision.cypher"
WASM_DIR = ROOT / "web" / "public" / "relate-wasm"
RUNNER = ROOT / "scripts" / "parity_wasm_runner.mjs"
LEGAL_DB = ROOT / "data" / "ai_act.rl"
JSON_REPORT = ROOT / "submission" / "parity_wasm.json"
MD_REPORT = ROOT / "submission" / "parity_wasm.md"

# Dates either side of each application milestone of the AI Act (and the Digital Omnibus moves).
AS_OF_DATES = [
    "2024-08-01", "2025-02-01", "2025-02-02", "2025-02-03", "2025-08-01", "2025-08-02",
    "2026-07-27", "2026-08-01", "2026-08-02", "2026-12-01", "2026-12-02", "2027-08-02",
    "2027-12-01", "2027-12-02", "2028-08-01", "2028-08-02", "2028-08-03",
]


# --------------------------------------------------------------------------------------------------
# Loading


def decision_statements(script: str) -> list[str]:
    """Split decision.cypher into statements (one per line, `;`-terminated; `//` lines are comments)."""
    statements = []
    for line in script.splitlines():
        line = line.strip()
        if line and not line.startswith("//"):
            statements.append(line[:-1] if line.endswith(";") else line)
    return statements


def load_native(script: str) -> relate.Connection:
    connection = relate.connect(":memory:")
    for statement in decision_statements(script):
        connection.execute(statement)
    return connection


# --------------------------------------------------------------------------------------------------
# Query generation


class Query(dict):
    """id, category, cypher, ordered (top-level ORDER BY with a total order), rl (comparable on ai_act.rl)."""


def _lit(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _ids(connection: relate.Connection, label: str) -> list[str]:
    rows = connection.execute(f"MATCH (n:{label}) RETURN n.id AS id ORDER BY id").fetchall()
    return [str(row["id"]) for row in rows]


def generate_queries(connection: relate.Connection) -> list[Query]:
    queries: list[Query] = []

    def add(category: str, cypher: str, *, ordered: bool = False, rl: bool = True,
            params: dict[str, Any] | None = None) -> None:
        query = Query(id=f"q{len(queries) + 1:03d}", category=category, cypher=cypher, ordered=ordered, rl=rl)
        if params is not None:
            query["params"] = params
        queries.append(query)

    points = _ids(connection, "AnnexIIIPoint")
    obligations = _ids(connection, "Obligation")
    articles = _ids(connection, "Article")
    roles = _ids(connection, "Role")
    areas = _ids(connection, "AnnexIIIArea")
    risks = _ids(connection, "RiskCategory")
    practices = _ids(connection, "ProhibitedPractice")
    dates = _ids(connection, "ApplicationDate")
    guidance = _ids(connection, "CommissionGuidance")

    for point in points:
        p = _lit(point)
        add("annex_iii_point", f"MATCH (p:AnnexIIIPoint {{id: {p}}})-[:PART_OF]->(a:AnnexIIIArea)-[:CLASSIFIED_AS]->(r:RiskCategory) "
            "RETURN p.point_code AS point, a.id AS area, a.title AS area_title, r.id AS risk, r.title AS verdict")
        add("annex_iii_point", f"MATCH (p:AnnexIIIPoint {{id: {p}}})-[:APPLIES_FROM]->(d:ApplicationDate) "
            "RETURN d.id AS date_id, d.effective_date AS effective, d.schedule AS schedule")
        add("annex_iii_point", f"MATCH (p:AnnexIIIPoint {{id: {p}}})-[:APPLIES_FROM]->(d:ApplicationDate) "
            "OPTIONAL MATCH chain = (d)-[:SUPERSEDED_BY*1..3]->(:ApplicationDate) "
            "RETURN d.id AS date_id, [n IN nodes(chain) | n.effective_date] AS chain_dates")
        add("annex_iii_point", f"MATCH p = (point:AnnexIIIPoint {{id: {p}}})-[:PART_OF]->(area:AnnexIIIArea)"
            "-[:CLASSIFIED_AS]->(risk:RiskCategory)-[:APPLIES_FROM]->(date:ApplicationDate) "
            "WHERE NOT EXISTS { MATCH (date)-[:SUPERSEDED_BY]->(:ApplicationDate) } "
            "RETURN [n IN nodes(p) | n.id] AS path, risk.title AS verdict, date.effective_date AS applies_from")
        add("annex_iii_point_nodes", f"MATCH (p:AnnexIIIPoint {{id: {p}}}) RETURN p", rl=False)
        add("annex_iii_point_nodes", f"MATCH path = (:AnnexIIIPoint {{id: {p}}})-[:PART_OF]->(:AnnexIIIArea)"
            "-[:CLASSIFIED_AS]->(:RiskCategory) RETURN path, length(path) AS hops", rl=False)
        add("annex_iii_point", f"MATCH (p:AnnexIIIPoint {{id: {p}}}) OPTIONAL MATCH (e:Exception)-[:MAY_EXEMPT]->(p) "
            "OPTIONAL MATCH (g:CommissionGuidance)-[:GUIDES|EXEMPLIFIES|EXEMPLIFIES_BOUNDARY]->(p) "
            "WITH p, e, g ORDER BY g.id RETURN p.id AS point, e.id AS exception, collect(DISTINCT g.id) AS guidance")
        add("annex_iii_point", f"MATCH (:AnnexIIIPoint {{id: {p}}})-[:PART_OF]->(:AnnexIIIArea)-[:CLASSIFIED_AS]->"
            "(:RiskCategory)-[:REQUIRES]->(o:Obligation)-[:BINDS]->(role:Role) "
            "RETURN role.intake_code AS role, count(DISTINCT o) AS duties ORDER BY role", ordered=True)

    for obligation in obligations:
        o = _lit(obligation)
        add("obligation", f"MATCH (o:Obligation {{id: {o}}}) OPTIONAL MATCH (o)-[:BINDS]->(r:Role) "
            "RETURN o.id AS duty, r.intake_code AS role ORDER BY role", ordered=True)
        add("obligation", f"MATCH (o:Obligation {{id: {o}}}) OPTIONAL MATCH (o)-[:DEFINED_IN]->(a:Article) "
            "RETURN o.article AS cited, a.id AS article, a.title AS title, o.effective_date AS effective")
        add("obligation", f"MATCH (o:Obligation {{id: {o}}})-[:APPLIES_FROM]->(d:ApplicationDate) "
            "OPTIONAL MATCH (d)-[:SUPERSEDED_BY]->(n:ApplicationDate) "
            "RETURN d.id AS date_id, d.effective_date AS original, n.effective_date AS superseded_by")
        add("obligation", f"MATCH (r:RiskCategory)-[rel:REQUIRES|INCLUDES]->(o:Obligation {{id: {o}}}) "
            "RETURN r.id AS risk, type(rel) AS via")
        add("obligation_nodes", f"MATCH (o:Obligation {{id: {o}}}) OPTIONAL MATCH (o)-[b:BINDS]->(r:Role) RETURN o, b, r",
            rl=False)
        add("obligation", f"MATCH (o:Obligation {{id: {o}}}) "
            "OPTIONAL MATCH (o)-[:ENSURED_BY]->(x:Obligation) OPTIONAL MATCH (y:Obligation)-[:ENSURED_BY]->(o) "
            "RETURN o.id AS duty, count(DISTINCT x) AS ensured_by, count(DISTINCT y) AS ensures, "
            "size([(o)-[:APPLIES_FROM]->(d:ApplicationDate) | d.id]) AS dates, o.needs_review AS needs_review")

    for article in articles:
        a = _lit(article)
        add("article", f"MATCH (a:Article {{id: {a}}}) OPTIONAL MATCH (n:Obligation)-[:DEFINED_IN]->(a) "
            "WITH a, n ORDER BY n.id RETURN a.article AS article, count(n) AS defined, collect(n.id) AS obligations")
        add("article", f"MATCH (a:Article {{id: {a}}}) OPTIONAL MATCH (a)<-[:DEFINED_IN]-(o:Obligation)-[:BINDS]->(r:Role) "
            "RETURN a.id AS article, r.intake_code AS role, count(o) AS duties")
        add("article", f"MATCH (l:Law)-[:HAS_PROVISION]->(a:Article {{id: {a}}}) "
            "RETURN l.id AS law, a.title AS title, a.source_url AS url, a.valid_from AS valid_from, a.needs_review AS review")

    for role in roles:
        r = _lit(role)
        add("role", f"MATCH (o:Obligation)-[:BINDS]->(r:Role {{id: {r}}}) RETURN o.id AS duty, o.article AS article "
            "ORDER BY duty", ordered=True)
        add("role", f"MATCH (o:Obligation)-[:BINDS]->(r:Role {{id: {r}}}) "
            "RETURN o.effective_date AS effective, count(*) AS duties ORDER BY effective", ordered=True)
        add("role", f"MATCH (r:Role {{id: {r}}}) RETURN r.title AS title, COUNT {{ (r)<-[:BINDS]-(:Obligation) }} AS duties, "
            "r.intake_code AS code")
        add("role", f"MATCH (o:Obligation)-[:BINDS]->(:Role {{id: {r}}}) MATCH (o)-[:DEFINED_IN]->(a:Article) "
            "RETURN a.article AS article, count(o) AS duties ORDER BY duties DESC, article LIMIT 5", ordered=True)

    for area in areas:
        a = _lit(area)
        add("area", f"MATCH (p:AnnexIIIPoint)-[:PART_OF]->(a:AnnexIIIArea {{id: {a}}}) "
            "RETURN p.point_code AS point ORDER BY point", ordered=True)
        add("area", f"MATCH (a:AnnexIIIArea {{id: {a}}}) UNWIND a.intake_code AS code "
            "RETURN a.title AS title, code, size(a.summary) AS summary_length")
        add("area", f"MATCH (law:Law)-[:DEFINES]->(a:AnnexIIIArea {{id: {a}}})-[:CLASSIFIED_AS]->(r:RiskCategory) "
            "RETURN law.id AS law, r.id AS risk, COUNT { (a)<-[:PART_OF]-(:AnnexIIIPoint) } AS points")

    for risk in risks:
        r = _lit(risk)
        add("risk", f"MATCH (r:RiskCategory {{id: {r}}}) OPTIONAL MATCH (r)-[:REQUIRES]->(o:Obligation) "
            "RETURN r.title AS risk, count(o) AS required")
        add("risk", f"MATCH (r:RiskCategory {{id: {r}}}) OPTIONAL MATCH (r)-[:APPLIES_FROM]->(d:ApplicationDate) "
            "OPTIONAL MATCH (d)-[:SUPERSEDED_BY]->(n:ApplicationDate) "
            "RETURN d.id AS date_id, d.effective_date AS original, coalesce(n.effective_date, d.effective_date) AS current")
        add("risk", f"MATCH (r:RiskCategory {{id: {r}}}) OPTIONAL MATCH (r)-[:REQUIRES]->(o:Obligation)-[:BINDS]->(role:Role) "
            "WITH role.intake_code AS role, o.id AS duty ORDER BY role, duty "
            "RETURN role, collect(duty) AS duties ORDER BY role", ordered=True)
        add("risk", f"MATCH (r:RiskCategory {{id: {r}}}) OPTIONAL MATCH (r)-[:HAS_TRANSITION]->(t:Transition) "
            "RETURN r.id AS risk, t.id AS transition, t.transition_date AS transition_date")

    for practice in practices:
        pr = _lit(practice)
        add("prohibited", f"MATCH (pp:ProhibitedPractice {{id: {pr}}})-[:APPLIES_FROM]->(d:ApplicationDate) "
            "RETURN pp.practice_code AS code, pp.article AS article, d.effective_date AS from")
        add("prohibited", f"MATCH (r:RiskCategory)-[:INCLUDES]->(pp:ProhibitedPractice {{id: {pr}}}) "
            "OPTIONAL MATCH (g:CommissionGuidance)-[:GUIDES]->(pp) RETURN r.id AS risk, g.id AS guidance")

    for date in dates:
        d = _lit(date)
        add("application_date", f"MATCH (d:ApplicationDate {{id: {d}}}) OPTIONAL MATCH (x)-[:APPLIES_FROM]->(d) "
            "RETURN d.effective_date AS effective, x.kind AS kind, count(x) AS nodes")
        add("application_date", f"MATCH (d:ApplicationDate {{id: {d}}}) "
            "OPTIONAL MATCH (v:LegalVersion)-[:GOVERNS_APPLICATION]->(d) OPTIONAL MATCH (d)-[:SUPERSEDED_BY*1..]->(later:ApplicationDate) "
            "RETURN d.id AS date_id, v.id AS version, later.id AS later, "
            "duration.inDays(date(d.effective_date), date(coalesce(later.effective_date, d.effective_date))).days AS moved_days")
        add("application_date_nodes", f"MATCH (d:ApplicationDate {{id: {d}}}) RETURN d, date(d.effective_date) AS as_date",
            rl=False)

    for item in guidance:
        g = _lit(item)
        add("guidance", f"MATCH (g:CommissionGuidance {{id: {g}}}) OPTIONAL MATCH (g)-[rel]->(t) "
            "RETURN g.guidance_kind AS kind, type(rel) AS rel, t.id AS target")

    for as_of in AS_OF_DATES:
        x = _lit(as_of)
        add("as_of", "MATCH (o:Obligation) WHERE o.effective_date <= $as_of RETURN count(o) AS in_force",
            params={"as_of": as_of})
        add("as_of", "MATCH (p:AnnexIIIPoint)-[:APPLIES_FROM]->(d:ApplicationDate) "
            "WHERE NOT EXISTS { MATCH (d)-[:SUPERSEDED_BY]->(:ApplicationDate) } "
            f"AND date(d.effective_date) <= date({x}) RETURN count(DISTINCT p) AS high_risk_points_applicable")
        add("as_of", "MATCH (pp:ProhibitedPractice)-[:APPLIES_FROM]->(d:ApplicationDate) "
            f"WHERE d.effective_date <= {x} RETURN pp.practice_code AS code ORDER BY code", ordered=True)
        add("as_of", "MATCH (o:Obligation)-[:BINDS]->(r:Role) WHERE date(o.effective_date) <= date($as_of) "
            "RETURN r.intake_code AS role, count(o) AS duties ORDER BY role", ordered=True, params={"as_of": as_of})
        add("as_of", "MATCH (old:ApplicationDate)-[:SUPERSEDED_BY]->(new:ApplicationDate) "
            f"RETURN old.id AS original, old.effective_date <= {x} AS original_passed, "
            f"new.effective_date <= {x} AS current_passed ORDER BY original", ordered=True)
        add("as_of", f"MATCH (n:LegalNode) WHERE n.valid_from <= {x} AND (n.valid_to IS NULL OR n.valid_to > {x}) "
            f"AND n.recorded_from <= {x} RETURN n.kind AS kind, count(*) AS valid ORDER BY kind", ordered=True, rl=False)
        add("as_of", f"MATCH (d:ApplicationDate) WHERE d.effective_date >= {x} "
            f"RETURN d.id AS date_id, duration.between(date({x}), date(d.effective_date)).days AS days_left, "
            f"duration.between(date({x}), date(d.effective_date)).months AS months_left ORDER BY date_id", ordered=True)
        add("as_of", "MATCH (r:RiskCategory)-[:APPLIES_FROM]->(d:ApplicationDate) "
            "OPTIONAL MATCH (d)-[:SUPERSEDED_BY]->(n:ApplicationDate) WITH r, coalesce(n, d) AS current "
            f"RETURN r.id AS risk, CASE WHEN current.effective_date <= {x} THEN 'applies' ELSE 'not yet' END AS status "
            "ORDER BY risk", ordered=True)

    # Global shapes: aggregations, ordering, paging, functions, variable-length and shortest paths.
    globals_: list[tuple[str, bool, bool]] = [
        ("MATCH (n) RETURN n.kind AS kind, count(*) AS nodes ORDER BY kind", True, False),
        ("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS rels ORDER BY type", True, False),
        ("MATCH (a)-[r]->(b) RETURN a.kind AS from, type(r) AS type, b.kind AS to, count(*) AS n ORDER BY from, type, to", True, False),
        ("MATCH (n:LegalNode) RETURN count(n) AS nodes, count(DISTINCT n.kind) AS kinds", False, False),
        ("MATCH (o:Obligation) RETURN o.id AS duty ORDER BY duty SKIP 5 LIMIT 10", True, True),
        ("MATCH (o:Obligation) RETURN o.id AS duty ORDER BY duty DESC LIMIT 7", True, True),
        ("MATCH (o:Obligation) RETURN DISTINCT o.effective_date AS effective ORDER BY effective", True, True),
        ("MATCH (o:Obligation) RETURN o.needs_review AS review, count(*) AS n ORDER BY review", True, True),
        ("MATCH (o:Obligation) WITH o.effective_date AS e, collect(o.id) AS ids RETURN e, size(ids) AS n", False, True),
        ("MATCH (o:Obligation) WITH o ORDER BY o.id RETURN collect(o.id)[0..5] AS first_five, head(collect(o.id)) AS first", False, True),
        ("MATCH (o:Obligation) RETURN min(o.effective_date) AS earliest, max(o.effective_date) AS latest", False, True),
        ("MATCH (o:Obligation) WITH size(o.summary) AS s RETURN avg(s) AS avg, sum(s) AS total, min(s) AS min, max(s) AS max, stDev(s) AS sd", False, True),
        ("MATCH (o:Obligation) WITH size(o.summary) AS s RETURN percentileCont(s, 0.5) AS median, percentileDisc(s, 0.9) AS p90, stDevP(s) AS sdp", False, True),
        ("MATCH (p:AnnexIIIPoint) RETURN p.area_code AS area, count(*) AS points ORDER BY points DESC, area", True, True),
        ("MATCH (p:AnnexIIIPoint) RETURN toUpper(p.point_code) AS up, substring(p.id, 10) AS tail, split(p.article, ',')[0] AS head ORDER BY up", True, True),
        ("MATCH (p:AnnexIIIPoint) WHERE p.point_code STARTS WITH '4' OR p.point_code ENDS WITH '(c)' RETURN p.point_code AS code ORDER BY code", True, True),
        ("MATCH (p:AnnexIIIPoint) WHERE p.summary CONTAINS 'biometric' RETURN p.id AS id ORDER BY id", True, True),
        ("MATCH (p:AnnexIIIPoint) WHERE p.point_code =~ '[0-9]\\\\([a-c]\\\\)' RETURN count(p) AS n", False, True),
        ("MATCH (p:AnnexIIIPoint) RETURN replace(p.point_code, '(', '-') AS code, size(p.summary) % 7 AS m, toString(size(p.summary) / 3.0) AS ratio ORDER BY code", True, True),
        ("MATCH (a:AnnexIIIArea) UNWIND a.intake_code AS code RETURN code ORDER BY code", True, True),
        ("MATCH (a:AnnexIIIArea) RETURN a {.id, .title, codes: a.intake_code} AS area ORDER BY area.id", True, True),
        ("MATCH (r:Role) RETURN r {.id, .intake_code} AS role ORDER BY role.id", True, True),
        ("MATCH (law:Law)-[*1..2]->(x) RETURN x.kind AS kind, count(DISTINCT x) AS reachable ORDER BY kind", True, False),
        ("MATCH (law:Law)-[:HAS_PROVISION|DEFINES*1..1]->(x) RETURN count(x) AS n", False, True),
        ("MATCH (p:AnnexIIIPoint {id: 'annex_iii_4a'})-[:APPLIES_FROM]->()-[:SUPERSEDED_BY*0..]->(x:ApplicationDate) RETURN x.id AS id", False, True),
        ("MATCH (p:AnnexIIIPoint {id: 'annex_iii_4a'})-[*1..3]->(x) RETURN DISTINCT x.id AS id ORDER BY id", True, False),
        ("MATCH (a:AnnexIIIPoint {id: 'annex_iii_1a'}), (r:Role {id: 'role_deployer'}) MATCH p = shortestPath((a)-[*..6]-(r)) RETURN length(p) AS hops", False, False),
        ("MATCH (a:AnnexIIIPoint {id: 'annex_iii_1a'}), (r:Role {id: 'role_deployer'}) MATCH p = allShortestPaths((a)-[*..6]-(r)) RETURN count(p) AS paths", False, False),
        ("MATCH (a:AnnexIIIPoint {id: 'annex_iii_4a'}) ((x)-[:PART_OF|CLASSIFIED_AS]->(y)){1,2} (z) RETURN z.id AS reached", False, True),
        ("MATCH (old:ApplicationDate)-[:SUPERSEDED_BY]->(current:ApplicationDate) RETURN old.schedule AS schedule, old.effective_date AS original, current.effective_date AS current", False, True),
        ("MATCH (v:LegalVersion)-[:SUPERSEDED_BY]->(w:LegalVersion) RETURN v.id AS old, w.id AS new, v.valid_to AS valid_to, w.valid_from AS valid_from", False, True),
        ("MATCH (v:LegalVersion) RETURN v ORDER BY v.id", True, False),
        ("MATCH p = (:Exception)-[:REQUIRES_ANY]->(:ExceptionTask) RETURN p", False, False),
        ("MATCH (e:Exception)-[r]->(x) RETURN type(r) AS rel, labels(x) AS labels, count(*) AS n", False, False),
        ("MATCH (pr:Profiling)-[:OVERRIDES]->(e:Exception) RETURN pr.id AS profiling, e.id AS exception, keys(e) AS keys", False, False),
        ("CALL { MATCH (n:Role) RETURN n.id AS x UNION MATCH (n:RiskCategory) RETURN n.id AS x } RETURN x ORDER BY x", True, True),
        ("MATCH (n:Role) RETURN n.id AS x UNION ALL MATCH (n:ModelCategory) RETURN n.id AS x", False, True),
        ("UNWIND range(1, 10) AS i RETURN i, i * 1.5 AS f, i / 3 AS int_div, i % 4 AS m, toFloat(i) / 7 AS ratio", False, True),
        ("RETURN reduce(acc = 0, x IN range(1, 10) | acc + x) AS s, 'abc' =~ 'a.*' AS m, [x IN range(0, 5) WHERE x % 2 = 0 | x * x] AS squares", False, True),
        ("RETURN 1.0 / 3 AS a, 2.0 AS b, 1e-7 AS c, 123456789.123 AS d, toFloat(5) AS e, round(2.5) AS f, sqrt(2) AS g, 10.0 ^ 20 AS h, 0.1 * 3 AS i, -0.0 AS j", False, True),
        ("RETURN date('2026-08-02') AS d, date('2026-08-02') + duration('P1M') AS next_month, date('2027-12-02') > date('2026-08-02') AS later", False, True),
        ("RETURN datetime('2026-08-02T10:00:00Z') AS dt, localdatetime('2026-08-02T10:00:00') AS ldt, localtime('10:11:12') AS lt, duration('P1Y2M3D') AS du", False, True),
        ("RETURN date('2026-08-02').year AS y, date('2026-08-02').month AS m, date('2026-08-02').dayOfWeek AS dow, date('2026-12-02').quarter AS q", False, True),
        ("MATCH (d:ApplicationDate) RETURN d.id AS id, date(d.effective_date) AS date ORDER BY date, id", True, True),
        ("MATCH (d:ApplicationDate) WITH d ORDER BY d.effective_date, d.id RETURN collect(d.effective_date) AS timeline", False, True),
        ("MATCH (o:Obligation) WHERE o.plain_title IS NULL RETURN count(o) AS without_plain_title", False, True),
        ("MATCH (n:LegalNode) WHERE n.review_note IS NOT NULL RETURN n.id AS id, n.review_note AS note ORDER BY id", True, False),
        ("MATCH (o:Obligation) OPTIONAL MATCH (o)-[:ONLY_WHEN]->(c) RETURN o.id AS duty, collect(c.id) AS conditions ORDER BY duty", True, True),
        ("MATCH (o:Obligation)-[:BINDS]->(r:Role) WITH o, collect(r.intake_code) AS roles WHERE size(roles) > 1 RETURN o.id AS duty, size(roles) AS n ORDER BY duty", True, True),
        ("MATCH (o:Obligation) WHERE NOT (o)-[:BINDS]->(:Role) RETURN o.id AS unbound ORDER BY unbound", True, True),
        ("MATCH (o:Obligation) WHERE EXISTS { (o)-[:ENSURED_BY]->(:Obligation) } RETURN o.id AS duty ORDER BY duty", True, True),
        ("MATCH (r:RiskCategory) RETURN r.id AS risk, COUNT { (r)-[:REQUIRES]->() } AS requires, COUNT { (r)-[:INCLUDES]->() } AS includes ORDER BY risk", True, True),
        ("MATCH (a:Article) RETURN a.id AS id ORDER BY toInteger(split(a.id, '_')[1]), id", True, True),
        ("MATCH (a:Article) RETURN coalesce(a.plain_title, a.title) AS title, a.needs_review AS review ORDER BY title", True, True),
        ("MATCH (n:LegalNode) RETURN labels(n) AS labels, count(*) AS n ORDER BY n DESC, labels", True, False),
        ("MATCH (n:LegalNode {id: 'ai_act'}) RETURN properties(n) AS props", False, False),
        ("MATCH (s:Scope)-[*0..1]-(x) RETURN s.id AS scope, x.id AS neighbour", False, False),
        ("MATCH (m:ModelCategory)-[r]->(x) RETURN m.id AS model, type(r) AS rel, x.id AS target", False, False),
        ("MATCH (n:LegalNode) WHERE n.intake_aliases IS NOT NULL RETURN n.id AS id, n.intake_aliases AS aliases ORDER BY id", True, False),
        ("MATCH (vc:VoluntaryCode) RETURN vc.voluntary AS voluntary, vc.document_status AS status", False, True),
        ("MATCH (n:LegalNode) WHERE n.source CONTAINS '2026/1744' RETURN n.kind AS kind, count(*) AS cited ORDER BY kind", True, False),
        ("MATCH (t:Transition) RETURN t.id AS id, t.transition_date AS date, t.date_label AS label ORDER BY id", True, True),
        ("MATCH (o:Obligation) RETURN o.article AS article, count(*) AS duties ORDER BY duties DESC, article LIMIT 10", True, True),
        ("MATCH (point:AnnexIIIPoint)-[:PART_OF]->(area:AnnexIIIArea) WITH area, count(point) AS points "
         "RETURN area.title AS area, points, points * 100.0 / 25 AS share ORDER BY area", True, True),
        ("MATCH (o:Obligation {id: $id})-[:BINDS]->(r:Role) RETURN r.id AS role ORDER BY role", True, True),
        ("MATCH (p:AnnexIIIPoint) WHERE p.point_code IN $codes RETURN p.id AS id, p.area_code AS area ORDER BY id", True, True),
    ]
    for cypher, ordered, rl in globals_:
        params: dict[str, Any] | None = None
        if "$id" in cypher:
            params = {"id": obligations[0]}
        elif "$codes" in cypher:
            params = {"codes": ["1(a)", "4(a)", "5(b)", "8(a)"]}
        add("global", cypher, ordered=ordered, rl=rl, params=params)
    return queries


# --------------------------------------------------------------------------------------------------
# Canonicalisation


def _temporal_iso(value: Any) -> str:
    if isinstance(value, dt.datetime):
        text = value.isoformat()
        return text[:-6] + "Z" if text.endswith("+00:00") else text
    return value.isoformat()


def _duration_iso(months: int, days: int, seconds: int, nanoseconds: int) -> str:
    years, months = divmod(months, 12)
    text = "P" + (f"{years}Y" if years else "") + (f"{months}M" if months else "") + (f"{days}D" if days else "")
    if seconds or nanoseconds:
        hours, rest = divmod(seconds, 3600)
        minutes, secs = divmod(rest, 60)
        text += "T" + (f"{hours}H" if hours else "") + (f"{minutes}M" if minutes else "")
        if secs or nanoseconds:
            text += f"{secs}.{nanoseconds:09d}".rstrip("0").rstrip(".") + "S"
    return text if text != "P" else "PT0S"


def canon_native(value: Any, ids: bool = True) -> Any:
    if isinstance(value, relate.Node):
        return {"~node": value.id if ids else None, "labels": sorted(value.labels),
                "props": {k: canon_native(v, ids) for k, v in sorted(value.properties.items())}}
    if isinstance(value, relate.Relationship):
        return {"~rel": value.id if ids else None, "type": value.type,
                "start": value.start_node if ids else None, "end": value.end_node if ids else None,
                "props": {k: canon_native(v, ids) for k, v in sorted(value.properties.items())}}
    if isinstance(value, relate.Path):
        nodes, rels = list(value.nodes), list(value.relationships)
        out: list[Any] = []
        for index, node in enumerate(nodes):
            out.append(canon_native(node, ids))
            if index < len(rels):
                out.append(canon_native(rels[index], ids))
        return out
    if isinstance(value, relate.Duration):
        return _duration_iso(value.months, value.days, value.seconds, value.nanoseconds)
    if isinstance(value, (dt.date, dt.time)):
        return _temporal_iso(value)
    if isinstance(value, dict):
        return {str(k): canon_native(v, ids) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [canon_native(v, ids) for v in value]
    return value


def canon_wasm(value: Any, ids: bool = True) -> Any:
    if isinstance(value, dict) and value.get("kind") == "node" and "labels" in value:
        return {"~node": value["id"] if ids else None, "labels": sorted(value["labels"]),
                "props": {k: canon_wasm(v, ids) for k, v in sorted(value.get("properties", {}).items())}}
    if isinstance(value, dict) and value.get("kind") == "relationship" and "type" in value:
        return {"~rel": value["id"] if ids else None, "type": value["type"],
                "start": value["start_node"] if ids else None, "end": value["end_node"] if ids else None,
                "props": {k: canon_wasm(v, ids) for k, v in sorted(value.get("properties", {}).items())}}
    if isinstance(value, dict):
        return {str(k): canon_wasm(v, ids) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return [canon_wasm(v, ids) for v in value]
    return value


def _key(row: Any) -> str:
    return json.dumps(row, sort_keys=True, ensure_ascii=False)


def canon_rows(rows: list[Any], ordered: bool) -> list[Any]:
    return rows if ordered else sorted(rows, key=_key)


def _deep_sorted(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _deep_sorted(v) for k, v in value.items()}
    if isinstance(value, list):
        return sorted((_deep_sorted(v) for v in value), key=_key)
    return value


def _loose(value: Any) -> Any:
    """Equality modulo int/float typing and last-ulp float formatting."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return round(float(value), 9)
    if isinstance(value, dict):
        return {k: _loose(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_loose(v) for v in value]
    return value


def classify(a: dict[str, Any], b: dict[str, Any]) -> str:
    """Explain a difference between two canonical results."""
    if bool(a.get("error")) != bool(b.get("error")):
        return "error on one side only"
    if a["columns"] != b["columns"]:
        return "column names differ"
    if len(a["rows"]) != len(b["rows"]):
        return "row count differs (engine difference)"
    if _key(_deep_sorted(a["rows"])) == _key(_deep_sorted(b["rows"])):
        return "ordering only (row or collect() order)"
    if _loose(a["rows"]) == _loose(b["rows"]):
        return "number formatting only (int/float or float precision)"
    return "values differ (engine difference)"


# --------------------------------------------------------------------------------------------------
# Execution


def run_native(connection: relate.Connection, queries: list[Query], ids: bool = True) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for query in queries:
        start = time.perf_counter()
        try:
            cursor = connection.execute(query["cypher"], query.get("params") or None)
            raw_rows = cursor.fetchall()
            columns = list(cursor.columns)
            rows = [{key: canon_native(row[key], ids) for key in columns} for row in raw_rows]
            result: dict[str, Any] = {"columns": columns, "rows": canon_rows(rows, query["ordered"]), "error": None}
        except Exception as exc:  # noqa: BLE001 - reported as a mismatch, not raised
            result = {"columns": [], "rows": [], "error": f"{type(exc).__name__}: {exc}"}
        result["ms"] = (time.perf_counter() - start) * 1000
        results[query["id"]] = result
    return results


def run_wasm(queries: list[Query], script_path: Path, ids: bool = True) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("node is not on PATH; the WebAssembly side needs Node.js")
    with tempfile.TemporaryDirectory() as tmp:
        query_file = Path(tmp) / "queries.json"
        query_file.write_text(json.dumps([{"id": q["id"], "cypher": q["cypher"], "params": q.get("params")} for q in queries]),
                              encoding="utf-8")
        completed = subprocess.run([node, str(RUNNER), str(WASM_DIR), str(script_path), str(query_file)],
                                   capture_output=True, text=True, encoding="utf-8", check=False, timeout=600)
    if completed.returncode != 0:
        raise RuntimeError(f"WebAssembly runner failed ({completed.returncode}): {completed.stderr[-2000:]}")
    header: dict[str, Any] = {}
    results: dict[str, dict[str, Any]] = {}
    ordered = {q["id"]: q["ordered"] for q in queries}
    for line in completed.stdout.splitlines():
        record = json.loads(line)  # Python's json keeps 1.0 a float and 1 an int, as the wire envelope wrote them
        if record["kind"] == "header":
            header = record
            continue
        envelope = record["envelope"]
        columns = list(envelope.get("columns") or [])
        rows = [{key: canon_wasm(row.get(key), ids) for key in columns} for row in envelope.get("rows") or []]
        results[record["id"]] = {"columns": columns, "rows": canon_rows(rows, ordered[record["id"]]),
                                 "error": envelope.get("error"), "ms": record["ms"]}
    return header, results


def compare(queries: list[Query], left: dict[str, dict[str, Any]], right: dict[str, dict[str, Any]],
            scope: Callable[[Query], bool] = lambda q: True) -> tuple[int, int, list[dict[str, Any]]]:
    identical = 0
    total = 0
    mismatches: list[dict[str, Any]] = []
    for query in queries:
        if not scope(query):
            continue
        total += 1
        a, b = left[query["id"]], right[query["id"]]
        # Compare canonical JSON, not Python ==, so 1 vs 1.0, True vs 1 and 0.0 vs -0.0 stay distinct.
        same = _key([a["columns"], a["rows"], bool(a["error"])]) == _key([b["columns"], b["rows"], bool(b["error"])])
        if same and not a["error"]:
            identical += 1
            continue
        mismatches.append({
            "id": query["id"], "category": query["category"], "cypher": query["cypher"], "params": query.get("params"),
            "explanation": "both engines raised an error" if same else classify(a, b),
            "left_error": a["error"], "right_error": b["error"],
            "left_rows": a["rows"][:5], "right_rows": b["rows"][:5],
        })
    return identical, total, mismatches


def _timing(results: dict[str, dict[str, Any]]) -> dict[str, float]:
    values = [r["ms"] for r in results.values()]
    return {"total_ms": round(sum(values), 1), "median_ms": round(statistics.median(values), 3),
            "max_ms": round(max(values), 2)} if values else {}


def run(limit: int | None = None, write: bool = True, with_rl: bool = True) -> dict[str, Any]:
    script = DECISION_CYPHER.read_text(encoding="utf-8")
    manifest = json.loads(DECISION_CYPHER.with_suffix(".cypher.json").read_text(encoding="utf-8"))
    digest = sha256(script.encode("utf-8")).hexdigest()

    start = time.perf_counter()
    native = load_native(script)
    native_load_ms = (time.perf_counter() - start) * 1000
    queries = generate_queries(native)
    if limit is not None:
        queries = queries[:limit]

    native_results = run_native(native, queries)
    native.close()
    header, wasm_results = run_wasm(queries, DECISION_CYPHER)
    if header.get("load_errors"):
        raise RuntimeError(f"decision.cypher failed to load in WebAssembly: {header['load_errors'][:3]}")
    identical, total, mismatches = compare(queries, native_results, wasm_results)

    report: dict[str, Any] = {
        "summary": f"{identical}/{total} queries identical",
        "identical": identical,
        "total": total,
        "decision_cypher": {"sha256": digest, "manifest_sha256": manifest.get("sha256"),
                            "graph_version": manifest.get("graph_version"), "nodes": manifest.get("nodes"),
                            "relationships": manifest.get("relationships"), "wasm_sha256": header.get("sha256")},
        "engines": {"native": f"relate-db {getattr(relate, '__version__', None) or _dist_version()} (Python {sys.version.split()[0]})",
                    "wasm": f"@relate/relate-wasm {header.get('wasm_version')} (Node {header.get('node')})"},
        "timings": {"native_load_ms": round(native_load_ms, 1), "wasm_load_ms": round(header.get("load_ms", 0.0), 1),
                    "native_queries": _timing(native_results), "wasm_queries": _timing(wasm_results)},
        "categories": {},
        "canonicalisation": [
            "rows sorted by their canonical JSON when the query has no total top-level ORDER BY",
            "nodes -> {id, sorted labels, properties}; relationships -> {id, type, start, end, properties}; paths -> alternating node/relationship list",
            "dates/times/datetimes -> ISO-8601 strings (UTC offset +00:00 written as Z); durations -> ISO-8601 (P..Y..M..DT..H..M..S)",
            "int and float kept distinct (1 != 1.0); floats compared exactly as each engine printed them",
            "both sides executed the SAME web/public/decision.cypher; native ids and WASM ids compared verbatim",
        ],
        "mismatches": mismatches,
    }
    for query in queries:
        bucket = report["categories"].setdefault(query["category"], {"total": 0, "identical": 0})
        bucket["total"] += 1
        bucket["identical"] += int(query["id"] not in {m["id"] for m in mismatches})

    if with_rl and LEGAL_DB.exists():
        rl_connection = relate.connect(str(LEGAL_DB), read_only=True)
        try:
            rl_results = run_native(rl_connection, queries, ids=False)
        finally:
            rl_connection.close()
        rl_identical, rl_total, rl_mismatches = compare(queries, rl_results, wasm_results, scope=lambda q: bool(q["rl"]))
        report["ai_act_rl"] = {
            "summary": f"{rl_identical}/{rl_total} decision-layer queries identical between native data/ai_act.rl and WASM decision.cypher",
            "identical": rl_identical, "total": rl_total,
            "note": "Only queries that project scalar properties of explicitly labelled decision-layer nodes are in scope: "
                    "the .rl also holds the official-text layer and embedding/search_text properties.",
            "timings": _timing(rl_results),
            "mismatches": rl_mismatches,
        }
    report["queries"] = [{"id": q["id"], "category": q["category"], "cypher": q["cypher"], "params": q.get("params"),
                          "ordered": q["ordered"], "rows": len(native_results[q["id"]]["rows"]),
                          "native_ms": round(native_results[q["id"]]["ms"], 3), "wasm_ms": round(wasm_results[q["id"]]["ms"], 3)}
                         for q in queries]
    if write:
        JSON_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        MD_REPORT.write_text(render_markdown(report), encoding="utf-8")
    return report


def _dist_version() -> str:
    from importlib.metadata import version

    return version("relate-db")


def render_markdown(report: dict[str, Any]) -> str:
    t = report["timings"]
    lines = [
        "# Native vs WebAssembly parity (Relate decision layer)",
        "",
        f"**Native vs WASM parity: {report['identical']}/{report['total']} read-only queries identical.**",
        "",
        f"- Native: {report['engines']['native']}, in-memory store loaded from `web/public/decision.cypher`.",
        f"- WebAssembly: {report['engines']['wasm']}, `new RelateDb()` + `executeScript(decision.cypher)` as in `web/components/RelateConsole.tsx`.",
        f"- Data: `decision.cypher` sha256 `{report['decision_cypher']['sha256'][:16]}…` "
        f"({report['decision_cypher']['nodes']} nodes, {report['decision_cypher']['relationships']} relationships, "
        f"graph_version `{report['decision_cypher']['graph_version']}`); the manifest hash "
        f"{'matches' if report['decision_cypher']['sha256'] == report['decision_cypher']['manifest_sha256'] else 'DOES NOT match'}.",
        f"- Timings: load native {t['native_load_ms']} ms, WASM {t['wasm_load_ms']} ms; queries native "
        f"{t['native_queries'].get('total_ms')} ms total (median {t['native_queries'].get('median_ms')} ms), WASM "
        f"{t['wasm_queries'].get('total_ms')} ms total (median {t['wasm_queries'].get('median_ms')} ms).",
    ]
    if "ai_act_rl" in report:
        lines.append(f"- Real store: {report['ai_act_rl']['summary']}. {report['ai_act_rl']['note']}")
    lines += ["", "Reproduce: `python -m scripts.parity_wasm` (needs Node.js). Full results: `submission/parity_wasm.json`.",
              "", "## Coverage", "", "| Category | Identical |", "| --- | --- |"]
    for name, bucket in sorted(report["categories"].items()):
        lines.append(f"| {name} | {bucket['identical']}/{bucket['total']} |")
    lines += ["", "## Canonicalisation", ""] + [f"- {item}" for item in report["canonicalisation"]]
    lines += ["", "## Mismatches", ""]
    all_mismatches = [("native decision.cypher vs WASM", m) for m in report["mismatches"]]
    all_mismatches += [("native ai_act.rl vs WASM", m) for m in report.get("ai_act_rl", {}).get("mismatches", [])]
    if not all_mismatches:
        lines.append("None. No query raised an error on either side.")
    for where, mismatch in all_mismatches:
        lines += [f"- `{mismatch['id']}` ({where}, {mismatch['category']}): **{mismatch['explanation']}**",
                  f"  - `{mismatch['cypher']}`"]
        if mismatch.get("note"):
            lines.append(f"  - {mismatch['note']}")
    lines += ["", "## Notes", "",
              "- The WebAssembly side is the vendored build, unchanged; the Node runner (`scripts/parity_wasm_runner.mjs`) only "
              "replaces the browser `fetch` of `relate_bg.wasm` with `initSync` on the file bytes, and embeds each wire "
              "envelope verbatim so number formatting is compared as the engine wrote it.",
              "- Queries without a total ORDER BY are compared as row multisets; `collect()` lists are compared in the order "
              "returned (most collect queries sort first with `WITH ... ORDER BY`).",
              f"- {report['total'] - report.get('ai_act_rl', {}).get('total', report['total'])} queries are out of scope for the "
              "`data/ai_act.rl` comparison because they return whole nodes/paths/ids or match unlabelled neighbours: the "
              ".rl holds the official-text layer too (e.g. `ModelCategory` also has `USES_TERM` edges to Article 3 "
              "`Definition` nodes there), so those differences are data scope, not engine behaviour."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=None, help="run only the first N generated queries")
    parser.add_argument("--no-write", action="store_true", help="do not write submission/parity_wasm.{json,md}")
    parser.add_argument("--no-rl", action="store_true", help="skip the comparison against data/ai_act.rl")
    args = parser.parse_args(argv)
    report = run(limit=args.limit, write=not args.no_write, with_rl=not args.no_rl)
    print(f"Native vs WASM parity: {report['summary']}")
    if "ai_act_rl" in report:
        print(report["ai_act_rl"]["summary"])
    t = report["timings"]
    print(f"native {t['native_queries'].get('total_ms')} ms, wasm {t['wasm_queries'].get('total_ms')} ms over {report['total']} queries")
    for mismatch in report["mismatches"] + report.get("ai_act_rl", {}).get("mismatches", []):
        print(f"  {mismatch['id']} [{mismatch['category']}] {mismatch['explanation']}: {mismatch['cypher'][:120]}")
    return 0 if report["identical"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
