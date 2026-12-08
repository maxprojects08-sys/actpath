# ActPath — Devpost draft

**Status:** Draft for review and submission. No project or repository has been published.

## Project name

ActPath

## Tagline

Follow the graph from an AI use case to the EU AI Act rules that may apply.

## Inspiration

The EU AI Act is a large, cross-referenced regulation. A small team building an AI product can struggle to connect an intended use with risk categories, provider or deployer duties, and the dates when those duties apply. We wanted to make those connections visible and inspectable instead of returning a bare risk label.

## What it does

ActPath is a local-first screening demo. A user describes an AI system, confirms structured facts, and receives a first-pass view of potentially relevant AI Act categories. The 106-node legal graph contains all eight Annex III areas and their 25 points, each Article 5(1) lettered practice, Article 6(3) conditions, GPAI Articles 51–55, roles, articles and application dates. Relate Cypher queries return the classification and obligation paths; Python maps the selected form facts into graph start nodes but does not classify risk with a parallel set of rules. The result includes the path nodes, relationships and query, and Streamlit draws the evidence graph. A what-if view demonstrates the Article 6(3) exception and its profiling override.

The demo includes recruitment screening, a customer support chatbot, and a biometric policing scenario. Results are screening prompts, not legal advice or compliance decisions.

## How we built it

- **Relate** stores the curated legal graph in one embedded `.rl` database and answers Cypher path queries for risk classification, obligations, articles, and dates.
- **Python** builds the legal graph, creates ephemeral audit fact nodes, prepares local feature-hash vectors, and writes separately opted-in audit files.
- **Streamlit** displays the facts, cited results and colored path graphs, exposes the Cypher query, and runs an Article 6(3) before/after comparison.
- **Optional OpenAI Responses API extraction** uses OpenAI `gpt-6.2-sol` only after explicit in-app consent. The product works without an API key.

## What makes the graph useful

The output is connected: a selected fact follows a typed path through statutory points and risk categories to role-bound duties, articles and dates. The audit returns the exact Cypher used, so each path can be checked or reproduced independently of the interface. Local vector and full-text retrieval discover additional text but do not decide risk.

## Challenges we ran into

- Mapping a long regulation to a compact demo without implying that the subset is a full compliance assessment.
- Keeping high-risk categories, transparency duties, model duties, legal dates, and source citations connected and reviewable.
- Making the optional language-model path genuinely optional and asking before the app sends user text outside the computer.
- Designing the demo around official law that had recently changed, including the 2026 AI Omnibus.

## What we learned

An answer is easier to review when a user can follow the path from an input fact to a category, an obligation, and the source text. A graph also helps show that legal duties depend on role and context, not on a single risk label.

## What's next

- Add expert-reviewed legal test cases and expand obligation coverage beyond the demo's selected duties.
- Record the sub-two-minute walkthrough and obtain a final expert review of the curated legal nodes and application dates.
- Publish a public repository and add the `relate` topic before final submission.
- Collect human feedback on the wording and usefulness of the screening results.

## Built with

Python · Streamlit · Relate · Cypher · EU AI Act · optional OpenAI API

## Links to add before submission

- Public source repository: **not yet connected**
- Demo video: **not yet recorded**
- Hosted demo: **not deployed**
