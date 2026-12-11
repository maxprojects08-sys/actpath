"use client";

/**
 * "Relate in your browser": prepared queries over the ActPath decision layer.
 *
 * The Relate engine compiled to WebAssembly (@relate/relate-wasm 1.5.0, vendored unchanged under
 * /relate-wasm/, no third-party CDN) runs in a Web Worker (public/relate-worker.js), never on the main
 * thread. The worker fetches /decision.cypher, checks its SHA-256 against /decision.cypher.json, loads it
 * with `new RelateDb()` + `executeScript(decision.cypher)` and counts nodes and relationships with Cypher.
 *
 * There is no free-form Cypher. The page sends the worker only the id of a prepared query from
 * /relate-queries.json; the worker looks the text up itself. Every prepared query is bounded (paths of 4
 * hops or fewer, LIMIT 50 or less; tests/test_browser_prepared_queries.py). Each run still has a hard
 * limit: if no reply arrives in time the worker is terminated and a new one loads the decision layer
 * again, so a stuck engine can never freeze or exhaust the tab. Nothing is sent to the API.
 */

import { useEffect, useRef, useState } from "react";
import { CypherBlock, ErrorNote, Skeleton, cx } from "./ui";
import { paritySentence } from "./judge/Parity";
import Rows from "./explore/Rows";

const RELATE_WASM_VERSION = "1.5.0";
const WORKER_URL = "/relate-worker.js";
/** The first load fetches and compiles a 7 MB module, so it gets a generous limit. */
const LOAD_LIMIT_MS = 20_000;
/** Hard limit for one prepared query. */
const QUERY_LIMIT_MS = 5_000;

interface Prepared { id: string; title: string; cypher: string }
interface Loaded { sha256: string; expected: string; bytes: number; graphVersion: string; nodes: number; relationships: number; loadMs: number }
interface Reply { id: string; cypher: string; elapsedMs: number; columns: string[]; rows: Record<string, unknown>[]; error: string | null }
/** One answered run. `run` is its request id, so two runs of the same query are told apart. */
interface Result extends Reply { run: number }
interface Failure { message: string; sha256?: string; expected?: string }

type WorkerReply =
  | ({ type: "ready"; requestId: number; queries: Prepared[] } & Loaded)
  | { type: "load-failed"; requestId: number; reason: "hash-mismatch" | "error"; sha256?: string; expected?: string; detail?: string }
  | ({ type: "result"; requestId: number } & Reply)
  | { type: "crashed"; requestId: number; id: string; detail: string };

type EngineEvent =
  | { type: "loading" }
  | { type: "ready"; loaded: Loaded; queries: Prepared[] }
  | { type: "failed"; failure: Failure }
  | { type: "running"; id: string }
  | { type: "result"; result: Result }
  | { type: "stopped"; message: string };

/**
 * Owns the one live worker. Each message carries a request id; a reply is accepted only from the
 * current worker and only for the request being waited for, so a terminated worker can never be heard.
 */
class Engine {
  private worker: Worker | null = null;
  private waiting: { requestId: number; timer: ReturnType<typeof setTimeout> } | null = null;
  private seq = 0;
  private ready = false;
  private disposed = false;
  private readonly listener: (event: EngineEvent) => void;

  constructor(listener: (event: EngineEvent) => void) { this.listener = listener; }

  private emit(event: EngineEvent) { if (!this.disposed) this.listener(event); }

  private terminate() {
    if (this.waiting) clearTimeout(this.waiting.timer);
    this.waiting = null;
    this.ready = false;
    this.worker?.terminate();
    this.worker = null;
  }

  private fail(worker: Worker, failure: Failure) {
    if (this.worker !== worker) return;
    this.terminate();
    this.emit({ type: "failed", failure });
  }

  /** Terminate the current worker, if any, and load the decision layer into a fresh one. */
  start() {
    this.terminate();
    if (this.disposed) return;
    this.emit({ type: "loading" });
    let worker: Worker;
    try {
      worker = new Worker(WORKER_URL, { type: "module" });
    } catch {
      this.emit({ type: "failed", failure: { message: "This browser could not start a Web Worker for the engine." } });
      return;
    }
    this.worker = worker;
    worker.onmessage = (event: MessageEvent<WorkerReply>) => this.receive(worker, event.data);
    worker.onerror = (event) => {
      event.preventDefault();
      this.fail(worker, { message: this.ready ? "The engine stopped unexpectedly." : "The engine could not be loaded. Check the connection and try again." });
    };
    const requestId = ++this.seq;
    const timer = setTimeout(
      () => this.fail(worker, { message: `The engine did not load within ${LOAD_LIMIT_MS / 1000} seconds.` }), LOAD_LIMIT_MS);
    this.waiting = { requestId, timer };
    worker.postMessage({ type: "load", requestId });
  }

  private receive(worker: Worker, reply: WorkerReply) {
    if (this.worker !== worker || !this.waiting || reply.requestId !== this.waiting.requestId) return;
    clearTimeout(this.waiting.timer);
    this.waiting = null;
    if (reply.type === "ready") {
      this.ready = true;
      const { sha256, expected, bytes, graphVersion, nodes, relationships, loadMs, queries } = reply;
      this.emit({ type: "ready", loaded: { sha256, expected, bytes, graphVersion, nodes, relationships, loadMs }, queries });
    } else if (reply.type === "load-failed") {
      this.fail(worker, reply.reason === "hash-mismatch"
        ? { message: "The SHA-256 of decision.cypher does not match the published manifest, so nothing was loaded.", sha256: reply.sha256, expected: reply.expected }
        : { message: `The engine could not be loaded (${reply.detail ?? "unknown error"}).` });
    } else if (reply.type === "result") {
      const { id, cypher, elapsedMs, columns, rows, error } = reply;
      this.emit({ type: "result", result: { run: reply.requestId, id, cypher, elapsedMs, columns, rows, error } });
    } else {
      // A WebAssembly trap leaves that instance unusable: replace the worker.
      this.emit({ type: "stopped", message: "The engine stopped on that query, so it was started again." });
      this.start();
    }
  }

  /** Run one prepared query by id. One run at a time: a second call while one is waiting is ignored. */
  run(id: string) {
    const worker = this.worker;
    if (!worker || !this.ready || this.waiting) return;
    const requestId = ++this.seq;
    const timer = setTimeout(() => {
      if (this.worker !== worker) return;
      this.emit({ type: "stopped", message: `That query passed the ${QUERY_LIMIT_MS / 1000}-second limit, so the engine was stopped and started again.` });
      this.start();
    }, QUERY_LIMIT_MS);
    this.waiting = { requestId, timer };
    this.emit({ type: "running", id });
    worker.postMessage({ type: "run", requestId, id });
  }

  dispose() {
    this.disposed = true;
    this.terminate();
  }
}

const term = "text-ink-3";

export default function RelateConsole({ judge = false }: { judge?: boolean }) {
  const engine = useRef<Engine | null>(null);
  const [phase, setPhase] = useState<"loading" | "ready" | "failed">("loading");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [queries, setQueries] = useState<Prepared[]>([]);
  const [running, setRunning] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // One engine per mount. The cleanup terminates its worker, so closing the panel (or a StrictMode
  // remount) leaves nothing running and nothing that could still answer.
  useEffect(() => {
    const instance = new Engine((event) => {
      if (event.type === "loading") { setPhase("loading"); setFailure(null); setRunning(null); }
      else if (event.type === "ready") { setLoaded(event.loaded); setQueries(event.queries); setPhase("ready"); }
      else if (event.type === "failed") { setPhase("failed"); setLoaded(null); setRunning(null); setFailure(event.failure); }
      else if (event.type === "running") { setRunning(event.id); setNotice(null); }
      else if (event.type === "result") { setRunning(null); setResult(event.result); }
      else { setRunning(null); setResult(null); setNotice(event.message); }
    });
    engine.current = instance;
    instance.start();
    return () => { instance.dispose(); engine.current = null; };
  }, []);

  const busy = phase !== "ready" || running !== null;
  const title = (id: string) => queries.find((query) => query.id === id)?.title ?? id;
  const rowCount = result?.rows.length ?? 0;
  const runLine = running ? `Running: ${title(running)}`
    : result && !result.error ? `${title(result.id)}: ${rowCount} ${rowCount === 1 ? "row" : "rows"} in ${result.elapsedMs.toFixed(1)} ms`
    : "";

  return (
    <section aria-label="Relate in your browser" className="min-w-0" data-relate-state={phase}>
      <dl className="grid grid-cols-1 gap-x-6 gap-y-1 border-b border-line pb-4 text-[13.5px] sm:grid-cols-[auto_minmax(0,1fr)]">
        <dt className={term}>Engine</dt>
        <dd role="status" aria-live="polite" className="min-w-0 text-ink">
          {phase === "ready" && loaded ? (
            <>
              <span className="block text-[15px] font-medium">Relate compiled to WebAssembly, running in your browser</span>
              <span className="block text-ink-3">Relate {RELATE_WASM_VERSION} in a Web Worker, off the main thread. Loaded in {Math.round(loaded.loadMs)} ms.</span>
            </>
          ) : phase === "failed" ? <span className="text-risk-banned">Not running</span>
            : "Loading the engine and the decision layer in a Web Worker"}
        </dd>
        {loaded && (
          <>
            <dt className={cx(term, "mt-2 sm:mt-0")}>Graph</dt>
            <dd className="min-w-0 text-ink">
              <span data-relate-nodes={loaded.nodes}>{loaded.nodes} nodes</span> and <span data-relate-relationships={loaded.relationships}>{loaded.relationships} relationships</span>,
              counted by the engine. Version {loaded.graphVersion}.
            </dd>
            <dt className={cx(term, "mt-2 sm:mt-0")}>SHA-256</dt>
            <dd className="min-w-0">
              <span data-relate-sha256={loaded.sha256} className="block break-all font-mono text-[12.5px] text-ink">{loaded.sha256}</span>
              <span className="block text-risk-ok">Computed here from the {loaded.bytes.toLocaleString("en-GB")} bytes of decision.cypher. Matches decision.cypher.json.</span>
            </dd>
          </>
        )}
        {judge && <><dt className={cx(term, "mt-2 sm:mt-0")}>Parity</dt><dd className="min-w-0 text-ink">Native vs WASM: {paritySentence()}</dd></>}
      </dl>

      {failure && (
        <div className="mt-4" data-relate-failure>
          <ErrorNote message={failure.message} onRetry={() => engine.current?.start()} />
          {failure.sha256 && failure.expected && (
            <dl className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1 text-[13.5px] sm:grid-cols-[auto_minmax(0,1fr)]">
              <dt className={term}>Computed here</dt><dd className="min-w-0 break-all font-mono text-[12.5px] text-ink">{failure.sha256}</dd>
              <dt className={term}>Manifest</dt><dd className="min-w-0 break-all font-mono text-[12.5px] text-ink">{failure.expected}</dd>
            </dl>
          )}
        </div>
      )}

      {phase === "loading" && queries.length === 0 && <Skeleton className="mt-5 h-24" />}

      {queries.length > 0 && (
        <div className="mt-5">
          <h3 id="relate-queries-title" className="text-[14px] text-ink-3">Prepared queries. Each has a {QUERY_LIMIT_MS / 1000}-second limit.</h3>
          <ul aria-labelledby="relate-queries-title" className="mt-2 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            {queries.map((query) => (
              <li key={query.id} className="min-w-0">
                <button type="button" data-query-id={query.id} disabled={busy} aria-pressed={(running ?? result?.id) === query.id}
                  onClick={() => engine.current?.run(query.id)}
                  className="pill min-h-11 w-full px-4 py-2 text-left text-[14.5px] font-medium disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto">
                  {query.title}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <p role="status" aria-live="polite" data-relate-run className={cx("text-[14px] text-ink-2", runLine && "mt-5")}>{runLine}</p>
      {notice && <p role="alert" data-relate-notice className="mt-5 border-l-[3px] border-gold pl-3 text-[14.5px] text-ink">{notice}</p>}

      {result && (
        <div className="mt-3 min-w-0" data-relate-result={result.id} data-run={result.run} data-rows={rowCount} data-ms={result.elapsedMs.toFixed(1)}>
          <CypherBlock cypher={result.cypher}
            meta={result.error ? "Cypher" : `${rowCount} ${rowCount === 1 ? "row" : "rows"} in ${result.elapsedMs.toFixed(1)} ms`} />
          {result.error ? <div className="mt-3"><ErrorNote message={result.error} /></div> : (
            <div role="region" aria-label="Result rows" tabIndex={0}
              className="mt-3 max-h-[26rem] min-w-0 overflow-auto rounded-panel border border-line px-4 pb-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink">
              <Rows columns={result.columns} rows={result.rows} limit={50} />
            </div>
          )}
        </div>
      )}

      <p className="mt-6 text-[13.5px] text-ink-3">
        This copy holds the decision layer only. The full Act text and the screening engine stay on the API.
      </p>
    </section>
  );
}
