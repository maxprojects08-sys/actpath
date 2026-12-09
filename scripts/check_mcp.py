"""Smoke-check Relate's read-only MCP stdio tools against a built legal graph."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = ROOT / "data" / "ai_act.rl"


def find_relate() -> str | None:
    """Find the Relate executable, including its documented Windows install location."""
    found = shutil.which("relate")
    if found:
        return found
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        candidate = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "relate" / "relate.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def check_mcp(database: Path = DEFAULT_DATABASE, executable: str | None = None) -> list[str]:
    """Start the read-only server and return the tool names advertised by MCP."""
    executable = executable or find_relate()
    if not executable:
        raise FileNotFoundError("Relate CLI not found; install it from https://relatedb.ai/docs/get-started/install/")
    if not database.is_file():
        raise FileNotFoundError(f"Relate database not found: {database}. Build it with `python scripts/build_graph.py` first.")
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "actpath-mcp-check", "version": "1.0"},
        }},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    payload = "\n".join(json.dumps(message) for message in messages) + "\n"
    completed = subprocess.run(
        [executable, "serve", "--mcp", "stdio", "--database", str(database), "--read-only"],
        input=payload, text=True, capture_output=True, timeout=20, cwd=ROOT, check=False,
    )
    responses = []
    for line in completed.stdout.splitlines():
        try:
            responses.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if completed.returncode:
        raise RuntimeError(f"Relate MCP exited {completed.returncode}: {completed.stderr.strip()}")
    tools_response = next((item for item in responses if item.get("id") == 2), None)
    if not tools_response or tools_response.get("error"):
        raise RuntimeError(f"Relate MCP tools/list failed: {tools_response or completed.stderr.strip()}")
    names = [item["name"] for item in tools_response.get("result", {}).get("tools", [])]
    if not {"get_schema", "read_cypher"}.issubset(names):
        raise RuntimeError(f"Expected read-only MCP tools get_schema and read_cypher, received: {names}")
    return names


def read_cypher_via_mcp(database: Path, statement: str, executable: str | None = None) -> dict:
    """Invoke the advertised read_cypher tool through Relate's MCP stdio protocol."""
    executable = executable or find_relate()
    if not executable:
        raise FileNotFoundError("Relate CLI not found; install it from https://relatedb.ai/docs/get-started/install/")
    if not database.is_file():
        raise FileNotFoundError(f"Relate database not found: {database}. Build it with `python scripts/build_graph.py` first.")
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "actpath-mcp-query", "version": "1.0"},
        }},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "read_cypher", "arguments": {
                "statement": statement, "parameters": {}, "timeout_seconds": 15,
            },
        }},
    ]
    completed = subprocess.run(
        [executable, "serve", "--mcp", "stdio", "--database", str(database), "--read-only"],
        input="\n".join(json.dumps(message) for message in messages) + "\n",
        text=True, capture_output=True, timeout=25, cwd=ROOT, check=False,
    )
    responses = []
    for line in completed.stdout.splitlines():
        try:
            responses.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    response = next((item for item in responses if item.get("id") == 2), None)
    if completed.returncode or not response or response.get("error"):
        detail = response.get("error") if response else completed.stderr.strip()
        raise RuntimeError(f"Relate MCP read_cypher failed: {detail}")
    return response["result"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--relate", help="Path to relate/relate.exe; defaults to PATH and the Windows user install location")
    parser.add_argument("--query", help="Execute a read-only Cypher query through the MCP read_cypher tool")
    args = parser.parse_args()
    if args.query:
        print(json.dumps(read_cypher_via_mcp(args.database, args.query, args.relate), indent=2))
    else:
        print("Read-only Relate MCP tools:", ", ".join(check_mcp(args.database, args.relate)))


if __name__ == "__main__":
    main()
