# ActPath

[![Tests](https://github.com/maxprojects08-sys/actpath/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/maxprojects08-sys/actpath/actions/workflows/tests.yml)

![ActPath: Is your AI legal in the EU?](submission/screenshots/web-01-landing.png)

**Is your AI legal in the EU? ActPath answers with a path you can check: verdict, duties, dates and the exact paragraph of the AI Act, computed from one embedded Relate graph file.**

**Live, zero install, no login:** https://actpath-eu.vercel.app — judge view with every Cypher query: https://actpath-eu.vercel.app/?mode=judge

Under Article 2(1)(c) the AI Act also reaches providers and deployers outside the EU, US companies included, when their AI system's output is used in the EU. ActPath is legal information, not legal advice.

| Measured result | Value | Reproduce |
|---|---|---|
| Verdicts correct (authored set) | 30/30 (95% CI 88.6–100%) | `python -m scripts.run_eval` |
| Claims backed by a re-checked graph path | 808/808 (95% CI 99.5–100%) | `python -m scripts.run_eval` |
| Legal traps fallen into | 0/17 (95% CI 0–18.4%) | `python -m scripts.run_eval` |
| Parity with an independent Python engine | 45/45 (95% CI 92.1–100%) | `python -m scripts.run_eval` |
| Exhaustive engine parity: every valid combination of Annex III point, Article 5 practice, role, public body, profiling, Article 6(3) exception and four dates | 17776/17776 profiles matching (whole input space, so no interval) | `python -m scripts.exhaustive_parity` |
| Commission guidance examples | 9/10 (95% CI 59.6–98.2%) | `python -m scripts.run_commission_examples` |
| Held-out descriptions written by another model: exact verdict before any follow-up answer | 7/30 (95% CI 11.8–40.9%; 22 ask a question instead, 1 wrong) | `python -m scripts.run_heldout_nl_eval` |
| Same 30 descriptions, measured as the app is used: intake questions answered only from each case's own text (`tests/heldout_nl_answers.json`) | 22/30 (95% CI 55.6–85.8%) after 26 questions (4 still unresolved, 4 wrong) | `python -m scripts.run_heldout_nl_eval` |
| ActPath asks instead of guessing: held-out descriptions, verdicts given without a pending question (`submission/heldout_eval.md`) | answered 8 without asking, 7/8 correct, precision 87.5% (95% CI 52.9–97.8%); asked 22 times; wrong 1 | `python -m scripts.run_heldout_nl_eval` |
| Blind Commission prohibited-practice examples (41, written down before the first run) | 36/41 (95% CI 74.5–94.7%) on the structured screen (17/17 expected prohibitions caught, 95% CI 81.6–100%); 25/41 (95% CI 45.7–74.3%) from the raw text | `python -m scripts.run_commission_extra` |
| Same Cypher, native Relate vs Relate WASM (the browser build, run under Node.js) | 863/863 (95% CI 99.6–100%) identical | `python -m scripts.parity_wasm` |

Sources: `submission/eval_results.md`, `submission/commission_examples.md`, `submission/commission_extra.md`, `submission/parity_wasm.md`. Exhaustive parity: `submission/exhaustive_parity.md`. Per-case held-out results: `submission/heldout_eval.md`. `tests/test_readme_numbers.py` checks the numbers in this README and in `submission/DEVPOST_FINAL.md` against these generated files.

95% CI: Wilson score interval, the range of true rates consistent with the observed k/n. The case sets are small and were chosen by us (most were written by us), so an interval describes uncertainty on cases like these only, not accuracy on real-world systems.

## Run locally in 30 seconds

```bash
# 1. API (Python 3.11+): the legal graph data/ai_act.rl is already in the repo
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-api.txt
uvicorn api.index:app --port 8000

# 2. Web app (Node 20+), in a second terminal
cd web && npm install
ACTPATH_API_ORIGIN=http://localhost:8000 npm run build && npm start   # Windows PowerShell: $env:ACTPATH_API_ORIGIN="http://localhost:8000"; npm run build; npm start
# open http://localhost:3000/?mode=judge
```

## One command

```bash
./setup.sh                               # macOS / Linux
API_PORT=8120 WEB_PORT=8121 ./setup.sh   # other ports
./setup.sh --no-start                    # install and verify only
```

`setup.sh` checks for Python 3.12 (3.11+ accepted, with a note) and Node 20+, creates `.venv`, installs `requirements.txt` and `requirements-api.txt`, checks the SHA-256 of `data/ai_act.rl` against the published value in `data/ai_act.rl.sha256` and runs the read-only judge smoke (`python -m actpath.judge`, integrity seal included), runs `npm ci` in `web/`, builds the web app with `ACTPATH_API_ORIGIN` pointing at the local API, then starts `uvicorn api.index:app` and `next start` on 127.0.0.1 and prints the judge-mode URL (`http://127.0.0.1:8101/?mode=judge` with the default ports 8100 for the API and 8101 for the web app). Ctrl-C stops both servers. A second run skips pip, `npm ci` and `next build` when their inputs have not changed. The API is started with `ACTPATH_EXPECTED_STORE_SHA256` set, so `/api/verify` also pins the store hash.

Windows: `powershell -ExecutionPolicy Bypass -File .\setup.ps1` (same steps; `$env:API_PORT` / `$env:WEB_PORT`, `-NoStart`). **`setup.ps1` is untested:** it parses under PowerShell 7.4, but it has not been run on Windows.


```
Next.js app (web/, Vercel)  --/api/*-->  FastAPI (api/index.py, Vercel Python)  --read-only Cypher-->  data/ai_act.rl (Relate, single file)
```

The web app holds no legal rules of its own: the verdict, duties, articles and dates on screen come from the API, which computes them with Cypher on the Relate file. The exceptions are recorded evaluation results (static JSON in `web/public/`; `/api/benchmark` and `/api/heldout` parse the reports in `submission/`), the example list, and the decision-layer export `web/public/decision.cypher`.

Before asking anything, the web wizard reads the description back under **What we understood**, highlighting the user's own phrases that led to each fact (`suggested_facts.fact_reasons`). The offline intake also names 92 everyday uses (`suggested_facts.topics`, from spam filtering to credit scoring), so a harmless description gets a plain answer such as "You're talking about email spam filtering. In principle, email spam filtering raises no problem under the AI Act", and it reads a wider range of everyday phrasings for Article 5, Article 50, general-purpose AI, Annex I and role words. It then asks at most three questions, one per screen (four if the user rejects the use it suggests). The web app uses a dark visual design. Some screenshots in this README were taken before the last changes: they can still show the earlier logo, the earlier graph size in the header (1,838 nodes and 4,199 relationships; the app now shows 2,938 and 5,350), the "Under the hood" switch (now "Expert mode") and the earlier result page. The older Streamlit interface is kept as a legacy local UI (see "Legacy local UI (Streamlit) and full local setup" below).

## Inspect the graph in 10 seconds

```bash
make judge        # or: python -m actpath.judge (no make on Windows)
```

It opens `data/ai_act.rl` read-only and prints the store path, SHA-256, Relate version, decision-layer and official-text-layer counts, a one-line integrity seal (the source SHA-256 sealed in the store matches the committed `data/ai_act.json`), then runs three named Cypher queries (the recruitment-screening verdict path, the cv-formatting-tool what-if flip when profiling is switched on, and a whole-Act full-text search for "human oversight") with their rows and timings. It finishes in about a second and exits non-zero if any check fails.

Every `/api/screen` and `/api/what-if` answer carries the same seal in its `provenance` block (`store_sha256`, `graph_version`). `/api/verify` also returns the seal and refuses with HTTP 409 if the served store's sealed source SHA-256 or `graph_version` differs from the committed `data/ai_act.json` (Relate builds are not byte-for-byte reproducible, so the committed reference is the source hash sealed into the store; a deployment can also pin the exact file with `ACTPATH_EXPECTED_STORE_SHA256`).

For the full integrity report, run `python -m actpath.verify`. It checks the shipped store against the JSON source and prints its SHA-256, Relate version, decision/text layer counts, relationship types, indexes, and five timed read-only queries. It exits non-zero if the store is stale, incomplete, missing required indexes, or any headline query fails. The equivalent script command is `python scripts/verify_store.py`; the same report is available at `GET /api/graph/stats`.

In the browser, `web/components/RelateConsole.tsx` (Explore → "Relate in your browser") runs Relate itself, inside a Web Worker with a 5-second limit per query and only prepared, bounded read-only queries (no free-form Cypher, so a heavy query cannot freeze the tab), compiled to WebAssembly (`@relate/relate-wasm` 1.5.0, vendored unchanged in `web/public/relate-wasm/`), over the decision layer: it checks the SHA-256 of `web/public/decision.cypher` (168 nodes, 498 relationships, 171 KB, generated by `python scripts/export_decision_layer.py`) against `decision.cypher.json`, loads it into an in-memory store and runs Cypher locally. The WebAssembly build opens in-memory or OPFS stores only and cannot open an `.rl` file, so the decision layer ships as a Cypher script rather than a `.rl` file.

Native vs WASM parity: 863/863 (95% CI 99.6–100%) read-only queries return identical results on native `relate-db` 1.5.0 and the vendored WebAssembly build, both loaded from the same `decision.cypher` (726/726 (95% CI 99.5–100%) of them also match native `data/ai_act.rl`); reproduce with `python -m scripts.parity_wasm`, report in [`submission/parity_wasm.md`](submission/parity_wasm.md).

## Relate at a glance

| Question | Answer |
|---|---|
| Relate mode | **Single file**, embedded through `relate-db==1.5.0` (no server) |
| Where the data lives | `data/ai_act.rl` — the canonical legal graph, committed to this repository; source of truth: `data/ai_act.json` |
| What the graph models | A full-text layer from the 27 July 2026 consolidation (articles, paragraphs, points, chapters, sections and annexes), all 180 recitals from the original Official Journal text, explicit cross-references, Article 3 definitions, cited Article 99/101 penalty tiers, Digital Omnibus amendment articles, and the curated decision layer (2,938 nodes, 5,350 relationships) |
| Other Relate files | `data/audits/*.rl` (one per saved screening), `data/audits/portfolio.rl`, `data/proposals.rl`, and Ask ActPath session graphs — all created locally on demand |
| Inspect it without the app | `relate serve --mcp stdio --database ./data/ai_act.rl --read-only`, or the web app's **Explore** view (Streamlit: the **Explore the graph** tab) |
| Freshness check | On startup the app compares the stored `graph_version` and the SHA-256 of `ai_act.json` with the file and rebuilds only if they differ |

## How ActPath uses Relate

The legal graph is embedded in the single canonical file `data/ai_act.rl`, built from [`data/ai_act.json`](data/ai_act.json). Each audit queries that persistent graph through a read-only Relate connection. User-selected point codes, roles, and exception answers are passed as Cypher parameters; the app does not rebuild the legal graph in Python during an audit.

Relate returns native Cypher path values. ActPath presents the connected path components for a conclusion together as one evidence record, including the Annex III point, risk category, obligation, role, article, and application date. Every displayed conclusion, obligation, article, and key date receives an evidence ID tied to a QueryRun and path. Before return to the UI, ActPath reruns the cited read-only Cypher and marks a claim uncertain when its node/relationship path cannot be reproduced. The result view draws one graph with unique nodes, then shows the individual paths in collapsed sections. Each path exposes its query, QueryRun, evidence ID, and verification state.

The graph includes typed `AnnexIIIPoint`, `AnnexIIIArea`, `RiskCategory`, `Obligation`, `Role`, `Article`, and `ApplicationDate` nodes. Article 6(3) exceptions connect to assessment and registration duties. GPAI model-provider duties under Article 53 are separated from the Article 53(1)(b) information supplied to downstream providers that integrate a third-party model.

Articles 53 and 55 remain on the existing GPAI provider audit path. Article 54(1)'s authorised-representative obligation is separately cited and scoped to GPAI model providers established outside the Union; it is not shown as a universal duty in the current screening verdict.

The official text layer is generated by `python scripts/import_act_text.py --write` from the checked-in EUR-Lex XHTML under `data/sources/`; run `python scripts/build_graph.py` afterwards to rebuild the Relate store. It includes 119 consolidated article units (including inserted lettered articles), 552 numbered paragraphs, 700 enumerated points and subpoints, 25 section headings, all 180 original recitals, 50 cited external-instrument reference nodes, 69 Article 3 definition nodes, six cited Article 99/101 penalty nodes, the four articles of Regulation (EU) 2026/1744, and the official text of the GDPR (Regulation (EU) 2016/679: 99 articles, 173 recitals, 372 paragraphs and 381 points). `REFERS_TO`, `RECITAL_EXPLAINS`, `AMENDS`, `GROUNDED_IN`, `DEFINED_IN`, `USES_TERM` and `PENALISED_BY` edges retain the exact source phrase where applicable. These official-text nodes are searchable through the same full-text and deterministic vector indexes. The graph currently has 2,938 nodes and 5,350 relationships; it is smaller than the exploratory 3,000–5,000-node target because this import models legal provisions and explicit references, not sentence-level filler nodes.

Official text coverage, checked against the local EUR-Lex XHTML by `python -m scripts.coverage_report` (report in [`submission/coverage.md`](submission/coverage.md)). Two separate measures. **Full text, identical to the official text:** 119 of 119 articles, 552 of 552 numbered paragraphs, 14 of 14 annexes and 180 of 180 recitals, each node's text equal to the official text character for character after whitespace normalisation (the check the script runs). **Annex points as their own nodes:** 187 of 187 annex points, each with wording identical to the official point; the wording of 187 of 187 official annex points is also inside the full text of its annex node. Obligations with a `GROUNDED_IN` link to official text: 39/39 (19 to a paragraph, 20 to the whole article they cite).

Relate also maintains local vector and full-text indexes. A deterministic 512-dimensional feature-hash vector suggests the three closest Annex III **points** for user confirmation. Retrieval helps find legal text; it does not determine risk. In the legacy Streamlit app, the bounded **Explore the graph** console runs read-only Cypher and displays graph/table results and schema counts; the web app's **Explore** view has no free-form query box, only prepared questions ("Ask the graph a question"), each shown with its rows, its Cypher and the time. Saved audits use separate `.rl` files in `data/audits/`; **Re-verify against current law** reruns their saved facts and cited paths, then reports **still holds**, **changed**, or **no longer supported** with the current evidence graph.

The legal store also contains a small, separately typed set of Commission classification examples and interpretations. They link to the statutory nodes they discuss but are labeled `CommissionGuidance` and `non_binding_guidance`; they never replace the Regulation text or independently decide a verdict. The Annex I and Annex III files are Commission consultation drafts published 19 May 2026. Their examples are indicative, non-exhaustive and may change. The Article 5 guidance is also non-binding. Source PDFs, official landing-page citations, page/paragraph references, hashes, and scope notes are recorded in [`data/commission_benchmarks/README.md`](data/commission_benchmarks/README.md).

Run `python -m scripts.run_commission_examples` to regenerate [`submission/commission_examples.md`](submission/commission_examples.md), which records the reading, ActPath result, and Relate graph path for each translated example, including honest misses. This is a consistency check against draft or interpretive guidance, not an independent benchmark. `GET /api/benchmark` reads this report and the generated `submission/eval_results.md`; neither result set is hard-coded into the endpoint.

```mermaid
flowchart LR
  F[User facts passed as Cypher parameters] --> P[Annex III point]
  P --> A[Annex III area]
  A --> R[Risk category]
  R --> O[Role-specific obligation]
  O --> RO[Provider or deployer role]
  O --> AR[Article]
  O --> D[Application date]
  R --> E[Article 6(3) exception]
  E --> X[Article 6(4) assessment and Article 49(2) registration]
  M[GPAI model provider] --> G[Article 53 model-provider obligation]
  T[Third-party GPAI model] --> I[Article 53(1)(b) downstream information]
```

## Why Relate

ActPath uses Relate as an embedded, single-file graph engine rather than a separate server or in-memory Python dictionary, keeping the legal graph inspectable, transactional, and queryable from both Streamlit and MCP clients.

Historical pre-GDPR benchmark, measured on Python 3.11.9 with the then-shipped graph (1,838 nodes and 4,199 relationships, per-label uniqueness constraints, and vector/full-text indexes): median clean graph build was **8,353.8 ms** across five builds; median Recruitment audit was **1,914.0 ms** across ten runs, using **10 read-only Relate Cypher queries** (**143.6 ms** combined query time). These timings were measured locally and are not a hosted-demo service-level guarantee.

Historical measurement, taken on the earlier 31.3 MB store (the store is 49.7 MB since the GDPR text was added): the FastAPI Recruitment screen was measured locally through `TestClient` with a fresh process and that store: first request **0.52 s**, repeated identical requests **0.008 s median** (0.012 s max across ten) with the bounded deterministic demo-response cache; the warm-path regression test enforces **<1 s**. The first request remains below the 2 s cold-start target. A compressed archive of tracked files matched by Vercel's `data/` and `submission/` include set was **7.4 MB** (42.7 MB uncompressed, including the 31.3 MB `.rl` file); this excludes the Python runtime and installed function dependencies, which Vercel packages separately. The API caches its read-only Relate connection per worker thread because the driver enforces thread affinity.

| Relate feature | Where it is in the code | Why it matters |
| --- | --- | --- |
| Local `.rl` files & `read_only=True` connections | [`actpath/graph_audit.py`](actpath/graph_audit.py), [`actpath/explorer.py`](actpath/explorer.py), [`actpath/storage.py`](actpath/storage.py) | Embeds the legal graph in `data/ai_act.rl` with zero external database setup and enforces read-only isolation during audits, Explorer queries, and saved-audit scans. |
| Native Cypher paths (`relate.Path`) | [`actpath/graph_audit.py`](actpath/graph_audit.py) (`_native_path`, `_combined_native_path`), [`actpath/explorer.py`](actpath/explorer.py) | Returns connected `AnnexIIIPoint` -> `RiskCategory` -> `Obligation` -> `Role` -> `Article` -> `ApplicationDate` chains and variable-length `[ *1..5 ]` paths directly for visual explanation. |
| Shortest paths and quantified path patterns | [`actpath/explorer.py`](actpath/explorer.py) (`SHORTEST_SYSTEM_OBLIGATION_QUERY`), [`actpath/ui/explorer.py`](actpath/ui/explorer.py) | The prepared portfolio query uses `SHORTEST 1` from an AI system to an applied obligation reference. `shortestPath()` and quantified path patterns were also executed against Relate 1.5.0 in the regression tests. |
| `PROFILE` query plans | [`actpath/explorer.py`](actpath/explorer.py) (`profile_read_only_query`), [`actpath/ui/explorer.py`](actpath/ui/explorer.py) | The Explorer can show a bounded query's execution plan with the local Relate CLI. PROFILE plans are disabled on the hosted demo; ordinary read-only queries remain available. |
| Relate `clone` and `info` for auditor exports | [`actpath/auditor_package.py`](actpath/auditor_package.py), [`actpath/ui/saved_audits.py`](actpath/ui/saved_audits.py) | The Saved audits tab exports a ZIP containing a cloned `.rl` audit and a manifest with SHA-256 hashes, legal graph version, profile, and replay queries. The optional CLI supplies `clone` and `info`; without the CLI, the audit file is copied and its manifest still contains the integrity metadata. |
| Parameterized Cypher queries | [`actpath/graph_audit.py`](actpath/graph_audit.py), [`actpath/explorer.py`](actpath/explorer.py) (`EXPLAIN_CONCLUSION_QUERY`) | Passes user facts (`$point_ids`, `$role_id`, `$confirmed_ids`, `$code`) as bound parameters so user inputs never mutate or inject Cypher into the legal database. |
| Native hybrid fusion: `SEARCH ... COMBINE (VECTOR INDEX ..., FULLTEXT INDEX ...) USING WRRF` | [`actpath/retrieval.py`](actpath/retrieval.py) (`NATIVE_HYBRID_RETRIEVAL_QUERY`, `retrieve_legal_nodes`), [`actpath/db.py`](actpath/db.py) (`preview=`), [`tests/test_retrieval_fusion.py`](tests/test_retrieval_fusion.py) | Relate fuses `VECTOR INDEX legal_node_embedding` and `FULLTEXT INDEX legal_node_text` itself with weighted reciprocal rank fusion (k = 60, equal weights) in one `SEARCH`, then the query follows `SUPERSEDED_BY` to current provisions. In relate-db 1.5.0 this is a preview feature, opted into once for every read connection in `actpath/db.py` with `relate.connect(..., preview="hybrid-search")` (or `RELATE_PREVIEW=hybrid-search` for the CLI). The earlier hand-written Cypher RRF (`HAND_WRITTEN_RRF_QUERY`) is kept as a test oracle and as the fallback when the preview is unavailable: on 140+ natural-language descriptions both select the same sources; the only difference is that when two candidates have exactly equal per-index scores the engine, not node id, orders them, which can shift a fused score slightly. Two single-index subqueries still report each source's per-index rank and score for display, so a retrieval runs the full-text search twice (about 80 ms extra). |
| Uniqueness constraints per legal label | [`scripts/build_graph.py`](scripts/build_graph.py) (`create_database`) | Enforces `CREATE CONSTRAINT ... REQUIRE n.id IS UNIQUE` on `LegalNode` and every legal node label so duplicate legal IDs fail at the database boundary. |
| Explicit transactions (`commit` / `rollback`) | [`actpath/storage.py`](actpath/storage.py) (`save_audit`), [`actpath/law_updates.py`](actpath/law_updates.py) (`_apply_migration`) | Writes each audit snapshot and migration atomically with `autocommit = False`, rolling back and cleaning up if any step fails so partial `.rl` files are never left behind. |
| Bitemporal legal time | [`actpath/graph_audit.py`](actpath/graph_audit.py) (`APPLICATION_VERSION_QUERY`, `OMNIBUS_DATE_IMPACT_QUERY`), [`data/ai_act.json`](data/ai_act.json) | ActPath's own modelling pattern separates `recorded_from` (publication) from `valid_from` (effective date) and links original deadlines via `SUPERSEDED_BY`; it is not a built-in Relate engine feature. |
| Migration rehearsal & graph fingerprinting | [`actpath/law_updates.py`](actpath/law_updates.py) (`rehearse_digital_omnibus`), [`data/migrations/2026_1744.json`](data/migrations/2026_1744.json) | Reconstructs a disposable pre-amendment copy, applies the Omnibus migration transactionally, compares SHA-256 fingerprints for undeclared losses, and flags affected saved audits read-only. |
| `QueryRun` provenance graph | [`actpath/query_log.py`](actpath/query_log.py) (`record_query_run`), [`actpath/storage.py`](actpath/storage.py) (`save_audit`, `find_audits_using_article`) | Records every Cypher query executed by `run_audit` as `(:Audit)-[:RAN]->(:QueryRun)-[:TOUCHED]->(:LegalRef)` inside each audit `.rl`, powering timelines and cross-audit "Which saved audits used Article X?" queries. |
| Read-only MCP server | [`scripts/check_mcp.py`](scripts/check_mcp.py), `relate serve --mcp stdio --read-only` | Exposes only `get_schema` and `read_cypher` over `data/ai_act.rl` or any `data/audits/*.rl` snapshot for external AI agents without write access. |
| ActPath MCP tools and human-gated proposals | [`scripts/actpath_mcp.py`](scripts/actpath_mcp.py), [`actpath/proposals.py`](actpath/proposals.py) | Adds seven read-only ActPath tools and two proposal tools. Proposals are kept outside the legal database and require an explicit human decision in the UI. |

```mermaid
flowchart LR
  UI["Streamlit UI (app.py)"] --> INTAKE["Intake & Fact Extraction (actpath/intake.py, extraction.py)"]
  INTAKE --> AUDIT["run_audit (actpath/audit.py, graph_audit.py, retrieval.py, query_log.py)"]
  AUDIT -->|"read_only=True Cypher + SEARCH COMBINE USING WRRF"| AIACT["data/ai_act.rl (Canonical legal graph)"]
  UI -->|"read_only=True Explorer & Law updates"| AIACT
  AUDIT -->|"save_audit (explicit commit/rollback + QueryRun)"| AUDITS["data/audits/*.rl (Isolated audit graphs)"]
  UI -->|"Saved audits & Article X scan (read_only=True)"| AUDITS
  MCP["Relate MCP Client (get_schema, read_cypher)"] -->|"relate serve --mcp stdio --read-only"| AIACT
  MCP -->|"relate serve --mcp stdio --read-only"| AUDITS
  ACTPATH_MCP["ActPath MCP tools"] -->|"read_only=True"| AIACT
  ACTPATH_MCP -->|"verify / search read-only"| AUDITS
  ACTPATH_MCP -->|"pending proposals only"| PROPOSALS["data/proposals.rl"]
```

## Evaluation

The evaluation includes 30 authored adversarial and representative cases in `tests/eval_traps.json`, with 17 explicit traps. It covers Article 6(3), profiling, original and amended dates with `as_of` / `as_known_on`, downstream GPAI information rights, public/private deployers, Annex III point 2, prohibited/high-risk precedence, transparency, role boundaries, and minimal-risk duties. The cases were authored by the ActPath project author; they are a reproducible regression set, not an independent legal benchmark or proof of legal completeness.

`python -m scripts.run_eval` reruns both ActPath and a deliberately simple baseline that searches `data/ai_act.json` by keywords only; the baseline does not use a graph or dates. The generated `submission/eval_results.md` records verdict correctness, exact required/forbidden article assertions, exact key dates, traps fallen, and the share of ActPath conclusion claims backed by returned Relate paths. LLM answers are not generated by the evaluator (no API key is used). Answers collected by hand from four general-purpose models, with tools off, are scored separately by `python -m scripts.score_llm_baseline` in [`submission/llm_baseline.md`](submission/llm_baseline.md), with an exact McNemar test per run; on this small, self-written set every run returned the expected verdict in 29-30/30 cases and all expected verdicts, provisions and dates in 13-22/30 (strict) against ActPath's 30/30 (95% CI 88.6–100%). Only one of the ten exact McNemar tests is not significant at 0.05 (Sonnet, lenient scoring: 25/30, p = 0.06); with a Bonferroni correction, 5 of the 10 stay significant. Scored exactly like the models (listed duties only), ActPath gets 29/30, and the report shows the tests again under that scoring.

| Evaluation set | Correct | Accuracy | Command |
| --- | ---: | ---: | --- |
| ActPath 30-case evaluation | 30/30 (95% CI 88.6–100%) | 100% | `python -m scripts.run_eval` |
| ActPath graph-backed claims | 808/808 (95% CI 99.5–100%) | 100% | `python -m scripts.run_eval` |
| Qwen held-out verdicts (no answers; unresolved counts as a miss) | 7/30 (95% CI 11.8–40.9%) | 23.3% | `python -m scripts.run_heldout_nl_eval` |
| Qwen held-out Annex III point sets (non-low-confidence) | 26/29 (95% CI 73.6–96.4%) | 89.7% | `python -m scripts.run_heldout_nl_eval` |
| Qwen held-out Article 5 practice sets (non-low-confidence) | 26/29 (95% CI 73.6–96.4%) | 89.7% | `python -m scripts.run_heldout_nl_eval` |
| Keyword JSON baseline verdicts | 17/30 (95% CI 39.2–72.6%) | 56.7% | `python -m scripts.run_eval` |
| Independent JSON rule engine parity (30 eval + 15 golden) | 45/45 (95% CI 92.1–100%) | 100% | `python -m scripts.run_eval` |
| Exhaustive engine parity (every valid input combination; whole space, so no interval) | 17776/17776 | 100% | `python -m scripts.exhaustive_parity` |
| Temporal evaluation: duties active on 6 dates, law as known on the date and before/after the Digital Omnibus (45 cases; pairs share cases, so no interval) | 270/270 case-date pairs | 100% | `python -m scripts.temporal_eval` |
| Natural-language descriptions, no API key (5 challenge prompts + 30 reworded variants + 9 demo descriptions) | 44/44 (95% CI 92.0–100%) | 100% | `python -m pytest -q tests/test_natural_language_intake.py` |
| Held-out point and prohibited-practice suggestions (27 unseen paraphrases + 8 new diagnostics) | 35/35 (95% CI 90.1–100%) | 100%; 0 incorrect confident detections | `python -m scripts.run_heldout_eval` |

The 30 Qwen-written descriptions are kept separate in `tests/heldout_nl_cases.json`; none were used to tune extraction rules. This held-out run has no scripted answers, so the evaluator reports a question instead of guessing when a decisive fact is missing. ActPath asks instead of guessing: before any question is answered it answered 8 without asking, 7/8 correct, precision 87.5% (95% CI 52.9–97.8%); asked 22 times; wrong 1. After its questions are answered from each case's own text: answered 26 of 30, 22/26 correct, precision 84.6% (95% CI 66.5–93.8%); still asks 4 times; wrong 4. On the blind Commission prohibited-practice set neither track can ask (both screen directly), so precision equals the score: screen track answered 41 without asking, 36/41 correct, precision 87.8% (95% CI 74.5–94.7%); asked 0 times; wrong 5 ([`submission/commission_extra.md`](submission/commission_extra.md)). Per-case misses and point/practice detections are recorded in [`submission/heldout_eval.md`](submission/heldout_eval.md). No plain-text LLM answers were collected for this held-out set; when available, score saved runs with `python -m scripts.score_heldout_llm_answers --cases tests/heldout_nl_cases.json --answers-dir PATH` (one subfolder per run, containing `<case-id>.txt`).

The evaluation tests enforce at least 29/30 correct ActPath cases, zero fallen traps, graph evidence for every reported conclusion claim, and exact parity from a pure-Python rules engine that reads `data/ai_act.json` without Relate. The two independent verdict paths, article sets, and dates match across all 30 evaluation and 15 golden profiles. Full per-case results are in [`submission/eval_results.md`](submission/eval_results.md). `python -m scripts.exhaustive_parity` extends the parity check from 45 profiles to every valid combination of the input facts it varies: 17776/17776 profiles matching. [`submission/exhaustive_parity.md`](submission/exhaustive_parity.md) defines the valid combinations and documents the reference-engine fix the run led to (13776/17776 before, 17776/17776 after; the product's conclusions did not change). `python -m scripts.temporal_eval` checks dates: for all 45 cases on 2025-01-15, 2025-03-01, 2025-09-01, 2026-09-01, 2027-12-03 and 2028-08-03, each with the law as known on that date and as known before and after the Digital Omnibus (Regulation (EU) 2026/1744), the duties the Relate engine shows as active equal those the reference engine dates from the law in force that day: 270/270 case-date pairs (810/810 runs). Method, counts per date and mismatches: [`submission/temporal_eval.md`](submission/temporal_eval.md).

The 44 offline intake cases include the five challenge prompts, 30 differently worded scenarios across Annex III areas, Article 5 prohibitions, transparency, third-party GPAI and minimal-risk use, plus all nine prepared demos. On the five newly supplied challenge prompts, the previous text-only keyword flow matched 2/5 (95% CI 11.8–76.9%) expected verdicts (40%); the new extraction plus at most two answers reaches 5/5 (95% CI 56.6–100%), and the full natural-language set passes 44/44 (95% CI 92.0–100%). The downstream customer-service tool remains a minimal-risk result for its deployer while showing the Article 53(1)(b) information reference: provider-only duties are not assigned to a downstream user. The tests clear `OPENAI_API_KEY`; this authored regression set is not an independent benchmark.

The separate held-out extraction set is not used to author or tune the 44-case intake set. It checks 35 descriptions (including eight new diagnostics) against expected Annex III points and Article 5 practices: 35/35 (95% CI 90.1–100%) matched and no extra point or practice was selected. A place-only police-crime heatmap remains unclassified under the person-focused Annex III 6(a)-(e) and Article 5(1)(d) rules and prompts for clarification. These are authored offline regression examples, not an independent legal benchmark.

## Demos

- **Ambiguous hiring role** — stops with “One more fact decides the result” (“Needs one more fact” in the Streamlit app) and asks whether you provide the AI or use someone else's; in the web app this example is not in the examples list, open it with `/?demo=ambiguous-hiring-role`.
- **Recruitment screening** — Annex III 4(a), deployer duties, and the workplace notice.
- **Customer support chatbot** — Articles 50(1)/(2) and third-party GPAI information under Article 53(1)(b).
- **School exam emotion monitoring** — prohibited-practice screen under Article 5(1)(f).
- **Credit scoring** — Annex III 5(b), Article 27 assessment, and the absence of an Article 26(7) notice.
- **CV formatting tool** — Article 6(3) narrow-task example; the What-if panel shows profiling flips the result to high-risk.
- **Deepfake generator for public-interest content** — Article 50(2)/(4) transparency.
- **Electoral microtargeting** — Annex III point 8(b).
- **Spam filter** — minimum-risk baseline and Article 4 literacy.
- **Biometric policing scenario** — potentially prohibited use requiring urgent human legal review.
- **General-purpose AI model provider** — Article 53 model-provider duties.

These are illustrative scenarios. Review each fact and legal citation against the official text and the real deployment context.

## Demo workspace and portfolio impact

On a clean checkout, ActPath prepares a local demo workspace with five saved `.rl` audit files and five portfolio entries: CandidateMatch, CreditLens, VoteReach, HelpDesk AI, and InboxGuard. The **Load demo workspace** sidebar button can create or repair these examples. The portfolio records legal references, model dependencies, and `DEPENDS_ON` links.

Use **Law updates** and **Rehearse Digital Omnibus migration** to apply the Annex III/Annex I date amendment to a disposable graph copy. The impact view reports direct matches and follows portfolio dependencies. In the seeded example, CandidateMatch, CreditLens, and VoteReach are direct Annex III date impacts; HelpDesk AI and InboxGuard are downstream impacts connected through CreditLens. The rehearsal shows the changed graph fingerprints and does not modify the live legal graph or saved audits.

## Query provenance and Ask ActPath

The screening result displays **“Answered by N Relate Cypher queries”**, where `N` is measured for that specific screening, and opens a per-query table with duration, rows, and touched legal references. Saved audits store query status and provenance as `QueryRun` nodes. Failed Cypher calls are recorded in a separate ignored `.rl` file with status `rolled_back` and the error text; they do not write into the canonical legal graph. In **Saved audits**, **Export auditor package** creates a ZIP with a cloned audit `.rl` (or a file copy if the Relate CLI is unavailable) and a JSON manifest containing audit/legal graph hashes, the legal data version, saved facts, and ordered Cypher/parameter records for replay.

The **Ask ActPath** tab routes common questions offline to screening, legal-graph lookup, portfolio impact, or saved-audit search. For example, “What are the dates for Annex III point 4(a)?” routes to the read-only Explorer; a system description such as “We deploy an AI tool at work to rank job applicants” routes to `run_audit`. Each response appends `AgentSession -> ToolCall -> QueryRun -> TOUCHED -> LegalRef` provenance to a session `.rl` file and renders the trajectory in the tab. Failed tool steps carry status `rolled_back` and the error. ToolCall and QueryRun IDs have uniqueness constraints. Optional OpenAI routing is disabled unless the user opts in and a key is configured.

For eligible deployers that are public authorities (and the other public bodies and persons acting on their behalf named in the provision), the graph includes the Article 49(3) duty to register the deployer, select the Annex III system, and register its use in the EU database before use. Annex III point 2 is excluded from that duty. This is a screening path, not a connection to the EU database.

## Legacy local UI (Streamlit) and full local setup

Use the one-command launcher for your operating system:

```bash
./run.sh
```

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

Both launchers require Python 3.11 or newer, create a local `.venv`, install the pinned dependencies when missing, remove a broken or mismatched environment, and start Streamlit. On first run, package installation downloads about 560 MB and usually takes 1–3 minutes. The committed `data/ai_act.rl` is used as-is; the standalone build command only regenerates it from `data/ai_act.json`.

For manual setup, use Python 3.11:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/build_graph.py
python -m streamlit run app.py
```

On macOS or Linux, use the same commands with `python3` and the POSIX environment path:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/build_graph.py
python -m streamlit run app.py
```

| Problem | Fix |
| --- | --- |
| Ubuntu reports `ensurepip` or `venv` is missing | Install `python3-venv` (or the matching version, such as `python3.12-venv`) with `sudo apt install python3-venv`. |
| Ubuntu 22.04 does not provide a supported Python | Install Python 3.12 from the deadsnakes PPA, including `python3.12-venv`, or set `PYTHON_BIN` to another Python 3.11+ interpreter. |
| Windows on ARM cannot install a dependency wheel | Use x64 Python 3.11+ under emulation. |

The Python `relate-db` wheel does not include the `relate` CLI. PROFILE plans require a separately installed local Relate CLI; they are disabled on the hosted demo.

Open the local URL printed by Streamlit, usually `http://localhost:8501`. Dependencies, including Streamlit 1.68.0 and `relate-db` 1.5.0, are pinned in `requirements.txt`.

## Reproduce the clean CI checks

From a fresh Python 3.11 environment, the GitHub Actions job installs the same project dependencies, builds the legal graph from `data/ai_act.json`, runs the test suite, evaluation, and all-tab Streamlit AppTest. To repeat the checks locally from the repository root:

```powershell
python -m pip install -r requirements.txt -r requirements-api.txt ruff==0.17.6 mypy==2.4.1
python -m pip check
python -m scripts.check_cloud_readiness
python scripts/build_graph.py
python -m ruff check actpath scripts tests app.py
python -m mypy --ignore-missing-imports actpath
python -m pytest -q            # fast tests, about a minute
python -m pytest -q -m slow    # graph builds, Streamlit AppTest flows, evaluation sweeps (about five minutes)
python -m scripts.run_eval
python -m actpath.judge
```

`pytest -q` deselects tests marked `slow` (configured in `pyproject.toml`); CI runs both selections.

## Deploy to Streamlit Community Cloud

The live Community Cloud demo is published at [actpath.streamlit.app](https://actpath.streamlit.app). The `python -m scripts.check_cloud_readiness` check verifies pinned dependencies, the Windows-only package marker, the committed Relate file, and Linux CI configuration; it does not deploy or test a live Cloud instance. Community Cloud deploys from GitHub; the app entry point is `app.py` at the repository root, and the pinned `requirements.txt` and `.streamlit/config.toml` are already in place. The pinned `relate-db==1.5.0` release provides Linux manylinux wheels, so no additional `apt` packages are required.

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) and authorize access to [`maxprojects08-sys/actpath`](https://github.com/maxprojects08-sys/actpath).
2. In your Community Cloud workspace choose **Create app**, then select the repository, `main` branch, and `app.py` entry point.
3. Open **Advanced settings** and choose **Python 3.11** (tested) or **Python 3.13**. Python is selected at deployment; changing it later requires deleting and redeploying the app.
4. Choose **Deploy**. ActPath opens the committed `data/ai_act.rl`; it rebuilds the file from `data/ai_act.json` only if the source fingerprint differs.
5. To enable the optional LLM, add `OPENAI_API_KEY` in the app's Community Cloud **Secrets** settings. Never commit the key. The app also works without this secret.

Community Cloud runs on Linux and copies the files in the GitHub repository into the app environment. Its local filesystem is not guaranteed to persist; treat saved `.rl` audits as temporary in a hosted demo and download any checklist you need to keep. PROFILE query plans require a local Relate CLI and are disabled on the hosted demo.

References: [Community Cloud dependencies and Python versions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [select Python during deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/upgrade-python), [local storage persistence limits](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data), and [`relate-db` Linux wheels](https://pypi.org/project/relate-db/1.5.0/).

## Local HTTP API

The optional FastAPI backend calls the same Python screening engine and reads `data/ai_act.rl` through Relate. It never writes to the repository or exposes saved audits, proposals, or the AI portfolio. Streamlit remains the full local app and the hosted fallback.

Start the API from the repository root with `./run.sh --api` on macOS/Linux or `./run.ps1 --api` on Windows. The scripts install the separate `requirements-api.txt` into the project virtual environment on first use and serve `http://127.0.0.1:8000`; open `/docs` for the interactive OpenAPI page. To start Streamlit, run the script without `--api`. For a manual API environment, install `requirements-api.txt` and run `uvicorn api.index:app --reload --port 8000`.

The HTTP contract, example requests and responses, CORS policy, and read-only Cypher examples are documented in [`docs/API.md`](docs/API.md). The API reads the canonical Relate graph and caches a fingerprinted copy in a writable temp directory (or `ACTPATH_DATA_DIR`) for serverless deployments. Set comma-separated browser origins in `ACTPATH_CORS_ORIGINS`; the demo default is `*`. The hosted demo runs this API as a Vercel Python function (`vercel.json`); the web app proxies `/api/*` to it (`web/next.config.mjs`).

**What-if in a rolled-back transaction.** `POST /api/what-if` never runs against the canonical store. It copies the served store to a disposable file in `/tmp` (or `ACTPATH_DATA_DIR`), opens one writable Relate connection on the copy with `autocommit = False` (the Relate 1.5.0 Python API: the first statement begins the transaction, `rollback()` ends it), and routes every query of both screenings and their evidence replays through that connection. After the comparison it writes a probe node inside the same transaction, rolls back, and checks the probe is gone; if it survived, the request fails and the copy is discarded. The response reports this in `execution` (`{"transaction": "rolled_back", "store": "disposable copy", "write_probe": "discarded"}`). The copy and its connection are reused across requests on one worker thread, because opening a writable store costs far more than copying it; `python -m scripts.measure_what_if_latency` prints both on your machine. `tests/test_what_if_transaction.py` checks that the SHA-256 of `data/ai_act.rl` is unchanged after a what-if, that writes inside the transaction are discarded, that a failed rollback fails closed, and (with `pytest -m slow`) that every demo what-if returns the same response as the old direct read. The judge-mode record is [`submission/what_if_transaction.json`](submission/what_if_transaction.json), written by `python -m scripts.export_what_if_transaction`. The Streamlit What-if panel uses the same envelope.

## Audited our own graph

- **Graph integrity:** 0 errors and 0 warnings — `python scripts/validate_graph.py`.
- **Graph evidence:** 808/808 (95% CI 99.5–100%) claims have graph paths, and independent rule-engine parity is 45/45 (95% CI 92.1–100%) — `python -m scripts.run_eval`; exhaustive parity over every valid input combination is 17776/17776 — `python -m scripts.exhaustive_parity`.
- **Commission draft examples:** 9/10 (95% CI 59.6–98.2%) broad readings reproduced — `python -m scripts.run_commission_examples`. The CV-formatting example is the miss because its paragraph does not establish all cumulative Article 6(3) conditions.
- **Blind Commission prohibited-practice examples:** 41 examples from the Commission's Article 5 guidelines, committed before ActPath was first run on them and published as they came out: 36/41 (95% CI 74.5–94.7%) on the structured screen (17/17 expected prohibitions caught, 95% CI 81.6–100%), 25/41 (95% CI 45.7–74.3%) from the raw text through the offline intake — `python -m scripts.run_commission_extra`, report in [`submission/commission_extra.md`](submission/commission_extra.md).

These are project-authored consistency checks, not independent legal benchmarks.

## Describe and analyze

The **Screen AI system** tab guides a reviewer through four steps: describe the AI use, confirm the provider/deployer role, review point-level Annex III suggestions and relevant context questions, then analyze. The result starts with a color-coded risk verdict, plain-language duties, the key application date, and one evidence graph. **What if? Change facts and compare** shows paths for an alternative scenario; **For experts** contains query provenance, full paths and Cypher, legal dates, and assumptions. The sidebar can open any of the nine prepared results directly or seed the judge demo workspace.

## Optional OpenAI extraction

The structured form, graph, local point suggestions, and audits work without an API key. To use the optional extraction helper, install `requirements-llm.txt`, set `OPENAI_API_KEY`, and opt in at the form. It sends the description to OpenAI only after consent and returns factual point suggestions; it does not classify risk. The provider is OpenAI and the default model is [`gpt-6.2-sol`](https://developers.openai.com/api/docs/models/gpt-6.2-sol). Optional SDK version: `openai==2.54.0`.

## Read-only MCP server

The Python package `relate-db` does **not** install the `relate` CLI. Install the signed CLI from the [Relate install guide](https://relatedb.ai/docs/get-started/install/), then run:

```powershell
python scripts/build_graph.py
relate serve --mcp stdio --database ./data/ai_act.rl --read-only
```

For Claude Code, register the stdio server from the project directory:

```powershell
claude mcp add actpath -- relate serve --mcp stdio --database ./data/ai_act.rl --read-only
```

The MCP server exposes only `get_schema` and `read_cypher`. `python scripts/check_mcp.py` checks the local CLI and read-only server setup.

For ready-to-paste Claude Code and Codex configs, example agent questions, and a transcript of actual read-only Cypher calls and graph results, see [`docs/AGENT_DEMO.md`](docs/AGENT_DEMO.md).

## Connect with Neo4j tools

The `relate` CLI (1.5.0, not the `relate-db` pip package) can serve `data/ai_act.rl` over Bolt and the Neo4j HTTP Query API v2, so cypher-shell, Neo4j Browser and the official Neo4j drivers can query the legal graph read-only. Everything below was run with the v1.5.0 release binary `relate-linux-amd64` (SHA-256 checked against the release's `SHA256SUMS`), cypher-shell 5.26.35 from the `neo4j:5` Docker image and the `neo4j` Python driver 6.4.1.

```bash
DO_NOT_TRACK=1 relate serve --database data/ai_act.rl --read-only \
  --bolt 8187 --http 8174 --auth relate:actpath --bolt-identity Neo4j/5.26.0
```

```text
serve: opened the store read-only — no writer lease and never creates the store; every write fails
auth: basic (from --auth)
HTTP enabled on 127.0.0.1:8174.
Bolt enabled on 127.0.0.1:8187.
```

(It also prints one `hint:` line about agent feedback.)

- `relate serve` has no positional store argument: the store goes in `--database`, and at least one surface (`--bolt`, `--http`, `--mcp`) is required. It binds 127.0.0.1 only and has no TLS.
- `--bolt-identity Neo4j/5.26.0` is needed for cypher-shell, which otherwise refuses with `Server does not identify as a genuine Neo4j instance: 'Relate/1.5.0'`. The Python driver connects either way.
- Pass `--auth`. Without it the server generates a token and writes it to `data/ai_act.rl.auth-token` beside the store (now ignored by `.gitignore`). With `--auth` and `--read-only` it creates no file; the store's SHA-256 was unchanged after every run.
- `DO_NOT_TRACK=1` turns off the CLI's anonymous usage metrics.

**cypher-shell** (here from the Neo4j image: `docker run --rm --network host neo4j:5 cypher-shell ...`):

```text
$ cypher-shell -a bolt://127.0.0.1:8187 -u relate -p actpath "MATCH (n) RETURN count(n) AS nodes;"
nodes
2938

$ cypher-shell -a bolt://127.0.0.1:8187 -u relate -p actpath "MATCH p=(:RiskCategory {id: 'prohibited_practices'})-[:INCLUDES]->(practice:ProhibitedPractice {id: 'prohibited_article5_f'})-[:APPLIES_FROM]->(date:ApplicationDate) RETURN [n IN nodes(p) | n.id] AS path, practice.article AS article, date.effective_date AS applies_from;"
path, article, applies_from
["prohibited_practices", "prohibited_article5_f", "date_article5_general"], "Article 5(1)(f)", "2025-02-02"

$ cypher-shell -a bolt://127.0.0.1:8187 -u relate -p actpath "CREATE (:Probe {id: 'write-test'});"
semantic error: WriteOnReadOnlyAccessDatabase: No write operations are allowed on this database. The database is in read-only mode on this Neo4j instance.
(exit code 1; a follow-up MATCH (n:Probe) RETURN count(n) returns 0)
```

**Neo4j Python driver** (`pip install neo4j`):

```python
import neo4j
from neo4j import GraphDatabase

with GraphDatabase.driver("bolt://127.0.0.1:8187", auth=("relate", "actpath")) as driver:
    print(driver.get_server_info().agent)                                    # Neo4j/5.26.0
    with driver.session() as session:
        print(session.run("MATCH (n) RETURN count(n) AS nodes").single()["nodes"])  # 2938
        try:
            session.run("CREATE (:Probe {id: 'write-test'})").consume()
        except neo4j.exceptions.Neo4jError as error:
            print(type(error).__name__, error.code)  # ClientError Neo.ClientError.Statement.SemanticError
```

**HTTP Query API v2** (curl):

```text
$ curl -s -u relate:actpath -H 'Content-Type: application/json' \
    -d '{"statement":"MATCH (n) RETURN count(n) AS nodes"}' http://127.0.0.1:8174/db/neo4j/query/v2
{"data":{"fields":["nodes"],"values":[[2938]]},"bookmarks":[],"timings":{...},"planCache":"miss"}
```

A `CREATE` over HTTP returns HTTP 400 with code `42N18` and the same read-only message.

**Neo4j Browser.** Open https://browser.neo4j.io (or a local Neo4j Browser), choose the `bolt://` scheme, connect URL `127.0.0.1:8187`, user `relate`, password `actpath`. The browser connects with Bolt over WebSocket on the same port; Relate admits the origins `https://browser.neo4j.io`, `https://console.neo4j.io` and loopback by default (add others with `--ws-allow-origin`). We checked the WebSocket handshake only: the upgrade from origin `https://browser.neo4j.io` answers `101`, from an unknown origin `403`. We have not clicked through Neo4j Browser itself.

**Copy the graph into Neo4j (`relate push`).** Push writes through the Neo4j HTTP Query API v2 with typed values. Tested against a local `neo4j:2026-community` container (Neo4j 2026.11.0): every node and relationship arrived, and the Article 5(1)(f) query above returns the same row. Against `neo4j:5` (5.26.35) push fails with `HTTP 415 Unsupported Media Type`, because 5.26 does not accept the typed request format push sends.

```bash
docker run -d --name actpath-neo4j -p 127.0.0.1:8176:7474 -p 127.0.0.1:8177:7687 \
  -e NEO4J_AUTH=neo4j/actpath-push neo4j:2026-community
printf 'NEO4J_URI=http://127.0.0.1:8176\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=actpath-push\n' > .env.neo4j
chmod 600 .env.neo4j     # push warns about group/world-readable credential files
relate push --to .env.neo4j --database data/ai_act.rl --dry-run     # plan only
DO_NOT_TRACK=1 relate push --to .env.neo4j --database data/ai_act.rl --rel-mode create
```

Push prints a per-label and per-type table, then a `pushed ... rows` summary, and exits 0. Checked in the Neo4j container afterwards:

```text
$ cypher-shell -a bolt://127.0.0.1:8177 -u neo4j -p actpath-push "MATCH (n) RETURN count(n) AS nodes;"
nodes
2938
$ cypher-shell -a bolt://127.0.0.1:8177 -u neo4j -p actpath-push "MATCH ()-[r]->() RETURN count(r) AS relationships;"
relationships
5350
```

`--rel-mode create` is for an empty target database: it copies every relationship but is not idempotent. The default keyed mode is safe to re-run but merges parallel relationships of one type between the same two nodes, which the official-text layer has (for example two `REFERS_TO` edges with different source phrases), so it ends with fewer relationships than the store. Push only reads the store; the `.env.neo4j` file is ignored by git.

## Use ActPath from an AI agent

ActPath also includes a separate Python MCP server (`scripts/actpath_mcp.py`) for higher-level screening and legal graph questions. It exposes read-only tools for system screening, obligations, application-date changes, portfolio blast radius, saved-audit verification, and article usage. The legal database is always queried read-only. Two proposal tools can submit a fact correction or a portfolio entry to a separate `data/proposals.rl` queue; an agent cannot apply them. Reviewers approve or reject them in the **Proposals** tab, and an exact repeat of a rejected proposal is blocked.

Install the pinned dependencies and build the local graph once:

```powershell
python -m pip install -r requirements.txt
python scripts/build_graph.py
```

From the project directory, register the stdio server with Claude Code:

```powershell
claude mcp add --transport stdio actpath -- .\.venv311\Scripts\python.exe .\scripts\actpath_mcp.py
claude mcp list
```

Or register it with Codex CLI:

```powershell
codex mcp add actpath -- .\.venv311\Scripts\python.exe .\scripts\actpath_mcp.py
codex mcp list
```

Replace `.venv311` with the virtual environment used for installation. The detailed agent setup and tool-use guidance is in [`skills/actpath/SKILL.md`](skills/actpath/SKILL.md). Example questions: “Which deployer duties apply to Annex III point 4(a)?” and “What changed in high-risk application dates?” Ask agents to distinguish screening results from legal advice and to label proposals as pending until a reviewer decides them.

**Agent demo transcript:** [`submission/agent_demo.md`](submission/agent_demo.md) shows every call, in order, that a scripted agent sends to this server through a real MCP client session over stdio, for three cases (an employer deploying an AI that ranks job applicants, a CV tool that profiles candidates, a customer chatbot), with parameters and trimmed results; full results are in [`submission/agent_demo.json`](submission/agent_demo.json). It is a demo of tool use, not an A/B test or an evaluation, and no LLM is involved: the call sequence is scripted in `scripts/agent_demo.py`. Regenerate it with `python -m scripts.agent_demo`; `python -m scripts.agent_demo --check` (and `pytest -m slow tests/test_agent_demo.py`) confirms the committed transcript matches a fresh run. `screen_system` takes optional facts (`profiles_natural_persons`, `direct_human_interaction`, `generates_synthetic_content`, `deployer_is_employer`, all false by default).

## Use the ActPath graph from an AI agent (MCP)

The following questions were sent through the Relate CLI's MCP `read_cypher` tool against `data/ai_act.rl`; answers below are the rows returned by the database, not hand-written sample output.

1. **Which deployer duties are connected to Annex III point 4(a)?** The actual `read_cypher` rows were `Deployer - Article 26(7)`, `Deployer - Article 26(1)`, `Deployer - Article 26(5)`, `Deployer - Article 26(6)`, `Deployer - Article 26(4)`, `Deployer - Article 26(2)`, and `Deployer - Article 26(11)`. Article 26(7) is conditional on the deployer being the employer using the system at work; confirm that context in the screening.
2. **What is the current Annex III high-risk application date?** The returned row was `original_date: 2026-08-02`, `current_date: 2027-12-02`, `source: Application of Annex III high-risk obligations`.
3. **What information does a downstream provider get for a third-party GPAI model?** The returned row was `Information from the GPAI model provider`, `Article 53`, `applies_from: 2025-08-02` (the graph citation is Article 53(1)(b)).

Example read-only MCP session for an individual saved audit file (replace the path with the filename shown in **Saved audits**):

```powershell
relate serve --mcp stdio --database .\data\audits\<audit-name>.rl --read-only
```

Point a compatible MCP client at that command to inspect the saved snapshot with `get_schema` and `read_cypher`. The canonical graph and each saved audit are separate databases; open the audit file itself when you want the agent to inspect its saved facts and conclusions.

To reproduce the transcript, run `python scripts/check_mcp.py --query "MATCH (risk:RiskCategory {id: 'high_risk_annex_iii'})-[:APPLIES_FROM]->(current:ApplicationDate) OPTIONAL MATCH (old:ApplicationDate)-[:SUPERSEDED_BY]->(current) RETURN old.date AS original_date, current.date AS current_date, current.title AS source"` from the project root. Other example query text is in `submission/DEVPOST_DRAFT.md` and the graph audit module.

## Upstream contributions

- **Shutdown panic in the Python binding:** [relatedb/relate#1803](https://github.com/relatedb/relate/issues/1803). relate-db panics during interpreter shutdown when a connection opened on a worker thread is finalised on the main thread. Reproduced on relate-db 1.5.0 and 1.6.0. Our workaround: every connection is closed on the thread that opened it. The what-if transaction worker drops its store on its own thread from an `atexit` hook, and cached read connections are closed explicitly.
- **Opening `.rl` files in the browser:** support for opening an `.rl` store in WASM has landed upstream (#1382) and will ship in the next `relate-wasm` release. Until then the browser loads the decision layer as a Cypher script (see `submission/parity_wasm.md`).

## Limitations

- **Not legal advice:** ActPath is a curated legal-information screening prototype, not legal advice or a formal conformity assessment. Always verify applicability and deadlines against the official EU Official Journal text.
- **Annex I is a screen, not a product catalogue:** The Annex I path checks user-confirmed Article 6(1)–(1c) eligibility criteria rather than enumerating individual sector-specific products under Annex I Sections A and B.
- **Keyword-based local extraction:** Local fact extraction uses deterministic keyword rules (including the 92 everyday-use topics, which only name the subject and never decide risk), and vector retrieval uses a 512-dimensional lexical baseline—not semantic legal reasoning or automatic classification.
- **Independent parity oracle:** A pure-Python reference ruleset under `actpath/eval/` exists only to compare results during evaluation; it does not run in production screening. Deterministic extraction proposes facts in Python, and runtime screening resolves their legal intake codes with parameterized Cypher. Presentation helpers and migration rehearsals remain Python utilities.
- **Selected, non-exhaustive obligations:** The graph models key high-risk, Article 5, Article 50, GPAI, and baseline duties (including Article 49(3) public-authority registration), not an exhaustive transcription of every article, exemption, or national rule.
- **User-supplied facts and optional LLM:** The form cannot independently verify intended purpose, deployment context, or whether an Article 6(3) exception applies. Optional OpenAI suggestions require explicit opt-in and remain user-confirmed inputs.
- **Evaluation scope:** The 15 golden scenarios and 44 natural-language cases verify prototype regression behavior, not legal completeness.
- **Dual-schedule dates:** When one duty is reached through both Annex I and Annex III, the current result presents one effective date; it does not yet expose both applicable schedules side by side.
- **Browser (WASM) scope:** the in-browser panel (Explore → "Relate in your browser", prepared bounded queries in a Web Worker) runs Relate compiled to WebAssembly (`@relate/relate-wasm` 1.5.0) over the **decision layer** (168 nodes, 498 relationships), loaded from a hash-checked `decision.cypher`; 863/863 (95% CI 99.6–100%) read-only queries match native `relate-db` ([`submission/parity_wasm.md`](submission/parity_wasm.md)). The WASM build opens only in-memory or OPFS stores, so it cannot yet open the full `data/ai_act.rl` file: the official-text layer, embeddings and the screening engine stay on the API.

## Legal source and dates

The curated source is the [EUR-Lex consolidated Regulation (EU) 2024/1689 text dated 27 July 2026](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng) and [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng). Selected Annex III rules apply from 2 December 2027, selected Annex I product rules from 2 August 2028, and Article 50 transparency provisions from 2 August 2026. Article 53 model-provider duties apply from 2 August 2025; Article 111(3) gives providers of pre-existing GPAI models until 2 August 2027 to take the necessary compliance steps. Check the current Official Journal text for the actual case.

## Screenshots

Screenshots of the web app are stored in [`submission/screenshots/`](submission/screenshots/) (`web-*.png`), generated with Playwright against the local Next.js app; see [`submission/GALLERY.md`](submission/GALLERY.md).

![Home: one box to describe your AI](submission/screenshots/web-01-landing.png)

![Verdict with its path through the Act](submission/screenshots/web-02-verdict.png)

![Duties on a time rail](submission/screenshots/web-03-time-travel.png)

![What-if: change one fact, see the path change](submission/screenshots/web-05-what-if.png)

![Explore the Act](submission/screenshots/web-07-explore-act.png)

## AI tools used

- **OpenAI Codex**: code, until 10 December 2026.
- **Claude** (Anthropic): planning and documentation throughout the project; code from 11 December 2026.
- **Qwen**: wrote the unseen held-out test descriptions (`tests/heldout_nl_cases.json`).
- **Perplexity**: searching for legal sources.
- **ChatGPT 6 Astra and Claude Haiku / Sonnet / Opus 5.5**: answers for the AI-alone comparison ([`submission/llm_baseline.md`](submission/llm_baseline.md)), collected by hand with tools off.
- **Video**: made with Remotion, with help from Claude.

No LLM decides any verdict: every verdict, duty and date comes from Cypher over the Relate graph. The optional OpenAI extraction only suggests form facts after explicit opt-in.

## Reproducible tests

From a clean Python 3.11 environment, follow the setup above, then install the API test dependencies, build the graph and run all tests:

```powershell
python -m pip install -r requirements.txt -r requirements-api.txt
python scripts/build_graph.py
python -m pytest -q && python -m pytest -q -m slow
```

The default audit rebuilds `data/ai_act.rl` automatically when it is missing or does not match `data/ai_act.json`. `PLAN.md` records the clean-install test result and the exact Python version used.

## Project layout

```text
actpath/       Screening, graph audit, retrieval, and audit storage
data/          Legal source JSON and the committed canonical Relate graph (ai_act.rl)
scripts/       Graph expansion/build and optional MCP smoke check
tests/         Unit, AppTest, and 15 golden evaluation cases
submission/    Devpost and demo drafts, plus screenshots
app.py         Streamlit user interface
PLAN.md        Phases, decisions, and local progress log
```

Apart from the canonical `data/ai_act.rl`, generated `.rl` files (audits, portfolio, proposals, sessions), virtual environments, API keys, and local secrets are excluded from Git. Audit saving is optional and creates a separate file per audit.

## License

MIT. See [LICENSE](LICENSE).
