"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import { countdownLabel, daysBetween, formatDate, todayIso } from "@/lib/format";
import type { DeadlineGroup, DutyPayload } from "@/lib/types";
import { cx } from "../ui";

/**
 * Move through the law's calendar. A quiet rail in the same gold as the verdict path: the part of the
 * calendar already reached is drawn, and the sentence above says how many duties apply on that day.
 */
export function TimeRail({ dates, starts = {}, value, onChange, total, active, loading }: {
  dates: string[]; /** How many of these duties start on each stop. */ starts?: Record<string, number>; value: string; onChange: (d: string) => void; total: number; active: number; loading: boolean;
}) {
  const reduce = useReducedMotion();
  const today = todayIso();
  const stops = dates.length ? dates : [today];
  const index = stops.indexOf(value);
  const custom = index === -1;
  const reached = custom ? stops.filter((d) => d <= value).length - 1 : index;
  const pct = stops.length > 1 ? (Math.max(0, reached) / (stops.length - 1)) * 100 : 0;
  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
        <p className="text-[17px] text-ink-2 sm:text-[19px]" aria-live="polite">
          {value === today && active < total ? (
            <>Today <span className="display font-semibold tabular-nums text-ink">{active}</span> of {total} apply. Move along the dates to see the rest start.</>
          ) : (
            <>On <span className="font-semibold text-ink">{value === today ? "today" : formatDate(value, true)}</span>,{" "}
            <span className="display font-semibold tabular-nums text-ink">{active}</span> of {total} {total === 1 ? "duty applies" : "duties apply"}.</>
          )}
          {loading && <span className="ml-2 text-[13px] text-ink-3">Updating</span>}
        </p>
        <label className="flex items-center gap-2 text-[13.5px] text-ink-3">
          Pick any date
          <input type="date" value={value} min="2024-08-01" max="2031-12-31" onChange={(e) => e.target.value && onChange(e.target.value)}
            className="min-h-11 rounded-md border border-line bg-card px-2 py-1 text-[13.5px] text-ink sm:min-h-0" />
        </label>
      </div>
      <div className="relative mt-5 px-[7px]" role="radiogroup" aria-label="Dates when duties change">
        <div className="absolute inset-x-[7px] top-[6px] h-[2px] bg-line" aria-hidden />
        <motion.div className="absolute left-[7px] top-[6px] h-[2px] bg-gold" aria-hidden initial={false}
          animate={{ width: `calc((100% - 14px) * ${pct / 100})` }} transition={reduce ? { duration: 0 } : { type: "spring", damping: 30, stiffness: 220 }} />
        <div className="relative flex justify-between">
          {stops.map((d, i) => {
            const on = d === value;
            const passed = i <= reached;
            return (
              <button key={d} role="radio" aria-checked={on} onClick={() => onChange(d)}
                className={cx("group -mx-[7px] flex min-w-11 flex-col gap-2 rounded-md", i === 0 ? "items-start" : i === stops.length - 1 ? "items-end" : "items-center")}>
                <span className={cx("block size-[14px] rounded-full ring-4 ring-paper transition-colors",
                  on ? "bg-gold" : passed ? "border-2 border-gold bg-paper" : "border-2 border-line bg-paper group-hover:border-ink-3")} />
                <span className={cx("whitespace-nowrap text-[12.5px] tabular-nums sm:text-[13.5px]", on ? "font-semibold text-ink" : "text-ink-3 group-hover:text-ink")}>
                  {d === today ? "Today" : formatDate(d)}
                </span>
                <span className="-mt-1.5 whitespace-nowrap text-[12px] tabular-nums text-ink-3">
                  {d !== today && starts[d] ? `${starts[d]} start` : "\u00a0"}
                </span>
              </button>
            );
          })}
        </div>
      </div>
      <p className="sr-only">{total - active} duties are not yet in force on this date.</p>
    </div>
  );
}

function DutyRow({ duty, asOf, onVerify, onGround }: { duty: DutyPayload; asOf: string; onVerify: () => void; onGround: () => void }) {
  const reduce = useReducedMotion();
  const [open, setOpen] = useState(false);
  const live = duty.in_force_on_as_of;
  const id = `duty-${duty.id}`;
  return (
    <li className="border-b border-line last:border-b-0">
      <button onClick={() => setOpen(!open)} aria-expanded={open} aria-controls={id}
        className="group grid w-full grid-cols-[14px_minmax(0,1fr)_auto] items-baseline gap-x-3 py-3 text-left">
        <span aria-hidden className={cx("relative top-[1px] block size-[9px] rounded-full", live ? "bg-gold" : "border-[1.5px] border-ink-3")} />
        <span className={cx("text-[15.5px] leading-snug group-hover:text-ink", live ? "font-medium text-ink" : "text-ink-2")}>
          {duty.plain_title}
          <span className="sr-only">{live ? ", applies on the chosen date" : ", not yet in force on the chosen date"}</span>
        </span>
        <span className="cite text-[14px] text-ink-2">{duty.article}</span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div id={id} initial={reduce ? false : { height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={reduce ? { opacity: 0 } : { height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }} className="overflow-hidden">
            <div className="pb-4 pl-[26px] pr-2">
              <p className="max-w-2xl text-[15px] leading-relaxed text-ink-2">{duty.plain_summary}</p>
              <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-[13.5px]">
                <button onClick={onGround} className="inline-flex min-h-11 items-center sm:min-h-0 font-medium text-ink underline decoration-gold decoration-2 underline-offset-4 hover:decoration-ink">Read the exact wording</button>
                {duty.evidence && <button onClick={onVerify} className="inline-flex min-h-11 items-center sm:min-h-0 text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">Re-check in the graph</button>}
                {duty.eurlex_url && <a href={duty.eurlex_url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center sm:min-h-0 text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">{duty.article} on EUR-Lex</a>}
                <span className="text-ink-3">{live ? "Applies" : countdownLabel(duty.applies_from ? daysBetween(asOf, duty.applies_from) : null)}</span>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
}

/** Duties as a ledger: the date they start on the left, what to do on the right. */
export function DutyLedger({ groups, duties, asOf, onVerify, onGround }: {
  groups: DeadlineGroup[]; duties: DutyPayload[]; asOf: string;
  onVerify: (d: DutyPayload) => void; onGround: (d: DutyPayload) => void;
}) {
  const byId = new Map(duties.map((d) => [d.id, d]));
  return (
    <div>
    <p className="no-print mb-3 text-[14px] text-ink-3">Open a duty for a short summary, its exact wording and the path that proves it.</p>
    <div className="border-t border-white/20">
      {groups.map((group) => {
        const list = group.duty_ids.map((id) => byId.get(id)).filter((d): d is DutyPayload => Boolean(d));
        const moved = [...new Set(list.map((d) => d.original_applies_from).filter((o): o is string => Boolean(o) && o !== group.date))];
        const reached = group.date ? group.date <= asOf : false;
        return (
          <section key={group.date ?? "none"} className="grid grid-cols-1 gap-x-8 border-b border-line py-4 md:grid-cols-[13rem_minmax(0,1fr)]" aria-label={group.date ? formatDate(group.date, true) : "No fixed date"}>
            <div className="pb-2 md:pt-2.5">
              <div className={cx("display text-[20px] font-semibold leading-tight", reached ? "text-ink" : "text-ink-2")}>
                {group.date ? formatDate(group.date, true) : "No fixed date"}
              </div>
              <div className="mt-1 text-[13.5px] text-ink-3">
                {group.heading}
                {moved.map((m) => <span key={m} className="block">Moved from <s>{formatDate(m, true)}</s></span>)}
              </div>
            </div>
            <ul>
              {list.map((duty) => (
                <DutyRow key={duty.id} duty={duty} asOf={asOf} onVerify={() => onVerify(duty)} onGround={() => onGround(duty)} />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
    </div>
  );
}
