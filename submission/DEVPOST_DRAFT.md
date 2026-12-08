# ActPath — Devpost draft

**Status:** Draft for review and submission. No project or repository has been published.

## Project name

ActPath

## Tagline

Follow the graph from an AI use case to the EU AI Act rules that may apply.

## Inspiration

The EU AI Act is a large, cross-referenced regulation. A small team building an AI product can struggle to connect an intended use with risk categories, provider or deployer duties, and the dates when those duties apply. We wanted to make those connections visible and inspectable instead of returning a bare risk label.

## What it does

ActPath is a local-first screening demo. A user describes an AI system, confirms structured facts, and receives a first-pass view of potentially relevant AI Act categories. Relate graph paths connect selected risk categories to obligations. Vector and full-text search help surface related legal text, with an official citation beside each finding. A what-if view shows how the selected duties change when the facts change.

The demo includes recruitment screening, a customer support chatbot, and a biometric policing scenario. Results are screening prompts, not legal advice or compliance decisions.

## How we built it

- **Relate** stores the curated legal graph in an embedded `.rl` database and answers Cypher queries for category-to-duty paths.
- **Python** contains the deterministic graph builder, rule-based screen, local feature-hash vectors, and isolated audit storage.
- **Streamlit** provides the no-key form, cited results, demo cases, and what-if comparison.
- **Optional OpenAI Responses API extraction** can suggest structured intake fields after explicit in-app consent. The product works without an API key.

## What makes the graph useful

The output is connected: a selected risk category leads through a typed relationship to specific duties, and each displayed duty carries an article citation and source URL. The graph can be queried independently of the interface. The search baseline also runs locally and deterministically, without an embedding service.

## Challenges we ran into

- Mapping a long regulation to a compact demo without implying that the subset is a full compliance assessment.
- Keeping high-risk categories, transparency duties, model duties, legal dates, and source citations connected and reviewable.
- Making the optional language-model path genuinely optional and asking before the app sends user text outside the computer.
- Designing the demo around official law that had recently changed, including the 2026 AI Omnibus.

## What we learned

An answer is easier to review when a user can follow the path from an input fact to a category, an obligation, and the source text. A graph also helps show that legal duties depend on role and context, not on a single risk label.

## What's next

- Expand the curated graph to cover all Annex III areas, Article 6(3) exceptions, and more obligations.
- Add expert-reviewed legal test cases and jurisdiction-specific guidance.
- Publish a public repository and add the `relate` topic before final submission.
- Collect human feedback on the wording and usefulness of the screening results.

## Built with

Python · Streamlit · Relate · Cypher · EU AI Act · optional OpenAI API

## Links to add before submission

- Public source repository: **not yet created**
- Demo video: **not yet recorded**
- Hosted demo: **not deployed**
