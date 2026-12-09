"""Deterministic offline-first 'Ask ActPath' agent with Relate session memory."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time
from typing import Any
from uuid import uuid4

import relate

from actpath.audit import run_audit
from actpath.audit_types import AuditProfile
from actpath.explorer import explain_conclusion, portfolio_dependency_chains, run_read_only_query
from actpath.intake import suggest_analysis_facts
from actpath.portfolio import DEFAULT_PORTFOLIO_DATABASE, law_change_blast_radius
from actpath.retrieval import DEFAULT_DATABASE
from actpath.storage import DEFAULT_AUDIT_DIRECTORY, _legal_references, find_audits_using_article

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SESSIONS_DIRECTORY = ROOT / "data" / "audits" / "sessions"
ARTICLE_PATTERN = re.compile(r"article\s+\d+(?:\([^)]+\))*", re.IGNORECASE)
POINT_CODE_PATTERN = re.compile(r"(?<!\w)([1-8]\([a-e]\)|2)(?!\w)", re.IGNORECASE)
LEGAL_LOOKUP_TERMS = re.compile(
    r"\b(dates?|when|deadlines?|applies|application date|effective date|explain|path|what does|which duties)\b",
    re.IGNORECASE,
)


def route_intent(question: str) -> tuple[str, dict[str, Any]]:
    """Deterministically map a user question to an ActPath tool and arguments."""
    text = question.strip()
    lower = text.casefold()

    if any(phrase in lower for phrase in ("which audit", "which saved audit", "used article", "audits used", "audits touched")):
        match = ARTICLE_PATTERN.search(text)
        article = match.group(0) if match else "Article 26"
        return "find_audits_using_article", {"article": article}

    if any(phrase in lower for phrase in ("blast radius", "law change", "omnibus", "impacted system", "affected system", "portfolio impact")):
        changed_ids: list[str] = []
        if "annex i" in lower and "annex iii" not in lower:
            changed_ids = ["date_annex_i"]
        elif "annex iii" in lower and "annex i" not in lower:
            changed_ids = ["date_annex_iii"]
        else:
            changed_ids = ["date_annex_iii", "date_annex_i"]
        return "law_change_blast_radius", {"changed_legal_ids": changed_ids}

    if re.match(r"^\s*(MATCH|OPTIONAL\s+MATCH|UNWIND|WITH|RETURN)\b", text, re.IGNORECASE):
        return "read_only_explorer", {"mode": "cypher", "query": text}

    if any(phrase in lower for phrase in ("depends_on", "dependency chain", "portfolio chain", "upstream")):
        return "read_only_explorer", {"mode": "portfolio_chains"}

    point_match = POINT_CODE_PATTERN.search(text)
    article_match = ARTICLE_PATTERN.search(text)
    asks_about_law = bool(LEGAL_LOOKUP_TERMS.search(text))
    if point_match and asks_about_law:
        return "read_only_explorer", {"mode": "explain_point", "code": point_match.group(1).lower()}

    if article_match and asks_about_law:
        article = article_match.group(0).casefold()
        query = (
            "MATCH (node:LegalNode) "
            "WHERE toLower(node.article) CONTAINS $article "
            "   OR toLower(node.title) CONTAINS $article "
            "RETURN node.id AS id, node.kind AS type, node.title AS title, "
            "node.article AS article, node.effective_date AS effective_date, node.source AS source "
            "ORDER BY article, id LIMIT 40"
        )
        return "read_only_explorer", {"mode": "cypher", "query": query, "parameters": {"article": article}}

    if any(phrase in lower for phrase in ("cypher", "schema", "node count", "graph stats")):
        return "read_only_explorer", {
            "mode": "cypher",
            "query": "MATCH (n:LegalNode) RETURN n.kind AS label, count(*) AS node_count ORDER BY node_count DESC LIMIT 25",
        }

    return "run_audit", {"description": text}


def plan_with_optional_llm(
    question: str,
    *,
    user_opted_in: bool,
    client: Any = None,
) -> tuple[str, dict[str, Any]]:
    """Optionally route the question via OpenAI Responses after explicit opt-in."""
    if not user_opted_in:
        raise PermissionError("Optional LLM routing requires an explicit user opt-in.")
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key and client is None:
        raise RuntimeError("Set OPENAI_API_KEY to enable optional LLM routing.")
    if client is None:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
    schema = {
        "type": "object",
        "properties": {
            "tool": {
                "type": "string",
                "enum": [
                    "run_audit",
                    "read_only_explorer",
                    "find_audits_using_article",
                    "law_change_blast_radius",
                ],
            },
            "argument": {"type": "string"},
        },
        "required": ["tool", "argument"],
        "additionalProperties": False,
    }
    response = client.responses.create(
        model=os.getenv("ACTPATH_LLM_MODEL", "gpt-6.2-sol"),
        instructions=(
            "Select the single ActPath tool that best answers the user's question and pass the primary string argument "
            "(system description, Cypher/point code, article reference, or changed date ID). Do not decide legal risk."
        ),
        input=question,
        text={"format": {"type": "json_schema", "name": "actpath_agent_route", "strict": True, "schema": schema}},
    )
    payload = json.loads(response.output_text)
    tool = payload["tool"]
    argument = str(payload["argument"]).strip()
    if tool == "find_audits_using_article":
        return tool, {"article": argument or "Article 26"}
    if tool == "law_change_blast_radius":
        ids = [part.strip() for part in argument.split(",") if part.strip()] or ["date_annex_iii", "date_annex_i"]
        return tool, {"changed_legal_ids": ids}
    if tool == "read_only_explorer":
        if re.match(r"^\s*(MATCH|OPTIONAL\s+MATCH|UNWIND|WITH|RETURN)\b", argument, re.IGNORECASE):
            return tool, {"mode": "cypher", "query": argument}
        return tool, {"mode": "explain_point", "code": argument or "4(a)"}
    return "run_audit", {"description": argument or question}


def _execute_tool(
    tool: str,
    args: dict[str, Any],
    *,
    legal_database: Path,
    audit_dir: Path,
    portfolio_db: Path,
) -> tuple[str, dict[str, Any], dict[str, dict[str, str]]]:
    """Run one deterministic ActPath tool and return (summary, payload, touched_refs)."""
    touched: dict[str, dict[str, str]] = {}
    if tool == "find_audits_using_article":
        matches = find_audits_using_article(args["article"], audit_dir)
        for item in matches:
            for ref_id in item.get("matched_refs", []):
                touched.setdefault(ref_id, {"id": ref_id, "article": args["article"], "title": ref_id})
        summary = f"Found {len(matches)} saved audit(s) touching {args['article']}."
        return summary, {"matches": matches}, touched

    if tool == "law_change_blast_radius":
        changed_ids = list(args["changed_legal_ids"])
        impacts = law_change_blast_radius(changed_ids, portfolio_db)
        for cid in changed_ids:
            touched[cid] = {"id": cid, "article": "", "title": cid}
        for item in impacts:
            for ref_id in item.get("matched_legal_ids", []):
                touched.setdefault(ref_id, {"id": ref_id, "article": "", "title": ref_id})
        summary = f"Found {len(impacts)} impacted system(s) in portfolio for {', '.join(changed_ids)}."
        return summary, {"impacts": impacts}, touched

    if tool == "read_only_explorer":
        mode = args.get("mode", "cypher")
        if mode == "portfolio_chains":
            res = portfolio_dependency_chains(portfolio_db)
            summary = f"Returned {len(res['rows'])} portfolio dependency row(s)."
            return summary, res, touched
        if mode == "explain_point":
            res = explain_conclusion(args["code"], legal_database)
            for path in res.get("paths", []):
                for node in path.get("nodes", []):
                    if node.get("id"):
                        touched[node["id"]] = {
                            "id": node["id"],
                            "article": node.get("article", ""),
                            "title": node.get("title", ""),
                        }
            summary = f"Returned {len(res['rows'])} point-to-date row(s) for Annex III point {args['code']}."
            return summary, res, touched
        res = run_read_only_query(args["query"], legal_database, params=args.get("parameters"))
        for path in res.get("paths", []):
            for node in path.get("nodes", []):
                if node.get("id"):
                    touched[node["id"]] = {
                        "id": node["id"],
                        "article": node.get("article", ""),
                        "title": node.get("title", ""),
                    }
        summary = f"Read-only Cypher returned {len(res['rows'])} row(s)."
        return summary, res, touched

    description = args["description"]
    facts = suggest_analysis_facts(description, legal_database)
    profile = AuditProfile(
        system_name="Ask ActPath screening",
        system_description=description,
        intended_purpose=description.split(".", 1)[0].strip() or description,
        annex_iii_points=tuple(facts.get("annex_iii_points", ())),
        annex_i_product=bool(facts.get("annex_i_product")),
        possible_prohibited_practices=tuple(facts.get("possible_prohibited_practices", ())),
        direct_human_interaction=bool(facts.get("direct_human_interaction")),
        generates_synthetic_content=bool(facts.get("generates_synthetic_content")),
        emotion_recognition=bool(facts.get("emotion_recognition")),
        biometric_categorisation=bool(facts.get("biometric_categorisation")),
        public_interest_text=bool(facts.get("public_interest_text")),
        uses_gpai_model=bool(facts.get("uses_gpai_model")),
        provides_gpai_model=bool(facts.get("provides_gpai_model")),
        uses_third_party_gpai_model=bool(facts.get("uses_third_party_gpai_model")),
        deployer_is_employer=bool(facts.get("deployer_is_employer")),
        used_at_workplace=bool(facts.get("used_at_workplace")),
        role=str(facts.get("role") or "deployer"),
    )
    result = run_audit(profile, legal_database)
    for ref_id, meta in _legal_references(result).items():
        touched[ref_id] = {
            "id": ref_id,
            "article": meta.get("article", ""),
            "title": meta.get("title", ""),
        }
    headline = result.risk_categories[0] if result.risk_categories else result.screening_status
    summary = f"{headline} ({len(result.obligations) + len(result.transparency_obligations)} graph-linked duties)."
    return summary, {"result": result, "profile": profile}, touched


def _persist_step(
    session_db: Path,
    session_id: str,
    *,
    tool: str,
    args: dict[str, Any],
    duration_ms: float,
    ok: bool,
    summary: str,
    error: str | None,
    touched_refs: dict[str, dict[str, str]],
    query_runs: list[dict[str, Any]],
) -> int:
    """Append ToolCall -> QueryRun -> TOUCHED LegalRef provenance transactionally."""
    session_db.parent.mkdir(parents=True, exist_ok=True)
    existed_before = session_db.exists()
    try:
        with relate.connect(str(session_db.resolve())) as connection:
            connection.autocommit = False
            try:
                connection.execute("CREATE CONSTRAINT IF NOT EXISTS FOR (tc:ToolCall) REQUIRE tc.id IS UNIQUE")
                connection.execute("CREATE CONSTRAINT IF NOT EXISTS FOR (qr:QueryRun) REQUIRE qr.id IS UNIQUE")
                connection.execute(
                    "MERGE (s:AgentSession {id: $session_id}) "
                    "ON CREATE SET s.created_at = $created_at",
                    {"session_id": session_id, "created_at": datetime.now(timezone.utc).isoformat()},
                )
                count_row = connection.execute(
                    "MATCH (:AgentSession {id: $session_id})-[r:STEP]->(:ToolCall) RETURN count(r) AS n",
                    {"session_id": session_id},
                ).single()
                order = int(count_row["n"]) + 1 if count_row else 1
                tc_id = f"step_{order}_{tool}"
                connection.execute(
                    "MATCH (s:AgentSession {id: $session_id}) "
                    "CREATE (s)-[:STEP {order: $order}]->(tc:ToolCall {"
                    "  id: $tc_id, session_id: $session_id, order: $order, tool: $tool, args_json: $args_json, ms: $ms, ok: $ok, "
                    "  summary: $summary, error: $error"
                    "})",
                    {
                        "session_id": session_id,
                        "order": order,
                        "tc_id": tc_id,
                        "tool": tool,
                        "args_json": json.dumps(args, ensure_ascii=False, sort_keys=True),
                        "ms": duration_ms,
                        "ok": ok,
                        "summary": summary,
                        "error": error,
                    },
                )
                for query_index, run in enumerate(query_runs, start=1):
                    query_id = f"qr_{session_id}_{order}_{query_index}"
                    connection.execute(
                        "MATCH (tc:ToolCall {id: $tc_id}) "
                        "CREATE (tc)-[:RAN {order: $query_order}]->(:QueryRun {"
                        "id: $query_id, name: $name, cypher: $cypher, params_json: $params_json, "
                        "started_at: $started_at, duration_ms: $duration_ms, row_count: $row_count, "
                        "status: $status, error: $query_error})",
                        {
                            "tc_id": tc_id,
                            "query_order": query_index,
                            "query_id": query_id,
                            "name": run.get("name", tool),
                            "cypher": run.get("cypher", ""),
                            "params_json": run.get("params_json", "{}"),
                            "started_at": run.get("started_at", datetime.now(timezone.utc).isoformat()),
                            "duration_ms": float(run.get("duration_ms", duration_ms)),
                            "row_count": int(run.get("row_count", 0)),
                            "status": run.get("status", "succeeded" if ok else "rolled_back"),
                            "query_error": run.get("error") or error,
                        },
                    )
                    refs = run.get("touched_refs") or touched_refs
                    for ref in refs.values():
                        connection.execute(
                            "MATCH (qr:QueryRun {id: $query_id}) "
                            "MERGE (r:LegalRef {id: $ref_id}) "
                            "ON CREATE SET r.article = $article, r.title = $title "
                            "CREATE (qr)-[:TOUCHED]->(r)",
                            {
                                "query_id": query_id,
                                "ref_id": ref["id"],
                                "article": ref.get("article", ""),
                                "title": ref.get("title", ""),
                            },
                        )
                connection.commit()
                return order
            except Exception:
                connection.rollback()
                raise
    except Exception:
        if not existed_before:
            for artifact in session_db.parent.glob(f"{session_db.name}*"):
                artifact.unlink(missing_ok=True)
        raise


def read_agent_session(session_db: Path) -> list[dict[str, Any]]:
    """Read an agent session trajectory from its .rl database in read-only mode."""
    if not session_db.is_file():
        return []
    with relate.connect(str(session_db.resolve()), read_only=True) as connection:
        rows = connection.execute(
            "MATCH (:AgentSession)-[step:STEP]->(tc:ToolCall) "
            "OPTIONAL MATCH (tc)-[:RAN]->(qr:QueryRun) "
            "OPTIONAL MATCH (qr)-[:TOUCHED]->(r:LegalRef) "
            "RETURN step.order AS step_order, tc.tool AS tool, tc.args_json AS args_json, "
            "       tc.ms AS ms, tc.ok AS ok, tc.summary AS summary, tc.error AS error, "
            "       collect(DISTINCT r.id) AS touched_ids, collect(DISTINCT qr.id) AS query_run_ids, "
            "       collect(DISTINCT qr.status) AS query_statuses "
            "ORDER BY step_order"
        ).fetchall()
    return [
        {
            "order": row["step_order"],
            "tool": row["tool"],
            "args_json": row["args_json"],
            "ms": row["ms"],
            "ok": bool(row["ok"]),
            "summary": row["summary"] or "",
            "error": row["error"],
            "touched_ids": sorted(item for item in row["touched_ids"] if item),
            "query_run_ids": sorted(item for item in row["query_run_ids"] if item),
            "query_statuses": sorted(item for item in row["query_statuses"] if item),
        }
        for row in rows
    ]


def ask_actpath(
    question: str,
    *,
    session_id: str | None = None,
    sessions_dir: Path = DEFAULT_SESSIONS_DIRECTORY,
    legal_database: Path = DEFAULT_DATABASE,
    audit_dir: Path = DEFAULT_AUDIT_DIRECTORY,
    portfolio_db: Path = DEFAULT_PORTFOLIO_DATABASE,
    use_llm: bool = False,
    user_opted_in: bool = False,
    llm_client: Any = None,
) -> dict[str, Any]:
    """Route a question, run the ActPath tool, and persist the step in Relate."""
    if not question.strip():
        raise ValueError("Enter a question for Ask ActPath.")
    sid = session_id or str(uuid4())
    session_db = Path(sessions_dir) / f"{sid}.rl"
    if use_llm:
        tool, args = plan_with_optional_llm(question, user_opted_in=user_opted_in, client=llm_client)
    else:
        tool, args = route_intent(question)

    t0 = time.perf_counter()
    ok = True
    error_text: str | None = None
    summary = ""
    payload: dict[str, Any] = {}
    touched_refs: dict[str, dict[str, str]] = {}
    try:
        summary, payload, touched_refs = _execute_tool(
            tool,
            args,
            legal_database=legal_database,
            audit_dir=audit_dir,
            portfolio_db=portfolio_db,
        )
    except Exception as exc:
        ok = False
        error_text = str(exc)
        summary = f"Tool error: {exc}"
    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    audit_result = payload.get("result")
    query_runs = list(getattr(audit_result, "query_runs", []))
    if not query_runs:
        cypher_text = str(args.get("query", ""))
        query_runs = [{
            "name": tool, "cypher": cypher_text,
            "params_json": json.dumps(args.get("parameters", {}), ensure_ascii=False, sort_keys=True),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "duration_ms": duration_ms, "row_count": len(payload.get("rows", [])),
            "status": "succeeded" if ok else "rolled_back", "error": error_text,
            "touched_refs": touched_refs,
        }]
    step_order = _persist_step(
        session_db,
        sid,
        tool=tool,
        args=args,
        duration_ms=duration_ms,
        ok=ok,
        summary=summary,
        error=error_text,
        touched_refs=touched_refs,
        query_runs=query_runs,
    )
    return {
        "session_id": sid,
        "session_db": str(session_db),
        "step_order": step_order,
        "tool": tool,
        "args": args,
        "ok": ok,
        "error": error_text,
        "summary": summary,
        "payload": payload,
        "steps": read_agent_session(session_db),
    }
