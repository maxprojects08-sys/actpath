"""Fix the registry cases' agent labels and translations with separate, blind Claude processes.

Each batch is sent to a fresh ``claude -p`` process that runs in an empty scratch directory with every tool
disabled and no MCP servers, so it sees only what is piped to it: the prompt in
submission/scale_eval/registry_labels/<kind>_prompt.md, (for labels) the AI Act excerpts, and the entry texts.
It never sees ActPath's code, graph, rules or outputs, and the translator never sees any label.

Kinds:
  label      every entry (UK: the expected answer; NL: a second opinion that is not the expected answer)
  translate  Dutch entries only, Dutch -> English

Outputs: submission/scale_eval/registry_labels/<kind>_out_<batch>.json (verbatim agent JSON, parsed).
This script needs the Claude Code CLI; the rest of the evaluation does not.

Usage: python -m scripts.run_registry_agents label|translate [--batch 25] [--jobs 4]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "submission" / "scale_eval" / "registry_labels"
DISALLOWED = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch", "Task", "Agent", "NotebookEdit", "Skill"]
MODEL = "opus"


def _prompt(kind: str, batch: list[dict[str, Any]]) -> str:
    parts = [(LABELS / f"{kind}_prompt.md").read_text(encoding="utf-8")]
    if kind == "label":
        parts.append((LABELS / "ai_act_excerpts.md").read_text(encoding="utf-8"))
    parts.append("# Entries\n\n" + json.dumps(batch, ensure_ascii=False, indent=1))
    return "\n\n".join(parts)


def _parse(text: str) -> list[dict[str, Any]]:
    start, end = text.find("["), text.rfind("]")
    parsed = json.loads(text[start:end + 1])
    if not isinstance(parsed, list):
        raise ValueError("agent did not return a JSON array")
    return parsed


def run_batch(kind: str, index: int, batch: list[dict[str, Any]]) -> Path:
    out = LABELS / f"{kind}_out_{index:02d}.json"
    if out.exists():
        return out
    env = {key: value for key, value in os.environ.items() if not key.startswith("CLAUDE_CODE_ADDITIONAL_DIRECTORIES")}
    with tempfile.TemporaryDirectory() as empty:
        for attempt in range(2):
            proc = subprocess.run(
                ["claude", "-p", "--model", MODEL, "--strict-mcp-config", "--no-session-persistence",
                 "--disallowedTools", *DISALLOWED],
                input=_prompt(kind, batch), capture_output=True, text=True, cwd=empty, env=env, timeout=1500)
            try:
                items = _parse(proc.stdout)
                if [item["id"] for item in items] != [entry["id"] for entry in batch]:
                    raise ValueError("ids do not match the batch")
                break
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                if attempt:
                    raise RuntimeError(f"{kind} batch {index}: {exc}\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}") from exc
    out.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", choices=("label", "translate"))
    parser.add_argument("--batch", type=int, default=25)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    entries = json.loads((LABELS / "entries_for_agents.json").read_text(encoding="utf-8"))
    if args.kind == "translate":
        entries = [entry for entry in entries if entry["id"].startswith("nl-")]
    batches = [entries[i:i + args.batch] for i in range(0, len(entries), args.batch)]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for path in pool.map(lambda pair: run_batch(args.kind, *pair), enumerate(batches)):
            print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
