# Official examples: one benchmark over every Commission example with a written-in-advance expectation

Every case is an example from the Commission's (draft or interpretive, non-binding) guidance whose expected answer was written and committed before ActPath was run on it. Output of `python -m scripts.run_official_examples`.

| Set | Cases | Expectations written | Commit | By |
|---|---|---|---|---|
| `scripts/run_commission_examples.py` | 10 | 2026-12-10 | 695427c | project owner (maxprojects08-sys) |
| `tests/eval_commission_extra.json` | 41 | 2026-12-11 | 5784c35 | Claude agent session |
| `tests/commission_blind_all.json` | 388 | 2026-12-11 | d717905 | Claude agent session |

The 388 new examples are read from their single published pass (`submission/commission_blind_all.json`); they are not rerun or tuned here. The 51 older examples are scored again with the same two tracks and rules (confirmed facts and intake, level match as defined in `tests/commission_blind_all.json`), so their numbers can differ from the older reports, which used other rules (Article 5 point match for the 41; a broad reading for the 10). For the 10 older scenarios the intake reads their authored one-line summary, not a verbatim excerpt.

The Commission guidelines on the AI system definition (C(2025) 924) are not in the repository, and their host (digital-strategy.ec.europa.eu) is refused by this environment's network proxy, so no definition examples are included.

## Totals

Cases: 439
Confirmed facts, level match: 433/439 (95% CI 97.1–99.4%)
Intake, level match: 253/439 (95% CI 53.0–62.2%)
Confirmed facts, level match, excluding conditional or ambiguous examples: 388/392 (95% CI 97.4–99.6%)
Intake, level match, excluding conditional or ambiguous examples: 235/392 (95% CI 55.0–64.7%)

95% CI: Wilson score interval, the range of true rates consistent with the observed k/n. The case sets are small and were chosen by us (most were written by us), so an interval describes uncertainty on cases like these only, not accuracy on real-world systems.

| Set | Confirmed facts | Intake |
|---|---|---|
| `commission_examples` | 9/10 (95% CI 59.6–98.2%) | 5/10 (95% CI 23.7–76.3%) |
| `commission_extra` | 36/41 (95% CI 74.5–94.7%) | 25/41 (95% CI 45.7–74.3%) |
| `commission_blind_all` | 388/388 (95% CI 99.0–100%) | 223/388 (95% CI 52.5–62.3%) |

### Prudence split (intake track)

Answered without asking, correct: 76/166
Answered without asking, wrong: 90/166
Asked a decisive question first: 273/439
Asked, verdict if forced without the answer still correct: 177/273

## Known overlaps between sets

- `guidance_annex_i_robot_safety_stop` and `a1_p9_robot_cell_safe_stop`: different expectations: NOT_HIGH_RISK (para. 45 does not establish third-party conformity assessment) vs HIGH_RISK, conditional (safety component).
- `guidance_annex_i_connected_toy_recommendation` and `a1_p10_toy_music_recommender`: same expectation.

## Misses of the 51 older examples under the unified rules

- `guidance_annex_i_robot_safety_stop` (expected NOT_HIGH_RISK): confirmed facts MINIMAL, intake HIGH-RISK.
- `guidance_annex_iii_cv_format_conversion` (expected NOT_HIGH_RISK): confirmed facts HIGH-RISK, intake HIGH-RISK.
- `guidance_annex_iii_emotion_high_risk` (expected HIGH_RISK): confirmed facts HIGH-RISK, intake PROHIBITED.
- `guidance_annex_iii_election_neutral_information` (expected NOT_HIGH_RISK): confirmed facts MINIMAL, intake HIGH-RISK.
- `guidance_prohibited_social_scoring` (expected PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.
- `pp84_wellbeing_chatbot_harmful_advice` (expected PROHIBITED): confirmed facts PROHIBITED, intake TRANSPARENCY.
- `pp105_toy_risky_challenges` (expected PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.
- `pp106_older_people_scams` (expected PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.
- `pp170_insurer_unrelated_bank_data` (expected PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp170_credit_agency_unrelated_traits` (expected PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp202_terrorism_from_personal_traits` (expected PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp202_children_offending_risk` (expected PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp214_early_release_support` (expected NOT_PROHIBITED): confirmed facts PROHIBITED, intake PROHIBITED.
- `pp234_voice_sample_scraping` (expected NOT_PROHIBITED): confirmed facts MINIMAL, intake PROHIBITED.
- `pp235_fictitious_face_generation` (expected NOT_PROHIBITED): confirmed facts PROHIBITED, intake PROHIBITED.
- `pp254_hybrid_team_emotional_tone` (expected PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.
- `pp254_recruitment_emotion_recognition` (expected PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp263_autism_accessibility_medical` (expected NOT_PROHIBITED): confirmed facts PROHIBITED, intake PROHIBITED.
- `pp280_political_orientation_from_photos` (expected PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.
- `pp328_police_live_rbi_shoplifter` (expected PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp426_supermarket_live_frt_private` (expected NOT_PROHIBITED): confirmed facts PROHIBITED, intake HIGH-RISK.
- `pp10_8_hotel_vip_rbi` (expected NOT_PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.
- `pp10_8_mall_rbi_entrusted_by_police` (expected PROHIBITED): confirmed facts PROHIBITED, intake MINIMAL, asks 'area'.

Misses of the 388 new examples, each with its reason, are listed in `submission/commission_blind_all.md`.
