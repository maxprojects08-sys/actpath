# ActPath end-to-end checks on one-atlas-swun.atlassian.net

Run these after `forge deploy` and `forge install` on https://one-atlas-swun.atlassian.net, and again the day
before recording the video. Each check says what to do, what must happen, and what to note if it fails.
Mark every line PASS or FAIL with the time. Seed texts: the demo texts in `cases.json`.

## 0. Automated checks (2 minutes)

| # | Command | Pass when |
| --- | --- | --- |
| 0.1 | `node check-backend.mjs` | "All 11 cases match" against production `actpath-eu.vercel.app` (fails with HTTP 404 until PR #9 is merged and Vercel redeploys). Every case under 20 s. |
| 0.2 | `node check-backend.mjs http://127.0.0.1:8000` | Same, against a local `uvicorn api.index:app` (passes on branch head 75dbbfc, 14 Dec). |
| 0.3 | `npm test && npm run check:ui` (in forge/) | All unit, render and manifest tests pass. |
| 0.4 | `forge lint` (in forge/) | No errors. |
| 0.5 | after check 2.6: `ATLASSIAN_EMAIL=... ATLASSIAN_API_TOKEN=... node check-jira.mjs HR-12` | "All Jira checks passed" (property, label, comment, JQL). |

## 1. Install

| # | Do | Must happen |
| --- | --- | --- |
| 1.1 | `forge install --site one-atlas-swun.atlassian.net --product jira`, then `--product confluence` | Both succeed; the app appears under Apps > Manage apps. |
| 1.2 | Open the install link `{{INSTALL_LINK}}` in a private window with a second site | Consent screen lists Jira, Confluence, Teamwork Graph scopes and the egress to actpath-eu.vercel.app. |
| 1.3 | Atlassian Administration > Apps > Connected apps > ActPath | Teamwork Graph read scopes granted; findings connector connected; MCP tools turned on. |

## 2. Jira panel (no Rovo needed)

| # | Do | Must happen |
| --- | --- | --- |
| 2.1 | Open HR-12, open the "EU AI Act check" panel | Loading state with a labelled spinner, then a result within 10 s (warm) or 25 s (cold). |
| 2.2 | Read the result | HIGH-RISK badge in text, Annex III 4(a), role deployer, next date "2 Dec 2027", 7 duties: Article 4(1) in force, Article 26(1), (2), (4), (5), (6), (11) from 2 Dec 2027. |
| 2.3 | Click one duty's article link | EUR-Lex opens in a new tab at that article of Regulation (EU) 2024/1689. |
| 2.4 | Expand "What we read" | Shows phrases from the ticket, such as "from a vendor" and "job applicants". |
| 2.5 | Check the footer | Provenance shows the graph version and that the verdict was path-verified; "Legal information, not legal advice." |
| 2.6 | Click "Save to work item" | Success message naming label `aiact-high-risk` and JQL `aiActRisk = "HIGH-RISK"`; label and comment appear on the ticket; "Saved result" line under the title. |
| 2.7 | Jira search, JQL `aiActRisk = "HIGH-RISK"` | HR-12 is listed (allow a minute for indexing). Also try `aiActNextDeadline <= "2027-12-31"`. |
| 2.8 | Reload HR-12 | "Saved result: HIGH-RISK" line still shows. |
| 2.9 | Create PROD-13 with the chatbot text, open the panel | Question card: "Did you build or provide the AI, or do you use an AI built by someone else?" with three buttons. |
| 2.10 | Click "We build it or sell it" | TRANSPARENCY, Article 50(1). |
| 2.11 | HR-15, HR-16, PROD-7, PROD-9, PROD-11 | PROHIBITED; HIGH-RISK 4(b) with 8 duties; TRANSPARENCY 50(1); MINIMAL; TRANSPARENCY 50(2). |
| 2.12 | Create a work item with an empty description | "Empty" state with guidance, not an error. |
| 2.13 | A work item about something that is not AI ("Update the office printer drivers") | No-verdict or MINIMAL state with "Check again"; no crash. |
| 2.14 | Save on HR-12 again after editing the description to the HR-15 text | Old `aiact-high-risk` label replaced by `aiact-prohibited`; a second comment. Restore the text afterwards. |

## 3. Confluence byline

| # | Do | Must happen |
| --- | --- | --- |
| 3.1 | Open "Candidate Ranking Service — design", click "EU AI Act check" in the byline | HIGH-RISK, 4(a), deployer, same 7 duties as HR-12, no question. |
| 3.2 | Open "Workplace Mood Analytics — proposal" | PROHIBITED, role provider. |
| 3.3 | Check the popup size | Whole result readable without clipped text at 1920x1080, zoom 125%. |

## 4. Rovo agent (needs Rovo)

| # | Do | Must happen |
| --- | --- | --- |
| 4.1 | Rovo Chat > Browse agents | "ActPath EU AI Act" listed with its four conversation starters. |
| 4.2 | On HR-12 ask "Is the AI system in this work item high-risk under the EU AI Act?" | HIGH-RISK 4(a) with duties grouped by date, article links, ends with "Legal information, not legal advice." |
| 4.3 | Ask "What changes if we build this AI ourselves instead of buying it?" | Calls compare-what-if; stays HIGH-RISK; 7 to 20 duties (13 added), listed. |
| 4.4 | In chat, describe the PROD-13 chatbot | Agent asks the role question with the options; does not pick one itself. |
| 4.5 | Ask "Which AI work items in this project are already classified?" | Lists HR-12 with its risk, role and next deadline. |
| 4.6 | Ask "Save this result to the work item" on HR-16 | Calls save-classification-to-issue only now; label `aiact-high-risk` on HR-16. |
| 4.7 | Ask a law question with no system ("What is Article 10 about?") | Does not answer from its own knowledge as a verdict; stays within action results or says it cannot classify. |

## 5. Teamwork Graph

Teamwork Graph refuses API tokens, so this section can only be checked by a person signed in to
https://one-atlas-swun.atlassian.net in any browser. Rovo is needed only for 5.6.
Demo data is already seeded (`scripts/seed-twg-demo.mjs`, idempotent): epic PLAT-33510, story PLAT-33511 with a
comment and a remote link to the Confluence page "Candidate ranking model spec" (space MSD, page 3899393).

| # | Do | Must happen |
| --- | --- | --- |
| 5.0 | admin.atlassian.com > Apps > ActPath | Teamwork Graph read scopes granted and the "ActPath findings" connector connected. Without the connector, 5.4 says it is not connected (expected, not a bug). |
| 5.1 | Open PLAT-33511, open the "EU AI Act check" panel, look at the "Teamwork Graph" box under the result | A line such as "Used 1 comment and 1 related work item ... from Teamwork Graph", and one lozenge per source: "used", "nothing found" or "not available". |
| 5.2 | Read the lozenges | Related work items and comments: "used". All "nothing found": scopes not granted (a missing scope returns nothing, not an error) or the graph has not indexed the seed yet; check 5.0, wait 10 minutes, reload. "not available" means that query failed: see 5.8. |
| 5.3 | Read the panel verdict above the box, then click "Check again with this context" in the box | The panel verdict uses the story text alone, so it asks the role question. With the context: "With this context: HIGH-RISK ..., N duties." This contrast is the prize demo without Rovo. Then answer the role question above ("We build it or sell it") so Publish appears. |
| 5.4 | As a project admin, click "Publish to Teamwork Graph" | "Published to Teamwork Graph". The server re-classifies with the graph context before publishing. A non-admin gets a refusal message instead. |
| 5.5 | Atlassian search (top bar): "EU AI Act screening of Jira work item PLAT-33511" | The finding appears, linked to PLAT-33511, and does not repeat the ticket's description. Click "Withdraw"; it leaves search within a few minutes. |
| 5.6 | Rovo: on PLAT-33511 ask "Is this high-risk under the EU AI Act?", then "only use the ticket text" | With context: calls classify-jira-issue-with-context, HIGH-RISK Annex III 4(a)/4(b) as provider, no question, "Used ... from Teamwork Graph". Ticket text only: asks the role question. This contrast is the prize demo. |
| 5.7 | Linked Confluence page source says "nothing found" or is missing | Expected until the saved query is registered in TWG Labs Query Builder and `forge variables set TWG_QUERY_KEY_LINKED_PAGES <key>` is run. Everything else works without it. |
| 5.8 | `forge logs -e development --since 15m` after 5.1 | No errors from the Teamwork Graph queries. Any error line names the query that failed. |

If 5.1 to 5.6 cannot be run before Submit, the submission text says the Teamwork Graph integration is covered by
automated tests with simulated graph responses (`test/twg-*.test.js`) and was not verified on a live site.

## 6. Atlassian MCP

| # | Do | Must happen |
| --- | --- | --- |
| 6.1 | `node scripts/mcp-demo.mjs` (in forge/) (see the script header for its env vars) | OAuth consent, then lists 8 tools and classifies HR-12 as HIGH-RISK. |
| 6.2 | Add `https://mcp.atlassian.com/forge/<appId>` to an MCP client | Same 8 tools; a call on a work item the user cannot see is refused. |

## 7. Before recording and before Submit

- [ ] Sections 0 to 3 all PASS (the app is testable by judges without Rovo).
- [ ] Section 4 PASS, or the Best Agents text and video scenes 7 to 9 cut.
- [ ] Section 5 PASS, or the Teamwork Graph text says "tested with simulated graph responses, not verified live" (Read half and Write half judged separately).
- [ ] Section 6 PASS, or the MCP prize text and video scene 10 cut.
- [ ] Update the status table in the submission doc with the result of each section.
