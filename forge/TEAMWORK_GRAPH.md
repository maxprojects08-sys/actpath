# ActPath and Teamwork Graph

ActPath uses Atlassian Teamwork Graph in both directions:

1. **Read.** Before it classifies a Jira work item, ActPath asks Teamwork Graph for the work around it: the parent
   epic, child and linked work items, recent comments, goals, linked pull requests and, through a persisted query,
   linked Confluence pages. The facts that decide an EU AI Act classification (who the system affects, whether a
   person takes the final decision, whether the team builds the AI or buys it) are often there and not in the work
   item's description. Feeding them in means fewer follow-up questions and a better grounded verdict.
2. **Write.** A classification can be published back into the graph as an `atlassian:document`, through the app's
   `graph:connector`, associated with the work item it screens. The finding then sits next to the work item in
   Atlassian search and Rovo, and other apps and agents can read it from the graph.

Legal conclusions still come only from the ActPath legal graph API. Teamwork Graph supplies facts about the system,
never law.

## Code

| File | What it does |
| --- | --- |
| `src/twg/queries.js` | The four curated GraphQL queries, the persisted Cypher query, and the scopes they need. |
| `src/twg/context.js` | Runs each source on its own (5 s limit each), turns results into a capped, clearly marked context block, and reports what was used. Pure and unit tested. |
| `src/twg/findings.js` | Builds the `atlassian:document` for a finding, keeps connector connection ids, publishes and withdraws findings. Pure and unit tested. |
| `src/twg/index.js` | Forge glue: `api.asUser().requestTeamworkGraph`, `@forge/teamwork-graph`, `@forge/kvs`, the two Rovo/MCP actions and the panel resolver helpers. |
| `scripts/register-twg-queries.mjs` | Registers the persisted Cypher query for this app and prints the `forge variables set` command. |
| `scripts/seed-twg-demo.mjs` | Creates the demo epic, story, comment and linked Confluence page (idempotent). |
| `test/twg-*.test.js` | 28 unit tests with a fake graph and a fake connector client. |

Rovo/MCP actions: `classify-jira-issue-with-context` (preferred by the agent on a work item) and
`publish-finding-to-graph`. Panel resolver functions: `graphContext`, `publishFinding`, `withdrawFinding`.

## How it behaves when something is missing

- **A scope was not granted, or the site has no such data.** Teamwork Graph answers with empty results, not an
  error. That source is reported as `empty` and the rest still run.
- **A query fails or times out.** That source is reported as `error` with the message. The others still run.
- **The graph cannot be reached at all.** ActPath classifies the work item's own text and says so in
  `teamworkGraph.summary`. Teamwork Graph never blocks a classification.
- **The persisted query is not registered.** The linked Confluence pages source is skipped. The four curated
  sources need no registration.
- **No admin connected the connector.** `publish-finding-to-graph` still classifies and returns
  `publication.reason: "not_connected"`.
- **Too much context.** Each source contributes at most 6 items, and the block is capped so the total stays within
  the 10,000 characters ActPath screens. Only what actually fits is reported as used.

## Privacy

- Every read runs as the current user (`asUser`), so ActPath only sees what that user can see. Teamwork Graph does
  not allow `asApp` calls.
- Published findings are visible to the whole site (`ATLASSIAN_WORKSPACE`). So a finding never repeats the work
  item's summary or description: it holds the key, the verdict, the duties with articles and dates, and the
  provenance. Work items under an issue security level are refused.
- The panel resolvers re-read the work item and re-run the classification on the server. Nothing the browser sends
  is published.
- The registration script reads the API token from the environment and never prints or stores it.

## Setup (once a valid Forge token exists)

1. Install and deploy as usual: `npm install`, `forge deploy`, `forge install --site <site>.atlassian.net
   --product jira`. Accept the new scopes. If the app was installed before, run `forge install --upgrade`.
2. **Grant the Teamwork Graph scopes.** An org admin checks them under Atlassian Administration, Apps, Connected
   apps, ActPath. Scope changes take about a minute to propagate.
3. **Register the persisted query** (optional; it adds linked Confluence pages):
   ```bash
   cd forge
   node scripts/register-twg-queries.mjs --site <site>.atlassian.net          # dry run
   node scripts/register-twg-queries.mjs --site <site>.atlassian.net --send   # needs ATLASSIAN_EMAIL / ATLASSIAN_API_TOKEN
   forge variables set TWG_QUERY_KEY_LINKED_PAGES <queryKey>
   forge deploy
   ```
   If the endpoint refuses Basic auth (Atlassian does not document its auth scheme), paste the same Cypher into the
   TWG Labs Query Builder, "Saved queries" tab, which returns the same kind of `queryKey`.
4. **Connect the findings connector.** As an org admin: Atlassian Administration, Apps, Connected apps, ActPath,
   View app details, Connections, Teamwork Graph connectors, Connect. ActPath stores the connection id it receives.

## Demo for the "Best app with Teamwork Graph integration" prize (about 60 seconds)

Seed it with `node scripts/seed-twg-demo.mjs --site <site>.atlassian.net --project <KEY> --space <KEY> --send`
(idempotent; everything carries the label `actpath-demo`). On the demo site it created epic `PLAT-33510`, story
`PLAT-33511` and Confluence page 3899393 in space MSD:

- Epic "Hiring assistant": "We build an AI that ranks job applicants for our HR team, so recruiters see the strongest
  CVs first."
- Story under it, "Train the scoring model for the new ranking service", which says nothing about people or hiring.
- A comment on the story: "HR makes the final decision on every candidate."
- A Confluence page "Candidate ranking model spec" that links the story, and a remote link from the story to it.

Checked on 14 Dec 2026 against the live ActPath intake (`POST /api/intake`) with exactly these texts and the context
block `context.js` builds from them: the story alone gives no Annex III use case, no role and a follow-up question
about the role; with the context it gives Annex III 4(a) (and 4(b) as a candidate), role provider, a human final
decision, and no follow-up question.

1. Open `PLAT-33511` and ask the ActPath Rovo agent: "Is this high-risk under the EU AI Act?"
2. The agent calls `classify-jira-issue-with-context` and answers with the verdict for Annex III 4(a), the provider
   duties with their articles and dates, and "Used 1 related work item, 1 comment and 1 linked Confluence page from Teamwork
   Graph." Point out that the story never mentions hiring: the epic and the comment did.
3. For contrast, the plain `classify-jira-issue` on the same story stops to ask a question first.
4. Say "Publish this finding to the organisation." The agent calls `publish-finding-to-graph`.
5. Search Atlassian for "EU AI Act: PLAT-33511" and open the finding, linked to `PLAT-33511`.

## Verified and unverified

Verified against the installed SDK typings (`@forge/api` 8.6.0, `@forge/teamwork-graph` 5.4.2, `@forge/kvs` 2.1.4):
the `requestTeamworkGraph(query, variables)` signature, the `setObjects` and `deleteObjectsByExternalId` request
shapes, the `atlassian:document` object shape and the `associations` shape. The code bundles together with the
rest of the Forge app.

Taken from the documentation (December 2026) and not yet run against a live site, because no valid Forge token
was available: the curated field names and arguments, the `read:graph:*` and `*:object:jira` scope names, the
`graph:connector` manifest keys, the `issueIdOrKeys` association, and the persisted-query endpoint. The
Cypher relationship `content_entity_links_entity` between a work item and a Confluence page is inferred from the
relationship reference and is the least certain piece; if it returns nothing, the other sources still work.
Teamwork Graph API is in Forge Preview, so field names can change with a month's notice in its changelog.

Sources: [Call the Teamwork Graph API](https://developer.atlassian.com/platform/teamwork-graph/call-the-teamwork-graph-api/),
[Curated queries](https://developer.atlassian.com/platform/teamwork-graph/curated-queries/),
[Persisted Cypher queries](https://developer.atlassian.com/platform/teamwork-graph/persisted-cypher-queries/),
[Scopes](https://developer.atlassian.com/platform/teamwork-graph/scopes/),
[Teamwork Graph connector module](https://developer.atlassian.com/platform/forge/manifest-reference/modules/teamwork-graph-connector/),
[Build a Teamwork Graph connector](https://developer.atlassian.com/platform/teamwork-graph/build-a-teamwork-graph-connector/),
[Querying ingested data](https://developer.atlassian.com/platform/teamwork-graph/querying-ingested-data/),
[Changelog](https://developer.atlassian.com/platform/teamwork-graph/changelog/).
