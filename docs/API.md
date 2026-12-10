# ActPath HTTP API

Generated from actual calls to the current FastAPI handlers on 10 December 2026. Rebuild with `python -m scripts.generate_api_docs`. The counts and verdicts below were returned by the local Relate store; graph details are compacted for readability.

| Method and path | Purpose | Cypher count |
|---|---|---:|
| `GET /api/health` | Graph version and node/relationship totals | 1 |
| `GET /api/demos` | Prepared demo profiles, including Recruitment and CV formatting | 0 |
| `POST /api/intake` | Offline fact suggestions, hybrid Annex III matching scores and index provenance, and up to two questions | 2 |
| `POST /api/screen` | Audit a profile or `demo_id`, returning duties, dates, evidence, and provenance | 1 + audit query count |
| `POST /api/what-if` | Re-run the same audit with changed facts and return a graph diff | 1 + before/after audit query counts |
| `POST /api/timeline` | Return duty sets in force on requested schedule dates for a profile or `demo_id` | 1 + audit query count |
| `GET /api/verify` | Re-run one claim's parameterized Cypher on the read-only legal graph | 1 |
| `GET /api/benchmark` | Generated Commission scenario reproduction and evaluation metrics | 0 |
| `GET /api/checklist` | Markdown checklist with duties, EUR-Lex links, deadlines, and evidence paths | 1 + audit query count |
| `GET /api/explore/queries` | List named prepared read-only Cypher queries | 0 |
| `POST /api/explore/run` | Run one prepared query by ID with validated parameters | 1 |
| `GET /api/graph/stats` | Count graph labels and relationship types | 2 |

All responses include `cypher_queries`; errors return `{ "error": { "message": "…" }, "cypher_queries": 0 }`. Input validation errors are JSON with HTTP 422. Other invalid selections and unknown IDs return a friendly JSON error with HTTP 400. The Cypher console accepts only a prepared `query_id`; it never accepts arbitrary query text from the request.

`GET /api/demos` returns scenario identifiers with the shape `id`, `title`, `description`, `role`, and `profile`. `POST /api/intake` expects `{"description":"…"}` and returns hybrid Annex III candidates with vector and full-text scores, combined rank, and the index names queried; retrieval ranks candidate points while the graph-backed screening rules determine the risk verdict. `POST /api/screen`, `/api/what-if`, and `/api/timeline` accept either a profile or a demo ID. Screen and what-if accept an optional ISO `as_of` date. Each duty and the verdict carries re-run evidence: a compact claim ID, query name, Cypher, parameters, path node IDs, timing and verification status. `GET /api/verify?claim_id=…` executes that parameterized query again in read-only mode and returns the matching path. `GET /api/checklist?demo_id=…` returns a Markdown export; supply a URL-encoded JSON `profile` instead of `demo_id` to export a custom profile, with an optional ISO `as_of` date. Each checklist duty includes its Article, official EUR-Lex link, application date, evidence query name, and graph path node IDs. Each duty includes `in_force_on_as_of` and, when changed by the Digital Omnibus, `original_applies_from`. Timeline returns common reference dates plus every distinct duty start date and the duty IDs in force on each. A missing decisive fact returns `verdict: null` and `needs_more_fact` with the field, question, and answer options.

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
      "article": "Article 4(1)",
      "evidence": {
        "ms": 44.746,
        "query_name": "minimal_baseline",
        "verified": true
      },
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_title": "Help your staff understand the AI they use"
    },
    {
      "applies_from": "2027-12-02",
      "article": "Article 26(1)",
      "evidence": {
        "ms": 46.805,
        "query_name": "annex_iii_obligations",
        "verified": true
      },
      "id": "deployer_use_as_instructed",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_title": "Use the system as its instructions say"
    },
    {
      "applies_from": "2027-12-02",
      "article": "Article 26(2)",
      "evidence": {
        "ms": 46.805,
        "query_name": "annex_iii_obligations",
        "verified": true
      },
      "id": "deployer_human_oversight",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_title": "Put trained, empowered people in charge"
    },
    {
      "applies_from": "2027-12-02",
      "article": "Article 26(4)",
      "evidence": {
        "ms": 46.805,
        "query_name": "annex_iii_obligations",
        "verified": true
      },
      "id": "deployer_input_data",
      "in_force_on_as_of": false,
      "original_applies_from": "2026-08-02",
      "plain_title": "Check the data you feed the system"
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
  "query_count": 14,
  "verdict": {
    "colour_key": "orange",
    "evidence": {
      "ms": 43.589,
      "query_name": "profiling_override",
      "verified": true
    },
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
      "article": "Article 4(1)",
      "evidence": {
        "ms": 45.195,
        "query_name": "minimal_baseline",
        "verified": true
      },
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_title": "Help your staff understand the AI they use"
    },
    {
      "applies_from": "2027-12-02",
      "article": "Article 6(4)",
      "evidence": {
        "ms": 45.489,
        "query_name": "exception_follow_up",
        "verified": true
      },
      "id": "article_6_4_assessment_record",
      "in_force_on_as_of": false,
      "original_applies_from": null,
      "plain_title": "Write down why you exempted the system"
    },
    {
      "applies_from": "2027-12-02",
      "article": "Article 49(2)",
      "evidence": {
        "ms": 45.489,
        "query_name": "exception_follow_up",
        "verified": true
      },
      "id": "article_49_2_exception_registration",
      "in_force_on_as_of": false,
      "original_applies_from": null,
      "plain_title": "Register a system you decided is not high-risk"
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
  "query_count": 12,
  "verdict": {
    "colour_key": "green",
    "evidence": {
      "ms": 42.653,
      "query_name": "exception_classification",
      "verified": true
    },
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
        "article": "Article 4(1)",
        "evidence": {
          "ms": 41.984,
          "query_name": "minimal_baseline",
          "verified": true
        },
        "id": "ai_literacy",
        "in_force_on_as_of": true,
        "original_applies_from": null,
        "plain_title": "Help your staff understand the AI they use"
      },
      {
        "applies_from": "2027-12-02",
        "article": "Article 9",
        "evidence": {
          "ms": 46.565,
          "query_name": "annex_iii_obligations",
          "verified": true
        },
        "id": "risk_management",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_title": "Manage risks across the whole lifecycle"
      },
      {
        "applies_from": "2027-12-02",
        "article": "Article 10",
        "evidence": {
          "ms": 46.565,
          "query_name": "annex_iii_obligations",
          "verified": true
        },
        "id": "data_governance",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_title": "Control the data used to build and test"
      },
      {
        "applies_from": "2027-12-02",
        "article": "Article 11",
        "evidence": {
          "ms": 46.565,
          "query_name": "annex_iii_obligations",
          "verified": true
        },
        "id": "technical_documentation",
        "in_force_on_as_of": false,
        "original_applies_from": "2026-08-02",
        "plain_title": "Write and maintain the technical file"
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
    "query_count": 17,
    "verdict": {
      "colour_key": "orange",
      "evidence": {
        "ms": 44.179,
        "query_name": "exception_classification",
        "verified": false
      },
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
        "article": "Article 4(1)",
        "evidence": {
          "ms": 40.385,
          "query_name": "minimal_baseline",
          "verified": true
        },
        "id": "ai_literacy",
        "in_force_on_as_of": true,
        "original_applies_from": null,
        "plain_title": "Help your staff understand the AI they use"
      },
      {
        "applies_from": "2027-12-02",
        "article": "Article 6(4)",
        "evidence": {
          "ms": 40.479,
          "query_name": "exception_follow_up",
          "verified": true
        },
        "id": "article_6_4_assessment_record",
        "in_force_on_as_of": false,
        "original_applies_from": null,
        "plain_title": "Write down why you exempted the system"
      },
      {
        "applies_from": "2027-12-02",
        "article": "Article 49(2)",
        "evidence": {
          "ms": 40.479,
          "query_name": "exception_follow_up",
          "verified": true
        },
        "id": "article_49_2_exception_registration",
        "in_force_on_as_of": false,
        "original_applies_from": null,
        "plain_title": "Register a system you decided is not high-risk"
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
    "query_count": 12,
    "verdict": {
      "colour_key": "green",
      "evidence": {
        "ms": 41.266,
        "query_name": "exception_classification",
        "verified": true
      },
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
  "cypher_queries": 28,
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
      "article": "Article 4(1)",
      "evidence": {
        "ms": 43.189,
        "query_name": "minimal_baseline",
        "verified": true
      },
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_title": "Help your staff understand the AI they use"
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
  "query_count": 8,
  "verdict": {
    "colour_key": "red",
    "evidence": {
      "ms": 40.394,
      "query_name": "prohibited_practices",
      "verified": true
    },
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
      "article": "Article 4(1)",
      "evidence": {
        "ms": 41.593,
        "query_name": "minimal_baseline",
        "verified": true
      },
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_title": "Help your staff understand the AI they use"
    },
    {
      "applies_from": "2026-08-02",
      "article": "Article 50(2)",
      "evidence": {
        "ms": 40.647,
        "query_name": "transparency_obligations",
        "verified": true
      },
      "id": "synthetic_content_marking",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_title": "Mark AI-generated content so machines detect it"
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
  "query_count": 8,
  "verdict": {
    "colour_key": "yellow",
    "evidence": {
      "ms": 40.647,
      "query_name": "transparency_obligations",
      "verified": true
    },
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
      "article": "Article 4(1)",
      "evidence": {
        "ms": 42.965,
        "query_name": "minimal_baseline",
        "verified": true
      },
      "id": "ai_literacy",
      "in_force_on_as_of": true,
      "original_applies_from": null,
      "plain_title": "Help your staff understand the AI they use"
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
  "query_count": 4,
  "verdict": {
    "colour_key": "green",
    "evidence": {
      "ms": 42.965,
      "query_name": "minimal_baseline",
      "verified": true
    },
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
