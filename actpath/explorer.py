"""Safe read-only Cypher console helpers for the graph explorer."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import relate

from actpath.graph_audit import _native_path, _node
from scripts.build_graph import DEFAULT_DATABASE

MAX_QUERY_ROWS = 200
EXPLAIN_CONCLUSION_QUERY = """
MATCH p=(pt:AnnexIIIPoint {point_code: $code})-[*1..5]->(d:ApplicationDate)
RETURN p, pt.point_code AS point_code, d.effective_date AS effective_date, d.title AS date_title
LIMIT 25
""".strip()
PORTFOLIO_DEPENDENCY_QUERY = """
MATCH p=(s:AISystem)-[:DEPENDS_ON*1..3]->(up)
RETURN p, s.name AS system, up.name AS upstream_system
LIMIT 25
""".strip()
SHORTEST_SYSTEM_OBLIGATION_QUERY = """
MATCH p = SHORTEST 1
  (system:AISystem {name: 'CandidateMatch'})-[:APPLIES_RULE]->(obligation:LegalRef {kind: 'Obligation'})
RETURN p, system.name AS system, obligation.title AS obligation, obligation.article AS article
LIMIT 25
""".strip()
_FORBIDDEN = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|ALTER|TRUNCATE|LOAD|CALL|FOREACH)\b", re.I)
_START_READ = re.compile(r"^\s*(MATCH|OPTIONAL\s+MATCH|UNWIND|WITH|RETURN)\b", re.I)


def _without_literals_and_comments(query: str) -> str:
    """Mask strings and comments so guard keywords are checked as Cypher syntax."""
    def mask(pattern: str, text: str, flags: int = 0) -> str:
        return re.sub(pattern, lambda match: " " * len(match.group()), text, flags=flags)

    query = mask(r"/\*.*?\*/", query, re.S)
    query = mask(r"//[^\r\n]*", query)
    return mask(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", query)


def prepare_read_only_query(query: str) -> str:
    """Reject non-read queries and cap result sizes before execution."""
    if not query.strip():
        raise ValueError("Enter a Cypher read query.")
    masked = _without_literals_and_comments(query)
    if ";" in masked:
        raise ValueError("Run one Cypher statement at a time; semicolons are not allowed.")
    if _FORBIDDEN.search(masked):
        raise ValueError("This console only allows read-only Cypher. Write clauses and procedures are blocked.")
    if not _START_READ.match(masked) or not re.search(r"\bRETURN\b", masked, re.I):
        raise ValueError("Use a read query beginning with MATCH, UNWIND, WITH or RETURN and ending in RETURN.")
    limit = re.search(r"\bLIMIT\s+(\d+)\b", masked, re.I)
    if not limit:
        return query.rstrip() + f"\nLIMIT {MAX_QUERY_ROWS}"
    if int(limit.group(1)) > MAX_QUERY_ROWS:
        return query[:limit.start(1)] + str(MAX_QUERY_ROWS) + query[limit.end(1):]
    return query


def _value(value: Any, query: str, paths: list[dict[str, Any]]) -> Any:
    if isinstance(value, relate.Path):
        path = _native_path(value, query, conclusion="Cypher query result")
        paths.append(path)
        return {"node_ids": [node["id"] for node in path["nodes"]],
                "relationships": [item["type"] for item in path["relationships"]]}
    if isinstance(value, relate.Node):
        return _node(value)
    if isinstance(value, relate.Relationship):
        return {"type": value.type, "start_node": value.start_node, "end_node": value.end_node}
    if isinstance(value, (list, tuple)):
        return [_value(item, query, paths) for item in value]
    if isinstance(value, dict):
        return {str(key): _value(item, query, paths) for key, item in value.items()}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _table_value(value: Any) -> Any:
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return value


def run_read_only_query(
    query: str,
    database: Path = DEFAULT_DATABASE,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one bounded Cypher read on the canonical graph in Relate read-only mode."""
    database_path = Path(database)
    if not database_path.is_file():
        raise FileNotFoundError(
            f"Relate database not found: {database_path}. Build it with 'python scripts/build_graph.py' or seed the demo workspace."
        )
    safe_query = prepare_read_only_query(query)
    rows: list[dict[str, Any]] = []
    paths: list[dict[str, Any]] = []
    with relate.connect(str(database_path.resolve()), read_only=True) as connection:
        connection.statement_timeout = 5
        cursor = connection.execute(safe_query, params or {})
        columns = list(cursor.keys())
        for record in cursor.fetch(MAX_QUERY_ROWS):
            row = {key: _value(record[key], query, paths) for key in columns}
            rows.append({key: _table_value(value) for key, value in row.items()})
    unique_paths: dict[tuple[str, ...], dict[str, Any]] = {}
    for path in paths:
        unique_paths[tuple(node["id"] for node in path["nodes"])] = path
    return {"query": safe_query, "columns": columns, "rows": rows, "paths": list(unique_paths.values()),
            "truncated": len(rows) >= MAX_QUERY_ROWS}


def profile_read_only_query(query: str, database: Path = DEFAULT_DATABASE) -> dict[str, Any]:
    """Return Relate's execution plan from its CLI while enforcing read-only mode."""
    executable = shutil.which("relate")
    if not executable:
        raise FileNotFoundError("The Relate CLI is required to show PROFILE plans; install it and reopen the app.")
    safe_query = prepare_read_only_query(query)
    completed = subprocess.run(
        [
            executable, "--database", str(Path(database).resolve()), "--read-only",
            "--mode", "envelope", "--timeout", "5s", "-c", f"PROFILE {safe_query}",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, check=False,
    )
    if completed.returncode != 0:
        message = completed.stderr.strip() or completed.stdout.strip() or "Relate PROFILE failed."
        raise RuntimeError(message)
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("The Relate CLI did not return a valid PROFILE envelope.") from exc
    if not isinstance(payload.get("plan"), dict):
        raise RuntimeError("This Relate CLI did not include a PROFILE plan in its response.")
    return {
        "plan": payload["plan"],
        "timings": payload.get("timings", {}),
        "query_type": payload.get("queryType", ""),
    }


def explain_conclusion(point_code: str, database: Path = DEFAULT_DATABASE) -> dict[str, Any]:
    """Traverse variable-length paths from an Annex III point to its application dates."""
    return run_read_only_query(EXPLAIN_CONCLUSION_QUERY, database, params={"code": point_code})


def portfolio_dependency_chains(portfolio_db: Path) -> dict[str, Any]:
    """Traverse variable-length DEPENDS_ON paths across the company portfolio in read-only mode."""
    return run_read_only_query(PORTFOLIO_DEPENDENCY_QUERY, portfolio_db)


def graph_schema(database: Path = DEFAULT_DATABASE) -> dict[str, list[dict[str, Any]]]:
    """Return node-label and relationship-type counts without allowing writes."""
    database_path = Path(database)
    if not database_path.is_file():
        raise FileNotFoundError(
            f"Relate database not found: {database_path}. Build it with 'python scripts/build_graph.py' or seed the demo workspace."
        )
    with relate.connect(str(database_path.resolve()), read_only=True) as connection:
        nodes = [dict(row) for row in connection.execute(
            "MATCH (n) UNWIND labels(n) AS label RETURN label, count(*) AS node_count ORDER BY label"
        ).fetchall()]
        relationships = [dict(row) for row in connection.execute(
            "MATCH ()-[r]->() RETURN type(r) AS relationship_type, count(*) AS relationship_count ORDER BY relationship_type"
        ).fetchall()]
    return {"nodes": nodes, "relationships": relationships}
