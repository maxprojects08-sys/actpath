"use client";

import { useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { cx } from "../ui";
import { midSentence } from "./Checking";

/** What the engine does for one check, in order. The bar is paced over these; the answer itself comes from the API. */
const STEPS = ["Reading your description", "Walking the graph", "Checking dates"];
/** The bar reaches 90% in this time, then waits there for the answer. */
const RUN_MS = 1100;
/** From wherever the bar stands to 100% once the answer is in. */
const FINISH_MS = 360;
/** A short hold at 100% before the verdict is revealed. */
const HOLD_MS = 200;

const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);
const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

/**
 * The short wait after a check is sent: a progress bar that runs to about 90%, waits there for the
 * API if it is still working, then completes and hands over to the verdict. About 1.2 to 1.8 s in all.
 * With reduced motion the bar is not animated and the verdict follows as soon as the answer is in.
 */
export default function Loader({ ready, onFinished, subject }: { ready: boolean; onFinished: () => void; subject?: string }) {
  const reduce = useReducedMotion();
  const [progress, setProgress] = useState(0);
  const readyRef = useRef(ready);
  readyRef.current = ready;
  const finished = useRef(onFinished);
  finished.current = onFinished;

  useEffect(() => {
    if (reduce) return;
    const start = performance.now();
    let finishAt: number | null = null;
    let finishFrom = 0;
    let raf = 0;
    let hold: ReturnType<typeof setTimeout> | undefined;
    const tick = () => {
      const now = performance.now();
      const t = now - start;
      // Up to 90% on a fixed pace; past that, a slow creep towards 94% while the API is still working.
      let value = t < RUN_MS ? 90 * easeOut(t / RUN_MS) : 90 + 4 * (1 - Math.exp(-(t - RUN_MS) / 3000));
      if (finishAt === null && readyRef.current && t >= RUN_MS) { finishAt = now; finishFrom = value; }
      if (finishAt !== null) {
        const k = Math.min(1, (now - finishAt) / FINISH_MS);
        value = finishFrom + (100 - finishFrom) * easeInOut(k);
        if (k >= 1) {
          setProgress(100);
          hold = setTimeout(() => finished.current(), HOLD_MS);
          return;
        }
      }
      setProgress(value);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); if (hold) clearTimeout(hold); };
  }, [reduce]);

  // Reduced motion: no paced bar, the answer is shown as soon as it is in.
  useEffect(() => { if (reduce && ready) finished.current(); }, [reduce, ready]);

  const shown = reduce ? (ready ? 100 : 50) : progress;
  const at = shown >= 100 ? STEPS.length : Math.min(STEPS.length - 1, Math.floor(shown / (90 / STEPS.length)));

  return (
    <div className="mx-auto flex min-h-[min(560px,calc(100svh-200px))] max-w-[440px] flex-col items-center justify-center text-center" role="status" aria-live="polite">
      <p className="text-[15px] text-ink-2">
        Checking <span className="font-semibold text-ink">{subject ? midSentence(subject) : "your AI"}</span> against the Act
      </p>
      <div className="mt-6 w-full">
        <div className="relative h-[6px] w-full overflow-hidden rounded-full bg-white/[0.08]"
          role="progressbar" aria-label="Checking progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(shown)}>
          <span className="absolute inset-y-0 left-0 rounded-full bg-[linear-gradient(90deg,#f5b915,#ff8a3d_45%,#ff4f6d_75%,#7c6cff)] shadow-[0_0_14px_rgba(245,185,21,0.55)]"
            style={{ width: `${shown}%` }} />
        </div>
        <p className="tnum mt-3 text-right font-mono text-[12px] text-ink-3" aria-hidden>{Math.round(shown)}%</p>
      </div>
      <ol className="mt-2 w-full space-y-2 text-left">
        {STEPS.map((step, i) => {
          const done = i < at;
          const now = i === at;
          return (
            <li key={step} className={cx("flex items-center gap-3 text-[15px] transition-colors duration-300", done ? "text-ink-2" : now ? "text-ink" : "text-ink-3/60")}>
              <span aria-hidden className={cx("grid size-[18px] shrink-0 place-items-center rounded-full border transition-colors duration-300",
                done ? "border-gold bg-gold text-[#120d00]" : now ? "border-gold" : "border-white/20")}>
                {done ? (
                  <svg viewBox="0 0 12 12" className="size-2.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M2.5 6.2 5 8.5l4.5-5" /></svg>
                ) : now ? <span className="size-1.5 animate-pulse rounded-full bg-gold" /> : null}
              </span>
              <span className={now ? "font-medium" : undefined}>{step}</span>
              {done && <span className="sr-only">, done</span>}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
