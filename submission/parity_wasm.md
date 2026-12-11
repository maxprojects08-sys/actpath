# Native vs WebAssembly parity (Relate decision layer)

**Native vs WASM parity: 863/863 read-only queries identical.**

- Native: relate-db 1.5.0 (Python 3.13.18), in-memory store loaded from `web/public/decision.cypher`.
- WebAssembly: @relate/relate-wasm 1.5.0 (Node v22.23.5), `new RelateDb()` + `executeScript(decision.cypher)` as in `web/components/RelateConsole.tsx`.
- Data: `decision.cypher` sha256 `5a363104b8fd149d…` (168 nodes, 498 relationships, graph_version `2026-12-10-official-act-text-v24`); the manifest hash matches.
- Timings: load native 123.8 ms, WASM 582.5 ms; queries native 164.0 ms total (median 0.133 ms), WASM 379.2 ms total (median 0.295 ms).
- Real store: 726/726 decision-layer queries identical between native data/ai_act.rl and WASM decision.cypher. Only queries that project scalar properties of explicitly labelled decision-layer nodes are in scope: the .rl also holds the official-text layer and embedding/search_text properties.

Reproduce: `python -m scripts.parity_wasm` (needs Node.js). Full results: `submission/parity_wasm.json`.

## Coverage

| Category | Identical |
| --- | --- |
| annex_iii_point | 150/150 |
| annex_iii_point_nodes | 50/50 |
| application_date | 24/24 |
| application_date_nodes | 12/12 |
| area | 24/24 |
| article | 105/105 |
| as_of | 136/136 |
| global | 66/66 |
| guidance | 10/10 |
| obligation | 195/195 |
| obligation_nodes | 39/39 |
| prohibited | 20/20 |
| risk | 20/20 |
| role | 12/12 |

## Canonicalisation

- rows sorted by their canonical JSON when the query has no total top-level ORDER BY
- nodes -> {id, sorted labels, properties}; relationships -> {id, type, start, end, properties}; paths -> alternating node/relationship list
- dates/times/datetimes -> ISO-8601 strings (UTC offset +00:00 written as Z); durations -> ISO-8601 (P..Y..M..DT..H..M..S)
- int and float kept distinct (1 != 1.0); floats compared exactly as each engine printed them
- both sides executed the SAME web/public/decision.cypher; native ids and WASM ids compared verbatim

## Mismatches

None. No query raised an error on either side.

## Notes

- The WebAssembly side is the vendored build, unchanged; the Node runner (`scripts/parity_wasm_runner.mjs`) only replaces the browser `fetch` of `relate_bg.wasm` with `initSync` on the file bytes, and embeds each wire envelope verbatim so number formatting is compared as the engine wrote it.
- Queries without a total ORDER BY are compared as row multisets; `collect()` lists are compared in the order returned (most collect queries sort first with `WITH ... ORDER BY`).
- 137 queries are out of scope for the `data/ai_act.rl` comparison because they return whole nodes/paths/ids or match unlabelled neighbours: the .rl holds the official-text layer too (e.g. `ModelCategory` also has `USES_TERM` edges to Article 3 `Definition` nodes there), so those differences are data scope, not engine behaviour.
