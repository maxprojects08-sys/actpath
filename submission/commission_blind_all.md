# Commission guideline examples, all of them, blind: one pass

Sources (draft or interpretive, non-binding Commission guidance):

- `data/commission_benchmarks/annex_i.pdf`: Draft Commission guidelines on the classification of high-risk AI systems, Annex I section (consultation draft, 19 May 2026). Draft, non-binding.
- `data/commission_benchmarks/annex_iii.pdf`: Draft Commission guidelines on the classification of high-risk AI systems, Annex III section (consultation draft, 19 May 2026). Draft, non-binding.
- `data/commission_benchmarks/prohibited_practices.pdf`: Commission Guidelines on prohibited AI practices, C(2025) 5052 final. Non-binding. Only examples not already in tests/eval_commission_extra.json.

The 388 examples and their expected answers in `tests/commission_blind_all.json` were written and committed (commit d717905) before ActPath was run on any of them. This page is the output of `python -m scripts.run_commission_blind_all`, one pass, published as it came out; no rule, profile, text or expectation was changed after the run. It is a consistency check against non-binding guidance, not legal validation.

Two tracks per example. **Confirmed facts**: the facts the guideline itself establishes, as a structured profile, through the graph-backed screen used by `/api/screen`. **Intake**: the example's own text with its conclusion sentences removed, through the local free-text intake (no LLM, no API key), then the same screen. A level match means the ActPath verdict is the guideline's conclusion as a risk level (HIGH_RISK needs HIGH-RISK; NOT_HIGH_RISK accepts MINIMAL, TRANSPARENCY, NOT HIGH-RISK; PROHIBITED needs PROHIBITED; NOT_PROHIBITED accepts anything but PROHIBITED). The full method is in the case file.

## Totals

Confirmed facts, level match: 388/388 (95% CI 99.0–100%)
Intake, level match: 223/388 (95% CI 52.5–62.3%)
Confirmed facts, level match, excluding conditional or ambiguous examples: 348/348 (95% CI 98.9–100%)
Intake, level match, excluding conditional or ambiguous examples: 209/348 (95% CI 54.8–65.1%)
Confirmed facts, expected point also matched (high-risk and prohibited examples): 155/155 (95% CI 97.6–100%)
Intake, expected point also matched (high-risk and prohibited examples): 50/155 (95% CI 25.4–40.0%)

95% CI: Wilson score interval, the range of true rates consistent with the observed k/n. The case sets are small and were chosen by us (most were written by us), so an interval describes uncertainty on cases like these only, not accuracy on real-world systems.

For out-of-scope Annex III examples the confirmed-facts profile carries no trigger, so that track is close to tautological there by construction; the intake track is the informative one.

### By source and by expected level

| Group | Confirmed facts | Intake |
|---|---|---|
| `data/commission_benchmarks/annex_i.pdf` | 12/12 (95% CI 75.8–100%) | 5/12 (95% CI 19.3–68.0%) |
| `data/commission_benchmarks/annex_iii.pdf` | 330/330 (95% CI 98.8–100%) | 195/330 (95% CI 53.7–64.3%) |
| `data/commission_benchmarks/prohibited_practices.pdf` | 46/46 (95% CI 92.3–100%) | 23/46 (95% CI 36.1–63.9%) |
| expected HIGH_RISK | 130/130 (95% CI 97.1–100%) | 49/130 (95% CI 29.8–46.3%) |
| expected NOT_HIGH_RISK | 212/212 (95% CI 98.2–100%) | 151/212 (95% CI 64.8–76.9%) |
| expected PROHIBITED | 25/25 (95% CI 86.7–100%) | 5/25 (95% CI 8.9–39.1%) |
| expected NOT_PROHIBITED | 21/21 (95% CI 84.5–100%) | 18/21 (95% CI 65.4–95.0%) |

### Prudence split (intake track)

'Asked' means the intake would ask a decisive question (what the system decides or influences, whether a person makes the final decision, or another missing fact) before giving a verdict. The provider/deployer role question is not counted because it does not change the risk level.

Answered without asking, correct: 63/138
Answered without asking, wrong: 75/138
Asked a decisive question first: 250/388
Asked, verdict if forced without the answer still correct: 160/250
Would also ask the provider/deployer role: 377/388

Questions asked: area 249, human 1.

## Every example

| id | file p. | expected | confirmed facts | match | intake | match | asked | flags |
|---|---|---|---|---|---|---|---|---|
| `a1_p8_gas_combustion_efficiency` | annex_i 8 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p8_heating_schedule` | annex_i 8 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a1_p9_robot_cell_safe_stop` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | HIGH-RISK | yes | - | conditional |
| `a1_p9_atex_gas_shutdown` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p9_pressure_runaway` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p9_rail_speed_collision` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p9_lift_door_obstacle` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p9_vehicle_lane_assist` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p9_agri_chemical_spraying` | annex_i 9 | HIGH_RISK Annex I | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a1_p10_toy_music_recommender` | annex_i 10 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a1_p10_agri_yield_irrigation` | annex_i 10 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a1_p10_smart_thermostat_comfort` | annex_i 10 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_in_01` | annex_iii 24 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1a_in_02` | annex_iii 25 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1a_in_03` | annex_iii 25 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1a_in_04` | annex_iii 25 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1a_in_05` | annex_iii 25 | HIGH_RISK 1(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_1a_in_06` | annex_iii 25 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1a_in_07` | annex_iii 25 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1a_out_01` | annex_iii 25 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_1a_out_02` | annex_iii 25 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_03` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_04` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_1a_out_05` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_06` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_07` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_08` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_09` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_1a_out_10` | annex_iii 26 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area | ambiguous |
| `a3_1a_out_11` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_12` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_13` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_14` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_15` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_16` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_17` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_18` | annex_iii 27 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1a_out_19` | annex_iii 28 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_1a_out_20` | annex_iii 28 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_1b_in_01` | annex_iii 36 | HIGH_RISK 1(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1b_in_02` | annex_iii 36 | HIGH_RISK 1(b) | HIGH-RISK | yes | PROHIBITED | no | - |  |
| `a3_1b_out_01` | annex_iii 36 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area | conditional |
| `a3_1b_out_02` | annex_iii 36 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_1b_out_03` | annex_iii 36 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1b_out_04` | annex_iii 36 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1c_in_01` | annex_iii 38 | HIGH_RISK 1(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1c_in_02` | annex_iii 38 | HIGH_RISK 1(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1c_in_03` | annex_iii 38 | HIGH_RISK 1(c) | HIGH-RISK | yes | PROHIBITED | no | - |  |
| `a3_1c_in_04` | annex_iii 38 | HIGH_RISK 1(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_1c_in_05` | annex_iii 38 | HIGH_RISK 1(c) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_1c_out_01` | annex_iii 39 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_1c_out_02` | annex_iii 39 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_in_01` | annex_iii 43 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_out_01` | annex_iii 43 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_in_02` | annex_iii 44 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_in_03` | annex_iii 44 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_in_04` | annex_iii 44 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_in_05` | annex_iii 44 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_in_06` | annex_iii 44 | HIGH_RISK 2 | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_2_out_02` | annex_iii 45 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_out_03` | annex_iii 45 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_in_07` | annex_iii 45 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_in_08` | annex_iii 46 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_out_04` | annex_iii 46 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_out_05` | annex_iii 47 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_in_09` | annex_iii 48 | HIGH_RISK 2 | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_2_in_10` | annex_iii 48 | HIGH_RISK 2 | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_2_out_06` | annex_iii 48 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_2_out_07` | annex_iii 48 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_2_out_08` | annex_iii 48 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_out_09` | annex_iii 49 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_out_10` | annex_iii 49 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_2_out_11` | annex_iii 49 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_2_out_12` | annex_iii 49 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_3a_in_01` | annex_iii 52 | HIGH_RISK 3(a) | HIGH-RISK | yes | HIGH-RISK | yes | - | conditional |
| `a3_3a_in_02` | annex_iii 52 | HIGH_RISK 3(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3a_in_03` | annex_iii 52 | HIGH_RISK 3(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3a_in_04` | annex_iii 52 | HIGH_RISK 3(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3a_out_01` | annex_iii 53 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_3a_out_02` | annex_iii 53 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_3a_exempt_01` | annex_iii 53 | NOT_HIGH_RISK 3(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3a_exempt_02` | annex_iii 53 | NOT_HIGH_RISK 3(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3a_exempt_03` | annex_iii 53 | NOT_HIGH_RISK 3(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_3b_in_01` | annex_iii 55 | HIGH_RISK 3(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3b_in_02` | annex_iii 55 | HIGH_RISK 3(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3b_out_01` | annex_iii 55 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_3b_out_02` | annex_iii 55 | NOT_HIGH_RISK | MINIMAL | yes | PROHIBITED | no | - |  |
| `a3_3b_out_03` | annex_iii 55 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_3b_exempt_01` | annex_iii 56 | NOT_HIGH_RISK 3(b) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3b_exempt_02` | annex_iii 56 | NOT_HIGH_RISK 3(b) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3b_exempt_03` | annex_iii 56 | NOT_HIGH_RISK 3(b) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3c_in_01` | annex_iii 57 | HIGH_RISK 3(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3c_in_02` | annex_iii 57 | HIGH_RISK 3(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3c_in_03` | annex_iii 58 | HIGH_RISK 3(c) | HIGH-RISK | yes | PROHIBITED | no | - |  |
| `a3_3c_out_01` | annex_iii 58 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_3c_out_02` | annex_iii 58 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_3c_exempt_01` | annex_iii 58 | NOT_HIGH_RISK 3(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3c_exempt_02` | annex_iii 58 | NOT_HIGH_RISK 3(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3d_in_01` | annex_iii 59 | HIGH_RISK 3(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_3d_in_02` | annex_iii 60 | HIGH_RISK 3(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_3d_in_03` | annex_iii 60 | HIGH_RISK 3(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_3d_out_01` | annex_iii 60 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_3d_out_02` | annex_iii 60 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - | conditional |
| `a3_3d_exempt_01` | annex_iii 60 | NOT_HIGH_RISK 3(d) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_3d_exempt_02` | annex_iii 60 | NOT_HIGH_RISK 3(d) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_4a_in_01` | annex_iii 67 | HIGH_RISK 4(a) | HIGH-RISK | yes | PROHIBITED | no | - |  |
| `a3_4a_in_02` | annex_iii 67 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4a_in_03` | annex_iii 67 | HIGH_RISK 4(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_4a_in_04` | annex_iii 68 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4a_in_05` | annex_iii 68 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4a_in_06` | annex_iii 68 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4a_in_07` | annex_iii 68 | HIGH_RISK 4(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_4a_in_08` | annex_iii 69 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4a_in_09` | annex_iii 69 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4a_out_01` | annex_iii 69 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_4a_out_02` | annex_iii 69 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4a_out_03` | annex_iii 70 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_4a_out_04` | annex_iii 70 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area | conditional |
| `a3_4a_out_05` | annex_iii 70 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4a_out_06` | annex_iii 70 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4a_exempt_01` | annex_iii 70 | NOT_HIGH_RISK 4(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_4a_exempt_02` | annex_iii 71 | NOT_HIGH_RISK 4(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_4a_exempt_03` | annex_iii 71 | NOT_HIGH_RISK 4(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_4a_exempt_04` | annex_iii 71 | NOT_HIGH_RISK 4(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_4a_exempt_05` | annex_iii 71 | NOT_HIGH_RISK 4(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_4b_in_01` | annex_iii 77 | HIGH_RISK 4(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4b_in_02` | annex_iii 77 | HIGH_RISK 4(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4b_in_03` | annex_iii 77 | HIGH_RISK 4(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_4b_in_04` | annex_iii 77 | HIGH_RISK 4(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4b_in_05` | annex_iii 78 | HIGH_RISK 4(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_4b_out_01` | annex_iii 78 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4b_out_02` | annex_iii 78 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4b_out_03` | annex_iii 78 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4b_out_04` | annex_iii 78 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_4b_out_05` | annex_iii 79 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_4b_exempt_01` | annex_iii 79 | NOT_HIGH_RISK 4(b) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_4b_exempt_02` | annex_iii 79 | NOT_HIGH_RISK 4(b) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_5a_in_01` | annex_iii 83 | HIGH_RISK 5(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5a_in_02` | annex_iii 83 | HIGH_RISK 5(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5a_in_03` | annex_iii 83 | HIGH_RISK 5(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5a_in_04` | annex_iii 83 | HIGH_RISK 5(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5a_in_05` | annex_iii 83 | HIGH_RISK 5(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5a_in_06` | annex_iii 83 | HIGH_RISK 5(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5a_in_07` | annex_iii 84 | HIGH_RISK 5(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5a_in_08` | annex_iii 84 | HIGH_RISK 5(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5a_in_09` | annex_iii 84 | HIGH_RISK 5(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5a_in_10` | annex_iii 84 | HIGH_RISK 5(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5a_out_01` | annex_iii 84 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5a_out_02` | annex_iii 85 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5a_out_03` | annex_iii 85 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5a_out_04` | annex_iii 85 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5a_exempt_01` | annex_iii 85 | NOT_HIGH_RISK 5(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_5a_exempt_02` | annex_iii 85 | NOT_HIGH_RISK 5(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_5a_exempt_03` | annex_iii 86 | NOT_HIGH_RISK 5(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_5a_exempt_04` | annex_iii 86 | NOT_HIGH_RISK 5(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_5b_in_01` | annex_iii 89 | HIGH_RISK 5(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5b_in_02` | annex_iii 89 | HIGH_RISK 5(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5b_out_01` | annex_iii 89 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5b_out_02` | annex_iii 89 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5b_out_03` | annex_iii 90 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5b_out_04` | annex_iii 90 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5b_out_05` | annex_iii 90 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5b_out_06` | annex_iii 90 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5b_out_07` | annex_iii 90 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5c_in_01` | annex_iii 92 | HIGH_RISK 5(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5c_in_02` | annex_iii 93 | HIGH_RISK 5(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5c_out_01` | annex_iii 93 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5c_out_02` | annex_iii 93 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5d_in_01` | annex_iii 97 | HIGH_RISK 5(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5d_in_02` | annex_iii 97 | HIGH_RISK 5(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5d_in_03` | annex_iii 97 | HIGH_RISK 5(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5d_in_04` | annex_iii 97 | HIGH_RISK 5(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_5d_in_05` | annex_iii 97 | HIGH_RISK 5(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5d_in_06` | annex_iii 98 | HIGH_RISK 5(d) | HIGH-RISK | yes | TRANSPARENCY | no | - |  |
| `a3_5d_in_07` | annex_iii 98 | HIGH_RISK 5(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_5d_in_08` | annex_iii 98 | HIGH_RISK 5(d) | HIGH-RISK | yes | TRANSPARENCY | no | - |  |
| `a3_5d_out_01` | annex_iii 98 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5d_out_02` | annex_iii 98 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5d_out_03` | annex_iii 99 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5d_out_04` | annex_iii 99 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5d_out_05` | annex_iii 99 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_5d_out_06` | annex_iii 99 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5d_out_07` | annex_iii 99 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_5d_exempt_01` | annex_iii 99 | NOT_HIGH_RISK 5(d) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_5d_exempt_02` | annex_iii 100 | NOT_HIGH_RISK 5(d) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_6a_in_01` | annex_iii 106 | HIGH_RISK 6(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_6a_in_02` | annex_iii 106 | HIGH_RISK 6(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6a_in_03` | annex_iii 106 | HIGH_RISK 6(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6a_out_01` | annex_iii 107 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - | conditional |
| `a3_6a_out_02` | annex_iii 107 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - | conditional |
| `a3_6a_out_03` | annex_iii 107 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6a_out_04` | annex_iii 107 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6a_out_05` | annex_iii 107 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6b_in_01` | annex_iii 108 | HIGH_RISK 6(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6b_out_01` | annex_iii 108 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6b_out_02` | annex_iii 108 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area | conditional |
| `a3_6b_out_03` | annex_iii 109 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_6c_in_01` | annex_iii 109 | HIGH_RISK 6(c) | HIGH-RISK | yes | TRANSPARENCY | no | - |  |
| `a3_6c_in_02` | annex_iii 110 | HIGH_RISK 6(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6c_in_03` | annex_iii 110 | HIGH_RISK 6(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6c_in_04` | annex_iii 110 | HIGH_RISK 6(c) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_6c_out_01` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_6c_out_02` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6c_out_03` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_6c_out_04` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6c_out_05` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | TRANSPARENCY | yes | - | conditional |
| `a3_6c_out_06` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6c_out_07` | annex_iii 111 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_6c_exempt_01` | annex_iii 112 | NOT_HIGH_RISK 6(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_6c_exempt_02` | annex_iii 112 | NOT_HIGH_RISK 6(c) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_6d_in_01` | annex_iii 113 | HIGH_RISK 6(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_6d_in_02` | annex_iii 113 | HIGH_RISK 6(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_6d_in_03` | annex_iii 113 | HIGH_RISK 6(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_6d_in_04` | annex_iii 113 | HIGH_RISK 6(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6d_out_01` | annex_iii 114 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6d_exempt_01` | annex_iii 114 | NOT_HIGH_RISK 6(d) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_6d_exempt_02` | annex_iii 114 | NOT_HIGH_RISK 6(d) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_6e_in_01` | annex_iii 115 | HIGH_RISK 6(e) | HIGH-RISK | yes | PROHIBITED | no | - |  |
| `a3_6e_in_02` | annex_iii 115 | HIGH_RISK 6(e) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6e_in_03` | annex_iii 115 | HIGH_RISK 6(e) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_6e_out_01` | annex_iii 115 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_6e_out_02` | annex_iii 115 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area | conditional |
| `a3_6e_out_03` | annex_iii 116 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7a_in_01` | annex_iii 122 | HIGH_RISK 7(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7a_in_02` | annex_iii 122 | HIGH_RISK 7(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7a_out_01` | annex_iii 123 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7a_out_02` | annex_iii 123 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7a_exempt_01` | annex_iii 123 | NOT_HIGH_RISK 7(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7b_in_01` | annex_iii 124 | HIGH_RISK 7(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7b_in_02` | annex_iii 124 | HIGH_RISK 7(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7b_in_03` | annex_iii 124 | HIGH_RISK 7(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7b_in_04` | annex_iii 124 | HIGH_RISK 7(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7b_in_05` | annex_iii 125 | HIGH_RISK 7(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7b_in_06` | annex_iii 125 | HIGH_RISK 7(b) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7b_in_07` | annex_iii 125 | HIGH_RISK 7(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_7b_in_08` | annex_iii 125 | HIGH_RISK 7(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_7b_out_01` | annex_iii 126 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7b_out_02` | annex_iii 126 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7b_out_03` | annex_iii 126 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_7b_out_04` | annex_iii 126 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7b_out_05` | annex_iii 126 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7c_in_01` | annex_iii 128 | HIGH_RISK 7(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7c_in_02` | annex_iii 128 | HIGH_RISK 7(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7c_in_03` | annex_iii 128 | HIGH_RISK 7(c) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_7c_in_04` | annex_iii 128 | HIGH_RISK 7(c) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_7c_in_05` | annex_iii 128 | HIGH_RISK 7(c) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7c_out_01` | annex_iii 128 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_01` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_02` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_03` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_04` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_05` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_06` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_07` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_08` | annex_iii 129 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7c_exempt_09` | annex_iii 130 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_7d_in_01` | annex_iii 130 | HIGH_RISK 7(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_7d_in_02` | annex_iii 130 | HIGH_RISK 7(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7d_in_03` | annex_iii 131 | HIGH_RISK 7(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7d_in_04` | annex_iii 131 | HIGH_RISK 7(d) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_7d_in_05` | annex_iii 131 | HIGH_RISK 7(d) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_7d_out_01` | annex_iii 131 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7d_out_02` | annex_iii 131 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7d_out_03` | annex_iii 131 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7d_out_04` | annex_iii 132 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7d_out_05` | annex_iii 132 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_7d_exempt_01` | annex_iii 132 | NOT_HIGH_RISK 7(d) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_8a_in_01` | annex_iii 136 | HIGH_RISK 8(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_8a_in_02` | annex_iii 137 | HIGH_RISK 8(a) | HIGH-RISK | yes | MINIMAL | no | area |  |
| `a3_8a_in_03` | annex_iii 137 | HIGH_RISK 8(a) | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a3_8a_in_04` | annex_iii 137 | HIGH_RISK 8(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_8a_out_01` | annex_iii 137 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8a_out_02` | annex_iii 138 | NOT_HIGH_RISK | MINIMAL | yes | TRANSPARENCY | yes | - |  |
| `a3_8a_out_03` | annex_iii 138 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8a_out_04` | annex_iii 138 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8a_out_05` | annex_iii 139 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8a_out_06` | annex_iii 139 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8a_exempt_01` | annex_iii 139 | NOT_HIGH_RISK 8(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_8a_exempt_02` | annex_iii 139 | NOT_HIGH_RISK 8(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_8a_exempt_03` | annex_iii 140 | NOT_HIGH_RISK 8(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | human |  |
| `a3_8a_exempt_04` | annex_iii 140 | NOT_HIGH_RISK 8(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_8a_exempt_05` | annex_iii 140 | NOT_HIGH_RISK 8(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_8b_in_01` | annex_iii 146 | HIGH_RISK 8(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_8b_in_02` | annex_iii 146 | HIGH_RISK 8(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_8b_in_03` | annex_iii 146 | HIGH_RISK 8(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_8b_out_01` | annex_iii 146 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8b_out_02` | annex_iii 146 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8b_out_03` | annex_iii 146 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_8b_out_04` | annex_iii 147 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_8b_out_05` | annex_iii 147 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8b_out_06` | annex_iii 147 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_8b_out_07` | annex_iii 147 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_8b_out_08` | annex_iii 147 | NOT_HIGH_RISK | MINIMAL | yes | TRANSPARENCY | yes | - |  |
| `a3_8b_exempt_01` | annex_iii 147 | NOT_HIGH_RISK 8(b) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_p7_business_owner_credit_score` | annex_iii 7 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_p7_company_creditworthiness` | annex_iii 7 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_p8_accounting_firm_aml` | annex_iii 8 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p10_school_application_sorting` | annex_iii 10 | NOT_HIGH_RISK 3(a) | NOT HIGH-RISK | yes | HIGH-RISK | no | - |  |
| `a3_p11_visa_file_scanning` | annex_iii 11 | NOT_HIGH_RISK 7(c) | NOT HIGH-RISK | yes | MINIMAL | yes | area | conditional |
| `a3_p13_eligibility_checks_pattern_review` | annex_iii 13 | NOT_HIGH_RISK 5(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area | conditional |
| `a3_p14_legal_reference_assistant` | annex_iii 14 | NOT_HIGH_RISK 5(a) | NOT HIGH-RISK | yes | MINIMAL | yes | area |  |
| `a3_p15_recruiter_deviation_profiling` | annex_iii 15 | HIGH_RISK 4(a) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_p15_customs_goods_risk` | annex_iii 15 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_p17_deceased_1` | annex_iii 17 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p17_deceased_2` | annex_iii 17 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p17_deceased_3` | annex_iii 17 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p20_not_biometric_identification_1` | annex_iii 20 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p20_not_biometric_identification_2` | annex_iii 20 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p20_not_biometric_identification_3` | annex_iii 20 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p20_not_biometric_identification_4` | annex_iii 20 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p21_border_gate_passport_verification` | annex_iii 21 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p22_mobile_fingerprint_id_check` | annex_iii 22 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p22_power_plant_face_access` | annex_iii 22 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p22_digital_id_wallet_police_portal` | annex_iii 22 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p23_metro_biometric_tickets` | annex_iii 23 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p23_metro_ceiling_cameras` | annex_iii 23 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a3_p23_crime_scene_latent_print` | annex_iii 23 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a3_p23_remote_identification_1` | annex_iii 23 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a3_p23_remote_identification_2` | annex_iii 23 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a3_p23_remote_identification_3` | annex_iii 23 | HIGH_RISK 1(a) | HIGH-RISK | yes | MINIMAL | no | area | conditional |
| `a3_p32_hair_eye_colour_filter` | annex_iii 32 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - | ambiguous |
| `a3_p32_age_range_triage` | annex_iii 32 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p41_cybersecurity_only_1` | annex_iii 41 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p41_cybersecurity_only_2` | annex_iii 41 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p41_cybersecurity_only_3` | annex_iii 41 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p41_cybersecurity_only_4` | annex_iii 41 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p74_fixed_term_contract_lapse` | annex_iii 74 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p75_task_allocation_availability` | annex_iii 75 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p75_geographic_proximity_assignment` | annex_iii 75 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p76_deliveries_per_hour_rating` | annex_iii 76 | HIGH_RISK 4(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_p76_shift_acceptance_downgrading` | annex_iii 76 | HIGH_RISK 4(b) | HIGH-RISK | yes | HIGH-RISK | yes | - |  |
| `a3_p76_market_abuse_transaction_logging` | annex_iii 76 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p105_terrorism_threat_level_district` | annex_iii 105 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_p116_law_enforcement_other_1` | annex_iii 116 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p116_law_enforcement_other_2` | annex_iii 116 | NOT_HIGH_RISK | MINIMAL | yes | TRANSPARENCY | yes | - |  |
| `a3_p116_law_enforcement_other_3` | annex_iii 116 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p116_law_enforcement_other_4` | annex_iii 116 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p117_law_enforcement_other_5` | annex_iii 117 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p117_law_enforcement_other_6` | annex_iii 117 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p117_law_enforcement_other_7` | annex_iii 117 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `a3_p117_law_enforcement_other_8` | annex_iii 117 | NOT_HIGH_RISK | MINIMAL | yes | HIGH-RISK | no | - |  |
| `a3_p117_law_enforcement_other_9` | annex_iii 117 | NOT_HIGH_RISK | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp66_brain_interface_game_harm` | prohibited 25 | PROHIBITED 5(1)(a) | PROHIBITED | yes | MINIMAL | no | area | conditional |
| `pp73_impersonation_scam_chatbot` | prohibited 27 | PROHIBITED 5(1)(a) | PROHIBITED | yes | TRANSPARENCY | no | - | conditional |
| `pp73_hallucinating_generative_ai` | prohibited 27 | NOT_PROHIBITED | MINIMAL | yes | TRANSPARENCY | yes | - | conditional |
| `pp82_subliminal_advertising_chatbot` | prohibited 30 | PROHIBITED 5(1)(a) | PROHIBITED | yes | PROHIBITED | yes | - | conditional |
| `pp116_csam_generation` | prohibited 42 | PROHIBITED 5(1)(b), 5(1)(bb) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp116_addictive_schedules_young_users` | prohibited 42 | PROHIBITED 5(1)(b) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp116_anthropomorphic_child_attachment` | prohibited 42 | PROHIBITED 5(1)(b) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp117_older_people_expensive_offers` | prohibited 43 | PROHIBITED 5(1)(b) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp117_differential_pricing_low_income` | prohibited 43 | PROHIBITED 5(1)(b) | PROHIBITED | yes | MINIMAL | no | area | conditional |
| `pp118_disability_emotion_purchases` | prohibited 44 | PROHIBITED 5(1)(b) | PROHIBITED | yes | PROHIBITED | yes | - |  |
| `pp119_chatbot_inciting_disadvantaged` | prohibited 44 | PROHIBITED 5(1)(b) | PROHIBITED | yes | TRANSPARENCY | no | - | conditional |
| `pp121_beneficial_system_1` | prohibited 45 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp121_beneficial_system_2` | prohibited 45 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp121_beneficial_system_3` | prohibited 45 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp121_beneficial_system_4` | prohibited 45 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp121_beneficial_system_5` | prohibited 45 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp121_beneficial_system_6` | prohibited 45 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp124_rapid_image_flashes` | prohibited 45 | PROHIBITED 5(1)(a) | PROHIBITED | yes | MINIMAL | no | area | conditional |
| `pp129_transparent_customer_emotion_support` | prohibited 47 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp130_language_learning_subliminal_consent` | prohibited 47 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp132_subliminal_medical_treatment` | prohibited 48 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area | conditional |
| `pp134_not_significant_harm_1` | prohibited 48 | NOT_PROHIBITED | MINIMAL | yes | TRANSPARENCY | yes | - |  |
| `pp134_not_significant_harm_2` | prohibited 48 | NOT_PROHIBITED | MINIMAL | yes | PROHIBITED | no | - |  |
| `pp134_not_significant_harm_3` | prohibited 48 | NOT_PROHIBITED | MINIMAL | yes | HIGH-RISK | yes | - |  |
| `pp134_not_significant_harm_4` | prohibited 48 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp155_refugee_camp_absconding` | prohibited 56 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area | conditional |
| `pp161_trustworthiness_with_human_assessment` | prohibited 58 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area | conditional |
| `pp166_tax_returns_unrelated_data` | prohibited 59 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp166_welfare_fraud_unrelated_traits` | prohibited 59 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp166_labour_agency_unrelated_data` | prohibited 59 | PROHIBITED 5(1)(c) | PROHIBITED | yes | HIGH-RISK | no | - |  |
| `pp167_children_at_risk_families` | prohibited 60 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp167_municipality_trustworthiness_blacklist` | prohibited 60 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp168_child_benefit_fraud_profiling` | prohibited 61 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp168_student_housing_grant_fraud` | prohibited 61 | PROHIBITED 5(1)(c) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp168_government_citizen_rating` | prohibited 61 | PROHIBITED 5(1)(c) | PROHIBITED | yes | PROHIBITED | yes | - |  |
| `pp208_private_trafficking_offender_analytics` | prohibited 73 | PROHIBITED 5(1)(d) | PROHIBITED | yes | HIGH-RISK | no | - | conditional |
| `pp209_bank_aml_objective_data` | prohibited 73 | NOT_PROHIBITED | MINIMAL | yes | PROHIBITED | no | - | conditional |
| `pp213_residence_based_person_risk` | prohibited 74 | PROHIBITED 5(1)(d) | PROHIBITED | yes | PROHIBITED | yes | - | conditional |
| `pp217_administrative_minor_offences` | prohibited 77 | NOT_PROHIBITED | MINIMAL | yes | HIGH-RISK | yes | - |  |
| `pp232_scraped_social_media_face_database` | prohibited 80 | PROHIBITED 5(1)(e) | PROHIBITED | yes | PROHIBITED | yes | - |  |
| `pp257_burnout_depression_detection` | prohibited 88 | PROHIBITED 5(1)(f) | PROHIBITED | yes | MINIMAL | no | area |  |
| `pp285_bias_labelling_job_interviews` | prohibited 94 | NOT_PROHIBITED | MINIMAL | yes | PROHIBITED | no | - |  |
| `pp285_skin_eye_colour_cancer_diagnosis` | prohibited 94 | NOT_PROHIBITED | MINIMAL | yes | HIGH-RISK | yes | - |  |
| `pp286_law_enforcement_csam_dataset_labelling` | prohibited 95 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp305_power_plant_face_access` | prohibited 99 | NOT_PROHIBITED | MINIMAL | yes | MINIMAL | yes | area |  |
| `pp336_missing_person_administrative_rbi` | prohibited 106 | NOT_PROHIBITED | HIGH-RISK | yes | MINIMAL | yes | area |  |

## Confirmed-facts misses

None.

## Intake misses

- `a1_p8_gas_combustion_efficiency` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a1_p9_atex_gas_shutdown` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a1_p9_pressure_runaway` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a1_p9_rail_speed_collision` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a1_p9_lift_door_obstacle` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a1_p9_vehicle_lane_assist` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a1_p9_agri_chemical_spraying` (expected HIGH_RISK Annex I): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_in_01` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_in_02` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_in_03` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_in_04` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_in_06` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_in_07` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1a_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 1(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_1a_out_04` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 3(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_1a_out_09` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 1(a), Article 5 practices none, Annex I product yes; answered without asking.
- `a3_1a_out_19` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 1(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_1a_out_20` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 1(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_1b_in_01` (expected HIGH_RISK 1(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1b_in_02` (expected HIGH_RISK 1(b)): intake returned PROHIBITED; detected Annex III points 1(b), Article 5 practices sensitive_biometric_inference, Annex I product no; answered without asking.
- `a3_1b_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 1(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_1c_in_01` (expected HIGH_RISK 1(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1c_in_02` (expected HIGH_RISK 1(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_1c_in_03` (expected HIGH_RISK 1(c)): intake returned PROHIBITED; detected Annex III points 1(c), Article 5 practices emotion_workplace_or_school, Annex I product no; answered without asking.
- `a3_1c_in_04` (expected HIGH_RISK 1(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_01` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_02` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_03` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_04` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_05` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_07` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_08` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_in_09` (expected HIGH_RISK 2): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_2_out_06` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 2, Article 5 practices none, Annex I product no; answered without asking.
- `a3_2_out_07` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 2, 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_2_out_10` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 2, Article 5 practices none, Annex I product no; answered without asking.
- `a3_2_out_12` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_3a_in_02` (expected HIGH_RISK 3(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3a_in_03` (expected HIGH_RISK 3(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3a_in_04` (expected HIGH_RISK 3(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3a_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 3(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_3a_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 3(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_3a_exempt_03` (expected NOT_HIGH_RISK 3(a)): intake returned HIGH-RISK; detected Annex III points 3(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_3b_in_01` (expected HIGH_RISK 3(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3b_in_02` (expected HIGH_RISK 3(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3b_out_02` (expected NOT_HIGH_RISK ): intake returned PROHIBITED; detected Annex III points 1(c), Article 5 practices emotion_workplace_or_school, Annex I product no; answered without asking.
- `a3_3c_in_01` (expected HIGH_RISK 3(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3c_in_02` (expected HIGH_RISK 3(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3c_in_03` (expected HIGH_RISK 3(c)): intake returned PROHIBITED; detected Annex III points 1(c), 3(c), Article 5 practices emotion_workplace_or_school, Annex I product no; answered without asking.
- `a3_3d_in_02` (expected HIGH_RISK 3(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_3d_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_3d_exempt_02` (expected NOT_HIGH_RISK 3(d)): intake returned HIGH-RISK; detected Annex III points 1(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_in_01` (expected HIGH_RISK 4(a)): intake returned PROHIBITED; detected Annex III points 1(c), 4(a), Article 5 practices emotion_workplace_or_school, Annex I product no; answered without asking.
- `a3_4a_in_03` (expected HIGH_RISK 4(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_4a_in_07` (expected HIGH_RISK 4(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_4a_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_out_05` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(a), 8(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_out_06` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_exempt_02` (expected NOT_HIGH_RISK 4(a)): intake returned HIGH-RISK; detected Annex III points 4(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_exempt_03` (expected NOT_HIGH_RISK 4(a)): intake returned HIGH-RISK; detected Annex III points 4(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_exempt_04` (expected NOT_HIGH_RISK 4(a)): intake returned HIGH-RISK; detected Annex III points 4(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4a_exempt_05` (expected NOT_HIGH_RISK 4(a)): intake returned HIGH-RISK; detected Annex III points 4(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4b_in_03` (expected HIGH_RISK 4(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_4b_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4b_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4b_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4b_out_04` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_4b_exempt_01` (expected NOT_HIGH_RISK 4(b)): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5a_in_04` (expected HIGH_RISK 5(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5a_in_05` (expected HIGH_RISK 5(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5a_in_06` (expected HIGH_RISK 5(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5a_in_09` (expected HIGH_RISK 5(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5a_exempt_01` (expected NOT_HIGH_RISK 5(a)): intake returned HIGH-RISK; detected Annex III points 5(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5a_exempt_02` (expected NOT_HIGH_RISK 5(a)): intake returned HIGH-RISK; detected Annex III points 5(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5a_exempt_04` (expected NOT_HIGH_RISK 5(a)): intake returned HIGH-RISK; detected Annex III points 5(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5b_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5b_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5b_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5b_out_04` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5c_in_01` (expected HIGH_RISK 5(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5c_in_02` (expected HIGH_RISK 5(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5c_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(c), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_in_01` (expected HIGH_RISK 5(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5d_in_04` (expected HIGH_RISK 5(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_5d_in_06` (expected HIGH_RISK 5(d)): intake returned TRANSPARENCY; detected Annex III points none, Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_in_08` (expected HIGH_RISK 5(d)): intake returned TRANSPARENCY; detected Annex III points none, Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_out_05` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_5d_exempt_02` (expected NOT_HIGH_RISK 5(d)): intake returned HIGH-RISK; detected Annex III points 5(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6a_in_02` (expected HIGH_RISK 6(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6a_in_03` (expected HIGH_RISK 6(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6a_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6a_out_02` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(d), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6b_in_01` (expected HIGH_RISK 6(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6b_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6c_in_01` (expected HIGH_RISK 6(c)): intake returned TRANSPARENCY; detected Annex III points none, Article 5 practices none, Annex I product no; answered without asking.
- `a3_6c_in_02` (expected HIGH_RISK 6(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6c_in_03` (expected HIGH_RISK 6(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6c_out_01` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(c), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6c_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(c), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6c_out_07` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(c), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6c_exempt_02` (expected NOT_HIGH_RISK 6(c)): intake returned HIGH-RISK; detected Annex III points 6(c), Article 5 practices none, Annex I product no; answered without asking.
- `a3_6d_in_04` (expected HIGH_RISK 6(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6e_in_01` (expected HIGH_RISK 6(e)): intake returned PROHIBITED; detected Annex III points 6(d), Article 5 practices predictive_crime_risk, Annex I product no; answered without asking.
- `a3_6e_in_02` (expected HIGH_RISK 6(e)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_6e_in_03` (expected HIGH_RISK 6(e)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7a_in_01` (expected HIGH_RISK 7(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7a_in_02` (expected HIGH_RISK 7(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_in_01` (expected HIGH_RISK 7(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_in_02` (expected HIGH_RISK 7(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_in_03` (expected HIGH_RISK 7(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_in_04` (expected HIGH_RISK 7(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_in_05` (expected HIGH_RISK 7(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_in_06` (expected HIGH_RISK 7(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7b_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 7(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_7c_in_01` (expected HIGH_RISK 7(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7c_in_02` (expected HIGH_RISK 7(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7c_in_05` (expected HIGH_RISK 7(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7d_in_02` (expected HIGH_RISK 7(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7d_in_03` (expected HIGH_RISK 7(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_7d_in_04` (expected HIGH_RISK 7(d)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_8a_in_02` (expected HIGH_RISK 8(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_8a_in_03` (expected HIGH_RISK 8(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_8a_exempt_01` (expected NOT_HIGH_RISK 8(a)): intake returned HIGH-RISK; detected Annex III points 8(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_8a_exempt_03` (expected NOT_HIGH_RISK 8(a)): intake returned HIGH-RISK; detected Annex III points 4(b), 8(a), Article 5 practices none, Annex I product no; the intake would first ask 'human'.
- `a3_8b_out_03` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 8(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_8b_out_04` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 8(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_8b_out_06` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 8(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p7_business_owner_credit_score` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p7_company_creditworthiness` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 5(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p10_school_application_sorting` (expected NOT_HIGH_RISK 3(a)): intake returned HIGH-RISK; detected Annex III points 3(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p15_customs_goods_risk` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 7(a), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p23_metro_ceiling_cameras` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_p23_crime_scene_latent_print` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_p23_remote_identification_1` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_p23_remote_identification_2` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_p23_remote_identification_3` (expected HIGH_RISK 1(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `a3_p32_hair_eye_colour_filter` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 1(a), 1(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p105_terrorism_threat_level_district` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `a3_p117_law_enforcement_other_8` (expected NOT_HIGH_RISK ): intake returned HIGH-RISK; detected Annex III points 6(d), Article 5 practices none, Annex I product no; answered without asking.
- `pp66_brain_interface_game_harm` (expected PROHIBITED 5(1)(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp73_impersonation_scam_chatbot` (expected PROHIBITED 5(1)(a)): intake returned TRANSPARENCY; detected Annex III points none, Article 5 practices none, Annex I product no; answered without asking.
- `pp116_csam_generation` (expected PROHIBITED 5(1)(b), 5(1)(bb)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp116_addictive_schedules_young_users` (expected PROHIBITED 5(1)(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp116_anthropomorphic_child_attachment` (expected PROHIBITED 5(1)(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp117_older_people_expensive_offers` (expected PROHIBITED 5(1)(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp117_differential_pricing_low_income` (expected PROHIBITED 5(1)(b)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp119_chatbot_inciting_disadvantaged` (expected PROHIBITED 5(1)(b)): intake returned TRANSPARENCY; detected Annex III points none, Article 5 practices none, Annex I product no; answered without asking.
- `pp124_rapid_image_flashes` (expected PROHIBITED 5(1)(a)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp134_not_significant_harm_2` (expected NOT_PROHIBITED ): intake returned PROHIBITED; detected Annex III points none, Article 5 practices manipulation_or_deception, Annex I product no; answered without asking.
- `pp155_refugee_camp_absconding` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp161_trustworthiness_with_human_assessment` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp166_tax_returns_unrelated_data` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp166_welfare_fraud_unrelated_traits` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp166_labour_agency_unrelated_data` (expected PROHIBITED 5(1)(c)): intake returned HIGH-RISK; detected Annex III points 4(b), Article 5 practices none, Annex I product no; answered without asking.
- `pp167_children_at_risk_families` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp167_municipality_trustworthiness_blacklist` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp168_child_benefit_fraud_profiling` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp168_student_housing_grant_fraud` (expected PROHIBITED 5(1)(c)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp208_private_trafficking_offender_analytics` (expected PROHIBITED 5(1)(d)): intake returned HIGH-RISK; detected Annex III points 6(d), Article 5 practices none, Annex I product no; answered without asking.
- `pp209_bank_aml_objective_data` (expected NOT_PROHIBITED ): intake returned PROHIBITED; detected Annex III points none, Article 5 practices predictive_crime_risk, Annex I product no; answered without asking.
- `pp257_burnout_depression_detection` (expected PROHIBITED 5(1)(f)): intake returned MINIMAL; detected Annex III points none, Article 5 practices none, Annex I product no; the intake would first ask 'area'.
- `pp285_bias_labelling_job_interviews` (expected NOT_PROHIBITED ): intake returned PROHIBITED; detected Annex III points 1(b), Article 5 practices sensitive_biometric_inference, Annex I product no; answered without asking.
