"use client";

import type { Subject } from "./App";
import { StorePanel } from "./Judge";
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
      <section className="mt-16 grid grid-cols-1 gap-x-12 border-t border-line pt-6 lg:grid-cols-12" aria-labelledby="judge-intro">
        <div className="lg:col-span-5">
          <h2 id="judge-intro" className="display text-[22px] font-semibold">Where to look</h2>
          <p className="mt-2 max-w-[34ch] text-[15px] leading-relaxed text-ink-2">Under the hood is on, so every screen also shows its queries and the store that answered.</p>
        </div>
        <ul className="mt-4 lg:col-span-7 lg:mt-0">
          {tours.map(([title, body, go]) => (
            <li key={title} className="border-b border-line first:border-t first:lg:border-t-0">
              <button onClick={go} className="group block w-full py-4 text-left">
                <span className="block text-[17px] font-semibold text-ink underline decoration-transparent decoration-2 underline-offset-4 group-hover:decoration-gold">{title}</span>
                <span className="mt-1 block max-w-[62ch] text-[15px] leading-relaxed text-ink-2">{body}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
      <section className="mt-16 grid grid-cols-1 gap-x-12 border-t border-line pt-6 lg:grid-cols-12" aria-labelledby="judge-store">
        <div className="lg:col-span-5">
          <h2 id="judge-store" className="display text-[22px] font-semibold">The Relate store</h2>
          <p className="mt-2 max-w-[34ch] text-[15px] leading-relaxed text-ink-2">Every answer is read from this one file. Its layers, bridges and indexes are under the hood of any result.</p>
        </div>
        <div className="mt-4 lg:col-span-7 lg:mt-0"><StorePanel compact /></div>
      </section>
      {/* Measured results only: the same cases answered by general-purpose models alone. */}
      <div className="-mx-5 mt-16 sm:-mx-8 [&>section]:pt-0"><LlmBaseline /></div>
    </>
  );
}
