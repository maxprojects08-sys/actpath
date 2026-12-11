"use client";

import { motion } from "framer-motion";
import { ArrowLeft, ArrowRight, ChevronRight, ExternalLink, Loader2, Play, Search, Sparkles, TerminalSquare } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { ms } from "@/lib/format";
import type { ActNodeResponse, ActSearchResponse, ExploreQuery, ExploreRunResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import { StorePanel } from "./Judge";
import { CypherBlock, ErrorNote, Pill, Skeleton, Tabs, cx } from "./ui";

// The WebAssembly engine loads only when this tab opens.
const RelateConsole = dynamic(() => import("./RelateConsole"), { ssr: false, loading: () => <Skeleton className="h-64" /> });

/** Break the official wording at its own numbered paragraphs and lettered points for reading. */
function paragraphs(text: string): string[] {
  return text
    .replace(/ (\d{1,2})\. (?=[A-Z])/g, "\n$1. ")
    .replace(/ \(([a-z]|[ivx]+)\) (?=[a-z])/g, "\n($1) ")
    .split("\n").map((p) => p.trim()).filter(Boolean);
}

const SUGGESTIONS = ["human oversight", "emotion recognition", "deployers inform workers", "fines", "general-purpose AI model"];

function ActReader({ id, judge, onOpen }: { id: string; judge: boolean; onOpen: (id: string) => void }) {
  const [node, setNode] = useState<ActNodeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setNode(null); setError(null);
    api.actNode(id).then((n) => { if (live) setNode(n); }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [id]);
  if (error) return <ErrorNote message={error} />;
  if (!node) return <div className="space-y-3"><Skeleton className="h-8 w-1/2" /><Skeleton className="h-40" /></div>;
  const link = (ref: { id: string; reference: string; title: string }) => (
    <button key={ref.id} onClick={() => onOpen(ref.id)} className="inline-flex max-w-full items-center gap-1 rounded-full bg-paper px-2.5 py-1 text-left text-[12.5px] ring-1 ring-line hover:ring-ink-3">
      <span className="font-mono">{ref.reference || ref.id}</span>
      {ref.title && ref.title !== ref.reference && <span className="truncate text-ink-3">{ref.title}</span>}
    </button>
  );
  return (
    <motion.article key={node.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="rounded-3xl bg-card p-6 ring-1 ring-line sm:p-8">
      <nav aria-label="Where this sits in the Act" className="flex flex-wrap items-center gap-1 text-[12.5px] text-ink-3">
        {node.ancestors.map((a) => (
          <span key={a.id} className="inline-flex items-center gap-1">
            <button onClick={() => onOpen(a.id)} className="hover:text-ink hover:underline">{a.reference}</button>
            <ChevronRight className="size-3" aria-hidden />
          </span>
        ))}
        <span className="text-ink">{node.reference}</span>
      </nav>
      <h2 className="display mt-3 text-[26px] font-semibold leading-tight">{node.title && node.title !== node.reference ? node.title : node.reference}</h2>
      <div className="mt-4 max-w-[68ch] space-y-3 text-[16px] leading-[1.7]">
        {paragraphs(node.text).map((p, i) => <p key={i} className={/^\([a-z]+\)/.test(p) ? "pl-6" : undefined}>{p}</p>)}
      </div>
      {node.source_url && (
        <a href={node.source_url} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1 text-[13.5px] font-medium underline underline-offset-2">
          Official text on EUR-Lex <ExternalLink className="size-3.5" aria-hidden />
        </a>
      )}
      {node.grounds_duties.length > 0 && (
        <div className="mt-6 rounded-2xl bg-gold-soft p-4 ring-1 ring-gold/30">
          <div className="text-[13.5px] font-medium text-gold-ink">This wording creates {node.grounds_duties.length === 1 ? "a duty" : `${node.grounds_duties.length} duties`} in ActPath</div>
          <ul className="mt-2 space-y-1 text-[14px]">
            {node.grounds_duties.map((d) => <li key={d.id} className="flex justify-between gap-3"><span>{d.plain_title}</span><span className="font-mono text-[12px] text-ink-3">{d.article}</span></li>)}
          </ul>
        </div>
      )}
      {node.children.length > 0 && (
        <div className="mt-6"><div className="text-[13px] font-medium text-ink-2">Contains</div><div className="mt-2 flex flex-wrap gap-1.5">{node.children.slice(0, 30).map(link)}</div></div>
      )}
      {node.refers_to.length > 0 && (
        <div className="mt-5"><div className="text-[13px] font-medium text-ink-2">Refers to</div><div className="mt-2 flex flex-wrap gap-1.5">{node.refers_to.map(link)}</div></div>
      )}
      {node.referred_by.length > 0 && (
        <div className="mt-5"><div className="text-[13px] font-medium text-ink-2">Referred to by</div><div className="mt-2 flex flex-wrap gap-1.5">{node.referred_by.map(link)}</div></div>
      )}
      {judge && (
        <div className="mt-6 space-y-3">
          {node.steps.map((s, i) => <CypherBlock key={i} cypher={s.cypher} params={s.params} meta={`${s.rows} rows · ${ms(s.ms)}`} />)}
        </div>
      )}
    </motion.article>
  );
}

function ActSearch({ judge }: { judge: boolean }) {
  const [q, setQ] = useState("");
  const [result, setResult] = useState<ActSearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [trail, setTrail] = useState<string[]>([]);

  const run = async (text: string) => {
    setQ(text); setLoading(true); setError(null); setTrail([]);
    try { setResult(await api.actSearch(text)); } catch (e) { setError(e instanceof Error ? e.message : "Search failed."); }
    finally { setLoading(false); }
  };
  // Open on a real search so the page shows the text layer at once.
  useEffect(() => { void run("human oversight"); }, []);
  const submit = (e: FormEvent) => { e.preventDefault(); if (q.trim().length >= 2) void run(q.trim()); };
  const open = (id: string) => setTrail((t) => [...t, id]);
  const current = trail[trail.length - 1];

  return (
    <div>
      <form onSubmit={submit} role="search"
        className="group relative flex items-center gap-2 rounded-[22px] bg-card p-2 pl-5 shadow-[0_24px_60px_-34px_rgba(22,33,59,0.55)] ring-1 ring-line transition-shadow focus-within:ring-4 focus-within:ring-gold/60">
        <label htmlFor="act-q" className="sr-only">Search the AI Act</label>
        <Search className="size-5 shrink-0 text-gold" aria-hidden />
        <input id="act-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search the official wording"
          className="min-w-0 flex-1 bg-transparent py-3 text-[17px] placeholder:text-ink-3 focus-visible:outline-none sm:text-[18px]" />
        {q && <button type="button" onClick={() => setQ("")} className="hidden rounded-full px-2 py-1 text-[13px] text-ink-3 hover:text-ink sm:block" aria-label="Clear search">Clear</button>}
        <button type="submit" disabled={q.trim().length < 2 || loading}
          className="inline-flex h-12 items-center gap-2 rounded-2xl bg-ink px-5 text-[15px] font-semibold text-white transition-colors hover:bg-[#22305a] disabled:bg-line-2 disabled:text-ink-3">
          {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <><span className="hidden sm:inline">Search</span><ArrowRight className="size-4 sm:hidden" aria-hidden /></>}
        </button>
      </form>
      <div className="mt-4 flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => {
          const on = result?.query === s;
          return (
            <button key={s} onClick={() => { setQ(s); void run(s); }}
              className={cx("rounded-full px-3.5 py-1.5 text-[13.5px] transition-colors", on ? "bg-ink text-white" : "bg-card text-ink-2 ring-1 ring-line hover:text-ink hover:ring-ink-3")}>{s}</button>
          );
        })}
      </div>
      {error && <div className="mt-4"><ErrorNote message={error} /></div>}
      {result && (
        <div className="mt-6 grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
          <div>
            <div className="text-[13px] text-ink-3">{result.hits.length} passages{judge && ` · ${ms(result.steps[0].ms)} full-text index`}</div>
            <ul className="mt-2 space-y-2">
              {result.hits.map((hit) => (
                <li key={hit.id}>
                  <button onClick={() => { setTrail([hit.id]); if (window.innerWidth < 1024) setTimeout(() => document.getElementById("act-reader")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50); }} aria-current={trail[0] === hit.id}
                    className={cx("w-full rounded-2xl bg-card p-4 text-left ring-1 transition-shadow", trail[0] === hit.id ? "ring-2 ring-ink" : "ring-line hover:ring-ink-3")}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[14.5px] font-semibold">{hit.reference}</span>
                      {judge && <span className="font-mono text-[11px] text-ink-3">score {hit.score.toFixed(2)}</span>}
                    </div>
                    <p className="mt-1.5 line-clamp-2 text-[14px] leading-snug text-ink-2">{mark(hit.snippet, result.query)}</p>
                  </button>
                </li>
              ))}
            </ul>
            {judge && <CypherBlock className="mt-4" cypher={result.steps[0].cypher} params={result.steps[0].params} meta={`full-text · ${result.steps[0].rows} rows · ${ms(result.steps[0].ms)}`} />}
          </div>
          <div id="act-reader" className="scroll-mt-20 lg:sticky lg:top-24 lg:self-start">
            {trail.length > 1 && <button onClick={() => setTrail(trail.slice(0, -1))} className="mb-3 inline-flex items-center gap-1 text-[13px] text-ink-3 hover:text-ink"><ArrowLeft className="size-3.5" aria-hidden /> Back</button>}
            {current ? <ActReader id={current} judge={judge} onOpen={open} /> : (
              <div className="grid h-full min-h-48 place-items-center rounded-3xl border border-dashed border-line p-8 text-center text-[14px] text-ink-3">Pick a passage to read it in context and follow its references.</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function rowsTable(rows: Record<string, unknown>[]) {
  const columns = Object.keys(rows[0] ?? {}).filter((c) => !["p", "q"].includes(c));
  if (!columns.length) return null;
  return (
    <div className="overflow-x-auto rounded-2xl bg-card ring-1 ring-line">
      <table className="w-full text-left text-[13px]">
        <thead className="bg-paper text-[12px] text-ink-3"><tr>{columns.map((c) => <th key={c} className="px-3 py-2 font-mono font-medium">{c}</th>)}</tr></thead>
        <tbody className="divide-y divide-line-2">
          {rows.slice(0, 20).map((row, i) => (
            <tr key={i}>{columns.map((c) => <td key={c} className="max-w-[28rem] px-3 py-2 align-top">{typeof row[c] === "object" ? JSON.stringify(row[c]) : String(row[c] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SavedQuestions() {
  const [queries, setQueries] = useState<ExploreQuery[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [run, setRun] = useState<ExploreRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.exploreQueries().then((r) => setQueries(r.queries)).catch((e: Error) => setError(e.message)); }, []);

  const execute = async (id: string) => {
    setSelected(id); setLoading(true); setError(null); setRun(null);
    try { setRun(await api.exploreRun(id)); } catch (e) { setError(e instanceof Error ? e.message : "The query failed."); }
    finally { setLoading(false); }
  };
  const query = queries?.find((q) => q.id === selected);

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
      <ul className="space-y-2">
        {!queries && [0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-16" />)}
        {queries?.map((q) => (
          <li key={q.id}>
            <button onClick={() => void execute(q.id)} aria-current={selected === q.id}
              className={cx("flex w-full items-start gap-3 rounded-2xl bg-card p-4 text-left ring-1 transition-shadow", selected === q.id ? "ring-2 ring-ink" : "ring-line hover:ring-ink-3")}>
              <span className={cx("mt-0.5 grid size-7 shrink-0 place-items-center rounded-full", selected === q.id ? "bg-gold text-ink" : "bg-line-2 text-ink-2")}><Play className="size-3.5" aria-hidden /></span>
              <span><span className="block text-[14.5px] font-medium">{q.title}</span><span className="mt-0.5 block text-[13px] text-ink-3">{q.description}</span></span>
            </button>
          </li>
        ))}
      </ul>
      <div className="min-w-0 space-y-4">
        {error && <ErrorNote message={error} />}
        {!selected && <div className="grid min-h-48 place-items-center rounded-3xl border border-dashed border-line p-8 text-center text-[14px] text-ink-3">Run a saved question to see its Cypher, the rows it returns, the paths it walked and how long it took.</div>}
        {query && <CypherBlock cypher={run?.cypher ?? query.cypher} params={query.params} meta={run ? `${run.rows.length} rows · ${ms(run.elapsed_ms)}` : "running…"} />}
        {loading && <Skeleton className="h-40" />}
        {run && (
          <>
            {run.graph.nodes.length > 0 && <EvidenceGraph nodes={run.graph.nodes} edges={run.graph.edges} height={380} label="Paths returned by the query" />}
            {rowsTable(run.rows)}
          </>
        )}
      </div>
    </div>
  );
}

/** Highlights the searched words in a snippet so the eye lands on the match. */
function mark(text: string, query: string) {
  const words = query.split(/\s+/).filter((w) => w.length >= 3).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return text;
  return text.split(new RegExp(`(${words.join("|")})`, "gi")).map((part, i) =>
    i % 2 ? <mark key={i} className="rounded bg-gold-soft px-0.5 text-ink">{part}</mark> : part);
}

export default function Explore({ judge }: { judge: boolean }) {
  const [tab, setTab] = useState<"act" | "questions" | "browser">("act");
  return (
    <div className="mx-auto max-w-6xl px-5 pt-10 sm:px-8">
      <h1 className="display text-[34px] font-semibold leading-tight sm:text-[44px]">Explore the whole Act</h1>
      <p className="mt-2 max-w-2xl text-[16px] text-ink-2">Search the official wording and see which duties each paragraph creates.</p>
      <Tabs variant="bar" className="mt-6" group="explore" label="Explore" value={tab} onChange={setTab}
        items={[{ id: "act", label: "Search the official text", icon: Search }, { id: "questions", label: "Saved graph questions", icon: Sparkles },
          { id: "browser", label: "Run it in your browser", icon: TerminalSquare }]} />
      <div className="mt-6" role="tabpanel">{tab === "act" ? <ActSearch judge={judge} /> : tab === "questions" ? <SavedQuestions /> : <RelateConsole />}</div>
      {judge && (
        <section className="mt-16" aria-labelledby="store-h">
          <Pill className="bg-ink text-white">Under the hood</Pill>
          <h2 id="store-h" className="display mt-3 text-[26px] font-semibold">The Relate store</h2>
          <div className="mt-5"><StorePanel /></div>
        </section>
      )}
    </div>
  );
}
