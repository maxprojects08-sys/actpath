# AI alone vs ActPath (LLM baseline)

**Question:** how well does a frontier AI model answer the same 30 EU AI Act screening cases on its own, with no tools?

**Method (fair and reproducible)**
- Same 30 cases as `tests/eval_traps.json` (17 of them traps), given with their description and confirmed facts only; case names were removed because they hint at the answer.
- Each model was asked in a fresh, temporary chat with web search and tools off, to return JSON: verdict, articles, key date, reason, confidence. Prompt: `submission/llm_baseline/prompt.txt`. Raw answers: `submission/llm_baseline/respostes_*.json`. Screening date 10 December 2026.
- Scored by `scripts/score_llm_baseline.py` against the same expected answers ActPath is scored on (`expected_verdict`, `required_articles`, `forbidden_articles`, `expected_date`).
- **Strict** = the exact provision required (e.g. "Article 27(1)"). **Lenient** = the whole article also counts (e.g. "Article 27"), and the date is only checked on the 25 cases that have one. Forbidden provisions (e.g. provider duties listed for a deployer) count as a miss in both.
- Run on 11 December 2026. One run per model, two runs for Claude Opus 5.5 to measure run-to-run consistency.

| System | Verdict | Articles (strict) | Articles (lenient) | Date (dated cases) | All three, strict | All three, lenient | Traps fallen |
|---|---|---|---|---|---|---|---|
| **ActPath (graph)** | 30/30 | 30/30 | 30/30 | 25/25 | **30/30** | **30/30** | **0/17** |
| Claude Opus 5.5 (run 1) | 30/30 | 22/30 | 22/30 | 25/25 | **22/30** | **22/30** | 4/17 |
| Claude Opus 5.5 (run 2) | 30/30 | 14/30 | 23/30 | 25/25 | **14/30** | **23/30** | 7/17 |
| Claude Sonnet 5.5 | 30/30 | 20/30 | 25/30 | 25/25 | **18/30** | **25/30** | 4/17 |
| Claude Haiku 5.5 | 30/30 | 23/30 | 23/30 | 25/25 | **21/30** | **23/30** | 5/17 |
| ChatGPT 6 Astra | 29/30 | 15/30 | 19/30 | 24/25 | **13/30** | **19/30** | 8/17 |
| Keyword baseline (no graph) | 13/30 | - | - | - | - | - | - |

**Run-to-run consistency (same model, same prompt, two fresh chats):** Claude Opus 5.5 gave the same verdict 30/30 and the same date 30/30, but a different set of articles in 13 of 30 cases (identical answers in 17/30), so its strict score moved from 22/30 to 14/30. ActPath returns the same answer every run, because it is the same Cypher over the same file.

**What this shows (honestly)**
- Frontier models get the **verdict** right (29-30/30). The verdict is not the hard part.
- They miss **duties**: none listed AI literacy (Article 4(1)) for minimal-risk systems or the downstream right to information from the model provider (Article 53(1)(b)); several gave provider duties to deployers, missed the Article 27(1) fundamental rights impact assessment for credit scoring, or the Article 49(2) registration that still applies when the Article 6(3) exception is used, or used public registration (Article 49(3)) for border control, which the Act excludes.
- Their answers are not checkable (no path to the provision) and not stable between runs.
- ActPath: 30/30, 0/17 traps, every claim backed by a graph path (808/808), the same answer every time, offline.

**Limits:** 30 cases written by the ActPath author (the expected answers are the same ones ActPath is scored against); one run per model except Opus; a few expected answers are debatable (e.g. whether a date applies to an Article 6(3) exception, or whether Article 53(1)(b) is a "duty" of the downstream user), which is why both strict and lenient scores are shown. Model names are as displayed in each app on 11 December 2026.
