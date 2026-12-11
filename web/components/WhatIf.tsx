"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, type ScreenInput } from "@/lib/api";
import type { ScreenResponse, WhatIfResponse } from "@/lib/types";
import EvidenceGraph from "./EvidenceGraph";
import { shortArticle } from "./result/Overview";
import { EASE, GOLD, RED, Ring, TEAL, displayType, glass, toneFor, useRise } from "./result/look";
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
    <span aria-hidden className={cx("relative inline-flex h-[26px] w-[46px] shrink-0 items-center rounded-full transition-colors duration-300",
      on ? "bg-[#f5b915]" : "bg-white/15")}>
      <motion.span className="absolute left-[3px] size-[20px] rounded-full bg-white shadow-[0_2px_6px_rgba(0,0,0,0.35)]"
        animate={{ x: on ? 20 : 0 }} transition={reduce ? { duration: 0 } : { duration: 0.35, ease: EASE }} />
    </span>
  );
}

/** The engine at work: a small graph whose path lights up node by node, over and over, while the request runs. */
function Engine({ colour }: { colour: string }) {
  const reduce = useReducedMotion();
  const nodes: [number, number][] = [[20, 60], [80, 24], [80, 96], [150, 60], [220, 30], [220, 90]];
  const path = [0, 1, 3, 4];
  const links: [number, number][] = [[0, 1], [0, 2], [1, 3], [2, 3], [3, 4], [3, 5]];
  const STEP = 0.32;
  const cycle = STEP * path.length + 0.6;
  return (
    <svg aria-hidden viewBox="0 0 240 120" className="h-auto w-[220px] sm:w-[260px]">
      {links.map(([x, y], i) => (
        <line key={i} x1={nodes[x][0]} y1={nodes[x][1]} x2={nodes[y][0]} y2={nodes[y][1]} stroke="rgba(255,255,255,0.24)" strokeWidth="2" />
      ))}
      {path.slice(1).map((n, i) => {
        const from = nodes[path[i]];
        const to = nodes[n];
        return (
          <motion.line key={`p${i}`} x1={from[0]} y1={from[1]} x2={to[0]} y2={to[1]} stroke={GOLD} strokeWidth="3" strokeLinecap="round"
            initial={{ pathLength: reduce ? 1 : 0, opacity: reduce ? 0.8 : 0 }}
            animate={reduce ? undefined : { pathLength: [0, 1, 1, 1], opacity: [1, 1, 1, 0] }}
            transition={reduce ? undefined : { duration: cycle, times: [0, STEP / cycle, 0.85, 1], delay: i * STEP, repeat: Infinity, repeatDelay: 0, ease: "easeInOut" }} />
        );
      })}
      {nodes.map(([x, y], i) => {
        const at = path.indexOf(i);
        const last = at === path.length - 1;
        return (
          <motion.circle key={i} cx={x} cy={y} r={last ? 9 : 7} fill={at >= 0 ? (last ? colour : GOLD) : "#3a4258"}
            stroke={at >= 0 ? "rgba(255,255,255,0.6)" : "rgba(255,255,255,0.18)"} strokeWidth="1.5"
            animate={reduce || at < 0 ? undefined : { opacity: [0.55, 1, 1, 0.55], scale: [0.9, 1.25, 1, 0.9] }}
            style={{ transformBox: "fill-box", transformOrigin: "center" }}
            transition={reduce || at < 0 ? undefined : { duration: cycle, times: [0, 0.12, 0.8, 1], delay: at * STEP, repeat: Infinity }} />
        );
      })}
    </svg>
  );
}

const colourOf = (label?: string | null) => {
  const tone = toneFor(label);
  return tone === "red" ? RED : tone === "teal" ? TEAL : GOLD;
};

/** A verdict word in its colour. */
function Word({ label, className, style }: { label?: string | null; className?: string; style?: React.CSSProperties }) {
  return <span className={cx(displayType, className)} style={{ color: colourOf(label), ...style }}>{verdictStyle(label ?? undefined).word}</span>;
}

/** One step on the stage: the verdict that was on screen, the verdict that replaces it, and the API's answer
 *  (null when the switches went back to the facts as checked, which needs no new answer). */
interface Step { from?: string | null; to?: string | null; result: WhatIfResponse | null; run: number }

/**
 * The centre of the What-if page. Idle: the verdict as checked. Thinking: the engine walks the graph under
 * the verdict on screen. Done: the verdict that was on screen moves aside and the new one arrives, or is
 * shown as unchanged; then the duties added and removed compared with the facts as checked (the API compares
 * every change with them). Every value comes from the API's answer.
 */
function Stage({ base, step, thinking, titles }: {
  base?: string | null; step: Step | null; thinking: boolean;
  titles: Map<string, { plain_title: string; article: string }>;
}) {
  const reduce = useReducedMotion();
  // The verdict on screen right now: the last step's verdict, or the verdict as checked.
  const onScreen = step ? step.to : base;
  const fromLabel = step?.from;
  const toLabel = step?.to;
  const changed = step ? fromLabel !== toLabel : false;
  const result = step?.result ?? null;
  const added = result?.delta.added_duties ?? [];
  const removed = result?.delta.removed_duties ?? [];
  const big = "text-[34px] leading-[1.05] sm:text-[48px]";
  // A long list of added duties starts short; the rest are one click away.
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [step?.run]);
  const FEW = 6;
  const fade = (delay: number) => (reduce ? {} : { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.45, ease: EASE, delay } });
  // For reference while some fact differs: the verdict as checked, small.
  const reference = result ? (
    <p className="mb-6 text-[13px] text-white/55">
      Facts as checked: <Word label={base} className="text-[15px]" />
    </p>
  ) : null;

  return (
    <div className="flex min-h-[340px] flex-col items-center justify-center text-center sm:min-h-[380px]">
      <AnimatePresence mode="wait" initial={false}>
        {thinking ? (
          <motion.div key="thinking" className="flex flex-col items-center" role="status"
            initial={reduce ? false : { opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.98 }} transition={{ duration: 0.25 }}>
            <p className="text-[13px] font-medium text-white/55">Now</p>
            <Word label={onScreen} className={cx(big, "mt-1")} />
            <div className="mt-8"><Engine colour={colourOf(onScreen)} /></div>
            <p className="mt-5 text-[15px] font-medium text-white/80">Walking the graph<span aria-hidden className={reduce ? "" : "animate-pulse"}>…</span></p>
            <p className="mt-1 text-[13px] text-white/50">The engine re-runs the rules with the fact changed.</p>
          </motion.div>
        ) : step ? (
          <motion.div key={`done-${step.run}`} className="flex w-full flex-col items-center" initial={false} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            {reference}
            <p className="sr-only">{changed ? `The verdict changes from ${verdictStyle(fromLabel ?? undefined).word} to ${verdictStyle(toLabel ?? undefined).word}.` : `The verdict stays ${verdictStyle(toLabel ?? undefined).word}.`}</p>
            {changed ? (
              <div aria-hidden className="flex flex-col items-center">
                {/* The verdict that was on screen shrinks into place above; the line draws; the new one lands. */}
                <motion.span initial={reduce ? false : { scale: 1.6, y: 30, opacity: 1 }} animate={{ scale: 1, y: 0, opacity: 0.6 }} transition={{ duration: 0.55, ease: EASE }}>
                  <Word label={fromLabel} className="text-[20px] leading-tight line-through decoration-2 sm:text-[24px]" />
                </motion.span>
                <motion.span className="my-3 block h-10 w-[2px] origin-top rounded-full" style={{ background: `linear-gradient(${colourOf(fromLabel)}, ${colourOf(toLabel)})` }}
                  initial={reduce ? false : { scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ duration: 0.35, ease: EASE, delay: 0.35 }} />
                <motion.span className="relative" initial={reduce ? false : { opacity: 0, scale: 0.85, filter: "blur(8px)" }} animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }}
                  transition={{ duration: 0.6, ease: EASE, delay: 0.6 }}>
                  {!reduce && (
                    <motion.span className="pointer-events-none absolute left-1/2 top-1/2 size-24 -translate-x-1/2 -translate-y-1/2 rounded-full border-2"
                      style={{ borderColor: colourOf(toLabel) }} initial={{ opacity: 0.8, scale: 0.4 }} animate={{ opacity: 0, scale: 3 }} transition={{ duration: 1, ease: EASE, delay: 0.65 }} />
                  )}
                  <Word label={toLabel} className={big} style={{ textShadow: `0 0 40px ${colourOf(toLabel)}55` }} />
                </motion.span>
              </div>
            ) : (
              <div aria-hidden className="flex flex-col items-center">
                <motion.span initial={reduce ? false : { scale: 0.96, opacity: 0.6 }} animate={{ scale: 1, opacity: 1 }} transition={{ duration: 0.4, ease: EASE }}>
                  <Word label={toLabel} className={big} />
                </motion.span>
                <motion.span {...fade(0.2)} className="mt-3 inline-flex items-center rounded-full border border-white/15 px-3 py-1 text-[13px] font-medium text-white/70">No change to the verdict</motion.span>
              </div>
            )}

            {result ? (
              <motion.div {...fade(changed ? 1.0 : 0.35)} className="mt-10 w-full max-w-[560px] text-left">
                {added.length === 0 && removed.length === 0 ? (
                  <p className="text-center text-[15px] text-white/65">Compared with the facts as checked, no duty is added or removed.</p>
                ) : (
                  <div className="space-y-6">
                    <p className="text-[13px] text-white/55">Duties compared with the facts as checked</p>
                    {added.length > 0 && (
                      <div>
                        <h3 className="text-[14px] font-semibold text-[#f5b915]">Added ({added.length})</h3>
                        <ul className="mt-2 divide-y divide-white/[0.08] border-y border-white/[0.08]">
                          {(all ? added : added.slice(0, FEW)).map((id) => (
                            <li key={id} className="grid grid-cols-[1rem_minmax(0,1fr)_auto] items-baseline gap-x-3 py-2.5 text-[15px] text-white">
                              <span className="font-semibold text-[#f5b915]" aria-label="Added">+</span>
                              <span>{titles.get(id)?.plain_title ?? id}</span>
                              <span className="font-mono text-[12.5px] text-white/50">{shortArticle(titles.get(id)?.article ?? "")}</span>
                            </li>
                          ))}
                        </ul>
                        {added.length > FEW && (
                          <button onClick={() => setAll(!all)} aria-expanded={all} className="mt-2 min-h-11 text-[14px] font-medium text-white/75 underline decoration-white/30 underline-offset-4 hover:text-white">
                            {all ? "Show fewer" : `Show all ${added.length} added duties`}
                          </button>
                        )}
                      </div>
                    )}
                    {removed.length > 0 && (
                      <div>
                        <h3 className="text-[14px] font-semibold text-white/70">Removed ({removed.length})</h3>
                        <ul className="mt-2 divide-y divide-white/[0.08] border-y border-white/[0.08]">
                          {removed.map((id) => (
                            <li key={id} className="grid grid-cols-[1rem_minmax(0,1fr)_auto] items-baseline gap-x-3 py-2.5 text-[15px] text-white/60">
                              <span className="font-semibold" aria-label="Removed">&minus;</span>
                              <s className="decoration-white/40">{titles.get(id)?.plain_title ?? id}</s>
                              <span className="font-mono text-[12.5px] text-white/45">{shortArticle(titles.get(id)?.article ?? "")}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </motion.div>
            ) : (
              <motion.p {...fade(changed ? 1.0 : 0.35)} className="mt-8 max-w-[36ch] text-[15px] text-white/60">Back to the facts as checked.</motion.p>
            )}
          </motion.div>
        ) : (
          <motion.div key="idle" className="flex flex-col items-center" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <p className="text-[13px] font-medium text-white/55">Now</p>
            <Word label={base} className={cx(big, "mt-1")} />
            <p className="mt-6 max-w-[36ch] text-[15px] text-white/60">Flip a fact to see whether the verdict and the duties change.</p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/** The engine's thinking is shown for at least this long, so a fast answer still reads as a step. */
const THINK_MS = 1000;

/**
 * Change one fact: the engine walks the graph again. The stage shows the engine at work, then the
 * verdict before and after (or that it stays), then the duties the change added and removed.
 */
export default function WhatIf({ input, current, baseFacts, subjectLine, asOf, judge, page = false }: {
  input: ScreenInput; current: ScreenResponse; baseFacts: Record<string, boolean>; subjectLine?: string; asOf?: string; judge: boolean;
  /** Shown as its own page (from the header), so its title is the page's h1. */
  page?: boolean;
}) {
  const rise = useRise();
  const reduce = useReducedMotion();
  const Title = page ? motion.h1 : motion.h2;
  const [facts, setFacts] = useState<Record<string, boolean>>(baseFacts);
  const baseLabel = current.verdict?.label;
  // The step on screen and whether the engine is still thinking. A new step is shown once both the API has
  // answered and the short thinking moment has passed. Each step starts from the verdict on screen, while
  // the API still compares every change with the facts as checked.
  const [step, setStep] = useState<Step | null>(null);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFlip, setLastFlip] = useState<string | null>(null);
  const [showGraph, setShowGraph] = useState(false);
  const ticket = useRef(0);
  const runs = useRef(0);
  // What is on screen: the changes it answers, its verdict, and the switch positions behind it.
  const shownRef = useRef<{ key: string; label?: string | null; facts: Record<string, boolean> }>({ key: "{}", label: baseLabel, facts: baseFacts });

  const baseKey = JSON.stringify(baseFacts);
  useEffect(() => {
    shownRef.current = { key: "{}", label: baseLabel, facts: baseFacts };
    setFacts(baseFacts); setStep(null); setLastFlip(null); setError(null);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [baseKey, input, baseLabel]);

  const changes = useMemo(() => Object.fromEntries(FACTS.map(([k]) => k).filter((k) => facts[k] !== baseFacts[k]).map((k) => [k, facts[k]])), [facts, baseFacts]);
  const changed = Object.keys(changes).length > 0;

  useEffect(() => {
    const key = JSON.stringify(changes);
    const t = ++ticket.current;
    // Already on screen (a fact flipped and flipped back before the answer came): nothing to ask; any
    // answer still on its way is now stale.
    if (key === shownRef.current.key) { setThinking(false); return; }
    setError(null); setShowGraph(false);
    const commit = (to: string | null | undefined, result: WhatIfResponse | null) => {
      const from = shownRef.current.label;
      shownRef.current = { key, label: to, facts };
      runs.current += 1;
      // Back at the facts as checked with that verdict already on screen: the idle stage says it.
      setStep(!result && from === to ? null : { from, to, result, run: runs.current });
      setThinking(false);
    };
    // Back to the facts as checked: the verdict as checked is known, no request needed.
    if (!changed) { commit(baseLabel, null); return; }
    setThinking(true);
    const started = performance.now();
    let timer: ReturnType<typeof setTimeout> | undefined;
    api.whatIf(input, changes, asOf)
      .then((d) => {
        if (t !== ticket.current) return;
        const wait = reduce ? 0 : Math.max(0, THINK_MS - (performance.now() - started));
        timer = setTimeout(() => { if (t === ticket.current) commit(d.after.verdict?.label, d); }, wait);
      })
      .catch((e: Error) => {
        if (t !== ticket.current) return;
        // The switches go back to the facts on screen, so they never disagree with the verdict shown.
        setError(`${e.message} The switches are back where they were.`); setThinking(false);
        setFacts(shownRef.current.facts);
      });
    return () => { if (timer) clearTimeout(timer); };
  // facts is read only to remember the switch positions behind a step; changes already follows it.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [changes, changed, input, asOf, reduce, baseLabel]);

  // On a narrow screen the stage sits under the switches: bring it into view so the engine is seen at work.
  const stageRef = useRef<HTMLDivElement>(null);
  const flip = (key: string) => {
    setFacts((f) => ({ ...f, [key]: !f[key] })); setLastFlip(key);
    // The flipped row changes its frame (and remounts its button): keep keyboard focus on the switch.
    requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-fact="${key}"]`)?.focus({ preventScroll: true }));
    if (window.innerWidth < 1024) stageRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  };

  const data = thinking ? null : step?.result ?? null;
  const focus = useMemo(() => {
    if (!data) return { nodes: [], edges: [] };
    const edges = data.diff_graph.edges.filter((e) => e.status !== "unchanged");
    const keep = new Set<string>();
    data.diff_graph.nodes.forEach((n) => { if (n.status !== "unchanged") keep.add(n.id); });
    edges.forEach((e) => { keep.add(e.from); keep.add(e.to); });
    return { nodes: data.diff_graph.nodes.filter((n) => keep.has(n.id)), edges };
  }, [data]);
  const titles = new Map([...(data?.before.duties ?? []), ...(data?.after.duties ?? [])].map((d) => [d.id, d]));
  const shown = data;

  return (
    <section aria-labelledby="whatif-title" className="grid grid-cols-1 gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,4fr)_minmax(0,7fr)]">
      <div className="min-w-0">
        <Title {...rise(0)} id="whatif-title" className={cx(displayType, "text-[32px] leading-[1.05] text-white sm:text-[40px]")}>
          Change one fact
        </Title>
        {subjectLine && <motion.p {...rise(1)} className="mt-2 text-[16px] text-white/65">{subjectLine}</motion.p>}
        <ul className="mt-6 space-y-2">
          {FACTS.map(([key, label], i) => {
            const on = Boolean(facts[key]);
            const row = (
              <button role="switch" aria-checked={on} onClick={() => flip(key)} data-fact={key}
                className="flex min-h-[56px] w-full items-center justify-between gap-4 rounded-[14px] px-4 text-left transition-transform active:scale-[0.99] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5b915] sm:px-5">
                <span className="text-[15.5px] font-semibold text-white sm:text-[16px]">{label}</span>
                <Switch on={on} />
              </button>
            );
            return (
              <motion.li key={key} {...rise(2 + i)}>
                {lastFlip === key && on !== Boolean(baseFacts[key]) ? <Ring radius={16} width={2}>{row}</Ring> : <div className={cx(glass, "rounded-[16px]")}>{row}</div>}
              </motion.li>
            );
          })}
        </ul>
        {changed && (
          <button onClick={() => { setFacts(baseFacts); setLastFlip(null); }} className="mt-3 inline-flex min-h-11 items-center text-[14px] font-medium text-white/70 underline decoration-white/25 underline-offset-4 hover:text-white">
            Reset to the facts as checked
          </button>
        )}
        {error && <div className="mt-4"><ErrorNote message={error} /></div>}
      </div>

      <motion.div ref={stageRef} {...rise(2)} className={cx(glass, "min-w-0 scroll-mt-20 rounded-[24px] px-5 py-8 sm:px-10 sm:py-10")} aria-live="polite">
        <Stage base={baseLabel} step={step} thinking={thinking} titles={titles} />
        {!thinking && step && (shown?.after.verdict ?? current.verdict) && (
          <p className="mx-auto mt-8 max-w-[60ch] text-center text-[15px] leading-relaxed text-white/65">{(shown?.after.verdict ?? current.verdict)?.why}</p>
        )}
        {/* Reported by the API for this very request: the change never touches the served graph. */}
        {shown && (
          <div className="no-print mt-6 flex flex-wrap items-center justify-center gap-x-6 gap-y-2">
            {shown.execution?.transaction === "rolled_back" && shown.execution.store === "disposable copy" && (
              <p className="inline-flex items-center gap-2 font-mono text-[12.5px] text-[#3fe0cc]">
                <span aria-hidden>&#10003;</span> Ran in a rolled-back transaction on a disposable copy
              </p>
            )}
            {focus.edges.length > 0 && (
              <button onClick={() => setShowGraph(!showGraph)} aria-expanded={showGraph} className="min-h-11 text-[14px] font-medium text-white/75 underline decoration-white/30 underline-offset-4 hover:text-white">
                {showGraph ? "Hide" : "Show"} every relationship the change touched ({focus.edges.length})
              </button>
            )}
          </div>
        )}
        {showGraph && shown && (
          <div className="mt-6 overflow-hidden rounded-[16px]">
            <EvidenceGraph nodes={focus.nodes} edges={focus.edges} height={judge ? 560 : 460} label="Evidence graph comparing before and after" />
          </div>
        )}
      </motion.div>
    </section>
  );
}
