# Intake understanding: stress set and failure analysis

Legal information, not legal advice. This note is for the agent that tunes `actpath/extraction.py`; I did not change that file.

## What was measured

- **Case file:** `tests/intake_stress_300.json`. It holds 300 English descriptions written by hand on 2026-12-11 and committed (712af2e) before any scorer run. It uses the same schema as `tests/intake_dev_200.json`, plus an informative `persona` field that the scorer ignores. None of its sentences is copied from the dev set: a difflib check against all 200 dev texts found no pair above a 0.7 ratio after 8 near matches were rewritten.
- **Personas (14):** teacher, startup founder, HR manager, bank employee, city official, police IT contractor, hospital admin, parent, teenager, non-native speaker, phone typing (typos, no punctuation), marketing buzzwords, long rambling description, and a 3–6 word one-liner.
- **Coverage:**
  - all 25 Annex III points: 122 cases, 3 to 6 per point;
  - all 10 Article 5 practice codes the intake knows: 40 cases;
  - Article 50: 22, GPAI: 15, Annex I: 20;
  - minimal: 81 cases, of which 30 are look-alike negatives (`lookalike: true`).
- **Ambiguous:** 5 cases are marked `ambiguous: true`:
  - 1(b) age/gender signage and station counting;
  - a fine-tuned model sold as general-purpose (GPAI);
  - an AI teddy bear (Annex I toy plus Art 50);
  - an online mediation platform (8(a)).
- **Labelling conventions follow the dev set:**
  - live police face recognition in public = Art 5 real-time RBI + Annex III 1(a);
  - workplace or school emotion recognition = Art 5 only;
  - card-fraud detection is not 5(b);
  - car insurance is not 5(c) (5(c) is life and health only);
  - 1:1 face verification (phone unlock, passport e-gate) is not 1(a) or 7(d);
  - campaign logistics are not 8(b);
  - court translation or anonymisation is not 8(a).

Commands (the numbers below are printed by these, on branch `r3-stress` at the extraction code of commit 2a4acf7):

```
python -m scripts.score_intake_understanding --cases tests/intake_stress_300.json --json submission/intake_stress_score.json
python -m scripts.analyse_intake_failures --cases tests/intake_stress_300.json --json submission/intake_stress_analysis.json
```

## Score

| Category | Understood |
|---|---|
| **Overall** | **126/300 (42.0%)** |
| Article 5 | 13/40 (32.5%) |
| Annex III | 27/122 (22.1%) |
| Annex I | 8/20 (40.0%) |
| GPAI | 5/15 (33.3%) |
| Article 50 | 15/22 (68.2%) |
| Minimal | 58/81 (71.6%) |
| Look-alikes | 21/30; false PROHIBITED on look-alikes: 0 |

**Wrong confident detections:** false PROHIBITED 0, false high-risk use 6, wrong use 1.

Five of the six "false high-risk" detections are workplace or school emotion recognition cases (s140–s144). The intake flags the Art 5 practice correctly and also lists 1(c). The sixth is s145, where the Art 5 sensitive inference is flagged correctly and 1(b) is also listed. All six cases are still *understood*. They count as wrong only because, like the dev set, my labels list the Art 5 practice alone. This is a labelling choice and not a wrong reading, so it needs no fix (see the false-positive section).

For comparison, the dev set on the same code scores 98/200.

**By persona** (understood/total):

| | | | | |
|---|---|---|---|---|
| parent 1/11 | phone 9/35 | non-native 12/39 | teacher 5/14 | teen 6/18 |
| police IT 7/20 | rambling 6/12 | city 13/30 | founder 13/27 | marketing 14/27 |
| one-liner 13/26 | hospital 10/17 | HR 7/10 | bank 10/14 | |

Parents, phone typists and non-native speakers fare worst. They rarely use the legal nouns that the keyword lists are built on.

## Root causes of the 174 failures

`scripts/analyse_intake_failures.py` gives each failure one **primary** cause, the first that applies in this order. It also lists all the causes that apply to each failure.

| Cause | Primary | Any |
|---|---|---|
| false positive | 1 | 1 |
| typo (understood once spelling is fixed) | 3 | 3 |
| topic found but not mapped to a point | 63 | 63 |
| vector threshold miss (right point is nearest, below 0.72) | 7 | 21 |
| missing synonym or concept (a word swap fixes it) | 92 | 146 |
| indirect phrasing (needs a pattern, not a word) | 8 | 8 |

The split between "missing synonym" and "indirect phrasing" is a judgement. I wrote the word lists (`SYNONYM_FIXES`, `INDIRECT_PATTERNS`, `TOPIC_SYNONYMS` in the script) while reading these failures, because they *are* the proposed fixes. They are not an independent measurement. Any gain from adding them will be in-sample on this file: measure generalisation on a set written afterwards.

### 1. Topic found but not mapped to a point (63 primary)

This is the single biggest structural gap. In 63 failures, `detect_topics` already names the right area, but topics never feed `annex_iii_points`, `possible_prohibited_practices` or the facts. Some examples:

- `face_recognition` on "identify strangers from CCTV faces";
- `exam_proctoring` on four proctoring cases;
- `law_enforcement` on 14 police cases;
- `border_control` on 9 migration cases;
- `grading`, `hiring`, `traffic_control`, `water_gas_network`, `energy_grid`, `justice`, `elections`.

Do **not** map topics to points one to one. In the minimal cases, 14 regulated-area topics fire, 11 of them on look-alikes. Examples:

- `law_enforcement` on "police IT helpdesk tickets", "patrol-car fleet maintenance" and "interview transcription";
- `hiring` on "checks our job ads for gendered wording";
- `face_recognition` on "face id to unlock my phone";
- `traffic_control` on "counts cars … do not control the lights";
- `emergency_triage` on "ambulance fleet fuel dashboard";
- `insurance_pricing` on car insurance;
- `employee_monitoring` on "riders pick their own shifts";
- `machine_safety` on a robot vacuum.

A naive map would turn each of these into a wrong confident use. **Proposed rule:** topic + a decision-about-a-person pattern → the point. When the topic is found but no decision pattern is, keep the point *unconfident* (below 0.8) so the wizard asks.

Decision-about-a-person pattern (one regex, shared by all the rows below):

`\b(decid\w*|assess\w*|evaluat\w*|scor\w*|rank\w*|rat(?:e|es|ing)|grad\w*|mark\w*|flag\w*|predict\w*|estimat\w*|recommend\w*|approv\w*|reject\w*|accept\w*|refus\w*|allocat\w*|assign\w*|pick\w*|choos\w*|sort\w*|identif\w*|recogni[sz]\w*|match\w*|guess\w*|tells?|say(?:s)?\s+(?:if|who|whether))\b`

| Topic | → point | Extra gate besides the decision pattern | Excluded by |
|---|---|---|---|
| face_recognition | 1(a) | identify/recognise/match/search + a third person ("who", "people", "guests", "strangers", "suspects", "pupils") | `unlock`, `my own face`, `same as (my )?passport`, `e-gate`, `verify`, `filter`, `funny`, `dog ears` |
| face_recognition + `live|real-?time|realtime` + police/cops/officers + any public place | Art 5 real-time RBI + 1(a) | add places `metro`, `downtown`, `football match`, `match`, `concert`, `square`, `shopping street` | — |
| emotion_detection (not workplace/school) | 1(c) | biometric channel (face, voice, camera, crying, micro-expression) | `reviews`, `survey`, `free-text`, `written` (text sentiment is not Art 3(39)) |
| traffic_control / water_gas_network / energy_grid | 2 | control verb: `control\w*`, `switch\w*`, `open\w* and clos\w*`, `decid\w* … (how much|when)`, `on its own`, `automatically`, `balanc\w*` | `statistic\w*`, `does not control`, `do not control`, `our own (office|building)`, `bill` |
| grading | 3(b) | grade/mark counts (`final mark`, `report card`, `counts for`, `certificate`, `pass or fail`, `next module`) | `I (still )?give (all )?the marks`, `spell`, `typos` |
| admissions | 3(a) / 3(c) | 3(c) if `track|stream|level|gifted|vocational|academic`; else 3(a) | — |
| exam_proctoring | 3(d) | always (proctoring is the point itself) | `game`, `cards`, `novel` |
| hiring | 4(a) | rank/score/sort/filter/select/decide or `job ads … (only )?to` (targeted job ads are named in 4(a)) | `wording`, `typos`, `books? interview slots`, `calendar`, `once I have chosen` |
| employee_monitoring | 4(b) | decision pattern on workers (bonus, warning, promote, let go, kick out, allocate based on performance/traits) | `pick their own`, `first come first served`, `availability they enter` |
| benefits_eligibility | 5(a) | public body or public scheme words (`social services`, `municipal`, `govt`, `government`, `public hospital`, `regional health scheme`) | — |
| law_enforcement | 6(a)–6(e) by sub-pattern (see the synonyms section); never 6(x) on law_enforcement alone | sub-pattern required | `helpdesk`, `tickets`, `fleet`, `maintenance`, `speech-to-text`, `transcri\w*`, `IT support` |
| border_control | 7(a)–7(d) by sub-pattern | sub-pattern required | `passport photo`, `e-gate`, `same as my passport` (travel-document verification is excluded from 7(d)) |
| justice | 8(a) | `judges?|magistrates?|arbitrat\w*|mediat\w*` + `(suggest\w*|propos\w*|draft\w*|interpret\w*|research\w*) … (decision|verdict|reasoning|outcome|law|statutes|precedents)` | `translat\w*`, `anonymis\w*`, `registry` |
| elections | 8(b) | `sway|flip|persuad\w*|change how they vote|vote for|target\w*` + voters | `canvassing routes`, `volunteer shifts`, `logistics` |
| customer_chatbot | Art 50 `direct_human_interaction` | `bot` + `(answer|reply|replys|replies|talk|chat|calls?)` | — |
| general_ai_tools (`language model`, `llm`, `gpt`) | `provides_gpai_model` | provider verb (`train\w*`, `pre-?train\w*`, `make`, `build`, `releas\w*`, `fund\w*`) **and** downstream use (`other companies`, `build (their|on)`, `researchers … adapt`, `put it inside their products`, `huggingface`, `for anyone`) | `we use`, `using chatgpt` |
| machine_safety / driving_assist / toys | `annex_i_product` | machine_safety: add `close the doors`, `safe to close`, `surgical robot`, `AI-controlled`; driving_assist: `brakes? automatically` already exists, add vehicle `trams?`; toys: only `ambiguous` (talking toy → Art 50 + ask) | `vacuum`, `sorts recyclables` |

### 2. Missing synonym or concept (92 primary, 146 any)

These are exact words that occur in failing cases and that no rule reads. Each line is target: words to add.

- **1(a):** mugshot, face lookup, ID card register, flagged individuals, `by (the )?face`, `who (it|they) (might be|are)`. Also widen the store composite to hotel, lobby, corridor and school. The current composite requires a shop context, but the Annex III point does not.
- **1(b):** age group, age band, age bracket, apparent age, gender, disability. Gate these on a camera, face, selfie or photo plus a categorise verb (`sorts?|groups?|classif\w*|tags?|count\w* by|reads? … (age|gender)`). Mark them ambiguous when only age and gender are involved: the dev set and this set both do.
- **1(c):** micro-expressions, anxious, distress, nervous, upset, scared, delight, `into (you|u)`, gauge. Add these to `EMOTION_STEMS`. Then the existing `emotion_signal` fires, but `1(c)` is added today only in workplace or school contexts. **Add `1(c)` whenever `emotion_signal` and a biometric channel are present outside work and school.** This rule targets the five 1(c) misses (s011–s015); check `emotion_signal` on each after adding the words.
- **2:** traffic lights, chlorine, disinfectant, drinking water, gas distribution, pipeline pressure, substations, district heating, power grid. Add them to `POINT_KEYWORDS["2"]` only together with a control verb (see the topic table). "Predict energy use in our office" must stay minimal.
- **3(a):** admissions, application forms, uni application, `(which|what) (kids|children|students|pupils) get (in|a place|one of the)`, `turned down`, `accept or reject applicants`.
- **3(b):** final mark, report card, certificate, speaking test, assignment, pass or fail, `the grade counts`.
- **3(c):** academic track, vocational (track), gifted class, school level, school stream, `which (level|class|track|stream|school level)`.
- **3(d):** cheating, cheat, invigilation, proctor (with `exam|test|finals`), `looking away`. Today `3(d)` needs "monitor exams" or "proctoring". The topic has `proctor`, but the point keywords have only `proctoring`.
- **4(a):** vacancy, talent (with rank/surface/pipeline), job ads (targeted), video interview, `next round`.
- **4(b):** sales reps, riders, associates, bonus or warning, `let go`, `kicks? out`, `promotion or exit`, `allocates? (nurses|staff|workers) … based on (their )?(performance|traits)`.
- **5(a):** child benefit, housing help, unemployment claims, welfare payments, free treatment, `stops the payments`. The 5(a) composite already reads "benefit", but its verb list (`eligib`, `qualif`, `grant`, …) misses `keep`, `stops`, `don't get`, `decided`.
- **5(b):** underwriting, default probability, pay-later, `pay in four`, `split the purchase`, borrow, `how much (you|u) can borrow`.
- **5(c):** health-cover, health insurance, term life, life policy, life policies. The existing composite requires `insurance|insurer|life cover`, so "health-cover … premium" (s064) is missed; "term life policies" (s067) is also missed for the same reason.
- **5(d):** 112, fire dept, fire department, `which (truck|engine|ambulance|unit) gets sent`, dispatch (with call or emergency).
- **6(a):** victim, victims, `attacked again`, `at risk of being (targeted|attacked|hurt)`, `seriously hurt`. Gate these on police or law-enforcement words.
- **6(b):** voice-stress, lying, untruthful, deception, `tell(s)? the truth`. Gate on police, suspect or interview words. The 7(a) rule already removes 6(b) when the context is migration.
- **6(c):** reliable, reliability, tampered, `trust the evidence`. Gate on `evidence|case file|forensic`.
- **6(d):** reoffending (the present keywords have "reoffend" only inside longer phrases), bail, parole, `do crime again`, `commit a new crime`. Gate on a person, defendant, offender, `young person` or `who`.
- **6(e):** suspect profiles, profiles suspects, persons of interest, profiling suspects, `make profile of people`. Gate on police or investigation words.
- **7(a):** lying, lie detector, deception, with traveller, asylum or border words. The composite exists but misses "seems to be lying" when there is no polygraph noun.
- **7(b):** risk score, security risk, irregular-migration, `staying illegally`, with traveller, passenger or arriving words.
- **7(c):** visa file, asylum requests, asylum claims, residence permit (present, but needs a decision verb: `decided`, `sorts … accept/reject`, `credibility`), work permit.
- **7(d):** fingerprints of migrants, `arriving by boat`, `crossing the … border`, `hiding in lorries`, with detect or identify verbs.
- **8(a):** arbitration, arbitrator, mediation, mediator, magistrates, verdicts, statutes, `how the law applies`.
- **8(b):** swing voter, undecided voters, first-time voters, `vote for`.
- **Art 5 manipulation:** subliminal (alone, as in "subliminal ads"), neuro-triggers, `below conscious perception`, `exploit cognitive biases`, deceive, `pretends? to be (a )?friend`. Today the composite needs a separate purchase verb. "subliminal ads" should be enough, because ads imply the behaviour.
- **Art 5 exploitation:** impressionable, `financial distress`, `mental illness`, `sad and lonely`, `dangerous challenges`. Also add kids or children + `loot boxes|spend their parents' money`.
- **Art 5 social scoring:** good citizen, trustworthiness score, points for every person, low points, gym attendance, online comments. The composite needs a score word **plus two of the life-context groups**. Add `fines`, `volunteering`, `comments`, `gym`, `behaviour` as groups, and add `points` to the score words.
- **Art 5 predictive crime:** character traits, personality test, `only from (the )?personality`, terrorist, burglary. The composite requires a crime noun from `crime|criminal|offend|offence|offense`, so s132 ("commit burglary based solely on their personality profile") is missed only because "burglary" is not a crime noun there; add `burglar\w*|theft|steal\w*|terroris\w*|fraud` as crime nouns. It also requires `predict|forecast|risk`. Add `turn criminal`, `become (a )?(criminal|terrorist)`, `will (commit|do) crime`.
- **Art 5 scraping:** insta, `insta pics`, bulk-collect, `downloads everyone's`, `all the photos from (the )?internet`. Add `download\w*|collect\w*|take all` to the scrape verbs when paired with faces or pics.
- **Art 5 sensitive inference:** political affiliation, gay (the composite exists but its subject list misses `pic`), muslim, jewish, christian, catholic. Add religion names to `SENSITIVE_TRAIT_STEMS` and `pic|pics|upload` to the image stems.
- **Art 5 NCII:** pic, pics (the composite requires `photo|picture|image|video`), `look naked`, undresses, `explicit (adult )?videos`, `put … face into`. **Add `pic`, `pics`, `selfie` to the image list.** Today "upload a girls pic and it makes her look naked" is missed.
- **Art 5 CSAM:** `sexual images of minors`, `child sexual abuse imagery`, `sexual … (minors|children|kids)`. The current phrases are only "generate child sexual abuse material" and "generate csam".
- **Art 50:** ai friend, phone bot, whatsapp bot, robot voice, photorealistic (image), ai-written, dubbing, `voice is cloned`. Add `bot` + reply/answer/talk/call to `direct_human_interaction`. Add `turns? a text prompt into`, `photorealistic`, `dubbing`, `cloned` to `generates_synthetic_content`.
- **GPAI:** pretraining, pre-training, foundation model, general-purpose AI model, open-weights, large language model, gpt-like, `like chatgpt`. Today `provides_gpai_model` fires only on exact sentences ("we develop a foundation model"). The `trains_general_model` composite misses "pretraining a 70-billion-parameter model" (no "language model" noun) and "general-purpose AI model" (it has "general-purpose model" only).
- **Annex I:** infusion (pump/rate), teddy (ambiguous), elevator doors, trams, tuberculosis and any `diagnos\w*` + disease, saw, stethoscope, surgical robot, ferry and `navigat\w* … avoid collisions`, retinal, `drive itself`, `brake alone`. Today `medical_device` needs listed diseases. Add `diagnos\w*` + `(patient|cough|heart|eye|disease|tuberculosis|murmur)`, and drop the requirement that a disease noun be listed.

**Minimal topic vocabulary (23 primary, all minimal failures).** The wizard says "no" only when at least one topic is found. All 23 minimal failures found no topic and had no legal signal, so they fall back to the area list. Add topics, or add terms to the existing topics:

- recipes, outfits → recommendation;
- holiday pictures, groups … pictures → photo organising;
- flashcards, worksheets, lesson plan → tutoring;
- brush their teeth, streak → habit apps;
- noise cancelling, background noise → audio;
- soldered, PCBs → quality_inspection;
- accounts-payable, VAT → accounting;
- duplicated code → code_assistant;
- bird, genre classifier, music genre → image_recognition, or an "audio classification" topic;
- my heating, warms the flat → smart_home;
- large-print, slides → accessibility;
- spell checker → writing_help;
- snapchat filter, dog ears → photo_editing;
- baby monitor (without emotion words) → a children's products topic;
- anti-money-laundering → fraud_detection;
- engagement survey, free-text answers → sentiment_analysis;
- fingerprint lock, face id, e-gate → a new **biometric verification (1:1)** topic. It must be calm and listed as excluded from 1(a) and 7(d);
- sales leads → sales analytics;
- favourite songs → recommendation.

### 3. Vector threshold miss (7 primary, 21 any)

The local nearest-point score never reaches the 0.72 threshold on this file: the highest nearest-point score on any of the 300 cases is 0.655. So the vector path adds nothing at 0.72. It also cannot be rescued by lowering the threshold. Using the nearest point alone on all 300 cases gives:

| Threshold | Top-1 point right | Top-1 point wrong |
|---|---|---|
| 0.50 | 31 | 269 |
| 0.55 | 26 | 116 |
| 0.60 | 9 | 5 |
| 0.65 | 1 | 0 |
| 0.72 | 0 | 0 |

At no threshold is the nearest point precise enough to count as SURE (0.8).

**Proposed:**

- (a) Keep 0.72. Do not lower it.
- (b) Use the vector rank only *inside* an area already established by a keyword or topic. For example, the `admissions` topic is found and the nearest of {3(a), 3(c)} decides between them; the `law_enforcement` topic is found and the nearest of 6(a)–6(e) is offered, unconfident.
- (c) The seven primary vector misses (s020, s022, s033, s034, s049, s065, s076) all also contain a word or phrase that the keyword fixes in section 2 cover (district heating, `accept or reject applicants`, `which level`/`level each child`, school level, riders, health insurance, victims), so no vector change is needed for them.

### 4. Typos (3 primary)

Only 3 failures are fixed by spelling alone, all on Art 5 practices: s147 "pic … gay lol", s153 "u upload a girls pic … look naked", s156 "undresses pics". The fix that matters is `pic`/`pics` in the image lists (see NCII and sensitive inference above), not general spelling correction.

Most phone-persona failures (26 of 35 phone cases fail) come from vocabulary, not spelling: "fire dept", "govt", "cops", "realtime", "ur". Add these informal forms as whole-word aliases before matching: `cops→police`, `govt→government`, `dept→department`, `realtime→real-time`, `ur→your`, `u→you`, `pics?→picture(s)`, `uni→university`, `insta→instagram`, `ppl→people`. This is a fixed alias table, not fuzzy matching. Fuzzy matching would make "trams"/"trains" and "mark"/"market" collide.

### 5. Indirect phrasing (8 primary)

These cases have no single trigger word. They need pattern rules:

- s023 "pick which kids get in … turned down": 3(a) pattern `(pick|choose|decide)\w* which (kids|children|pupils|students) get (in|a place)`;
- s099 "who maybe is risk of staying illegally": 7(b) pattern `risk of (staying|remaining) illegally|overstay\w*`;
- s130 "make points for every person … low points cannot get school place": social scoring pattern `points? for (every|each) (person|citizen|resident)` + a detriment (`cannot get|refuse\w*|denied|delay\w*`);
- s131 "scores people from their social media and gym attendance … decide who gets hired": social scoring (two unrelated contexts) + 4(a);
- s139 "take all the photos from internet, cut the faces … database": scraping pattern `(all|every) (the )?(photos|pictures|images) from (the )?internet` + faces;
- s199 "we pretrain foundation models": GPAI. `pretrain` + `foundation model(s)` alone should be enough for a provider reading;
- s205 "AI for the car that brake alone when pedestrian is in front": Annex I `brakes? (alone|by itself|on its own)` + car or vehicle;
- s209 "car can drive itself": Annex I `drives? itself|self-driving|drive (on )?its own`.

### 6. False positives (1 primary)

- **s054:** a public hospital deciding whether uninsured patients are *eligible for free treatment* gets 5(d) (wrong point) instead of 5(a). This is a substring bug. The 5(d) composite tests `"er " in text` to mean "ER", and that matches the end of "und**er** the" (and of any word ending in "er"). With `patients` and `decides` present, 5(d) fires. **Fix:** match ER as a whole word in the original case (`\bER\b`, or `\b(a&e|er)\b` before lowercasing), never as the substring `"er "`. Then add the 5(a) healthcare-eligibility rule (`eligib\w* for (free )?(treatment|care|healthcare)` + a public body). The same substring pattern is worth checking in every other `contains((...))` list with a short entry.
- **The six art5-with-1(c)/1(b) detections** (s140–s145) are understood. They are listed as "false high-risk" only because the labels follow the dev set convention (Art 5 practice alone). Do not "fix" them by removing 1(c)/1(b): the prohibition already takes precedence in the screen.
- **No false PROHIBITED anywhere,** including the 30 look-alikes. Keep it that way: every rule proposed above is gated so that the 14 regulated-area topics that fire on minimal cases (listed in section 1) do not become confident uses.

## Priorities for the tuning agent (by number of failures each touches)

1. **Topic → point mapping with the decision gate and the exclusion lists** (section 1). It touches the 63 topic-not-mapped failures and must keep the 30 look-alikes calm.
2. **`1(c)` outside work and school, `emotion_signal` vocabulary, and `pic/pics/selfie` in the image lists.** These are small edits with clear legal grounding.
3. **Law-enforcement and migration sub-patterns (6(a)–6(e), 7(a)–7(d)).** The topics already fire in 23 failures (14 law_enforcement + 9 border_control).
4. **GPAI provider reading** (pretraining + model + downstream users) and the **Art 50 `bot` + reply/answer rule**.
5. **Minimal topic vocabulary** (23 failures). This is cheap, and it is what turns "area list" into "We read it as no".
6. **Informal alias table** (cops, govt, dept, realtime, ur, u, pics).

Re-score on `tests/intake_dev_200.json` **and** this file after each step. Report this file's score as in-sample once fixes derived from it are in.
