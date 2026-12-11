"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, type ScreenInput } from "@/lib/api";
import type { ScreenResponse, WhatIfResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import { shortArticle } from "./result/Overview";
import { EASE, GOLD, Orb, Ring, TEAL, displayType, glass, toneFor, useRise } from "./result/look";
import { ErrorNote, cx, verdictStyle } from "./ui";

/** The facts a person can flip. Labels name the fact in plain words; the engine decides what each one does. */
const FACTS: [string, string][] = [
  ["profiles_natural_persons", "It profiles people"],
  ["direct_human_interaction", "It interacts directly with people"],
  ["deployer_is_public_body", "You are a public body"],
  ["generates_synthetic_content", "It generates synthetic content"],
];

function Switch({ on }: { on: boolean }) {
  const reduce = useReducedMotion();
  return (
    <span aria-hidden className={cx("relative inline-flex h-[34px] w-[60px] shrink-0 items-center rounded-full transition-colors duration-300",
      on ? "bg-[#f5b915]" : "bg-white/15")}>
      <motion.span className="absolute left-[3px] size-[28px] rounded-full bg-white shadow-[0_2px_6px_rgba(0,0,0,0.35)]"
        animate={{ x: on ? 26 : 0 }} transition={reduce ? { duration: 0 } : { duration: 0.35, ease: EASE }} />
    </span>
  );
}

/** The verdict as an orb that changes colour when the answer changes. */
function VerdictOrb({ screen, size, label }: { screen: ScreenResponse; size: number; label: string }) {
  const reduce = useReducedMotion();
  const tone = toneFor(screen.verdict?.label);
  const word = verdictStyle(screen.verdict?.label).word;
  return (
    <div className="flex flex-col items-center">
      <motion.div key={tone} initial={reduce ? false : { scale: 0.85, opacity: 0.4 }} animate={{ scale: 1, opacity: 1 }} transition={{ duration: 0.5, ease: EASE }}>
        <Orb tone={tone} size={size} />
      </motion.div>
      <p className="sr-only">{label}:</p>
      <p className={cx(displayType, "mt-6 text-center text-[26px] leading-tight sm:text-[34px]")}
        style={{ color: tone === "teal" ? TEAL : tone === "red" ? "#fff" : GOLD }}>{word}</p>
    </div>
  );
}

/** Added duties drawn as small gold orbs in a ring around the new verdict; they pop in one by one. */
function DutyRing({ count, children }: { count: number; children: React.ReactNode }) {
  const reduce = useReducedMotion();
  const shown = Math.min(count, 24);
  const r = 46; // percent of the box
  return (
    <div className="relative mx-auto aspect-square w-full max-w-[440px]">
      {Array.from({ length: shown }, (_, i) => {
        const a = (i / shown) * Math.PI * 2 - Math.PI / 2;
        return (
          <motion.span key={i} className="absolute -translate-x-1/2 -translate-y-1/2" style={{ left: `${50 + r * Math.cos(a)}%`, top: `${50 + r * Math.sin(a)}%` }}
            initial={reduce ? false : { scale: 0, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
            transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 500, damping: 16, delay: 0.25 + i * 0.03 }}>
            <Orb tone="gold" size={22} />
          </motion.span>
        );
      })}
      <div className="absolute inset-0 grid place-items-center">{children}</div>
    </div>
  );
}

/**
 * Change one fact: the engine walks the graph again and the panel shows the verdict before and after,
 * the duties the change adds as orbs, and the counts from the API's delta.
 */
export default function WhatIf({ input, current, baseFacts, subjectLine, asOf, judge, page = false }: {
  input: ScreenInput; current: ScreenResponse; baseFacts: Record<string, boolean>; subjectLine?: string; asOf?: string; judge: boolean;
  /** Shown as its own page (from the header), so its title is the page's h1. */
  page?: boolean;
}) {
  const rise = useRise();
  const Title = page ? motion.h1 : motion.h2;
  const [facts, setFacts] = useState<Record<string, boolean>>(baseFacts);
  const [data, setData] = useState<WhatIfResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFlip, setLastFlip] = useState<string | null>(null);
  const [showList, setShowList] = useState(false);
  const [showGraph, setShowGraph] = useState(false);
  const ticket = useRef(0);

  const baseKey = JSON.stringify(baseFacts);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setFacts(baseFacts); setData(null); setLastFlip(null); }, [baseKey, input]);

  const changes = useMemo(() => Object.fromEntries(FACTS.map(([k]) => k).filter((k) => facts[k] !== baseFacts[k]).map((k) => [k, facts[k]])), [facts, baseFacts]);
  const changed = Object.keys(changes).length > 0;

  useEffect(() => {
    if (!changed) { setData(null); setError(null); return; }
    const t = ++ticket.current;
    setLoading(true); setError(null);
    api.whatIf(input, changes, asOf)
      .then((d) => { if (t === ticket.current) setData(d); })
      .catch((e: Error) => { if (t === ticket.current) setError(e.message); })
      .finally(() => { if (t === ticket.current) setLoading(false); });
  }, [changes, changed, input, asOf]);

  const flip = (key: string) => { setFacts((f) => ({ ...f, [key]: !f[key] })); setLastFlip(key); };

  const focus = useMemo(() => {
    if (!data) return { nodes: [], edges: [] };
    const edges = data.diff_graph.edges.filter((e) => e.status !== "unchanged");
    const keep = new Set<string>();
    data.diff_graph.nodes.forEach((n) => { if (n.status !== "unchanged") keep.add(n.id); });
    edges.forEach((e) => { keep.add(e.from); keep.add(e.to); });
    return { nodes: data.diff_graph.nodes.filter((n) => keep.has(n.id)), edges };
  }, [data]);
  const titles = new Map([...(data?.before.duties ?? []), ...(data?.after.duties ?? [])].map((d) => [d.id, d]));
  const added = data?.delta.added_duties ?? [];
  const removed = data?.delta.removed_duties ?? [];
  const before = data?.before ?? current;

  return (
    <section aria-labelledby="whatif-title" className="grid grid-cols-1 gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)]">
      <div className="min-w-0">
        <Title {...rise(0)} id="whatif-title" className={cx(displayType, "text-[44px] leading-[1.02] text-white sm:text-[64px]", page && "2xl:text-[80px]")}>
          Change <span className="text-[#f5b915]">one fact.</span>
        </Title>
        {subjectLine && <motion.p {...rise(1)} className="mt-4 text-[18px] text-white/65 sm:text-[20px]">{subjectLine}</motion.p>}
        <ul className="mt-8 space-y-3">
          {FACTS.map(([key, label], i) => {
            const on = Boolean(facts[key]);
            const row = (
              <button role="switch" aria-checked={on} onClick={() => flip(key)}
                className="flex min-h-[80px] w-full items-center justify-between gap-4 rounded-[22px] px-6 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5b915] sm:px-7">
                <span className="text-[18px] font-semibold text-white sm:text-[21px]">{label}</span>
                <Switch on={on} />
              </button>
            );
            return (
              <motion.li key={key} {...rise(2 + i)}>
                {lastFlip === key && on !== Boolean(baseFacts[key]) ? <Ring radius={24} width={2}>{row}</Ring> : <div className={cx(glass, "rounded-[24px]")}>{row}</div>}
              </motion.li>
            );
          })}
        </ul>
        {loading && <p className="mt-4 text-[14px] text-white/55" aria-live="polite">Walking the graph again</p>}
        {error && <div className="mt-4"><ErrorNote message={error} /></div>}
      </div>

      <motion.div {...rise(2)} className={cx(glass, "min-w-0 rounded-[36px] px-6 py-10 sm:px-12 sm:py-14")} aria-live="polite">
        <div className="grid grid-cols-1 items-center gap-6 md:grid-cols-[1fr_auto_1.5fr]">
          <VerdictOrb screen={before} size={110} label="Before" />
          {data ? (
            <>
              <span aria-hidden className="justify-self-center text-[40px] leading-none text-white/50 max-md:rotate-90">&rarr;</span>
              <div>
                <DutyRing count={added.length}>
                  <VerdictOrb screen={data.after} size={120} label="After" />
                </DutyRing>
              </div>
            </>
          ) : (
            <p className="text-center text-[17px] text-white/60 md:col-span-2">Flip a fact to see the verdict and the duties change.</p>
          )}
        </div>
        <AnimatePresence>
          {data && (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.45, ease: EASE }}
              className="mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="rounded-[24px] border border-[#f5b915]/45 bg-[#f5b915]/[0.06] px-7 py-6">
                <p className={cx(displayType, "text-[56px] leading-none text-[#f5b915] sm:text-[72px]")}>+{added.length}</p>
                <p className="mt-3 text-[18px] text-white/70">{added.length === 1 ? "duty" : "duties"} added</p>
              </div>
              <div className="rounded-[24px] border border-white/10 bg-white/[0.04] px-7 py-6">
                <p className={cx(displayType, "text-[56px] leading-none text-white/60 sm:text-[72px]")}>&minus;{removed.length}</p>
                <p className="mt-3 text-[18px] text-white/70">{removed.length === 1 ? "duty" : "duties"} removed</p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
        {data?.after.verdict && <p className="mt-8 max-w-[65ch] text-[16px] leading-relaxed text-white/70">{data.after.verdict.why}</p>}
        {/* Reported by the API for this very request: the change never touches the served graph. */}
        {data?.execution?.transaction === "rolled_back" && data.execution.store === "disposable copy" && (
          <p className="mt-4 inline-flex items-center gap-2 font-mono text-[13px] text-[#3fe0cc]">
            <span aria-hidden>&#10003;</span> Ran in a rolled-back transaction on a disposable copy
          </p>
        )}
        {data && (added.length > 0 || removed.length > 0) && (
          <div className="no-print mt-6 flex flex-wrap gap-x-6 gap-y-2">
            <button onClick={() => setShowList(!showList)} aria-expanded={showList} className="min-h-11 text-[15px] font-medium text-white/80 underline decoration-white/30 underline-offset-4 hover:text-white">
              {showList ? "Hide" : "List"} the duties that changed
            </button>
            <button onClick={() => setShowGraph(!showGraph)} aria-expanded={showGraph} className="min-h-11 text-[15px] font-medium text-white/80 underline decoration-white/30 underline-offset-4 hover:text-white">
              {showGraph ? "Hide" : "Show"} every relationship the change touched ({focus.edges.length})
            </button>
          </div>
        )}
        {showList && data && (
          <ul className="mt-4 divide-y divide-white/10 border-y border-white/10">
            {added.map((id) => (
              <li key={id} className="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-baseline gap-x-3 py-3 text-[16px] text-white">
                <span className="font-semibold text-[#f5b915]" aria-label="Added">+</span>
                <span>{titles.get(id)?.plain_title ?? id}</span>
                <span className="font-mono text-[14px] text-[#f5b915]">{shortArticle(titles.get(id)?.article ?? "")}</span>
              </li>
            ))}
            {removed.map((id) => (
              <li key={id} className="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-baseline gap-x-3 py-3 text-[16px] text-white/60">
                <span className="font-semibold" aria-label="Removed">&minus;</span>
                <s className="decoration-white/40">{titles.get(id)?.plain_title ?? id}</s>
                <span className="font-mono text-[14px]">{shortArticle(titles.get(id)?.article ?? "")}</span>
              </li>
            ))}
          </ul>
        )}
        {showGraph && data && (
          <div className="mt-6 overflow-hidden rounded-[20px]">
            <EvidenceGraph nodes={focus.nodes} edges={focus.edges} height={judge ? 560 : 460} label="Evidence graph comparing before and after" />
          </div>
        )}
      </motion.div>
    </section>
  );
}
