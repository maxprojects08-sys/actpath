"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { ScreenResponse } from "@/lib/types";
import type { Subject } from "./App";
import EvidenceGraph from "./EvidenceGraph";
import { StorePanel } from "./Judge";
import Coverage from "./judge/Coverage";
import ExhaustiveParity from "./judge/ExhaustiveParity";
import Fold from "./judge/Fold";
import LlmBaseline from "./judge/LlmBaseline";
import { ErrorNote, Skeleton } from "./ui";

const SHOWCASE = "recruitment-screening";
const demo = (id: string): Subject => ({ input: { demo_id: id }, name: "", description: "", demoId: id });

/**
 * Shown on the landing page while the evidence is on: one real answer drawn as the graph that proves
 * it, large and first; then where to go next, and the checks folded to one row each.
 */
export default function JudgeIntro({ onDemo, onExplore }: { onDemo: (s: Subject) => void; onExplore: () => void }) {
  const [screen, setScreen] = useState<ScreenResponse | null>(null);
  const [title, setTitle] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    api.screen({ demo_id: SHOWCASE }).then((s) => { if (live) setScreen(s); }).catch(() => { if (live) setFailed(true); });
    api.demos().then((d) => { if (live) setTitle(d.demos.find((x) => x.id === SHOWCASE)?.title ?? null); }).catch(() => undefined);
    return () => { live = false; };
  }, []);
  const go = "min-h-11 rounded-full px-5 text-[15px] font-semibold transition-colors";

  return (
    <>
      <section className="mt-20" aria-labelledby="judge-intro">
        <h2 id="judge-intro" className="display text-center text-[32px] leading-[1.05] text-ink sm:text-[48px]">Expert mode</h2>
        <p className="mx-auto mt-3 max-w-[46ch] text-center text-[16px] leading-relaxed text-ink-2">
          Every answer is a path through the Act. {title ? <>{title}: the gold line is the path the graph walked to its verdict.</> : "The gold line is the path the graph walked to its verdict."}
        </p>
        <div className="mt-8">
          {failed && <ErrorNote message="The example could not be loaded." />}
          {!screen && !failed && <Skeleton className="h-[560px] rounded-[24px]" />}
          {screen && (
            <EvidenceGraph nodes={screen.evidence_graph.main_chain.nodes} edges={screen.evidence_graph.main_chain.edges}
              highlightIds={screen.verdict?.evidence?.path_node_ids} height={560} label={`Evidence graph for the example${title ? `: ${title}` : ""}`} />
          )}
        </div>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <button onClick={() => onDemo(demo(SHOWCASE))} className={`${go} bg-gold text-[#120d00] hover:bg-gold-deep`}>Open this result</button>
          <button onClick={() => onDemo(demo("cv-formatting-tool"))} className={`${go} text-ink ring-1 ring-inset ring-white/20 hover:bg-white/[0.06]`}>See one fact flip a verdict</button>
          <button onClick={onExplore} className={`${go} text-ink ring-1 ring-inset ring-white/20 hover:bg-white/[0.06]`}>Explore the whole Act</button>
        </div>
      </section>
      <section className="mx-auto mt-16 max-w-5xl" aria-labelledby="judge-checks">
        <h2 id="judge-checks" className="display text-[24px] text-ink sm:text-[28px]">The checks behind it</h2>
        <div className="mt-4 space-y-3">
          <Fold title="The store that answered" hint="One file, opened read-only, checked against its source."><StorePanel compact /></Fold>
          <Fold title="Official text coverage" hint="How much of the EUR-Lex text is in the graph."><Coverage bare /></Fold>
          <Fold title="Two engines, every combination" hint="The app's engine against an independent one."><ExhaustiveParity bare /></Fold>
          <Fold title="AI alone vs ActPath" hint="The same cases answered by general-purpose models."><LlmBaseline bare /></Fold>
        </div>
        <p className="mt-4 text-[13.5px] text-ink-3">
          Reported upstream:{" "}
          <a href="https://github.com/relatedb/relate/issues/1803" target="_blank" rel="noopener noreferrer"
            className="inline-flex min-h-11 items-center font-mono text-[13px] text-ink-2 underline decoration-white/20 underline-offset-4 hover:text-ink hover:decoration-white/60 sm:min-h-0">relatedb/relate#1803</a>
        </p>
      </section>
    </>
  );
}
