"""Capture checked-in API examples by calling the real FastAPI handlers."""

from __future__ import annotations

from datetime import date
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi.testclient import TestClient

from api.index import app

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "web" / "contract" / "examples"
DOCS = ROOT / "docs" / "API.md"


def _write_json(name: str, payload: Any) -> None:
    (EXAMPLES / f"{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _expect_json(client: TestClient, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
    response = client.request(method, url, **kwargs)
    if response.status_code != 200:
        raise RuntimeError(f"{method} {url} returned {response.status_code}: {response.text}")
    if not response.headers.get("content-type", "").startswith("application/json"):
        raise RuntimeError(f"{method} {url} did not return JSON")
    return response.json()


def generate() -> None:
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("ACTPATH_DATA_DIR", str(Path(os.getenv("TEMP", "/tmp")) / "actpath-api-examples"))
    today = date.today().isoformat()
    requests: dict[str, tuple[str, str, dict[str, Any] | None]] = {}
    with TestClient(app, raise_server_exceptions=False) as client:
        health = _expect_json(client, "GET", "/api/health")
        _write_json("health", health)
        requests["GET /api/health"] = ("GET", "/api/health", None)

        demos = _expect_json(client, "GET", "/api/demos")
        _write_json("demos", demos)
        requests["GET /api/demos"] = ("GET", "/api/demos", None)

        intake_request = {"description": "We use an AI that ranks job applicants"}
        intake = _expect_json(client, "POST", "/api/intake", json=intake_request)
        _write_json("intake-ranks-job-applicants", intake)
        requests["POST /api/intake"] = ("POST", "/api/intake", intake_request)

        recruitment_request = {"demo_id": "recruitment-screening", "as_of": today}
        recruitment = _expect_json(client, "POST", "/api/screen", json=recruitment_request)
        _write_json("recruitment-screening-today", recruitment)
        requests["POST /api/screen"] = ("POST", "/api/screen", recruitment_request)

        recruitment_december = _expect_json(client, "POST", "/api/screen", json={
            "demo_id": "recruitment-screening", "as_of": "2027-12-02",
        })
        _write_json("recruitment-screening-2027-12-02", recruitment_december)

        what_if_request = {"demo_id": "cv-formatting-tool", "changes": {"profiles_natural_persons": True}}
        what_if = _expect_json(client, "POST", "/api/what-if", json=what_if_request)
        _write_json("cv-formatting-profiling-off-to-on", what_if)
        requests["POST /api/what-if"] = ("POST", "/api/what-if", what_if_request)

        timeline_request = {"demo_id": "recruitment-screening"}
        timeline = _expect_json(client, "POST", "/api/timeline", json=timeline_request)
        _write_json("timeline-recruitment", timeline)
        requests["POST /api/timeline"] = ("POST", "/api/timeline", timeline_request)

        claim_id = recruitment["verdict"]["evidence"]["claim_id"]
        verify_path = f"/api/verify?claim_id={quote(claim_id, safe='')}"
        verify = _expect_json(client, "GET", verify_path)
        _write_json("verify-recruitment-verdict", verify)
        requests["GET /api/verify"] = ("GET", verify_path, None)

        benchmark = _expect_json(client, "GET", "/api/benchmark")
        _write_json("benchmark", benchmark)
        requests["GET /api/benchmark"] = ("GET", "/api/benchmark", None)

        checklist_path = "/api/checklist?demo_id=recruitment-screening&as_of=" + today
        checklist = client.get(checklist_path)
        if checklist.status_code != 200 or not checklist.text.startswith("# ActPath compliance checklist"):
            raise RuntimeError(f"GET {checklist_path} failed: {checklist.status_code} {checklist.text}")
        (EXAMPLES / "checklist-recruitment.md").write_text(checklist.text, encoding="utf-8")
        requests["GET /api/checklist"] = ("GET", checklist_path, None)

        explore_queries = _expect_json(client, "GET", "/api/explore/queries")
        _write_json("explore-queries", explore_queries)
        requests["GET /api/explore/queries"] = ("GET", "/api/explore/queries", None)
        first_query = explore_queries["queries"][0]
        explore_request = {"query_id": first_query["id"], "params": first_query["params"]}
        explore_run = _expect_json(client, "POST", "/api/explore/run", json=explore_request)
        _write_json("explore-run", explore_run)
        requests["POST /api/explore/run"] = ("POST", "/api/explore/run", explore_request)

        stats = _expect_json(client, "GET", "/api/graph/stats")
        _write_json("graph-stats", stats)
        requests["GET /api/graph/stats"] = ("GET", "/api/graph/stats", None)

    sections = [
        "# ActPath HTTP API",
        "",
        "Generated on " + today + " by sending requests to the real FastAPI app with Starlette TestClient. "
        "Full responses are checked in under [`web/contract/examples/`](../web/contract/examples/); JSON files "
        "are unmodified response bodies from the local read-only Relate graph.",
        "",
        "Install the standalone backend with `python -m pip install -r requirements-api.txt`. Run "
        "`uvicorn api.index:app --reload --port 8000`; OpenAPI is available at `/openapi.json`.",
        "",
        "Errors, including HTTP errors, request validation, and unexpected server errors, use JSON "
        "`{\"error\": {\"message\": \"…\"}, \"cypher_queries\": 0}`. Checklist success is Markdown text.",
    ]
    for endpoint, (method, url, body) in requests.items():
        stem = {
            "GET /api/health": "health",
            "GET /api/demos": "demos",
            "POST /api/intake": "intake-ranks-job-applicants",
            "POST /api/screen": "recruitment-screening-today",
            "POST /api/what-if": "cv-formatting-profiling-off-to-on",
            "POST /api/timeline": "timeline-recruitment",
            "GET /api/verify": "verify-recruitment-verdict",
            "GET /api/benchmark": "benchmark",
            "GET /api/checklist": "checklist-recruitment",
            "GET /api/explore/queries": "explore-queries",
            "POST /api/explore/run": "explore-run",
            "GET /api/graph/stats": "graph-stats",
        }[endpoint]
        request_text = f"{method} {url}"
        if body is not None:
            request_text += "\n\n" + json.dumps(body, ensure_ascii=False, indent=2)
        suffix = ".md" if stem.startswith("checklist-") else ".json"
        sections.extend([
            "",
            f"## `{endpoint}`",
            "",
            "Example request:",
            "",
            "```http\n" + request_text + "\n```",
            "",
            "Example response: [" + stem + suffix + "](../web/contract/examples/" + stem + suffix + ")",
        ])
    sections.extend([
        "",
        "Additional dated screening example: [Recruitment on 2 December 2027](../web/contract/examples/recruitment-screening-2027-12-02.json).",
        "",
        "The legal graph is copied to a writable temporary directory and queried read-only. `ACTPATH_DATA_DIR` "
        "selects the temporary copy directory. CORS reads comma-separated origins from `ACTPATH_CORS_ORIGINS`; "
        "the demo default is `*`.",
        "",
    ])
    DOCS.write_text("\n".join(sections), encoding="utf-8")
    print(f"Generated {len(requests)} real endpoint examples in {EXAMPLES.relative_to(ROOT)}")


if __name__ == "__main__":
    generate()
