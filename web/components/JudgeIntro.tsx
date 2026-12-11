"use client";

import type { Subject } from "./App";
import { StorePanel } from "./Judge";
import Coverage from "./judge/Coverage";
import ExhaustiveParity from "./judge/ExhaustiveParity";
import LlmBaseline from "./judge/LlmBaseline";

/** Shown on the landing page in judge mode: where to look first, and the live store. */
export default function JudgeIntro({ onDemo, onExplore }: { onDemo: (s: Subject) => void; onExplore: () => void }) {
  const tours: [string, string, () => void][] = [
    ["Hiring screener, end to end", "The verdict path, time travel, re-checked claims and every Cypher query behind them.",
      () => onDemo({ input: { demo_id: "recruitment-screening" }, name: "", description: "", demoId: "recruitment-screening" })],
    ["One fact flips the verdict", "A CV formatting tool: switch on profiling and compare the two paths and the graph diff.",
      () => onDemo({ input: { demo_id: "cv-formatting-tool" }, name: "", description: "", demoId: "cv-formatting-tool" })],
    ["The whole Act as a graph", "Full-text search over the official wording, CONTAINS and REFERS_TO navigation, saved Cypher questions and Relate in the browser.", onExplore],
  ];
  return (
    <>
      <section className="mt-20" aria-labelledby="judge-intro">
        <p className="label">Under the hood is on</p>
        <h2 id="judge-intro" className="display mt-3 text-[36px] leading-[1.05] text-ink sm:text-[52px]">Where to <span className="text-gold">look</span></h2>
        <p className="mt-3 max-w-[52ch] text-[17px] leading-relaxed text-ink-2">Every screen now also shows its queries and the store that answered.</p>
        <ul className="mt-8 grid grid-cols-1 gap-4 md:grid-cols-3">
          {tours.map(([title, body, go], i) => (
            <li key={title} className="flex">
              <button onClick={go} className="glass group flex w-full flex-col rounded-[24px] p-6 text-left transition-colors hover:bg-white/[0.05] sm:p-7">
                <span className="cite text-[13px] text-gold">0{i + 1}</span>
                <span className="mt-3 block text-[20px] font-semibold leading-snug text-ink">{title}</span>
                <span className="mt-2 block text-[15px] leading-relaxed text-ink-2">{body}</span>
                <span aria-hidden className="mt-auto pt-5 text-[15px] font-medium text-gold transition-transform duration-300 group-hover:translate-x-1">Open &rarr;</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
      <section className="glass mt-16 grid grid-cols-1 gap-x-12 gap-y-6 rounded-[36px] p-6 sm:p-10 lg:grid-cols-12" aria-labelledby="judge-store">
        <div className="lg:col-span-4">
          <p className="label">One file</p>
          <h2 id="judge-store" className="display mt-3 text-[30px] leading-tight text-ink sm:text-[40px]">The Relate store</h2>
          <p className="mt-3 max-w-[34ch] text-[16px] leading-relaxed text-ink-2">Every answer is read from this one file. Its layers, bridges and indexes are under the hood of any result.</p>
        </div>
        <div className="min-w-0 lg:col-span-8"><StorePanel compact /></div>
      </section>
      {/* How much of the official EUR-Lex text is in the graph, from the generated coverage report. */}
      <div className="mt-20"><Coverage /></div>
      {/* Every valid input combination, screened by both engines. */}
      <div className="mt-20"><ExhaustiveParity /></div>
      {/* Measured results only: the same cases answered by general-purpose models alone. */}
      <div className="mt-20"><LlmBaseline /></div>
    </>
  );
}
