# ActPath for Jira and Confluence

EU AI Act screening where AI features are planned. ActPath reads a Jira work item or a Confluence page that
describes an AI system and returns its risk level, the duties for your role, the dates they apply and the exact
article, each linked to EUR-Lex. When a decisive fact is missing it asks one question instead of guessing.

ActPath is legal information, not legal advice.

Built for Atlassian Codegeist 2026 (Apps for Business Teams).

## What is in this app

| Module | Key | What it does |
| --- | --- | --- |
| `jira:issuePanel` | `actpath-issue-panel` | "EU AI Act check": checks the open work item when the panel opens; "Save to work item" |
| `jira:entityProperty` | `actpath-issue-property` | Saved results searchable with JQL: `aiActRisk`, `aiActRole`, `aiActNextDeadline`, `aiActAnnexIii` |
| `confluence:contentBylineItem` | `actpath-page-byline` | "EU AI Act check" on any page; after saving, the byline shows the risk level |
| `confluence:contentProperty` | `actpath-page-property` | Saved page results searchable with CQL: `actpathRisk`, `actpathRole`, `actpathNextDeadline` |
| `rovo:agent` | `actpath-agent` | "ActPath EU AI Act" agent, prompt in `prompts/agent.md` |
| `action` (x8) | see below | Shared by the agent and MCP |
| `rovo:mcp` | `actpath-mcp` | The eight actions as MCP tools; skill in `skills/actpath-eu-ai-act/SKILL.md` |
| `graph:connector` | `actpath-findings` | Publishes findings to Teamwork Graph as `atlassian:document` |

Actions: `classify-ai-system`, `classify-jira-issue`, `classify-confluence-page`,
`classify-jira-issue-with-context`, `compare-what-if`, `save-classification-to-issue`, `list-classified-issues`,
`publish-finding-to-graph`.

## How it works

```
Jira panel · Confluence byline · Rovo agent · rovo:mcp (external MCP clients)
                    │
          Forge actions and resolvers (Node.js)
          │                   │                         │
 Teamwork Graph         Jira / Confluence         HTTPS (declared egress)
 read context,          property, label,                │
 publish findings       comment                  POST /api/forge/classify
                                                  ActPath engine (FastAPI, Vercel)
                                                        │
                                                 data/ai_act.rl legal graph
                                                 (read-only Cypher, paths re-checked)
```

1. The app collects the text of the work item or page. On a work item, the agent can add context from
   Teamwork Graph: parent epic, linked work items, comments, goals, pull requests and linked pages
   (see [TEAMWORK_GRAPH.md](TEAMWORK_GRAPH.md)).
2. It sends the text to `POST /api/forge/classify` on `actpath-eu.vercel.app`, the only external call,
   declared under `permissions.external.fetch.backend`.
3. The engine runs read-only Cypher over one legal graph of the AI Act (built from the official EUR-Lex text),
   re-checks the graph path behind every claim and returns a compact result.
4. On request, the app saves the result: a searchable property, a label such as `aiact-high-risk` and a
   comment with the duties and articles. The agent can also publish the finding to Teamwork Graph.

Teamwork Graph supplies facts about the system, never law. Every legal conclusion comes from the legal graph.

## Data that leaves Atlassian

Only the text being classified is sent to the ActPath backend, which does not store it. When the agent uses
Teamwork Graph, that text includes the related context it read (capped at 6,000 characters). Teamwork Graph is
read as the current user. A finding published to Teamwork Graph holds the work item key, the verdict, the
duties with articles and dates, and the provenance, never the work item's summary or description. Only project admins can publish or withdraw a finding, and
work items under an issue security level are never published.

## Install for development

```bash
npm install -g @forge/cli
forge login
cd forge && npm install
npm test && npm run check:ui
forge deploy
forge install --product jira --site <your-site>.atlassian.net
forge install --product confluence --site <your-site>.atlassian.net
```

The Rovo agent and MCP need a site with Rovo; free developer sites may not have it (`forge site provision`
creates a demo site). Teamwork Graph needs an org admin to grant its scopes and connect the findings connector:
see [TEAMWORK_GRAPH.md](TEAMWORK_GRAPH.md).

External MCP access: Atlassian Administration > Apps > Sites > your site > Connected apps > ActPath > turn on
the tools. Server URL: `https://mcp.atlassian.com/forge/<appId>`. `node scripts/mcp-demo.mjs` calls the tools
from the command line.

## Checks

- `npm test`: unit, handler, render and manifest tests.
- `e2e/`: end-to-end checks on an installed site. `node e2e/check-backend.mjs` runs the 11 demo texts against
  the classify endpoint; `node e2e/check-jira.mjs <issueKey>` checks what "Save to work item" wrote;
  [e2e/E2E.md](e2e/E2E.md) is the manual checklist for the panels, the agent, Teamwork Graph and MCP.

## Limits

- Screens against the AI Act as consolidated on 27 July 2026, including the 2026 Digital Omnibus date changes.
  It does not cover national implementing law.
- The result depends on the text; when a decisive fact is missing, ActPath asks.
- Teamwork Graph and Rovo MCP are in Preview. Without the Teamwork Graph scopes the agent classifies the work
  item's own text and says so.

## The engine

The engine, its evaluations and the legal graph live in the repository root. See the [root README](../README.md)
for measured results and how to reproduce them.
