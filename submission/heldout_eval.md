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

## Measured as the app is used: questions answered from each case's own text

The run above stops at the first question. The app does not: `/api/intake` and the wizard ask up to a few multiple-choice questions and then screen. This second, separately labelled measurement runs each case through the same intake (`suggest_analysis_facts`, the wizard's `next_question`, then `needs_one_more_fact`) and, when a question is asked, answers it with the fact stated in that case's own description. The answers are fixed in `tests/heldout_nl_answers.json`.

Rule for the answers: each one is what the author of the description would truthfully pick, using only facts stated in that description, and each quotes its evidence verbatim (a test checks that every quote occurs in the case text). Expected verdicts and legal-basis notes were never used to choose an answer. When the description does not state a fact, such as who built the system, the question stays unanswered and the case counts as unresolved. No extraction rule was changed for this set.

Examples:

- nl_09 asks *What does it decide or influence?*; answer `education`, quoting "ranks master's applications and decides who gets one of the 200 places".
- nl_11 asks *Who built or provides the AI?*; answer `deployer`, quoting "We're testing a vendor model".
- nl_17 asks *Who built or provides the AI?*; "We put a support chatbot on our webshop" does not say who built it, so the question stays unanswered and the case is unresolved.

- Exact verdict match before questions (same as above): 3/30
- Exact verdict match after answering questions from the case text: 22/30
- Questions asked: 36 across 26 cases
- Still unresolved after answers: 4/30

| Case | Expected | Result after answers | Questions and answers (evidence from the case text) |
|---|---|---|---|
| nl_01 | PROHIBITED | PROHIBITED | area = social_scoring, public_benefits ("The city then uses that same number everywhere: under 400 you go to the back of the queue for social housing") |
| nl_02 | PROHIBITED | PROHIBITED | area = manipulation, vulnerability ("finds users who seem depressed or lonely from how they type and play at 3am, then it changes the sounds and flashes tiny stuff on screen u cant consciously see to keep them spinning") |
| nl_03 | PROHIBITED | PROHIBITED | role = deployer ("The direction has buyed a software") |
| nl_04 | PROHIBITED | PROHIBITED | area = face_scraping ("We crawl the open web (social profiles, news photos, video thumbnails) and index every face we find"); role = provider ("We crawl the open web") |
| nl_05 | PROHIBITED | HIGH-RISK | area = law_enforcement ("outputs a probability that this specific individual will commit a burglary or assault in the next 12 months"); role = provider ("our model looks at a person's history") |
| nl_06 | HIGH-RISK | HIGH-RISK | role = provider ("Our engine reads every CV") |
| nl_07 | HIGH-RISK | HIGH-RISK | none |
| nl_08 | HIGH-RISK | HIGH-RISK | none |
| nl_09 | HIGH-RISK | HIGH-RISK | area = education ("ranks master's applications and decides who gets one of the 200 places") |
| nl_10 | HIGH-RISK | HIGH-RISK | area = credit ("with the score under 550 the loan is refused automatic"); role = provider ("our model takes the bank movements of the person") |
| nl_11 | HIGH-RISK | HIGH-RISK | role = deployer ("We're testing a vendor model") |
| nl_12 | HIGH-RISK | NEEDS MORE FACTS | role = not stated |
| nl_13 | HIGH-RISK | HIGH-RISK | area = migration, migration_polygraph ("give every arriving traveller a green/amber/red flag"); role = provider ("We fuse PNR, visa history and open-source data") |
| nl_14 | HIGH-RISK | HIGH-RISK | none |
| nl_15 | HIGH-RISK | HIGH-RISK | role = deployer ("the face matching our cctv vendor offers") |
| nl_16 | HIGH-RISK | HIGH-RISK | role = provider ("we ingest the full case file") |
| nl_17 | TRANSPARENCY | NEEDS MORE FACTS | role = not stated |
| nl_18 | TRANSPARENCY | TRANSPARENCY | area = generated_content ("We generate the audio with our own models"); role = provider ("We generate the audio with our own models and deliver it via API.") |
| nl_19 | TRANSPARENCY | TRANSPARENCY | area = generated_content, public_deepfake ("we cloned the client CEO's face+voice so he can 'speak' japanese and portuguese in the ads") |
| nl_20 | TRANSPARENCY | TRANSPARENCY | area = generated_content, public_deepfake ("we auto-publish 40-60 short articles a day written by a language model") |
| nl_21 | TRANSPARENCY | TRANSPARENCY | area = generated_content ("our system generate new images"); role = provider ("we make a service for e-commerce") |
| nl_22 | TRANSPARENCY | GPAI | area = chatbot, generated_content ("a small demo space that chats and makes pictures"); role = gpai_provider ("trained a 7B language model from scratch") |
| nl_23 | MINIMAL | NEEDS MORE FACTS | area = internal_business ("Spam filter on our company mail, 30 employees, nothing else."); role = not stated |
| nl_24 | MINIMAL | MINIMAL | area = internal_business ("show them 6 products they'll probably like"); role = provider ("We look at what people clicked and bought") |
| nl_25 | MINIMAL | MINIMAL | area = internal_business ("for our internal logistics app") |
| nl_26 | MINIMAL | MINIMAL | area = internal_business ("predicts how many breads and cakes we need per shop per day") |
| nl_27 | MINIMAL | TRANSPARENCY | area = chatbot, generated_content ("our NPCs talk to the player using a language model so the dialogue is different every time"); role = provider ("indie game studio, our NPCs talk to the player") |
| nl_28 | MINIMAL | NEEDS MORE FACTS | role = not stated |
| nl_29 | HIGH-RISK | HIGH-RISK | area = credit ("prepares a recommendation on each personal loan file") |
| nl_30 | MINIMAL | HIGH-RISK | none |

### Misses after answers

- **nl_05**: expected PROHIBITED, got HIGH-RISK. Intake facts after answers led to HIGH-RISK; detected Annex III ['6(a)', '6(b)', '6(c)', '6(d)', '6(e)'], Article 5 none, role provider.
- **nl_12**: expected HIGH-RISK, got NEEDS MORE FACTS. The description does not state the answer to: Who built or provides the AI?
- **nl_17**: expected TRANSPARENCY, got NEEDS MORE FACTS. The description does not state the answer to: Who built or provides the AI?
- **nl_22**: expected TRANSPARENCY, got GPAI. Intake facts after answers led to GPAI; detected Annex III none, Article 5 none, role provider.
- **nl_23**: expected MINIMAL, got NEEDS MORE FACTS. The description does not state the answer to: Who built or provides the AI?
- **nl_27**: expected MINIMAL, got TRANSPARENCY. Intake facts after answers led to TRANSPARENCY; detected Annex III none, Article 5 none, role provider.
- **nl_28**: expected MINIMAL, got NEEDS MORE FACTS. The description does not state the answer to: Who built or provides the AI?
- **nl_30**: expected MINIMAL, got HIGH-RISK. Intake facts after answers led to HIGH-RISK; detected Annex III ['5(b)'], Article 5 none, role provider.
