"use client";

import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { BenchmarkResponse, DemoItem, Role } from "@/lib/types";
import type { Subject } from "./App";
import AskBox from "./AskBox";
import JudgeIntro from "./JudgeIntro";
import { Skeleton } from "./ui";

/** Which examples get a chip under the ask pill. Their names come from /api/demos. */
const CHIPS = ["recruitment-screening", "credit-scoring", "customer-support-chatbot", "school-exam-emotion-monitoring"];
const EASE = [0.22, 1, 0.36, 1] as const;

/** The home page: one question, one pill to answer it, the role, and a few examples to try. */
export default function Landing({ judge, onAsk, onDemo, onExplore }: {
  judge: boolean; onAsk: (text: string, role?: Role) => void; onDemo: (s: Subject) => void; onExplore: () => void;
}) {
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [demos, setDemos] = useState<DemoItem[]>([]);
  const [role, setRole] = useState<Role | null>(null);
  // The examples could not be loaded: the row is left out rather than pulsing for ever.
  const [noDemos, setNoDemos] = useState(false);

  useEffect(() => {
    api.demos().then((d) => setDemos(d.demos)).catch(() => { setDemos([]); setNoDemos(true); });
    if (judge) api.benchmark().then(setBench).catch(() => setBench(null));
  }, [judge]);

  const open = (demo: DemoItem) => onDemo({ input: { demo_id: demo.id }, name: demo.title, description: demo.description, demoId: demo.id });
  const ev = bench?.evaluation;
  const chips = CHIPS.map((id) => demos.find((d) => d.id === id)).filter(Boolean) as DemoItem[];
  // Same props on the server and the client (no hydration mismatch); MotionConfig in App drops the rise for reduced motion.
  const rise = (i: number) => ({
    initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.6, ease: EASE, delay: 0.06 * i },
  });

  return (
    <div className="mx-auto max-w-[1440px] px-4 sm:px-8">
      <section className="flex min-h-[calc(100svh-64px)] flex-col items-center justify-center pb-24 pt-10 text-center sm:pt-12 lg:min-h-[calc(100svh-68px)]" aria-labelledby="ask-title">
        <motion.p {...rise(0)} className="label text-[12px] tracking-[0.2em]">EU AI Act screening</motion.p>
        <motion.h1 {...rise(1)} id="ask-title" className="display mt-4 text-[44px] font-extrabold leading-[1] tracking-[-0.04em] text-ink sm:text-[56px] xl:text-[64px]">
          Is my AI <span className="text-gold">legal?</span>
        </motion.h1>
        <motion.div {...rise(2)} className="mt-8 w-full max-w-[720px] sm:mt-10">
          <AskBox onAsk={(text) => onAsk(text, role ?? undefined)} label="Describe what your AI does" />
        </motion.div>
        <motion.div {...rise(3)} role="radiogroup" aria-label="Your role" className="mt-1 flex gap-2.5">
          {([["provider", "I built it"], ["deployer", "I use it"]] as const).map(([value, text]) => (
            <button key={value} role="radio" aria-checked={role === value} onClick={() => setRole(role === value ? null : value)}
              className="pill min-h-10 px-4 py-1.5 text-[14.5px] font-semibold">{text}</button>
          ))}
        </motion.div>
        {!noDemos && <motion.div {...rise(4)} className="mt-8 flex max-w-[720px] flex-wrap items-center justify-center gap-2 sm:mt-10">
          <span className="text-[14px] text-ink-3">Try:</span>
          {chips.length === 0
            ? Array.from({ length: 4 }).map((_, i) => <span key={i} aria-hidden className="h-10 w-36 animate-pulse rounded-full bg-white/[0.06]" />)
            : chips.map((demo) => (
              <button key={demo.id} onClick={() => open(demo)} className="pill min-h-10 px-3.5 py-1.5 text-[14px] font-medium">{demo.title}</button>
            ))}
        </motion.div>}
      </section>

      {judge && (
        <section className="glass mt-12 grid grid-cols-1 gap-x-12 gap-y-6 rounded-[24px] p-6 sm:p-8 lg:grid-cols-12" aria-labelledby="checked-title">
          <div className="lg:col-span-5">
            <p className="label">Benchmark</p>
            <h2 id="checked-title" className="display mt-3 text-[24px] leading-tight text-ink sm:text-[30px]">How it is <span className="text-gold">checked</span></h2>
          </div>
          <div className="max-w-[62ch] text-[16px] leading-relaxed text-ink-2 lg:col-span-7">
            {ev && bench ? (
              <p>
                <strong className="font-semibold text-ink">{ev.verdict_correctness.count} of {ev.verdict_correctness.total}</strong> verdicts correct on the evaluation set,{" "}
                <strong className="font-semibold text-ink">{ev.graph_backed_claims.count} of {ev.graph_backed_claims.total}</strong> claims traced to a path in the graph,{" "}
                <strong className="font-semibold text-ink">{bench.commission_examples.count} of {bench.commission_examples.total}</strong> Commission examples reproduced,{" "}
                {ev.traps_fallen.count} of {ev.traps_fallen.total} legal traps fallen into, and {ev.independent_engine_parity.count} of {ev.independent_engine_parity.total} cases where an independent engine agrees.
                Live from <code className="cite text-[13px] text-ink">/api/benchmark</code>, parsed from the generated reports in the repository.
              </p>
            ) : <Skeleton className="h-16" />}
          </div>
        </section>
      )}

      {judge && <JudgeIntro onDemo={onDemo} onExplore={onExplore} />}

      {judge && (
        <section className="glass mt-12 grid grid-cols-1 gap-x-12 gap-y-6 rounded-[24px] p-6 sm:p-8 lg:grid-cols-12" aria-labelledby="how-title">
          <div className="lg:col-span-5">
            <p className="label">Three steps</p>
            <h2 id="how-title" className="display mt-3 text-[24px] leading-tight text-ink sm:text-[30px]">How an answer is <span className="text-gold">made</span></h2>
          </div>
          <ol className="grid gap-3 lg:col-span-7">
            {[
              ["Describe it", "Plain words in. A local search suggests which use listed in the Act matches, and asks only the facts that change the answer."],
              ["Walk the graph", "Cypher rules walk a hand-checked graph of the Act: your use, its risk class, every duty for your role and the date each one starts."],
              ["Check the path", "Every verdict and duty carries the path that proves it. One click re-runs it and shows the exact paragraph of the official text."],
            ].map(([title, body], i) => (
              <li key={title} className="grid grid-cols-[40px_1fr] items-start gap-x-3 rounded-[20px] border border-line bg-white/[0.03] px-5 py-4">
                <span aria-hidden className="tnum grid size-9 place-items-center rounded-full border border-gold/50 font-mono text-[14px] font-medium text-gold">{i + 1}</span>
                <span>
                  <span className="block text-[17px] font-semibold text-ink">{title}</span>
                  <span className="mt-1 block max-w-[60ch] text-[15px] leading-relaxed text-ink-2">{body}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {judge && (
        <section className="mt-12 grid grid-cols-1 gap-x-12 border-t border-line pt-6 lg:grid-cols-12" aria-labelledby="all-title">
          <div className="lg:col-span-5">
            <h2 id="all-title" className="display text-[22px] font-semibold">All examples</h2>
            <button onClick={onExplore} className="mt-2 rounded-tag text-[15px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">Search the whole Act</button>
          </div>
          <ul className="mt-4 lg:col-span-7 lg:mt-0">
            {demos.length === 0
              ? Array.from({ length: 6 }).map((_, i) => <li key={i} className="border-b border-line py-3"><Skeleton className="h-5 w-2/3" /></li>)
              : demos.filter((d) => d.id !== "ambiguous-hiring-role").map((demo) => (
                <li key={demo.id} className="border-b border-line first:pt-0">
                  <button onClick={() => open(demo)} className="group block w-full py-3 text-left">
                    <span className="block text-[15.5px] font-medium group-hover:underline group-hover:decoration-ink-3 group-hover:underline-offset-4">{demo.title}</span>
                    <span className="mt-0.5 block truncate text-[13.5px] text-ink-3">{demo.description}</span>
                  </button>
                </li>
              ))}
          </ul>
        </section>
      )}
    </div>
  );
}
