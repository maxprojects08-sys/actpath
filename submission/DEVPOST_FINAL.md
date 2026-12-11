# ActPath — Devpost text v2

> Paste each section into the matching Devpost field. Every number below is measured in the repo.

---

**Tagline (≤200 chars):** Is your AI legal in the EU? ActPath answers with a path you can re-run: verdict, duties, dates and the exact paragraph of the AI Act, from one embedded Relate file.

**Try it out:**
- Live app, Expert mode on (no login, no install, no API key): https://actpath-eu.vercel.app/?mode=judge
- What-if demo, one click: https://actpath-eu.vercel.app/?demo=cv-formatting-tool&tab=whatif&mode=judge
- Source: https://github.com/maxprojects08-sys/actpath

---

## Inspiration

From 2 December 2027, an AI tool that ranks job applicants in the EU is high-risk under Annex III 4(a), and the company that deploys it has duties it can be fined for missing. Most of the companies using such tools are small: an HR lead at a 12-person startup, with no in-house lawyer, and one question: *is our AI legal in the EU, and what do we have to do, by when?*

The answer is spread across 113 articles, 13 annexes and 180 recitals, and the 2026 Digital Omnibus moved some of the key dates. Whether a duty applies to you is not written anywhere in the law: it depends on your role, your use and the date, so it has to be *computed*. That is a path question, which is why we built ActPath as a graph. It answers the "Legal Citation Graphs" idea in Michael Hunger's relate-ideas list.

The Act also reaches companies outside the EU whose AI output is used in the EU (Article 2(1)(c)), so this is not only a European problem.

## What it does

You describe your AI system in plain words. ActPath reads it back under **What we understood**, with your own phrases highlighted, suggests which listed use matches, asks only the facts that would change the answer (three questions at most, four if you reject the use it suggests), and returns:

- **a verdict** (prohibited, high-risk, transparency, minimal) with one sentence of reasoning and a **Re-check this path in the graph** button that re-runs the Cypher live and draws the path, node by node;
- **every duty for your role**, grouped by the date it starts, each linked to EUR-Lex and to the exact paragraph of the official text that creates it;
- **time travel**: pick any date and watch duties switch on. The graph keeps both the original and the amended application dates, so you can also ask what the law said on a past date;
- **what-if**: a CV formatting tool is not high-risk under the Article 6(3) exception. Switch on "It profiles people" and it becomes high-risk: 19 duties appear and 2 exemption duties fall away, shown as a diff graph;
- **explore the whole Act**: full-text search over the official wording and navigation through the paragraphs and their cross-references;
- **AI alone vs ActPath**: the same 30 questions answered by frontier models with no tools, scored the same way (see below);
- **Expert mode** (header switch; on a result, Go deeper → Expert mode): every parameterised Cypher query with its rows and milliseconds, the store's SHA-256, layer counts, indexes and the MCP setup;
- **Relate compiled to WebAssembly**: the decision layer also runs in the WebAssembly build of Relate; it is verified by parity (863/863 queries identical to native Relate) and is not shown in the app;
- **a plain answer for everyday AI**: ActPath names 92 everyday uses, from spam filtering to credit scoring. When nothing in your text is something the Act looks at, it says so: "You're talking about email spam filtering. In principle, email spam filtering raises no problem under the AI Act."

**Worked example you can check in 30 seconds:** open the what-if link above. The CV formatting tool starts at *not high-risk*. Toggle profiling: the verdict flips to *high-risk*, and the diff graph shows why: profiling overrides the Article 6(3) exception, so the Annex III risk class and its 19 duties apply.

## How it uses Relate

The legal graph is **one embedded file**, `data/ai_act.rl` (2,938 nodes, 5,350 relationships), opened **read-only** through `relate-db`. Every answer is a parameterised Cypher query that returns native paths; the app never decides a verdict outside the graph.

| Relate capability | Where it is used | How to check |
|---|---|---|
| Single-file embedded store, read-only | Whole app and API open `data/ai_act.rl` read-only; SHA-256 shown in Expert mode | `python scripts/verify_store.py` |
| Cypher paths as evidence | Each conclusion returns its path; "Re-check this path in the graph" re-runs it and compares | 808/808 claims backed, `python -m scripts.run_eval` |
| Quantified path patterns, ANY SHORTEST, COUNT { }, EXISTS { } | Ready-made questions in Explore | Explore |
| Full-text + vector indexes, hybrid retrieval (one native `SEARCH ... COMBINE ... USING WRRF`) | Suggesting the Annex III point from a plain description; search over the official text | `actpath/retrieval.py` |
| Bitemporal date nodes | Time travel (`as_of`) and "what was known on" (`as_known_on`) | High-risk result → Dates and evidence → Pick any date |
| WebAssembly (`@relate/relate-wasm`) | Decision layer (168 nodes, 498 relationships) loaded into Relate WASM under Node.js, SHA-256 checked, Cypher run locally; 863/863 queries identical to native Relate | `submission/parity_wasm.md` (not shown in the app) |
| MCP | Relate's read-only MCP server plus `scripts/actpath_mcp.py`, so an agent queries the same file | README → MCP |

**Two layers, bridged.** A hand-checked *decision layer* (Annex III points, risk classes, duties, roles, articles, dates, exceptions), where every legal node carries its exact citation, and the *official text layer* (articles, paragraphs, points, recitals, definitions, penalties) imported from EUR-Lex. `GROUNDED_IN`, `CONTAINS`, `USES_TERM` and `PENALISED_BY` connect a duty to the words that create it. Coverage, checked by `python -m scripts.coverage_report`, is two separate measures. Full text, identical to the official text: 14/14 annexes, 119/119 articles, 552/552 numbered paragraphs and 180/180 recitals. Annex points as their own nodes: 187/187; the wording of all 187 is inside the full annex text, and each point node matches the official wording.

**Why a single read-only file.** The law changes rarely and an answer about it must be reproducible. Shipping the whole graph as one file in the repository means anyone can open the same store offline, check its hash and re-run every path, and get the same answer tomorrow.

## Measured results

Every number links to a generated file in the repo and is re-checked in CI.

| Measure | Result | Source |
|---|---|---|
| Verdicts correct, 30-case authored set | 30/30 (95% CI 88.6–100%) | `submission/eval_results.md` |
| Legal traps fallen into | 0/17 (95% CI 0–18.4%) | `submission/eval_results.md` |
| Conclusion claims backed by a re-checked graph path | 808/808 (95% CI 99.5–100%) | `submission/eval_results.md` |
| Parity with an independent pure-Python engine that never touches Relate | 45/45 (95% CI 92.1–100%) | `submission/eval_results.md` |
| Same parity over every valid combination of Annex III point, Article 5 practice, role, public body, profiling, Article 6(3) exception and four dates | 17776/17776 profiles | `submission/exhaustive_parity.md` |
| European Commission guidance examples | 9/10 (95% CI 59.6–98.2%) | `submission/commission_examples.md` |
| Blind Commission prohibited-practice examples (41, written down before the first run) | 36/41 on the structured screen (17/17 expected prohibitions caught); 25/41 from the raw text | `submission/commission_extra.md` |
| Held-out descriptions written by another model (Qwen): right verdict before any question | 7/30 (95% CI 11.8–40.9%) (22 ask a question instead of guessing, 1 wrong) | `submission/heldout_eval.md` |
| Same 30, answering the questions only from each case's own text | 22/30 (95% CI 55.6–85.8%) (4 still unresolved, 4 wrong) | `submission/heldout_eval.md` |
| Same Cypher, native Relate vs Relate WASM (run under Node.js) | 863/863 (95% CI 99.6–100%) identical | `submission/parity_wasm.md` |

95% CI: Wilson score interval, the range of true rates consistent with the observed k/n. The case sets are small and were chosen by us (most were written by us), so an interval describes uncertainty on cases like these only, not accuracy on real-world systems.

**AI alone vs ActPath.** We gave the same 30 cases to frontier models with no tools and scored their answers with the same script (`scripts/score_llm_baseline.py`). All three must be right: verdict, required articles, and the key date.

| System | Verdict | Verdict + articles + date | Traps fallen (of 17) | Exact McNemar vs ActPath |
|---|---|---|---|---|
| ActPath | 30/30 | 30/30 | 0 | – |
| Claude Opus 5.5 (run 1) | 30/30 | 22/30 | 4 | p = 0.008 |
| Claude Opus 5.5 (run 2, same prompt) | 30/30 | 14/30 | 7 | p < 0.001 |
| Claude Sonnet 5.5 | 30/30 | 18/30 | 4 | p < 0.001 |
| Claude Haiku 5.5 | 30/30 | 21/30 | 5 | p = 0.004 |
| ChatGPT 6 Astra | 29/30 | 13/30 | 8 | p < 0.001 |

The models mostly get the *verdict* right. Where they differ from ActPath is the exact article and the date, and between runs: two runs of the same model gave the same verdicts and dates but different article lists on 13 of 30 cases. If you only require the article number and not the paragraph, the gap shrinks (Sonnet 25/30, p = 0.06, the only gap not significant at 0.05). With a Bonferroni correction for the 10 tests, 5 of them stay significant, and if ActPath is scored exactly like the models (listed duties only) it gets 29/30 and the gaps narrow. The test set is ours and small, so read this as "the graph makes the answer exact and repeatable", not "LLMs are wrong". Full report: `submission/llm_baseline.md`.

## For judges: where to look

| Criterion | Look here | One action |
|---|---|---|
| Relate and connected context (30) | Expert mode → a result → Go deeper → Expert mode; table above | On any verdict: See the graph path → "Re-check this path in the graph" |
| Functionality and completeness (25) | Live app, 10 demos | Open the what-if link and toggle profiling |
| Usefulness (20) | Duties by date, linked to EUR-Lex | High-risk result → Dates and evidence → Pick any date |
| Documentation and reproducibility (15) | README "Run locally in 30 seconds" | `python -m scripts.run_eval` |
| Creativity (10) | Bitemporal law, what-if diff graph, Relate WASM parity (863/863) | What-if; `submission/parity_wasm.md` |

Run locally: clone, `pip install -r requirements-api.txt`, start the API and the web app as in the README (two commands each). The graph file is already in the repo, so there is no import step and no API key.

## How we built it

Relate first: we modelled the legal reasoning as nodes and relationships before writing any UI, then imported the official text and bridged the two layers. A FastAPI layer serves the engine; the Next.js app calls it. Both run on Vercel. An independent Python engine, which reads the legal JSON and never touches Relate, recomputes every verdict, article set and date so the Cypher can be checked against something we did not write in Cypher.

## Challenges

- **A law that changes its own dates.** The Digital Omnibus moved Annex III duties to 2 December 2027 and Annex I to 2 August 2028 while other dates stayed. Overwriting would lose history, so we keep both versions as linked date nodes.
- **Keeping search honest.** Retrieval only *suggests* the use; rules in the graph decide. When a decisive fact is missing, ActPath asks instead of guessing. That is why the held-out verdict score before questions is low (7/30) and the wrong-answer count stays small.
- **Two layers without breaking either.** Importing the full official text without touching the hand-checked decision layer needed its own bridge relationships and tests.
- **Giving back to Relate.** We hit a panic in the Python binding at interpreter shutdown, when a connection opened on a worker thread is finalised. We reproduced it on relate-db 1.5.0 and 1.6.0 and reported it upstream: [relatedb/relate#1803](https://github.com/relatedb/relate/issues/1803). Until a fix ships, we close each connection on the thread that opened it.

## What we learned

A frontier model alone gets most verdicts right. What a graph adds is the exact paragraph, the right date for a given day, the same answer on every run, and a path anyone can re-run offline.

## What's next

- Expert legal review of every decision-layer node.
- Load the full `.rl` file in the browser. Support for this has landed upstream (#1382) and ships in the next `relate-wasm` release; today the WebAssembly build is only parity-checked, on the decision layer exported as a Cypher script.
- Add delegated acts and new Commission guidance as new graph versions.

## Honest limits

- Legal information, not legal advice.
- The decision layer covers the provisions we modelled and checked, not every situation or national rule.
- The 30-case set and the trap list were written by us. The held-out set (written by another model) and the Commission examples are the independent checks, and we report them as they came out.
- Intake from plain text is keyword and vector based, with no LLM. It prefers asking a question to guessing.

## Relate capabilities, tools and AI use

**Relate:** single-file embedded store (`relate-db` 1.5.0, read-only), Cypher with native paths, quantified path patterns, ANY SHORTEST, full-text and vector indexes with native hybrid search, Relate WASM (parity-checked build, not shown in the app), Relate MCP server.

**Other tools:** Python, FastAPI, Next.js, React, TypeScript, React Flow, Vercel, Remotion (video).

**AI use.** No language model runs inside the product: verdicts come from Cypher and rules, and the app needs no API key. An optional OpenAI extraction helper (OpenAI, `gpt-6.2-sol`, key set as `OPENAI_API_KEY`, off by default) only suggests facts and never classifies. While building: OpenAI Codex wrote most of the code until 10 December; Claude (Anthropic) helped with planning and documentation throughout and wrote code, tests and documentation from 11 December; I directed and reviewed the work and ran every result. Qwen wrote the 30 held-out descriptions. Perplexity helped find sources. ChatGPT 6 Astra and Claude Haiku, Sonnet and Opus 5.5 produced the "AI alone" answers. The video was built in code with Remotion, with help from Claude.

---

## Devpost form fields

- **Built with:** relate, cypher, relate-wasm, mcp, python, fastapi, nextjs, react, typescript, react-flow, vercel, remotion
- **Relate mode:** Single file (WebAssembly build verified by parity, not shown in the app)
- **Store path:** `data/ai_act.rl`

## Gallery captions (upload in this order)

1. `web-00-thumbnail-3x2.png`: Is your AI legal in the EU?
2. `web-05-what-if.png`: A CV formatting tool is not high-risk. Switch on profiling and it becomes high-risk: 19 duties appear.
3. `web-04-verified-path.png`: Every claim is a path: the verdict re-checked live, node by node, with its Cypher and timing.
4. `web-03-time-travel.png`: Pick a date and watch duties switch on. The Digital Omnibus moved Annex III to 2 December 2027.
5. `web-02-verdict.png`: A hiring screener is high-risk under Annex III 4(a). One sentence why, one click to re-run the proof.
6. `web-09-what-if-graph.png`: Why it flipped: profiling overrides Article 6(3), so the Annex III class and its duties apply.
7. `web-07-explore-act.png`: The whole official Act is in the graph: search a paragraph and see which duties it creates.
8. `web-06-under-the-hood.png`: Expert mode: every Cypher query with its rows and milliseconds, from one Relate file.
9. `web-10-one-question.png`: One plain question per screen, only for the facts that change the answer. ActPath asks instead of guessing.
10. `web-08-judge-tour.png`: Expert mode: one answer drawn as its graph, and the live store's SHA-256, integrity check and native-vs-WASM parity.
