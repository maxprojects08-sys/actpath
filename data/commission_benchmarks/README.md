# Commission guidance examples in the ActPath graph

This directory records the official documents used for ten `CommissionGuidance` nodes in `data/ai_act.json`. The graph links each interpretive example to the statutory point or practice it discusses. It does not treat the guidance as binding law or use the examples as standalone classification rules.

## Source documents

| File | Official source | Status and use |
|---|---|---|
| `annex_i.pdf` | [Draft Commission guidelines on the classification of high-risk AI systems](https://digital-strategy.ec.europa.eu/en/library/draft-commission-guidelines-classification-high-risk-ai-systems), Annex I section | Published 19 May 2026 for consultation. Draft and non-binding. Used for the cumulative Article 6(1) criteria, a robot-cell safety-stop example (para. 45), and a connected-toy music recommender boundary (para. 47). |
| `annex_iii.pdf` | [Draft Commission guidelines on the classification of high-risk AI systems](https://digital-strategy.ec.europa.eu/en/library/draft-commission-guidelines-classification-high-risk-ai-systems), Annex III section | Published 19 May 2026 for consultation. Draft and non-binding. Used for job-application preparation vs. evaluative scoring (para. 253), emotion-recognition interaction with Article 5(1)(f) and Annex III point 1(c) (para. 121), and neutral election information vs. influence under point 8(b) (para. 446). Examples are indicative, not exhaustive. |
| `prohibited_practices.pdf` | [Commission guidelines on prohibited AI practices](https://digital-strategy.ec.europa.eu/en/library/commission-publishes-guidelines-prohibited-artificial-intelligence-ai-practices-defined-ai-act) | Commission interpretive guidance. Non-binding. Used only as an explanation of the Article 5(1)(c) social-scoring and 5(1)(d) individual crime-risk provisions; the Regulation text remains controlling. |

## Snapshot integrity

SHA-256 hashes of the checked-in source PDFs:

| File | SHA-256 |
|---|---|
| `annex_i.pdf` | `10F1302C9090D2BCFDB8EACD2B36FF7A09860FC7909F7C1C4B42CC3B9BED3B50` |
| `annex_iii.pdf` | `B1DF0FFB30310E126C7E060E03C9B5AAB97C0A2AB61A2F3E3E00EDE3655E2792` |
| `prohibited_practices.pdf` | `298BF8677884B333FAE6D5F84AAC947F45A59DFF6027CA038BA08615092FD82F` |

The source registry and citations are stored on each guidance node. Temporary PDF text extraction files under `_working/` are local research artifacts and are intentionally excluded from version control.

## Evaluation boundary

These examples are source-grounded reference material, not a second legal rules engine or an independent benchmark. The existing 30-case authored evaluation and 45-case rule-engine parity set remain unchanged. `tests/test_commission_guidance.py` checks that all ten guidance nodes retain their non-binding status and citation, connect to the intended statutory node, and are traversable in Relate.
