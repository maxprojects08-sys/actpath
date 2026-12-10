"""Generate concise API examples from the actual FastAPI request handlers."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
from typing import Any

from actpath.api_models import AuditProfilePayload, ScreenRequest, WhatIfRequest
from api.index import DEMO_BY_ID, demos, screen, what_if

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "API.md"
SAMPLE_DAY = date(2026, 12, 10)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def _profile(demo_id: str) -> AuditProfilePayload:
    raw = dict(DEMO_BY_ID[demo_id]["profile"])
    raw["as_of_date"] = SAMPLE_DAY
    raw["as_known_on"] = SAMPLE_DAY
    return AuditProfilePayload.model_validate(raw)


def _compact_screen(result: Any) -> dict[str, Any]:
    data = result.model_dump(mode="json", by_alias=True)
    def compact_evidence(evidence: dict[str, Any] | None) -> dict[str, Any] | None:
        if evidence is None:
            return None
        return {key: evidence[key] for key in ("query_name", "verified", "ms")}

    verdict = data["verdict"]
    if verdict:
        verdict["evidence"] = compact_evidence(verdict.get("evidence"))
    duties = []
    for duty in data["duties"][:4]:
        duties.append({
            key: duty[key]
            for key in ("id", "plain_title", "article", "applies_from", "original_applies_from", "in_force_on_as_of")
        } | {"evidence": compact_evidence(duty.get("evidence"))})
    return {
        "verdict": verdict,
        "needs_more_fact": data["needs_more_fact"],
        "duties": duties,
        "duties_by_deadline": data["duties_by_deadline"],
        "omnibus_changes": data["omnibus_changes"],
        "evidence_graph": {
            "main_chain": {"nodes": len(data["evidence_graph"]["main_chain"]["nodes"]),
                            "edges": len(data["evidence_graph"]["main_chain"]["edges"])},
            "full": {"nodes": len(data["evidence_graph"]["full"]["nodes"]),
                     "edges": len(data["evidence_graph"]["full"]["edges"])},
        },
        "query_count": data["cypher_queries"],
        "graph_version": data["meta"]["graph_version"],
    }


def document() -> str:
    demo_list = demos().model_dump(mode="json", by_alias=True)
    examples = {
        "Recruitment": _compact_screen(screen(ScreenRequest(demo_id="recruitment-screening"))),
        "CV formatting before": _compact_screen(screen(ScreenRequest(demo_id="cv-formatting-tool"))),
        "CV formatting what-if": what_if(WhatIfRequest(
            demo_id="cv-formatting-tool", changes={"profiles_natural_persons": True},
        )).model_dump(mode="json", by_alias=True),
        "Prohibited school emotion recognition": _compact_screen(
            screen(ScreenRequest(demo_id="school-exam-emotion-monitoring"))
        ),
        "Transparency deepfake": _compact_screen(
            screen(ScreenRequest(demo_id="deepfake-generator-for-public-interest-content"))
        ),
        "Minimal spam filter": _compact_screen(screen(ScreenRequest(demo_id="spam-filter"))),
    }
    # Keep the what-if example compact while retaining real, computed deltas and graph changes.
    whatif = examples["CV formatting what-if"]
    examples["CV formatting what-if"] = {
        "before": _compact_screen(screen(ScreenRequest(demo_id="cv-formatting-tool"))),
        "after": _compact_screen(screen(ScreenRequest(profile=_profile("cv-formatting-tool").model_copy(
            update={"profiles_natural_persons": True}
        )))),
        "delta": whatif["delta"],
        "diff_graph_status_counts": {
            status: sum(1 for node in whatif["diff_graph"]["nodes"] if node["status"] == status)
            for status in ("added", "removed", "unchanged")
        },
        "cypher_queries": whatif["cypher_queries"],
    }
    endpoint_table = """| Method and path | Purpose | Cypher count |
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
"""
    sections = ["# ActPath HTTP API", "\nGenerated from actual calls to the current FastAPI handlers on 10 December 2026. Rebuild with `python -m scripts.generate_api_docs`. The counts and verdicts below were returned by the local Relate store; graph details are compacted for readability.\n", endpoint_table,
                "## Demo catalog response", "\nRequest: `GET /api/demos`\n\n```json\n" + _json({"demo_count": len(demo_list["demos"]), "demo_ids": [item["id"] for item in demo_list["demos"]], "cypher_queries": demo_list["cypher_queries"]}) + "\n```\n",
                "## Real screening and what-if examples"]
    for title, example in examples.items():
        sections.extend([f"### {title}", "\nRequest: `POST /api/screen` or `/api/what-if` with the matching `demo_id`. The CV what-if sets `profiles_natural_persons` to `true`.\n\n```json\n" + _json(example) + "\n```\n"])
    sections.append("## Local development\n\nInstall the standalone backend dependencies with `python -m pip install -r requirements-api.txt`, then run `uvicorn api.index:app --reload --port 8000`. Open `http://127.0.0.1:8000/docs` for the live OpenAPI UI. The contract is exported to `web/contract/openapi.json` with `python -m scripts.export_openapi`.\n")
    return "\n".join(sections)


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(document(), encoding="utf-8")
    print(f"Generated {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
