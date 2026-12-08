# ActPath — Devpost draft

**Status:** Draft for review and submission. No project or repository has been published.

## Project name

ActPath

## Tagline

Follow the graph from an AI use case to the EU AI Act rules that may apply.

## Inspiration

The EU AI Act is a large, cross-referenced regulation. A small team building an AI product can struggle to connect an intended use with risk categories, provider or deployer duties, and the dates when those duties apply. We wanted to make those connections visible and inspectable instead of returning a bare risk label.

## What it does

ActPath is a local-first screening demo. A user describes an AI system, confirms structured facts, and receives a first-pass view of potentially relevant AI Act categories. The curated graph has 150 typed legal nodes covering all eight Annex III areas and their 25 points, the lettered Article 5(1) practices, Article 6(3) conditions, model/provider roles, articles, and application dates. Relate Cypher queries return the classification and obligation evidence paths; user facts are passed as parameters, and Python does not run a separate risk-classification rule set. The result combines native path components into one record per conclusion and displays a unique-node evidence graph plus the query. A what-if view demonstrates the Article 6(3) exception and profiling override.

The demos cover recruitment, credit scoring, school exam emotion monitoring, public-interest deepfakes, electoral microtargeting, a chatbot using third-party GPAI, spam filtering, and biometric policing. Article 53 duties are assigned to a GPAI model provider; a downstream system provider receives the model-information note under Article 53(1)(b). Results are screening prompts, not legal advice or compliance decisions.

## How we built it

- **Relate** stores the curated legal graph in one embedded `.rl` database and answers Cypher path queries for risk classification, obligations, articles, and dates.
- **Python** builds the legal graph, prepares local feature-hash vectors, and writes separately opted-in audit files.
- **Streamlit** displays colored verdicts, role-grouped obligations, complete evidence graphs, dates, and a downloadable Markdown checklist. It also runs an Article 6(3) before/after comparison and a bounded read-only Cypher console.
- **Optional OpenAI Responses API extraction** uses OpenAI `gpt-6.2-sol` only after explicit in-app consent. The product works without an API key.

## What makes the graph useful

The output is connected: confirmed point codes are Cypher parameters that lead through statutory points and risk categories to role-bound duties, articles and dates. Relate returns native Cypher paths; the audit records the query and graph evidence so each conclusion can be reviewed. Local vector and full-text retrieval discover additional text but do not decide risk.

## Evaluation

The regression suite includes 15 curated golden cases. The current result is **15/15 (100%)**, including assertions for verdict categories, selected legal articles, the Article 53(1)(b) downstream information note, and the absence of an Article 26(7) notice in credit scoring. This is a prototype regression set, not an independent legal benchmark.

## Challenges we ran into

- Mapping a long regulation to a compact demo without implying that the subset is a full compliance assessment.
- Keeping high-risk categories, transparency duties, model duties, legal dates, and source citations connected and reviewable.
- Making the optional language-model path genuinely optional and asking before the app sends user text outside the computer.
- Designing the demo around official law that had recently changed, including the 2026 AI Omnibus.

## What we learned

An answer is easier to review when a user can follow the path from a selected point to a risk category, role-bound duty, article, and date. A graph also helps show that legal duties depend on role and context, not on a single risk label. Correctly separating model-provider duties from downstream system-provider information is essential to a credible GPAI screen.

## What's next

- Expand obligation coverage and ask legal experts to review the curated legal nodes, citations, and transition dates.
- Record the 1:55 walkthrough and gather feedback from hackathon judges and users.
- Publish a public repository and add the `relate` topic before final submission.
- Collect human feedback on the wording and usefulness of the screening results.

## Built with

Python · Streamlit · Relate · Cypher · EU AI Act · optional OpenAI API

## Links to add before submission

- Public source repository: **not yet connected**
- Demo video: **not yet recorded**
- Hosted demo: **not deployed**
