# ActPath HTTP API

Generated from actual calls to the current FastAPI handlers on 10 December 2026. Rebuild with `python -m scripts.generate_api_docs`. The counts and verdicts below were returned by the local Relate store; graph details are compacted for readability.

| Method and path | Purpose | Cypher count |
|---|---|---:|
| `GET /api/health` | Graph version and node/relationship totals | 1 |
| `GET /api/demos` | Prepared demo profiles, including Recruitment and CV formatting | 0 |
| `POST /api/intake` | Offline fact suggestions, nearest Annex III points, and up to two questions | 1 |
| `POST /api/screen` | Audit a profile or `demo_id`, returning duties, dates, evidence, and provenance | 1 + audit query count |
| `POST /api/what-if` | Re-run the same audit with changed facts and return a graph diff | 1 + before/after audit query counts |
| `POST /api/timeline` | Return duty sets in force on requested schedule dates for a profile or `demo_id` | 1 + audit query count |
| `GET /api/explore/queries` | List named prepared read-only Cypher queries | 0 |
| `POST /api/explore/run` | Run one prepared query by ID with validated parameters | 1 |
| `GET /api/graph/stats` | Count graph labels and relationship types | 2 |

All responses include `cypher_queries`; errors return `{ "error": { "message": "…" }, "cypher_queries": 0 }`. Input validation errors are JSON with HTTP 422. Other invalid selections and unknown IDs return a friendly JSON error with HTTP 400. The Cypher console accepts only a prepared `query_id`; it never accepts arbitrary query text from the request.

`GET /api/demos` returns scenario identifiers with the shape `id`, `title`, `description`, `role`, and `profile`. `POST /api/intake` expects `{"description":"…"}`. `POST /api/screen`, `/api/what-if`, and `/api/timeline` accept either a profile or a demo ID. Screen and what-if accept an optional ISO `as_of` date. Each duty includes `in_force_on_as_of` and, when changed by the Digital Omnibus, `original_applies_from`. Timeline returns common reference dates plus every distinct duty start date and the duty IDs in force on each. A missing decisive fact returns `verdict: null` and `needs_more_fact` with the field, question, and answer options.

The API reads a fingerprinted copy of `data/ai_act.rl` in a writable temp directory. Set `ACTPATH_DATA_DIR` to choose that directory. It does not expose saved audits, proposals, or the portfolio store. CORS allows `http://localhost:3000` and HTTPS subdomains of `vercel.app`.

## Demo catalog response

Request: `GET /api/demos`

```json
{
  "cypher_queries": 0,
  "demo_count": 11,
  "demo_ids": [
    "ambiguous-hiring-role",
    "recruitment-screening",
    "customer-support-chatbot",
    "biometric-policing-scenario",
    "school-exam-emotion-monitoring",
    "credit-scoring",
    "cv-formatting-tool",
    "deepfake-generator-for-public-interest-content",
    "electoral-microtargeting",
    "spam-filter",
    "general-purpose-ai-model-provider"
  ]
}
```

## Real screening and what-if examples
### Recruitment

Request: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.

```json
{
  "duties": [
    {
      "applies_from": "2025-02-02",
      "applies_from_all": [
        "2025-02-02"
      ],
      "article": "Article 4(1)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
      "plain_title": "Help your staff understand the AI they use",
      "role_id": "role_deployer",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 26(1)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_26",
      "id": "deployer_use_as_instructed",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_summary": "Use the high-risk AI system in line with the instructions supplied with it.",
      "plain_title": "Use the system as its instructions say",
      "role_id": "role_deployer",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 26(2)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_26",
      "id": "deployer_human_oversight",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_summary": "Give oversight to people who have the skills, training, authority and support needed to actually intervene.",
      "plain_title": "Put trained, empowered people in charge",
      "role_id": "role_deployer",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 26(4)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_26",
      "id": "deployer_input_data",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_summary": "Make sure input data fits and represents the intended use, as far as you control that data.",
      "plain_title": "Check the data you feed the system",
      "role_id": "role_deployer",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 26(5)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_26",
      "id": "deployer_monitoring_and_notice",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_summary": "Monitor how the system runs following its instructions, and tell the relevant parties about risks or serious incidents.",
      "plain_title": "Watch the system and report problems",
      "role_id": "role_deployer",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 26(6)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_26",
      "id": "deployer_log_retention",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_summary": "Keep the logs the system generates automatically, where you control them, for at least six months unless other law differs.",
      "plain_title": "Keep system logs at least six months",
      "role_id": "role_deployer",
      "verified": true
    }
  ],
  "duties_by_deadline": [
    {
      "countdown_days": -676,
      "date": "2025-02-02",
      "duty_ids": [
        "ai_literacy"
      ],
      "heading": "In force now",
      "status": "in_force"
    },
    {
      "countdown_days": 357,
      "date": "2027-12-02",
      "duty_ids": [
        "deployer_use_as_instructed",
        "deployer_human_oversight",
        "deployer_input_data",
        "deployer_monitoring_and_notice",
        "deployer_log_retention",
        "deployer_worker_notice",
        "deployer_affected_person_notice"
      ],
      "heading": "Starts in 357 days",
      "status": "upcoming"
    }
  ],
  "evidence_graph": {
    "full": {
      "edges": 43,
      "nodes": 24
    },
    "main_chain": {
      "edges": 42,
      "nodes": 23
    }
  },
  "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
  "needs_more_fact": null,
  "omnibus_changes": [
    {
      "current_date": "2027-12-02",
      "duty_id": "high_risk_annex_iii",
      "original_date": "2026-08-02"
    }
  ],
  "query_count": 9,
  "verdict": {
    "colour_key": "orange",
    "label": "HIGH-RISK",
    "legal_basis": [
      "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
      "Article 3(4)",
      "Article 4",
      "Article 4(1)",
      "Article 6(3)",
      "Article 6(3); GDPR Article 4(4)",
      "Article 26",
      "Article 26(1)",
      "Article 26(2)",
      "Article 26(4)",
      "Article 26(5)",
      "Article 26(6)",
      "Article 26(7)",
      "Article 26(11)",
      "Article 95",
      "Article 95(1)-(3)",
      "Article 113 and relevant provision",
      "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
      "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
      "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
      "Annex III",
      "Annex III, point 4(a)",
      "Articles 1(40) and 4",
      "Articles 4 and 95",
      "Articles 6(2), 113; Annex III"
    ],
    "plain_label": "Potential high-risk AI system — Article 6(2) and Annex III",
    "verified": true,
    "why": "The confirmed use matches a high-impact activity listed in Annex III."
  }
}
```

### CV formatting before

Request: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.

```json
{
  "duties": [
    {
      "applies_from": "2025-02-02",
      "applies_from_all": [
        "2025-02-02"
      ],
      "article": "Article 4(1)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
      "plain_title": "Help your staff understand the AI they use",
      "role_id": "role_provider",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 6(4)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_6",
      "id": "article_6_4_assessment_record",
      "in_force_on_as_of": false,
      "original_applies_from": null,
      "plain_summary": "Document your reasoning for treating the system as not high-risk before you sell it or first use it.",
      "plain_title": "Write down why you exempted the system",
      "role_id": "role_provider",
      "verified": true
    },
    {
      "applies_from": "2027-12-02",
      "applies_from_all": [
        "2027-12-02"
      ],
      "article": "Article 49(2)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_49",
      "id": "article_49_2_exception_registration",
      "in_force_on_as_of": false,
      "original_applies_from": null,
      "plain_summary": "Before selling or first using the system, register yourself and it, even though you decided it is not high-risk.",
      "plain_title": "Register a system you decided is not high-risk",
      "role_id": "role_provider",
      "verified": true
    }
  ],
  "duties_by_deadline": [
    {
      "countdown_days": -676,
      "date": "2025-02-02",
      "duty_ids": [
        "ai_literacy"
      ],
      "heading": "In force now",
      "status": "in_force"
    },
    {
      "countdown_days": 357,
      "date": "2027-12-02",
      "duty_ids": [
        "article_6_4_assessment_record",
        "article_49_2_exception_registration"
      ],
      "heading": "Starts in 357 days",
      "status": "upcoming"
    }
  ],
  "evidence_graph": {
    "full": {
      "edges": 23,
      "nodes": 21
    },
    "main_chain": {
      "edges": 22,
      "nodes": 20
    }
  },
  "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
  "needs_more_fact": null,
  "omnibus_changes": [],
  "query_count": 8,
  "verdict": {
    "colour_key": "green",
    "label": "NOT HIGH-RISK",
    "legal_basis": [
      "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
      "Article 3(3)",
      "Article 4",
      "Article 4(1)",
      "Article 6",
      "Annex III, point 4(a); Article 6(3)(d)",
      "Article 6(3)",
      "Article 6(3)(a)",
      "Article 6(3)(d)",
      "Article 6(3), first subparagraph",
      "Article 6(4)",
      "Article 49",
      "Article 49(2)",
      "Article 95",
      "Article 95(1)-(3)",
      "Article 113 and relevant provision",
      "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
      "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
      "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
      "Annex III",
      "Annex III, point 4(a)",
      "Articles 1(40) and 4",
      "Articles 4 and 95",
      "Articles 6(2), 113; Annex III"
    ],
    "plain_label": "Not high-risk under Article 6(3) — assessment must be documented (Art. 6(4)) and registered (Art. 49(2))",
    "verified": true,
    "why": "The confirmed facts meet the limited Article 6(3) exception conditions for the selected activity."
  }
}
```

### CV formatting what-if

Request: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.

```json
{
  "after": {
    "duties": [
      {
        "applies_from": "2025-02-02",
        "applies_from_all": [
          "2025-02-02"
        ],
        "article": "Article 4(1)",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
        "id": "ai_literacy",
        "in_force_on_as_of": true,
        "original_applies_from": null,
        "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
        "plain_title": "Help your staff understand the AI they use",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 9",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_9",
        "id": "risk_management",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_summary": "Set up, run, document and keep updating a risk management process for the system's entire life.",
        "plain_title": "Manage risks across the whole lifecycle",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 10",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_10",
        "id": "data_governance",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_summary": "Apply the required rules for managing data to the datasets used to train, validate and test the system.",
        "plain_title": "Control the data used to build and test",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 11",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_11",
        "id": "technical_documentation",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_summary": "Draw up and keep updated the technical documentation required to show how the high-risk system works and complies.",
        "plain_title": "Write and maintain the technical file",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 12",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_12",
        "id": "record_keeping",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_summary": "Design the system so it records events automatically, and keep the logs you control.",
        "plain_title": "Build in automatic logging of events",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 13",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_13",
        "id": "transparency_instructions",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_summary": "Supply the companies using your system with the information and instructions they need to understand and use it correctly.",
        "plain_title": "Give users clear instructions and information",
        "role_id": "role_provider",
        "verified": true
      }
    ],
    "duties_by_deadline": [
      {
        "countdown_days": -676,
        "date": "2025-02-02",
        "duty_ids": [
          "ai_literacy"
        ],
        "heading": "In force now",
        "status": "in_force"
      },
      {
        "countdown_days": 357,
        "date": "2027-12-02",
        "duty_ids": [
          "risk_management",
          "data_governance",
          "technical_documentation",
          "record_keeping",
          "transparency_instructions",
          "human_oversight",
          "accuracy_robustness_cybersecurity",
          "provider_obligations",
          "provider_quality_management",
          "provider_documentation_retention",
          "provider_logs_retention",
          "provider_corrective_action",
          "provider_authority_cooperation",
          "provider_conformity_assessment",
          "provider_eu_declaration",
          "provider_ce_marking",
          "provider_registration",
          "provider_post_market_monitoring",
          "provider_serious_incidents"
        ],
        "heading": "Starts in 357 days",
        "status": "upcoming"
      }
    ],
    "evidence_graph": {
      "full": {
        "edges": 100,
        "nodes": 56
      },
      "main_chain": {
        "edges": 99,
        "nodes": 55
      }
    },
    "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
    "needs_more_fact": null,
    "omnibus_changes": [
      {
        "current_date": "2027-12-02",
        "duty_id": "high_risk_annex_iii",
        "original_date": "2026-08-02"
      }
    ],
    "query_count": 11,
    "verdict": {
      "colour_key": "orange",
      "label": "HIGH-RISK",
      "legal_basis": [
        "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
        "Article 3(3)",
        "Article 4",
        "Article 4(1)",
        "Annex III, point 4(a); Article 6(3)(d)",
        "Article 6(3)",
        "Article 6(3)(a)",
        "Article 6(3)(d)",
        "Article 6(3), first subparagraph",
        "Article 6(3); GDPR Article 4(4)",
        "Article 9",
        "Article 10",
        "Article 11",
        "Article 12",
        "Article 13",
        "Article 14",
        "Article 15",
        "Article 16",
        "Article 17",
        "Article 18",
        "Article 19",
        "Article 20",
        "Article 21",
        "Article 43",
        "Article 47",
        "Article 48",
        "Article 49",
        "Article 72",
        "Article 73",
        "Article 95",
        "Article 95(1)-(3)",
        "Article 113 and relevant provision",
        "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
        "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
        "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
        "Annex III",
        "Annex III, point 4(a)",
        "Articles 1(40) and 4",
        "Articles 4 and 95",
        "Articles 6(2), 113; Annex III"
      ],
      "plain_label": "Potential high-risk AI system — Article 6(2) and Annex III",
      "verified": false,
      "why": "The confirmed use matches a high-impact activity listed in Annex III."
    }
  },
  "before": {
    "duties": [
      {
        "applies_from": "2025-02-02",
        "applies_from_all": [
          "2025-02-02"
        ],
        "article": "Article 4(1)",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
        "id": "ai_literacy",
        "in_force_on_as_of": true,
        "original_applies_from": null,
        "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
        "plain_title": "Help your staff understand the AI they use",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 6(4)",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_6",
        "id": "article_6_4_assessment_record",
        "in_force_on_as_of": false,
        "original_applies_from": null,
        "plain_summary": "Document your reasoning for treating the system as not high-risk before you sell it or first use it.",
        "plain_title": "Write down why you exempted the system",
        "role_id": "role_provider",
        "verified": true
      },
      {
        "applies_from": "2027-12-02",
        "applies_from_all": [
          "2027-12-02"
        ],
        "article": "Article 49(2)",
        "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_49",
        "id": "article_49_2_exception_registration",
        "in_force_on_as_of": false,
        "original_applies_from": null,
        "plain_summary": "Before selling or first using the system, register yourself and it, even though you decided it is not high-risk.",
        "plain_title": "Register a system you decided is not high-risk",
        "role_id": "role_provider",
        "verified": true
      }
    ],
    "duties_by_deadline": [
      {
        "countdown_days": -676,
        "date": "2025-02-02",
        "duty_ids": [
          "ai_literacy"
        ],
        "heading": "In force now",
        "status": "in_force"
      },
      {
        "countdown_days": 357,
        "date": "2027-12-02",
        "duty_ids": [
          "article_6_4_assessment_record",
          "article_49_2_exception_registration"
        ],
        "heading": "Starts in 357 days",
        "status": "upcoming"
      }
    ],
    "evidence_graph": {
      "full": {
        "edges": 23,
        "nodes": 21
      },
      "main_chain": {
        "edges": 22,
        "nodes": 20
      }
    },
    "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
    "needs_more_fact": null,
    "omnibus_changes": [],
    "query_count": 8,
    "verdict": {
      "colour_key": "green",
      "label": "NOT HIGH-RISK",
      "legal_basis": [
        "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
        "Article 3(3)",
        "Article 4",
        "Article 4(1)",
        "Article 6",
        "Annex III, point 4(a); Article 6(3)(d)",
        "Article 6(3)",
        "Article 6(3)(a)",
        "Article 6(3)(d)",
        "Article 6(3), first subparagraph",
        "Article 6(4)",
        "Article 49",
        "Article 49(2)",
        "Article 95",
        "Article 95(1)-(3)",
        "Article 113 and relevant provision",
        "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
        "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
        "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
        "Annex III",
        "Annex III, point 4(a)",
        "Articles 1(40) and 4",
        "Articles 4 and 95",
        "Articles 6(2), 113; Annex III"
      ],
      "plain_label": "Not high-risk under Article 6(3) — assessment must be documented (Art. 6(4)) and registered (Art. 49(2))",
      "verified": true,
      "why": "The confirmed facts meet the limited Article 6(3) exception conditions for the selected activity."
    }
  },
  "cypher_queries": 18,
  "delta": {
    "added_duties": [
      "accuracy_robustness_cybersecurity",
      "data_governance",
      "human_oversight",
      "provider_authority_cooperation",
      "provider_ce_marking",
      "provider_conformity_assessment",
      "provider_corrective_action",
      "provider_documentation_retention",
      "provider_eu_declaration",
      "provider_logs_retention",
      "provider_obligations",
      "provider_post_market_monitoring",
      "provider_quality_management",
      "provider_registration",
      "provider_serious_incidents",
      "record_keeping",
      "risk_management",
      "technical_documentation",
      "transparency_instructions"
    ],
    "removed_duties": [
      "article_49_2_exception_registration",
      "article_6_4_assessment_record"
    ],
    "verdict_changed": true
  },
  "diff_graph_status_counts": {
    "added": 38,
    "removed": 3,
    "unchanged": 18
  }
}
```

### Prohibited school emotion recognition

Request: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.

```json
{
  "duties": [
    {
      "applies_from": "2025-02-02",
      "applies_from_all": [
        "2025-02-02"
      ],
      "article": "Article 4(1)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
      "plain_title": "Help your staff understand the AI they use",
      "role_id": "role_provider",
      "verified": true
    }
  ],
  "duties_by_deadline": [
    {
      "countdown_days": -676,
      "date": "2025-02-02",
      "duty_ids": [
        "ai_literacy"
      ],
      "heading": "In force now",
      "status": "in_force"
    }
  ],
  "evidence_graph": {
    "full": {
      "edges": 9,
      "nodes": 11
    },
    "main_chain": {
      "edges": 9,
      "nodes": 11
    }
  },
  "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
  "needs_more_fact": null,
  "omnibus_changes": [],
  "query_count": 6,
  "verdict": {
    "colour_key": "red",
    "label": "PROHIBITED",
    "legal_basis": [
      "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
      "Article 3(3)",
      "Article 4",
      "Article 4(1)",
      "Article 5",
      "Article 5(1)(f)",
      "Article 5(1)(f); Annex III, point 1(c)",
      "Annex III, point 1(c); Article 6(3)",
      "Article 95",
      "Article 95(1)-(3)",
      "Article 113 and relevant provision",
      "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
      "Annex III, point 1(c)",
      "Annex III, point 3(d)",
      "Articles 4 and 95"
    ],
    "plain_label": "Potentially prohibited practice — Article 5",
    "verified": true,
    "why": "The confirmed facts match a practice that may be prohibited under Article 5."
  }
}
```

### Transparency deepfake

Request: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.

```json
{
  "duties": [
    {
      "applies_from": "2025-02-02",
      "applies_from_all": [
        "2025-02-02"
      ],
      "article": "Article 4(1)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
      "plain_title": "Help your staff understand the AI they use",
      "role_id": "role_provider",
      "verified": true
    },
    {
      "applies_from": "2026-08-02",
      "applies_from_all": [
        "2026-08-02"
      ],
      "article": "Article 50(2)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_50",
      "id": "synthetic_content_marking",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_summary": "Make the system's generated audio, images, video or text carry a machine-readable mark showing it is artificial, subject to exceptions.",
      "plain_title": "Mark AI-generated content so machines detect it",
      "role_id": "role_provider",
      "verified": true
    }
  ],
  "duties_by_deadline": [
    {
      "countdown_days": -676,
      "date": "2025-02-02",
      "duty_ids": [
        "ai_literacy"
      ],
      "heading": "In force now",
      "status": "in_force"
    },
    {
      "countdown_days": -130,
      "date": "2026-08-02",
      "duty_ids": [
        "synthetic_content_marking"
      ],
      "heading": "In force now",
      "status": "in_force"
    }
  ],
  "evidence_graph": {
    "full": {
      "edges": 10,
      "nodes": 11
    },
    "main_chain": {
      "edges": 10,
      "nodes": 11
    }
  },
  "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
  "needs_more_fact": null,
  "omnibus_changes": [],
  "query_count": 6,
  "verdict": {
    "colour_key": "yellow",
    "label": "TRANSPARENCY",
    "legal_basis": [
      "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
      "Article 3(3)",
      "Article 4",
      "Article 4(1)",
      "Article 27(1)",
      "Article 50",
      "Article 50(2)",
      "Article 50(4)",
      "Article 95",
      "Article 95(1)-(3)",
      "Article 111",
      "Article 111(3)",
      "Article 111(4)",
      "Article 111(4), as amended by Regulation (EU) 2026/1744",
      "Article 113 and relevant provision",
      "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
      "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
      "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
      "Articles 4 and 95"
    ],
    "plain_label": "Transparency duties selected — Article 50",
    "verified": true,
    "why": "The confirmed facts trigger one or more transparency duties under Article 50."
  }
}
```

### Minimal spam filter

Request: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.

```json
{
  "duties": [
    {
      "applies_from": "2025-02-02",
      "applies_from_all": [
        "2025-02-02"
      ],
      "article": "Article 4(1)",
      "eurlex_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727#art_4",
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_summary": "Take steps to build AI understanding in staff and anyone using AI for you, suited to their skills and situation.",
      "plain_title": "Help your staff understand the AI they use",
      "role_id": "role_provider",
      "verified": true
    }
  ],
  "duties_by_deadline": [
    {
      "countdown_days": -676,
      "date": "2025-02-02",
      "duty_ids": [
        "ai_literacy"
      ],
      "heading": "In force now",
      "status": "in_force"
    }
  ],
  "evidence_graph": {
    "full": {
      "edges": 7,
      "nodes": 8
    },
    "main_chain": {
      "edges": 7,
      "nodes": 8
    }
  },
  "graph_version": "2026-12-10-legal-audit-safe-fixes-v19",
  "needs_more_fact": null,
  "omnibus_changes": [],
  "query_count": 3,
  "verdict": {
    "colour_key": "green",
    "label": "MINIMAL",
    "legal_basis": [
      "Article 1(5) and Article 4, Regulation (EU) 2026/1744",
      "Article 3(3)",
      "Article 4",
      "Article 4(1)",
      "Article 5(1)(a)",
      "Article 50",
      "Article 95",
      "Article 95(1)-(3)",
      "Article 113 and relevant provision",
      "Article 113, third paragraph, point (c)(i), as amended by Regulation (EU) 2026/1744",
      "Original Article 113(3)(c): Article 6(1) and corresponding obligations applied from 2 August 2027",
      "Original Article 113(3)(c): Chapter III, Sections 1-3 applied from 2 August 2026",
      "Articles 4 and 95"
    ],
    "plain_label": "Minimum-risk screening baseline — no higher-risk trigger selected",
    "verified": true,
    "why": "No higher-risk trigger was selected from the supplied facts. Other Act requirements may still apply."
  }
}
```

## Local development

Install the standalone backend dependencies with `python -m pip install -r requirements-api.txt`, then run `uvicorn api.index:app --reload --port 8000`. Open `http://127.0.0.1:8000/docs` for the live OpenAPI UI. The contract is exported to `web/contract/openapi.json` with `python -m scripts.export_openapi`.
