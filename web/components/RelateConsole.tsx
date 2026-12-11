"use client";

/**
 * In-browser Relate console over the ActPath decision layer.
 *
 * Loads the Relate engine compiled to WebAssembly (@relate/relate-wasm 1.5.0, vendored unchanged under
 * /relate-wasm/ so the app has no new build dependency and no third-party CDN), checks the SHA-256 of /decision.cypher against
 * /decision.cypher.json, loads the 168-node decision layer into an in-memory database and runs the
 * visitor's Cypher locally. Nothing is sent to the API. Writes only change this tab's copy.
 *
 * Mount it anywhere client-side, e.g. `<RelateConsole />` inside the judge view.
 */

import { useEffect, useRef, useState, type FormEvent } from "react";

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

function cell(value: unknown): string {
  if (value === null || value === undefined) return "";
  return typeof value === "string" ? value : JSON.stringify(value);
}

export default function RelateConsole() {
  const db = useRef<WasmDb | null>(null);
  const [status, setStatus] = useState("Loading the Relate WebAssembly engine…");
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
    const envelope = JSON.parse(db.current.execute(query, null)) as Envelope;
    setResult(envelope);
  }

  return (
    <section className="space-y-4 rounded-3xl bg-card p-5 ring-1 ring-line sm:p-7">
      <header className="space-y-1">
        <h2 className="display text-[22px] font-semibold">Query the decision layer in your browser</h2>
        <p className="text-[15px] text-ink-2">
          {error ?? status}
          {manifest && (
            <> · {manifest.nodes} nodes, {manifest.relationships} relationships · graph {manifest.graph_version} ·
              SHA-256 {manifest.sha256.slice(0, 12)}… {verified ? "verified" : "does not match the manifest"}</>
          )}
        </p>
      </header>
      <div className="flex flex-wrap gap-2">
        {EXAMPLES.map((example) => (
          <button key={example.title} type="button" className="rounded-full bg-paper px-3.5 py-1.5 text-[13px] text-ink-2 ring-1 ring-line hover:ring-ink-3"
            onClick={() => { setQuery(example.cypher); setResult(null); }}>
            {example.title}
          </button>
        ))}
      </div>
      <form onSubmit={run} className="space-y-2">
        <textarea value={query} onChange={(e) => setQuery(e.target.value)} rows={6} spellCheck={false}
          aria-label="Cypher query" className="w-full rounded-2xl bg-ink p-4 font-mono text-[12.5px] leading-relaxed text-white focus:outline-none focus:ring-4 focus:ring-gold/40" />
        <button type="submit" disabled={!db.current} className="rounded-full bg-gold px-5 py-2 text-[14px] font-semibold text-ink disabled:opacity-50">
          Run locally
        </button>
      </form>
      {result?.error && <p className="text-sm text-red-700">{result.error}</p>}
      {result && !result.error && (
        <div className="overflow-x-auto">
          <p className="text-[12.5px] text-ink-3">{result.rows?.length ?? 0} row(s) in {(result.elapsed_ms ?? 0).toFixed(1)} ms</p>
          <table className="w-full text-left font-mono text-xs">
            <thead><tr>{result.columns?.map((column) => <th key={column} className="p-1">{column}</th>)}</tr></thead>
            <tbody>
              {result.rows?.map((row, index) => (
                <tr key={index} className="border-t">
                  {result.columns?.map((column) => <td key={column} className="p-1 align-top">{cell(row[column])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-[12.5px] text-ink-3">
        Legal information, not legal advice. This is a copy of the decision layer only; the full Act text and the
        screening engine stay on the API. Writes change only this tab&apos;s copy; reload to reset.
      </p>
    </section>
  );
}
