# ActPath

![ActPath evidence graph](submission/screenshots/01-recruitment-evidence-path.png)

**ActPath follows graph paths from an AI use case to EU AI Act risks, role-specific duties, articles, and dates.**

ActPath is a local-first screening demo built with Python, Streamlit, and Relate. It returns an inspectable evidence graph and the Cypher that produced each conclusion. This is a curated legal-information prototype, not legal advice or a conformity assessment.

## Try it in 60 seconds

After the commands below, open the [local ActPath demo](http://localhost:8501) and load **Recruitment screening**. A public hosted demo link will be added after Community Cloud deployment.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## How ActPath uses Relate

The legal graph is embedded in the single canonical file `data/ai_act.rl`, built from [`data/ai_act.json`](data/ai_act.json). Each audit queries that persistent graph through a read-only Relate connection. User-selected point codes, roles, and exception answers are passed as Cypher parameters; the app does not rebuild the legal graph in Python during an audit.

Relate returns native Cypher path values. ActPath presents the connected path components for a conclusion together as one evidence record, including the Annex III point, risk category, obligation, role, article, and application date. The result view draws one graph with unique nodes, then shows the individual paths in collapsed sections. Each path exposes the Cypher query that returned it.

The graph includes typed `AnnexIIIPoint`, `AnnexIIIArea`, `RiskCategory`, `Obligation`, `Role`, `Article`, and `ApplicationDate` nodes. Article 6(3) exceptions connect to assessment and registration duties. GPAI model-provider duties under Article 53 are separated from the Article 53(1)(b) information supplied to downstream providers that integrate a third-party model.

Relate also maintains local vector and full-text indexes. A deterministic 512-dimensional feature-hash vector suggests the three closest Annex III **points** for user confirmation. Retrieval helps find legal text; it does not determine risk. The bounded **Explore the graph** console runs read-only Cypher and displays graph/table results and schema counts. Saved audits use separate `.rl` files in `data/audits/`; each can be reopened and reevaluated against the canonical graph.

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

## Evaluation

The reproducible golden set contains 15 curated scenarios spanning prohibited practices, high-risk Annex III uses, transparency, minimal-risk screening, GPAI provider scope, workplace duties, and the Article 6(3) exception. The current result is **15/15 cases (100%)** in `tests/test_golden_cases.py`; the full Python 3.11.9 suite passes with one optional Relate CLI check skipped when the CLI is unavailable. These cases are regression examples authored for this prototype, not an independent legal benchmark or proof of legal completeness.

## Demos

- **Recruitment screening** — Annex III 4(a), deployer duties, and the workplace notice.
- **Customer support chatbot** — Articles 50(1)/(2) and third-party GPAI information under Article 53(1)(b).
- **School exam emotion monitoring** — prohibited-practice screen under Article 5(1)(f).
- **Credit scoring** — Annex III 5(b), Article 27 assessment, and the absence of an Article 26(7) notice.
- **Deepfake generator for public-interest content** — Article 50(2)/(4) transparency.
- **Electoral microtargeting** — Annex III point 8(b).
- **Spam filter** — minimum-risk baseline and Article 4 literacy.
- **Biometric policing scenario** — potentially prohibited use requiring urgent human legal review.

These are illustrative scenarios. Review each fact and legal citation against the official text and the real deployment context.

## Run locally

Use the tested Python 3.11 environment. The app builds the legal graph on first startup; the standalone build command is optional.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/build_graph.py
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`. Dependencies, including Streamlit 1.68.0 and `relate-db` 1.5.0, are pinned in `requirements.txt`.

## Deploy to Streamlit Community Cloud

The repository is prepared for Community Cloud, but it has not been published or deployed. Community Cloud deploys from GitHub; the app entry point is `app.py` at the repository root, and the pinned `requirements.txt` and `.streamlit/config.toml` are already in place. The pinned `relate-db==1.5.0` release provides Linux manylinux wheels, so no additional `apt` packages are required.

1. Publish this project to a GitHub repository and grant Community Cloud access.
2. In your Community Cloud workspace choose **Create app**, then select the repository, `main` branch, and `app.py` entry point.
3. Open **Advanced settings** and choose **Python 3.11**, the version line used for local testing. Python is selected at deployment; changing it later requires deleting and redeploying the app.
4. Choose **Deploy**. On first startup, ActPath creates `data/ai_act.rl` from the tracked `data/ai_act.json`; the generated graph is not committed.
5. To enable the optional LLM, add `OPENAI_API_KEY` in the app's Community Cloud **Secrets** settings. Never commit the key. The app also works without this secret.

Community Cloud runs on Linux and copies the files in the GitHub repository into the app environment. Its local filesystem is not guaranteed to persist; treat saved `.rl` audits as temporary in a hosted demo and download any checklist you need to keep.

References: [Community Cloud dependencies and Python versions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [select Python during deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/upgrade-python), [local storage persistence limits](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data), and [`relate-db` Linux wheels](https://pypi.org/project/relate-db/1.5.0/).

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

## Limitations

- The graph covers selected legal definitions, obligations, exceptions, and transition rules. It is not a full transcription or compliance assessment of the AI Act.
- The form depends on the user's facts. It cannot verify the intended purpose, deployment context, or whether a stated exception is legally available.
- Vector retrieval is a reproducible lexical baseline, not a semantic embedding model. Search scores are discovery aids.
- The Article 6(3) exception, prohibited-practice exceptions, sector-specific product rules, and other fact-sensitive questions need qualified review.
- Optional LLM suggestions can omit or misread facts. They remain user-confirmed inputs and never replace the graph result or official law.
- The 15 golden cases test selected behavior only; they cannot establish legal completeness.

## Legal source and dates

The curated source is the [EUR-Lex consolidated Regulation (EU) 2024/1689 text dated 27 July 2026](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng) and [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng). Selected Annex III rules apply from 2 December 2027, selected Annex I product rules from 2 August 2028, and Article 50 transparency provisions from 2 August 2026. Article 53 model-provider duties apply from 2 August 2025; Article 111(3) gives providers of pre-existing GPAI models until 2 August 2027 to take the necessary compliance steps. Check the current Official Journal text for the actual case.

## Screenshots

Screenshots are stored in [`submission/screenshots/`](submission/screenshots/) and generated with Playwright against the local Streamlit app.

![Recruitment result and evidence graph](submission/screenshots/01-recruitment-evidence-path.png)

![Article 6(3) what-if](submission/screenshots/02-article-6-3-what-if.png)

![Explore the graph](submission/screenshots/03-explore-graph.png)

## AI tools used

- OpenAI Codex — project development.
- Claude Code — final review planned before submission; it has not yet been run in this workspace.

## Project layout

```text
actpath/       Screening, graph audit, retrieval, and audit storage
data/          Legal source JSON; generated .rl graph is ignored by Git
scripts/       Graph expansion/build and optional MCP smoke check
tests/         Unit, AppTest, and 15 golden evaluation cases
submission/    Devpost and demo drafts, plus screenshots
app.py         Streamlit user interface
PLAN.md        Phases, decisions, and local progress log
```

Generated `.rl` files, virtual environments, API keys, and local secrets are excluded from Git. Audit saving is optional and creates a separate file per audit.

## License

MIT. See [LICENSE](LICENSE).
