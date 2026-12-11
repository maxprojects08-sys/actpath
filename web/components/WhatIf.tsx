"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type ScreenInput } from "@/lib/api";
import type { WhatIfResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import { ErrorNote, Skeleton, cx, verdictStyle } from "./ui";

export default function WhatIf({ input, currentlyProfiles, asOf, judge }: {
  input: ScreenInput; currentlyProfiles: boolean; asOf?: string; judge: boolean;
}) {
  const [on, setOn] = useState(currentlyProfiles);
  const [data, setData] = useState<WhatIfResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);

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

  const before = data?.before.verdict;
  const after = data?.after.verdict;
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

  return (
    <section className="print-break rounded-3xl bg-card p-6 ring-1 ring-line sm:p-8" aria-labelledby="whatif-title">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-xl">
          <h2 id="whatif-title" className="display text-[26px] font-semibold">What if it profiled people?</h2>
          <p className="mt-1 text-[15px] text-ink-2">Change one fact and the graph recomputes the verdict and every duty. Nothing is guessed: both answers are paths.</p>
        </div>
        <button
          role="switch"
          aria-checked={on}
          onClick={flip}
          disabled={loading}
          className={cx("inline-flex items-center gap-3 rounded-full py-2 pl-2 pr-4 text-[14.5px] font-medium ring-1 transition-colors", on ? "bg-ink text-white ring-ink" : "bg-paper ring-line hover:ring-ink-3")}
        >
          <span className={cx("relative inline-flex h-6 w-11 items-center rounded-full transition-colors", on ? "bg-gold" : "bg-line")}>
            <span className={cx("absolute size-5 rounded-full bg-white shadow transition-transform", on ? "translate-x-[22px]" : "translate-x-0.5")} />
          </span>
          It profiles people
          {loading && <Loader2 className="size-4 animate-spin" aria-hidden />}
        </button>
      </div>

      {error && <div className="mt-4"><ErrorNote message={error} /></div>}
      {loading && !data && <Skeleton className="mt-6 h-32" />}

      <AnimatePresence mode="wait">
        {data && before && after && (
          <motion.div key={String(on)} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-6" aria-live="polite">
            <div className="grid items-center gap-3 sm:grid-cols-[1fr_auto_1fr]">
              <div className={cx("rounded-2xl p-4", verdictStyle(before.label).soft)}>
                <div className="text-[12px] text-ink-3">Before</div>
                <div className={cx("display text-[22px] font-semibold", verdictStyle(before.label).fg)}>{verdictStyle(before.label).word}</div>
                <div className="text-[13px] text-ink-2">{data.before.duties.length} duties</div>
              </div>
              <ArrowRight className="mx-auto size-5 rotate-90 text-ink-3 sm:rotate-0" aria-hidden />
              <motion.div
                initial={{ rotateX: 90, opacity: 0 }} animate={{ rotateX: 0, opacity: 1 }} transition={{ type: "spring", damping: 14, stiffness: 160, delay: 0.1 }}
                className={cx("rounded-2xl p-4 ring-2", verdictStyle(after.label).soft, verdictStyle(after.label).ring)}
              >
                <div className="text-[12px] text-ink-3">After</div>
                <div className={cx("display text-[22px] font-semibold", verdictStyle(after.label).fg)}>{verdictStyle(after.label).word}</div>
                <div className="text-[13px] text-ink-2">
                  {data.after.duties.length} duties
                  <span className="ml-2 font-semibold text-risk-ok">+{data.delta.added_duties.length}</span>
                  <span className="ml-1.5 font-semibold text-risk-banned">−{data.delta.removed_duties.length}</span>
                </div>
              </motion.div>
            </div>
            <p className="mt-4 text-[14.5px] text-ink-2">{after.why}</p>

            {(data.delta.added_duties.length > 0 || data.delta.removed_duties.length > 0) && (
              <ul className="mt-4 space-y-1.5">
                {(showAll ? data.delta.added_duties : data.delta.added_duties.slice(0, 6)).map((id, i) => (
                  <motion.li key={id} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.25 + i * 0.05 }} className="flex items-center gap-3 rounded-xl bg-risk-ok-soft px-3.5 py-2 text-[14px]">
                    <span className="font-semibold text-risk-ok">+</span>
                    <span className="flex-1">{titles.get(id)?.plain_title ?? id}</span>
                    <span className="font-mono text-[12px] text-ink-3">{titles.get(id)?.article}</span>
                  </motion.li>
                ))}
                {!showAll && data.delta.added_duties.length > 6 && (
                  <li>
                    <button onClick={() => setShowAll(true)} className="w-full rounded-xl bg-risk-ok-soft/60 px-3.5 py-2 text-left text-[13.5px] font-medium text-risk-ok hover:bg-risk-ok-soft">
                      Show {data.delta.added_duties.length - 6} more added duties
                    </button>
                  </li>
                )}
                {data.delta.removed_duties.map((id) => (
                  <motion.li key={id} initial={{ opacity: 1 }} animate={{ opacity: 0.75 }} transition={{ delay: 0.4 }} className="flex items-center gap-3 rounded-xl bg-risk-banned-soft px-3.5 py-2 text-[14px]">
                    <span className="font-semibold text-risk-banned">−</span>
                    <span className="flex-1 line-through decoration-risk-banned/60">{titles.get(id)?.plain_title ?? id}</span>
                    <span className="font-mono text-[12px] text-ink-3">{titles.get(id)?.article}</span>
                  </motion.li>
                ))}
              </ul>
            )}

            <div className="mt-6">
              <div className="mb-2 flex items-center gap-4 text-[12.5px] text-ink-3">
                <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-risk-ok" /> added by the change</span>
                <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-risk-banned" /> removed</span>
              </div>
              <EvidenceGraph nodes={focus.nodes} edges={focus.edges} height={judge ? 560 : 460} label="Evidence graph comparing before and after" />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
