"""The in-browser Relate panel runs prepared queries only: few, read-only, bounded and limited."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

from scripts import parity_wasm

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "web" / "public"
QUERIES = PUBLIC / "relate-queries.json"
WORKER = PUBLIC / "relate-worker.js"
CONSOLE = ROOT / "web" / "components" / "RelateConsole.tsx"
MOUNT = ROOT / "web" / "components" / "explore" / "RelateInBrowser.tsx"

MAX_HOPS = 4
MAX_LIMIT = 50
WRITE_WORDS = ("CREATE", "MERGE", "DELETE", "DETACH", "SET", "REMOVE", "DROP", "LOAD", "CALL", "FOREACH")


def _document() -> dict:
    return json.loads(QUERIES.read_text(encoding="utf-8"))


def _prepared() -> list[dict]:
    return _document()["queries"]


def _without_strings(cypher: str) -> str:
    """The query with its string literals emptied, so text inside quotes is never read as syntax."""
    return re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", "''", cypher)


def unbounded_patterns(cypher: str) -> list[str]:
    """Every variable-length or quantified pattern without an explicit upper bound of MAX_HOPS or less."""
    text = _without_strings(cypher)
    problems: list[str] = []
    # "+" is the one-or-more quantifier. The prepared queries need no arithmetic, so none is allowed.
    if "+" in text:
        problems.append("'+' quantifier")
    # Every "*" must be a variable-length bound with an explicit upper end: *n, *m..n or *..n.
    for star in re.finditer(r"\*", text):
        spec = re.sub(r"\s", "", re.match(r"[\s\d.]*", text[star.end():]).group(0))
        bound = re.fullmatch(r"(?:\d*\.\.)?(\d+)", spec)
        if not bound or int(bound.group(1)) > MAX_HOPS:
            problems.append(f"'*{spec}'")
    # Every numeric {m,n} or {n} quantifier needs an upper end. Property maps and subqueries are not numeric.
    for braces in re.finditer(r"\{([^{}]*)\}", text):
        spec = re.sub(r"\s", "", braces.group(1))
        if not spec or not re.fullmatch(r"[\d,]+", spec):
            continue
        bound = re.fullmatch(r"(?:\d*,)?(\d+)", spec)
        if not bound or int(bound.group(1)) > MAX_HOPS:
            problems.append(f"'{{{spec}}}'")
    return problems


def test_there_are_five_to_eight_prepared_queries_with_unique_ids() -> None:
    queries = _prepared()
    assert 5 <= len(queries) <= 8
    ids = [query["id"] for query in queries]
    assert len(set(ids)) == len(ids)
    assert len({query["title"] for query in queries}) == len(queries)
    for query in queries:
        assert set(query) == {"id", "title", "cypher"}
        assert re.fullmatch(r"[a-z][a-z0-9_]*", query["id"])
        assert query["title"].strip() and query["cypher"].strip()


@pytest.mark.parametrize("query", _prepared(), ids=lambda query: query["id"])
def test_prepared_query_is_read_only_bounded_and_limited(query: dict) -> None:
    cypher = query["cypher"]
    text = _without_strings(cypher)
    assert text.lstrip().upper().startswith("MATCH ") and re.search(r"\bRETURN\b", text, re.IGNORECASE)
    assert ";" not in text, "one statement only"
    written = [word for word in WRITE_WORDS if re.search(rf"\b{word}\b", text, re.IGNORECASE)]
    assert not written, f"not read-only: {written}"
    limit = re.search(r"\bLIMIT\s+(\d+)\s*$", text, re.IGNORECASE)
    assert limit, "must end with LIMIT n"
    assert 1 <= int(limit.group(1)) <= MAX_LIMIT
    assert unbounded_patterns(cypher) == []


@pytest.mark.parametrize(
    "cypher",
    [
        "MATCH p=(a)-[*1..6]-(b) RETURN count(p)",  # the query that froze the tab before the worker
        "MATCH (a)-[*]-(b) RETURN a LIMIT 5",
        "MATCH (a)-[:PART_OF*]->(b) RETURN a LIMIT 5",
        "MATCH (a)-[*2..]-(b) RETURN a LIMIT 5",
        "MATCH (a)-[*12..]-(b) RETURN a LIMIT 5",
        "MATCH (a)-[*5]-(b) RETURN a LIMIT 5",
        "MATCH (a)-[]->+(b) RETURN a LIMIT 5",
        "MATCH (a) ((x)-[]->(y))* (b) RETURN a LIMIT 5",
        "MATCH (a)-[]-{1,}(b) RETURN a LIMIT 5",
        "MATCH (a)-[]-{2,9}(b) RETURN a LIMIT 5",
        "MATCH (a)-[]-{7}(b) RETURN a LIMIT 5",
        "MATCH (a) RETURN count(*) LIMIT 5",
    ],
)
def test_the_bound_check_rejects_unbounded_patterns(cypher: str) -> None:
    assert unbounded_patterns(cypher)


@pytest.mark.parametrize(
    "cypher",
    [
        "MATCH (a {id: 'x*y+z'})-[*1..4]-(b) RETURN a LIMIT 5",
        "MATCH (a)-[:PART_OF*..3]->(b) RETURN a LIMIT 5",
        "MATCH (a)-[*2]-(b) RETURN a LIMIT 5",
        "MATCH (a) ((x)-[]->(y)){1,3} (b) WHERE EXISTS { (b)-[]->() } RETURN a LIMIT 5",
        "MATCH p = ANY SHORTEST (a)-[]-{,4}(b) RETURN COUNT { (a)-[]->() } AS n LIMIT 5",
    ],
)
def test_the_bound_check_accepts_bounded_patterns(cypher: str) -> None:
    assert unbounded_patterns(cypher) == []


def test_the_panel_has_no_free_form_cypher() -> None:
    for path in (CONSOLE, MOUNT):
        source = path.read_text(encoding="utf-8")
        for forbidden in ("<textarea", "<input", "contentEditable", "contenteditable"):
            assert forbidden not in source, f"{path.name} must not contain {forbidden}"
    console = CONSOLE.read_text(encoding="utf-8")
    assert 'new Worker(WORKER_URL, { type: "module" })' in console
    # The page never imports the engine and never posts Cypher text: only { type, requestId, id }.
    assert "relate-wasm/relate.js" not in console and ".execute(" not in console
    posted = re.findall(r"postMessage\(\{([^}]*)\}\)", console)
    assert sorted(posted) == [' type: "load", requestId ', ' type: "run", requestId, id ']


def test_the_worker_runs_prepared_queries_by_id_only() -> None:
    worker = WORKER.read_text(encoding="utf-8")
    assert 'import init, { RelateDb } from "/relate-wasm/relate.js";' in worker
    assert "/relate-queries.json" in worker and "/decision.cypher.json" in worker
    # Nothing read from a message is ever executed: the text comes from the fetched file, looked up by id.
    assert "message.cypher" not in worker and "event.data.cypher" not in worker
    assert sorted(set(re.findall(r'message\.type === "([a-z-]+)"', worker))) == ["load", "run"]
    executed = re.findall(r"\.execute\(([^,)]*)", worker)
    assert sorted(set(executed)) == ["cypher", "query.cypher"]


def test_prepared_queries_return_rows_on_the_native_engine() -> None:
    """Native relate-db over the same decision.cypher: every prepared query answers, within its LIMIT."""
    document = _document()
    connection = parity_wasm.load_native((PUBLIC / "decision.cypher").read_text(encoding="utf-8"))
    manifest = json.loads((PUBLIC / "decision.cypher.json").read_text(encoding="utf-8"))
    nodes = connection.execute(document["counts"]["nodes"]).fetchall()
    relationships = connection.execute(document["counts"]["relationships"]).fetchall()
    assert nodes == [{"nodes": manifest["nodes"]}]
    assert relationships == [{"relationships": manifest["relationships"]}]
    for query in document["queries"]:
        rows = connection.execute(query["cypher"]).fetchall()
        limit = int(re.search(r"\bLIMIT\s+(\d+)\s*$", query["cypher"]).group(1))
        assert 1 <= len(rows) <= limit, query["id"]
