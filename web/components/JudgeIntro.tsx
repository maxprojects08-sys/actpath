"use client";

import { ArrowRight, FlaskConical, GitCompareArrows, Search } from "lucide-react";
import type { Subject } from "./App";
import { StorePanel } from "./Judge";
import { Pill } from "./ui";

/** Shown on the landing page in judge mode: where to look first, and the live store. */
export default function JudgeIntro({ onDemo, onExplore }: { onDemo: (s: Subject) => void; onExplore: () => void }) {
  const tours: [typeof FlaskConical, string, string, () => void][] = [
    [FlaskConical, "Hiring screener, end to end", "Verdict, time travel, verified paths and every Cypher query behind them.",
      () => onDemo({ input: { demo_id: "recruitment-screening" }, name: "", description: "", demoId: "recruitment-screening" })],
    [GitCompareArrows, "One fact flips the verdict", "CV formatting tool: switch on profiling and watch the graph diff.",
      () => onDemo({ input: { demo_id: "cv-formatting-tool" }, name: "", description: "", demoId: "cv-formatting-tool" })],
    [Search, "The whole Act as a graph", "Full-text search over the official wording, CONTAINS and REFERS_TO navigation, modern Cypher questions.", onExplore],
  ];
  return (
    <section className="mx-auto max-w-6xl px-5 pt-16 sm:px-8" aria-labelledby="judge-intro">
      <div className="rounded-[28px] bg-line-2/60 p-5 ring-1 ring-line sm:p-8">
        <Pill className="bg-ink text-white">Under the hood</Pill>
        <h2 id="judge-intro" className="display mt-3 text-[30px] font-semibold">For judges: three places to look</h2>
        <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-3">
          {tours.map(([Icon, title, body, go]) => (
            <button key={title} onClick={go} className="group flex flex-col rounded-2xl bg-card p-5 text-left ring-1 ring-line hover:ring-ink-3">
              <Icon className="size-5 text-gold" aria-hidden />
              <span className="mt-3 text-[16px] font-medium">{title}</span>
              <span className="mt-1 flex-1 text-[14px] leading-relaxed text-ink-2">{body}</span>
              <span className="mt-4 inline-flex items-center gap-1 text-[13.5px] font-medium">Open <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden /></span>
            </button>
          ))}
        </div>
        <div className="mt-8"><StorePanel /></div>
      </div>
    </section>
  );
}
