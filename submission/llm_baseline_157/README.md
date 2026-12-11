# ActPath: real data for the video (11 Dec 2026, 12:45)

Use only these numbers. If a number is not on this page, do not put it in the video.

## Test 1: 30 cases, scored strictly (verdict + exact articles + date)

Source: `submission/llm_baseline.md`, script `scripts/score_llm_baseline.py`. Exact McNemar test against ActPath.

| System | Verdict | Verdict + articles + date | Traps fallen (of 17) | p vs ActPath |
|---|---|---|---|---|
| **ActPath** | **30/30** | **30/30** | **0** | – |
| Claude Opus 5.5, run 1 | 30/30 | 22/30 | 4 | 0.008 |
| Claude Opus 5.5, run 2 (same prompt) | 30/30 | 14/30 | 7 | < 0.001 |
| Claude Haiku 5.5 | 30/30 | 21/30 | 5 | 0.004 |
| Claude Sonnet 5.5 | 30/30 | 18/30 | 4 | < 0.001 |
| GPT-6 Astra | 29/30 | 13/30 | 8 | < 0.001 |

- Same model, same prompt, two runs: same verdicts, but **a different article list on 13 of 30 cases**.
- If only the article number counts (not the paragraph), Sonnet reaches 25/30, and the difference is **not significant** (p = 0.06). Say so if you show it.
- The 30 cases were written by us. That is a limit; say it.

## Test 2: 157 plain-language descriptions (verdict only)

Source: `llm_comparison_prompt_157.md` + `llm_comparison_key_157.md` (key written before the run; ambiguous cases accept 2 verdicts).

| Model | Right verdict | Right Annex III point (47 high-risk cases) |
|---|---|---|
| Gemini | 157/157 | 46/47 |
| GPT-6 Astra | 157/157 | 46/47 |
| Claude Sonnet 5.5 | 154/157 | 43/47 |
| Claude Haiku 5.5 | 156/157 | 36/47 |
| ~~Claude Opus 5.5~~ | invalid: it saw the answer key in the same message (it said so itself) | – |

- On the date ("APPLIES FROM"), the 4 valid models disagree with each other on **66 of 157** cases. Most are minimal-risk systems, where one model says 2025-02-02, another 2026-08-02, another "N/A". (The question is partly open for minimal risk, so don't present it as "they're wrong": present it as "they don't agree".)
- **ActPath has not been run on these 157 yet.** Until we have its number, the video must NOT compare ActPath with the LLMs on this set.

## What the video can say (honest)

- "Frontier models usually get the verdict right." (true: 154–157 of 157)
- "What they don't give you: the exact article and date, the same answer every time, and proof you can re-run."
- "Same model, same prompt: different articles on 13 of 30 cases."
- "ActPath: 30/30 with articles and dates, 0 of 17 traps, 808/808 claims backed by a graph path."

## What the video must NOT say

- "LLMs get it wrong" / "LLMs fail".
- Any Opus number from test 2.
- Any ActPath number on the 157 cases (until it exists).
