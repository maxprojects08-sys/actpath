"use client";

import { ChevronDown, Database, Terminal } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { bytes, ms } from "@/lib/format";
import type { BenchmarkResponse, ProvenancePayload, StoreStats } from "@/lib/types";
import { CypherBlock, Pill, Skeleton, cx } from "./ui";

export function QueryList({ provenance }: { provenance: ProvenancePayload }) {
  const [open, setOpen] = useState<number | null>(0);
  const max = Math.max(...provenance.queries.map((q) => q.ms), 1);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 text-[13px] text-ink-2">
        <Pill className="bg-ink text-white">{provenance.query_count} parameterised Cypher queries</Pill>
        <Pill className="bg-line-2">{ms(provenance.total_ms)} total in the engine</Pill>
        {provenance.cached && <Pill className="bg-gold-soft text-gold-ink">Served from the demo cache: original queries and timings shown</Pill>}
      </div>
      <ol className="mt-4 divide-y divide-line-2 rounded-2xl bg-card ring-1 ring-line">
        {provenance.queries.map((q, i) => (
          <li key={q.name + i}>
            <button onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i} className="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-paper">
              <span className="w-5 text-right font-mono text-[12px] text-ink-3">{i + 1}</span>
              <span className="min-w-0 flex-1 truncate font-mono text-[13px]">{q.name}</span>
              <span className="hidden w-28 sm:block" aria-hidden><span className="block h-1.5 rounded-full bg-gold" style={{ width: `${Math.max(4, (q.ms / max) * 100)}%` }} /></span>
              <span className="w-16 text-right font-mono text-[12px] text-ink-3">{q.rows} rows</span>
              <span className="w-16 text-right font-mono text-[12px]">{ms(q.ms)}</span>
              <ChevronDown className={cx("size-4 text-ink-3 transition-transform", open === i && "rotate-180")} aria-hidden />
            </button>
            {open === i && <div className="px-4 pb-4"><CypherBlock cypher={q.cypher} meta={`${q.name} · ${q.rows} rows · ${ms(q.ms)}`} /></div>}
          </li>
        ))}
      </ol>
    </div>
  );
}

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  return (
    <div className="grid grid-cols-[minmax(0,9rem)_1fr_3rem] items-center gap-3 text-[12.5px]">
      <span className="truncate font-mono text-ink-2">{label}</span>
      <span className="h-1.5 rounded-full bg-line-2"><span className="block h-1.5 rounded-full bg-ink" style={{ width: `${(value / max) * 100}%` }} /></span>
      <span className="text-right font-mono tabular-nums">{value.toLocaleString("en")}</span>
    </div>
  );
}

export function StorePanel() {
  const [stats, setStats] = useState<StoreStats | null>(null);
  useEffect(() => { api.stats().then(setStats).catch(() => setStats(null)); }, []);
  if (!stats) return <Skeleton className="h-72" />;
  const layer = (title: string, data: StoreStats["decision_layer"], note: string) => {
    const entries = Object.entries(data.by_label).sort((a, b) => b[1] - a[1]).slice(0, 7);
    const max = Math.max(...entries.map((e) => e[1]));
    return (
      <div className="rounded-2xl bg-card p-5 ring-1 ring-line">
        <div className="flex items-baseline justify-between gap-2">
          <div className="text-[14.5px] font-medium">{title}</div>
          <div className="font-mono text-[12.5px] text-ink-3">{data.nodes.toLocaleString("en")} nodes</div>
        </div>
        <p className="mt-0.5 text-[12.5px] text-ink-3">{note}</p>
        <div className="mt-3 space-y-1.5">{entries.map(([label, value]) => <Bar key={label} label={label} value={value} max={max} />)}</div>
      </div>
    );
  };
  const special = stats.indexes.filter((i) => i.type === "VECTOR" || i.type === "FULLTEXT");
  const range = stats.indexes.filter((i) => i.type === "RANGE").length;
  const totalNodes = stats.decision_layer.nodes + stats.text_layer.nodes;
  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-ink p-5 text-white">
        <div className="flex items-center gap-2 text-[13px] text-white/70"><Database className="size-4" aria-hidden /> The whole store is one file, opened read-only</div>
        <div className="mt-2 font-mono text-[15px]">data/ai_act.rl</div>
        <dl className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1.5 font-mono text-[12px] sm:grid-cols-2">
          <div className="flex justify-between gap-2"><dt className="text-white/60">size</dt><dd>{bytes(stats.store.store_bytes)}</dd></div>
          <div className="flex justify-between gap-2"><dt className="text-white/60">Relate</dt><dd>{stats.store.relate_version}</dd></div>
          <div className="flex justify-between gap-2"><dt className="text-white/60">nodes</dt><dd>{totalNodes.toLocaleString("en")}</dd></div>
          <div className="flex justify-between gap-2"><dt className="text-white/60">integrity</dt><dd className={stats.store.ok ? "text-emerald-300" : "text-rose-300"}>{stats.store.ok ? "matches source" : "mismatch"}</dd></div>
          <div className="col-span-full flex justify-between gap-2"><dt className="text-white/60">sha256</dt><dd className="truncate pl-4">{stats.store.store_sha256}</dd></div>
          <div className="col-span-full flex justify-between gap-2"><dt className="text-white/60">graph</dt><dd className="truncate pl-4">{stats.store.graph_version}</dd></div>
        </dl>
        <div className="mt-4 flex items-center gap-2 rounded-lg bg-white/10 px-3 py-2 font-mono text-[12px]"><Terminal className="size-3.5 shrink-0" aria-hidden /> python scripts/verify_store.py</div>
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {layer("Decision layer", stats.decision_layer, "Hand-checked legal rules: every node carries its exact citation.")}
        {layer("Official text layer", stats.text_layer, "The full AI Act wording, imported from EUR-Lex snapshots.")}
      </div>
      <div className="rounded-2xl bg-card p-5 ring-1 ring-line">
        <div className="text-[14.5px] font-medium">Bridges between the two layers</div>
        <div className="mt-3 flex flex-wrap gap-2">
          {Object.entries(stats.cross_layer_relationships.by_type).map(([type, n]) => (
            <Pill key={type} className="bg-line-2 font-mono">{type} {n}</Pill>
          ))}
        </div>
        <div className="mt-4 text-[14.5px] font-medium">Indexes</div>
        <div className="mt-2 flex flex-wrap gap-2">
          {special.map((i) => <Pill key={i.name} className="bg-gold-soft font-mono text-gold-ink">{i.type} {i.name}</Pill>)}
          <Pill className="bg-line-2 font-mono">{range} uniqueness constraints</Pill>
        </div>
      </div>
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
    <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {CAPABILITIES.map(([title, body]) => (
        <li key={title} className="rounded-2xl bg-card p-4 ring-1 ring-line">
          <div className="text-[14px] font-medium">{title}</div>
          <div className="mt-1 text-[13px] leading-snug text-ink-3">{body}</div>
        </li>
      ))}
    </ul>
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
    <div className="overflow-hidden rounded-2xl bg-card ring-1 ring-line">
      <table className="w-full text-left text-[13.5px]">
        <caption className="sr-only">Measured results with reproduce commands</caption>
        <thead className="bg-paper text-[12px] text-ink-3"><tr><th className="px-4 py-2 font-medium">Measure</th><th className="px-4 py-2 font-medium">Result</th><th className="hidden px-4 py-2 font-medium md:table-cell">Reproduce</th></tr></thead>
        <tbody className="divide-y divide-line-2">
          {rows.map(([label, value, cmd]) => (
            <tr key={label}><td className="px-4 py-2.5">{label}</td><td className="px-4 py-2.5 font-mono font-semibold">{value}</td><td className="hidden px-4 py-2.5 font-mono text-[12px] text-ink-3 md:table-cell">{cmd}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-line-2 px-4 py-3 text-[12.5px] text-ink-3">Read live from the generated reports in <code className="font-mono">submission/</code> through <code className="font-mono">/api/benchmark</code>.</p>
      {heldout && heldout.metrics.length > 0 && (
        <div className="border-t border-line bg-paper/60 px-4 py-4">
          <div className="text-[13.5px] font-medium">Held-out descriptions written by another model (offline intake, no API key)</div>
          <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-ink-3">The plain-language intake often stops to ask one more fact instead of guessing, so exact verdicts without answering are low; the use it detects is usually right. Source: <code className="font-mono">{heldout.source}</code>.</p>
          <ul className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {heldout.metrics.map((m) => (
              <li key={m.label} className="flex items-baseline justify-between gap-3 rounded-lg bg-card px-3 py-2 text-[13px] ring-1 ring-line-2">
                <span className="text-ink-2">{m.label}</span><span className="font-mono font-semibold">{m.count}/{m.total}</span>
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
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <div className="rounded-2xl bg-card p-5 ring-1 ring-line">
        <div className="text-[14.5px] font-medium">Ask the graph with an agent</div>
        <p className="mt-1 text-[13.5px] text-ink-3">Relate serves the same file over MCP with two read-only tools: get_schema and read_cypher. Any MCP client can then answer questions with checkable Cypher.</p>
        <ol className="mt-3 list-decimal space-y-1 pl-5 text-[13.5px] text-ink-2">
          <li>Install the Relate CLI and clone the repository.</li>
          <li>Check the tools: <code className="font-mono text-[12.5px]">python scripts/check_mcp.py</code></li>
          <li>Add the server to your agent, for example Claude Code.</li>
        </ol>
        <a className="mt-3 inline-block text-[13.5px] font-medium underline underline-offset-2" href="https://github.com/maxprojects08-sys/actpath/blob/main/docs/AGENT_DEMO.md" target="_blank" rel="noreferrer">Full walkthrough and transcript</a>
      </div>
      <CypherBlock meta="terminal" cypher={"relate serve --mcp stdio --database ./data/ai_act.rl --read-only\n\nclaude mcp add --scope project --transport stdio actpath-relate -- \\\n  relate serve --mcp stdio --database ./data/ai_act.rl --read-only"} />
    </div>
  );
}
