"""Deterministic, local-only lexical vectors and Relate legal-source retrieval."""

from __future__ import annotations

import hashlib
import math
import re
from datetime import date
from pathlib import Path
from typing import Any

import relate

from actpath.audit_types import AuditProfile
from actpath.db import read_connection
from actpath.query_log import record_query_run

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = ROOT / "data" / "ai_act.rl"
VECTOR_DIMENSIONS = 512
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
MIN_RELATED_TEXT_SCORE = 0.018
# Relate rejects full-text queries with more than 1024 clauses (one per term). Long descriptions,
# doubled by the audit's purpose + description concatenation, are reduced to unique terms in
# first-occurrence order and capped well below that limit.
MAX_FULLTEXT_TERMS = 512
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "may", "must", "of", "on", "or", "that", "the", "their", "them",
    "there", "these", "this", "those", "to", "under", "was", "were", "which", "who", "with", "within",
    "without", "would", "ai", "act", "annex", "iii", "point", "system", "systems", "natural", "person",
    "persons", "people", "risk", "high", "used", "use", "using", "including", "such", "other", "only",
}


def _features(text: str) -> list[str]:
    tokens = [token for token in TOKEN_PATTERN.findall(text.casefold()) if len(token) > 2 and token not in STOP_WORDS]
    return tokens + [f"{left}_{right}" for left, right in zip(tokens, tokens[1:])]


def fulltext_query_text(tokens: list[str]) -> str:
    """Join tokens into a Relate full-text query that stays within the engine's clause limit.

    Queries at or under ``MAX_FULLTEXT_TERMS`` are passed through unchanged, so ordinary inputs
    keep their exact ranking; longer ones keep unique terms in order, up to the cap.
    """
    if len(tokens) > MAX_FULLTEXT_TERMS:
        tokens = list(dict.fromkeys(tokens))[:MAX_FULLTEXT_TERMS]
    return " ".join(tokens)


def hashed_embedding(text: str) -> list[float]:
    """Produce a stable signed feature-hash vector; it uses no network or API key."""
    vector = [0.0] * VECTOR_DIMENSIONS
    for token in _features(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        slot = int.from_bytes(digest[:4], "little") % VECTOR_DIMENSIONS
        sign = 1.0 if digest[4] & 1 else -1.0
        vector[slot] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    if norm:
        vector = [round(value / norm, 7) for value in vector]
    return vector


# Native hybrid fusion (Relate 1.5 preview feature "hybrid-search", enabled in actpath.db): one SEARCH over both indexes,
# fused by the engine with weighted reciprocal rank fusion (WRRF, k = 60, equal weights). The two
# single-index subqueries only report each node's per-index rank and score for display and for the
# intake's vector-confidence threshold; the fused score and order come from the engine.
NATIVE_HYBRID_RETRIEVAL_QUERY = """
CALL {
  MATCH (node:LegalNode)
  SEARCH node IN (VECTOR INDEX legal_node_embedding FOR $embedding LIMIT $candidate_limit) SCORE AS score
  WITH node, score ORDER BY score DESC, node.id
  RETURN collect([node.id, score]) AS vector_hits
}
CALL {
  MATCH (node:LegalNode)
  SEARCH node IN (FULLTEXT INDEX legal_node_text FOR $query LIMIT $candidate_limit) SCORE AS score
  WITH node, score ORDER BY score DESC, node.id
  RETURN collect([node.id, score]) AS fulltext_hits
}
MATCH (node:LegalNode)
SEARCH node IN (COMBINE (VECTOR INDEX legal_node_embedding FOR $embedding LIMIT $candidate_limit,
                         FULLTEXT INDEX legal_node_text FOR $query LIMIT $candidate_limit) USING WRRF)
       SCORE AS rrf_score
WITH node, rrf_score, vector_hits, fulltext_hits,
     head([i IN range(0, size(vector_hits) - 1) WHERE vector_hits[i][0] = node.id]) AS vector_rank,
     head([i IN range(0, size(fulltext_hits) - 1) WHERE fulltext_hits[i][0] = node.id]) AS fulltext_rank
WITH node, rrf_score, vector_rank, fulltext_rank,
     CASE WHEN vector_rank IS NULL THEN null ELSE vector_hits[vector_rank][1] END AS vector_score,
     CASE WHEN fulltext_rank IS NULL THEN null ELSE fulltext_hits[fulltext_rank][1] END AS fulltext_score
OPTIONAL MATCH (node)-[:SUPERSEDED_BY*1..3]->(current)
WHERE NOT (current)-[:SUPERSEDED_BY]->()
WITH node, vector_rank, vector_score, fulltext_rank, fulltext_score, rrf_score,
     head(collect(current)) AS current
RETURN node.id AS id, node.kind AS label, node.title AS title,
       node.summary AS summary, node.search_text AS search_text, node.source AS source, node.article AS article,
       node.effective_date AS effective_date, node.date_label AS date_label,
       vector_rank, vector_score, fulltext_rank, fulltext_score, rrf_score,
       current.id AS current_id, current.title AS current_title,
       (current IS NOT NULL) AS superseded
ORDER BY rrf_score DESC, id
""".strip()

# Hand-written RRF over the same two candidate lists (1 / (61 + zero-based rank) = 1 / (60 + rank)).
# Kept as the test oracle for the native fusion and as the fallback when the preview is unavailable.
HAND_WRITTEN_RRF_QUERY = """
CALL {
  MATCH (node:LegalNode)
  SEARCH node IN (VECTOR INDEX legal_node_embedding FOR $embedding LIMIT $candidate_limit) SCORE AS score
  WITH node, score ORDER BY score DESC, node.id
  WITH collect({node: node, score: score}) AS items
  UNWIND CASE WHEN size(items) = 0 THEN [] ELSE range(0, size(items) - 1) END AS idx
  RETURN items[idx].node AS node, idx AS vector_rank, items[idx].score AS vector_score,
         null AS fulltext_rank, null AS fulltext_score
  UNION ALL
  MATCH (node:LegalNode)
  SEARCH node IN (FULLTEXT INDEX legal_node_text FOR $query LIMIT $candidate_limit) SCORE AS score
  WITH node, score ORDER BY score DESC, node.id
  WITH collect({node: node, score: score}) AS items
  UNWIND CASE WHEN size(items) = 0 THEN [] ELSE range(0, size(items) - 1) END AS idx
  RETURN items[idx].node AS node, null AS vector_rank, null AS vector_score,
         idx AS fulltext_rank, items[idx].score AS fulltext_score
}
WITH node,
     min(vector_rank) AS vector_rank,
     max(vector_score) AS vector_score,
     min(fulltext_rank) AS fulltext_rank,
     max(fulltext_score) AS fulltext_score
WITH node, vector_rank, vector_score, fulltext_rank, fulltext_score,
     (CASE WHEN vector_rank IS NOT NULL THEN 1.0 / (61 + vector_rank) ELSE 0.0 END) +
     (CASE WHEN fulltext_rank IS NOT NULL THEN 1.0 / (61 + fulltext_rank) ELSE 0.0 END) AS rrf_score
OPTIONAL MATCH (node)-[:SUPERSEDED_BY*1..3]->(current)
WHERE NOT (current)-[:SUPERSEDED_BY]->()
WITH node, vector_rank, vector_score, fulltext_rank, fulltext_score, rrf_score,
     head(collect(current)) AS current
RETURN node.id AS id, node.kind AS label, node.title AS title,
       node.summary AS summary, node.search_text AS search_text, node.source AS source, node.article AS article,
       node.effective_date AS effective_date, node.date_label AS date_label,
       vector_rank, vector_score, fulltext_rank, fulltext_score, rrf_score,
       current.id AS current_id, current.title AS current_title,
       (current IS NOT NULL) AS superseded
ORDER BY rrf_score DESC, id
""".strip()


def retrieve_legal_nodes(
    query: str,
    database: Path = DEFAULT_DATABASE,
    limit: int = 5,
    *,
    query_runs: list[dict[str, Any]] | None = None,
    fusion: str = "native",
) -> list[dict[str, Any]]:
    """Search legal nodes in one hybrid Cypher query with RRF fusion and supersession lookup.

    ``fusion="native"`` uses Relate's own ``SEARCH ... COMBINE ... USING WRRF``; ``"hand_written"``
    runs the Cypher RRF oracle over the same candidate lists.
    """
    query_tokens = TOKEN_PATTERN.findall(query.casefold())
    fulltext_query = fulltext_query_text(query_tokens)
    if not fulltext_query:
        return []
    vector = hashed_embedding(query)
    # Retrieve a broad candidate set before fusion so focused legal duties are not
    # displaced by generic umbrella categories that happen to share a few tokens.
    candidate_limit = max(limit * 5, 25)
    params = {"embedding": vector, "query": fulltext_query, "candidate_limit": candidate_limit}
    rows: Any = None
    if fusion == "native":
        try:
            with read_connection(database) as connection:
                rows = record_query_run(connection, "hybrid_retrieval", NATIVE_HYBRID_RETRIEVAL_QUERY, params, query_runs)
        except relate.Error:
            rows = None  # An engine without the hybrid-search preview falls back to the hand-written fusion.
    elif fusion != "hand_written":
        raise ValueError(f"Unknown fusion mode: {fusion!r}")
    if rows is None:
        with read_connection(database) as connection:
            rows = record_query_run(connection, "hybrid_retrieval", HAND_WRITTEN_RRF_QUERY, params, query_runs)
    focused_phrases = [" ".join(pair) for pair in zip(query_tokens, query_tokens[1:]) if len(pair[0]) > 2 and len(pair[1]) > 2]
    unique_query_tokens = {token for token in query_tokens if len(token) > 3}
    relevant: list[dict[str, Any]] = []
    for record in rows:
        item = dict(record)
        item["superseded"] = bool(item.get("superseded"))
        searchable = " ".join(str(item.get(key, "") or "") for key in ("title", "summary", "article", "search_text")).casefold()
        phrase_match = any(phrase in searchable for phrase in focused_phrases)
        item["retrieval_score"] = float(item["rrf_score"]) + (0.03 if phrase_match else 0.0)
        item["lexical_overlap_count"] = sum(1 for token in unique_query_tokens if token in searchable)
        item["lexical_match"] = item["lexical_overlap_count"] >= 2 or phrase_match
        if item["retrieval_score"] >= MIN_RELATED_TEXT_SCORE and item["lexical_match"]:
            relevant.append(item)
    selected = sorted(relevant, key=lambda item: (-item["retrieval_score"], item["id"]))[:limit]
    if query_runs is not None and query_runs:
        kept_ids: list[str] = []
        kept_refs: dict[str, dict[str, str]] = {}
        for item in selected:
            entries = [(
                item["id"],
                {
                    "id": item["id"],
                    "article": str(item.get("article") or ""),
                    "title": str(item.get("title") or ""),
                    "kind": str(item.get("label") or ""),
                },
            )]
            if item.get("current_id"):
                entries.append((
                    item["current_id"],
                    {
                        "id": item["current_id"],
                        "article": "",
                        "title": str(item.get("current_title") or ""),
                        "kind": "",
                    },
                ))
            for ref_id, ref_meta in entries:
                if ref_id not in kept_refs:
                    kept_ids.append(ref_id)
                kept_refs[ref_id] = ref_meta
        query_runs[-1]["touched_ids"] = kept_ids
        query_runs[-1]["touched_refs"] = kept_refs
    return selected


def suggest_annex_iii_points(description: str, database: Path = DEFAULT_DATABASE, limit: int = 3) -> list[dict[str, Any]]:
    """Return the closest concrete Annex III points using the local vector index."""
    if not description.strip():
        return []
    vector = hashed_embedding(description)
    with read_connection(database) as connection:
        rows = connection.execute(
            "MATCH (node:LegalNode) "
            "SEARCH node IN (VECTOR INDEX legal_node_embedding FOR $embedding LIMIT $candidate_limit) SCORE AS score "
            "WHERE node.kind = 'AnnexIIIPoint' "
            "RETURN node.id AS id, node.kind AS label, node.point_code AS point_code, "
            "node.title AS title, node.summary AS summary, node.search_text AS search_text, "
            "node.article AS article, node.source AS source, score AS vector_score "
            "ORDER BY vector_score DESC, point_code LIMIT $limit",
            {"embedding": vector, "candidate_limit": 200, "limit": max(1, min(limit, 3))},
        ).fetchall()
    return [dict(row) for row in rows]


ANNEX_III_MATCH_QUERY = """
CALL {
  MATCH (node:LegalNode)
  SEARCH node IN (VECTOR INDEX legal_node_embedding FOR $embedding LIMIT $candidate_limit) SCORE AS score
  WHERE node.kind = 'AnnexIIIPoint'
  WITH node, score ORDER BY score DESC, node.id
  WITH collect({node: node, score: score}) AS items
  UNWIND CASE WHEN size(items) = 0 THEN [] ELSE range(0, size(items) - 1) END AS idx
  RETURN items[idx].node AS node, idx AS vector_rank, items[idx].score AS vector_score,
         null AS fulltext_rank, null AS fulltext_score
  UNION ALL
  MATCH (node:LegalNode)
  SEARCH node IN (FULLTEXT INDEX legal_node_text FOR $query LIMIT $candidate_limit) SCORE AS score
  WHERE node.kind = 'AnnexIIIPoint'
  WITH node, score ORDER BY score DESC, node.id
  WITH collect({node: node, score: score}) AS items
  UNWIND CASE WHEN size(items) = 0 THEN [] ELSE range(0, size(items) - 1) END AS idx
  RETURN items[idx].node AS node, null AS vector_rank, null AS vector_score,
         idx AS fulltext_rank, items[idx].score AS fulltext_score
}
WITH node, min(vector_rank) AS vector_rank, max(vector_score) AS vector_score,
     min(fulltext_rank) AS fulltext_rank, max(fulltext_score) AS fulltext_score
WITH node, vector_rank, vector_score, fulltext_rank, fulltext_score,
     (CASE WHEN vector_rank IS NOT NULL THEN 1.0 / (61 + vector_rank) ELSE 0.0 END) +
     (CASE WHEN fulltext_rank IS NOT NULL THEN 1.0 / (61 + fulltext_rank) ELSE 0.0 END) AS combined_score
RETURN node.id AS id, node.point_code AS point_code, node.title AS title,
       node.summary AS summary, node.article AS article, vector_score,
       fulltext_score, combined_score
ORDER BY combined_score DESC, point_code
LIMIT $limit
""".strip()


def annex_iii_match_provenance(
    description: str, database: Path = DEFAULT_DATABASE, limit: int = 3,
) -> dict[str, Any]:
    """Return hybrid retrieval evidence for candidate points, without classifying risk."""
    if not description.strip():
        return {"candidates": [], "index_names_used": [], "note": _MATCHING_NOTE, "query_count": 0}
    tokens = TOKEN_PATTERN.findall(description.casefold())
    vector_params: dict[str, Any] = {
        "embedding": hashed_embedding(description),
        "candidate_limit": 200,
        "limit": max(1, min(limit, 3)),
    }
    with read_connection(database) as connection:
        if tokens:
            rows = connection.execute(
                ANNEX_III_MATCH_QUERY,
                vector_params | {"query": fulltext_query_text(tokens)},
            ).fetchall()
            index_names = ["legal_node_embedding", "legal_node_text"]
        else:
            rows = connection.execute(
                "MATCH (node:LegalNode) "
                "SEARCH node IN (VECTOR INDEX legal_node_embedding FOR $embedding LIMIT $candidate_limit) SCORE AS score "
                "WHERE node.kind = 'AnnexIIIPoint' "
                "RETURN node.id AS id, node.point_code AS point_code, node.title AS title, "
                "node.summary AS summary, node.article AS article, score AS vector_score, "
                "null AS fulltext_score, score AS combined_score "
                "ORDER BY vector_score DESC, point_code LIMIT $limit",
                vector_params,
            ).fetchall()
            index_names = ["legal_node_embedding"]
    candidates = []
    for rank, row in enumerate(rows, start=1):
        item = dict(row)
        candidates.append({
            "id": str(item["id"]),
            "point_code": str(item["point_code"]),
            "title": str(item["title"]),
            "vector_score": float(item["vector_score"]) if item.get("vector_score") is not None else None,
            "fulltext_score": float(item["fulltext_score"]) if item.get("fulltext_score") is not None else None,
            "combined_rank": rank,
        })
    return {"candidates": candidates, "index_names_used": index_names, "note": _MATCHING_NOTE, "query_count": 1}


_MATCHING_NOTE = (
    "Hybrid retrieval ranks candidate Annex III points only; the graph-backed screening rules determine the legal risk verdict."
)


def required_obligations(profile: AuditProfile, database: Path = DEFAULT_DATABASE) -> list[dict[str, Any]]:
    """Follow graph relationships from relevant risk categories to obligations."""
    category_codes = list(profile.category_codes)
    if not category_codes:
        return []
    with read_connection(database) as connection:
        rows = connection.execute(
            "MATCH (category:RiskCategory)-[requirement:REQUIRES]->(obligation:Obligation) "
            "WHERE category.intake_code IN $category_codes "
            "RETURN DISTINCT category.id AS category_id, category.title AS category, "
            "category.effective_date AS applies_from, obligation.id AS obligation_id, "
            "obligation.title AS title, obligation.summary AS summary, "
            "obligation.article AS article, obligation.source AS source "
            "ORDER BY applies_from, article, title",
            {"category_codes": category_codes},
        ).fetchall()
    return [dict(row) for row in rows]


def nodes_by_id(node_ids: list[str], database: Path = DEFAULT_DATABASE) -> list[dict[str, Any]]:
    """Fetch exact legal graph nodes when an input selects a specific statutory issue."""
    if not node_ids:
        return []
    with read_connection(database) as connection:
        rows = connection.execute(
            "MATCH (node:LegalNode) WHERE node.id IN $ids "
            "RETURN node.id AS id, node.kind AS label, node.title AS title, "
            "node.summary AS summary, node.source AS source, node.article AS article, "
            "node.effective_date AS effective_date, node.date_label AS date_label ORDER BY node.article, node.id",
            {"ids": sorted(set(node_ids))},
        ).fetchall()
    return [dict(row) for row in rows]


def transition_sources(
    profile: AuditProfile,
    database: Path = DEFAULT_DATABASE,
    *,
    query_runs: list[dict[str, Any]] | None = None,
    as_known_on: date | str | None = None,
) -> list[dict[str, Any]]:
    """Follow explicit graph paths to transition dates relevant to the selected facts."""
    category_codes = list(profile.category_codes)
    if profile.uses_gpai_model:
        category_codes.append("gpai_model_provider")
    if profile.generates_synthetic_content:
        category_codes.append("transparency")
    if not category_codes:
        return []
    with read_connection(database) as connection:
        rows = record_query_run(
            connection,
            "transition_sources",
            "MATCH (category:LegalNode)-[:HAS_TRANSITION]->(transition:Transition) "
            "WHERE category.intake_code IN $category_codes "
            "AND transition.valid_from <= $as_known_on AND transition.recorded_from <= $as_known_on "
            "RETURN transition.id AS id, transition.kind AS label, transition.title AS title, "
            "transition.summary AS summary, transition.source AS source, transition.article AS article, "
            "transition.effective_date AS effective_date, transition.date_label AS date_label "
            "ORDER BY effective_date, id",
            {
                "category_codes": sorted(set(category_codes)),
                "as_known_on": (
                    as_known_on.isoformat() if isinstance(as_known_on, date)
                    else str(as_known_on or profile.as_known_on or date.today())
                ),
            },
            query_runs,
        )
    return [dict(row) for row in rows]


def transparency_obligations(profile: AuditProfile, database: Path = DEFAULT_DATABASE) -> list[dict[str, Any]]:
    """Return Article 50 duties selected by the factual profile, following graph paths."""
    selected = set(profile.transparency_codes)
    if not selected:
        return []
    with read_connection(database) as connection:
        rows = connection.execute(
            "MATCH (category:RiskCategory {id: 'limited_risk_transparency'}) "
            "-[:INCLUDES]->(obligation:Obligation) "
            "WHERE obligation.intake_code IN $codes OR any(code IN $codes WHERE code IN obligation.intake_aliases) "
            "RETURN category.title AS category, obligation.id AS obligation_id, "
            "obligation.title AS title, obligation.summary AS summary, "
            "obligation.article AS article, obligation.effective_date AS applies_from, "
            "obligation.source AS source ORDER BY article",
            {"codes": sorted(selected)},
        ).fetchall()
    return [dict(row) for row in rows]
