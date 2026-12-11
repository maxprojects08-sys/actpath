"use client";

import type { Subject } from "./App";
import { StorePanel } from "./Judge";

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
    <section className="mx-auto max-w-6xl px-5 pt-20 sm:px-8" aria-labelledby="judge-intro">
      <div className="border-t border-ink pt-8">
        <h2 id="judge-intro" className="display text-[28px] font-semibold leading-tight">For judges: where to look</h2>
        <p className="mt-2 max-w-[62ch] text-[16px] text-ink-2">Under the hood is on, so every screen also shows the queries and the store that answered.</p>
        <ul className="mt-6 grid grid-cols-1 gap-x-10 md:grid-cols-3">
          {tours.map(([title, body, go]) => (
            <li key={title} className="border-t border-line">
              <button onClick={go} className="group block w-full py-4 text-left">
                <span className="block text-[17px] font-semibold text-ink underline decoration-transparent decoration-2 underline-offset-4 group-hover:decoration-gold">{title}</span>
                <span className="mt-1 block text-[14.5px] leading-relaxed text-ink-2">{body}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className="mt-12"><StorePanel /></div>
      </div>
    </section>
  );
}
