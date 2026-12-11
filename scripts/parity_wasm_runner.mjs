// Node runner for scripts/parity_wasm.py: loads the vendored Relate WebAssembly build the way
// web/components/RelateConsole.tsx does (new RelateDb(), executeScript(decision.cypher)), then runs
// every query of a JSON file through db.execute(query, paramsJson) and prints one JSON line per query.
// The engine's wire envelope is embedded verbatim (not re-serialised), so 1.0 vs 1 survives.
//
// Usage: node scripts/parity_wasm_runner.mjs <relate-wasm dir> <decision.cypher> <queries.json>
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [wasmDir, scriptPath, queriesPath] = process.argv.slice(2);
const mod = await import(pathToFileURL(resolve(wasmDir, "relate.js")).href);
// In Node there is no fetch of a relative URL, so hand the module bytes to initSync.
mod.initSync({ module: readFileSync(join(wasmDir, "relate_bg.wasm")) });

const script = readFileSync(scriptPath, "utf8");
const db = new mod.RelateDb();
const t0 = performance.now();
const loadErrors = db.executeScript(script, null).map((raw) => JSON.parse(raw).error).filter(Boolean);
const loadMs = performance.now() - t0;
const header = {
  kind: "header",
  sha256: createHash("sha256").update(script, "utf8").digest("hex"),
  load_ms: loadMs,
  load_errors: loadErrors,
  wasm_version: JSON.parse(readFileSync(join(wasmDir, "package.json"), "utf8")).version,
  node: process.version,
};
process.stdout.write(JSON.stringify(header) + "\n");

for (const query of JSON.parse(readFileSync(queriesPath, "utf8"))) {
  const params = query.params ? JSON.stringify(query.params) : null;
  const start = performance.now();
  let raw;
  try {
    raw = db.execute(query.cypher, params);
  } catch (err) {
    raw = JSON.stringify({ error: `JS exception: ${err && err.message ? err.message : String(err)}`, rows: [], columns: [] });
  }
  const ms = performance.now() - start;
  process.stdout.write(`{"kind":"result","id":${JSON.stringify(query.id)},"ms":${ms},"envelope":${raw}}\n`);
}
