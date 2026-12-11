# Intake: does ActPath understand what people type?

The intake reads a plain-English description and suggests the Annex III use, the Article 5 practice, or the Article 50 / GPAI / Annex I fact that it describes. The user then confirms the suggestion before the graph decides. There is no LLM and no API key: keyword and pattern rules (`actpath/use_rules.py`, `actpath/extraction.py`) work together with a deterministic intent matcher (`actpath/intent_match.py`). The matcher is a concept normaliser plus TF-IDF nearest-neighbour voting over hand-written exemplars (1,611 at the sealed first pass, 2,772 after the r4 intake update). A rule can block it, and it never sets a prohibited practice on its own unless that practice's legal elements appear in the text.

**Scorer.** `python scripts/score_intake_understanding.py --cases PATH` runs `/api/intake` in-process.

- A case counts as *understood* when the intake offers the expected reading, so the wizard can show the right confirmation without the area list. The expected reading is an Annex III point, an Article 5 practice, or an Article 50 / GPAI / Annex I fact.
- A minimal use counts as understood when nothing high-risk or prohibited is suggested.
- Wrong confident readings are counted separately, including false PROHIBITED.

## Results (sealed first pass, kept as history)

| Case set | Who wrote it, and when it was used | Before (main `34a2153`) | Now |
|---|---|---|---|
| Sealed blind set, 120 cases (`tests/intake_blind_120.json`, SHA-256 `5f41d97e…bcc21`) | A separate agent that never saw ActPath's code. Sealed before tuning and scored only after tuning had finished; no tuning agent ever opened it. | 54/120 (95% CI 36.4–53.9%) | **95/120 (95% CI 71.1–85.5%)**, 0 false PROHIBITED |
| Sealed holdout set, 200 cases (`tests/intake_holdout2_200.json`, SHA-256 `77f8dc9b…6c839`) | A separate agent, nine personas. Sealed and never opened during tuning. | 109/200 (95% CI 47.6–61.3%), 1 false PROHIBITED | **172/200 (95% CI 80.5–90.1%)**, 0 false PROHIBITED |
| Stress set, 300 cases (`tests/intake_stress_300.json`) | A separate agent, 14 personas. First scored as a held-out check, then **used for tuning**. | 126/300 | 230/300 (95% CI 71.6–81.1%) before tuning on it; 293/300 after (tuned, so not a generalisation number) |
| Dev set, 200 cases (`tests/intake_dev_200.json`) | Written by the tuning agent before tuning; **used for tuning**. | 98/200 | 200/200 (tuned) |

The two sealed sets are the generalisation numbers. On text that nobody tuning the intake had seen, about 4 in 5 descriptions are understood on the first try (79.2% and 86.0%). No harmless use is read as prohibited. When the intake is not sure, it asks: the wizard lists the areas, and the user picks one.

The "before" figures come from running the current scorer against commit `34a2153` (`git checkout 34a2153` and the scorer from this commit).

## After the r4 intake update

The sealed sets above were opened after their first-pass scoring, so from the r4 intake update on they are **development sets**, together with the dev and stress sets and a new set of 187 short descriptions written before the intake was run on them (`tests/intake_dev2_187.json`, with typos, synonyms and 58 look-alikes). The rescored numbers below are therefore not generalisation numbers; a new sealed set is scored separately.

| Case set (rescored after the r4 intake update) | Understood | False PROHIBITED | False high-risk | Wrong use |
|---|---|---|---|---|
| Blind set, 120 cases (no longer sealed) | **103/120 (95% CI 78.5–91.0%)** | 0 | 3 | 1 |
| Holdout set, 200 cases (no longer sealed) | **178/200 (95% CI 83.9–92.6%)** | 0 | 5 | 2 |
| Dev2 set, 187 short cases (`tests/intake_dev2_187.json`) | 180/187 (95% CI 92.5–98.2%) | 0 | 0 | 0 |
| Stress set, 300 cases | 295/300 | 0 | 0 | 0 |
| Dev set, 200 cases | 200/200 | 0 | 0 | 0 |

Before the update the same scorer gave 95/120, 172/200, 172/187 (1 false PROHIBITED), 293/300 and 200/200. What changed:

- **Bigger exemplar bank** (2,772 exemplars, 42 categories). Exemplars too close to any development case (token Jaccard >= 0.4) were dropped.
- **Concept normaliser.** Phone shorthand and common misspellings, buzzwords mapped to plain words, and concepts for decisions, access and denial. Phrases such as "get a loan" keep their domain concept.
- **Decision-about-people gate.** An everyday topic (translation, scheduling, analytics ...) blocks a high-risk reading unless the text affirms a decision about people: screening, denying, firing, scoring, profiling or identifying. Negated spans ("it doesn't rank or filter anything") do not count.
- **Corroborated readings.** An Annex III reading is corroborated when a rule topic of the same area plus an action, or a concept of the same area plus a decision about people, backs it. Such a reading carries the precision measured for that case in 10-fold cross-validation over the bank (0.816 in the 0.5–0.7 score band, against 0.774 otherwise). It may also be offered next to a different rule reading.
- **Article 50, GPAI and Annex I flags** no longer stop the matcher from filling a missing Annex III use.
- **Everyday readings.** These are accepted from score 0.5 when the text affirms no decision about people (cross-validated precision 0.886).
- **Unchanged.** The legal engine and the Article 5 gates are untouched. The false-PROHIBITED count stays 0 on every set.

## What the misses look like

- **False high-risk readings at the sealed first pass: 3 on the blind set, 4 on the holdout** (3 and 5 after the r4 intake update). The wizard still asks the user to confirm them, so none of them decides a verdict.
- **Long business descriptions.** The decisive sentence gets lost in context.
- **Indirect "done to me" phrasing.** For example: "the computer decided I don't get housing help".
- **Labels that disagree with the scorer.** Where a set labels emotion recognition and biometric categorisation as Article 50(3) too, the case disagrees with how ActPath reports it.

## Notes on independence

- The 157 phrasings in `tests/qa_user_phrasings.json` were open to the tuning agent during this work, so they are **not** an independent test of this intake.
- The 30 held-out descriptions (`python -m scripts.run_heldout_nl_eval`) were never opened during tuning; only the evaluator was run.
- After this report, the sealed sets are committed to the repository, so they are no longer blind for any future tuning. A new sealed set will be needed for that.
