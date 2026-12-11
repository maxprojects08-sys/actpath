# Evaluation results

Evaluation cases were authored by the ActPath project author.
The keyword baseline searches legal JSON text only; it has no graph traversal or date logic.
This script runs no LLM. Answers collected by hand from general-purpose models (tools off) are scored separately in `submission/llm_baseline.md`.

| System | Verdict correctness | Article assertions | Exact application date | Traps fallen | Claims with graph proof |
|---|---:|---:|---:|---:|---:|
| ActPath (Relate) | 100.0% (30/30) | 100.0% (30/30) | 100.0% (30/30) | 0/17 | 100.0% (808/808) |
| Keyword JSON baseline | 56.7% (17/30) | 13.3% (4/30) | 0.0% (0/30) | n/a | 0.0% (0/30) |

## Independent rule-engine parity

The pure-Python reference engine reads `data/ai_act.json` directly and does not import Relate or execute Cypher. It is compared with graph outputs on the 30 evaluation profiles and the 15 golden profiles.

Parity: 100.0% (45/45) across all verdict, article-set, and date comparisons.

| Case | Verdict | Exact articles | Exact date | Discrepancy details |
|---|---:|---:|---:|---|
| Recruitment shortlist | pass | pass | pass | none |
| School exam proctoring | pass | pass | pass | none |
| Consumer credit scoring | pass | pass | pass | none |
| Electoral microtargeting | pass | pass | pass | none |
| Emotion monitoring in school | pass | pass | pass | none |
| Third-party GPAI customer chatbot | pass | pass | pass | none |
| Public-interest deepfake generator | pass | pass | pass | none |
| Inbox spam filter | pass | pass | pass | none |
| Provider of a GPAI model | pass | pass | pass | none |
| Public-benefit eligibility system | pass | pass | pass | none |
| Procedural recruitment assistant | pass | pass | pass | none |
| Third-party model without Annex III use | pass | pass | pass | none |
| Private credit provider | pass | pass | pass | none |
| Art 6(3) narrow procedural exception | pass | pass | pass | none |
| Art 6(3) profiling override | pass | pass | pass | none |
| Original Annex III date as known before Omnibus | pass | pass | pass | none |
| Revised Annex III date known after Omnibus | pass | pass | pass | none |
| Downstream GPAI information right | pass | pass | pass | none |
| Public deployer registration | pass | pass | pass | none |
| Private deployer no public registration | pass | pass | pass | none |
| Border control point 2 exclusion | pass | pass | pass | none |
| Prohibited takes precedence over high-risk | pass | pass | pass | none |
| Transparency can coexist with high-risk | pass | pass | pass | none |
| Deployer does not inherit provider system duties | pass | pass | pass | none |
| Minimal risk is not a blank result | pass | pass | pass | none |
| Credit scoring is not workplace use | pass | pass | pass | none |
| Workplace recruitment Article 26(7) | pass | pass | pass | none |
| Election influence point 8(b) | pass | pass | pass | none |
| Annex I product date | pass | pass | pass | none |
| Synthetic content is Article 50 transparency | pass | pass | pass | none |
| Recruitment shortlist | pass | pass | pass | none |
| School exam proctoring | pass | pass | pass | none |
| Consumer credit scoring | pass | pass | pass | none |
| Electoral microtargeting | pass | pass | pass | none |
| Emotion monitoring in school | pass | pass | pass | none |
| Emotion monitoring at work | pass | pass | pass | none |
| Third-party GPAI customer chatbot | pass | pass | pass | none |
| Public-interest deepfake generator | pass | pass | pass | none |
| Inbox spam filter | pass | pass | pass | none |
| Provider of a GPAI model | pass | pass | pass | none |
| Downstream system using third-party GPAI | pass | pass | pass | none |
| Cross-context social scoring | pass | pass | pass | none |
| Real-time remote biometric identification | pass | pass | pass | none |
| Public-benefit eligibility system | pass | pass | pass | none |
| Procedural recruitment assistant with human decision | pass | pass | pass | none |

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
