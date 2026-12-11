"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useId, useRef, useState, type ReactNode } from "react";

const MIN = 12;
const FULL = 60;
const LINE = 44; // px between ruled lines; the textarea's line height

/**
 * The one place to write, set like a form you fill in: ruled lines, the description in the serif.
 * A gold rule under the lines grows as the description gets long enough to check.
 */
export default function AskBox({ onAsk, initial = "", busy = false, autoFocus = true, label = "Describe what your AI does", submitLabel = "Check", note, rows = 3 }: {
  onAsk: (text: string) => void; initial?: string; busy?: boolean; autoFocus?: boolean; label?: string; submitLabel?: string; note?: ReactNode; rows?: number;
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
      className="rounded-sheet bg-card px-5 pb-5 pt-5 text-left shadow-[0_24px_50px_-36px_rgb(20_35_75/0.5)] ring-1 ring-line transition-shadow focus-within:ring-[1.5px] focus-within:ring-ink/80 sm:px-8 sm:pb-6 sm:pt-7"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <label htmlFor={id} className="text-[15px] font-semibold text-ink">{label}</label>
        {note && <span className="text-[13.5px] text-ink-3">{note}</span>}
      </div>
      <div className="relative mt-2">
        <textarea
          id={id} ref={ref} value={text} rows={rows} autoFocus={autoFocus}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
          placeholder="For example: it ranks job applicants and shortlists them for interviews."
          aria-describedby={`${id}-hint`}
          style={{
            lineHeight: `${LINE}px`,
            backgroundImage: `linear-gradient(to bottom, transparent ${LINE - 1}px, var(--color-line) ${LINE - 1}px)`,
            backgroundSize: `100% ${LINE}px`,
            backgroundAttachment: "local",
          }}
          className="display block w-full resize-none bg-transparent text-[21px] tracking-normal text-ink placeholder:text-ink-3/85 focus-visible:outline-none sm:text-[24px]"
        />
        <motion.span
          aria-hidden
          className="absolute bottom-0 left-0 h-[3px] w-full origin-left bg-gold"
          initial={false}
          animate={{ scaleX: progress }}
          transition={reduce ? { duration: 0 } : { type: "spring", damping: 34, stiffness: 260 }}
        />
      </div>
      <div className="mt-4 flex items-center justify-between gap-3">
        <span id={`${id}-hint`} className="text-[14px] text-ink-3">
          {ready ? <span className="hidden sm:inline">Press Enter to check</span> : <><span className="sm:hidden">A sentence or two</span><span className="hidden sm:inline">One or two sentences is enough</span></>}
        </span>
        <button type="submit" disabled={!ready || busy}
          className="inline-flex min-h-11 items-center rounded-control bg-ink px-6 text-[16px] font-semibold text-white transition-colors hover:bg-[#1d3166] disabled:cursor-not-allowed disabled:bg-line-2 disabled:text-ink-3">
          {busy ? "Reading" : submitLabel}
        </button>
      </div>
    </form>
  );
}
