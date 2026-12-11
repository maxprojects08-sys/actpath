"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { BenchmarkResponse, DemoItem, EvidenceNode, ScreenResponse } from "@/lib/types";
import type { Subject } from "./App";
import AskBox from "./AskBox";
import JudgeIntro from "./JudgeIntro";
import { Skeleton, cx, verdictStyle } from "./ui";

const ORDER = ["AnnexIIIPoint", "RiskCategory", "Obligation", "ApplicationDate"];

/**
 * A reference from the graph, cut to fit under a node: up to the first semicolon, and for a long
 * amended provision its first clause plus the amending act ("Article 113", "as amended by ...").
 */
function shortRef(ref: string | null | undefined): { main: string; amended?: string } {
  const text = (ref ?? "").split(";")[0].trim();
  const amended = text.match(/as amended by (.+)$/)?.[1];
  if (amended) return { main: text.split(",")[0].trim(), amended };
  return { main: text };
}

/**
 * A real path from the graph, the same one the result page draws: the listed use, its area, the
 * risk class, one duty, and the date it applies. Horizontal on wide screens, vertical on phones.
 */
function ExamplePath({ screen }: { screen: ScreenResponse | null }) {
  if (!screen) return <Skeleton className="h-[92px] w-full" />;
  const nodes = screen.evidence_graph.main_chain.nodes;
  const pick = (type: string, prefer?: (n: EvidenceNode) => boolean) =>
    nodes.find((n) => n.type === type && (!prefer || prefer(n))) ?? nodes.find((n) => n.type === type);
  const chain = ORDER.map((type) =>
    pick(type, type === "Obligation" ? (n) => n.id.includes("human_oversight") : type === "ApplicationDate" ? (n) => !n.id.endsWith("_original") : type === "RiskCategory" ? (n) => n.id.startsWith("high_risk") : undefined),
  ).filter(Boolean) as EvidenceNode[];
  const style = verdictStyle(screen.verdict?.label);
  const area = pick("AnnexIIIArea");
  const label = (n: EvidenceNode) =>
    n.type === "RiskCategory" ? style.word
      : n.type === "ApplicationDate" ? `Applies from ${formatDate(n.effective_date, true)}`
        : n.type === "AnnexIIIPoint" && area ? area.plain_title || area.title
          : n.plain_title || n.title;

  return (
    <ol className="relative grid grid-cols-1 gap-0 sm:grid-cols-4 sm:gap-5" aria-label="Example path for a hiring screener">
      {chain.map((node, i) => {
        const last = i === chain.length - 1;
        return (
          <li key={node.id} className="relative flex gap-3.5 pb-4 last:pb-0 sm:block sm:pb-0">
            {/* thread to the next node: down on phones, right on wide screens */}
            {!last && <span aria-hidden className="absolute left-[5px] top-[14px] h-full w-[2px] bg-gold sm:left-[6px] sm:right-[-20px] sm:top-[5px] sm:h-[2px] sm:w-auto" />}
            <span aria-hidden className={cx("relative z-10 mt-[3px] block size-3 shrink-0 rounded-full sm:mt-0",
              last ? "bg-gold" : i === 0 ? "border-2 border-ink bg-paper" : "bg-ink")} />
            <span className="block min-w-0 sm:mt-3">
              <span className="cite block text-[14px] text-ink-2">{shortRef(node.article).main}</span>
              <span className={cx("mt-0.5 block text-[14.5px] font-medium leading-snug sm:line-clamp-3", node.type === "RiskCategory" ? style.fg : "text-ink")}>
                {label(node)}
              </span>
              {shortRef(node.article).amended && <span className="cite mt-0.5 block text-[13px] text-ink-3">as amended by {shortRef(node.article).amended}</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

const QUICK = ["recruitment-screening", "credit-scoring", "customer-support-chatbot", "cv-formatting-tool"];

export default function Landing({ judge, onAsk, onDemo, onExplore }: {
  judge: boolean; onAsk: (text: string) => void; onDemo: (s: Subject) => void; onExplore: () => void;
}) {
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [example, setExample] = useState<ScreenResponse | null>(null);
  const [demos, setDemos] = useState<DemoItem[]>([]);

  useEffect(() => {
    api.benchmark().then(setBench).catch(() => setBench(null));
    api.screen({ demo_id: "recruitment-screening" }).then(setExample).catch(() => setExample(null));
    api.demos().then((d) => setDemos(d.demos)).catch(() => setDemos([]));
  }, []);

  const open = (demo: DemoItem) => onDemo({ input: { demo_id: demo.id }, name: demo.title, description: demo.description, demoId: demo.id });
  const quick = QUICK.map((id) => demos.find((d) => d.id === id)).filter(Boolean) as DemoItem[];
  const ev = bench?.evaluation;

  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <section className="mx-auto max-w-[760px] pt-12 sm:pt-20" aria-labelledby="ask-title">
        <h1 id="ask-title" className="display text-[42px] font-semibold leading-[1.04] sm:text-[62px]">
          Is your AI legal in the&nbsp;EU?
        </h1>
        <p className="mt-4 max-w-[58ch] text-[17px] leading-relaxed text-ink-2 sm:text-[18.5px]">
          Describe what it does and answer up to three questions. You get the verdict, your duties and their dates, each traced to the Act.
        </p>

        <div className="mt-8 sm:mt-10"><AskBox onAsk={onAsk} /></div>

        <p className="mt-5 pl-[28px] text-[14.5px] leading-relaxed text-ink-2 sm:pl-[44px]">
          <span className="text-ink-3">Or open an example: </span>
          {quick.length === 0 ? <span className="text-ink-3">loading</span> : quick.map((demo, i) => (
            <span key={demo.id}>
              <button onClick={() => open(demo)} className="rounded-tag text-ink underline decoration-line decoration-1 underline-offset-[5px] hover:decoration-ink">
                {demo.title}
              </button>
              {i < quick.length - 1 ? ", " : ""}
            </span>
          ))}
        </p>
      </section>

      <section className="mx-auto mt-16 max-w-[760px] border-t border-line pt-6 sm:mt-24" aria-labelledby="example-title">
        <h2 id="example-title" className="text-[15px] font-semibold">What an answer looks like</h2>
        <p className="mt-1 max-w-[60ch] text-[14.5px] text-ink-3">A hiring screener: why it is high-risk, one of its duties, and when that duty applies. Each step is a node in the graph.</p>
        <div className="mt-6"><ExamplePath screen={example} /></div>
        <button onClick={() => quick[0] && open(quick[0])} disabled={!quick.length}
          className="mt-5 rounded-tag text-[14.5px] font-medium text-ink underline decoration-line underline-offset-4 hover:decoration-ink">
          Open the full answer for the hiring screener
        </button>
      </section>

      <section className="mx-auto mt-14 max-w-[760px]" aria-label="How it is checked">
        <dl className="grid grid-cols-1 gap-x-6 gap-y-3 border-t border-line pt-5 text-[14px] text-ink-2 sm:grid-cols-3">
          {ev && bench ? (
            [
              [`${ev.verdict_correctness.count} of ${ev.verdict_correctness.total}`, "verdicts correct on the evaluation set"],
              [`${ev.graph_backed_claims.count} of ${ev.graph_backed_claims.total}`, "claims trace to a path in the graph"],
              [`${bench.commission_examples.count} of ${bench.commission_examples.total}`, "Commission examples reproduced"],
            ].map(([value, text]) => (
              <div key={text} className="flex items-baseline gap-2 sm:block">
                <dt className="display tnum shrink-0 text-[20px] font-semibold text-ink">{value}</dt>
                <dd className="sm:mt-0.5">{text}</dd>
              </div>
            ))
          ) : [0, 1, 2].map((i) => <Skeleton key={i} className="h-11" />)}
        </dl>
        {judge && ev && (
          <p className="mt-4 max-w-[68ch] text-[13.5px] text-ink-3">
            Also {ev.traps_fallen.count} of {ev.traps_fallen.total} legal traps fallen into, and {ev.independent_engine_parity.count} of {ev.independent_engine_parity.total} cases where an independent engine agrees. Live from <code className="font-mono text-[12.5px]">/api/benchmark</code>, parsed from the generated reports in the repository.
          </p>
        )}
      </section>

      {judge && <JudgeIntro onDemo={onDemo} onExplore={onExplore} />}

      {judge && (
        <section className="mx-auto mt-20 max-w-[760px]" aria-labelledby="how-title">
          <h2 id="how-title" className="display text-[27px] font-semibold">How an answer is made</h2>
          <ol className="mt-5 border-t border-line">
            {[
              ["Describe it", "Plain words in. A local search suggests which use listed in the Act matches, and asks only the facts that change the answer."],
              ["Walk the graph", "Cypher rules walk a hand-checked graph of the Act: your use, its risk class, every duty for your role and the date each one starts."],
              ["Check the path", "Every verdict and duty carries the path that proves it. One click re-runs it and shows the exact paragraph of the official text."],
            ].map(([title, body], i) => (
              <li key={title} className="grid grid-cols-[28px_1fr] gap-x-3 border-b border-line py-4 sm:grid-cols-[44px_180px_1fr]">
                <span className="display tnum text-[18px] text-ink-3">{i + 1}</span>
                <span className="text-[16px] font-semibold">{title}</span>
                <span className="col-start-2 mt-1 max-w-[60ch] text-[15px] leading-relaxed text-ink-2 sm:col-start-3 sm:mt-0">{body}</span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {judge && (
        <section className="mx-auto mt-16 max-w-[760px]" aria-labelledby="all-title">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 id="all-title" className="display text-[27px] font-semibold">All examples</h2>
            <button onClick={onExplore} className="rounded-tag text-[14.5px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">Search the whole Act</button>
          </div>
          <ul className="mt-4 grid grid-cols-1 border-t border-line sm:grid-cols-2 sm:gap-x-8">
            {demos.length === 0
              ? Array.from({ length: 6 }).map((_, i) => <li key={i} className="border-b border-line py-3"><Skeleton className="h-5 w-2/3" /></li>)
              : demos.filter((d) => d.id !== "ambiguous-hiring-role").map((demo) => (
                <li key={demo.id} className="border-b border-line">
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
