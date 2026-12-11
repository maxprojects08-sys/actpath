"""Scripted agent demo: drive the ActPath MCP server over stdio, the way an agent would.

This is a demo of tool use, not an A/B test or an evaluation. No LLM is involved: the sequence of
tool calls for each case is written below by hand. The script starts `scripts/actpath_mcp.py` as a
subprocess and talks to it through a real MCP client session (the `mcp` Python package, stdio
transport): initialize, list_tools, then call_tool for every step.

Writes submission/agent_demo.md (results trimmed for reading) and submission/agent_demo.json (every
result in full). The legal store is opened read-only by the server; the one proposal tool call
writes to a throwaway proposals store in a temporary directory, never to data/.

Run: python -m scripts.agent_demo            (writes both files)
     python -m scripts.agent_demo --check    (exits 1 if the committed .md differs from a fresh run)
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "scripts" / "actpath_mcp.py"
MARKDOWN = ROOT / "submission" / "agent_demo.md"
FULL_JSON = ROOT / "submission" / "agent_demo.json"

# Fields whose values change on every run; they are replaced by a placeholder in both files.
VOLATILE_KEYS = {"elapsed_ms": "<ms>", "ms": "<ms>", "total_ms": "<ms>", "duration_ms": "<ms>"}
VOLATILE_ID_PREFIX = "proposal_"

MAX_ITEMS = 3
MAX_TEXT = 160


@dataclass
class Step:
    tool: str
    arguments: dict[str, Any]
    why: str
    note: str = ""


@dataclass
class Case:
    id: str
    title: str
    request: str
    steps: list[Step] = field(default_factory=list)


CASES = [
    Case(
        id="hiring-deployer",
        title="Hiring: an AI that ranks job applicants, used as a deployer",
        request="We are an employer. We use a vendor's AI to rank job applicants before recruiters see them. What applies to us?",
        steps=[
            Step("screen_system", {
                "system_name": "CandidateRank",
                "system_description": "Ranks incoming job applications and shortlists candidates for recruiters.",
                "intended_purpose": "Rank and shortlist job applicants",
                "role": "deployer", "annex_iii_points": ["4(a)"],
                "profiles_natural_persons": True, "deployer_is_employer": True,
            }, "Screen the system with the facts the user gave: deployer, recruitment (Annex III 4(a)), employer."),
            Step("explain_obligation", {"article": "Article 26"},
                 "The screening returned Article 26 deployer duties; fetch their graph paths to explain them."),
            Step("obligations_as_of", {"role": "deployer", "as_of_date": "2027-12-02"},
                 "Check which deployer duties apply on the Annex III application date.",
                 "This tool returns one row per APPLIES_FROM edge of a duty, including superseded application "
                 "dates (see call 4), so the same duty can appear with more than one date. It is a limitation of "
                 "the tool as it stands; the screening in call 1 reports the current key date."),
            Step("what_changed_between", {"earlier_date": "2026-08-01", "later_date": "2027-12-02"},
                 "Explain why the high-risk date is not 2 August 2026 (superseded application dates)."),
            Step("propose_portfolio_system", {
                "name": "CandidateRank",
                "description": "Vendor AI that ranks job applicants for recruiters.",
                "role": "deployer", "intended_purpose": "Rank and shortlist job applicants",
            }, "Offer to add the system to the AI portfolio; this only creates a pending proposal for a human."),
        ],
    ),
    Case(
        id="cv-tool-profiling",
        title="A CV tool that profiles candidates",
        request="We sell a CV tool. It reformats CVs but also scores candidates' personality from their CV. Is it high-risk?",
        steps=[
            Step("screen_system", {
                "system_name": "CV Insight",
                "system_description": "Formats CVs and scores candidates' personality traits from CV text.",
                "intended_purpose": "Format CVs and profile candidates for recruiters",
                "role": "provider", "annex_iii_points": ["4(a)"], "profiles_natural_persons": True,
            }, "Screen as a provider in recruitment (Annex III 4(a)) that profiles natural persons."),
            Step("explain_obligation", {"article": "Article 6"},
                 "Look up the obligations the graph links to Article 6, to compare with the screening, "
                 "which did not list the Article 6(4) assessment record."),
            Step("obligations_as_of", {"role": "provider", "as_of_date": "2027-12-02"},
                 "List the provider duties in force on the Annex III application date.",
                 "This tool lists every provider-bound duty in the graph whose date has arrived (one row per "
                 "APPLIES_FROM edge), not only the duties of this system; the system-specific list is the "
                 "screening in call 1."),
        ],
    ),
    Case(
        id="customer-chatbot",
        title="A customer chatbot",
        request="We built a customer-support chatbot that talks to customers and writes its own replies. What do we need to do?",
        steps=[
            Step("screen_system", {
                "system_name": "HelpDesk AI",
                "system_description": "Chatbot that answers customer questions and writes replies.",
                "intended_purpose": "Customer support",
                "role": "provider", "direct_human_interaction": True, "generates_synthetic_content": True,
            }, "Screen as a provider of a system that interacts with people and generates text."),
            Step("explain_obligation", {"article": "Article 50"},
                 "The screening returned Article 50 transparency duties; fetch their graph paths."),
        ],
    ),
]


def _normalize(value: Any) -> Any:
    """Replace per-run values (timings, random proposal ids) with placeholders."""
    if isinstance(value, dict):
        return {key: VOLATILE_KEYS[key] if key in VOLATILE_KEYS else _normalize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    if isinstance(value, str) and value.startswith(VOLATILE_ID_PREFIX):
        return "<proposal id>"
    return value


def _result_payload(result: Any) -> tuple[bool, Any]:
    """Decode a CallToolResult: structured content if present, else the JSON text content."""
    if result.structuredContent is not None:
        payload = result.structuredContent
        if isinstance(payload, dict) and set(payload) == {"result"}:
            payload = payload["result"]
    else:
        texts = [item.text for item in result.content if getattr(item, "type", "") == "text"]
        joined = "\n".join(texts)
        try:
            payload = json.loads(joined)
        except json.JSONDecodeError:
            payload = joined
    return bool(result.isError), _normalize(payload)


async def _run_session(proposals_dir: Path) -> dict[str, Any]:
    env = {**os.environ, "ACTPATH_PROPOSALS_DATABASE": str(proposals_dir / "proposals.rl"), "PYTHONPATH": str(ROOT)}
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env, cwd=str(ROOT))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        init = await session.initialize()
        tools = await session.list_tools()
        transcript: dict[str, Any] = {
            "server": {"name": init.serverInfo.name, "protocol_version": init.protocolVersion},
            "tools": [{"name": tool.name, "description": (tool.description or "").strip().splitlines()[0]}
                      for tool in tools.tools],
            "cases": [],
        }
        for case in CASES:
            calls = []
            for number, step in enumerate(case.steps, start=1):
                result = await session.call_tool(step.tool, step.arguments)
                is_error, payload = _result_payload(result)
                calls.append({"call": number, "tool": step.tool, "why": step.why, "arguments": step.arguments,
                              "is_error": is_error, "result": payload, "note": step.note})
            transcript["cases"].append({"id": case.id, "title": case.title, "request": case.request,
                                        "tool_calls": len(calls), "calls": calls})
    return transcript


def run() -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="actpath-agent-demo-") as scratch:
        transcript = asyncio.run(_run_session(Path(scratch)))
    return {
        "generated_by": "python -m scripts.agent_demo",
        "kind": "scripted tool-use demo (no LLM; not an A/B test or an evaluation)",
        "transport": "MCP stdio, mcp.ClientSession -> scripts/actpath_mcp.py",
        "normalized_fields": sorted(VOLATILE_KEYS) + ["proposal ids (proposal_<uuid>)"],
        **transcript,
    }


def _trim(value: Any, depth: int = 0) -> Any:
    """A readable excerpt: long lists keep their first items, long strings are cut."""
    if isinstance(value, dict):
        if depth >= 3:
            return f"{{... {len(value)} keys}}"
        return {key: _trim(item, depth + 1) for key, item in value.items()}
    if isinstance(value, list):
        head = [_trim(item, depth + 1) for item in value[:MAX_ITEMS]]
        if len(value) > MAX_ITEMS:
            head.append(f"... {len(value) - MAX_ITEMS} more (full list in agent_demo.json)")
        return head
    if isinstance(value, str) and len(value) > MAX_TEXT:
        return value[:MAX_TEXT] + f"... ({len(value)} chars)"
    return value


def render_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# ActPath agent demo: MCP tool calls",
        "",
        "> **This is a demo of tool use. It is NOT an A/B test and NOT an evaluation.**",
        "> No LLM is involved. The sequence of tool calls for each case is scripted by hand in",
        "> `scripts/agent_demo.py`, to show what an agent sees when it calls the ActPath tools.",
        "> Every call below was actually sent to the ActPath MCP server (`scripts/actpath_mcp.py`),",
        "> started as a subprocess and driven through a real MCP client session over stdio.",
        "> Results are legal information, not legal advice.",
        "",
        f"Generated by `{data['generated_by']}`. Transport: {data['transport']}. "
        f"Server: `{data['server']['name']}`, MCP protocol {data['server']['protocol_version']}.",
        "",
        "Results are trimmed here (lists show their first items, long strings are cut). Full results are in "
        "[`agent_demo.json`](agent_demo.json). Values that change on every run are replaced by placeholders: "
        + ", ".join(f"`{name}`" for name in data["normalized_fields"]) + ".",
        "The one proposal call writes to a throwaway proposals store in a temporary directory; the legal store is read-only.",
        "",
        "## Tools advertised by the server (list_tools)",
        "",
    ]
    lines += [f"- `{tool['name']}`: {tool['description']}" for tool in data["tools"]]
    lines += ["", "## Calls per case", "", "| Case | Tool calls |", "| --- | --- |"]
    lines += [f"| {case['title']} | {case['tool_calls']} |" for case in data["cases"]]
    lines += [f"| **Total** | **{sum(case['tool_calls'] for case in data['cases'])}** |", ""]
    for index, case in enumerate(data["cases"], start=1):
        lines += [f"## Case {index}: {case['title']}", "", f"User request: \"{case['request']}\"", "",
                  f"Tool calls in this case: **{case['tool_calls']}**", ""]
        for call in case["calls"]:
            lines += [
                f"### Call {call['call']}: `{call['tool']}`" + (" (error)" if call["is_error"] else ""),
                "",
                f"Why: {call['why']}",
                "",
                "Parameters:",
                "",
                "```json",
                json.dumps(call["arguments"], indent=2, ensure_ascii=False),
                "```",
                "",
                "Result (trimmed):",
                "",
                "```json",
                json.dumps(_trim(call["result"]), indent=2, ensure_ascii=False),
                "```",
                "",
            ]
            if call["note"]:
                lines += [f"Note: {call['note']}", ""]
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare a fresh run with the committed files.")
    args = parser.parse_args()
    data = run()
    markdown = render_markdown(data)
    full = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        same = MARKDOWN.read_text(encoding="utf-8") == markdown and FULL_JSON.read_text(encoding="utf-8") == full
        print("agent demo transcript matches a fresh run" if same else "agent demo transcript is stale")
        return 0 if same else 1
    MARKDOWN.write_text(markdown, encoding="utf-8")
    FULL_JSON.write_text(full, encoding="utf-8")
    for case in data["cases"]:
        print(f"{case['id']}: {case['tool_calls']} tool calls")
    print(f"total: {sum(case['tool_calls'] for case in data['cases'])} tool calls")
    print(f"Wrote {MARKDOWN.relative_to(ROOT)} and {FULL_JSON.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
