# ActPath MCP agent demo

This guide connects an agent to the persistent `data/ai_act.rl` graph on the same computer. The graph remains a single file; no hosted database or API key is required. The recommended demo uses Relate's own read-only MCP server, which exposes only `get_schema` and `read_cypher`.

## 1. Install and check the Relate CLI

`relate-db` installs the Python library, not the `relate` command-line executable. Install the CLI using the [official Relate installation guide](https://relatedb.ai/docs/get-started/install/). From the ActPath repository root, confirm the tracked graph exists and check the MCP tools:

```powershell
Test-Path .\data\ai_act.rl
python scripts/check_mcp.py
```

The verified local output is:

```text
Read-only Relate MCP tools: read_cypher, get_schema
```

If the graph file is missing, build it once with `python scripts/build_graph.py`. The MCP server command is:

```text
relate serve --mcp stdio --database ./data/ai_act.rl --read-only
```

An MCP client starts that process over stdio when it connects. The `--read-only` flag is passed to the Relate CLI, not to the agent prompt.

## 2. Configure Claude Code

### Project `.mcp.json`

Create `.mcp.json` at the repository root, replacing `C:/path/to/ActPath` with the absolute clone path if needed:

```json
{
  "mcpServers": {
    "actpath-relate": {
      "command": "relate",
      "args": [
        "serve",
        "--mcp",
        "stdio",
        "--database",
        "C:/path/to/ActPath/data/ai_act.rl",
        "--read-only"
      ]
    }
  }
}
```

Alternatively, run this from the repository root:

```powershell
claude mcp add --scope project --transport stdio actpath-relate -- relate serve --mcp stdio --database ./data/ai_act.rl --read-only
claude mcp list
```

Project-scoped MCP servers may require approval the first time Claude Code opens the repository. See the [Claude Code MCP configuration guide](https://code.claude.com/docs/en/mcp).

## 3. Configure Codex

Add this block to `~/.codex/config.toml` (or `.codex/config.toml` in a trusted project), replacing the example clone path:

```toml
[mcp_servers.actpath_relate]
command = "relate"
args = ["serve", "--mcp", "stdio", "--database", "C:/path/to/ActPath/data/ai_act.rl", "--read-only"]
cwd = "C:/path/to/ActPath"
```

Or run the CLI command from the ActPath repository root:

```powershell
codex mcp add actpath-relate -- relate serve --mcp stdio --database ./data/ai_act.rl --read-only
codex mcp list
```

Codex reads stdio server settings from `config.toml`; its desktop app, CLI, and IDE extension share this configuration. See the [Codex MCP configuration guide](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

## 4. Alternative: ActPath's higher-level MCP tools

If you want tools such as `screen_system`, `explain_obligation`, `obligations_as_of`, and `what_changed_between`, install the pinned project dependencies and configure the Python MCP server instead:

```powershell
python -m pip install -r requirements.txt
python scripts/build_graph.py
python scripts/actpath_mcp.py
```

For a Claude project `.mcp.json` entry, use:

```json
{
  "mcpServers": {
    "actpath": {
      "command": "C:/path/to/ActPath/.venv311/Scripts/python.exe",
      "args": ["C:/path/to/ActPath/scripts/actpath_mcp.py"],
      "cwd": "C:/path/to/ActPath"
    }
  }
}
```

For Codex, use:

```toml
[mcp_servers.actpath]
command = "C:/path/to/ActPath/.venv311/Scripts/python.exe"
args = ["C:/path/to/ActPath/scripts/actpath_mcp.py"]
cwd = "C:/path/to/ActPath"
```

On macOS/Linux, replace the Windows interpreter with `/path/to/ActPath/.venv/bin/python`. This Python server reads the legal graph read-only, but also exposes two proposal tools that write pending proposals to a separate `data/proposals.rl` file; reviewers must approve proposals, and they never change `data/ai_act.rl`. Use the Relate CLI setup above for a server with no proposal-writing tools.

## 5. Questions for the demo

Ask the connected agent:

1. **Is a CV formatting tool high-risk? Show the path.**
2. **Which duties apply to a deployer of a hiring AI on 2028-01-01?**
3. **What changed with the Digital Omnibus for Annex III?**

Ask the agent to call `read_cypher`, show the query it ran, distinguish the graph's connected duty candidates from conditional duties, and avoid inferring facts that the prompt did not provide.

## 6. Verified read-only MCP transcript

The following queries were sent to Relate's MCP `read_cypher` tool via `scripts.check_mcp.read_cypher_via_mcp` on 10 December 2026. That helper starts `relate serve --mcp stdio --database data/ai_act.rl --read-only`; the output below is condensed from the actual returned rows. The server advertised `read_cypher` and `get_schema`.

### “Is a CV formatting tool high-risk? Show the path.”

**Cypher sent to `read_cypher`:**

```cypher
MATCH p=(exception:Exception {id: 'article_6_3_exception'})-[:MAY_EXEMPT]->
  (point:AnnexIIIPoint {id: 'annex_iii_4a'})-[:PART_OF]->(area:AnnexIIIArea)
  -[:CLASSIFIED_AS]->(risk:RiskCategory)-[:APPLIES_FROM]->
  (current:ApplicationDate {id: 'date_annex_iii'})
OPTIONAL MATCH (exception)-[:REQUIRES_ALL|CONSIDERED_WITH]->(condition:ExceptionCondition)
OPTIONAL MATCH (exception)-[:REQUIRES_ANY]->(task:ExceptionTask)
OPTIONAL MATCH override_path=(profiling:Profiling)-[:OVERRIDES]->(exception)
RETURN [n IN nodes(p) | n.id] AS classification_path,
       collect(DISTINCT condition.id) AS required_conditions,
       collect(DISTINCT task.id) AS qualifying_tasks,
       [n IN nodes(override_path) | n.id] AS profiling_override_path,
       current.effective_date AS applies_from,
       risk.title AS risk_category
```

**Observed row:**

```text
classification_path = article_6_3_exception → annex_iii_4a → annex_iii_area_employment → high_risk_annex_iii → date_annex_iii
required_conditions = [exception_no_significant_risk, exception_no_material_influence]
qualifying_tasks = [exception_preparatory, exception_pattern_detection, exception_narrow_procedural, exception_improve_human_work]
profiling_override_path = profiling_natural_persons → article_6_3_exception
applies_from = 2027-12-02
```

**Answer grounded in that row:** point 4(a) is connected to the Annex III high-risk category. A preparatory CV task is one possible Article 6(3) task, but the row also shows two conditions that must be established; profiling overrides the exception. The graph cannot decide whether a real CV tool meets those conditions from the phrase alone.

### “Which duties apply to a deployer of a hiring AI on 2028-01-01?”

**Cypher sent to `read_cypher`:**

```cypher
MATCH p=(point:AnnexIIIPoint {id: 'annex_iii_4a'})-[:PART_OF]->(:AnnexIIIArea)
  -[:CLASSIFIED_AS]->(risk:RiskCategory)-[:REQUIRES]->(duty:Obligation)
  -[:BINDS]->(role:Role {id: 'role_deployer'})
MATCH (duty)-[:APPLIES_FROM]->(application:ApplicationDate)
WHERE application.effective_date <= '2028-01-01'
  AND NOT (application)-[:SUPERSEDED_BY]->()
OPTIONAL MATCH (duty)-[:ONLY_WHEN]->(scope:LegalNode)
RETURN DISTINCT duty.article AS article,
       duty.plain_title AS duty,
       duty.plain_summary AS summary,
       collect(DISTINCT scope.id) AS only_when_ids,
       collect(DISTINCT application.effective_date) AS applies_from,
       [n IN nodes(p) | n.id] AS path_ids
ORDER BY article
```

**Observed rows:** ten connected deployer duties, all with the current start date `2027-12-02`. They include Articles 26(1), 26(2), 26(4), 26(5), 26(6), 26(7), 26(11), 27(1), 49(3), and 86(1); each returned path begins `annex_iii_4a → annex_iii_area_employment → high_risk_annex_iii` and continues to the duty and `role_deployer`.

**Conditional duties returned:** Article 26(7) is for workplace use and requires the deployer to be the employer; Article 26(11) applies where natural persons are subject to the system's use; Article 27(1) is limited to public bodies/public-service providers or Annex III points 5(b)/5(c); Article 49(3) is for public authorities; Article 86(1) requires a qualifying harmful decision. The prompt does not establish those facts, so the agent should label them conditional instead of asserting every connected row applies.

### “What changed with the Digital Omnibus for Annex III?”

**Cypher sent to `read_cypher`:**

```cypher
MATCH p=(old:ApplicationDate {id: 'date_annex_iii_original'})
  -[:SUPERSEDED_BY]->(current:ApplicationDate {id: 'date_annex_iii'})
RETURN [n IN nodes(p) | n.id] AS path_ids,
       old.effective_date AS original_date,
       current.effective_date AS current_date,
       old.source AS original_source,
       current.source AS current_source,
       current.title AS current_rule
```

**Observed row:** `path_ids = [date_annex_iii_original, date_annex_iii]`; original date `2026-08-02`; current date `2027-12-02`; the current source is Regulation (EU) 2026/1744, Article 1(40)(b), amending Article 113(3)(c)(i)-(ii).

The transcript shows graph queries and rows, not a legal opinion. The actual system facts and each conditional provision still need review.
