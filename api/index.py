"""Read-only HTTP API for ActPath; Streamlit remains the local interface."""

from __future__ import annotations

from functools import lru_cache
from datetime import date
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from typing import Any

import relate
from fastapi import FastAPI, HTTPException, Query, Request
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.exceptions import RequestValidationError

from actpath.api_models import (
    IntegritySeal,
    AuditProfilePayload,
    BenchmarkMetric,
    BenchmarkResponse,
    DemosResponse,
    EvidenceGraphPart,
    ExploreQueriesResponse,
    ExploreRunRequest,
    ExploreRunResponse,
    GraphStatsResponse,
    HealthResponse,
    IntakeRequest,
    IntakeResponse,
    MissingFact,
    PointSuggestion,
    ScreenRequest,
    ScreenResponse,
    TimelineResponse,
    VerifyResponse,
    WhatIfRequest,
    WhatIfResponse,
)
from actpath.audit import run_audit
from actpath.db import cached_reads, read_connection
from actpath.demos import DEMOS
from actpath.evidence import decorate_screen, verify_claim
from actpath.explorer import run_read_only_query
from actpath.intake import apply_intent_matcher, needs_one_more_fact, suggest_analysis_facts
from actpath.retrieval import DEFAULT_DATABASE, annex_iii_match_provenance
from actpath.serialize import _evidence_graph, serialize_audit
from actpath.what_if import compare_what_if, run_rolled_back
from actpath.verify import verify_store
from scripts.build_graph import DEFAULT_SOURCE, load_graph_data, source_fingerprint


app = FastAPI(title="ActPath API", version="1.0.0", description="Read-only EU AI Act screening backed by Relate.")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
API_VERSION = app.version
API_RUNTIME_PATHS = (
    Path("data/ai_act.rl"),
    Path("data/ai_act.json"),
    Path("submission/eval_results.md"),
    Path("submission/commission_examples.md"),
)
BENCHMARK_REPORT_PATHS = (
    PROJECT_ROOT / "submission" / "eval_results.md",
    PROJECT_ROOT / "submission" / "commission_examples.md",
)


def configured_cors_origins(value: str | None = None) -> list[str]:
    """Parse the configured browser origins; the public demo is permissive by default."""
    raw = os.getenv("ACTPATH_CORS_ORIGINS", "*") if value is None else value
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["*"]


app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_cors_origins(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def cache_relate_reads_for_request(request: Request, call_next: Any) -> Any:
    """Share a serialized process-local Relate connection across API queries."""
    with cached_reads():
        return await call_next(request)


def _metric_from_ratio(value: str) -> BenchmarkMetric:
    match = re.search(r"(\d+)\s*/\s*(\d+)", value)
    if not match:
        raise ValueError(f"Expected a count/total value in benchmark data, got: {value!r}")
    count, total = int(match.group(1)), int(match.group(2))
    return BenchmarkMetric(
        count=count,
        total=total,
        percentage=round(100.0 * count / total, 1) if total else 0.0,
    )


def _benchmark_from_generated_files() -> BenchmarkResponse:
    evaluation_path, commission_path = BENCHMARK_REPORT_PATHS
    try:
        evaluation_text = evaluation_path.read_text(encoding="utf-8")
        commission_text = commission_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(
            status_code=503,
            detail="Benchmark reports are missing. Run scripts.run_eval and scripts.run_commission_examples first.",
        ) from exc

    evaluation_row = next(
        (line for line in evaluation_text.splitlines() if line.startswith("| ActPath (Relate) |")),
        None,
    )
    if evaluation_row is None:
        raise HTTPException(status_code=503, detail="Could not find the ActPath row in submission/eval_results.md.")
    cells = [cell.strip() for cell in evaluation_row.strip().strip("|").split("|")]
    if len(cells) < 6:
        raise HTTPException(status_code=503, detail="The ActPath evaluation row is incomplete.")
    parity_match = re.search(r"Parity:\s*[^\n]*?\((\d+)\s*/\s*(\d+)\)", evaluation_text)
    commission_match = re.search(r"^Reproduced:\s*(\d+)\s*/\s*(\d+)\s*$", commission_text, re.MULTILINE)
    if not parity_match or not commission_match:
        raise HTTPException(status_code=503, detail="A generated benchmark summary is missing its count/total value.")

    return BenchmarkResponse(
        commission_examples=_metric_from_ratio(f"{commission_match.group(1)}/{commission_match.group(2)}"),
        evaluation={
            "verdict_correctness": _metric_from_ratio(cells[1]),
            "article_assertions": _metric_from_ratio(cells[2]),
            "exact_application_dates": _metric_from_ratio(cells[3]),
            "traps_fallen": _metric_from_ratio(cells[4]),
            "graph_backed_claims": _metric_from_ratio(cells[5]),
            "independent_engine_parity": _metric_from_ratio(f"{parity_match.group(1)}/{parity_match.group(2)}"),
        },
        cypher_queries=0,
    )


def _article_database_fingerprint(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@lru_cache(maxsize=1)
def legal_graph_snapshot() -> tuple[Path, str]:
    """Cache a per-process fingerprint and a writable-temp copy of the legal store.

    The API never writes to the repository. Copying unconditionally also covers
    serverless deployments where the source tree is mounted read-only.
    """
    source = DEFAULT_DATABASE
    if not source.is_file():
        raise FileNotFoundError(f"Canonical Relate graph is missing: {source}")
    fingerprint = _article_database_fingerprint(source)
    configured = os.getenv("ACTPATH_DATA_DIR", "").strip()
    data_dir = Path(configured) if configured else Path(tempfile.gettempdir()) / "actpath-api"
    data_dir.mkdir(parents=True, exist_ok=True)
    snapshot = data_dir / f"ai_act-{fingerprint[:16]}.rl"
    if not snapshot.is_file():
        fd, temporary_name = tempfile.mkstemp(prefix=".ai_act-copy-", dir=data_dir)
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            shutil.copyfile(source, temporary)
            temporary.replace(snapshot)
        finally:
            temporary.unlink(missing_ok=True)
    return snapshot, fingerprint


class StoreIntegrityError(RuntimeError):
    """The Relate store being served does not match the committed legal graph source."""


@lru_cache(maxsize=4)
def _integrity_seal(database_name: str, fingerprint: str) -> dict[str, Any]:
    """Compare the served store with the committed source, once per immutable store snapshot.

    Relate builds are not byte-for-byte reproducible, so the committed reference is
    data/ai_act.json: the store seals its normalized SHA-256 and graph_version when it is built
    (scripts/verify_store.py checks the same pair). Optionally, ACTPATH_EXPECTED_STORE_SHA256 pins
    the exact store file of a deployment.
    """
    database = Path(database_name)
    with read_connection(database) as connection:
        row = connection.execute(
            "MATCH (law:Law {id: 'ai_act'}) "
            "RETURN law.graph_version AS graph_version, law.source_sha256 AS source_sha256"
        ).single()
    committed_hash = source_fingerprint(DEFAULT_SOURCE)
    committed_version = str(load_graph_data(DEFAULT_SOURCE).get("version", ""))
    graph_version = str(row["graph_version"]) if row else ""
    source_hash = str(row["source_sha256"]) if row else ""
    problems = []
    if _article_database_fingerprint(database) != fingerprint:
        problems.append("the served store copy differs from data/ai_act.rl")
    if source_hash != committed_hash:
        problems.append("its sealed source SHA-256 differs from the committed data/ai_act.json")
    if graph_version != committed_version:
        problems.append(f"its graph_version {graph_version or 'is missing'} differs from {committed_version}")
    pinned = os.getenv("ACTPATH_EXPECTED_STORE_SHA256", "").strip().lower()
    if pinned and pinned != fingerprint:
        problems.append("its SHA-256 differs from ACTPATH_EXPECTED_STORE_SHA256")
    return {
        "store_sha256": fingerprint, "graph_version": graph_version, "source_sha256": source_hash,
        "committed_source_sha256": committed_hash, "committed_graph_version": committed_version,
        "sealed": not problems, "problems": problems,
    }


def integrity_seal() -> dict[str, Any]:
    database, fingerprint = legal_graph_snapshot()
    return _integrity_seal(str(database.resolve()), fingerprint)


def _sealed_provenance(payload: dict[str, Any]) -> dict[str, Any]:
    seal = integrity_seal()
    provenance = {**payload.get("provenance", {}), "store_sha256": seal["store_sha256"],
                  "graph_version": seal["graph_version"]}
    return {**payload, "provenance": provenance}


def _relate_version() -> str:
    try:
        return version("relate-db")
    except PackageNotFoundError:
        return "unknown"


@lru_cache(maxsize=4)
def _graph_metadata(database: Path) -> dict[str, Any]:
    with read_connection(database) as connection:
        row = connection.execute(
            "MATCH (law:Law {id: 'ai_act'}) "
            "CALL { MATCH (n) RETURN count(n) AS nodes } "
            "CALL { MATCH ()-[r]->() RETURN count(r) AS relationships } "
            "RETURN law.graph_version AS graph_version, nodes, relationships"
        ).single()
    if row is None:
        raise ValueError("The Relate store has no AI Act metadata. Rebuild data/ai_act.rl first.")
    return {"graph_version": str(row["graph_version"]), "nodes": int(row["nodes"]),
            "relationships": int(row["relationships"])}


def _api_demos() -> list[dict[str, Any]]:
    demos = []
    for title, spec in DEMOS.items():
        payload = {key: value for key, value in spec.items() if key not in {"description", "purpose", "role_unclear"}}
        payload["system_description"] = spec.get("description", "")
        payload["intended_purpose"] = spec.get("purpose", spec.get("description", ""))
        payload["role"] = None if spec.get("role_unclear") else spec.get("role", "provider")
        profile = AuditProfilePayload.model_validate(payload)
        demos.append({"id": re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-"),
                      "title": title, "description": spec.get("description", ""),
                      "role": profile.role, "profile": profile.model_dump(mode="json")})
    return demos


DEMO_BY_ID = {item["id"]: item for item in _api_demos()}
_DEMO_PROFILE_CACHE_KEYS = frozenset(
    AuditProfilePayload.model_validate(item["profile"]).model_dump_json()
    for item in DEMO_BY_ID.values()
)


def _request_profile(request: ScreenRequest | WhatIfRequest) -> tuple[AuditProfilePayload, dict[str, Any]]:
    if request.profile is not None:
        payload = request.profile
        facts: dict[str, Any] = {
            "role": payload.role,
            "role_unclear": payload.role_unclear or payload.role is None,
            "annex_iii_points": payload.annex_iii_points,
            "exception_task_codes": payload.exception_task_codes,
            "human_final_decision": payload.human_final_decision,
            "human_decision_unclear": bool(payload.exception_task_codes and payload.human_final_decision is None),
            "area_unclear": payload.area_unclear,
        }
        return payload, facts
    demo = DEMO_BY_ID.get(request.demo_id or "")
    if demo is None:
        raise ValueError(f"Unknown demo_id '{request.demo_id}'. Use GET /api/demos to list valid IDs.")
    payload = AuditProfilePayload.model_validate(demo["profile"])
    facts = {
        "role": payload.role,
        "role_unclear": payload.role is None,
        "annex_iii_points": payload.annex_iii_points,
        "exception_task_codes": payload.exception_task_codes,
        "human_final_decision": payload.human_final_decision,
        "human_decision_unclear": bool(payload.exception_task_codes and payload.human_final_decision is None),
        "area_unclear": payload.area_unclear,
    }
    return payload, facts


def _missing_fact(payload: AuditProfilePayload, facts: dict[str, Any]) -> MissingFact | None:
    missing = needs_one_more_fact(facts)
    if missing is None:
        return None
    options = {
        "role": ["provider", "deployer"],
        "human_final_decision": ["yes", "no"],
        "annex_iii_area": ["Confirm the relevant Annex III point in the profile"],
    }.get(missing["id"], ["Update the profile with the confirmed fact"])
    return MissingFact(missing_fact=missing["id"], question=missing["question"], options=options)


def _empty_screen_response(missing: MissingFact, graph: dict[str, Any], fingerprint: str) -> ScreenResponse:
    return ScreenResponse.model_validate({
        "verdict": None, "needs_more_fact": missing, "duties": [], "duties_by_deadline": [], "omnibus_changes": [],
        "evidence_graph": {"main_chain": {"nodes": [], "edges": []}, "full": {"nodes": [], "edges": []}},
        "provenance": {"query_count": 0, "total_ms": 0, "queries": [],
                       "store_sha256": fingerprint, "graph_version": graph["graph_version"]},
        "meta": {"graph_version": graph["graph_version"], "nodes": graph["nodes"],
              "relationships": graph["relationships"], "as_of_date": None, "as_known_on": None,
              "relate_version": _relate_version()},
        "cypher_queries": 1,
    })


def _build_screen_payload(
    profile_json: str, as_of_iso: str, database_name: str, fingerprint: str,
) -> dict[str, Any]:
    """Run and serialize one screen using the canonical read-only graph."""
    payload = AuditProfilePayload.model_validate_json(profile_json)
    profile = payload.to_audit_profile()
    database = Path(database_name)
    graph = _graph_metadata(database)
    result = run_audit(profile, database, as_of_date=date.fromisoformat(as_of_iso))
    serialized = serialize_audit(
        result, profile, graph_version=graph["graph_version"], node_count=graph["nodes"],
        relationship_count=graph["relationships"], relate_version=_relate_version(),
    )
    return decorate_screen(serialized, result, profile, database)


@lru_cache(maxsize=64)
def _cached_screen_payload(
    profile_json: str, as_of_iso: str, database_name: str, fingerprint: str,
) -> dict[str, Any]:
    """Memoize public demo screens; arbitrary user profiles are never retained in this cache."""
    return _build_screen_payload(profile_json, as_of_iso, database_name, fingerprint)


def _screen_payload(
    payload: AuditProfilePayload, facts: dict[str, Any], as_of: date | None = None
) -> ScreenResponse:
    database, _fingerprint = legal_graph_snapshot()
    graph = _graph_metadata(database)
    missing = _missing_fact(payload, facts)
    if missing:
        return _empty_screen_response(missing, graph, _fingerprint)
    effective_payload = payload.model_copy(update={"as_of_date": as_of}) if as_of else payload
    profile_json = effective_payload.model_dump_json()
    args = (profile_json, (as_of or date.today()).isoformat(), str(database.resolve()), _fingerprint)
    is_public_demo = profile_json in _DEMO_PROFILE_CACHE_KEYS
    if is_public_demo:
        was_cached = _cached_screen_payload.cache_info().hits
        serialized = _cached_screen_payload(*args)
        # Honest provenance: a memoized demo keeps the original queries and timings and says it was cached.
        if _cached_screen_payload.cache_info().hits > was_cached:
            serialized = {**serialized, "provenance": {**serialized["provenance"], "cached": True}}
    else:
        serialized = _build_screen_payload(*args)
    serialized = _sealed_provenance({**serialized, "cypher_queries": int(serialized["cypher_queries"]) + 1})
    return ScreenResponse.model_validate(serialized)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    error = exc.errors()[0] if exc.errors() else {}
    message = str(error.get("msg", "Invalid request."))
    return JSONResponse(status_code=422, content={"error": {"message": message}, "cypher_queries": 0})


@app.exception_handler(ValueError)
async def bad_request_handler(_request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": {"message": str(exc)}, "cypher_queries": 0})


@app.exception_handler(StoreIntegrityError)
async def store_integrity_handler(_request: Request, exc: StoreIntegrityError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"error": {"message": str(exc)}, "cypher_queries": 1})


@app.exception_handler(relate.Error)
async def relate_error_handler(_request: Request, exc: relate.Error) -> JSONResponse:
    return JSONResponse(status_code=503, content={"error": {"message": f"Relate could not complete this read: {exc}"},
                                                   "cypher_queries": 0})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail
    message = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)
    return JSONResponse(status_code=exc.status_code,
                        content={"error": {"message": message}, "cypher_queries": 0},
                        headers=exc.headers)


@app.exception_handler(Exception)
async def unexpected_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500,
                        content={"error": {"message": "Internal API error."}, "cypher_queries": 0})


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    database, _ = legal_graph_snapshot()
    graph = _graph_metadata(database)
    return HealthResponse(ok=True, **graph, relate_version=_relate_version(), api_version=API_VERSION,
                          cypher_queries=1)


@app.get("/api/demos", response_model=DemosResponse)
def demos() -> DemosResponse:
    return DemosResponse.model_validate({"demos": list(DEMO_BY_ID.values()), "cypher_queries": 0})


@app.post("/api/intake", response_model=IntakeResponse)
def intake(request: IntakeRequest) -> IntakeResponse:
    database, _ = legal_graph_snapshot()
    facts = suggest_analysis_facts(request.description, database)
    if request.description.strip():
        facts = apply_intent_matcher(facts, request.description)
    matching = annex_iii_match_provenance(request.description, database)
    points = []
    confidence_by_code = (facts.get("fact_confidence") or {}).get("annex_iii_points") or {}
    # Uses the keyword rules already detected come first, so the wizard shows every pre-selected use.
    detected = [str(code) for code in facts.get("annex_iii_points") or []]
    if detected:
        with read_connection(database) as connection:
            rows = connection.execute(
                "MATCH (p:AnnexIIIPoint) WHERE p.point_code IN $codes "
                "RETURN p.point_code AS code, p.title AS title, p.summary AS summary",
                {"codes": detected},
            ).fetchall()
        by_code = {str(dict(row)["code"]): dict(row) for row in rows}
        for code in detected:
            if code in by_code:
                row = by_code[code]
                points.append(PointSuggestion(point_code=code, title=str(row["title"]), description=str(row["summary"] or ""),
                                              confidence=max(0.0, min(1.0, float(confidence_by_code.get(code, 0.9))))))
    for item in facts.get("nearby_annex_iii_points", []):
        if any(point.point_code == str(item["point_code"]) for point in points):
            continue
        confidence = float(item.get("vector_score") or 0.0)
        points.append(PointSuggestion(point_code=str(item["point_code"]), title=str(item["title"]),
                                      description=str(item.get("summary", "")),
                                      confidence=max(0.0, min(1.0, confidence))))
    # Every Annex III use is listed (the rest with confidence 0), so "it's something else" can offer every area.
    with read_connection(database) as connection:
        all_rows = connection.execute(
            "MATCH (p:AnnexIIIPoint) RETURN p.point_code AS code, p.title AS title, p.summary AS summary ORDER BY code"
        ).fetchall()
    for row in all_rows:
        item = dict(row)
        if any(point.point_code == str(item["code"]) for point in points):
            continue
        points.append(PointSuggestion(point_code=str(item["code"]), title=str(item["title"]),
                                      description=str(item["summary"] or ""), confidence=0.0))
    if points:
        # The Annex III area title, read from the graph, gives each listed use a short plain heading.
        with read_connection(database) as connection:
            area_rows = connection.execute(
                "MATCH (p:AnnexIIIPoint)-[:PART_OF]->(a:AnnexIIIArea) WHERE p.point_code IN $codes "
                "RETURN p.point_code AS code, a.title AS area",
                {"codes": [point.point_code for point in points]},
            ).fetchall()
        area_by_code = {str(dict(row)["code"]): str(dict(row)["area"] or "") for row in area_rows}
        for point in points:
            point.area = area_by_code.get(point.point_code, "")
    question = needs_one_more_fact(facts)
    if question is None:
        open_questions = facts.get("open_questions", [])
        question = open_questions[0] if open_questions else None
    questions = [question] if question else []
    return IntakeResponse(
        suggested_facts=facts,
        annex_iii_points=points,
        matching=matching,
        next_questions=questions[:2],
        why_we_ask=[str(question.get("why") or question.get("question")) for question in questions if question],
        cypher_queries=(1 if request.description.strip() else 0) + int(matching["query_count"]),
    )


@app.post("/api/screen", response_model=ScreenResponse)
def screen(request: ScreenRequest) -> ScreenResponse:
    payload, facts = _request_profile(request)
    return _screen_payload(payload, facts, request.as_of)


@app.post("/api/timeline", response_model=TimelineResponse)
def timeline(request: ScreenRequest) -> TimelineResponse:
    """Return duty in-force sets for the common timeline and this profile's dates."""
    selected = screen(request)
    today = date.today()
    dates = {today.isoformat(), "2026-12-02", "2027-12-02", "2028-08-02"}
    dates.update(duty.applies_from for duty in selected.duties if duty.applies_from)
    timeline_dates = []
    for day in sorted(dates):
        duty_ids = [
            duty.id for duty in selected.duties
            if duty.applies_from and duty.applies_from <= day
        ]
        timeline_dates.append({"date": day, "duty_ids": duty_ids})
    return TimelineResponse(dates=timeline_dates, cypher_queries=selected.cypher_queries)


@app.get("/api/verify", response_model=VerifyResponse)
def verify(claim_id: str = Query(min_length=1, max_length=16_384)) -> VerifyResponse:
    database, _ = legal_graph_snapshot()
    seal = integrity_seal()
    if not seal["sealed"]:
        # Never report a claim as verified against a store that is not the committed legal graph.
        raise StoreIntegrityError("Store integrity check failed: " + "; ".join(seal["problems"])
                                  + f" (served store SHA-256 {seal['store_sha256']}).")
    verification = verify_claim(claim_id, database)
    graph = EvidenceGraphPart.model_validate(
        _evidence_graph([verification["path"]], main_chain=False)
    )
    return VerifyResponse(evidence=verification["evidence"], path=graph,
                          provenance=IntegritySeal.model_validate(seal), cypher_queries=1)


@app.get("/api/benchmark", response_model=BenchmarkResponse)
def benchmark() -> BenchmarkResponse:
    """Return metrics parsed from the generated evaluation and Commission reports."""
    return _benchmark_from_generated_files()


@app.get("/api/checklist", response_class=PlainTextResponse)
def checklist(
    demo_id: str | None = Query(default=None, min_length=1),
    profile: str | None = Query(default=None, max_length=10_000),
    as_of: date | None = Query(default=None),
) -> PlainTextResponse:
    """Export a screening as a portable Markdown compliance checklist."""
    if (demo_id is None) == (profile is None):
        raise HTTPException(status_code=422, detail="Provide exactly one of 'demo_id' or JSON 'profile'.")
    if demo_id is not None:
        if demo_id not in DEMO_BY_ID:
            raise HTTPException(status_code=400, detail=f"Unknown demo_id '{demo_id}'.")
        request = ScreenRequest(demo_id=demo_id, as_of=as_of)
        system_name = str(DEMO_BY_ID[demo_id]["profile"].get("system_name", "AI system"))
        role = str(DEMO_BY_ID[demo_id].get("role") or "needs clarification")
    else:
        try:
            raw_profile = json.loads(profile or "")
            if not isinstance(raw_profile, dict):
                raise ValueError("The profile must be a JSON object.")
            profile_payload = AuditProfilePayload.model_validate(raw_profile)
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=f"Invalid JSON profile: {exc}") from exc
        request = ScreenRequest(profile=profile_payload, as_of=as_of)
        system_name = profile_payload.system_name.strip() or "Unnamed AI system"
        role = profile_payload.role or "needs clarification"

    result = screen(request)
    lines = [
        "# ActPath compliance checklist",
        "",
        f"- **System:** {system_name}",
        f"- **Role:** {role}",
        f"- **Screened as of:** {result.meta.as_of_date or as_of or date.today().isoformat()}",
        f"- **Verdict:** {result.verdict.plain_label if result.verdict else 'Needs one more fact'}",
    ]
    if result.needs_more_fact:
        lines.extend(["", f"> {result.needs_more_fact.question}"])
    lines.extend(["", "## Duties", ""])
    if not result.duties:
        lines.append("No specific duty was returned. Review the unresolved fact or check other applicable AI Act provisions.")
    for duty in result.duties:
        deadline = duty.applies_from or "No application date returned"
        if duty.applies_from and not duty.in_force_on_as_of:
            deadline += " (not yet in force on the screening date)"
        elif duty.in_force_on_as_of:
            deadline += " (in force on the screening date)"
        lines.extend([
            f"### {duty.plain_title}",
            "",
            f"- **Article:** {duty.article}",
            f"- **Deadline:** {deadline}",
            f"- **Article text:** {duty.eurlex_url or 'Official EUR-Lex link unavailable'}",
        ])
        if duty.evidence:
            path = " → ".join(duty.evidence.path_node_ids) or "No node IDs returned"
            lines.extend([
                f"- **Evidence query:** `{duty.evidence.query_name}`",
                f"- **Evidence path:** `{path}`",
            ])
        else:
            lines.append("- **Evidence path:** No verified graph path returned")
        lines.append("")
    lines.extend([
        "## Review note",
        "",
        "This screening is legal information, not legal advice. Verify the facts, current law, and applicable duties with a qualified reviewer.",
        "",
    ])
    return PlainTextResponse("\n".join(lines), media_type="text/markdown; charset=utf-8")


@app.post("/api/what-if", response_model=WhatIfResponse)
def what_if(request: WhatIfRequest) -> WhatIfResponse:
    payload, facts = _request_profile(request)
    missing = _missing_fact(payload, facts)
    if missing:
        raise ValueError(f"Resolve the missing fact before comparing scenarios: {missing.question}")
    valid_fields = set(AuditProfilePayload.model_fields) - {"role_unclear", "area_unclear"}
    unknown = set(request.changes) - valid_fields
    if unknown:
        raise ValueError(f"Unknown or non-editable fact(s): {', '.join(sorted(unknown))}")
    before_payload = payload.model_copy(update={"as_of_date": request.as_of}) if request.as_of else payload
    after_payload = AuditProfilePayload.model_validate({**payload.model_dump(mode="json"), **request.changes})
    if request.as_of:
        after_payload = after_payload.model_copy(update={"as_of_date": request.as_of})
    before_profile = before_payload.to_audit_profile()
    after_profile = after_payload.to_audit_profile()
    database, _ = legal_graph_snapshot()
    effective_changes = {name: getattr(after_profile, name) for name in request.changes}
    graph = _graph_metadata(database)
    # Every query of the comparison runs on a /tmp copy inside one Relate transaction that is
    # rolled back at the end (actpath.what_if.run_rolled_back); the served snapshot is only copied.
    def compare(store: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, list[str]]]:
        before_result, after_result, changes = compare_what_if(before_profile, effective_changes, store)
        before_data = serialize_audit(before_result, before_profile, graph_version=graph["graph_version"],
                                       node_count=graph["nodes"], relationship_count=graph["relationships"],
                                       relate_version=_relate_version(), today=request.as_of)
        before_data = decorate_screen(before_data, before_result, before_profile, store)
        after_data = serialize_audit(after_result, after_profile, graph_version=graph["graph_version"],
                                     node_count=graph["nodes"], relationship_count=graph["relationships"],
                                     relate_version=_relate_version(), today=request.as_of)
        after_data = decorate_screen(after_data, after_result, after_profile, store)
        return before_data, after_data, changes

    (before_data, after_data, changes), execution = run_rolled_back(database, compare)
    before_data["cypher_queries"] += 1
    after_data["cypher_queries"] += 1
    before_data, after_data = _sealed_provenance(before_data), _sealed_provenance(after_data)
    before_nodes = {node["id"]: node for node in before_data["evidence_graph"]["full"]["nodes"]}
    after_nodes = {node["id"]: node for node in after_data["evidence_graph"]["full"]["nodes"]}
    before_edges = {(edge["from"] if "from" in edge else edge["from_"] , edge["to"], edge["type"]): edge
                    for edge in before_data["evidence_graph"]["full"]["edges"]}
    after_edges = {(edge["from"] if "from" in edge else edge["from_"] , edge["to"], edge["type"]): edge
                   for edge in after_data["evidence_graph"]["full"]["edges"]}
    nodes = []
    for node_id in sorted(before_nodes.keys() | after_nodes.keys()):
        status = "unchanged" if node_id in before_nodes and node_id in after_nodes else "added" if node_id in after_nodes else "removed"
        nodes.append({**after_nodes.get(node_id, before_nodes.get(node_id, {})), "status": status})
    edges = []
    for edge_id in sorted(before_edges.keys() | after_edges.keys()):
        status = "unchanged" if edge_id in before_edges and edge_id in after_edges else "added" if edge_id in after_edges else "removed"
        edges.append({**after_edges.get(edge_id, before_edges.get(edge_id, {})), "status": status})
    return WhatIfResponse.model_validate({
        "before": before_data, "after": after_data,
        "delta": {"added_duties": changes["added_obligations"], "removed_duties": changes["removed_obligations"],
               "verdict_changed": before_data["verdict"]["label"] != after_data["verdict"]["label"]},
        "diff_graph": {"nodes": nodes, "edges": edges},
        "cypher_queries": before_data["cypher_queries"] + after_data["cypher_queries"] - 1,
        "execution": execution.as_dict(),
    })


EXPLORE_QUERIES: dict[str, dict[str, Any]] = {
    "annex_iii_deployer_duties": {
        "title": "Which deployer duties apply to Annex III point 4(a)?",
        "description": "Traverse a selected Annex III point to duties bound to a role.",
        "cypher": "MATCH p=(pt:AnnexIIIPoint {point_code: $point_code})-[*1..5]->(duty:Obligation)-[:BINDS]->(role:Role) WHERE role.id = $role_id RETURN p, duty.title AS duty, duty.article AS article, role.title AS role LIMIT 100",
        "params": {"point_code": "4(a)", "role_id": "role_deployer"},
        "allowed_params": {"point_code": str, "role_id": str},
    },
    "annex_iii_application_date": {
        "title": "What is the current Annex III application date?",
        "description": "Follow application dates superseded by the Digital Omnibus.",
        "cypher": "MATCH p=(old:ApplicationDate)-[:SUPERSEDED_BY]->(current:ApplicationDate) WHERE current.schedule = $schedule RETURN p, old.effective_date AS original_date, current.effective_date AS current_date LIMIT 10",
        "params": {"schedule": "annex_iii"},
        "allowed_params": {"schedule": str},
    },
}


@app.get("/api/explore/queries", response_model=ExploreQueriesResponse)
def explore_queries() -> ExploreQueriesResponse:
    items: list[dict[str, Any]] = [{"id": query_id, "title": query["title"], "description": query["description"],
              "cypher": query["cypher"], "params": query["params"]}
             for query_id, query in EXPLORE_QUERIES.items()]
    return ExploreQueriesResponse(queries=items, cypher_queries=0)


@app.post("/api/explore/run", response_model=ExploreRunResponse)
def explore_run(request: ExploreRunRequest) -> ExploreRunResponse:
    prepared = EXPLORE_QUERIES.get(request.query_id)
    if prepared is None:
        raise ValueError(f"Unknown query_id '{request.query_id}'. Use GET /api/explore/queries.")
    allowed = prepared["allowed_params"]
    if set(request.params) - set(allowed):
        raise ValueError("Only the documented parameters for this prepared query are accepted.")
    for name, value in request.params.items():
        if not isinstance(value, allowed[name]):
            raise ValueError(f"Parameter '{name}' must be {allowed[name].__name__}.")
    params = {**prepared["params"], **request.params}
    database, _ = legal_graph_snapshot()
    started = time.perf_counter()
    result = run_read_only_query(prepared["cypher"], database, params=params)
    graph = EvidenceGraphPart.model_validate(_evidence_graph(result["paths"], main_chain=False))
    return ExploreRunResponse(query_id=request.query_id, cypher=result["query"], rows=result["rows"],
                              graph=graph, elapsed_ms=round((time.perf_counter() - started) * 1000, 3),
                              cypher_queries=1)


@app.get("/api/graph/stats", response_model=GraphStatsResponse)
def graph_stats() -> GraphStatsResponse:
    database, fingerprint = legal_graph_snapshot()
    report = _cached_graph_store_report(str(database.resolve()), fingerprint)
    return GraphStatsResponse(
        nodes=[{"label": label, "node_count": count} for label, count in report["nodes"]["by_label"].items()],
        relationships=[
            {"relationship_type": kind, "relationship_count": count}
            for kind, count in report["relationships"]["by_type"].items()
        ],
        store={key: report[key] for key in ("ok", "errors", "store_path", "store_bytes", "store_sha256",
                                              "source_path", "source_sha256", "graph_version", "relate_version")},
        decision_layer=report["decision_layer"],
        text_layer=report["text_layer"],
        cross_layer_relationships=report["cross_layer_relationships"],
        indexes=report["indexes"],
        headline_queries=report["headline_queries"],
        cypher_queries=10,
    )


@lru_cache(maxsize=2)
def _cached_graph_store_report(database: str, fingerprint: str) -> dict[str, Any]:
    """Cache the integrity summary for one immutable, fingerprinted graph snapshot."""
    del fingerprint  # The cache key invalidates the report when the source graph changes.
    return verify_store(Path(database))


# React app additions: whole-Act text layer, law changes and modern-Cypher saved questions.
from api.friday import register as _register_friday_queries  # noqa: E402
from api.friday import router as _friday_router  # noqa: E402

app.include_router(_friday_router)
_register_friday_queries(EXPLORE_QUERIES)

# Atlassian Forge app (Jira, Confluence, Rovo agent and MCP tools): one compact classification call.
from api.forge import router as _forge_router  # noqa: E402

app.include_router(_forge_router)
