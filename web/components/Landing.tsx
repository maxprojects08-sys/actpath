"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/format";
import type { BenchmarkResponse, DemoItem, ScreenResponse } from "@/lib/types";
import type { Subject } from "./App";
import AskBox from "./AskBox";
import JudgeIntro from "./JudgeIntro";
import { Skeleton, cx, verdictStyle } from "./ui";

/**
 * One worked example per kind of answer, in order of severity. The verdict word shown next to each
 * comes from screening that example live, not from this list.
 */
const SCALE = ["school-exam-emotion-monitoring", "recruitment-screening", "customer-support-chatbot", "general-purpose-ai-model-provider", "spam-filter"];

interface Row { demo: DemoItem; screen: ScreenResponse }

/** Kept for the whole visit, so coming back to the home page does not screen the examples again. */
let cachedRows: Row[] | null = null;

/** The home page is a form with one field. Left: the question, set large. Right: the place to answer it. */
export default function Landing({ judge, onAsk, onDemo, onExplore }: {
  judge: boolean; onAsk: (text: string) => void; onDemo: (s: Subject) => void; onExplore: () => void;
}) {
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [demos, setDemos] = useState<DemoItem[]>([]);
  const [rows, setRows] = useState<Row[] | null>(cachedRows);
  const [today, setToday] = useState<string | null>(null);

  useEffect(() => {
    setToday(todayIso());
    api.benchmark().then(setBench).catch(() => setBench(null));
    let cancelled = false;
    api.demos().then((d) => {
      if (cancelled) return;
      setDemos(d.demos);
      if (cachedRows) return;
      // The verdicts below the ask box come second: screen the examples once the browser is idle.
      const picked = SCALE.map((id) => d.demos.find((x) => x.id === id)).filter(Boolean) as DemoItem[];
      const run = () => Promise.all(picked.map((demo) => api.screen({ demo_id: demo.id }).then((screen) => ({ demo, screen })).catch(() => null)))
        .then((screens) => { cachedRows = screens.filter(Boolean) as Row[]; if (!cancelled) setRows(cachedRows); });
      const idle = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
      if (idle) idle(() => void run(), { timeout: 800 }); else setTimeout(() => void run(), 200);
    }).catch(() => { setDemos([]); setRows([]); });
    return () => { cancelled = true; };
  }, []);

  const open = (demo: DemoItem) => onDemo({ input: { demo_id: demo.id }, name: demo.title, description: demo.description, demoId: demo.id });
  const ev = bench?.evaluation;

  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <section className="grid grid-cols-1 gap-x-12 pt-10 sm:pt-16 lg:grid-cols-12 lg:pt-20" aria-labelledby="ask-title">
        <div className="lg:col-span-5">
          <h1 id="ask-title" className="display text-[46px] font-semibold leading-[0.98] tracking-[-0.02em] sm:text-[72px] lg:text-[84px]">
            Is your AI legal in the&nbsp;EU?
          </h1>
          <p className="mt-6 max-w-[34ch] text-[17px] leading-relaxed text-ink-2 sm:text-[18px]">
            Describe it, answer at most three questions, and get the verdict, your duties and their dates, each traced to the Act.
          </p>
        </div>
        <div className="mt-9 lg:col-span-7 lg:mt-3">
          <AskBox onAsk={onAsk} rows={4} note={today ? <>The AI Act as it applies on {formatDate(today, true)}</> : null} />
        </div>
      </section>

      <section className="mt-20 grid grid-cols-1 gap-x-12 border-t border-ink pt-6 sm:mt-28 lg:grid-cols-12" aria-labelledby="scale-title">
        <div className="lg:col-span-5">
          <h2 id="scale-title" className="display text-[26px] font-semibold leading-tight sm:text-[28px]">What the answer can be</h2>
          <p className="mt-2 max-w-[34ch] text-[15px] leading-relaxed text-ink-2">From banned outright to no duties beyond the basics. Open an example to see a full answer.</p>
        </div>
        {rows && rows.length === 0 ? (
          <p className="mt-6 border-y border-line py-5 text-[15.5px] text-ink-2 lg:col-span-7 lg:mt-0">
            The examples could not be loaded just now.{" "}
            <button onClick={() => window.location.reload()} className="rounded-tag font-medium text-ink underline decoration-ink-3 underline-offset-4">Reload the page</button>
          </p>
        ) : (
        <ol className="mt-6 lg:col-span-7 lg:mt-0">
          {SCALE.map((id) => {
            const row = rows?.find((r) => r.demo.id === id);
            const demo = row?.demo ?? demos.find((d) => d.id === id);
            if (rows && !row) return null;
            const style = row ? verdictStyle(row.screen.verdict?.label) : null;
            const duties = row && row.screen.verdict?.label !== "PROHIBITED" ? (row.screen.duties.length === 1 ? "1 duty" : `${row.screen.duties.length} duties`) : "";
            return (
              <li key={id} className="border-b border-line first:border-t first:lg:border-t-0">
                <button onClick={() => demo && open(demo)} disabled={!demo} aria-busy={!row}
                  className="group grid min-h-[64px] w-full grid-cols-1 items-baseline gap-x-6 gap-y-0.5 py-4 text-left sm:grid-cols-[240px_1fr_auto]">
                  {style
                    ? <span className={cx("display text-[24px] font-semibold leading-tight", style.fg)}>{style.word}</span>
                    : <span className="flex h-[30px] items-center"><span aria-hidden className="block h-5 w-32 animate-pulse rounded-control bg-line-2" /><span className="sr-only">Screening this example</span></span>}
                  <span className="text-[16px] text-ink underline decoration-transparent underline-offset-4 group-hover:decoration-ink-3">
                    {demo?.title ?? <span aria-hidden className="inline-block h-4 w-48 animate-pulse rounded-control bg-line-2 align-middle" />}
                  </span>
                  <span className="tnum min-w-[4.5rem] text-[14px] text-ink-3 sm:text-right">{duties}</span>
                </button>
              </li>
            );
          })}
        </ol>
        )}
      </section>

      {judge && (
        <section className="mt-16 grid grid-cols-1 gap-x-12 border-t border-line pt-6 lg:grid-cols-12" aria-labelledby="checked-title">
          <h2 id="checked-title" className="display text-[22px] font-semibold lg:col-span-5">How it is checked</h2>
          <div className="mt-3 max-w-[62ch] text-[15.5px] leading-relaxed text-ink-2 lg:col-span-7 lg:mt-0">
            {ev && bench ? (
              <p>
                <strong className="font-semibold text-ink">{ev.verdict_correctness.count} of {ev.verdict_correctness.total}</strong> verdicts correct on the evaluation set,{" "}
                <strong className="font-semibold text-ink">{ev.graph_backed_claims.count} of {ev.graph_backed_claims.total}</strong> claims traced to a path in the graph,{" "}
                <strong className="font-semibold text-ink">{bench.commission_examples.count} of {bench.commission_examples.total}</strong> Commission examples reproduced,{" "}
                {ev.traps_fallen.count} of {ev.traps_fallen.total} legal traps fallen into, and {ev.independent_engine_parity.count} of {ev.independent_engine_parity.total} cases where an independent engine agrees.
                Live from <code className="font-mono text-[13px]">/api/benchmark</code>, parsed from the generated reports in the repository.
              </p>
            ) : <Skeleton className="h-16" />}
          </div>
        </section>
      )}

      {judge && <JudgeIntro onDemo={onDemo} onExplore={onExplore} />}

      {judge && (
        <section className="mt-16 grid grid-cols-1 gap-x-12 border-t border-line pt-6 lg:grid-cols-12" aria-labelledby="how-title">
          <h2 id="how-title" className="display text-[22px] font-semibold lg:col-span-5">How an answer is made</h2>
          <ol className="mt-3 lg:col-span-7 lg:mt-0">
            {[
              ["Describe it", "Plain words in. A local search suggests which use listed in the Act matches, and asks only the facts that change the answer."],
              ["Walk the graph", "Cypher rules walk a hand-checked graph of the Act: your use, its risk class, every duty for your role and the date each one starts."],
              ["Check the path", "Every verdict and duty carries the path that proves it. One click re-runs it and shows the exact paragraph of the official text."],
            ].map(([title, body], i) => (
              <li key={title} className="grid grid-cols-[28px_1fr] gap-x-2 border-b border-line py-4 first:pt-0">
                <span className="display tnum text-[18px] text-ink-3">{i + 1}</span>
                <span>
                  <span className="block text-[16px] font-semibold">{title}</span>
                  <span className="mt-1 block max-w-[60ch] text-[15px] leading-relaxed text-ink-2">{body}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {judge && (
        <section className="mt-16 grid grid-cols-1 gap-x-12 border-t border-line pt-6 lg:grid-cols-12" aria-labelledby="all-title">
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
