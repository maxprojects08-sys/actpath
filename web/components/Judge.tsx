"use client";

import { ChevronDown } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { bytes, ms } from "@/lib/format";
import type { BenchmarkResponse, ProvenancePayload, StoreStats } from "@/lib/types";
import { paritySentence, parityOk } from "./judge/Parity";
import { CypherBlock, Skeleton, cx } from "./ui";

export function QueryList({ provenance }: { provenance: ProvenancePayload }) {
  const [open, setOpen] = useState<number | null>(0);
  const max = Math.max(...provenance.queries.map((q) => q.ms), 1);
  return (
    <div>
      <p className="text-[15px] text-ink-2">
        <span className="font-semibold text-ink">{provenance.query_count} parameterised Cypher queries</span>, {ms(provenance.total_ms)} in the engine.
        {provenance.cached && " Served from the demo cache: the original queries and timings are shown."}
      </p>
      <ol className="mt-4 border-t border-line">
        {provenance.queries.map((q, i) => (
          <li key={q.name + i} className="border-b border-line">
            <button onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}
              className="grid w-full grid-cols-[1.75rem_minmax(0,1fr)_auto_1rem] items-center gap-x-3 py-3 text-left hover:bg-white/[0.04] sm:grid-cols-[1.75rem_minmax(0,1fr)_7rem_4.5rem_4.5rem_1rem]">
              <span className="text-right text-[12.5px] tabular-nums text-ink-3">{i + 1}</span>
              <span className="min-w-0 truncate font-mono text-[13px]">{q.name}</span>
              <span className="hidden sm:block" aria-hidden><span className="block h-1 bg-ink-3/60" style={{ width: `${Math.max(4, (q.ms / max) * 100)}%` }} /></span>
              <span className="hidden text-right text-[13px] tabular-nums text-ink-3 sm:block">{q.rows} {q.rows === 1 ? "row" : "rows"}</span>
              <span className="text-right text-[13px] tabular-nums">{ms(q.ms)}</span>
              <ChevronDown className={cx("size-4 text-ink-3 transition-transform", open === i && "rotate-180")} aria-hidden />
            </button>
            {open === i && <div className="pb-4"><CypherBlock cypher={q.cypher} meta={`${q.name}, ${q.rows} ${q.rows === 1 ? "row" : "rows"} in ${ms(q.ms)}`} /></div>}
          </li>
        ))}
      </ol>
    </div>
  );
}

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  return (
    <div className="grid grid-cols-[minmax(0,10rem)_1fr_3.5rem] items-center gap-3 text-[13px]">
      <span className="truncate font-mono text-[12.5px] text-ink-2">{label}</span>
      <span className="h-1 bg-line-2"><span className="block h-1 bg-gold" style={{ width: `${(value / max) * 100}%` }} /></span>
      <span className="text-right tabular-nums">{value.toLocaleString("en")}</span>
    </div>
  );
}

/** The store that answered. `compact` keeps only the facts list, for the home page. */
export function StorePanel({ compact = false }: { compact?: boolean }) {
  const [stats, setStats] = useState<StoreStats | null>(null);
  useEffect(() => { api.stats().then(setStats).catch(() => setStats(null)); }, []);
  if (!stats) return <Skeleton className={compact ? "h-48" : "h-72"} />;
  const layer = (title: string, data: StoreStats["decision_layer"], note: string) => {
    const entries = Object.entries(data.by_label).sort((a, b) => b[1] - a[1]).slice(0, 7);
    const max = Math.max(...entries.map((e) => e[1]));
    return (
      <div className="border-t border-line pt-4">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="text-[15px] font-semibold">{title}</h3>
          <div className="text-[13.5px] tabular-nums text-ink-3">{data.nodes.toLocaleString("en")} nodes</div>
        </div>
        <p className="mt-0.5 text-[13.5px] text-ink-3">{note}</p>
        <div className="mt-3 space-y-1.5">{entries.map(([label, value]) => <Bar key={label} label={label} value={value} max={max} />)}</div>
      </div>
    );
  };
  const special = stats.indexes.filter((i) => i.type === "VECTOR" || i.type === "FULLTEXT");
  const range = stats.indexes.filter((i) => i.type === "RANGE").length;
  const totalNodes = stats.decision_layer.nodes + stats.text_layer.nodes;
  const row = "grid grid-cols-[7rem_minmax(0,1fr)] gap-x-4 border-b border-line py-2";
  return (
    <div className="space-y-10">
      <div>
        <p className="text-[15px] text-ink-2">The whole store is one file, opened read-only.</p>
        <dl className="mt-3 border-t border-line text-[14px]">
          <div className={row}><dt className="text-ink-3">File</dt><dd className="font-mono text-[13px]">data/ai_act.rl, {bytes(stats.store.store_bytes)}</dd></div>
          <div className={row}><dt className="text-ink-3">Engine</dt><dd>Relate {stats.store.relate_version}</dd></div>
          <div className={row}><dt className="text-ink-3">Nodes</dt><dd className="tabular-nums">{totalNodes.toLocaleString("en")}</dd></div>
          <div className={row}><dt className="text-ink-3">Integrity</dt><dd className={stats.store.ok ? "text-risk-ok" : "text-risk-banned"}>{stats.store.ok ? "Matches the committed source" : "Does not match the committed source"}</dd></div>
          <div className={row}><dt className="text-ink-3">SHA-256</dt><dd className="truncate font-mono text-[12.5px]" title={stats.store.store_sha256}>{stats.store.store_sha256}</dd></div>
          <div className={row}><dt className="text-ink-3">Graph</dt><dd className="truncate font-mono text-[12.5px]">{stats.store.graph_version}</dd></div>
          <div className={row}><dt className="text-ink-3">WASM parity</dt><dd className={parityOk ? "text-ink" : "text-risk-banned"}>Native vs WASM: {paritySentence()}</dd></div>
          <div className={row}><dt className="text-ink-3">Check it</dt><dd className="font-mono text-[12.5px]">python scripts/verify_store.py</dd></div>
        </dl>
      </div>
      {!compact && <>
      <div className="grid grid-cols-1 gap-x-12 gap-y-8 md:grid-cols-2">
        {layer("Decision layer", stats.decision_layer, "Hand-checked legal rules: every node carries its exact citation.")}
        {layer("Official text layer", stats.text_layer, "The full AI Act wording, imported from EUR-Lex snapshots.")}
      </div>
      <div className="grid grid-cols-1 gap-x-12 gap-y-8 md:grid-cols-2">
        <div className="border-t border-line pt-4">
          <h3 className="text-[15px] font-semibold">Bridges between the two layers</h3>
          <ul className="mt-3 space-y-1 text-[13.5px]">
            {Object.entries(stats.cross_layer_relationships.by_type).map(([type, n]) => (
              <li key={type} className="flex justify-between gap-4"><span className="font-mono text-[12.5px]">{type}</span><span className="tabular-nums">{n}</span></li>
            ))}
          </ul>
        </div>
        <div className="border-t border-line pt-4">
          <h3 className="text-[15px] font-semibold">Indexes</h3>
          <ul className="mt-3 space-y-1 text-[13.5px]">
            {special.map((i) => <li key={i.name} className="flex justify-between gap-4"><span className="font-mono text-[12.5px]">{i.name}</span><span className="text-ink-3">{i.type.toLowerCase().replace("fulltext", "full-text")}</span></li>)}
            <li className="flex justify-between gap-4"><span>Uniqueness constraints</span><span className="tabular-nums">{range}</span></li>
          </ul>
        </div>
      </div>
      </>}
    </div>
  );
}

const CAPABILITIES: [string, string][] = [
  ["Embedded single file", "data/ai_act.rl ships in the repository. No server, no account, no API key."],
  ["Read-only connections", "The API opens the store read-only and reuses connections per worker."],
  ["Parameterised Cypher", "Every rule is a Cypher query with parameters, never string-built."],
  ["Native paths", "Each verdict and duty returns the path that proves it; /api/verify re-runs it."],
  ["Shortest paths and quantified patterns", "ANY SHORTEST and {1,4} patterns power the saved questions."],
  ["Vector and full-text indexes", "Hybrid retrieval suggests Annex III points; it never decides the risk class."],
  ["Bitemporal versions", "Old and new application dates live side by side, so you can ask what applied on any date."],
  ["Transactions", "Saved audits and rehearsed law updates run in transactions on a separate copy."],
  ["MCP", "Relate's own read-only MCP server lets an agent ask the same graph."],
];

export function Capabilities() {
  return (
    <dl className="grid grid-cols-1 gap-x-12 md:grid-cols-2">
      {CAPABILITIES.map(([title, body]) => (
        <div key={title} className="border-t border-line py-3">
          <dt className="text-[15px] font-medium">{title}</dt>
          <dd className="mt-0.5 text-[14px] leading-snug text-ink-2">{body}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Results() {
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [heldout, setHeldout] = useState<Awaited<ReturnType<typeof api.heldout>> | null>(null);
  useEffect(() => {
    api.benchmark().then(setBench).catch(() => setBench(null));
    api.heldout().then(setHeldout).catch(() => setHeldout(null));
  }, []);
  if (!bench) return <Skeleton className="h-56" />;
  const e = bench.evaluation;
  const rows: [string, string, string][] = [
    ["Verdicts correct on the authored set", `${e.verdict_correctness.count}/${e.verdict_correctness.total}`, "python -m scripts.run_eval"],
    ["Exact application dates", `${e.exact_application_dates.count}/${e.exact_application_dates.total}`, "python -m scripts.run_eval"],
    ["Legal traps fallen into", `${e.traps_fallen.count}/${e.traps_fallen.total}`, "python -m pytest tests/test_eval_traps.py"],
    ["Claims backed by a graph path", `${e.graph_backed_claims.count}/${e.graph_backed_claims.total}`, "python -m scripts.run_eval"],
    ["Parity with an independent engine", `${e.independent_engine_parity.count}/${e.independent_engine_parity.total}`, "python -m scripts.run_eval"],
    ["Commission guidance examples", `${bench.commission_examples.count}/${bench.commission_examples.total}`, "python -m scripts.run_commission_examples"],
  ];
  return (
    <div>
      <table className="w-full text-left text-[14px]">
        <caption className="sr-only">Measured results with reproduce commands</caption>
        <thead className="border-b border-white/20 text-[13px] text-ink-3"><tr><th className="py-2 pr-4 font-medium">Measure</th><th className="py-2 pr-4 font-medium">Result</th><th className="hidden py-2 font-medium md:table-cell">Reproduce</th></tr></thead>
        <tbody>
          {rows.map(([label, value, cmd]) => (
            <tr key={label} className="border-b border-line"><td className="py-2.5 pr-4">{label}</td><td className="py-2.5 pr-4 font-semibold tabular-nums">{value}</td><td className="hidden py-2.5 font-mono text-[12.5px] text-ink-3 md:table-cell">{cmd}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="py-3 text-[13.5px] text-ink-3">Read live from the generated reports in <code className="font-mono">submission/</code> through <code className="font-mono">/api/benchmark</code>.</p>
      {heldout && heldout.metrics.length > 0 && (
        <div className="mt-6 border-t border-line pt-4">
          <div className="text-[15px] font-semibold">Held-out descriptions written by another model (offline intake, no API key)</div>
          <p className="mt-1 max-w-[62ch] text-[14px] leading-relaxed text-ink-2">The plain-language intake often stops to ask one more fact instead of guessing, so exact verdicts without answering are low; the use it detects is usually right. Source: <code className="font-mono">{heldout.source}</code>.</p>
          <ul className="mt-3 grid grid-cols-1 gap-x-12 sm:grid-cols-2">
            {heldout.metrics.map((m) => (
              <li key={m.label} className="flex items-baseline justify-between gap-3 border-b border-line py-2 text-[14px]">
                <span className="text-ink-2">{m.label}</span><span className="font-semibold tabular-nums">{m.count}/{m.total}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function AgentPanel() {
  return (
    <div className="grid grid-cols-1 gap-x-12 gap-y-6 lg:grid-cols-2">
      <div>
        <p className="max-w-[62ch] text-[15px] leading-relaxed text-ink-2">Relate serves the same file over MCP with two read-only tools: get_schema and read_cypher. Any MCP client can then answer questions with checkable Cypher.</p>
        <ol className="mt-3 list-decimal space-y-1 pl-5 text-[14.5px] text-ink-2">
          <li>Install the Relate CLI and clone the repository.</li>
          <li>Check the tools: <code className="font-mono text-[12.5px]">python scripts/check_mcp.py</code></li>
          <li>Add the server to your agent, for example Claude Code.</li>
        </ol>
        <a className="mt-4 inline-flex min-h-11 items-center text-[14.5px] font-medium underline sm:min-h-0 decoration-gold decoration-2 underline-offset-4 hover:decoration-ink" href="https://github.com/maxprojects08-sys/actpath/blob/main/docs/AGENT_DEMO.md" target="_blank" rel="noreferrer">Full walkthrough and transcript</a>
      </div>
      <CypherBlock meta="terminal" cypher={"relate serve --mcp stdio --database ./data/ai_act.rl --read-only\n\nclaude mcp add --scope project --transport stdio actpath-relate -- \\\n  relate serve --mcp stdio --database ./data/ai_act.rl --read-only"} />
    </div>
  );
}
