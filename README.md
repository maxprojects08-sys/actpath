# ActPath

**Trace an AI use case to EU AI Act risk categories, duties, dates, and official sources.**

ActPath is a local hackathon prototype built with Python, Streamlit, and Relate. It turns a short description and a few structured facts into a transparent screening result. It follows graph paths to selected obligations, combines local vector and full-text retrieval to find related legal text, and keeps each saved audit in its own local database file.

> ActPath provides legal information for initial screening, not legal advice or a conformity assessment. It covers selected parts of the AI Act, not every rule or exception. Always check the cited official text and consult a qualified reviewer before acting.

## What it demonstrates

- A source-grounded graph based on the EU AI Act consolidated through 27 July 2026 and the Digital Omnibus on AI.
- Initial screening for selected Article 5 concerns, Annex I and Annex III high-risk uses, Article 50 transparency triggers, and general-purpose AI model duties.
- Graph-connected paths from a risk category to selected provider, deployer, and transparency duties.
- Relate vector search over stable, local feature-hash vectors and Relate full-text search, fused with reciprocal rank.
- Three demo scenarios and a what-if comparison that shows which risk categories and duties change.
- Local keyword suggestions with no key required. Optional OpenAI extraction is off unless the user opts in and configures an API key.
- Optional saving of an audit into a separate `.rl` file on the same computer.

## Run locally

Python 3.11 or newer is recommended. The graph database and app run in the same Python process; no hosted database is required.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/build_graph.py
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`. The app builds the legal graph automatically the first time, so `python scripts/build_graph.py` is optional. On a machine with Python 3.11, use `py -3.11` instead.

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

## Run tests

```powershell
python -m pytest -q
```

The tests cover graph generation, citations, graph-path obligations, vector and full-text retrieval, intake suggestions, consent gating, what-if changes, isolated audit stores, and a Streamlit demo flow.

## Project layout

```text
actpath/       Screening, retrieval, optional extraction, and local audit storage
data/          Reviewed legal source JSON; generated .rl graph is ignored by Git
scripts/       Deterministic Relate graph builder
tests/         Unit and Streamlit app tests
app.py         Streamlit user interface
PLAN.md        Phases, decisions, and local progress log
```

Generated legal and audit `.rl` files, virtual environments, API keys, and local secrets are excluded from Git. Audit saving is optional and creates a distinct file per audit in `data/audits/`.

## Legal source and date basis

The source data is pinned to EUR-Lex's consolidated Regulation (EU) 2024/1689 text dated 27 July 2026. Regulation (EU) 2026/1744 amended the AI Act and entered into force on that date. Under the amended timeline represented here, selected Annex III high-risk rules apply from 2 December 2027, selected Annex I product rules from 2 August 2028, and Article 50 transparency rules from 2 August 2026. Two added Article 5 prohibitions on specified non-consensual intimate material and child sexual abuse material apply from 2 December 2026. The same date is the Article 111(4) compliance deadline for pre-existing synthetic-content systems covered by that transition. Providers of pre-existing GPAI models covered by Article 111(3) have until 2 August 2027. This is a demo's curated subset; users should check the current Official Journal text for their exact case.

## Known limitations

- The graph is a curated subset and does not enumerate every Annex III item, definition, exception, transitional rule, or obligation.
- The form is a checklist. It does not independently infer a system's intended purpose or validate user answers.
- Hash-vector retrieval is local and reproducible, but it is a lexical baseline, not a semantic embedding model. Search ranking helps locate sources; it does not determine legal relevance.
- Article 6(3) exceptions, sector-specific product legislation, and fact-dependent Article 5 exceptions require human review.
- The optional LLM can miss facts or return bad suggestions; it never replaces the rule-based, user-confirmed form or official sources.

## License

MIT. See [LICENSE](LICENSE).
