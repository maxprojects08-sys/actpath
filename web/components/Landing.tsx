"use client";

import { animate, motion, useInView, useReducedMotion } from "framer-motion";
import { ArrowRight, Globe2, Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { BenchmarkResponse, DemoItem, EvidenceNode, ScreenResponse } from "@/lib/types";
import type { Subject } from "./App";
import Backdrop from "./Backdrop";
import JudgeIntro from "./JudgeIntro";
import { DemoIcon } from "./icons";
import { Button, Skeleton, cx, verdictStyle } from "./ui";

function Counter({ value, suffix, label, detail }: { value: number; suffix: string; label: string; detail: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  const reduce = useReducedMotion();
  useEffect(() => {
    if (!inView || !ref.current) return;
    if (reduce) { ref.current.textContent = String(value); return; }
    const controls = animate(0, value, {
      duration: 1.1, ease: [0.2, 0.7, 0.2, 1],
      onUpdate: (v) => { if (ref.current) ref.current.textContent = String(Math.round(v)); },
    });
    return () => controls.stop();
  }, [inView, value, reduce]);
  return (
    <div className="border-l-2 border-gold pl-3 sm:pl-4">
      <div className="display text-[21px] font-semibold leading-none tabular-nums sm:text-[40px]">
        <span ref={ref}>0</span><span className="text-ink-3">{suffix}</span>
      </div>
      <div className="mt-2 text-[13px] font-medium leading-snug sm:text-[14.5px]">{label}</div>
      <div className="mt-0.5 hidden text-[13px] text-ink-3 sm:block">{detail}</div>
    </div>
  );
}

const ORDER = ["AnnexIIIPoint", "AnnexIIIArea", "RiskCategory", "Obligation", "Article", "ApplicationDate"];

/** The hero: a real evidence path from the graph, drawn node by node. */
function HeroPath({ screen }: { screen: ScreenResponse | null }) {
  const reduce = useReducedMotion();
  if (!screen) return <Skeleton className="h-[380px] w-full rounded-3xl" />;
  const nodes = screen.evidence_graph.main_chain.nodes;
  const pick = (type: string, prefer?: (n: EvidenceNode) => boolean) =>
    nodes.find((n) => n.type === type && (!prefer || prefer(n))) ?? nodes.find((n) => n.type === type);
  const chain = ORDER.map((type) =>
    pick(type, type === "Obligation" ? (n) => n.id.includes("human_oversight") : type === "ApplicationDate" ? (n) => !n.id.endsWith("_original") : undefined),
  ).filter(Boolean) as EvidenceNode[];
  const verdict = screen.verdict;
  const style = verdictStyle(verdict?.label);
  const kind: Record<string, string> = {
    AnnexIIIPoint: "Use listed in", AnnexIIIArea: "Area", RiskCategory: "Risk class", Obligation: "Duty",
    Article: "Created by", ApplicationDate: "Applies from",
  };
  return (
    <div className="relative rounded-3xl bg-card p-5 shadow-[0_30px_80px_-40px_rgba(22,33,59,0.45)] ring-1 ring-line sm:p-7">
      <div className="flex items-center justify-between gap-3">
        <div className="text-[13px] text-ink-3">Live from the graph</div>
        {verdict && <span className={cx("rounded-full px-2.5 py-0.5 text-[12.5px] font-semibold", style.soft, style.fg)}>{style.word}</span>}
      </div>
      <p className="mt-1 text-[15px] font-medium">Why a hiring screener has duties</p>
      <ol className="relative mt-5">
        {chain.map((node, i) => (
          <motion.li
            key={node.id}
            initial={reduce ? false : { opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.25 + i * 0.22, duration: 0.35 }}
            className="relative flex gap-4 pb-4 last:pb-0"
          >
            <div className="relative flex w-4 flex-col items-center">
              <span className={cx("z-10 mt-1.5 size-3 rounded-full ring-4 ring-card", node.type === "Obligation" ? "bg-gold" : "bg-ink")} />
              {i < chain.length - 1 && (
                <motion.span
                  initial={reduce ? false : { scaleY: 0 }}
                  animate={{ scaleY: 1 }}
                  transition={{ delay: 0.4 + i * 0.22, duration: 0.3 }}
                  style={{ originY: 0 }}
                  className="absolute top-3 h-[calc(100%+4px)] w-[2px] bg-gold"
                />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-[12px] text-ink-3">{kind[node.type] ?? node.type}</div>
              <div className="truncate text-[14.5px] font-medium">{node.type === "ApplicationDate" ? formatDate(node.effective_date, true) : node.plain_title || node.title}</div>
              {node.article && node.type !== "ApplicationDate" && <div className="truncate font-mono text-[12px] text-ink-3">{node.article}</div>}
            </div>
          </motion.li>
        ))}
      </ol>
      <div className="mt-5 flex items-center justify-between border-t border-line-2 pt-3 text-[12.5px] text-ink-3">
        <span>{screen.provenance.query_count} Cypher queries</span>
        <span>{screen.meta.nodes.toLocaleString("en")} nodes · {screen.meta.relationships.toLocaleString("en")} relationships</span>
      </div>
    </div>
  );
}

const QUICK = ["recruitment-screening", "credit-scoring", "customer-support-chatbot", "cv-formatting-tool"];

export default function Landing({ judge, onAsk, onDemo, onExplore }: {
  judge: boolean; onAsk: (text: string) => void; onDemo: (s: Subject) => void; onExplore: () => void;
}) {
  const [text, setText] = useState("");
  const ready = text.trim().length >= 12;
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [hero, setHero] = useState<ScreenResponse | null>(null);
  const [demos, setDemos] = useState<DemoItem[]>([]);

  useEffect(() => {
    api.benchmark().then(setBench).catch(() => setBench(null));
    api.screen({ demo_id: "recruitment-screening" }).then(setHero).catch(() => setHero(null));
    api.demos().then((d) => setDemos(d.demos)).catch(() => setDemos([]));
  }, []);

  const ev = bench?.evaluation;

  return (
    <div>
      <section className="relative overflow-hidden">
        <Backdrop />
        <div className="relative mx-auto max-w-3xl px-5 pb-16 pt-16 text-center sm:px-8 sm:pt-24">
          <h1 className="display text-[40px] font-semibold leading-[1.04] sm:text-[60px]">
            Is your AI legal in the&nbsp;EU?
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-[17px] text-ink-2">Tell us what it does. Get the answer, with the law behind it.</p>
          <form onSubmit={(e) => { e.preventDefault(); if (ready) onAsk(text.trim()); }}
            className="mt-9 rounded-[28px] bg-card p-2 text-left shadow-[0_30px_80px_-40px_rgba(22,33,59,0.45)] ring-1 ring-line focus-within:ring-2 focus-within:ring-gold">
            <label htmlFor="ask" className="sr-only">What does your AI do?</label>
            <textarea id="ask" value={text} onChange={(e) => setText(e.target.value)} rows={3} autoFocus
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && ready) { e.preventDefault(); onAsk(text.trim()); } }}
              placeholder="What does your AI do? e.g. It ranks job applicants for interview."
              className="block w-full resize-none bg-transparent px-4 pt-3 focus-visible:outline-none text-[18px] leading-relaxed placeholder:text-ink-3 focus:outline-none sm:text-[20px]" />
            <div className="flex justify-end p-1">
              <Button type="submit" disabled={!ready} className="px-6 py-3 text-[16px]">Check <ArrowRight className="size-4" aria-hidden /></Button>
            </div>
          </form>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            {demos.filter((d) => QUICK.includes(d.id)).map((demo) => (
              <button key={demo.id} onClick={() => onDemo({ input: { demo_id: demo.id }, name: demo.title, description: demo.description, demoId: demo.id })}
                className="inline-flex items-center gap-2 rounded-full bg-card/80 py-1.5 pl-2.5 pr-3.5 text-[13.5px] text-ink-2 ring-1 ring-line hover:text-ink hover:ring-ink-3">
                <DemoIcon id={demo.id} className="size-3.5 text-ink-3" />{demo.title}
              </button>
            ))}
          </div>
          <p className="mt-6 inline-flex items-center gap-2 text-[13.5px] text-ink-3">
            <Globe2 className="size-3.5 shrink-0 text-gold" aria-hidden /> US companies too, if the output is used in the EU (Art. 2(1)(c)).
          </p>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 sm:px-8" aria-label="Measured results">
        <div className="grid grid-cols-3 gap-3 rounded-3xl bg-card px-4 py-6 ring-1 ring-line sm:gap-8 sm:px-10 sm:py-8">
          {ev ? (
            <>
              <Counter value={ev.verdict_correctness.count} suffix={`/${ev.verdict_correctness.total}`} label="Correct verdicts" detail="on the authored evaluation set" />
              <Counter value={ev.graph_backed_claims.count} suffix={`/${ev.graph_backed_claims.total}`} label="Claims with a graph path" detail="every claim re-checked by Cypher" />
              <Counter value={bench.commission_examples.count} suffix={`/${bench.commission_examples.total}`} label="Commission examples" detail="official examples reproduced" />
            </>
          ) : (
            [0, 1, 2].map((i) => <Skeleton key={i} className="h-20" />)
          )}
        </div>
        {judge && ev && (
          <p className="mt-3 px-2 text-[13px] text-ink-3">
            Also: {ev.traps_fallen.count}/{ev.traps_fallen.total} legal traps fallen into, {ev.independent_engine_parity.count}/{ev.independent_engine_parity.total} parity with an independent engine. Numbers come live from <code className="font-mono">/api/benchmark</code>, parsed from the generated reports in the repository.
          </p>
        )}
      </section>

      {judge && <JudgeIntro onDemo={onDemo} onExplore={onExplore} />}

      {judge && <section className="mx-auto max-w-6xl px-5 pt-20 sm:px-8" aria-labelledby="how-title">
        <h2 id="how-title" className="display text-[30px] font-semibold">How an answer is made</h2>
        <ol className="mt-6 grid grid-cols-1 gap-6 md:grid-cols-3">
          {[
            ["Describe it", "Plain words in. A local search suggests which use listed in the Act matches, and asks only the facts that change the answer."],
            ["Walk the graph", "Cypher rules walk a hand-checked graph of the Act: your use, its risk class, every duty for your role and the date each one starts."],
            ["Check the path", "Every verdict and duty carries the path that proves it. One click re-runs it and shows the exact paragraph of the official text."],
          ].map(([title, body], i) => (
            <li key={title} className="flex gap-4">
              <span className="display grid size-9 shrink-0 place-items-center rounded-full bg-ink text-[15px] font-semibold text-white">{i + 1}</span>
              <span><span className="block text-[16px] font-medium">{title}</span><span className="mt-1 block text-[14.5px] leading-relaxed text-ink-2">{body}</span></span>
            </li>
          ))}
        </ol>
      </section>}

      {judge && <section className="mx-auto max-w-6xl px-5 pt-14 sm:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h2 className="display text-[26px] font-semibold">All examples</h2>
          <Button variant="ghost" onClick={onExplore}><Search className="size-4" aria-hidden /> Search the whole Act</Button>
        </div>
        <div className="mt-5 grid grid-cols-2 gap-2.5 lg:grid-cols-3">
          {demos.length === 0
            ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-16" />)
            : demos.filter((d) => d.id !== "ambiguous-hiring-role").slice(0, 9).map((demo) => (
              <button
                key={demo.id}
                onClick={() => onDemo({ input: { demo_id: demo.id }, name: demo.title, description: demo.description, demoId: demo.id })}
                className="group flex items-center gap-3 rounded-2xl bg-card p-3 text-left ring-1 ring-line transition-shadow hover:shadow-[0_12px_30px_-18px_rgba(22,33,59,0.45)] hover:ring-ink-3"
              >
                <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-line-2 text-ink group-hover:bg-gold-soft group-hover:text-gold-ink">
                  <DemoIcon id={demo.id} />
                </span>
                <span className="min-w-0 truncate text-[14px] font-medium sm:text-[15px]" title={demo.description}>{demo.title}</span>
              </button>
            ))}
        </div>
      </section>}

      {judge && <section className="mx-auto max-w-xl px-5 pt-14 sm:px-8"><HeroPath screen={hero} /></section>}
    </div>
  );
}
