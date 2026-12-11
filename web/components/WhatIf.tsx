"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import { api, type ScreenInput } from "@/lib/api";
import type { ScreenResponse, WhatIfResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import VerdictPath, { useMedia } from "./result/VerdictPath";
import { ErrorNote, Skeleton, cx, verdictStyle } from "./ui";

function pathOf(screen: ScreenResponse) {
  const ids = new Set(screen.verdict?.evidence?.path_node_ids ?? []);
  const full = screen.evidence_graph.full;
  return { nodes: full.nodes.filter((n) => ids.has(n.id)), edges: full.edges.filter((e) => ids.has(e.from) && ids.has(e.to)) };
}

function Side({ screen, label, judge, emphasis, foldOnPhone, compare }: {
  screen: ScreenResponse; label: string; judge: boolean; emphasis?: boolean; foldOnPhone?: boolean; compare?: ScreenResponse;
}) {
  const verdict = screen.verdict;
  const wide = useMedia("(min-width: 768px)");
  const [unfolded, setUnfolded] = useState(false);
  if (!verdict) return null;
  // On a phone two long paths push the change itself off screen, so the "before" path starts folded.
  const folded = Boolean(foldOnPhone && !wide && !unfolded);
  const style = verdictStyle(verdict.label);
  const path = pathOf(screen);
  return (
    <div className={cx("border-t pt-5", emphasis ? "border-ink" : "border-line")}>
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <span className="w-14 text-[14px] text-ink-3">{label}</span>
        <span className={cx("display text-[28px] font-semibold leading-none", style.fg)}>{style.word}</span>
        <span className="text-[14px] text-ink-2">{screen.duties.length} {screen.duties.length === 1 ? "duty" : "duties"}</span>
      </div>
      {path.nodes.length > 0 && folded && (
        <button onClick={() => setUnfolded(true)} className="mt-3 text-[14px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">
          Show the path before the change
        </button>
      )}
      {path.nodes.length > 0 && !folded && (
        <div className="mt-6 sm:pl-[4.5rem]">
          <VerdictPath nodes={path.nodes} edges={path.edges} order={verdict.evidence?.path_node_ids} label={verdict.label} judge={judge}
            added={compare ? path.nodes.map((n) => n.id).filter((id) => !compare.verdict?.evidence?.path_node_ids.includes(id)) : undefined} />
        </div>
      )}
    </div>
  );
}

/** One fact flipped: the verdict path before and after, and the duties the change adds or removes. */
export default function WhatIf({ input, currentlyProfiles, asOf, judge }: {
  input: ScreenInput; currentlyProfiles: boolean; asOf?: string; judge: boolean;
}) {
  const reduce = useReducedMotion();
  const [on, setOn] = useState(currentlyProfiles);
  const [data, setData] = useState<WhatIfResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [showGraph, setShowGraph] = useState(false);

  useEffect(() => { setOn(currentlyProfiles); setData(null); }, [currentlyProfiles, input]);

  // After time travel, recompute an open comparison for the new date instead of showing the old one.
  useEffect(() => {
    if (on === currentlyProfiles) return;
    let live = true;
    setLoading(true); setError(null);
    api.whatIf(input, { profiles_natural_persons: on }, asOf)
      .then((d) => { if (live) setData(d); })
      .catch((e: Error) => { if (live) setError(e.message); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asOf]);

  const flip = async () => {
    const next = !on;
    setOn(next);
    if (next === currentlyProfiles) { setData(null); return; }
    setLoading(true); setError(null);
    try { setData(await api.whatIf(input, { profiles_natural_persons: next }, asOf)); }
    catch (e) { setError(e instanceof Error ? e.message : "The comparison failed."); setOn(!next); }
    finally { setLoading(false); }
  };

  const focus = (() => {
    if (!data) return { nodes: [], edges: [] };
    // Show what the change touched: changed nodes plus both ends of every changed relationship.
    const edges = data.diff_graph.edges.filter((e) => e.status !== "unchanged");
    const keep = new Set<string>();
    data.diff_graph.nodes.forEach((n) => { if (n.status !== "unchanged") keep.add(n.id); });
    edges.forEach((e) => { keep.add(e.from); keep.add(e.to); });
    return { nodes: data.diff_graph.nodes.filter((n) => keep.has(n.id)), edges };
  })();
  const titles = new Map([...(data?.before.duties ?? []), ...(data?.after.duties ?? [])].map((d) => [d.id, d]));
  const added = data?.delta.added_duties ?? [];
  const removed = data?.delta.removed_duties ?? [];

  return (
    <section className="print-break" aria-labelledby="whatif-title">
      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
        <div className="max-w-xl">
          <h2 id="whatif-title" className="display text-[26px] font-semibold leading-tight">What if it profiled people?</h2>
          <p className="mt-1 text-[15px] text-ink-2">Change one fact and the engine walks the graph again.</p>
        </div>
        <button role="switch" aria-checked={on} onClick={flip} disabled={loading}
          className="group inline-flex items-center gap-3 rounded-md py-1 text-[15px] font-medium text-ink disabled:opacity-60">
          <span className={cx("relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors", on ? "border-ink bg-ink" : "border-ink-3 bg-card group-hover:border-ink")}>
            <span className={cx("absolute size-4 rounded-full transition-transform", on ? "translate-x-[23px] bg-gold" : "translate-x-[3px] bg-ink-3")} />
          </span>
          It profiles people
          {loading && <span className="text-[13px] font-normal text-ink-3">Comparing</span>}
        </button>
      </div>

      {error && <div className="mt-6"><ErrorNote message={error} /></div>}
      {loading && !data && <div className="mt-8 space-y-4"><Skeleton className="h-10 w-80 max-w-full" /><Skeleton className="h-24" /></div>}
      {!data && !loading && !error && (
        <p className="mt-8 border-t border-line pt-5 text-[15px] text-ink-3">Turn the switch on to compare the two results.</p>
      )}

      <AnimatePresence mode="wait">
        {data && (
          <motion.div key={String(on)} initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-8 space-y-10" aria-live="polite">
            <Side screen={data.before} label="Before" judge={judge} foldOnPhone />
            <Side screen={data.after} label="After" judge={judge} emphasis compare={data.before} />
            {data.after.verdict && <p className="max-w-2xl text-[15.5px] leading-relaxed text-ink-2">{data.after.verdict.why}</p>}

            {(added.length > 0 || removed.length > 0) && (
              <div>
                <h3 className="text-[15px] font-semibold">
                  {added.length} {added.length === 1 ? "duty" : "duties"} added, {removed.length} removed
                </h3>
                <ul className="mt-3 border-t border-ink">
                  {(showAll ? added : added.slice(0, 6)).map((id) => (
                    <li key={id} className="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-baseline gap-x-2 border-b border-line py-2.5 text-[15px]">
                      <span className="font-semibold text-risk-ok" aria-label="Added">+</span>
                      <span>{titles.get(id)?.plain_title ?? id}</span>
                      <span className="cite text-[14px] text-ink-2">{titles.get(id)?.article}</span>
                    </li>
                  ))}
                  {removed.map((id) => (
                    <li key={id} className="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-baseline gap-x-2 border-b border-line py-2.5 text-[15px] text-ink-2">
                      <span className="font-semibold text-risk-banned" aria-label="Removed">−</span>
                      <s className="decoration-risk-banned/60">{titles.get(id)?.plain_title ?? id}</s>
                      <span className="cite text-[14px] text-ink-2">{titles.get(id)?.article}</span>
                    </li>
                  ))}
                </ul>
                {added.length > 6 && (
                  <button onClick={() => setShowAll(!showAll)} aria-expanded={showAll} className="mt-3 text-[14px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">
                    {showAll ? "Show fewer" : `Show all ${added.length} added duties`}
                  </button>
                )}
              </div>
            )}

            <div className="no-print">
              <button onClick={() => setShowGraph(!showGraph)} aria-expanded={showGraph}
                className="text-[14px] font-medium text-ink underline decoration-gold decoration-2 underline-offset-4 hover:decoration-ink">
                {showGraph ? "Hide" : "Show"} every relationship the change touched ({focus.edges.length})
              </button>
              {showGraph && (
                <div className="mt-4">
                  <div className="mb-2 flex items-center gap-5 text-[13px] text-ink-3">
                    <span className="inline-flex items-center gap-1.5"><span className="h-[2px] w-4 bg-risk-ok" /> added by the change</span>
                    <span className="inline-flex items-center gap-1.5"><span className="h-0 w-4 border-t-2 border-dashed border-risk-banned" /> removed</span>
                  </div>
                  <EvidenceGraph nodes={focus.nodes} edges={focus.edges} height={judge ? 560 : 460} label="Evidence graph comparing before and after" />
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
