"""Query-run provenance helpers for recording Relate Cypher execution."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import relate

FAILED_QUERY_RUNS_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "audits" / "query_failures"


def persist_failed_query_run(run: dict[str, Any], directory: Path | None = None) -> Path:
    """Store a failed query event separately, with no partially written audit graph."""
    destination_dir = Path(directory or FAILED_QUERY_RUNS_DIRECTORY)
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / f"{uuid4()}.rl"
    try:
        with relate.connect(str(destination)) as connection:
            connection.autocommit = False
            try:
                connection.execute(
                    "CREATE (run:QueryRun {id: $id, name: $name, cypher: $cypher, params_json: $params_json, "
                    "started_at: $started_at, duration_ms: $duration_ms, row_count: $row_count, "
                    "status: 'rolled_back', error: $error})",
                    {key: run.get(key) for key in (
                        "id", "name", "cypher", "params_json", "started_at", "duration_ms", "row_count", "error"
                    )},
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
    except Exception:
        for artifact in destination_dir.glob(f"{destination.name}*"):
            artifact.unlink(missing_ok=True)
        raise
    return destination


def _add_ref(refs: dict[str, dict[str, str]], ordered_ids: list[str], legal_id: str,
             *, article: str = "", title: str = "", kind: str = "") -> None:
    if not legal_id:
        return
    if legal_id not in refs:
        ordered_ids.append(legal_id)
        refs[legal_id] = {"id": legal_id, "article": article, "title": title, "kind": kind}
        return
    existing = refs[legal_id]
    if article and not existing["article"]:
        existing["article"] = article
    if title and not existing["title"]:
        existing["title"] = title
    if kind and not existing["kind"]:
        existing["kind"] = kind


def _extract_node_ref(node: relate.Node, refs: dict[str, dict[str, str]], ordered_ids: list[str]) -> None:
    props = node.properties
    legal_id = props.get("id")
    if not isinstance(legal_id, str) or not legal_id:
        return
    labels = [label for label in node.labels if label != "LegalNode"]
    _add_ref(
        refs,
        ordered_ids,
        legal_id,
        article=str(props.get("article") or ""),
        title=str(props.get("title") or ""),
        kind=str(labels[0] if labels else props.get("kind", "")),
    )


def extract_touched_references(rows: list[Any]) -> tuple[list[str], dict[str, dict[str, str]]]:
    """Collect every legal node id and available metadata from Cypher result rows."""
    refs: dict[str, dict[str, str]] = {}
    ordered_ids: list[str] = []
    for row in rows:
        keys = list(row.keys())
        for key in keys:
            value = row[key]
            if isinstance(value, relate.Node):
                _extract_node_ref(value, refs, ordered_ids)
            elif isinstance(value, relate.Path):
                for node in value.nodes:
                    _extract_node_ref(node, refs, ordered_ids)
            elif isinstance(value, str) and value and (key == "id" or key.endswith("_id")):
                if key == "id":
                    _add_ref(
                        refs,
                        ordered_ids,
                        value,
                        article=str(row["article"] or "") if "article" in keys else "",
                        title=str(row["title"] or "") if "title" in keys else "",
                        kind=str(row["label"] or "") if "label" in keys else "",
                    )
                elif key == "current_id":
                    _add_ref(
                        refs,
                        ordered_ids,
                        value,
                        title=str(row["current_title"] or "") if "current_title" in keys else "",
                    )
                else:
                    _add_ref(refs, ordered_ids, value)
    return ordered_ids, refs


def record_query_run(
    connection: Any,
    name: str,
    cypher: str,
    params: dict[str, Any] | None = None,
    query_runs: list[dict[str, Any]] | None = None,
    *,
    single: bool = False,
) -> Any:
    """Execute one Cypher query and optionally append its QueryRun provenance."""
    started_at = datetime.now(timezone.utc).isoformat()
    start_clock = time.perf_counter()
    error_text: str | None = None
    rows: list[Any] = []
    touched_ids: list[str] = []
    touched_refs: dict[str, dict[str, str]] = {}
    try:
        rows = connection.execute(cypher, params or {}).fetchall()
        touched_ids, touched_refs = extract_touched_references(rows)
        return (rows[0] if rows else None) if single else rows
    except Exception as exc:
        error_text = str(exc)
        raise
    finally:
        if query_runs is not None:
            duration_ms = round((time.perf_counter() - start_clock) * 1000.0, 3)
            query_runs.append({
                "id": f"qr_{len(query_runs) + 1}_{name}",
                "name": name,
                "cypher": cypher,
                "params_json": json.dumps(params or {}, ensure_ascii=False, sort_keys=True, default=str),
                "started_at": started_at,
                "duration_ms": duration_ms,
                "row_count": len(rows),
                "error": error_text,
                "status": "rolled_back" if error_text else "succeeded",
                "touched_ids": touched_ids,
                "touched_refs": touched_refs,
            })
            if error_text:
                try:
                    persist_failed_query_run(query_runs[-1])
                except Exception as persist_error:
                    query_runs[-1]["persist_error"] = str(persist_error)
