# Held-out natural-language evaluation

This is a separate, untouched set of 30 Qwen-written descriptions. It was not added to the authored training/evaluation corpus, and no extraction rules were tuned against it. The offline intake was run without an API key; unresolved decisive facts are reported as questions instead of guessed.

- Cases: 30 (29 non-low-confidence)
- Exact verdict match, all cases (unresolved counts as a miss): 3/30 (10.0%)
- Exact verdict match, non-low-confidence: 3/29 (10.3%)
- Exact Annex III point-set match, non-low-confidence: 22/29 (75.9%)
- Exact Article 5 practice-set match, non-low-confidence: 25/29 (86.2%)

| Case | Expected | Intake result | Point set: expected -> detected | Article 5 set: expected -> detected |
|---|---|---|---|---|
| nl_01 | PROHIBITED | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | social_scoring -> none |
| nl_02 | PROHIBITED | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | exploitation_of_vulnerability, manipulation_or_deception -> none |
| nl_03 | PROHIBITED | NEEDS MORE FACTS (asks: Who built or provides the AI?) | none -> 1(c) | emotion_workplace_or_school -> emotion_workplace_or_school |
| nl_04 | PROHIBITED | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | untargeted_facial_scraping -> none |
| nl_05 | PROHIBITED | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | predictive_crime_risk -> none |
| nl_06 | HIGH-RISK | NEEDS MORE FACTS (asks: Who built or provides the AI?) | 4(a) -> 4(a) | none -> none |
| nl_07 | HIGH-RISK | HIGH-RISK | 4(b) -> 4(b) | none -> none |
| nl_08 | HIGH-RISK | HIGH-RISK | 3(d) -> 4(b) | none -> none |
| nl_09 | HIGH-RISK | NEEDS MORE FACTS (asks: What does it decide or influence?) | 3(a) -> none | none -> none |
| nl_10 | HIGH-RISK | NEEDS MORE FACTS (asks: What does it decide or influence?) | 5(b) -> none | none -> none |
| nl_11 | HIGH-RISK | NEEDS MORE FACTS (asks: Who built or provides the AI?) | 5(c) -> 5(c) | none -> none |
| nl_12 | HIGH-RISK | NEEDS MORE FACTS (asks: Who built or provides the AI?) | 5(a) -> 5(a) | none -> none |
| nl_13 | HIGH-RISK | NEEDS MORE FACTS (asks: What does it decide or influence?) | 7(b), 7(c) -> none | none -> none |
| nl_14 | HIGH-RISK | HIGH-RISK | 2 -> 2 | none -> none |
| nl_15 | HIGH-RISK | NEEDS MORE FACTS (asks: Who built or provides the AI?) | 1(a) -> 1(a) | none -> none |
| nl_16 | HIGH-RISK | NEEDS MORE FACTS (asks: Who built or provides the AI?) | 8(a) -> 8(a) | none -> none |
| nl_17 | TRANSPARENCY | NEEDS MORE FACTS (asks: Who built or provides the AI?) | none -> none | none -> none |
| nl_18 | TRANSPARENCY | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_19 | TRANSPARENCY | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_20 | TRANSPARENCY | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_21 | TRANSPARENCY | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_22 | TRANSPARENCY | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_23 | MINIMAL | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_24 | MINIMAL | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_25 | MINIMAL | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_26 | MINIMAL | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_27 | MINIMAL | NEEDS MORE FACTS (asks: What does it decide or influence?) | none -> none | none -> none |
| nl_28 | MINIMAL | NEEDS MORE FACTS (asks: Who built or provides the AI?) | 4(a) -> 4(a), 4(b) | none -> none |
| nl_29 | HIGH-RISK | NEEDS MORE FACTS (asks: What does it decide or influence?) | 5(b) -> none | none -> none |
| nl_30 | MINIMAL | HIGH-RISK | 5(b) -> 5(b) | none -> none |

## Misses and unresolved cases

- **nl_01**: verdict expected PROHIBITED, got NEEDS MORE FACTS; Article 5 expected ['social_scoring'], detected []. Intake question: What does it decide or influence?
- **nl_02**: verdict expected PROHIBITED, got NEEDS MORE FACTS; Article 5 expected ['exploitation_of_vulnerability', 'manipulation_or_deception'], detected []. Intake question: What does it decide or influence?
- **nl_03**: verdict expected PROHIBITED, got NEEDS MORE FACTS; Annex III expected [], detected ['1(c)']. Intake question: Who built or provides the AI?
- **nl_04**: verdict expected PROHIBITED, got NEEDS MORE FACTS; Article 5 expected ['untargeted_facial_scraping'], detected []. Intake question: What does it decide or influence?
- **nl_05**: verdict expected PROHIBITED, got NEEDS MORE FACTS; Article 5 expected ['predictive_crime_risk'], detected []. Intake question: What does it decide or influence?
- **nl_06**: verdict expected HIGH-RISK, got NEEDS MORE FACTS. Intake question: Who built or provides the AI?
- **nl_08**: Annex III expected ['3(d)'], detected ['4(b)'].
- **nl_09**: verdict expected HIGH-RISK, got NEEDS MORE FACTS; Annex III expected ['3(a)'], detected []. Intake question: What does it decide or influence?
- **nl_10**: verdict expected HIGH-RISK, got NEEDS MORE FACTS; Annex III expected ['5(b)'], detected []. Intake question: What does it decide or influence?
- **nl_11**: verdict expected HIGH-RISK, got NEEDS MORE FACTS. Intake question: Who built or provides the AI?
- **nl_12**: verdict expected HIGH-RISK, got NEEDS MORE FACTS. Intake question: Who built or provides the AI?
- **nl_13**: verdict expected HIGH-RISK, got NEEDS MORE FACTS; Annex III expected ['7(b)', '7(c)'], detected []. Intake question: What does it decide or influence?
- **nl_15**: verdict expected HIGH-RISK, got NEEDS MORE FACTS. Intake question: Who built or provides the AI?
- **nl_16**: verdict expected HIGH-RISK, got NEEDS MORE FACTS. Intake question: Who built or provides the AI?
- **nl_17**: verdict expected TRANSPARENCY, got NEEDS MORE FACTS. Intake question: Who built or provides the AI?
- **nl_18**: verdict expected TRANSPARENCY, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_19**: verdict expected TRANSPARENCY, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_20**: verdict expected TRANSPARENCY, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_21**: verdict expected TRANSPARENCY, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_22**: verdict expected TRANSPARENCY, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_23**: verdict expected MINIMAL, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_24**: verdict expected MINIMAL, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_25**: verdict expected MINIMAL, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_26**: verdict expected MINIMAL, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_27**: verdict expected MINIMAL, got NEEDS MORE FACTS. Intake question: What does it decide or influence?
- **nl_28**: verdict expected MINIMAL, got NEEDS MORE FACTS; Annex III expected ['4(a)'], detected ['4(a)', '4(b)']. Intake question: Who built or provides the AI?
- **nl_29**: verdict expected HIGH-RISK, got NEEDS MORE FACTS; Annex III expected ['5(b)'], detected []. Intake question: What does it decide or influence?
- **nl_30**: verdict expected MINIMAL, got HIGH-RISK.

Reproduce with `python -m scripts.run_heldout_nl_eval`.
