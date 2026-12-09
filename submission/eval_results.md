# Evaluation results

Evaluation cases were authored by the ActPath project author.
The keyword baseline searches legal JSON text only; it has no graph traversal or date logic.
No external LLM baseline was run because it requires an API key and explicit consent.

| System | Verdict correctness | Article assertions | Exact application date | Traps fallen | Claims with graph proof |
|---|---:|---:|---:|---:|---:|
| ActPath (Relate) | 100.0% (30/30) | 100.0% (30/30) | 100.0% (30/30) | 0/17 | 100.0% (922/922) |
| Keyword JSON baseline | 40.0% (12/30) | 30.0% (9/30) | 0.0% (0/30) | n/a | 0.0% (0/30) |

## Per-case ActPath checks

| Case | Verdict | Article assertions | Date | Graph proof gaps | Trap |
|---|---:|---:|---:|---:|---:|
| Recruitment shortlist | pass | pass | pass | none | — |
| School exam proctoring | pass | pass | pass | none | — |
| Consumer credit scoring | pass | pass | pass | none | — |
| Electoral microtargeting | pass | pass | pass | none | — |
| Emotion monitoring in school | pass | pass | pass | none | — |
| Third-party GPAI customer chatbot | pass | pass | pass | none | — |
| Public-interest deepfake generator | pass | pass | pass | none | — |
| Inbox spam filter | pass | pass | pass | none | — |
| Provider of a GPAI model | pass | pass | pass | none | — |
| Public-benefit eligibility system | pass | pass | pass | none | — |
| Procedural recruitment assistant | pass | pass | pass | none | — |
| Third-party model without Annex III use | pass | pass | pass | none | — |
| Private credit provider | pass | pass | pass | none | — |
| Art 6(3) narrow procedural exception | pass | pass | pass | none | — |
| Art 6(3) profiling override | pass | pass | pass | none | — |
| Original Annex III date as known before Omnibus | pass | pass | pass | none | — |
| Revised Annex III date known after Omnibus | pass | pass | pass | none | — |
| Downstream GPAI information right | pass | pass | pass | none | — |
| Public deployer registration | pass | pass | pass | none | — |
| Private deployer no public registration | pass | pass | pass | none | — |
| Border control point 2 exclusion | pass | pass | pass | none | — |
| Prohibited takes precedence over high-risk | pass | pass | pass | none | — |
| Transparency can coexist with high-risk | pass | pass | pass | none | — |
| Deployer does not inherit provider system duties | pass | pass | pass | none | — |
| Minimal risk is not a blank result | pass | pass | pass | none | — |
| Credit scoring is not workplace use | pass | pass | pass | none | — |
| Workplace recruitment Article 26(7) | pass | pass | pass | none | — |
| Election influence point 8(b) | pass | pass | pass | none | — |
| Annex I product date | pass | pass | pass | none | — |
| Synthetic content is Article 50 transparency | pass | pass | pass | none | — |
