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
    <div className="border-l-2 border-gold pl-4">
      <div className="display text-[40px] font-semibold leading-none tabular-nums">
        <span ref={ref}>0</span><span className="text-ink-3">{suffix}</span>
      </div>
      <div className="mt-2 text-[14.5px] font-medium">{label}</div>
      <div className="mt-0.5 text-[13px] text-ink-3">{detail}</div>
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

export default function Landing({ judge, onStart, onDemo, onExplore }: {
  judge: boolean; onStart: () => void; onDemo: (s: Subject) => void; onExplore: () => void;
}) {
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [hero, setHero] = useState<ScreenResponse | null>(null);
  const [demos, setDemos] = useState<DemoItem[]>([]);

  useEffect(() => {
    api.benchmark().then(setBench).catch(() => setBench(null));
    api.screen({ demo_id: "recruitment-screening" }).then(setHero).catch(() => setHero(null));
    api.demos().then((d) => setDemos(d.demos)).catch(() => setDemos([]));
  }, []);

  const hiring = demos.find((d) => d.id === "recruitment-screening");
  const startHiring = () => onDemo({ input: { demo_id: "recruitment-screening" }, name: hiring?.title ?? "Recruitment screening", description: hiring?.description ?? "", demoId: "recruitment-screening" });
  const ev = bench?.evaluation;

  return (
    <div>
      <section className="relative overflow-hidden">
        <Backdrop />
        <div className="relative mx-auto grid max-w-6xl grid-cols-[minmax(0,1fr)] gap-12 px-5 pb-16 pt-14 sm:px-8 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] lg:items-center lg:pt-20">
          <div>
            <h1 className="display text-[44px] font-semibold leading-[1.02] sm:text-[64px] lg:text-[72px]">
              Is your AI legal in the&nbsp;EU?
            </h1>
            <p className="mt-6 max-w-xl text-[18px] leading-relaxed text-ink-2">
              Describe your AI system in plain words. ActPath tells you its risk class under the EU AI Act, which duties apply to you and from which date, and shows the exact path through the law behind every answer.
            </p>
            <p className="mt-4 flex max-w-xl items-start gap-2 text-[15px] text-ink-2">
              <Globe2 className="mt-0.5 size-4 shrink-0 text-gold" aria-hidden />
              <span>US companies are covered too: under Article 2(1)(c) the AI Act reaches providers and deployers outside the EU when the output of their AI system is used in the EU.</span>
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button onClick={startHiring}>Try the hiring demo <ArrowRight className="size-4" aria-hidden /></Button>
              <Button variant="secondary" onClick={onStart}>Screen my AI system</Button>
            </div>
            <p className="mt-6 text-[13.5px] text-ink-3">One embedded Relate file. No API key. Every answer is a graph path.</p>
          </div>
          <HeroPath screen={hero} />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 sm:px-8" aria-label="Measured results">
        <div className="grid gap-8 rounded-3xl bg-card px-6 py-8 ring-1 ring-line sm:grid-cols-3 sm:px-10">
          {ev ? (
            <>
              <Counter value={ev.verdict_correctness.count} suffix={`/${ev.verdict_correctness.total}`} label="Correct verdicts" detail="on the authored evaluation set" />
              <Counter value={ev.graph_backed_claims.count} suffix={`/${ev.graph_backed_claims.total}`} label="Claims backed by a graph path" detail="every claim re-checked by Cypher" />
              <Counter value={bench.commission_examples.count} suffix={`/${bench.commission_examples.total}`} label="Commission guidance examples" detail="official examples reproduced" />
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

      <section className="mx-auto max-w-6xl px-5 pt-20 sm:px-8" aria-labelledby="how-title">
        <h2 id="how-title" className="display text-[30px] font-semibold">How an answer is made</h2>
        <ol className="mt-6 grid gap-6 md:grid-cols-3">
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
      </section>

      <section className="mx-auto max-w-6xl px-5 pt-20 sm:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="display text-[30px] font-semibold">Start from a real case</h2>
            <p className="mt-1 text-[15px] text-ink-2">Each example is screened live against the graph.</p>
          </div>
          <Button variant="ghost" onClick={onExplore}><Search className="size-4" aria-hidden /> Search the whole Act</Button>
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {demos.length === 0
            ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-28" />)
            : demos.filter((d) => d.id !== "ambiguous-hiring-role").slice(0, 9).map((demo) => (
              <button
                key={demo.id}
                onClick={() => onDemo({ input: { demo_id: demo.id }, name: demo.title, description: demo.description, demoId: demo.id })}
                className="group flex items-start gap-4 rounded-2xl bg-card p-4 text-left ring-1 ring-line transition-shadow hover:shadow-[0_12px_30px_-18px_rgba(22,33,59,0.45)] hover:ring-ink-3"
              >
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-line-2 text-ink group-hover:bg-gold-soft group-hover:text-gold-ink">
                  <DemoIcon id={demo.id} />
                </span>
                <span className="min-w-0">
                  <span className="block text-[15px] font-medium">{demo.title}</span>
                  <span className="mt-1 line-clamp-2 block text-[13.5px] leading-snug text-ink-3">{demo.description}</span>
                </span>
              </button>
            ))}
        </div>
      </section>
    </div>
  );
}
