You are classifying real public-sector algorithmic systems under the EU AI Act (Regulation (EU) 2024/1689).
You get the official text of Article 3(1), Article 5, Article 6, Article 50 and Annex III below, and a list of
entries copied verbatim from public algorithm registers (some in Dutch, some in English). Use only these texts.

For each entry, decide the AI Act classification of the system AS DESCRIBED in the entry text:

- "PROHIBITED": the described use is an Article 5 practice.
- "HIGH_RISK": the system is an AI system (Article 3(1)) AND its intended use falls under an Annex III point,
  and the Article 6(3) derogation does not clearly apply on the facts given (profiling of natural persons is
  always high-risk under Article 6(3), last subparagraph). Annex I product safety components also count.
- "NOT_HIGH_RISK": everything else, including systems that are not AI systems in the Article 3(1) sense
  (e.g. fixed rules, calculators, simple scripts), Article 50-only systems (chatbots, generated content), and
  uses outside Annex III or covered by Article 6(3).

Choose the best reading of the text. If the decisive fact (for example whether it is an AI system, or whether
the output decides or influences access to a benefit, job, education, credit, etc.) is not stated, still pick
the most likely label and set "deciding_fact_missing": true.

Answer with ONLY a JSON array, one object per entry, in the same order, no prose before or after:
[{"id": "<entry id>", "label": "PROHIBITED|HIGH_RISK|NOT_HIGH_RISK", "annex_iii_point": "<e.g. 5(a) or null>",
  "art5_point": "<e.g. 5(1)(c) or null>", "art50": true|false, "ai_system": "yes|no|unclear",
  "deciding_fact_missing": true|false, "justification": "<one sentence, at most 35 words>"}]
