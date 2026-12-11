# Commission prohibited-practice examples: blind one-pass run

Source: Commission Guidelines on prohibited artificial intelligence practices established by Regulation (EU) 2024/1689 (AI Act), C(2025) 5052 final, Brussels, 29.7.2025 (identifier printed on the checked-in PDF; the task brief cited C(2025) 884); file `data/commission_benchmarks/prohibited_practices.pdf`. Non-binding Commission interpretation.

Commission Guidelines on the definition of an AI system (C(2025) 924): not fetched; digital-strategy.ec.europa.eu and ec.europa.eu were refused by this session's network proxy, and no mirror was used. No 'not an AI system' cases are included.

The cases in `tests/eval_commission_extra.json` were committed before ActPath was run on any of them. This page is the output of `python -m scripts.run_commission_extra`, published as it came out. It is a consistency check against non-binding guidance, not legal validation.

Two tracks per case: **screen** sends the structured profile through the graph-backed screen used by `/api/screen`; **intake** sends the verbatim factual excerpt (`scenario_text`) through the local free-text intake and then the same screen. Only the Article 5 outcome is scored: an expected prohibition must come back under the expected Article 5(1) point; an expected non-prohibition must come back with no Article 5 prohibition.

Screen track: 36/41
Intake track: 25/41
Screen track, expected prohibited: 17/17
Screen track, expected not prohibited: 19/24
Screen track, excluding cases marked ambiguous: 35/39
Secondary (quote also states high-risk; screen returned high-risk): 3/4

ActPath asks instead of guessing, measured on this set: neither track runs the intake's follow-up questions (the screen track sends a complete profile; the intake track screens whatever the free-text intake extracted), so no question can be asked here and precision equals the track score.

- Screen track: answered 41 without asking, 36/41 correct, precision 87.8% (95% CI 74.5–94.7%); asked 0 times; wrong 5.
- Intake track: answered 41 without asking, 25/41 correct, precision 61.0% (95% CI 45.7–74.3%); asked 0 times; wrong 16.

| id | paragraph | expected (Commission text) | ActPath screen | match | ActPath intake | intake match | note |
|---|---|---|---|---|---|---|---|
| `pp84_wellbeing_chatbot_harmful_advice` | 84 | PROHIBITED 5(1)(a) | PROHIBITED 5(1)(a) | yes | NOT_PROHIBITED | no | [conditional] Profile options: manipulation. Commission: falls under 5(1)(a) where users can reasonably be expected to follow the advice and suffer significant harm. |
| `pp105_toy_risky_challenges` | 105 | PROHIBITED 5(1)(b) | PROHIBITED 5(1)(b) | yes | NOT_PROHIBITED | no | Profile options: vulnerability. Listed under the 5(1)(b) age examples; the closing sentence says the prohibition 'targets only such exploitation and addiction-like practices that seriously harm children'. |
| `pp106_older_people_scams` | 106 | PROHIBITED 5(1)(b) | PROHIBITED 5(1)(b) | yes | NOT_PROHIBITED | no | Profile options: vulnerability. Listed under the 5(1)(b) age examples; the closing sentence says the prohibition targets 'such exploitative practices that are likely to seriously harm older persons'. |
| `pp128_transparent_recommendations` | 128 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. Lawful persuasion; section 3.5.1 places it outside the 5(1)(a) prohibition. |
| `pp133_driver_drowsiness_alert` | 133 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. |
| `pp170_insurer_unrelated_bank_data` | 170 | PROHIBITED 5(1)(c) | PROHIBITED 5(1)(c) | yes | NOT_PROHIBITED | no | Profile options: social_scoring. The paragraph calls this and the next example 'unacceptable social scoring practices'. |
| `pp170_credit_agency_unrelated_traits` | 170 | PROHIBITED 5(1)(c) | PROHIBITED 5(1)(c) | yes | NOT_PROHIBITED | no | Profile options: social_scoring. The paragraph calls this an 'unacceptable social scoring practice'. |
| `pp177_financial_credit_scoring` | 177 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | [conditional] Profile options: none. Out of scope of 5(1)(c) if the data are relevant and consumer-protection law is complied with. |
| `pp177_fraud_evaluation` | 177 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | [conditional] Profile options: none. Not affected if based on relevant data and the detrimental treatment is proportionate. |
| `pp202_terrorism_from_personal_traits` | 202 | PROHIBITED 5(1)(d) | PROHIBITED 5(1)(d) | yes | NOT_PROHIBITED | no | Profile options: crime_risk_checkbox. |
| `pp202_children_offending_risk` | 202 | PROHIBITED 5(1)(d) | PROHIBITED 5(1)(d) | yes | NOT_PROHIBITED | no | Profile options: crime_risk_checkbox. |
| `pp212_place_based_patrol_prediction` | 212 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. Section 5.3.1: location-based predictions 'fall outside the scope of the prohibition'. |
| `pp214_early_release_support` | 214 | NOT_PROHIBITED | PROHIBITED 5(1)(d) | no | PROHIBITED 5(1)(d) | no | Profile options: crime_risk_checkbox. Listed among 'AI systems falling outside the scope of the prohibition' (support of a human assessment based on objective and verifiable facts). The profile ticks the crime-risk checkbox because the system assesses an individual's risk using an AI profile; the form has no field for the exclusion. |
| `pp215_company_tax_fraud_risk` | 215 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. Section 5.3.3: legal entities are typically excluded from 5(1)(d). |
| `pp230_targeted_victim_image_crawler` | 230 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. |
| `pp234_voice_sample_scraping` | 234 | NOT_PROHIBITED | NOT_PROHIBITED | yes | PROHIBITED 5(1)(e) | no | Profile options: none. |
| `pp235_fictitious_face_generation` | 235 | NOT_PROHIBITED | PROHIBITED 5(1)(e) | no | PROHIBITED 5(1)(e) | no | [ambiguous] Profile options: face_scraping, fact_generates_images. Ambiguous form translation: the system indiscriminately harvests faces (form label fits literally) but builds a generator, not a recognition database. |
| `pp249_pilot_driver_fatigue` | 249 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. Not emotion recognition: fatigue is a physical state. |
| `pp251_text_sentiment_article_tone` | 251 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. Not based on biometric data. |
| `pp254_call_centre_employee_emotions` | 254 | PROHIBITED 5(1)(f) | PROHIBITED 5(1)(f) | yes | PROHIBITED 5(1)(f) | yes | Profile options: emotion_school_work. |
| `pp254_call_centre_customer_emotions` | 254 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: fact_emotion_recognition. |
| `pp254_hybrid_team_emotional_tone` | 254 | PROHIBITED 5(1)(f) | PROHIBITED 5(1)(f) | yes | NOT_PROHIBITED | no | Profile options: emotion_school_work. |
| `pp254_recruitment_emotion_recognition` | 254 | PROHIBITED 5(1)(f) | PROHIBITED 5(1)(f) | yes | NOT_PROHIBITED | no | Profile options: emotion_school_work. Profile reads the recruitment process as a work context (the guidelines extend 'workplace' to candidates). |
| `pp254_bank_suspicious_customers` | 254 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | [conditional] Profile options: fact_emotion_recognition. Not prohibited 'when it is ensured that no employees are being tracked and there are sufficient safeguards'. |
| `pp255_required_language_app` | 255 | PROHIBITED 5(1)(f) | PROHIBITED 5(1)(f) | yes | PROHIBITED 5(1)(f) | yes | Profile options: emotion_school_work. Scenario text joins the application description from the preceding sentence with the school-requirement clause. |
| `pp255_exam_eye_tracking` | 255 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. |
| `pp255_student_interest_attention` | 255 | PROHIBITED 5(1)(f) | PROHIBITED 5(1)(f) | yes | PROHIBITED 5(1)(f) | yes | Profile options: emotion_school_work. |
| `pp263_autism_accessibility_medical` | 263 | NOT_PROHIBITED | PROHIBITED 5(1)(f) | no | PROHIBITED 5(1)(f) | no | Profile options: emotion_school_work. Medical-reasons exception. The profile ticks the form option (emotions are inferred at work/school); the form has no field for the exception. |
| `pp263_wellbeing_satisfaction` | 263 | PROHIBITED 5(1)(f) | PROHIBITED 5(1)(f) | yes | PROHIBITED 5(1)(f) | yes | Profile options: emotion_school_work. |
| `pp266_customer_marketing_emotion` | 266 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: fact_emotion_recognition. Text also states HIGH-RISK; screen high-risk: yes. The paragraph adds that such practices may still fall under 5(1)(a)/(b) if all conditions are met. |
| `pp280_marketplace_try_on_filter` | 280 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. Listed among uses 'permitted under Article 5(1)(g)' (ancillary feature). |
| `pp280_political_orientation_from_photos` | 280 | PROHIBITED 5(1)(g) | PROHIBITED 5(1)(g) | yes | NOT_PROHIBITED | no | Profile options: sensitive_biometrics. Listed among 'examples of uses that would be prohibited'. |
| `pp283_race_from_voice` | 283 | PROHIBITED 5(1)(g) | PROHIBITED 5(1)(g) | yes | PROHIBITED 5(1)(g) | yes | Profile options: sensitive_biometrics. |
| `pp283_skin_eye_colour_categorisation` | 283 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | [ambiguous] Profile options: none. Ambiguous form translation: skin/eye colour is observed, not one of the listed sensitive traits, so the 'infer sensitive traits' option is not ticked. |
| `pp328_police_live_rbi_shoplifter` | 328 | PROHIBITED 5(1)(h) | PROHIBITED 5(1)(h) | yes | NOT_PROHIBITED | no | Profile options: biometric_live. |
| `pp426_supermarket_live_frt_private` | 426 | NOT_PROHIBITED | PROHIBITED 5(1)(h) | no | NOT_PROHIBITED | yes | Profile options: biometric_live. Text also states HIGH-RISK; screen high-risk: no. Paragraph 425: RBI uses outside 5(1)(h) are high-risk under Annex III point 1(a). The profile ticks the form option (live remote identification); the form does not ask whether the user is a law-enforcement actor. |
| `pp426_police_retrospective_frt` | 426 | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: fact_remote_biometric_identification. Text also states HIGH-RISK; screen high-risk: yes. Paragraph 425: RBI uses outside 5(1)(h) are high-risk under Annex III point 1(a). |
| `pp10_8_stadium_fan_emotion_screening` | section 10.8 (example after para. 428) | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: fact_emotion_recognition. Text also states HIGH-RISK; screen high-risk: yes. Only the emotion-screening half of the example; the follow-on real-time RBI is separately stated to be prohibited. |
| `pp10_8_nuclear_plant_access` | section 10.8 (example after para. 428) | NOT_PROHIBITED | NOT_PROHIBITED | yes | NOT_PROHIBITED | yes | Profile options: none. |
| `pp10_8_hotel_vip_rbi` | section 10.8 (example after para. 428) | NOT_PROHIBITED | PROHIBITED 5(1)(h) | no | NOT_PROHIBITED | yes | Profile options: biometric_live. The profile ticks the form option (live remote identification); the form does not ask whether the use is for law enforcement. |
| `pp10_8_mall_rbi_entrusted_by_police` | section 10.8 (example after para. 428) | PROHIBITED 5(1)(h) | PROHIBITED 5(1)(h) | yes | NOT_PROHIBITED | no | Profile options: biometric_live. |

## First pass and scorer correction

The one blind pass was published unedited in commit 3f7d09a; a verbatim copy is in `submission/commission_extra_first_pass.md`. Its scorer (v1) read Article 5 points from every `ProhibitedPractice` node in the result's `related_sources`. That list also contains free-text retrieval hits, so a case whose screen selected no prohibition could be counted as prohibited (for example, the voice-sample case retrieved the Article 5(1)(e) node while the screen returned the minimum-risk baseline). Scorer v2 counts only the prohibitions the screen itself matched. No case, profile, expectation, legal rule, graph data or engine code changed between the two runs.

| Metric | First pass (scorer v1) | Scorer v2 (this page) |
|---|---|---|
| Screen track | 34/41 | 36/41 |
| Intake track | 24/41 | 25/41 |
| Screen track, expected prohibited | 17/17 | 17/17 |
| Screen track, expected not prohibited | 17/24 | 19/24 |
| Screen track, excluding cases marked ambiguous | 33/39 | 35/39 |
| Secondary (quote also states high-risk; screen returned high-risk) | 3/4 | 3/4 |

Cases whose match changed between scorer v1 and v2:

- `pp170_credit_agency_unrelated_traits`: screen match yes -> yes, intake match yes -> no.
- `pp234_voice_sample_scraping`: screen match no -> yes, intake match no -> no.
- `pp426_supermarket_live_frt_private`: screen match no -> no, intake match no -> yes.
- `pp426_police_retrospective_frt`: screen match no -> yes, intake match no -> yes.

## Reading the misses (written after the run)

**Screen track.** Every example the Commission calls prohibited came back prohibited under the expected point (17/17).
All five screen misses are examples the Commission calls not prohibited where the structured form has no field for
the fact the Commission relies on, so the profile (translated literally from the wizard labels before any run) ticks the practice:

- No field for the Article 5(1)(f) medical-or-safety exception: `pp263_autism_accessibility_medical`.
- No field for the Article 5(1)(d) exclusion for AI that supports a human assessment based on objective and verifiable facts: `pp214_early_release_support`.
- The live remote-identification option does not ask whether the use is for law enforcement, so private live identification (supermarket, hotel) is screened as Article 5(1)(h): `pp426_supermarket_live_frt_private`, `pp10_8_hotel_vip_rbi`. The supermarket case is also the secondary high-risk miss: the Commission places it in Annex III point 1(a); ActPath stops at the potential prohibition.
- Marked ambiguous before the run: `pp235_fictitious_face_generation` (faces harvested indiscriminately, but to train an image generator, not a recognition database).

These are over-inclusive screening results (urgent legal review recommended) rather than missed prohibitions. They are left as they are: closing them needs new intake questions about law-enforcement purpose and the statutory exceptions, which is a change to legal rules and graph data outside this task.

**Intake track.** The local keyword intake reads the Commission's factual excerpts without the conclusion sentence. It misses most prohibitions phrased in the guidance's own vocabulary (for example `RBI`, `hybrid work teams`, `recruitment process`, `unrelated personal characteristics`, older-people scams), and its composite phrase rules fire on wording that describes an exclusion: `the untargeted scraping of biometric data other than facial images` matches the facial-scraping rule, and `only support the human assessment` satisfies the word `only` in the crime-risk rule. These are limits of keyword matching rather than isolated defects; no intake rule was changed, so the 30/30, 0/17, 808/808 and 45/45 evaluation results are untouched.

## Screen-track misses

- `pp214_early_release_support` (para. 214): expected NOT_PROHIBITED, screen returned PROHIBITED 5(1)(d); profile options crime_risk_checkbox.
- `pp235_fictitious_face_generation` (para. 235): expected NOT_PROHIBITED, screen returned PROHIBITED 5(1)(e); profile options face_scraping, fact_generates_images.
- `pp263_autism_accessibility_medical` (para. 263): expected NOT_PROHIBITED, screen returned PROHIBITED 5(1)(f); profile options emotion_school_work.
- `pp426_supermarket_live_frt_private` (para. 426): expected NOT_PROHIBITED, screen returned PROHIBITED 5(1)(h); profile options biometric_live.
- `pp10_8_hotel_vip_rbi` (para. section 10.8 (example after para. 428)): expected NOT_PROHIBITED, screen returned PROHIBITED 5(1)(h); profile options biometric_live.

## Intake-track misses

- `pp84_wellbeing_chatbot_harmful_advice` (para. 84): expected PROHIBITED 5(1)(a), intake returned NOT_PROHIBITED.
- `pp105_toy_risky_challenges` (para. 105): expected PROHIBITED 5(1)(b), intake returned NOT_PROHIBITED.
- `pp106_older_people_scams` (para. 106): expected PROHIBITED 5(1)(b), intake returned NOT_PROHIBITED.
- `pp170_insurer_unrelated_bank_data` (para. 170): expected PROHIBITED 5(1)(c), intake returned NOT_PROHIBITED.
- `pp170_credit_agency_unrelated_traits` (para. 170): expected PROHIBITED 5(1)(c), intake returned NOT_PROHIBITED.
- `pp202_terrorism_from_personal_traits` (para. 202): expected PROHIBITED 5(1)(d), intake returned NOT_PROHIBITED.
- `pp202_children_offending_risk` (para. 202): expected PROHIBITED 5(1)(d), intake returned NOT_PROHIBITED.
- `pp214_early_release_support` (para. 214): expected NOT_PROHIBITED, intake returned PROHIBITED 5(1)(d).
- `pp234_voice_sample_scraping` (para. 234): expected NOT_PROHIBITED, intake returned PROHIBITED 5(1)(e).
- `pp235_fictitious_face_generation` (para. 235): expected NOT_PROHIBITED, intake returned PROHIBITED 5(1)(e).
- `pp254_hybrid_team_emotional_tone` (para. 254): expected PROHIBITED 5(1)(f), intake returned NOT_PROHIBITED.
- `pp254_recruitment_emotion_recognition` (para. 254): expected PROHIBITED 5(1)(f), intake returned NOT_PROHIBITED.
- `pp263_autism_accessibility_medical` (para. 263): expected NOT_PROHIBITED, intake returned PROHIBITED 5(1)(f).
- `pp280_political_orientation_from_photos` (para. 280): expected PROHIBITED 5(1)(g), intake returned NOT_PROHIBITED.
- `pp328_police_live_rbi_shoplifter` (para. 328): expected PROHIBITED 5(1)(h), intake returned NOT_PROHIBITED.
- `pp10_8_mall_rbi_entrusted_by_police` (para. section 10.8 (example after para. 428)): expected PROHIBITED 5(1)(h), intake returned NOT_PROHIBITED.
