"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { formatDate } from "@/lib/format";
import type { DutyPayload, EvidenceEdge, EvidenceNode, VerdictPayload } from "@/lib/types";
import { cx, verdictStyle } from "../ui";
import { EASE, GOLD, OrbPath, RED, Ring, TEAL, displayType, glass, monoLabel, toneFor, useRise, Orb, Chip } from "./look";
import { buildPath } from "./path";
import type { Source } from "./understood";

/** "Article 26(2)" reads as "Art 26(2)" in the duty list; anything else is shown as the API gives it. */
export const shortArticle = (a: string) => a.replace(/^Articles?\s+/, (m) => (m.startsWith("Articles") ? "Arts " : "Art "));

/** The status chip: "In force" only when the API says the duty applies on the date shown; otherwise its start date. */
export function DutyStatus({ duty }: { duty: DutyPayload }) {
  if (duty.in_force_on_as_of) return <Chip tone="teal" className="shrink-0">In force</Chip>;
  return <Chip tone="grey" className="shrink-0 whitespace-nowrap">{duty.applies_from ? `From ${formatDate(duty.applies_from)}` : "No fixed date"}</Chip>;
}

/** The verdict as a large glass pill with a coloured animated border and a glowing orb; scales in with one glow pulse. */
function VerdictPill({ verdict }: { verdict: VerdictPayload }) {
  const reduce = useReducedMotion();
  const tone = toneFor(verdict.label);
  const colour = tone === "red" ? RED : tone === "teal" ? TEAL : GOLD;
  const style = verdictStyle(verdict.label);
  return (
    <motion.div initial={reduce ? false : { scale: 0.96, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ duration: 0.55, ease: EASE }}
      className="relative">
      {!reduce && (
        <motion.span aria-hidden className="pointer-events-none absolute -inset-3 rounded-full"
          initial={{ opacity: 0 }} animate={{ opacity: [0, 0.75, 0.25] }} transition={{ duration: 1.4, ease: EASE, delay: 0.25 }}
          style={{ boxShadow: `0 0 70px 10px ${colour}55` }} />
      )}
      <Ring radius={999} width={3} colors={[colour, `${colour}66`, colour, `${colour}99`, colour]}>
        <div className="flex items-center gap-5 px-7 py-6 sm:gap-7 sm:px-10 sm:py-8 xl:py-10">
          <Orb tone={tone} size={64} className="max-sm:!size-12" />
          <FitLine id="verdict-title" max={92} min={30} className={cx(displayType, "leading-none text-white")}>{style.word}</FitLine>
        </div>
      </Ring>
    </motion.div>
  );
}

/**
 * A one-line heading whose type shrinks to fit its column, between min and max pixels, so a long
 * verdict ("Not high-risk") stays on one line instead of wrapping the pill into two.
 */
function FitLine({ children, id, max, min, className }: { children: string; id?: string; max: number; min: number; className?: string }) {
  const box = useRef<HTMLDivElement>(null);
  const text = useRef<HTMLHeadingElement>(null);
  const [size, setSize] = useState(max);
  useLayoutEffect(() => {
    const fit = () => {
      if (!box.current || !text.current) return;
      const t = text.current;
      t.style.fontSize = `${max}px`; t.style.whiteSpace = "nowrap"; t.style.width = "max-content";
      const ratio = box.current.clientWidth / Math.max(1, t.scrollWidth);
      t.style.whiteSpace = ""; t.style.width = "";
      const next = Math.max(min, Math.min(max, Math.floor(max * Math.min(1, ratio))));
      text.current.style.fontSize = `${next}px`;
      setSize(next);
    };
    fit();
    const ro = new ResizeObserver(fit);
    if (box.current) ro.observe(box.current);
    void document.fonts?.ready.then(fit);
    return () => ro.disconnect();
  }, [children, max, min]);
  return (
    <div ref={box} className="min-w-0 flex-1">
      <h1 ref={text} id={id} className={cx(size <= min ? "whitespace-normal" : "w-max whitespace-nowrap", className)} style={{ fontSize: size }}>{children}</h1>
    </div>
  );
}

export default function Overview({ verdict, duties, role, nodes, edges, order, sources, onOpen, opened, onRecheck, asOf, today, children }: {
  verdict: VerdictPayload; duties: DutyPayload[]; role?: string | null;
  nodes: EvidenceNode[]; edges: EvidenceEdge[]; order?: string[];
  sources: Source[]; onOpen: (d: DutyPayload) => void; opened?: string | null; onRecheck?: () => void;
  asOf: string; today: boolean;
  /** Extra content under the verdict column (the description read back, the time rail). */
  children?: React.ReactNode;
}) {
  const rise = useRise();
  const style = verdictStyle(verdict.label);
  // The short path: your AI, the facts the verdict rests on (not the area, class or date), the verdict, the duties.
  const stops = useMemo(() => {
    const stations = buildPath(nodes, edges, order);
    const candidates = stations.filter((s) => !["AnnexIIIArea", "RiskCategory", "ApplicationDate", "Obligation", "Article", "Role"].includes(s.node.type));
    // One fact keeps the card readable: the listed use or banned practice when the path has one.
    const facts = (candidates.filter((s) => ["AnnexIIIPoint", "ProhibitedPractice"].includes(s.node.type)).slice(0, 1).length
      ? candidates.filter((s) => ["AnnexIIIPoint", "ProhibitedPractice"].includes(s.node.type)) : candidates).slice(0, 1);
    const fromWords = (id: string) => sources.find((s) => s.nodeId === id && s.at)?.fact.phrase;
    return [
      { label: "Your AI" },
      ...facts.map((s) => {
        const phrase = fromWords(s.node.id);
        return { label: s.node.plain_title || s.node.title, sub: phrase ? `from “${phrase}”` : undefined };
      }),
      { label: style.word, tone: toneFor(verdict.label) },
      { label: `${duties.length} ${duties.length === 1 ? "duty" : "duties"}` },
    ];
  }, [nodes, edges, order, sources, style.word, verdict.label, duties.length]);

  // The legal basis shown as chips: the citations on the verdict's own path (risk class first), not every
  // provision behind every duty. A citation contained in a longer one is left out.
  const basis = useMemo(() => {
    const onPath = nodes.filter((n) => n.type !== "ApplicationDate" && n.article);
    const ranked = [...onPath.filter((n) => n.type === "RiskCategory" || n.type === "ProhibitedPractice"), ...onPath.filter((n) => n.type !== "RiskCategory" && n.type !== "ProhibitedPractice")];
    const cites = [...new Set(ranked.map((n) => n.article))];
    return cites.filter((c) => !cites.some((o) => o !== c && o.includes(c))).slice(0, 3);
  }, [nodes]);

  return (
    <div className="grid grid-cols-1 gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,6.4fr)]">
      <div className="min-w-0">
        <motion.p {...rise(0)} className={monoLabel}>Verdict{role ? ` · ${role}` : ""}</motion.p>
        <div className="mt-5"><VerdictPill verdict={verdict} /></div>
        {basis.length > 0 && (
          <motion.ul {...rise(2)} className="mt-6 flex flex-wrap gap-3" aria-label="Legal basis">
            {basis.map((b) => <li key={b}><Chip>{b}</Chip></li>)}
          </motion.ul>
        )}
        <motion.p {...rise(3)} className="mt-6 max-w-[60ch] text-[18px] leading-relaxed text-white/75 sm:text-[20px]">
          {verdict.why}
        </motion.p>
        <motion.div {...rise(4)} className={cx(glass, "mt-8 rounded-[28px] px-4 pb-6 pt-7 sm:px-8")}>
          <OrbPath stops={stops} size={30} />
          {onRecheck && (
            <div className="mt-5 flex justify-end">
              <button onClick={onRecheck} className="no-print min-h-11 rounded-full px-3 text-[14px] font-medium text-white/70 underline decoration-white/25 underline-offset-4 hover:text-white hover:decoration-white/60 focus-visible:outline-2 focus-visible:outline-[#f5b915] sm:min-h-0">
                {verdict.verified ? "Re-check this path in the graph" : "This path could not be confirmed: check it"}
              </button>
            </div>
          )}
        </motion.div>
        {children}
      </div>

      <section aria-labelledby="duties-title" className="min-w-0">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
          <motion.h2 {...rise(1)} id="duties-title" className={cx(displayType, "text-[34px] leading-none text-white sm:text-[44px]")}>
            Your <span className="text-[#f5b915]">{duties.length} {duties.length === 1 ? "duty" : "duties"}</span>
          </motion.h2>
          <motion.p {...rise(1)} className={monoLabel}>{today ? "Each one linked to the law" : `As of ${formatDate(asOf, true)}`}</motion.p>
        </div>
        {duties.length === 0 ? (
          <p className="mt-6 text-[17px] text-white/70">No duties were found for these facts.</p>
        ) : (
          <ul className="mt-6 space-y-3">
            {duties.map((duty, i) => {
              const row = (
                <button onClick={() => onOpen(duty)} aria-label={`${duty.plain_title}, ${duty.article}, ${duty.in_force_on_as_of ? "in force" : duty.applies_from ? `from ${formatDate(duty.applies_from, true)}` : "no fixed date"}. Open the duty`}
                  className="group grid min-h-[76px] w-full grid-cols-[14px_minmax(0,1fr)] items-center gap-x-4 gap-y-2 rounded-[22px] px-5 py-4 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5b915] sm:grid-cols-[14px_minmax(0,1fr)_auto_auto] sm:px-7">
                  <span aria-hidden className={cx("size-3 rounded-full", duty.in_force_on_as_of ? "bg-[#f5b915] shadow-[0_0_12px_2px_rgba(245,185,21,0.55)]" : "bg-[#5d6680]")} />
                  <span className="text-[17px] font-semibold leading-snug text-white sm:text-[20px]">{duty.plain_title}</span>
                  <span className="col-start-2 font-mono text-[14px] text-[#f5b915] sm:col-start-auto sm:text-[16px]">{shortArticle(duty.article)}</span>
                  <span className="col-start-2 sm:col-start-auto"><DutyStatus duty={duty} /></span>
                </button>
              );
              return (
                <motion.li key={duty.id} {...rise(2 + i)}>
                  {opened === duty.id ? (
                    <Ring radius={24} width={2}>{row}</Ring>
                  ) : (
                    <div className={cx(glass, "rounded-[24px] transition-colors hover:border-white/25")}>{row}</div>
                  )}
                </motion.li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
