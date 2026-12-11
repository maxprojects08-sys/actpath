"use client";

import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { useReducedMotion } from "framer-motion";
import { Component, useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api } from "@/lib/api";
import { ms } from "@/lib/format";
import type { ActNodeResponse, ActSearchResponse, ExploreQuery, ExploreRunResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import { StorePanel } from "./Judge";
import Constellation from "./explore/Constellation";
import Rows from "./explore/Rows";
import RelateInBrowser from "./explore/RelateInBrowser";
import Fold from "./judge/Fold";
import VerdictPath, { useMedia } from "./result/VerdictPath";
import { CypherBlock, ErrorNote, Skeleton, cx } from "./ui";

/** Break the official wording at its own numbered paragraphs and lettered points for reading. */
function paragraphs(text: string): string[] {
  return text
    .replace(/ (\d{1,2})\. (?=[A-Z])/g, "\n$1. ")
    .replace(/ \(([a-z]|[ivx]+)\) (?=[a-z])/g, "\n($1) ")
    .split("\n").map((p) => p.trim()).filter(Boolean);
}

/** Example searches offered on the empty page. Nothing runs until one is picked or a search is typed. */
const SUGGESTIONS = ["human oversight", "emotion recognition", "fines"];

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

function ActReader({ id, judge, onOpen, onDuties }: { id: string; judge: boolean; onOpen: (id: string) => void; onDuties: (ids: string[]) => void }) {
  const [node, setNode] = useState<ActNodeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setNode(null); setError(null);
    api.actNode(id).then((n) => { if (live) { setNode(n); onDuties(n.grounds_duties.map((d) => d.id)); } }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [id, onDuties]);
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
      {node.children.length + node.refers_to.length + node.referred_by.length > 0 && (
        <details className="fold mt-8 border-t border-line">
          <summary className="flex min-h-11 items-center justify-between gap-3 py-2 text-[15px] font-medium text-ink-2 hover:text-ink">
            Links to other provisions
            <ChevronDown aria-hidden className="fold-chevron size-4 text-ink-3 transition-transform duration-300" />
          </summary>
          <RefList title="Contains" refs={node.children} onOpen={onOpen} limit={30} />
          <RefList title="Refers to" refs={node.refers_to} onOpen={onOpen} />
          <RefList title="Referred to by" refs={node.referred_by} onOpen={onOpen} />
        </details>
      )}
      {judge && (
        <div className="mt-6 space-y-3">
          {node.steps.map((s, i) => <CypherBlock key={i} cypher={s.cypher} params={s.params} meta={`${s.rows} ${s.rows === 1 ? "row" : "rows"} in ${ms(s.ms)}`} />)}
        </div>
      )}
    </article>
  );
}

/**
 * A local error boundary for the graph picture: if drawing it ever throws, only the frame shows a short
 * note with a retry, and the search and the rest of the page keep working.
 */
class GraphBoundary extends Component<{ children: ReactNode }, { failed: boolean; attempt: number }> {
  state = { failed: false, attempt: 0 };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error: unknown) { console.error("Explore graph", error); }
  render() {
    if (!this.state.failed) return <div key={this.state.attempt} className="contents">{this.props.children}</div>;
    return (
      <div className="absolute inset-0 grid place-items-center p-6 text-center" role="alert">
        <p className="max-w-sm text-[15px] text-white/70">
          The graph picture stopped. Search still works.
          <button onClick={() => this.setState((s) => ({ failed: false, attempt: s.attempt + 1 }))}
            className="mt-3 block w-full text-[14px] text-white/85 underline underline-offset-4 hover:text-white">Draw it again</button>
        </p>
      </div>
    );
  }
}

/** Results of a search of the official wording: the passages, and the one being read. */
function SearchResults({ result, judge, onDuties }: { result: ActSearchResponse; judge: boolean; onDuties: (ids: string[]) => void }) {
  const wide = useMedia("(min-width: 1024px)");
  const [trail, setTrail] = useState<string[]>([]);
  // On a wide screen the reader opens on the best match, so the page is never half empty.
  useEffect(() => { setTrail(wide && result.hits[0] ? [result.hits[0].id] : []); }, [result, wide]);
  const current = trail[trail.length - 1];
  const open = (id: string) => setTrail((t) => [...t, id]);
  if (!result.hits.length) return <p className="text-[16px] text-ink-2">Nothing in the official wording matches &ldquo;{result.query}&rdquo;. Try a shorter or more common phrase.</p>;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div>
        <p className="text-[14px] text-ink-3" aria-live="polite">
          {result.hits.length} {result.hits.length === 1 ? "passage" : "passages"} for &ldquo;{result.query}&rdquo;
          {judge && result.steps[0] && `, ${ms(result.steps[0].ms)} in the full-text index`}
        </p>
        <ul className="mt-2 border-t border-white/20">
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
      <div id="act-reader" className="scroll-mt-28 lg:sticky lg:top-28 lg:self-start">
        {trail.length > 1 && (
          <button onClick={() => setTrail(trail.slice(0, -1))} className={cx("mb-4 min-h-11 text-[14px] text-ink-2", linkStyle)}>Back to the previous passage</button>
        )}
        {current ? <ActReader id={current} judge={judge} onOpen={open} onDuties={onDuties} /> : (
          <p className="border-t border-line pt-4 text-[15px] text-ink-3">Pick a passage to read it.</p>
        )}
      </div>
    </div>
  );
}

type Pick = { kind: "search"; q: string } | { kind: "question"; id: string };

/** If drawing an answer's paths ever throws, the picture is dropped and the Cypher and the rows stay. */
class PictureBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error: unknown) { console.error("Explore answer picture", error); }
  render() { return this.state.failed ? null : this.props.children; }
}

/**
 * The answer to a prepared graph question, all in view at once: the Cypher the API ran (as the API
 * returned it), the time the API measured for it, the rows, then the paths it walked.
 */
function Answer({ query, run, judge }: { query: ExploreQuery; run: ExploreRunResponse; judge: boolean }) {
  const n = run.graph.nodes.length;
  const columns = Object.keys(run.rows[0] ?? {}).filter((c) => !["p", "q"].includes(c));
  const count = `${run.rows.length} ${run.rows.length === 1 ? "row" : "rows"}`;
  return (
    <div className="space-y-6" data-answer={run.query_id}>
      <div>
        <h2 className="display text-[26px] leading-tight text-ink sm:text-[34px]">{query.title}</h2>
        {query.description && <p className="mt-2 max-w-[80ch] text-[15.5px] leading-relaxed text-ink-2">{query.description}</p>}
        <p className="mt-2 text-[15px] text-ink-3">
          {count} in <span data-answer-time className="font-mono text-ink">{ms(run.elapsed_ms)}</span>, the query time measured by the API (native Relate).
        </p>
      </div>
      <CypherBlock cypher={run.cypher} params={query.params} meta={`Cypher that ran, ${count} in ${ms(run.elapsed_ms)}`} />
      {columns.length > 0 && run.rows.length > 0
        ? <div data-answer-rows><Rows columns={columns} rows={run.rows} /></div>
        : <p className="text-[15px] text-ink-2">The graph returned no rows for this question.</p>}
      <PictureBoundary key={run.query_id}>
        {n > 0 && n <= 8 && <div className="glass rounded-[24px] p-6"><VerdictPath vertical nodes={run.graph.nodes} edges={run.graph.edges} judge={judge} ariaLabel="Path returned by the query" /></div>}
        {n > 8 && <EvidenceGraph nodes={run.graph.nodes} edges={run.graph.edges} height={560} label="Paths returned by the query" />}
      </PictureBoundary>
    </div>
  );
}

/** "Ask the graph a question": one button that opens the prepared questions the API serves. */
function AskGraph({ queries, failed, selected, onOpen, onPick }: {
  queries: ExploreQuery[] | null; failed: boolean; selected: string | null; onOpen: () => void; onPick: (id: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === "Escape" : !box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", close); document.addEventListener("pointerdown", close);
    return () => { document.removeEventListener("keydown", close); document.removeEventListener("pointerdown", close); };
  }, [open]);
  return (
    <div ref={box} className="relative mt-4 flex justify-center">
      <button onClick={() => { if (!open) onOpen(); setOpen((o) => !o); }} aria-expanded={open} aria-controls="ask-graph-list"
        className="inline-flex min-h-11 items-center gap-2 rounded-full border border-white/15 bg-[#0b1020]/80 px-5 text-[15px] font-semibold text-ink backdrop-blur-md transition-colors hover:border-white/30">
        Ask the graph a question
        <ChevronDown aria-hidden className={cx("size-4 text-ink-3 transition-transform duration-300", open && "rotate-180")} />
      </button>
      {open && (
        <ul id="ask-graph-list" className="absolute left-1/2 top-full z-30 mt-2 max-h-[70vh] w-[min(32rem,calc(100vw-2rem))] -translate-x-1/2 overflow-y-auto rounded-[20px] border border-white/15 bg-[#0b1020] p-1.5 text-left shadow-[0_30px_80px_-30px_rgba(0,0,0,0.9)]">
          {!queries && !failed && <li className="p-3"><Skeleton className="h-24" /></li>}
          {!queries && failed && <li className="px-4 py-3 text-[15px] text-ink-2">The questions could not be loaded. Close this menu and open it again to retry.</li>}
          {queries && queries.length === 0 && <li className="px-4 py-3 text-[15px] text-ink-2">No prepared questions are available right now.</li>}
          {queries?.map((q) => (
            <li key={q.id}>
              <button onClick={() => { setOpen(false); onPick(q.id); }} aria-current={selected === q.id} data-question={q.id}
                className={cx("block min-h-11 w-full rounded-[14px] px-4 py-2.5 text-left text-[15px] leading-snug transition-colors hover:bg-white/[0.07]", selected === q.id ? "text-gold" : "text-ink")}>
                {q.title}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function Explore({ judge }: { judge: boolean }) {
  const reduce = useReducedMotion();
  const wide = useMedia("(min-width: 768px)");
  const [q, setQ] = useState("");
  const [pick, setPick] = useState<Pick | null>(null);
  const [search, setSearch] = useState<ActSearchResponse | null>(null);
  const [queries, setQueries] = useState<ExploreQuery[] | null>(null);
  const [queriesFailed, setQueriesFailed] = useState(false);
  const [run, setRun] = useState<ExploreRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [duties, setDuties] = useState<string[]>([]);
  const [full, setFull] = useState(false);
  // In full screen the drawing takes the window's shape, so the graph fills it.
  const [screen, setScreen] = useState<{ w: number; h: number } | null>(null);
  const results = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLElement>(null);
  // The prepared questions come from the API; a failed load is retried when the menu is opened again.
  const loadQueries = useCallback(() => {
    api.exploreQueries().then((r) => { setQueries(r.queries); setQueriesFailed(false); }).catch(() => setQueriesFailed(true));
  }, []);
  useEffect(() => { loadQueries(); }, [loadQueries]);

  // Full screen: Esc closes it, the page behind does not scroll, and focus stays with the graph.
  useEffect(() => {
    if (!full) return;
    const el = stage.current;
    const opener = document.activeElement as HTMLElement | null;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { e.preventDefault(); setFull(false); } };
    const measure = () => setScreen({ w: window.innerWidth, h: window.innerHeight });
    measure();
    window.addEventListener("resize", measure);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", onKey);
    el?.querySelector<HTMLElement>("[aria-label='Exit full screen']")?.focus();
    return () => {
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", measure);
      document.body.style.overflow = overflow;
      requestAnimationFrame(() => (el?.querySelector<HTMLElement>("[aria-label='Full screen']") ?? opener)?.focus());
    };
  }, [full]);

  const reveal = () => requestAnimationFrame(() => results.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" }));
  // Only the newest search or question may fill the results: fast clicks must not leave an older answer on top.
  const latest = useRef(0);
  const runSearch = async (raw: string) => {
    // The search endpoint takes at most 200 characters; longer pasted text is cut, not refused.
    const text = raw.slice(0, 200).trim();
    const ticket = ++latest.current;
    setQ(text); setPick({ kind: "search", q: text }); setLoading(true); setError(null); setRun(null); setSearch(null); setDuties([]);
    reveal();
    try { const found = await api.actSearch(text); if (ticket === latest.current) setSearch(found); }
    catch (e) { if (ticket === latest.current) setError(e instanceof Error ? e.message : "The search failed."); }
    finally { if (ticket === latest.current) setLoading(false); }
  };
  const runQuestion = async (id: string) => {
    const ticket = ++latest.current;
    setPick({ kind: "question", id }); setLoading(true); setError(null); setSearch(null); setRun(null); setDuties([]);
    reveal();
    // Once the answer is in, it is brought to the top again: its Cypher, time and rows show without a click.
    try { const answer = await api.exploreRun(id); if (ticket === latest.current) { setRun(answer); reveal(); } }
    catch (e) { if (ticket === latest.current) setError(e instanceof Error ? e.message : "The question could not be answered."); }
    finally { if (ticket === latest.current) setLoading(false); }
  };
  const submit = (e: FormEvent) => { e.preventDefault(); if (q.trim().length >= 2) void runSearch(q.trim()); };
  const onDuties = useCallback((ids: string[]) => setDuties(ids), []);

  const lit = useMemo(() => new Set(run ? run.graph.nodes.map((n) => n.id) : duties), [run, duties]);
  const query = pick?.kind === "question" ? queries?.find((x) => x.id === pick.id) : undefined;
  const litLabel = run && lit.size ? `${lit.size} ${lit.size === 1 ? "node" : "nodes"} from this answer lit` : duties.length ? `${duties.length} ${duties.length === 1 ? "duty" : "duties"} from this passage lit` : null;

  return (
    <div className="mx-auto max-w-[1440px] px-4 pt-6 sm:px-8 sm:pt-10">
      <section aria-labelledby="explore-title" className="mx-auto max-w-3xl text-center">
        <h1 id="explore-title" className="display text-[38px] leading-[1.02] text-ink sm:text-[56px]">The AI Act as a graph</h1>
        <form onSubmit={submit} role="search" className="mt-7 flex items-center gap-2 rounded-full border border-white/15 bg-[#0b1020]/80 p-1.5 pl-5 text-left backdrop-blur-md focus-within:border-gold">
          <Search aria-hidden className="size-5 shrink-0 text-ink-3" />
          <label htmlFor="act-q" className="sr-only">Search the AI Act</label>
          <input id="act-q" type="search" maxLength={200} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search the official text"
            className="min-w-0 flex-1 bg-transparent py-2 text-[17px] text-ink placeholder:text-ink-3 focus:outline-none sm:text-[18px]" />
          <button type="submit" disabled={q.trim().length < 2 || (loading && pick?.kind === "search")}
            className="min-h-11 shrink-0 rounded-full bg-gold px-5 text-[15px] font-semibold text-[#120d00] transition-colors hover:bg-gold-deep disabled:cursor-not-allowed disabled:opacity-50 sm:px-6">
            Search
          </button>
        </form>
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
          <span className="mr-1 text-[14px] text-ink-3">Try</span>
          {SUGGESTIONS.map((s) => (
            <button key={s} onClick={() => void runSearch(s)} aria-pressed={pick?.kind === "search" && pick.q === s} className="pill min-h-11 px-4 text-[14.5px] font-medium">{s}</button>
          ))}
        </div>
        <AskGraph queries={queries} failed={queriesFailed} selected={pick?.kind === "question" ? pick.id : null}
          onOpen={() => { if (queriesFailed) loadQueries(); }} onPick={(id) => void runQuestion(id)} />
      </section>

      <section ref={stage} aria-label="The decision layer as a graph" {...(full ? { role: "dialog", "aria-modal": true } : {})}
        // .graph-stage sets the background shorthand, so the opaque full-screen floor goes inline.
        style={full ? { backgroundColor: "var(--color-paper)" } : undefined}
        className={cx("graph-stage", full ? "fixed inset-0 z-[60] rounded-none" : "relative mt-8 h-[520px] rounded-[32px] sm:mt-10 md:h-[min(72vh,760px)]")}>
        <GraphBoundary>
          {/* This frame gives the picture the stage's size, so its buttons and legend stay inside it on short screens. */}
          <div className="absolute inset-0">
            <Constellation highlight={lit} className="h-full p-2 sm:p-4" width={wide ? 1400 : 640}
              height={full && screen ? Math.round((wide ? 1400 : 640) * Math.max(0.4, (screen.h - (wide ? 32 : 72)) / screen.w)) : wide ? 760 : 820}
              fullscreen={full} onToggleFullscreen={() => setFull((f) => !f)} />
          </div>
        </GraphBoundary>
        {litLabel && (
          <p className="pointer-events-none absolute right-3 top-3 rounded-full border border-gold/40 bg-black/60 px-4 py-2 font-mono text-[13px] text-gold sm:right-5 sm:top-5">{litLabel}</p>
        )}
      </section>

      <div ref={results} className="mt-12 min-w-0 scroll-mt-28" aria-live="polite">
        {error && <ErrorNote message={error} />}
        {loading && <Skeleton className="h-48" />}
        {pick?.kind === "question" && query && run && <Answer query={query} run={run} judge={judge} />}
        {pick?.kind === "search" && search && <SearchResults result={search} judge={judge} onDuties={onDuties} />}
      </div>

      {judge && (
        <div className="mt-16 space-y-3">
          <Fold title="The store that answered" hint="One file, opened read-only, checked against its source."><StorePanel /></Fold>
        </div>
      )}

      <RelateInBrowser judge={judge} className={judge ? "mt-3" : "mt-16"} />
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
