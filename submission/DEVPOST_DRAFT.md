# ActPath — Devpost draft

**Status:** Ready for owner review. Demo video: recorded Friday; no public repository or hosted demo has been connected.

![ActPath evidence graph](screenshots/01-recruitment-evidence-path.png)

## Project name

ActPath

## Tagline

Follow the graph from an AI use case to the EU AI Act rules that may apply.

## Inspiration

The EU AI Act is a large, cross-referenced regulation. A small team building an AI product can struggle to connect an intended use with risk categories, provider or deployer duties, and the dates when those duties apply. We wanted to make those connections visible and inspectable instead of returning a bare risk label.

## What it does

ActPath lets a user describe an AI system in ordinary language, review detected facts and suggested Annex III points, and run a graph-backed first-pass screen. Its colored verdict is followed by an evidence graph connecting the selected use to legal categories, role-specific duties, articles, and dates. A user can edit extracted facts, compare an Article 6(3) what-if, download a compliance checklist, explore the graph with read-only Cypher, and reopen saved audit databases.

The prepared scenarios include recruitment, credit scoring, school exam emotion monitoring, public-interest deepfakes, electoral microtargeting, a chatbot using third-party GPAI, spam filtering, biometric policing, and a GPAI model provider. Article 53 model-provider duties are assigned to a GPAI model provider; a downstream system provider receives an Article 53(1)(b) information note. Results are screening prompts, not legal advice or conformity decisions.

## How we built it

- **Relate** stores the curated legal graph in one embedded `.rl` database and answers Cypher path queries for risk classification, obligations, articles, and dates.
- **Python** builds the legal graph, prepares deterministic local feature-hash vectors, extracts facts locally, and writes separately opted-in audit files.
- **Streamlit** displays the natural-language intake, colored verdicts, role-grouped obligations, evidence graph, dates, and a downloadable Markdown checklist. It also runs an Article 6(3) before/after comparison and a bounded read-only Cypher console.
- **Optional OpenAI Responses API extraction** uses OpenAI `gpt-6.2-sol` only after a configured key and explicit in-app consent. The product and its offline natural-language evaluation work without an API key.

## Challenges

- Mapping a long regulation to a compact demo without implying that the subset is a full compliance assessment.
- Keeping risk categories, provider/deployer roles, model duties, legal dates, and source citations connected and reviewable.
- Making the optional language-model path genuinely optional and asking before the app sends user text outside the computer.
- Accounting for the 2026 AI Omnibus and separating the original and current application dates in the graph.

## Accomplishments

- Built a 150-node curated graph with all eight Annex III areas and their 25 points, lettered Article 5(1) practices, exception conditions, roles, articles, and application dates.
- Made Relate Cypher paths the source of the audit conclusions and displayed those paths in a combined evidence graph.
- Added a local-first, no-key intake; 15/15 structured golden cases and 9/9 natural-language demo descriptions pass in the recorded Python 3.11 run.

## What we learned

An answer is easier to review when a user can follow the path from an input fact to a selected legal point, risk category, role-bound duty, article, and date. A graph also helps show that legal duties depend on role and context, not on a single risk label. Correctly separating model-provider duties from downstream system-provider information is essential to a credible GPAI screen.

## What's next

- Ask AI Act experts to review the curated legal nodes, citations, and fact-dependent rules.
- Run a final independent Claude Code review before submission.
- Publish the public repository and deploy the Streamlit app after the owner supplies the GitHub identity and repository URL.
- Collect human feedback on the wording and usefulness of the screening results.

## Built with

Python 3.11 · Streamlit · Relate · Cypher · EU AI Act · optional OpenAI API

## Demo assets

- Demo video: recorded Friday
- Source screenshots: [`screenshots/`](screenshots/)

## Links

- Public source repository: pending owner GitHub details
- Demo video: recorded Friday
- Hosted demo: not deployed
