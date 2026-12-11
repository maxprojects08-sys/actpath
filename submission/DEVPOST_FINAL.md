# ActPath — Devpost final text

Live app (no login, no install): https://actpath-eu.vercel.app — judge view: https://actpath-eu.vercel.app/?mode=judge
Source: https://github.com/maxprojects08-sys/actpath

## Inspiration

Maria runs HR at a 12-person startup in Barcelona. Her team uses an AI tool that ranks job applicants, and she has one question: is our AI legal in the EU? The answer is spread across 113 articles, 13 annexes, 180 recitals and a 2026 amendment that moved key dates. ActPath gives her an answer she can check: on our evaluation set it gets 30/30 verdicts right, backs 808/808 claims with a graph path, and reproduces 9/10 European Commission guidance examples (`submission/eval_results.md`, `submission/commission_examples.md`).

It answers the "Legal Citation Graphs" idea in Michael Hunger's relate-ideas list: whether a duty applies to you on a given date is not stored anywhere, it is computed per query, as a path through the law.

Under Article 2(1)(c) the Act also reaches companies outside the EU whose AI output is used in the EU, so US companies need it too.

## What it does

You describe your AI system in plain words. ActPath suggests which use listed in the Act matches, asks only the facts that change the answer, and returns:

- a verdict (prohibited, high-risk, transparency, minimal) with a one-sentence reason and a "Verified path" button that re-runs the Cypher and draws the path;
- every duty for your role, grouped by the date it starts, each linked to EUR-Lex and to the exact paragraph of the official text that creates it;
- **time travel**: pick any date and watch duties switch on, because the graph keeps both the original and the amended application dates;
- **what-if**: a CV formatting tool is not high-risk under Article 6(3); switch on "It profiles people" and it becomes high-risk, with the added and removed duties shown in a diff graph;
- "When the law changes": which duties moved when the Digital Omnibus replaced the Annex III date;
- "Explore the whole Act": full-text search over the official wording and navigation through CONTAINS and REFERS_TO;
- an evidence graph that opens on the verdict's own proof path, with views for all duties and the full graph;
- an "Under the hood" mode for judges with every Cypher query, its rows and timing, the store's SHA-256, layer counts, indexes, measured results and the MCP setup.

## How we built it

**Relate first.** The whole store is one embedded file, `data/ai_act.rl` (1,838 nodes, 4,199 relationships), opened read-only through `relate-db`. It has two layers: a hand-checked decision layer (Annex III points, risk classes, duties, roles, articles, dates, exceptions) where every legal node carries its exact citation, and the official text layer (articles, paragraphs, points, recitals, definitions, penalties) imported from EUR-Lex snapshots. GROUNDED_IN, CONTAINS, USES_TERM and PENALISED_BY bridge them.

Every conclusion comes from parameterised Cypher returning native paths. Verification re-runs the cited query and compares the path. Saved questions in Explore use quantified path patterns, ANY SHORTEST, COUNT { } and EXISTS { }. A deterministic feature-hash vector index plus a full-text index suggest Annex III points; they never decide the risk class. Bitemporal date nodes (our own modelling pattern) give the time-travel view. Relate's read-only MCP server lets an agent ask the same file.

A FastAPI layer serves the engine on Vercel; the Next.js app calls it through one domain.

## Measured results

| Measure | Result | Source |
|---|---|---|
| Verdicts correct (authored set) | 30/30 (95% CI 88.6–100%) | `submission/eval_results.md` |
| Claims backed by a graph path | 808/808 (95% CI 99.5–100%) | `submission/eval_results.md` |
| Legal traps fallen into | 0/17 (95% CI 0–18.4%) | `submission/eval_results.md` |
| Parity with an independent Python engine | 45/45 (95% CI 92.1–100%) | `submission/eval_results.md` |
| Exhaustive engine parity, every valid input combination | 17776/17776 | `submission/exhaustive_parity.md` |
| Commission guidance examples | 9/10 (95% CI 59.6–98.2%) | `submission/commission_examples.md` |
| Keyword baseline, verdicts | 17/30 (95% CI 39.2–72.6%) | `submission/eval_results.md` |
| Held-out descriptions written by another model, exact Annex III point set | 22/29 (95% CI 57.9–87.8%) | `submission/heldout_eval.md` |

95% CI: Wilson score interval, the range of true rates consistent with the observed k/n. The case sets are small and were chosen by us (most were written by us), so an interval describes uncertainty on cases like these only, not accuracy on real-world systems.

Reproduce: `python -m scripts.run_eval`, `python -m scripts.run_commission_examples`, `python -m scripts.exhaustive_parity`, `python scripts/verify_store.py`.

## Challenges

- The Digital Omnibus moved Annex III duties to 2 December 2027 and Annex I to 2 August 2028 while other dates stayed. We keep both versions as linked date nodes instead of overwriting.
- Keeping retrieval honest: search suggests, rules decide, and unclear facts become a question instead of a guess.
- Importing the full official text without breaking the hand-checked decision layer.

## What we learned

A frontier LLM alone gets most verdicts right. What it cannot give you is the same answer tomorrow, offline, for a specific date, with a path you can re-run. Modelling the law as a graph made the dependency on role, date and one or two facts visible.

## What's next

- Expert review of every decision-layer node.
- Load the `.rl` file in the browser when Relate WASM can open bundles.
- Track delegated acts and new Commission guidance as new graph versions.

## Tools and AI use

Relate (single file, read-only, Cypher paths, vector and full-text indexes, MCP), Python, FastAPI, Next.js, React Flow, Vercel. AI tools used while building: Codex, Claude, Qwen (held-out test descriptions), Perplexity (source finding). No LLM decides any verdict; the app needs no API key.

## Limitations

Legal information, not legal advice. The decision layer covers the provisions modelled and hand-checked, not every situation. The offline intake is keyword and vector based; on the held-out set it asks for one more fact in most cases instead of guessing (5/30 exact verdicts without answering those questions).

---

## Devpost form answers

- **Elevator pitch (≤200 chars):** Is your AI legal in the EU? ActPath answers with a path you can check: verdict, duties, dates and the exact paragraph, from one embedded Relate graph. No login, no API key.
- **Built with:** relate, cypher, python, fastapi, nextjs, react, typescript, tailwindcss, react-flow, vercel, mcp
- **Relate mode:** Single file
- **Store path:** `data/ai_act.rl`
- **Why this mode:** The law changes rarely and must be reproducible, so the whole legal graph ships as one read-only file in the repository: anyone can open the same store offline, verify its SHA-256 and re-run every path.
