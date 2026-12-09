---
name: actpath
description: Use ActPath's read-only EU AI Act screening and legal graph tools, or submit fact and portfolio proposals for human review.
---

# ActPath MCP

ActPath is a curated legal-information screening prototype, not legal advice. Use the read-only tools for legal conclusions. Proposal tools only create pending records in `data/proposals.rl`; they do not change the canonical legal graph or portfolio. A person reviews proposals in the Streamlit **Proposals** tab.

## Start the server

Run the MCP server from the ActPath checkout using the pinned Python environment:

```powershell
& 'C:\Users\Usuario\Downloads\ActPath\.venv311\Scripts\python.exe' 'C:\Users\Usuario\Downloads\ActPath\scripts\actpath_mcp.py'
```

The legal graph is `data/ai_act.rl`; if it is absent, build it first with `python scripts/build_graph.py`. Optional environment variables can point the server to other local files: `ACTPATH_DATABASE`, `ACTPATH_AUDIT_DIR`, `ACTPATH_PORTFOLIO_DATABASE`, and `ACTPATH_PROPOSALS_DATABASE`.

## Configure Claude Code

From PowerShell, with Claude Code installed:

```powershell
claude mcp add --transport stdio actpath -- 'C:\Users\Usuario\Downloads\ActPath\.venv311\Scripts\python.exe' 'C:\Users\Usuario\Downloads\ActPath\scripts\actpath_mcp.py'
claude mcp list
```

## Configure Codex

From PowerShell, with Codex CLI installed:

```powershell
codex mcp add actpath -- 'C:\Users\Usuario\Downloads\ActPath\.venv311\Scripts\python.exe' 'C:\Users\Usuario\Downloads\ActPath\scripts\actpath_mcp.py'
codex mcp list
```

If the checkout moves, replace both absolute paths with its current `.venv311\Scripts\python.exe` and `scripts\actpath_mcp.py` paths.

## Tool use

Read-only tools: `screen_system`, `explain_obligation`, `obligations_as_of`, `what_changed_between`, `blast_radius`, `verify_audit`, and `find_audits_using_article`. The two proposal tools are `propose_fact_correction` and `propose_portfolio_system`. Do not describe a pending proposal as an applied change; wait for a human decision in the Proposals tab.

Example questions:

- “Which deployer duties apply to Annex III point 4(a)?” Use `screen_system` with role `deployer` and point `4(a)`, or `explain_obligation` with `Article 26`.
- “What changed in high-risk application dates?” Use `what_changed_between` with the original and amended date range.
