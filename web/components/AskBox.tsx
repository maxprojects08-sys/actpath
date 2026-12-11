"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";

const MIN = 12;

/**
 * The one place to write: a large pill with a slowly turning spectrum border and a round gold send
 * button. The text area grows with the description; Enter sends, Shift+Enter breaks the line.
 */
export default function AskBox({ onAsk, initial = "", busy = false, autoFocus = true, label = "Describe what your AI does", submitLabel = "Check", note, rows = 1, size = "lg" }: {
  onAsk: (text: string) => void; initial?: string; busy?: boolean; autoFocus?: boolean; label?: string; submitLabel?: string;
  note?: ReactNode; rows?: number; size?: "lg" | "md";
}) {
  const [text, setText] = useState(initial);
  const ref = useRef<HTMLTextAreaElement>(null);
  const id = useId();
  const reduce = useReducedMotion();
  const ready = text.trim().length >= MIN;
  const [nudge, setNudge] = useState(false);
  // The button is always shown as the action; pressed too early it points back to the text instead.
  const submit = () => {
    if (busy) return;
    if (!ready) { setNudge(true); ref.current?.focus(); return; }
    onAsk(text.trim());
  };
  // Grow with the text, from one line up to five.
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [text]);
  const lg = size === "lg";

  return (
    <form onSubmit={(e) => { e.preventDefault(); submit(); }} className="text-left">
      <motion.div
        initial={reduce ? false : { opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
        style={{ ["--spectrum-w" as string]: "2px" }}
        className={"spectrum spectrum-glow flex items-end gap-3 rounded-[40px] bg-[linear-gradient(180deg,#0f1424,#0a0d18)] " +
          (lg ? "py-2 pl-5 pr-2 sm:pl-7" : "py-1.5 pl-5 pr-1.5 sm:pl-6")}>
        <label htmlFor={id} className="sr-only">{label}</label>
        <textarea
          id={id} ref={ref} value={text} rows={rows} autoFocus={autoFocus}
          onChange={(e) => { setText(e.target.value); if (nudge) setNudge(false); }}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
          placeholder="Our AI ranks job applicants"
          aria-describedby={`${id}-hint`}
          className={"block max-h-[40vh] min-w-0 flex-1 resize-none bg-transparent font-medium leading-[1.3] tracking-[-0.01em] text-ink caret-gold placeholder:text-ink-3 focus-visible:outline-none " +
            (lg ? "py-2.5 text-[17px] sm:text-[19px]" : "py-2 text-[16px] sm:text-[17px]")}
        />
        <button type="submit" aria-disabled={!ready || busy} aria-label={busy ? "Reading your description" : submitLabel}
          className={"grid shrink-0 place-items-center self-end rounded-full bg-gold text-[#120d00] shadow-[0_0_20px_rgba(245,185,21,0.3)] transition-[background-color,transform] duration-300 hover:bg-[#ffc93a] active:scale-95 aria-disabled:hover:bg-gold " +
            (lg ? "size-11 sm:size-12" : "size-10 sm:size-11")}>
          {busy
            ? <span aria-hidden className="size-5 animate-spin rounded-full border-2 border-[#120d00]/30 border-t-[#120d00]" />
            : <svg aria-hidden viewBox="0 0 40 16" className={lg ? "w-6" : "w-5"} fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><path d="M2 8h35M30 2l7 6-7 6" /></svg>}
        </button>
      </motion.div>
      <p id={`${id}-hint`} aria-live="polite" className={"mt-3 min-h-6 text-center text-[14px] " + (nudge && !ready ? "font-medium text-gold" : "text-ink-3")}>
        {nudge && !ready ? "Write a sentence about what it does first" : note ?? <span className="sr-only">Press Enter to {submitLabel.toLowerCase()}</span>}
      </p>
    </form>
  );
}
