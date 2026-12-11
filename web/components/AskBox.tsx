"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useId, useRef, useState } from "react";
import { cx } from "./ui";

const MIN = 12;
const FULL = 60;

/**
 * The one place to write. A thread runs down the left margin from a start node to an end node by the
 * button: it fills with gold as the description grows, and the end node turns gold once there is
 * enough to check. The same grammar as the logo and the verdict path.
 */
export default function AskBox({ onAsk, initial = "", busy = false, autoFocus = true, label = "Describe what your AI does", submitLabel = "Check" }: {
  onAsk: (text: string) => void; initial?: string; busy?: boolean; autoFocus?: boolean; label?: string; submitLabel?: string;
}) {
  const [text, setText] = useState(initial);
  const ref = useRef<HTMLTextAreaElement>(null);
  const id = useId();
  const reduce = useReducedMotion();
  const length = text.trim().length;
  const ready = length >= MIN;
  const progress = Math.min(1, length / FULL);
  const submit = () => { if (ready && !busy) onAsk(text.trim()); };

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); submit(); }}
      onClick={(e) => { if (e.target === e.currentTarget) ref.current?.focus(); }}
      className="group relative grid grid-cols-[28px_1fr] rounded-sheet bg-card text-left ring-1 ring-line transition-shadow focus-within:ring-2 focus-within:ring-ink sm:grid-cols-[44px_1fr]"
    >
      {/* The margin thread. Decorative: the button's enabled state says the same thing. */}
      <div aria-hidden className="relative">
        <span className="absolute left-1/2 top-[30px] size-[11px] -translate-x-1/2 rounded-full border-2 border-ink bg-card sm:top-[38px]" />
        <span className="absolute bottom-[34px] left-1/2 top-[41px] w-[2px] -translate-x-1/2 bg-line sm:top-[49px]" />
        <motion.span
          className="absolute left-1/2 top-[41px] w-[2px] -translate-x-1/2 origin-top bg-gold sm:top-[49px]"
          style={{ bottom: 34 }}
          initial={false}
          animate={{ scaleY: progress }}
          transition={reduce ? { duration: 0 } : { type: "spring", damping: 32, stiffness: 240 }}
        />
        <span className={cx("absolute bottom-[23px] left-1/2 size-[13px] -translate-x-1/2 rounded-full border-2 transition-colors duration-200",
          ready ? "border-gold bg-gold" : "border-line bg-card")} />
      </div>

      <div className="min-w-0 pr-4 sm:pr-6">
        <label htmlFor={id} className="block pt-5 text-[14px] font-medium text-ink-2 sm:pt-7">{label}</label>
        <textarea
          id={id} ref={ref} value={text} rows={3} autoFocus={autoFocus}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
          placeholder="For example: it ranks job applicants and shortlists them for interviews."
          aria-describedby={`${id}-hint`}
          className="display mt-1.5 block w-full resize-none bg-transparent text-[21px] leading-[1.4] tracking-normal text-ink placeholder:text-ink-3/80 focus-visible:outline-none sm:text-[25px]"
        />
        <div className="flex items-center justify-between gap-3 pb-4 pt-3 sm:pb-5">
          <span id={`${id}-hint`} className="text-[13.5px] text-ink-3">
            {ready ? <span className="hidden sm:inline">Press Enter to check</span> : <><span className="sm:hidden">A sentence or two</span><span className="hidden sm:inline">One or two sentences is enough</span></>}
          </span>
          <button type="submit" disabled={!ready || busy}
            className="inline-flex min-h-11 items-center rounded-control bg-ink px-6 text-[16px] font-semibold text-white transition-colors hover:bg-[#1d3166] disabled:cursor-not-allowed disabled:bg-line-2 disabled:text-ink-3">
            {busy ? "Reading" : submitLabel}
          </button>
        </div>
      </div>
    </form>
  );
}
