// Web Worker for the "Relate in your browser" panel (web/components/RelateConsole.tsx).
//
// Relate compiled to WebAssembly (@relate/relate-wasm 1.5.0, vendored unchanged in /relate-wasm/) runs
// here, never on the page's main thread. The worker accepts exactly two messages:
//   { type: "load", requestId }      fetch and verify /decision.cypher, load it, count it with Cypher
//   { type: "run", requestId, id }   run the prepared query with that id from /relate-queries.json
// It never executes Cypher text sent by the page: the text is looked up by id in the file it fetched.
// The page enforces the time limit by terminating this worker and creating a new one.
import init, { RelateDb } from "/relate-wasm/relate.js";

const QUERIES_URL = "/relate-queries.json";
const SCRIPT_URL = "/decision.cypher";
const MANIFEST_URL = "/decision.cypher.json";

let db = null;
let prepared = new Map();

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  return response;
}

async function sha256Hex(buffer) {
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function execute(cypher) {
  const envelope = JSON.parse(db.execute(cypher, null));
  if (envelope.error) throw new Error(envelope.error);
  return envelope;
}

async function load(requestId) {
  const started = performance.now();
  const [doc, manifest, bytes] = await Promise.all([
    get(QUERIES_URL).then((r) => r.json()),
    get(MANIFEST_URL).then((r) => r.json()),
    get(SCRIPT_URL).then((r) => r.arrayBuffer()),
  ]);
  const sha256 = await sha256Hex(bytes);
  if (sha256 !== manifest.sha256) {
    // Nothing is loaded: the engine is not even started on bytes that do not match the manifest.
    self.postMessage({ type: "load-failed", requestId, reason: "hash-mismatch", sha256, expected: manifest.sha256 });
    return;
  }
  await init();
  const database = new RelateDb();
  const script = new TextDecoder("utf-8").decode(bytes);
  const failed = database.executeScript(script, null).map((raw) => JSON.parse(raw).error).find(Boolean);
  if (failed) throw new Error(`loading the decision layer failed: ${failed}`);
  db = database;
  prepared = new Map(doc.queries.map((query) => [query.id, query]));
  // The counts shown in the panel are read back from the engine, not copied from the manifest.
  const nodes = execute(doc.counts.nodes).rows[0].nodes;
  const relationships = execute(doc.counts.relationships).rows[0].relationships;
  self.postMessage({
    type: "ready", requestId, sha256, expected: manifest.sha256, bytes: bytes.byteLength,
    graphVersion: manifest.graph_version, nodes, relationships, loadMs: performance.now() - started,
    // The page lists exactly the queries this worker can run: it has no other copy of them.
    queries: doc.queries.map(({ id, title, cypher }) => ({ id, title, cypher })),
  });
}

function run(requestId, id) {
  const query = prepared.get(id);
  if (!db || !query) {
    self.postMessage({ type: "result", requestId, id, error: "That is not one of the prepared queries." });
    return;
  }
  const started = performance.now();
  const envelope = JSON.parse(db.execute(query.cypher, null));
  const elapsedMs = performance.now() - started;
  self.postMessage({
    type: "result", requestId, id, cypher: query.cypher, elapsedMs,
    columns: envelope.columns ?? [], rows: envelope.rows ?? [], error: envelope.error ?? null,
  });
}

self.addEventListener("message", (event) => {
  const message = event.data;
  if (!message || typeof message !== "object") return;
  if (message.type === "load") {
    load(message.requestId).catch((error) => {
      self.postMessage({ type: "load-failed", requestId: message.requestId, reason: "error", detail: String(error && error.message ? error.message : error) });
    });
  } else if (message.type === "run" && typeof message.id === "string") {
    try {
      run(message.requestId, message.id);
    } catch (error) {
      // A WebAssembly trap leaves the engine unusable: tell the page, which replaces this worker.
      self.postMessage({ type: "crashed", requestId: message.requestId, id: message.id, detail: String(error && error.message ? error.message : error) });
    }
  }
});
