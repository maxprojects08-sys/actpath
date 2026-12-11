# Judge Q&A: 20 hard questions, honest answers

1. **Couldn't an LLM just answer this?** A frontier LLM alone gets most verdicts right: on our 30 cases, every model run returned the expected verdict in 29-30/30, and all expected verdicts, provisions and dates in 13-22/30 (strict), against ActPath's 30/30 (`submission/llm_baseline.md`). ActPath's value is different: every answer is a reproducible, offline, date-aware path you can re-run and cite. No LLM decides any verdict.

2. **Where exactly is Relate used?** One embedded file, `data/ai_act.rl`, opened read-only via `relate-db`. All verdicts, duties, dates, verification, search, saved questions and the MCP demo query it with Cypher. Nothing legal is decided in Python outside Cypher results.

3. **Why single-file mode?** The law changes rarely and answers must be reproducible. Shipping the graph as one file lets anyone verify its SHA-256 (`python scripts/verify_store.py`) and get the same paths offline.

4. **How big is the graph?** 1,838 nodes and 4,199 relationships: a hand-checked decision layer plus the official text layer (articles, paragraphs, points, recitals, definitions, penalties). Live counts are in "Under the hood" from `/api/graph/stats`.

5. **What does "hand-checked" mean?** Every decision-layer node carries an exact citation (`source`) to the Act or the amending regulation, checked by hand. Uncertain nodes are marked `needs_review`.

6. **What does "Re-check this path in the graph" do?** Each claim carries a signed reference to the query that produced it. `/api/verify` re-runs that Cypher on the read-only store and checks the same path comes back.

7. **How does time travel work?** Application dates are nodes. When the Digital Omnibus (Regulation (EU) 2026/1744) moved a date, we added the new date node and linked the old one with SUPERSEDED_BY. A query with `as_of` returns what applies on that date. This bitemporal pattern is our own modelling choice, not a Relate feature.

8. **Which dates are modelled?** Annex III high-risk duties from 2 December 2027, Annex I from 2 August 2028, the new Article 5 prohibitions from 2 December 2026. Duties from Articles 43, 47, 48, 49, 72, 73 and 86 follow the Annex III date (2 December 2027) or the Annex I date (2 August 2028) of the system they attach to; none of them is dated 2 August 2026.

9. **Is the vector search deciding the risk class?** No. The 512-dimension vector is a deterministic feature-hash vector; with the full-text index it only suggests Annex III points. The 79 everyday-use topics the intake names ("You're talking about email spam filtering") only describe the subject. The graph rules decide, and the user confirms the point.

10. **Does candidate ranking escape high-risk?** No. Ranking or scoring candidates profiles people and stays high-risk. Only a tool that reformats or anonymises CVs, without scoring, with a human reading every CV, can fall under Article 6(3).

11. **Why 9/10 on Commission examples, not 10/10?** The CV conversion example is only "may be preparatory" in the guidance; the paragraph does not confirm the other cumulative conditions, so ActPath stays high-risk. We report it as a miss rather than tune for it. A second, blind set of 41 examples from the Commission's Article 5 guidelines was committed before the first run and published as it came out: 36/41 on the structured screen (17/17 expected prohibitions caught), 25/41 from the raw text (`submission/commission_extra.md`).

12. **Who wrote the evaluation cases?** The 30 authored cases were written by the project author, so we also report a held-out set of 30 descriptions written by another model (`submission/heldout_eval.md`), where the offline intake often asks for one more fact instead of guessing: 5/30 right before any question (24 ask a question, 1 wrong), 22/30 once the questions are answered from each case's own text (4 still unresolved, 4 wrong).

13. **What is the 45/45 parity?** An independent pure-Python engine reads `data/ai_act.json` without Relate or Cypher; its outputs match the graph on all 45 profiles.

14. **Does it apply to US companies?** Yes. Article 2(1)(c) covers providers and deployers established outside the EU where the output of their AI system is used in the EU.

15. **Is this legal advice?** No. It is legal information to prepare a review with a qualified person. Every answer links to the official text on EUR-Lex.

16. **How fast is it?** A full screening runs about 15 Cypher queries in roughly 100-250 ms on the engine. Public demos are memoised; cached responses keep the original queries and timings and say `"cached": true`.

17. **What modern Cypher do you use?** Quantified path patterns (`(()-[]->()){1,4}`, `-[:CONTAINS]->{1,3}`), `ANY SHORTEST`, `COUNT { }` and `EXISTS { }`, all runnable from Explore with their timings.

18. **Can an agent use it?** Yes. `relate serve --mcp stdio --database ./data/ai_act.rl --read-only` exposes `get_schema` and `read_cypher`; see `docs/AGENT_DEMO.md`.

19. **How do I reproduce the numbers?** `python -m scripts.run_eval`, `python -m scripts.run_commission_examples`, `python -m pytest -q`, `python scripts/validate_graph.py`.

20. **What is missing?** Expert legal review of every node, delegated acts and future guidance, sector-specific product law under Annex I, and a browser-only version once Relate WASM can open `.rl` bundles (the decision layer already runs in the browser: 863/863 queries identical to native Relate, `submission/parity_wasm.md`).
