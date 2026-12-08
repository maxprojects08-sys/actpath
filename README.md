# ActPath

**Trace an AI use case to EU AI Act risk categories, duties, dates, and official sources.**

ActPath is a local hackathon prototype built with Python, Streamlit, and Relate. It turns a short description and a few structured facts into a transparent screening result. It follows graph paths to selected obligations, combines local vector and full-text retrieval to find related legal text, and keeps each saved audit in its own local database file.

> ActPath provides legal information for initial screening, not legal advice or a conformity assessment. It covers selected parts of the AI Act, not every rule or exception. Always check the cited official text and consult a qualified reviewer before acting.

## What it demonstrates

- A source-grounded graph with 106 typed legal nodes: all eight Annex III areas and 25 points, ten Article 5(1) practices, Article 6(3) conditions, GPAI Articles 51–55, roles, and application dates.
- Initial screening for selected Article 5 concerns, Annex I and Annex III high-risk uses, Article 50 transparency triggers, and general-purpose AI model duties.
- Cypher-derived, inspectable paths from supplied facts to legal points, risk categories, role-bound obligations, articles, and application dates. Article 6(3) what-if paths show the exception and profiling override.
- Relate vector search over stable, local feature-hash vectors and Relate full-text search, fused with reciprocal rank.
- Three demo scenarios and a what-if comparison that shows which risk categories and duties change.
- Local keyword suggestions with no key required. Optional OpenAI extraction is off unless the user opts in and configures an API key.
- Optional saving of an audit into a separate `.rl` file on the same computer.

## How ActPath uses Relate

ActPath builds the embedded legal database once from [`data/ai_act.json`](data/ai_act.json) as `data/ai_act.rl`. Each audit opens that persistent database in read-only mode and passes user facts as Cypher parameters (such as `UNWIND $point_ids`); it never reconstructs or writes the legal graph during an audit. Classification and obligations are returned as Relate's native Cypher paths, with node and relationship values serialized directly from those paths. Separate graph paths expose article and application-date links, including provider duties ensured through Article 16. Original Article 113 dates are retained and connected to their Digital Omnibus replacements by `SUPERSEDED_BY`, so the UI can show the change and its legal path. The **Explore the graph** tab shows node/relationship counts and offers an editable, bounded Cypher console; it blocks write clauses and procedures and connects to Relate in read-only mode. Each saved audit is its own `.rl` file containing the original facts, conclusions, evidence paths and legal node IDs. The **Saved audits** tab reopens it read-only, reruns the original facts against the current graph, and reports changed conclusions, duties and citations.

The legal database also has a deterministic 512-dimensional signed lexical vector index and a full-text index over legal node titles, summaries and point-specific synonyms/examples. Hybrid search suggests the three closest Annex III points for the user to confirm; it does not decide classification. Irrelevant related-text results are filtered by a relevance threshold. When the user elects to save an audit, ActPath stores that audit in a separate `.rl` file under `data/audits/`.

The optional Relate CLI exposes the legal database to an MCP client in read-only mode. The Python package `relate-db` does **not** install the `relate` executable. On Windows, install the signed CLI in PowerShell:

```powershell
irm https://relatedb.ai/install.ps1 | iex
```

Open a new PowerShell window, build the graph once if needed, then serve it over MCP stdio:

```powershell
python scripts/build_graph.py
relate serve --mcp stdio --database ./data/ai_act.rl --read-only
```

For Claude Code, from the project directory, register the same read-only server:

```powershell
claude mcp add actpath -- relate serve --mcp stdio --database ./data/ai_act.rl --read-only
```

The read-only server exposes only `get_schema` and `read_cypher`; it does not expose a write tool. To check a local installation and database, run `python scripts/check_mcp.py`. The checker also works when the installer has not yet refreshed the current shell's PATH.

## Run locally

Use Python 3.11.9 for the tested, pinned environment. The graph database and app run in the same Python process; no hosted database is required.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/build_graph.py
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`. The app builds the legal graph automatically the first time, so `python scripts/build_graph.py` is optional. Dependencies, including Streamlit 1.68.0 and Relate 1.5.0, are pinned exactly in `requirements.txt` from a clean Python 3.11.9 environment.

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/build_graph.py
python -m streamlit run app.py
```

## Try a demo

Choose a scenario at the top of the app and press **Load scenario**:

1. **Recruitment screening** — demonstrates the Annex III employment screen and high-risk obligations.
2. **Customer support chatbot** — demonstrates the direct-interaction and synthetic-content transparency paths, plus a GPAI model prompt.
3. **Biometric policing scenario** — demonstrates the need for urgent human legal review where a potentially prohibited practice is selected.

Each is an illustrative scenario, not a legal conclusion. The selected flags need to be checked against the actual deployment facts and statutory exceptions.

## Optional LLM extraction

The form, local keyword suggestions, graph, and audit work without an LLM. To enable the optional extraction helper:

```powershell
python -m pip install -r requirements-llm.txt
$env:OPENAI_API_KEY = "your-api-key"
$env:ACTPATH_LLM_MODEL = "gpt-6.2-sol"
python -m streamlit run app.py
```

The app shows a separate consent checkbox before sending the description to the OpenAI API for extraction suggestions. Do not enter sensitive personal or confidential information. The model suggests form values only; review them before screening. The saved audit is still local and separate. API usage may incur charges under the account's current plan.

The provider is **OpenAI** and the default model is **`gpt-6.2-sol`**, listed in the current [OpenAI API model documentation](https://developers.openai.com/api/docs/models/gpt-6.2-sol). The optional SDK is pinned to `openai==2.54.0` in `requirements-llm.txt`.

## Run tests

```powershell
python -m pytest -q
```

The tests cover graph generation, citations, graph-path obligations, read-only MCP tools when the optional CLI is installed, vector and full-text retrieval, intake suggestions, consent gating, Article 6(3) what-if changes, isolated audit stores, and the Streamlit app shell. The UI smoke test intentionally avoids Streamlit's changing widget-array attributes.

## Project layout

```text
actpath/       Screening, retrieval, optional extraction, and local audit storage
data/          Reviewed legal source JSON; generated .rl graph is ignored by Git
scripts/       Legal graph expansion/build, and optional read-only MCP smoke check
tests/         Unit and Streamlit app tests
app.py         Streamlit user interface
PLAN.md        Phases, decisions, and local progress log
```

Generated legal and audit `.rl` files, virtual environments, API keys, and local secrets are excluded from Git. Audit saving is optional and creates a distinct file per audit in `data/audits/`.

## Legal source and date basis

The source data is pinned to EUR-Lex's consolidated Regulation (EU) 2024/1689 text dated 27 July 2026. Regulation (EU) 2026/1744 amended the AI Act and entered into force on that date. Under the amended timeline represented here, selected Annex III high-risk rules apply from 2 December 2027, selected Annex I product rules from 2 August 2028, and Article 50 transparency rules from 2 August 2026. Two added Article 5 prohibitions on specified non-consensual intimate material and child sexual abuse material apply from 2 December 2026. The same date is the Article 111(4) compliance deadline for pre-existing synthetic-content systems covered by that transition. Providers of pre-existing GPAI models covered by Article 111(3) have until 2 August 2027. This is a demo's curated subset; users should check the current Official Journal text for their exact case.

## Known limitations

- The graph enumerates Annex III's areas and points and each Article 5(1) lettered practice, but only curates selected definitions, exceptions, transitional rules, and obligations.
- The form is a checklist. It does not independently infer a system's intended purpose or validate user answers.
- Hash-vector retrieval is local and reproducible, but it is a lexical baseline, not a semantic embedding model. Search ranking helps locate sources; it does not determine legal relevance.
- Article 6(3) exceptions, sector-specific product legislation, and fact-dependent Article 5 exceptions require human review.
- The optional LLM can miss facts or return bad suggestions; it never replaces the graph-query results, user-confirmed form, or official sources.

## Screenshots

Generated with Playwright 1.65.2 against the local Streamlit app; Playwright is not part of the pinned application dependencies:

- `01-recruitment-evidence-path.png` — recruitment result with its Annex III points and deployer obligation path.
- `02-article-6-3-what-if.png` — before/after exception paths, including the profiling override.
- `03-explore-graph.png` — prepared Cypher question and graph result.

![Recruitment evidence path](submission/screenshots/01-recruitment-evidence-path.png)

![Article 6(3) what-if](submission/screenshots/02-article-6-3-what-if.png)

![Explore the graph](submission/screenshots/03-explore-graph.png)

## AI tools used

- OpenAI Codex — project development.
- Claude Code — final review planned before submission (not yet run in this workspace).

## License

MIT. See [LICENSE](LICENSE).
