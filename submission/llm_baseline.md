# AI alone vs ActPath (LLM baseline)

**Question:** on our 30 EU AI Act screening cases, how often does a general-purpose AI model, used on its own with no tools, return the expected verdict, provisions and date?

> **Read this first.** The test set was written by us (the ActPath author) and is small: 30 cases, 17 of them traps. ActPath is scored against the same expected answers it was built with. There is one run per model, except Claude Opus 5.5 (two runs). These are measured results on this set only, not a general ranking of the models.

**Method**
- Same 30 cases as `tests/eval_traps.json` (17 traps), given with their description and confirmed facts only; case names were removed because they hint at the answer.
- Each model was asked in a fresh, temporary chat with web search and tools off, to return JSON: verdict, articles, key date, reason, confidence. Prompt: `submission/llm_baseline/prompt.txt`. Raw answers: `submission/llm_baseline/respostes_*.json`. Screening date 10 December 2026.
- Scored by `python -m scripts.score_llm_baseline` against the same expected answers ActPath is scored on (`expected_verdict`, `required_articles`, `forbidden_articles`, `expected_date`). ActPath's per-case results are the checks published by `scripts/run_eval.py`.
- **Strict** = the exact provision required (e.g. "Article 27(1)"). **Lenient** = the whole article also counts (e.g. "Article 27"), and the date is only checked on the 25 cases that have one. Listing a forbidden provision (e.g. a provider duty for a deployer) fails the case in both; a listed provision that is itself required (e.g. Article 53(1)(b)) does not count as the broader forbidden entry ("Article 53").
- A trap is fallen when the case is not correct under the strict metric. Run on 11 December 2026.

## Results

| System | Verdict | Articles (strict) | Articles (lenient) | Date (dated cases) | All three, strict | All three, lenient | Traps fallen | Weighted score (0-100) |
|---|---|---|---|---|---|---|---|---|
| **ActPath (graph)** | 30/30 | 30/30 | 30/30 | 25/25 | 30/30 | 30/30 | 0/17 | 100.0 |
| Claude Opus 5.5 (run 1) | 30/30 | 22/30 | 22/30 | 25/25 | 22/30 | 22/30 | 4/17 | 84.6 |
| Claude Opus 5.5 (run 2) | 30/30 | 14/30 | 23/30 | 25/25 | 14/30 | 23/30 | 7/17 | 76.4 |
| Claude Sonnet 5.5 | 30/30 | 20/30 | 25/30 | 25/25 | 18/30 | 25/30 | 4/17 | 85.3 |
| Claude Haiku 5.5 | 30/30 | 23/30 | 23/30 | 25/25 | 21/30 | 23/30 | 5/17 | 84.8 |
| ChatGPT 6 Astra | 29/30 | 15/30 | 19/30 | 24/25 | 13/30 | 19/30 | 8/17 | 71.8 |
| Keyword baseline (no graph) | 17/30 | - | - | - | - | - | - | - |

**Weighted score.** verdict 25, articles strict 20, articles lenient 20, date 15, traps 20 points; each component is a share of cases: `25*verdict/30 + 20*articles_strict/30 + 20*articles_lenient/30 + 15*dates_correct/25 + 20*(17 - traps_fallen)/17`. Verdict, articles and date use the per-component columns above; traps use the share of the 17 traps not fallen. The weights are our choice; the per-component columns are the primary result.

## Is the difference larger than chance on this set? (exact McNemar test)

Exact two-sided McNemar test per run, paired by case over the 30 cases. **b** = cases ActPath gets right and the model run gets wrong; **c** = the reverse. p = min(1, 2 * sum_{k<=min(b,c)} C(b+c, k) / 2^(b+c)).

| Model run | Strict: b | Strict: c | Strict: p | Lenient: b | Lenient: c | Lenient: p |
|---|---|---|---|---|---|---|
| Claude Opus 5.5 (run 1) | 8 | 0 | 0.0078 * | 8 | 0 | 0.0078 * |
| Claude Opus 5.5 (run 2) | 16 | 0 | <0.0001 * | 7 | 0 | 0.0156 * |
| Claude Sonnet 5.5 | 12 | 0 | 0.0005 * | 5 | 0 | 0.0625 |
| Claude Haiku 5.5 | 9 | 0 | 0.0039 * | 7 | 0 | 0.0156 * |
| ChatGPT 6 Astra | 17 | 0 | <0.0001 * | 11 | 0 | 0.0010 * |

**Not significant at 0.05:** Claude Sonnet 5.5 (lenient, b=5, c=0, p=0.0625). For these, the difference on this set is compatible with chance.
All other differences are significant at 0.05 (marked *), one test at a time. With 10 tests, a Bonferroni-corrected threshold is 0.0050; at that threshold these remain significant: Claude Opus 5.5 (run 2) (strict); Claude Sonnet 5.5 (strict); Claude Haiku 5.5 (strict); ChatGPT 6 Astra (strict); ChatGPT 6 Astra (lenient).
With 30 cases and c = 0, the smallest possible p-value comes from b alone (p = 2 x 0.5^b), so b = 5 or fewer can never reach 0.05.

**Sensitivity: ActPath scored exactly like the models.** `scripts/run_eval.py` credits a required provision when ActPath cites it as a source for the case. If instead only ActPath's listed duties go through the model scorer, ActPath is correct in 29/30 cases (strict) and 29/30 (lenient); not credited: case_07. The tests then give:

| Model run | Strict: b | Strict: c | Strict: p | Lenient: b | Lenient: c | Lenient: p |
|---|---|---|---|---|---|---|
| Claude Opus 5.5 (run 1) | 8 | 1 | 0.0391 * | 8 | 1 | 0.0391 * |
| Claude Opus 5.5 (run 2) | 16 | 1 | 0.0003 * | 7 | 1 | 0.0703 |
| Claude Sonnet 5.5 | 12 | 1 | 0.0034 * | 5 | 1 | 0.2188 |
| Claude Haiku 5.5 | 9 | 1 | 0.0215 * | 7 | 1 | 0.0703 |
| ChatGPT 6 Astra | 17 | 1 | 0.0001 * | 11 | 1 | 0.0063 * |

Under this scoring, not significant at 0.05: Claude Opus 5.5 (run 2) (lenient, b=7, c=1, p=0.0703); Claude Sonnet 5.5 (lenient, b=5, c=1, p=0.2188); Claude Haiku 5.5 (lenient, b=7, c=1, p=0.0703).

## Provisions listed, per run

Cases in which each run listed the required provision exactly (strict), out of the cases that require it.

| Required provision | Claude Opus 5.5 (run 1) | Claude Opus 5.5 (run 2) | Claude Sonnet 5.5 | Claude Haiku 5.5 | ChatGPT 6 Astra |
|---|---|---|---|---|---|
| Article 4(1) | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| Article 5(1)(f) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 |
| Article 6(4) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 |
| Article 9 | 7/7 | 7/7 | 7/7 | 5/7 | 7/7 |
| Article 26(1) | 3/3 | 0/3 | 3/3 | 3/3 | 0/3 |
| Article 26(2) | 1/1 | 0/1 | 1/1 | 1/1 | 0/1 |
| Article 26(7) | 2/2 | 2/2 | 2/2 | 2/2 | 1/2 |
| Article 27(1) | 4/4 | 0/4 | 0/4 | 4/4 | 0/4 |
| Article 49(2) | 0/2 | 0/2 | 2/2 | 2/2 | 2/2 |
| Article 49(3) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 |
| Article 50(1) | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 |
| Article 50(2) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Article 50(4) | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Article 53(1) | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 |
| Article 53(1)(b) | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |

Cases where a run listed a forbidden provision (for example a provider duty for a deployer, or Article 49(3) public registration for a private or border-control deployer): Claude Opus 5.5 (run 1) 1/30, Claude Opus 5.5 (run 2) 0/30, Claude Sonnet 5.5 0/30, Claude Haiku 5.5 0/30, ChatGPT 6 Astra 2/30.

**Run-to-run consistency (Claude Opus 5.5, same prompt, two fresh chats):** same verdict in 30/30 cases, same date in 30/30, identical article list in 17/30. ActPath runs the same Cypher over the same file, so it returns the same answer on every run.

## What this measures on this set

- Verdict: every model run returned the expected verdict in 29-30/30 cases; ActPath in 30/30.
- Provisions (strict): model runs listed all required provisions, with no forbidden one, in 14-23/30 cases; ActPath in 30/30. The per-provision table above shows where the runs differ from the expected answers.
- No model run listed Article 4(1) or Article 53(1)(b) in any of the cases that require them on this set.
- ActPath additionally cites a graph path for every claim it shows (808/808 in `submission/eval_results.md`); the model answers carry a short reason but no path to check.

## Caveats

- The 30 test cases and their expected answers were written by the ActPath author; ActPath is scored against the same expected answers, so the set favours the system it was written for.
- The set is small (30 cases, 17 of them traps). A p-value on 30 paired cases can only detect large differences, and none of these numbers generalise beyond this set.
- One run per model, except Claude Opus 5.5 (two runs). The two Opus runs differ, so a single run is a sample, not the model's fixed score.
- Some expected answers are debatable (for example whether a date applies under the Article 6(3) exception, or whether Article 53(1)(b) is a duty of the downstream user); this is why strict and lenient scores are both shown.

Model names are as displayed in each app on 11 December 2026. Machine-readable numbers: `submission/llm_baseline.json`.
