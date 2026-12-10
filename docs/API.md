# ActPath HTTP API

Generated on 2026-12-10 by sending requests to the real FastAPI app with Starlette TestClient. Full responses are checked in under [`web/contract/examples/`](../web/contract/examples/); JSON files are unmodified response bodies from the local read-only Relate graph.

Install the standalone backend with `python -m pip install -r requirements-api.txt`. Run `uvicorn api.index:app --reload --port 8000`; OpenAPI is available at `/openapi.json`.

Errors, including HTTP errors, request validation, and unexpected server errors, use JSON `{"error": {"message": "…"}, "cypher_queries": 0}`. Checklist success is Markdown text.

## `GET /api/health`

Example request:

```http
GET /api/health
```

Example response: [health.json](../web/contract/examples/health.json)

## `GET /api/demos`

Example request:

```http
GET /api/demos
```

Example response: [demos.json](../web/contract/examples/demos.json)

## `POST /api/intake`

Example request:

```http
POST /api/intake

{
  "description": "We use an AI that ranks job applicants"
}
```

Example response: [intake-ranks-job-applicants.json](../web/contract/examples/intake-ranks-job-applicants.json)

## `POST /api/screen`

Example request:

```http
POST /api/screen

{
  "demo_id": "recruitment-screening",
  "as_of": "2026-12-10"
}
```

Example response: [recruitment-screening-today.json](../web/contract/examples/recruitment-screening-today.json)

## `POST /api/what-if`

Example request:

```http
POST /api/what-if

{
  "demo_id": "cv-formatting-tool",
  "changes": {
    "profiles_natural_persons": true
  }
}
```

Example response: [cv-formatting-profiling-off-to-on.json](../web/contract/examples/cv-formatting-profiling-off-to-on.json)

## `POST /api/timeline`

Example request:

```http
POST /api/timeline

{
  "demo_id": "recruitment-screening"
}
```

Example response: [timeline-recruitment.json](../web/contract/examples/timeline-recruitment.json)

## `GET /api/verify`

Example request:

```http
GET /api/verify?claim_id=eNqdk19r2zAUxb-KEYO2kD5t7EGwgUgcZmgSY6f7QxsuIlbjy2xJk9VRE_zdJyWOay9OH-onST73p3PutfdkW-tcGELJ_fJHtJwFH7RCaQGzKmBpcNo8ygVbT78F-su1NuoJC5Q7Gp9WN7cPdPU9TJJoFqab26_X4mUrtEUlaXhaBXvMaHDFjcVtIeAzfIROddXcPMrg8DjSgv2C8Ge4iNcedXBAmZTiJYqi2O-OqJO1xt8es2QNq7kv6LTMCN7nTu9YmkbzKJwBO7ikCVa_p9yKnTK1p7A4vovCFObJanFEaV3glnuPM6dztCRc3yfLQJMJ0dzwsiJ0T7qWEfpAuL8eEBE-cbJpvM7mIFUmRhWT3pY7xyBKXai6FNK6dznucjDOJnQqd5o5L4ODbiYguX02vAAtTKVk5fFjHT-DgDK4Q8kLsmkdG1Ecglc5am97T56MKt2H8p99qwZn5xlsrYWTtCMizWSENFLlsePxW-Bgnn3shSoPPOtcy-pPvo96q7HH4Be623K7v2IQ-1KNGunukfP6T7wr6Ot0LyR2Q__zLEztYpZikFv9FcZgJkjzD11pcEM
```

Example response: [verify-recruitment-verdict.json](../web/contract/examples/verify-recruitment-verdict.json)

## `GET /api/benchmark`

Example request:

```http
GET /api/benchmark
```

Example response: [benchmark.json](../web/contract/examples/benchmark.json)

## `GET /api/checklist`

Example request:

```http
GET /api/checklist?demo_id=recruitment-screening&as_of=2026-12-10
```

Example response: [checklist-recruitment.md](../web/contract/examples/checklist-recruitment.md)

## `GET /api/explore/queries`

Example request:

```http
GET /api/explore/queries
```

Example response: [explore-queries.json](../web/contract/examples/explore-queries.json)

## `POST /api/explore/run`

Example request:

```http
POST /api/explore/run

{
  "query_id": "annex_iii_deployer_duties",
  "params": {
    "point_code": "4(a)",
    "role_id": "role_deployer"
  }
}
```

Example response: [explore-run.json](../web/contract/examples/explore-run.json)

## `GET /api/graph/stats`

Example request:

```http
GET /api/graph/stats
```

Example response: [graph-stats.json](../web/contract/examples/graph-stats.json)

Additional dated screening example: [Recruitment on 2 December 2027](../web/contract/examples/recruitment-screening-2027-12-02.json).

The legal graph is copied to a writable temporary directory and queried read-only. `ACTPATH_DATA_DIR` selects the temporary copy directory. CORS reads comma-separated origins from `ACTPATH_CORS_ORIGINS`; the demo default is `*`.
