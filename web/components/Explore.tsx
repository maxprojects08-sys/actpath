"use client";

import { ChevronRight } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { ms } from "@/lib/format";
import type { ActNodeResponse, ActSearchResponse, ExploreQuery, ExploreRunResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import { StorePanel } from "./Judge";
import VerdictPath, { useMedia } from "./result/VerdictPath";
import { CypherBlock, ErrorNote, Skeleton, Tabs, cx } from "./ui";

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

const linkStyle = "underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink";

function RefList({ title, refs, onOpen, limit = 40 }: { title: string; refs: { id: string; reference: string; title: string }[]; onOpen: (id: string) => void; limit?: number }) {
  if (!refs.length) return null;
  return (
    <div className="grid grid-cols-1 gap-x-6 gap-y-1 border-t border-line py-3 sm:grid-cols-[8.5rem_minmax(0,1fr)]">
      <div className="text-[13.5px] text-ink-3">{title}</div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1">
        {refs.slice(0, limit).map((ref) => (
          <li key={ref.id}>
            <button onClick={() => onOpen(ref.id)} className={cx("cite text-left text-[14.5px] text-ink-2", linkStyle)} title={ref.title && ref.title !== ref.reference ? ref.title : undefined}>
              {ref.reference || ref.id}
            </button>
          </li>
        ))}
        {refs.length > limit && <li className="text-[13.5px] text-ink-3">and {refs.length - limit} more</li>}
      </ul>
    </div>
  );
}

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
  if (!node) return <div className="space-y-3"><Skeleton className="h-4 w-1/3" /><Skeleton className="h-8 w-2/3" /><Skeleton className="h-40" /></div>;
  const heading = node.title && node.title !== node.reference ? node.title : null;
  // The stored wording often repeats the reference and heading already shown above it.
  const lead = heading ? `${node.reference} ${heading}` : node.reference;
  const body = node.text.startsWith(lead) ? node.text.slice(lead.length).trim() || node.text : node.text;
  return (
    <article aria-labelledby="reader-title">
      <nav aria-label="Where this sits in the Act" className="flex flex-wrap items-center gap-x-1 gap-y-1 text-[13.5px] text-ink-3">
        {node.ancestors.map((a) => (
          <span key={a.id} className="inline-flex items-center gap-1">
            <button onClick={() => onOpen(a.id)} className={cx("cite", linkStyle)} title={a.title}>{a.reference}</button>
            <ChevronRight className="size-3.5" aria-hidden />
          </span>
        ))}
        <span className="cite text-ink" aria-current="page">{node.reference}</span>
      </nav>
      <h2 id="reader-title" className="display mt-3 text-[26px] font-semibold leading-tight">
        {heading ? <><span className="cite">{node.reference}</span><span className="block text-[20px] font-normal text-ink-2">{heading}</span></> : node.reference}
      </h2>
      <div className="display mt-5 max-w-[68ch] space-y-3 text-[17px] font-normal leading-[1.65] text-ink">
        {paragraphs(body).map((p, i) => <p key={i} className={/^\([a-z]+\)/.test(p) ? "pl-6" : undefined}>{p}</p>)}
      </div>
      {node.source_url && (
        <a href={node.source_url} target="_blank" rel="noreferrer" className={cx("mt-4 inline-block text-[14px] text-ink-2", linkStyle)}>Official text on EUR-Lex</a>
      )}
      {node.grounds_duties.length > 0 && (
        <div className="mt-8 border-l-[3px] border-gold pl-4">
          <p className="text-[14.5px] font-semibold text-ink">
            This wording creates {node.grounds_duties.length === 1 ? "a duty" : `${node.grounds_duties.length} duties`} in ActPath
          </p>
          <ul className="mt-2 space-y-1">
            {node.grounds_duties.map((d) => (
              <li key={d.id} className="flex items-baseline justify-between gap-4 text-[15px]">
                <span>{d.plain_title}</span><span className="cite shrink-0 text-[14px] text-ink-2">{d.article}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="mt-8">
        <RefList title="Contains" refs={node.children} onOpen={onOpen} limit={30} />
        <RefList title="Refers to" refs={node.refers_to} onOpen={onOpen} />
        <RefList title="Referred to by" refs={node.referred_by} onOpen={onOpen} />
      </div>
      {judge && (
        <div className="mt-6 space-y-3">
          {node.steps.map((s, i) => <CypherBlock key={i} cypher={s.cypher} params={s.params} meta={`${s.rows} ${s.rows === 1 ? "row" : "rows"} in ${ms(s.ms)}`} />)}
        </div>
      )}
    </article>
  );
}

function ActSearch({ judge }: { judge: boolean }) {
  const [q, setQ] = useState("");
  const [result, setResult] = useState<ActSearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [trail, setTrail] = useState<string[]>([]);
  const wide = useMedia("(min-width: 1024px)");
  const wideRef = useRef(wide);
  wideRef.current = wide;

  const run = async (text: string) => {
    setQ(text); setLoading(true); setError(null); setTrail([]);
    try {
      const found = await api.actSearch(text);
      setResult(found);
      // On a wide screen the reader opens on the best match, so the page is never half empty.
      if (wideRef.current && found.hits[0]) setTrail([found.hits[0].id]);
    } catch (e) { setError(e instanceof Error ? e.message : "The search failed."); }
    finally { setLoading(false); }
  };
  // Open on a real search so the page shows the text layer at once.
  useEffect(() => { void run("human oversight"); }, []);
  const submit = (e: FormEvent) => { e.preventDefault(); if (q.trim().length >= 2) void run(q.trim()); };
  const open = (id: string) => setTrail((t) => [...t, id]);
  const current = trail[trail.length - 1];

  return (
    <div>
      <form onSubmit={submit} role="search" className="flex max-w-3xl items-stretch gap-2">
        <label htmlFor="act-q" className="sr-only">Search the AI Act</label>
        <input id="act-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search the official wording"
          className="min-w-0 flex-1 rounded-control border border-line bg-card px-4 py-2.5 text-[17px] placeholder:text-ink-3 focus-visible:border-ink focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ink" />
        <button type="submit" disabled={q.trim().length < 2 || loading}
          className="shrink-0 rounded-control bg-ink px-5 text-[15px] font-semibold text-white transition-colors hover:bg-ink-2 disabled:cursor-not-allowed disabled:opacity-50">
          {loading ? "Searching" : "Search"}
        </button>
      </form>
      <p className="mt-3 text-[14px] text-ink-3">
        Try{" "}
        {SUGGESTIONS.map((s, i) => (
          <span key={s}>
            <button onClick={() => void run(s)} aria-pressed={result?.query === s}
              className={cx("relative after:absolute after:-inset-y-3 after:inset-x-0 after:content-[''] text-ink-2", linkStyle, result?.query === s && "font-medium text-ink decoration-gold decoration-2")}>{s}</button>
            {i < SUGGESTIONS.length - 1 ? ", " : ""}
          </span>
        ))}
      </p>
      {error && <div className="mt-4"><ErrorNote message={error} /></div>}
      {result && (
        <div className="mt-8 grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <div>
            <p className="text-[13.5px] text-ink-3" aria-live="polite">
              {result.hits.length} {result.hits.length === 1 ? "passage" : "passages"} for &ldquo;{result.query}&rdquo;
              {judge && result.steps[0] && `, ${ms(result.steps[0].ms)} in the full-text index`}
            </p>
            <ul className="mt-2 border-t border-ink">
              {result.hits.map((hit) => {
                const on = trail[0] === hit.id;
                return (
                  <li key={hit.id} className="border-b border-line">
                    <button aria-current={on}
                      onClick={() => { setTrail([hit.id]); if (!wide) setTimeout(() => document.getElementById("act-reader")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50); }}
                      className={cx("block w-full border-l-[3px] py-3 pl-3 pr-1 text-left transition-colors", on ? "border-gold bg-card" : "border-transparent hover:bg-card")}>
                      <span className="flex items-baseline justify-between gap-2">
                        <span className="cite text-[15.5px] font-semibold">{hit.reference}</span>
                        {judge && <span className="font-mono text-[11.5px] text-ink-3">score {hit.score.toFixed(2)}</span>}
                      </span>
                      <span className="mt-1 line-clamp-2 text-[14px] leading-snug text-ink-2">{mark(hit.snippet, result.query)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
            {judge && result.steps[0] && <CypherBlock className="mt-6" cypher={result.steps[0].cypher} params={result.steps[0].params} meta={`Full-text search, ${result.steps[0].rows} rows in ${ms(result.steps[0].ms)}`} />}
          </div>
          <div id="act-reader" className="scroll-mt-28 lg:sticky lg:top-24 lg:self-start">
            {trail.length > 1 && (
              <button onClick={() => setTrail(trail.slice(0, -1))} className={cx("mb-4 text-[14px] text-ink-2", linkStyle)}>Back to the previous passage</button>
            )}
            {current ? <ActReader id={current} judge={judge} onOpen={open} /> : (
              <p className="border-t border-line pt-4 text-[15px] text-ink-3">Pick a passage to read it in context and follow its references.</p>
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
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[13.5px]">
        <thead className="border-b border-ink text-[12.5px] text-ink-3"><tr>{columns.map((c) => <th key={c} className="py-2 pr-4 font-mono font-medium">{c}</th>)}</tr></thead>
        <tbody>
          {rows.slice(0, 20).map((row, i) => (
            <tr key={i} className="border-b border-line">
              {columns.map((c) => <td key={c} className="max-w-[28rem] py-2 pr-4 align-top">{typeof row[c] === "object" ? JSON.stringify(row[c]) : String(row[c] ?? "")}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > 20 && <p className="mt-2 text-[13px] text-ink-3">First 20 of {rows.length} rows.</p>}
    </div>
  );
}

function SavedQuestions({ judge }: { judge: boolean }) {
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
  // One short path reads best as a thread; anything larger needs the graph canvas.
  const small = run && run.graph.nodes.length > 0 && run.graph.nodes.length <= 8;

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div>
        <p className="text-[13.5px] text-ink-3">Each question is a saved Cypher query. Running it walks the graph live.</p>
        <ul className="mt-2 border-t border-ink">
          {!queries && !error && [0, 1, 2, 3].map((i) => <li key={i} className="border-b border-line py-3"><Skeleton className="h-10" /></li>)}
          {queries?.map((q) => {
            const on = selected === q.id;
            return (
              <li key={q.id} className="border-b border-line">
                <button onClick={() => void execute(q.id)} aria-current={on}
                  className={cx("block w-full border-l-[3px] py-3 pl-3 pr-1 text-left transition-colors", on ? "border-gold bg-card" : "border-transparent hover:bg-card")}>
                  <span className="block text-[15.5px] font-medium leading-snug">{q.title}</span>
                  <span className="mt-1 block text-[13.5px] leading-snug text-ink-3">{q.description}</span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
      <div className="min-w-0 space-y-6 lg:sticky lg:top-24 lg:self-start">
        {error && <ErrorNote message={error} />}
        {!selected && !error && <p className="border-t border-line pt-4 text-[15px] text-ink-3">Run a question to see its Cypher, the paths it walked, the rows it returned and how long it took.</p>}
        {query && <CypherBlock cypher={run?.cypher ?? query.cypher} params={query.params} meta={run ? `${run.rows.length} ${run.rows.length === 1 ? "row" : "rows"} in ${ms(run.elapsed_ms)}` : "Running"} />}
        {loading && <Skeleton className="h-40" />}
        {run && (
          <>
            {small && <div className="border-t border-line pt-6"><VerdictPath vertical nodes={run.graph.nodes} edges={run.graph.edges} judge={judge} ariaLabel="Path returned by the query" /></div>}
            {run.graph.nodes.length > 8 && <EvidenceGraph nodes={run.graph.nodes} edges={run.graph.edges} height={420} label="Paths returned by the query" />}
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
    i % 2 ? <mark key={i} className="bg-gold-soft text-ink">{part}</mark> : part);
}

export default function Explore({ judge }: { judge: boolean }) {
  const [tab, setTab] = useState<"act" | "questions" | "browser">("act");
  return (
    <div className="mx-auto max-w-6xl px-5 pt-10 sm:px-8 sm:pt-12">
      <h1 className="display text-[36px] font-semibold leading-[1.08] sm:text-[44px]">Explore the Act</h1>
      <p className="mt-3 max-w-[62ch] text-[18px] leading-normal text-ink-2">Search the official wording, see which duties each paragraph creates, and ask the graph your own questions.</p>
      <Tabs variant="bar" className="mt-8" group="explore" label="Explore" value={tab} onChange={setTab}
        items={[{ id: "act", label: "Search the text" }, { id: "questions", label: "Saved questions" }, { id: "browser", label: "Run in your browser" }]} />
      <div className="mt-8" role="tabpanel">{tab === "act" ? <ActSearch judge={judge} /> : tab === "questions" ? <SavedQuestions judge={judge} /> : <RelateConsole judge={judge} />}</div>
      {judge && (
        <section className="mt-20 border-t border-ink pt-8" aria-labelledby="store-h">
          <h2 id="store-h" className="display text-[26px] font-semibold">The Relate store</h2>
          <p className="mt-1 text-[15px] text-ink-2">Shown because Under the hood is on.</p>
          <div className="mt-6"><StorePanel /></div>
        </section>
      )}
    </div>
  );
}
