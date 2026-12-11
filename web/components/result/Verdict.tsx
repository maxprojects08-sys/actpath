"use client";

import { motion, useReducedMotion } from "framer-motion";
import { formatDate } from "@/lib/format";
import type { DutyPayload, VerdictPayload } from "@/lib/types";
import { cx, verdictStyle } from "../ui";
import { EASE, GOLD, Orb, RED, TEAL, toneFor } from "./look";
import { shortArticle } from "./Overview";

/** The colour of a verdict: red for high-risk and prohibited, teal for safe, gold for duties in between. */
export const toneColour = (label?: string | null) => {
  const tone = toneFor(label);
  return tone === "red" ? RED : tone === "teal" ? TEAL : GOLD;
};

/**
 * The verdict, centred and large, in its colour. On first arrival it is revealed in one orchestrated
 * moment: a ring of light opens from the centre, the orb lands, the word comes into focus, then the
 * one-sentence reason. `play` is false when coming back to the result, so it is not replayed.
 */
export function VerdictHero({ verdict, context, role, play, onDuties }: {
  verdict: VerdictPayload; context?: React.ReactNode; role?: string | null; play: boolean; onDuties?: () => void;
}) {
  const reduce = useReducedMotion();
  const animate = play && !reduce;
  const colour = toneColour(verdict.label);
  const word = verdictStyle(verdict.label).word;
  const from = <T,>(v: T) => (animate ? v : false);

  return (
    <section aria-labelledby="verdict-title" className="relative flex min-h-[min(480px,calc(100svh-240px))] flex-col items-center justify-center overflow-x-clip py-8 text-center sm:min-h-[min(600px,calc(100svh-180px))] sm:py-10">
      {/* The glow behind the verdict: one burst when revealed, then a soft steady light. */}
      <motion.span aria-hidden className="pointer-events-none absolute left-1/2 top-1/2 -z-10 size-[min(520px,90vw)] -translate-x-1/2 -translate-y-1/2 rounded-full"
        style={{ background: `radial-gradient(circle, ${colour}2e 0%, ${colour}10 40%, transparent 70%)` }}
        initial={from({ opacity: 0, scale: 0.4 })} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 1.1, ease: EASE }} />
      {animate && (
        <motion.span aria-hidden className="pointer-events-none absolute left-1/2 top-1/2 -z-10 size-40 -translate-x-1/2 -translate-y-1/2 rounded-full border-2"
          style={{ borderColor: colour }}
          initial={{ opacity: 0.8, scale: 0.2 }} animate={{ opacity: 0, scale: 3.2 }} transition={{ duration: 1.2, ease: EASE, delay: 0.1 }} />
      )}
      {context && (
        <motion.div initial={from({ opacity: 0 })} animate={{ opacity: 1 }} transition={{ duration: 0.4, delay: 0.7 }}
          className="max-w-[56ch] text-[14.5px] text-ink-3">{context}</motion.div>
      )}
      <motion.span initial={from({ scale: 0, opacity: 0 })} animate={{ scale: 1, opacity: 1 }}
        transition={animate ? { type: "spring", stiffness: 260, damping: 16, delay: 0.05 } : { duration: 0 }}
        className="mt-8 inline-block">
        <Orb tone={toneFor(verdict.label)} size={56} />
      </motion.span>
      <motion.p initial={from({ opacity: 0 })} animate={{ opacity: 1 }} transition={{ duration: 0.4, delay: 0.25 }}
        className="mt-6 text-[13px] font-medium text-ink-3">
        {role === "provider" ? "Verdict for you as the provider" : role === "deployer" ? "Verdict for you as the deployer" : "Verdict"}
      </motion.p>
      <motion.h1 id="verdict-title" tabIndex={-1}
        initial={from({ opacity: 0, y: 14, scale: 0.94, filter: "blur(10px)" })} animate={{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)" }}
        transition={{ duration: 0.7, ease: EASE, delay: 0.2 }}
        className="display mt-2 max-w-[14ch] text-[44px] leading-[1.02] focus-visible:outline-none sm:text-[60px] lg:text-[72px]"
        style={{ color: colour, textShadow: `0 0 48px ${colour}55` }}>
        {word}
      </motion.h1>
      <motion.p initial={from({ opacity: 0, y: 8 })} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: EASE, delay: 0.6 }}
        className="mt-5 max-w-[56ch] text-[16px] leading-relaxed text-ink-2 sm:text-[17px]">
        {verdict.why}
      </motion.p>
      {onDuties && (
        <motion.button initial={from({ opacity: 0 })} animate={{ opacity: 1 }} transition={{ duration: 0.4, delay: 0.9 }}
          onClick={onDuties}
          className="no-print mt-8 inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-[14.5px] font-medium text-ink-2 hover:text-ink">
          What you need to do
          <motion.svg aria-hidden viewBox="0 0 16 16" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
            animate={reduce ? undefined : { y: [0, 3, 0] }} transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut", delay: 1.2 }}>
            <path d="M3.5 6 8 10.5 12.5 6" />
          </motion.svg>
        </motion.button>
      )}
    </section>
  );
}

/** When a duty applies: "In force", or the date it starts, as the API gives it. */
function When({ duty }: { duty: DutyPayload }) {
  if (duty.in_force_on_as_of) return <span className="font-medium text-[#3fe0cc]">In force</span>;
  return <span className="text-ink-2">{duty.applies_from ? `From ${formatDate(duty.applies_from)}` : "No fixed date"}</span>;
}

/** The duties as a plain list: what to do, the article, and when it applies. A row opens the duty. */
export function DutyList({ duties, onOpen, opened, asOf, today }: {
  duties: DutyPayload[]; onOpen: (d: DutyPayload) => void; opened?: string | null; asOf: string; today: boolean;
}) {
  return (
    <section id="duties" aria-labelledby="duties-title" className="mx-auto max-w-[760px] scroll-mt-24">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 id="duties-title" className="display text-[24px] leading-tight tracking-[-0.03em] text-ink sm:text-[28px]">What you need to do</h2>
        {!today && <p className="text-[14px] text-ink-3">As of {formatDate(asOf, true)}</p>}
      </div>
      {duties.length === 0 ? (
        <p className="mt-4 text-[16px] text-ink-2">No duties were found for these facts.</p>
      ) : (
        <ul className="mt-5 divide-y divide-white/[0.08] border-y border-white/[0.08]">
          {duties.map((duty) => (
            <li key={duty.id}>
              <button onClick={() => onOpen(duty)} data-duty={duty.id}
                aria-label={`${duty.plain_title}, ${duty.article}, ${duty.in_force_on_as_of ? "in force" : duty.applies_from ? `from ${formatDate(duty.applies_from, true)}` : "no fixed date"}. Open the duty`}
                className={cx("group grid w-full grid-cols-[10px_minmax(0,1fr)] items-baseline gap-x-4 gap-y-1 px-1 py-4 sm:grid-cols-[10px_minmax(0,1fr)_auto] text-left transition-colors hover:bg-white/[0.03] sm:px-3",
                  opened === duty.id && "bg-white/[0.04]")}>
                <span aria-hidden className={cx("size-2 translate-y-[-1px] rounded-full", duty.in_force_on_as_of ? "bg-gold shadow-[0_0_10px_rgba(245,185,21,0.6)]" : "bg-white/25")} />
                <span className="min-w-0">
                  <span className="block text-[16px] font-semibold leading-snug text-ink group-hover:underline group-hover:decoration-white/30 group-hover:underline-offset-4">{duty.plain_title}</span>
                  <span className="mt-0.5 block font-mono text-[12.5px] text-ink-3">{shortArticle(duty.article)}</span>
                </span>
                <span className="col-start-2 whitespace-nowrap text-[14px] sm:col-start-auto sm:text-right"><When duty={duty} /></span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
