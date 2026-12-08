# ActPath Hackathon Plan

## Goal
Build a reproducible, English-language demo that uses Relate as an embedded graph database to explain EU AI Act risk classifications, obligations, legal sources, and application dates. This is legal information, not legal advice.

## Phases
- [x] Phase 0 — Project scaffold, instructions, dependencies, MIT license, CI, and Relate installation/smoke check.
- [x] Phase 1 — Source-grounded EU AI Act graph data and deterministic graph builder.
- [x] Phase 2 — Audit classification, vector retrieval, Cypher paths, and required tests.
- [x] Phase 3 — Structured extraction, no-key form, optional LLM, what-if, and isolated audit stores.
- [x] Phase 4 — Streamlit interface, graph paths, and three demo cases.
- [x] Phase 5 — English README, Devpost draft, and two-minute demo script.
- [x] Phase 6 — Expand the legal graph to structured Annex III points, Article 5 prohibitions, Article 6(3) exceptions, roles, articles, and application dates; make classification and what-if results graph-path driven.
- [x] Phase 7 — Visualize evidence paths in Streamlit, add a Cypher graph explorer, document MCP serving, and pin/test the toolchain.
- [x] Phase 8 — Refresh the README, submission draft, screenshots, and final demo script.
- [x] Phase 9 — Correct legal role assignments, Annex III point selection, Article 6(3) consequences, minimum-risk duties, and verify the full graph against the consolidated Act.
- [ ] Phase 10 — Query the persistent Relate graph directly, save and re-evaluate audit graphs, explain Omnibus date changes, harden the read-only Cypher explorer, and improve point suggestions.
- [ ] Phase 11 — Improve verdict and path presentation, export checklists, add golden evaluations and demos, prepare Community Cloud deployment, and refresh delivery materials/screenshots.

## Current status
Phases 0–9 are complete locally. Phase 10 is next. The project lives in `C:\Users\Usuario\Downloads\ActPath`; no GitHub remote was supplied, so all commits remain local.

## Decisions
- Use a local Codex workflow, as requested; cloud execution is not required.
- Keep the isolated project repository at `C:\Users\Usuario\Downloads\ActPath`.
- Use Python 3.11.9 in CI and for the clean reproducibility test; pin the full tested Python dependency set.
- Pin `relate-db` to the current documented release (1.5.0) for reproducible graph behavior.
- Keep vector embeddings deterministic and local unless a later phase establishes a practical, documented provider. External paid LLM use remains optional and must never be needed for the demo.
- Work locally and create small commits after tests pass, following the user's instruction to leave GitHub alone until a public repository URL is provided.
- Use a stable 96-dimensional signed feature-hash vector as a no-network lexical baseline. This is intentionally not represented as a semantic language model embedding; users should treat retrieval as discovery and verify the cited legal source.
- Audit the persistent `data/ai_act.rl` database through Relate's read-only connection. Bind point selections, exception conditions, and other user facts as Cypher parameters; serialize evidence from native path values rather than creating a second audit graph in memory. Relate 1.5.0 supports this directly, including write rejection on read-only connections.
- Optional LLM extraction uses the OpenAI Responses API only after explicit in-app consent and only when an API key is configured; local keyword suggestions remain available without a key. Each saved audit goes into a separate ignored Relate file under `data/audits/`.
- Keep the data review date (`version`) separate from the EUR-Lex consolidation date in the source citations. The final legal review also captures Article 5 provisions added in Regulation (EU) 2026/1744 and the relevant Article 111 transition dates.
- Use a repository-local generic Git identity (`ActPath <actpath@localhost>`) because the machine has no configured Git author; this avoids putting a personal email in commits.
- The hackathon still requires a public repository with the `relate` topic. Defer that publication and all pushes until the user asks to resume GitHub work.
- Expand the canonical JSON into explicitly typed legal nodes; keep source citations on every node and model `ApplicationDate`, `Article`, and `Role` as nodes for explainable paths.
- Use Streamlit's built-in `st.graphviz_chart` with the small `graphviz` Python wrapper pinned; this wrapper is required by Streamlit to render DOT strings and is not a separate charting framework.
- The Relate command-line executable is separately signed and versioned from the Python `relate-db` package; the read-only MCP smoke check expects only `get_schema` and `read_cypher`.
- Treat Articles 9–15 as high-risk system requirements that the provider must ensure under Article 16. Never bind those obligations directly to the deployer role.
- Represent each requested provider and deployer obligation as a distinct legal graph node with its own article citation and a role-binding edge. Article 27(1) is limited to the deployer classes and Annex III points stated in the provision; Article 86(1) is limited to affected persons and qualifying decisions.
- Preserve application-date nodes on high-risk duties so consolidated dates have a single graph source and can be verified against the official text.
- Make Annex III point codes, rather than broad areas, the canonical user-selected facts and the first legal node reached by a classification or obligation path. Keep area-based input as a compatibility adapter that expands to its statutory points.
- When the provider classifies an Annex III system as non-high-risk under Article 6(3), return the separate Article 6(4) assessment-record duty and Article 49(2) registration duty. Do not return this exception branch when profiling overrides the exception.
- Article 4 remains a baseline obligation for providers and deployers after the Digital Omnibus amendment, but the Act does not require guaranteeing a specific AI-literacy level for each individual. Article 95 is modeled as a voluntary code pathway, never as a mandatory duty.
- Annex I classification requires both a listed product/safety component and the relevant third-party conformity assessment. Apply Article 6(1a)-(1c): exclude solely non-safety uses unless failure endangers health or safety, and do not count assessments required only for non-health/safety risks.
- Article 6(3)'s controlling test is no significant risk; “including by not materially influencing” is explanatory evidence for that test, not a second conjunctive condition. Profiling by or on behalf of a deployer remains high-risk.
- Keep high-risk application dates category-specific: Annex III from 2 December 2027 and Annex I from 2 August 2028. The earlier baseline provisions (including Article 4) and the amended Article 4 date are separate legal nodes.
- Preserve original Article 113 high-risk dates as historical `ApplicationDate` nodes and connect them to the Omnibus dates with `SUPERSEDED_BY`; cite original Article 113 text and Regulation (EU) 2026/1744 Article 1(40) separately.
- Store each saved screening as an isolated `.rl` snapshot of input facts, conclusions, native paths and referenced legal IDs. Re-evaluation reads the file only, reruns the saved facts against the current canonical graph, and compares conclusions, duties and citation metadata.
- The Explorer console accepts a single read query, rejects write clauses/procedures, caps rows at 200, applies a statement timeout and connects to Relate in read-only mode; the database engine remains the final write barrier.

## Phase log
| Phase | Status | Verification | Notes |
|---|---|---|---|
| 0 | Complete locally | `python -m pytest -q`: 1 passed; Relate 1.5.0 installed | GitHub publication deferred by user request. |
| 1 | Complete locally | Legal JSON validation and deterministic Relate graph build covered by tests | Official EUR-Lex consolidated text dated 27 July 2026 and Regulation (EU) 2026/1744 used for amended dates. |
| 2 | Complete locally | `python -m pytest -q`: 8 passed | Annex III/Annex I screening, Article 50 duties, provider/deployer paths, vector and full-text retrieval. |
| 3 | Complete locally | `python -m pytest -q`: 12 passed | Local extraction, consent-gated optional LLM, what-if comparisons, isolated audit stores. |
| 4 | Complete locally | `python -m pytest -q`: 13 passed; Streamlit AppTest loaded demo and produced result | Streamlit UI includes three scenarios, cited paths, local/optional extraction, and what-if flow. |
| 5 | Complete locally | README run instructions reviewed; source and demo drafts included | Devpost materials are drafts; public repository, demo recording, and deployment remain intentionally unpublished. |
| Final review | Complete locally | `python -m pytest -q`: 19 passed; `python scripts/build_graph.py` generated a current 26-node, 36-relationship graph | Added coverage for Article 5 provisions applicable from 2 December 2026, Article 111 transitions, Annex I provider/deployer paths, hybrid retrieval, and the documented CLI invocation. |
| Phase 6 / point 1 | Complete locally | `python -m pytest -q`: 20 passed; initial source expansion generated 101 nodes and 216 relationships | Added all 25 Annex III points, Article 5(1)(a)-(h), (ba), and (bb), Article 6(3) conditions and profiling override, explicit articles, roles, dates, and typed legal relationships. |
| Phase 6 / points 2-3 | Complete locally (implementation later superseded) | `python -m pytest -q`: 21 passed at the time | The first implementation materialized facts in an ephemeral graph. Phase 10 / point 6 replaced it with parameterized read-only queries against the persistent Relate database. |
| Phase 7 / points 5-6 | Complete locally | `python -m pytest -q`: 21 passed; Playwright screenshots generated | App draws each result path and its Cypher query, compares Article 6(3) paths side by side, and exposes prepared graph questions for deployer duties, chatbots, and Article 5. |
| Phase 7 / point 7 | Complete locally | `python scripts/check_mcp.py`: passed against Relate CLI 1.6.0; read-only tool list is `read_cypher`, `get_schema` | The Python package `relate-db==1.5.0` and the signed CLI are distinct installs. Added a reusable stdio JSON-RPC checker and an integration test that skips when the system CLI is absent. |
| Phase 7 / points 8-9 | Complete locally | Clean Python 3.11.9 venv; pinned Streamlit 1.68.0; `python -m pytest -q`: 20 passed | Fixed all runtime and test dependencies from the clean install, simplified the AppTest to avoid widget-array access, pinned optional OpenAI SDK 2.54.0, and confirmed `gpt-6.2-sol` in current OpenAI model documentation. |
| Phase 6 follow-up / graph path coverage | Complete locally (path origin later superseded) | `python -m pytest -q`: 21 passed at the time; legal source then had 106 nodes and 240 relationships | The original conclusion paths started at ephemeral audit facts. Phase 10 / point 6 now returns native paths from the persistent legal graph. Split Articles 51-55 into explicit nodes and corrected the 2 August 2025 GPAI application date as distinct from the 2 August 2027 transition deadline. |
| Phase 8 | Complete locally | `python -m pytest -q`: 21 passed; three Playwright PNGs generated | README now explains Relate, MCP, indexes, model/provider, AI tools, and legal notice. The Devpost draft and 1:55 script cover recruitment, the Article 6(3) what-if, chatbot, and prohibited-practice flows. |
| Phase 9 / point 1 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 31 passed after point-level integration | Removed the deployer binding from provider system requirements in Articles 9–15. Added individual provider duties under Articles 17–20, 43, 47–49, 72 and 73, and individual deployer duties under Article 26(1), (2), (4), (5), (6), (7), (11), Article 27(1) and Article 86(1). Added role and applicability inputs, and a graph-source test that rejects deployer bindings to Articles 9–15. |
| Phase 9 / point 2 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 31 passed | The form accepts individual Annex III points and Cypher paths run from the selected point. Legacy area inputs remain supported for existing callers. Added `democratic_processes` as an alias for Annex III area 8 and verified point 8(b); one point from each of the eight areas has a high-risk path. Article 27(1) is limited to points 5(b)/(c) or qualifying public deployers, and Articles 27(1)/86(1) exclude point 2. |
| Phase 9 / point 3 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 31 passed | An Article 6(3) non-high-risk what-if now returns provider follow-up obligations and cited paths for Article 6(4) assessment documentation and Article 49(2) registration. Profiling keeps the system high-risk and suppresses the non-high-risk follow-up; profiling-specific text is only shown when the profile fact is selected. |
| Phase 9 / point 4 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 32 passed | Added an Article 4 baseline obligation for the selected provider/deployer role, including the amended rule that no individual literacy level must be guaranteed. Added an explicitly voluntary Article 95 code node covering its statutory themes. Every audit now has a baseline graph path, and a profile with no selected higher-risk trigger receives a visible minimum-risk screening result. |
| Phase 9 / point 5 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 33 passed | Reviewed the curated graph against the EUR-Lex consolidated text dated 27 July 2026 and Regulation (EU) 2026/1744. Corrected Annex III 1(a)-(c), 5(a), 6(d)-(e), 8(a)-(b), and clarifying scope in other area summaries; corrected Article 5(a), (ba), (bb) and the new safeguards; corrected Annex I Article 6(1a)-(1c) conditions; split Article 16 from provider duties and Article 21; removed Annex III point 2 from Articles 27/49(1)/86 where excluded; corrected baseline and category-specific application dates and source URLs. Added regression checks for these distinctions. |
| Phase 10 / point 6 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 34 passed | Audits now open the existing Relate database with `read_only=True`; profile facts are Cypher parameters, and returned paths come from native `Path` values. A direct test confirms the store refuses writes. Provider system requirements expose the `ENSURED_BY` path through Article 16. |
| Phase 10 / point 8 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 36 passed | Added original dates (Annex III: 2 August 2026; Annex I: 2 August 2027), separate amended dates (2 December 2027; 2 August 2028), `SUPERSEDED_BY` links, and a user-visible finding with its native Relate path. Corrected provision-level source citations for Articles 4, 5, 111 and 113. |
| Phase 10 / point 7 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 36 passed | Each `.rl` audit now stores its original profile, conclusions, paths and legal reference IDs. The Saved audits tab lists files, reopens one read-only, reruns it against the current legal graph and reports added/removed conclusions, duties and changed citations. |
| Phase 10 / point 9 | Complete locally | `.venv311\\Scripts\\python.exe -m pytest -q`: 45 passed | Added a bounded Cypher console with prepared query examples, editable text, graph/table results and node/relationship counts. It rejects mutation clauses and `CALL`, caps at 200 rows, and uses `read_only=True` plus a statement timeout. |

## Risks and follow-ups
- The curated graph enumerates all Annex III points and all Article 5(1) lettered practices, but selected obligations, definitions and fact-dependent exceptions still need expert review.
- Article 49(3) public-deployer registration and the Annex I Section A/Section B product-by-product inventory are not yet modeled; the current Annex I input is a user-confirmed eligibility screen, not an exhaustive product catalogue.
- Claude Code final review is planned for the submission workflow and has not run in this workspace.
- The available local Codex Python runtime is 3.12.14; CI will target Python 3.11.
