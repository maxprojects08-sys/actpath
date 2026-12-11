"""Read-only API additions for the React app: the whole-Act text layer, law changes and modern-Cypher questions.

Every endpoint here only reads the canonical Relate store (opened read-only) and returns the exact
Cypher it ran with its parameters and timing, so the frontend can show how each answer was found.
"""

from __future__ import annotations

import json
import time
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from actpath.db import read_connection
from actpath.presentation import article_sort_key

router = APIRouter()

TEXT_LABELS = ("TextArticle", "TextParagraph", "TextPoint", "TextRecital", "TextAnnex", "Definition")
_HIDDEN = {"embedding", "search_text"}


def _snapshot() -> Any:
    # Imported lazily to avoid a circular import with api.index, which includes this router.
    from api.index import legal_graph_snapshot

    database, _fingerprint = legal_graph_snapshot()
    return database


def _run(cypher: str, params: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    database = _snapshot()
    started = time.perf_counter()
    with read_connection(database) as connection:
        rows = [dict(row) for row in connection.execute(cypher, params).fetchall()]
    elapsed = round((time.perf_counter() - started) * 1000, 3)
    return rows, {"cypher": cypher, "params": params, "rows": len(rows), "ms": elapsed}


def _clean(props: dict[str, Any] | None) -> dict[str, Any]:
    return {key: value for key, value in (props or {}).items() if key not in _HIDDEN}


def _kind(labels: list[str]) -> str:
    for label in labels:
        if label != "LegalNode":
            return label
    return "LegalNode"


class ActHit(BaseModel):
    id: str
    kind: str
    reference: str
    title: str
    snippet: str
    score: float
    source_url: str | None = None


class QueryStep(BaseModel):
    cypher: str
    params: dict[str, Any]
    rows: int
    ms: float


class ActSearchResponse(BaseModel):
    query: str
    hits: list[ActHit]
    steps: list[QueryStep]
    cypher_queries: int


SEARCH_CYPHER = (
    "CALL db.index.fulltext.queryNodes('legal_node_text', $query) YIELD node, score\n"
    "WHERE node:TextArticle OR node:TextParagraph OR node:TextPoint OR node:TextRecital\n"
    "   OR node:TextAnnex OR node:Definition\n"
    "RETURN node.id AS id, labels(node) AS labels, node.article AS reference, node.title AS title,\n"
    "       left(coalesce(node.verbatim_text, node.summary, ''), 320) AS snippet,\n"
    "       node.source_url AS source_url, score\n"
    "ORDER BY score DESC LIMIT $limit"
)


def _lucene(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch == " " else " " for ch in text.lower()).strip()
    words = [word for word in cleaned.split() if word not in {"and", "or", "not", "to"} and len(word) <= 40]
    return " ".join(words[:12])


@router.get("/api/act/search", response_model=ActSearchResponse)
def act_search(q: str = Query(min_length=2, max_length=200), limit: int = Query(default=12, ge=1, le=30)) -> ActSearchResponse:
    """Full-text search over the official wording of the AI Act (text layer only)."""
    query = _lucene(q)
    if not query:
        raise ValueError("Type at least one word to search the Act.")
    rows, step = _run(SEARCH_CYPHER, {"query": query, "limit": limit})
    hits = [ActHit(id=row["id"], kind=_kind(row["labels"]), reference=row["reference"] or "",
                   title=row["title"] or "", snippet=row["snippet"] or "", score=round(float(row["score"]), 3),
                   source_url=row["source_url"]) for row in rows]
    return ActSearchResponse(query=query, hits=hits, steps=[QueryStep(**step)], cypher_queries=1)


class DecisionNode(BaseModel):
    id: str
    label: str
    title: str


class DecisionLayerResponse(BaseModel):
    graph_version: str | None
    nodes: list[DecisionNode]
    links: list[tuple[str, str, str]] = Field(description="[from id, to id, relationship type]")
    steps: list[QueryStep]
    cypher_queries: int


DECISION_NODES_CYPHER = (
    "MATCH (n:LegalNode)\n"
    "WITH n, [l IN labels(n) WHERE l <> 'LegalNode'][0] AS label\n"
    "WHERE NOT (label STARTS WITH 'Text' OR label IN $text_labels)\n"
    "RETURN n.id AS id, label, coalesce(n.title, n.plain_title, n.id) AS title ORDER BY id"
)
DECISION_LINKS_CYPHER = (
    "MATCH (a:LegalNode)-[r]->(b:LegalNode)\n"
    "WHERE a.id IN $ids AND b.id IN $ids\n"
    "RETURN a.id AS source, b.id AS target, type(r) AS type ORDER BY source, target, type"
)


@lru_cache(maxsize=2)
def _decision_layer(database: str, fingerprint: str) -> DecisionLayerResponse:
    """Read once per immutable, fingerprinted store snapshot: the store is opened read-only."""
    del database, fingerprint  # Cache key only; _run reads the current snapshot.
    from actpath.verify import TEXT_LABELS as VERIFY_TEXT_LABELS

    nodes, step_nodes = _run(DECISION_NODES_CYPHER, {"text_labels": sorted(VERIFY_TEXT_LABELS)})
    ids = [str(row["id"]) for row in nodes if row.get("id")]
    links, step_links = _run(DECISION_LINKS_CYPHER, {"ids": ids})
    version_rows, step_version = _run("MATCH (law:Law {id: 'ai_act'}) RETURN law.graph_version AS graph_version", {})
    step_links["params"] = {"ids": f"<the {len(ids)} ids returned by the first query>"}
    return DecisionLayerResponse(
        graph_version=(str(version_rows[0]["graph_version"]) if version_rows else None),
        nodes=[DecisionNode(id=str(row["id"]), label=str(row["label"]), title=str(row["title"] or row["id"])) for row in nodes],
        links=[(str(row["source"]), str(row["target"]), str(row["type"])) for row in links],
        steps=[QueryStep(**step) for step in (step_nodes, step_links, step_version)], cypher_queries=3,
    )


@router.get("/api/graph/decision-layer", response_model=DecisionLayerResponse)
def decision_layer() -> DecisionLayerResponse:
    """The decision layer read live from the store: every node outside the official-text layer and the links between them."""
    from api.index import legal_graph_snapshot

    database, fingerprint = legal_graph_snapshot()
    return _decision_layer(str(database), fingerprint)


class ActNodeRef(BaseModel):
    id: str
    kind: str
    reference: str
    title: str


class GroundedDuty(BaseModel):
    id: str
    plain_title: str
    article: str


class ActNodeResponse(BaseModel):
    id: str
    kind: str
    reference: str
    title: str
    text: str
    source_url: str | None
    ancestors: list[ActNodeRef]
    children: list[ActNodeRef]
    refers_to: list[ActNodeRef]
    referred_by: list[ActNodeRef]
    grounds_duties: list[GroundedDuty]
    steps: list[QueryStep]
    cypher_queries: int


NODE_CYPHER = (
    "MATCH (n:LegalNode {id: $id})\n"
    "OPTIONAL MATCH up = (ancestor:LegalNode)-[:CONTAINS]->{1,4}(n)\n"
    "WITH n, collect(DISTINCT {id: ancestor.id, labels: labels(ancestor), ref: ancestor.article,\n"
    "     title: ancestor.title, depth: length(up)}) AS ancestors\n"
    "RETURN properties(n) AS props, labels(n) AS labels, ancestors,\n"
    "       COUNT { (n)-[:CONTAINS]->() } AS child_count"
)
CHILDREN_CYPHER = (
    "MATCH (n:LegalNode {id: $id})-[:CONTAINS]->(child)\n"
    "RETURN child.id AS id, labels(child) AS labels, child.article AS ref, child.title AS title\n"
    "ORDER BY child.id LIMIT 60"
)
REFS_CYPHER = (
    "MATCH (n:LegalNode {id: $id})-[:REFERS_TO]->(target)\n"
    "RETURN DISTINCT target.id AS id, labels(target) AS labels, target.article AS ref, target.title AS title\n"
    "LIMIT 25"
)
BACKREFS_CYPHER = (
    "MATCH (source)-[:REFERS_TO]->(n:LegalNode {id: $id})\n"
    "RETURN DISTINCT source.id AS id, labels(source) AS labels, source.article AS ref, source.title AS title\n"
    "LIMIT 25"
)
GROUNDS_CYPHER = (
    "MATCH (duty:Obligation)-[:GROUNDED_IN]->(text)\n"
    "WHERE text.id = $id OR EXISTS { (:LegalNode {id: $id})-[:CONTAINS]->{1,3}(text) }\n"
    "RETURN DISTINCT duty.id AS id, duty.plain_title AS plain_title, duty.article AS article\n"
    "ORDER BY article LIMIT 25"
)


def _refs(rows: list[dict[str, Any]]) -> list[ActNodeRef]:
    return [ActNodeRef(id=row["id"], kind=_kind(row["labels"]), reference=row["ref"] or "",
                       title=row["title"] or "") for row in rows if row.get("id")]


@router.get("/api/act/node", response_model=ActNodeResponse)
def act_node(id: str = Query(min_length=1, max_length=120)) -> ActNodeResponse:
    """Read one node of the Act with its place in the text, its cross-references and the duties it creates."""
    rows, step_node = _run(NODE_CYPHER, {"id": id})
    if not rows:
        raise ValueError(f"No node with id '{id}' in the graph.")
    row = rows[0]
    props = _clean(row["props"])
    unique: dict[str, dict[str, Any]] = {}
    for ancestor in row["ancestors"]:
        if ancestor.get("id") and _kind(ancestor["labels"]) != "Law":
            unique[ancestor["id"]] = ancestor
    ancestors = sorted(unique.values(), key=lambda a: -int(a.get("depth") or 0))
    children, step_children = _run(CHILDREN_CYPHER, {"id": id})
    refs, step_refs = _run(REFS_CYPHER, {"id": id})
    backrefs, step_back = _run(BACKREFS_CYPHER, {"id": id})
    grounds, step_grounds = _run(GROUNDS_CYPHER, {"id": id})
    steps = [step_node, step_children, step_refs, step_back, step_grounds]
    return ActNodeResponse(
        id=id, kind=_kind(row["labels"]), reference=str(props.get("article") or props.get("number") or ""),
        title=str(props.get("title") or ""),
        text=str(props.get("verbatim_text") or props.get("summary") or ""),
        source_url=props.get("source_url"),
        ancestors=[ActNodeRef(id=a["id"], kind=_kind(a["labels"]), reference=a.get("ref") or "",
                              title=a.get("title") or "") for a in ancestors],
        children=_refs(children), refers_to=_refs(refs), referred_by=_refs(backrefs),
        grounds_duties=[GroundedDuty(id=g["id"], plain_title=g["plain_title"] or "", article=g["article"] or "")
                        for g in grounds],
        steps=[QueryStep(**step) for step in steps], cypher_queries=len(steps),
    )


class GroundingNode(BaseModel):
    id: str
    type: str
    title: str
    plain_title: str
    article: str
    effective_date: str | None = None
    eurlex_url: str | None = None


class GroundingEdge(BaseModel):
    from_: str = Field(alias="from")
    to: str
    type: str

    model_config = {"populate_by_name": True}


class DutyGroundingResponse(BaseModel):
    duty_id: str
    duty_title: str
    paragraphs: list[dict[str, Any]]
    nodes: list[GroundingNode]
    edges: list[dict[str, str]]
    steps: list[QueryStep]
    cypher_queries: int


GROUNDING_CYPHER = (
    "MATCH ground = (duty:Obligation {id: $duty_id})-[:GROUNDED_IN]->(text)\n"
    "OPTIONAL MATCH container = (article:TextArticle)-[:CONTAINS]->{1,3}(text)\n"
    "OPTIONAL MATCH fine = (duty)-[:PENALISED_BY]->(penalty:Penalty)\n"
    "RETURN duty.id AS duty_id, duty.plain_title AS duty_title, duty.article AS duty_article,\n"
    "       text.id AS text_id, labels(text) AS text_labels, text.article AS text_ref,\n"
    "       left(coalesce(text.verbatim_text, ''), 900) AS wording, text.source_url AS source_url,\n"
    "       [n IN nodes(container) | {id: n.id, ref: n.article, title: n.title, labels: labels(n)}] AS container_nodes,\n"
    "       penalty.id AS penalty_id, penalty.article AS penalty_ref, penalty.title AS penalty_title"
)


@router.get("/api/duty/grounding", response_model=DutyGroundingResponse)
def duty_grounding(duty_id: str = Query(min_length=1, max_length=120)) -> DutyGroundingResponse:
    """Follow a duty down to the exact paragraph of the official text that creates it (GROUNDED_IN / CONTAINS)."""
    rows, step = _run(GROUNDING_CYPHER, {"duty_id": duty_id})
    if not rows:
        raise ValueError(f"Duty '{duty_id}' has no GROUNDED_IN link to the official text.")
    nodes: dict[str, GroundingNode] = {}
    edges: dict[tuple[str, str, str], dict[str, str]] = {}
    paragraphs: list[dict[str, Any]] = []
    first = rows[0]
    nodes[duty_id] = GroundingNode(id=duty_id, type="Obligation", title=first["duty_title"] or duty_id,
                                   plain_title=first["duty_title"] or duty_id, article=first["duty_article"] or "")
    for row in rows:
        text_id = row["text_id"]
        if text_id not in nodes:
            nodes[text_id] = GroundingNode(id=text_id, type=_kind(row["text_labels"]), title=row["text_ref"] or text_id,
                                           plain_title=row["text_ref"] or text_id, article=row["text_ref"] or "",
                                           eurlex_url=row["source_url"])
            paragraphs.append({"id": text_id, "reference": row["text_ref"], "wording": row["wording"],
                               "source_url": row["source_url"]})
        edges[(duty_id, text_id, "GROUNDED_IN")] = {"from": duty_id, "to": text_id, "type": "GROUNDED_IN"}
        chain = row["container_nodes"] or []
        for parent, child in zip(chain, chain[1:]):
            for item in (parent, child):
                if item["id"] not in nodes:
                    nodes[item["id"]] = GroundingNode(id=item["id"], type=_kind(item.get("labels") or ["TextParagraph"]),
                                                      title=item["ref"] or item["id"], plain_title=item["ref"] or item["id"],
                                                      article=item["ref"] or "")
            edges[(parent["id"], child["id"], "CONTAINS")] = {"from": parent["id"], "to": child["id"], "type": "CONTAINS"}
        if row["penalty_id"] and row["penalty_id"] not in nodes:
            nodes[row["penalty_id"]] = GroundingNode(id=row["penalty_id"], type="Penalty", title=row["penalty_title"] or "",
                                                     plain_title=row["penalty_title"] or "", article=row["penalty_ref"] or "")
            edges[(duty_id, row["penalty_id"], "PENALISED_BY")] = {"from": duty_id, "to": row["penalty_id"], "type": "PENALISED_BY"}
    return DutyGroundingResponse(duty_id=duty_id, duty_title=first["duty_title"] or duty_id, paragraphs=paragraphs,
                                 nodes=list(nodes.values()), edges=list(edges.values()),
                                 steps=[QueryStep(**step)], cypher_queries=1)


class LawChangeRequest(BaseModel):
    schedule: str = Field(default="annex_iii", pattern="^[a-z0-9_]{1,40}$")
    current_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$",
                                     description="Pick the superseded date by its current value instead of by schedule.")
    duty_ids: list[str] = Field(default_factory=list, max_length=80)


class LawChangeDuty(BaseModel):
    id: str
    plain_title: str
    article: str
    in_your_result: bool


class LawChangeResponse(BaseModel):
    schedule: str
    amending_act: str
    original_date: str | None
    current_date: str | None
    original_source: str
    current_source: str
    affected_duties: list[LawChangeDuty]
    affected_in_result: int
    path_cypher: str
    steps: list[QueryStep]
    cypher_queries: int


LAW_CHANGE_CYPHER = (
    "MATCH change = (old:ApplicationDate)-[:SUPERSEDED_BY]->(current:ApplicationDate)\n"
    "WHERE CASE WHEN $current_date IS NULL THEN current.schedule = $schedule ELSE current.effective_date = $current_date END\n"
    "MATCH (duty:Obligation)-[:APPLIES_FROM]->(current)\n"
    "WHERE EXISTS { (duty)-[:APPLIES_FROM]->(old) }\n"
    "OPTIONAL MATCH (version:LegalVersion)-[:GOVERNS_APPLICATION]->(current)\n"
    "RETURN current.schedule AS schedule, old.effective_date AS original_date, current.effective_date AS current_date,\n"
    "       old.source AS original_source, current.source AS current_source,\n"
    "       collect(DISTINCT version.title) AS versions,\n"
    "       collect(DISTINCT {id: duty.id, title: duty.plain_title, article: duty.article}) AS duties"
)


@router.post("/api/law-change", response_model=LawChangeResponse)
def law_change(request: LawChangeRequest) -> LawChangeResponse:
    """Show which duties moved when an amendment superseded an application date, read as one graph pattern."""
    rows, step = _run(LAW_CHANGE_CYPHER, {"schedule": request.schedule, "current_date": request.current_date})
    if not rows:
        wanted_date = f"date {request.current_date}" if request.current_date else f"schedule '{request.schedule}'"
        raise ValueError(f"No superseded application date is recorded for {wanted_date}.")
    row = rows[0]
    wanted = set(request.duty_ids)
    duties = sorted(
        (LawChangeDuty(id=d["id"], plain_title=d["title"] or d["id"], article=d["article"] or "",
                       in_your_result=d["id"] in wanted) for d in row["duties"] if d.get("id")),
        key=lambda d: (not d.in_your_result, article_sort_key({"article": d.article})),
    )
    versions = [v for v in row["versions"] if v]
    return LawChangeResponse(
        schedule=row.get("schedule") or request.schedule, amending_act=versions[0] if versions else "Regulation (EU) 2026/1744",
        original_date=row["original_date"], current_date=row["current_date"],
        original_source=row["original_source"] or "", current_source=row["current_source"] or "",
        affected_duties=duties, affected_in_result=sum(1 for d in duties if d.in_your_result),
        path_cypher=LAW_CHANGE_CYPHER, steps=[QueryStep(**step)], cypher_queries=1,
    )


def _natural(expr: str) -> str:
    """Cypher sort keys that put Article 9 before 10 and 26(2) before 26(11)."""
    return f"toInteger(split(split({expr}, ' ')[1], '(')[0]), size({expr}), {expr}"


# Saved questions that show modern Cypher on the same read-only store. They are merged into
# api.index.EXPLORE_QUERIES so /api/explore/queries and /api/explore/run serve them unchanged.
MODERN_EXPLORE_QUERIES: dict[str, dict[str, Any]] = {
    "quantified_path_duties": {
        "title": "Which duties are reachable from Annex III point 4(a) in 1 to 4 hops?",
        "description": "Quantified path pattern: (()-[]->()){1,4} walks the decision layer without fixing the route.",
        "cypher": "MATCH p = (pt:AnnexIIIPoint {point_code: $point_code})(()-[]->()){1,4}(duty:Obligation)-[:BINDS]->(role:Role {id: $role_id})\nRETURN p, duty.plain_title AS duty, duty.article AS article, length(p) AS hops\nORDER BY hops, " + _natural("article") + " LIMIT 40",
        "params": {"point_code": "4(a)", "role_id": "role_deployer"},
        "allowed_params": {"point_code": str, "role_id": str},
        "features": ["Quantified path pattern"],
    },
    "any_shortest_duty": {
        "title": "What is the shortest route from Annex III point 4(a) to the human oversight duty?",
        "description": "ANY SHORTEST returns one shortest path between two legal nodes.",
        "cypher": "MATCH p = ANY SHORTEST (pt:AnnexIIIPoint {point_code: $point_code})-[*1..6]->(duty:Obligation {id: $duty_id})\nRETURN p, length(p) AS hops, [n IN nodes(p) | coalesce(n.article, n.title)] AS route",
        "params": {"point_code": "4(a)", "duty_id": "deployer_human_oversight"},
        "allowed_params": {"point_code": str, "duty_id": str},
        "features": ["ANY SHORTEST"],
    },
    "count_subquery_articles": {
        "title": "Which articles create the most duties?",
        "description": "COUNT { } subqueries rank articles by how many modelled duties are defined in them.",
        "cypher": "MATCH (a:Article)\nWHERE COUNT { (a)<-[:DEFINED_IN]-(:Obligation) } > 0\nRETURN a.article AS article, a.title AS title, COUNT { (a)<-[:DEFINED_IN]-(:Obligation) } AS duties\nORDER BY duties DESC, " + _natural("article") + " LIMIT 12",
        "params": {},
        "allowed_params": {},
        "features": ["COUNT { } subquery"],
    },
    "exists_penalties": {
        "title": "Which deployer duties carry a fine if you ignore them?",
        "description": "EXISTS { } keeps only duties that bind the deployer; each path then reaches a penalty tier in Article 99 or 101.",
        "cypher": "MATCH p = (duty:Obligation)-[:PENALISED_BY]->(penalty:Penalty)\nWHERE EXISTS { (duty)-[:BINDS]->(:Role {id: $role_id}) }\nRETURN p, duty.plain_title AS duty, duty.article AS article, penalty.article AS penalty\nORDER BY " + _natural("article") + " LIMIT 25",
        "params": {"role_id": "role_deployer"},
        "allowed_params": {"role_id": str},
        "features": ["EXISTS { } subquery"],
    },
    "text_layer_grounding": {
        "title": "Which paragraph of the official text creates the human oversight duty?",
        "description": "Crosses from the decision layer into the imported official text: GROUNDED_IN then CONTAINS.",
        "cypher": "MATCH p = (duty:Obligation {id: $duty_id})-[:GROUNDED_IN]->(text)\nOPTIONAL MATCH q = (article:TextArticle)-[:CONTAINS]->{1,3}(text)\nRETURN p, q, text.article AS paragraph, left(text.verbatim_text, 260) AS wording",
        "params": {"duty_id": "deployer_human_oversight"},
        "allowed_params": {"duty_id": str},
        "features": ["Text layer", "Quantified relationship {1,3}"],
    },
}


def register(explore_queries: dict[str, dict[str, Any]]) -> None:
    """Merge the modern-Cypher saved questions into the API's prepared query registry."""
    for query_id, query in MODERN_EXPLORE_QUERIES.items():
        explore_queries.setdefault(query_id, {key: value for key, value in query.items() if key != "features"})


class HeldoutMetric(BaseModel):
    label: str
    count: int
    total: int


class HeldoutMiss(BaseModel):
    id: str
    expected: str
    actual: str
    reason: str


class HeldoutWithAnswers(BaseModel):
    """Second, separately labelled measurement: intake questions answered from each case's own text."""

    label: str
    source: str
    answers_file: str
    cases: int
    verdict_match_before_questions: int
    verdict_match_after_questions: int
    questions_asked: int
    cases_with_questions: int
    unresolved_after_questions: int
    misses: list[HeldoutMiss]


class HeldoutResponse(BaseModel):
    source: str
    summary: str
    metrics: list[HeldoutMetric]
    with_answers: HeldoutWithAnswers | None = None
    cypher_queries: int


@router.get("/api/heldout", response_model=HeldoutResponse)
def heldout() -> HeldoutResponse:
    """Report the held-out natural-language evaluation exactly as written in submission/heldout_eval.md."""
    import re
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "submission" / "heldout_eval.md"
    if not path.is_file():
        raise ValueError("The held-out evaluation report is not available in this deployment.")
    lines = path.read_text(encoding="utf-8").splitlines()
    # The first section is the original measurement (no answers); later "## " sections are reported separately.
    first_section = lines[: next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))]
    summary = next((line for line in first_section if line and not line.startswith(("#", "-", "|"))), "")
    metrics = []
    for line in first_section:
        match = re.match(r"^- (.+?): (\d+)/(\d+)", line)
        if match:
            metrics.append(HeldoutMetric(label=match.group(1), count=int(match.group(2)), total=int(match.group(3))))
    with_answers = None
    answered_path = path.with_suffix(".json")
    if answered_path.is_file():
        data = json.loads(answered_path.read_text(encoding="utf-8"))
        with_answers = HeldoutWithAnswers(
            label="Measured as the app is used: intake questions answered from each case's own text",
            source="submission/heldout_eval.json",
            answers_file="tests/heldout_nl_answers.json",
            **{key: data[key] for key in (
                "cases", "verdict_match_before_questions", "verdict_match_after_questions", "questions_asked",
                "cases_with_questions", "unresolved_after_questions", "misses",
            )},
        )
    return HeldoutResponse(source="submission/heldout_eval.md", summary=summary, metrics=metrics,
                           with_answers=with_answers, cypher_queries=0)


class FactReason(BaseModel):
    fact: str
    node_id: str
    text: str
    article: str


class FactReasonsResponse(BaseModel):
    reasons: dict[str, FactReason]
    cypher: str
    steps: list[QueryStep]
    cypher_queries: int


# Which graph node explains why the wizard asks for each fact. The wording is the node's own summary.
FACT_REASON_NODES = {
    "profiles_natural_persons": "profiling_natural_persons",
    "human_final_decision": "exception_no_material_influence",
}
FACT_REASONS_CYPHER = (
    "MATCH (n:LegalNode) WHERE n.id IN $ids\n"
    "RETURN n.id AS id, n.summary AS text, n.article AS article"
)


@router.get("/api/intake/reasons", response_model=FactReasonsResponse)
def fact_reasons() -> FactReasonsResponse:
    """Explain each wizard question with the summary of the graph node the answer feeds."""
    rows, step = _run(FACT_REASONS_CYPHER, {"ids": sorted(FACT_REASON_NODES.values())})
    by_id = {row["id"]: row for row in rows}
    reasons = {
        fact: FactReason(fact=fact, node_id=node_id, text=str(by_id[node_id]["text"] or ""),
                         article=str(by_id[node_id]["article"] or ""))
        for fact, node_id in FACT_REASON_NODES.items() if node_id in by_id
    }
    return FactReasonsResponse(reasons=reasons, cypher=FACT_REASONS_CYPHER, steps=[QueryStep(**step)], cypher_queries=1)
