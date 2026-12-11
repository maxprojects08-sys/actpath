"use client";

/**
 * In-browser Relate console over the ActPath decision layer.
 *
 * Loads the Relate engine compiled to WebAssembly (@relate/relate-wasm 1.5.0, vendored unchanged under
 * /relate-wasm/ so the app has no new build dependency and no third-party CDN), checks the SHA-256 of /decision.cypher against
 * /decision.cypher.json, loads the 168-node decision layer into an in-memory database and runs the
 * visitor's Cypher locally. Nothing is sent to the API. Writes only change this tab's copy.
 *
 * r4: no longer mounted in Explore. A heavy query (e.g. an unbounded variable-length path) runs
 * synchronously on the main thread, grew the tab past 4 GB and trapped the engine ("unreachable"); every
 * later call then threw. It is kept because the WASM parity record (scripts/parity_wasm.py) cites it, and
 * a trap now ends in a short message instead of an uncaught error.
 */

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button, ErrorNote, cx } from "./ui";
import { paritySentence } from "./judge/Parity";
import Rows from "./explore/Rows";

const RELATE_WASM_VERSION = "1.5.0";
const RELATE_WASM_URL = "/relate-wasm/relate.js";

const EXAMPLES: { title: string; cypher: string }[] = [
  {
    title: "Why is CV ranking high-risk, and from when?",
    cypher:
      "MATCH p=(point:AnnexIIIPoint {point_code: '4(a)'})-[:PART_OF]->(area:AnnexIIIArea)\n" +
      "      -[:CLASSIFIED_AS]->(risk:RiskCategory)-[:APPLIES_FROM]->(date:ApplicationDate {schedule: 'annex_iii'})\n" +
      "WHERE NOT EXISTS { MATCH (date)-[:SUPERSEDED_BY]->(:ApplicationDate) }\n" +
      "RETURN [n IN nodes(p) | n.id] AS path, risk.title AS verdict, date.effective_date AS applies_from",
  },
  {
    title: "Which deployer duties does the graph link to point 4(a)?",
    cypher:
      "MATCH (:AnnexIIIPoint {point_code: '4(a)'})-[:PART_OF]->(:AnnexIIIArea)-[:CLASSIFIED_AS]->(:RiskCategory)\n" +
      "      -[:REQUIRES]->(duty:Obligation)-[:BINDS]->(:Role {intake_code: 'deployer'})\n" +
      "// Some of these apply only in conditions the full screening checks (e.g. public bodies).\n" +
      "RETURN duty.id AS duty, duty.article AS article, duty.source AS source ORDER BY article",
  },
  {
    title: "Which date did the Digital Omnibus move?",
    cypher:
      "MATCH (old:ApplicationDate)-[:SUPERSEDED_BY]->(current:ApplicationDate)\n" +
      "RETURN old.schedule AS schedule, old.effective_date AS original, current.effective_date AS current",
  },
];

interface Manifest { file: string; sha256: string; bytes: number; graph_version: string; nodes: number; relationships: number }
interface Envelope { columns?: string[]; rows?: Record<string, unknown>[]; error?: string | null; elapsed_ms?: number }
interface WasmDb { execute(query: string, params?: string | null): string; executeScript(script: string, params?: string | null): string[] }
interface WasmModule { default: (input?: unknown) => Promise<unknown>; RelateDb: new () => WasmDb }

async function sha256Hex(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
}


export default function RelateConsole({ judge = false, bare = false }: { judge?: boolean;
  /** Inside a panel that already names it: no card, no heading. */
  bare?: boolean }) {
  const db = useRef<WasmDb | null>(null);
  const [status, setStatus] = useState("Loading the Relate WebAssembly engine");
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [verified, setVerified] = useState<boolean | null>(null);
  const [query, setQuery] = useState(EXAMPLES[0].cypher);
  const [result, setResult] = useState<Envelope | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const [module, script, meta] = await Promise.all([
          import(/* webpackIgnore: true */ RELATE_WASM_URL) as Promise<WasmModule>,
          fetch("/decision.cypher").then((r) => r.text()),
          fetch("/decision.cypher.json").then((r) => r.json() as Promise<Manifest>),
        ]);
        const digest = await sha256Hex(script);
        await module.default();
        const database = new module.RelateDb();
        const failed = database.executeScript(script, null)
          .map((raw) => (JSON.parse(raw) as Envelope).error).find(Boolean);
        if (failed) throw new Error(`Loading the decision layer failed: ${failed}`);
        if (!live) return;
        db.current = database;
        setManifest(meta);
        setVerified(digest === meta.sha256);
        setStatus(`Relate ${RELATE_WASM_VERSION} (WebAssembly) running in this tab`);
      } catch (e) {
        if (live) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => { live = false; };
  }, []);

  function run(event?: FormEvent) {
    event?.preventDefault();
    if (!db.current) return;
    try {
      setResult(JSON.parse(db.current.execute(query, null)) as Envelope);
    } catch {
      // A WebAssembly trap leaves the engine unusable: drop it rather than throw on every later run.
      db.current = null;
      setResult(null);
      setError("The in-browser engine stopped on that query. Reload the page to start it again.");
    }
  }

  return (
    <section className={bare ? "max-w-5xl" : "glass max-w-5xl rounded-[36px] p-6 sm:p-10"} {...(bare ? { "aria-label": "Query the decision layer in your browser" } : { "aria-labelledby": "console-title" })}>
      {!bare && <>
        <h2 id="console-title" className="display text-[28px] leading-tight text-ink sm:text-[36px]">Query the decision layer in your browser</h2>
        <p className="mt-2 max-w-[62ch] text-[15.5px] leading-relaxed text-ink-2">
          The Relate engine runs here as WebAssembly on a copy of the legal rules. Nothing you type is sent to a server.
        </p>
      </>}
      <dl className={bare ? "grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1 border-b border-line pb-3 text-[13.5px]" : "mt-4 grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1 border-y border-line py-3 text-[13.5px]"} aria-live="polite">
        <dt className="text-ink-3">Engine</dt><dd className={error ? "text-risk-banned" : "text-ink"}>{error ?? status}</dd>
        {manifest && (
          <>
            <dt className="text-ink-3">Graph</dt><dd>{manifest.nodes} nodes and {manifest.relationships} relationships, version {manifest.graph_version}</dd>
            <dt className="text-ink-3">Integrity</dt>
            <dd className={verified ? "text-risk-ok" : "text-risk-banned"}>
              SHA-256 <span className="font-mono text-[12.5px]">{manifest.sha256.slice(0, 12)}</span> {verified ? "matches the published manifest" : "does not match the manifest"}
            </dd>
          </>
        )}
        {judge && (
          <><dt className="text-ink-3">Parity</dt><dd>Native vs WASM: {paritySentence()}</dd></>
        )}
      </dl>
      <div className="mt-6">
        <p className="text-[14px] text-ink-3">Start from an example</p>
        <ul className="mt-1">
          {EXAMPLES.map((example) => {
            const on = query === example.cypher;
            return (
              <li key={example.title}>
                <button type="button" aria-pressed={on} onClick={() => { setQuery(example.cypher); setResult(null); }}
                  className={cx("block min-h-11 w-full border-l-[3px] py-2 pl-3 sm:min-h-0 sm:py-1.5 text-left text-[15px] transition-colors", on ? "border-gold font-medium text-ink" : "border-transparent text-ink-2 hover:text-ink")}>
                  {example.title}
                </button>
              </li>
            );
          })}
        </ul>
      </div>
      <form onSubmit={run} className="mt-5">
        <label htmlFor="cypher-input" className="sr-only">Cypher query</label>
        <textarea id="cypher-input" value={query} onChange={(e) => setQuery(e.target.value)} rows={7} spellCheck={false}
          className="block w-full rounded-panel bg-code p-4 font-mono text-[12.5px] leading-relaxed text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink" />
        <div className="mt-3 flex flex-wrap items-center gap-4">
          <Button type="submit" className="min-h-11" disabled={!db.current}>Run in this tab</Button>
          {result && !result.error && <span className="text-[14px] text-ink-3">{result.rows?.length ?? 0} {(result.rows?.length ?? 0) === 1 ? "row" : "rows"} in {(result.elapsed_ms ?? 0).toFixed(1)} ms</span>}
        </div>
      </form>
      {result?.error && <div className="mt-4"><ErrorNote message={result.error} /></div>}
      {result && !result.error && (result.columns?.length ?? 0) > 0 && (
        <div className="mt-5">
          <Rows columns={result.columns ?? []} rows={(result.rows ?? []) as Record<string, unknown>[]} limit={200} mono />
        </div>
      )}
      <p className="mt-6 text-[13.5px] text-ink-3">
        This copy holds the decision layer only; the full Act text and the screening engine stay on the API. Writes change only
        this tab&apos;s copy: reload the page to reset it.
      </p>
    </section>
  );
}
