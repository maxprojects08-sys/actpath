"use client";

import { cx } from "../ui";
import type { Source } from "./understood";

/** Moves to a station on the path and marks it briefly, so the words visibly land somewhere. */
export function goToStation(nodeId: string) {
  const el = document.getElementById(`station-${nodeId}`);
  if (!el) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
  el.focus({ preventScroll: true });
}

/**
 * The person's own description, read back with the phrases that decided the answer underlined in
 * the same style as the wizard's "What we understood". Each underlined phrase carries the number of
 * the path station it produced; hovering or focusing one lights that station.
 */
export default function YourWords({ text, sources, hot, onHot }: {
  text: string; sources: Source[]; hot: number | null; onHot: (n: number | null) => void;
}) {
  const marks = sources.filter((s) => s.at).sort((a, b) => a.at![0] - b.at![0]);
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const s of marks) {
    const [start, end] = s.at!;
    if (start > last) parts.push(text.slice(last, start));
    const words = text.slice(start, end);
    if (s.nodeId) {
      const id = s.nodeId;
      parts.push(
        <button key={s.fact.key} type="button" onClick={() => goToStation(id)}
          onMouseEnter={() => onHot(s.n)} onMouseLeave={() => onHot(null)} onFocus={() => onHot(s.n)} onBlur={() => onHot(null)}
          aria-label={`“${words}”: go to step ${s.n} of the path, ${s.fact.label}`}
          className="inline rounded-[2px] text-left">
          <span className={cx("rounded-[2px] text-ink underline decoration-gold decoration-2 underline-offset-[6px] [box-decoration-break:clone]", hot === s.n && "bg-gold-soft")}>{words}</span>
          <sup className="tnum ml-0.5 font-sans text-[11px] font-semibold text-gold-ink">{s.n}</sup>
        </button>,
      );
    } else {
      // Read from the words, but not a step on the path: underlined quietly, without a number.
      parts.push(<span key={s.fact.key} className="text-ink underline decoration-line-2 decoration-2 underline-offset-[6px]">{words}</span>);
    }
    last = end;
  }
  if (last < text.length) parts.push(text.slice(last));

  const linked = sources.filter((s) => s.nodeId && s.at).length;
  // Facts read from the sentence as a whole (no single phrase) that still put a step on the path.
  const whole = sources.filter((s) => s.nodeId && !s.at);
  const others = sources.filter((s) => !s.nodeId && s.fact.kind !== "topic");
  const lower = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);
  return (
    <div className="mb-8 max-w-3xl">
      <p className="text-[13.5px] text-ink-3">Your description</p>
      <p className="display mt-1.5 text-[18px] leading-[1.65] text-ink-2 sm:text-[20px]">{parts}</p>
      <p className="mt-2 text-[13.5px] leading-relaxed text-ink-3">
        {linked > 0 && `${linked === 1 ? "The numbered words put a step" : "The numbered words put steps"} on the path below. `}
        {whole.map((s) => (
          <button key={s.fact.key} type="button" onClick={() => goToStation(s.nodeId!)}
            onMouseEnter={() => onHot(s.n)} onMouseLeave={() => onHot(null)} onFocus={() => onHot(s.n)} onBlur={() => onHot(null)}
            className={cx("mr-1 rounded-[2px] text-left underline decoration-line-2 underline-offset-4 hover:text-ink hover:decoration-ink", hot === s.n && "bg-gold-soft")}>
            Read from the whole sentence: {lower(s.fact.label)}<sup className="tnum ml-0.5 text-[11px] font-semibold text-gold-ink">{s.n}</sup>.
          </button>
        ))}
        {linked === 0 && whole.length === 0 && "Your words set the facts behind the questions; your answers decided the path. "}
        {others.length > 0 && <>Also read from it: {others.map((s) => lower(s.fact.label)).join("; ")}.</>}
      </p>
    </div>
  );
}
