"use client";

import { motion, useReducedMotion } from "framer-motion";

/** Lower-cases a leading capital unless the word is an acronym ("Email spam" but "CV screening"). */
export const midSentence = (t: string) => (/^[A-Z][a-z]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t);

/**
 * The wait between the wizard and the verdict: the person's own subject set in type, and the path
 * as four quiet stations the gold travels along, so the verdict's path reads as its continuation.
 */
export default function Checking({ subject, description }: { subject?: string; description?: string }) {
  const reduce = useReducedMotion();
  const stations = [0, 1, 2, 3];
  return (
    <div className="mt-10 max-w-3xl sm:mt-12" role="status" aria-live="polite">
      <p className="display text-[28px] font-semibold leading-tight text-ink sm:text-[34px]">
        Checking {subject ? midSentence(subject) : "your description"} against the Act
      </p>
      {description && (
        <p className="display mt-4 max-w-[60ch] text-[17px] leading-relaxed text-ink-2 sm:text-[18px]">&ldquo;{description}&rdquo;</p>
      )}
      <div className="relative mt-10 h-[14px] w-full max-w-md" aria-hidden>
        <span className="absolute inset-x-[6px] top-1/2 h-[2px] -translate-y-1/2 bg-line" />
        {!reduce && (
          <motion.span className="absolute left-[6px] right-[6px] top-1/2 h-[3px] -translate-y-1/2 bg-gold" style={{ originX: 0 }}
            initial={{ scaleX: 0 }} animate={{ scaleX: [0, 1, 1], opacity: [1, 1, 0] }}
            transition={{ duration: 2.4, times: [0, 0.75, 1], ease: [0.45, 0, 0.2, 1], repeat: Infinity }} />
        )}
        <div className="relative flex h-full items-center justify-between">
          {stations.map((i) => (
            <span key={i} className="block size-[12px] rounded-full border-2 border-ink bg-paper ring-4 ring-paper" />
          ))}
        </div>
      </div>
      <p className="mt-4 text-[14px] text-ink-3">Walking the legal graph from your facts to the dates that apply.</p>
    </div>
  );
}
