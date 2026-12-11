"use client";

import { useCallback, useEffect, useState } from "react";
import { ErrorNote, Skeleton, cx } from "../ui";

/* Shape of /llm_baseline.json, written by `python -m scripts.score_llm_baseline`. Only the fields shown here. */
interface Totals {
  verdict: number; articles_strict: number; articles_lenient: number; date_dated: number; dated: number;
  all_strict: number; all_lenient: number; traps: number; traps_fallen: number;
}
interface Test { b: number; c: number; p: number; significant: boolean }
interface Run {
  id: string; name: string; totals: Totals; weighted_score: number;
  mcnemar: { strict: Test; lenient: Test };
  required_listed: Record<string, [number, number]>;
}
interface Baseline {
  cases: number; traps: number; dated_cases: number; alpha: number; run_date: string;
  weights: Record<string, number>; weighted_formula: string; mcnemar_definition: string;
  actpath: { name: string; totals: Totals; weighted_score: number };
  actpath_listed_duties: { totals: Totals; not_credited: string[] };
  keyword_baseline: { name: string; verdict: number };
  runs: Run[];
  consistency: { model: string; same_verdict: number; same_date: number; same_articles: number; cases: number }[];
  multiple_comparisons: { tests: number; bonferroni_alpha: number; significant_after_bonferroni: string[] };
  caveats: string[];
}

const pValue = (p: number) => (p >= 1 ? "1.000" : p < 0.0001 ? "<0.0001" : p.toFixed(4));

const th = "py-2 pr-4 text-left align-bottom text-[13px] font-medium text-ink-3";
const td = "py-2.5 pr-4 align-top tabular-nums";

/** Judge-mode section: plain AI models answering the 30 eval cases alone, against ActPath. Measured results only. */
/** `bare` drops the section heading and introduction, for use inside a panel that already names it. */
export default function LlmBaseline({ bare = false }: { bare?: boolean }) {
  const [data, setData] = useState<Baseline | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(() => {
    setFailed(false);
    fetch("/llm_baseline.json")
      .then((response) => { if (!response.ok) throw new Error(String(response.status)); return response.json(); })
      .then((json: Baseline) => setData(json))
      .catch(() => setFailed(true));
  }, []);
  useEffect(load, [load]);

  return (
    <section {...(bare ? { "aria-label": "AI alone vs ActPath" } : { "aria-labelledby": "llm-baseline" })}>
      <div className="grid grid-cols-1 items-end gap-x-12 gap-y-6 lg:grid-cols-12">
        {!bare && <div className="lg:col-span-7">
          <p className="label">Measured on our test set</p>
          <h2 id="llm-baseline" className="display mt-3 text-[36px] leading-[1.05] text-ink sm:text-[52px]">AI alone vs <span className="text-gold">ActPath</span></h2>
          <p className="mt-4 max-w-[52ch] text-[17px] leading-relaxed text-ink-2">
            The same {data?.cases ?? 30} screening cases, answered by general-purpose models in a fresh chat with tools off, and scored against the same expected answers as ActPath.
          </p>
        </div>}
        {data && (
          <p className={`glass rounded-[24px] border-l-4 !border-l-gold px-6 py-5 text-[15px] leading-relaxed text-ink-2 ${bare ? "lg:col-span-12" : "lg:col-span-5"}`}>
            We wrote this test set and it is small: {data.cases} cases, {data.traps} of them traps. One run per model, except {data.consistency.map((c) => c.model).join(", ") || "none"} (two runs). These are results on this set only.
          </p>
        )}
      </div>
      <div className="mt-10 min-w-0">
        {failed && <ErrorNote message="The baseline numbers could not be loaded." onRetry={load} />}
        {!data && !failed && <Skeleton className="h-96" />}
        {data && <Body data={data} />}
      </div>
    </section>
  );
}

function Body({ data }: { data: Baseline }) {
  const n = data.cases;
  const rows: { name: string; totals: Totals; score: number; ours?: boolean }[] = [
    { name: data.actpath.name, totals: data.actpath.totals, score: data.actpath.weighted_score, ours: true },
    ...data.runs.map((r) => ({ name: r.name, totals: r.totals, score: r.weighted_score })),
  ];
  const notSignificant = data.runs.flatMap((r) =>
    (["strict", "lenient"] as const).filter((m) => !r.mcnemar[m].significant).map((m) => `${r.name} (${m}, p = ${pValue(r.mcnemar[m].p)})`));
  const provisions = data.runs[0] ? Object.keys(data.runs[0].required_listed) : [];
  const neverListed = provisions.filter((p) => data.runs.every((r) => r.required_listed[p][0] === 0));
  const listed = data.actpath_listed_duties.totals;

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
      <div className={panel}>
        <h3 className={h3}>Correct cases</h3>
        <p className="mt-1 max-w-[62ch] text-[14.5px] text-ink-2">
          Strict: verdict, the exact required provisions with no forbidden one, and the key date. Lenient: the whole article counts, and the date is checked on the {data.dated_cases} dated cases.
        </p>
        <div className="mt-3 overflow-x-auto focus-visible:outline-2 focus-visible:outline-gold" tabIndex={0} role="region" aria-label="Correct cases, table">
          <table className="w-full min-w-[34rem] border-t border-line text-[14.5px]">
            <thead>
              <tr className="border-b border-line">
                <th scope="col" className={th}>System</th>
                <th scope="col" className={cx(th, "text-right")}>Verdict</th>
                <th scope="col" className={cx(th, "text-right")}>Strict</th>
                <th scope="col" className={cx(th, "text-right")}>Lenient</th>
                <th scope="col" className={cx(th, "text-right")}>Traps fallen</th>
                <th scope="col" className={cx(th, "pr-0 text-right")}>Weighted score</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.name} className={cx("border-b border-line", r.ours && "text-gold")}>
                  <th scope="row" className={cx(td, "text-left font-normal", r.ours && "font-semibold")}>{r.name}</th>
                  <td className={cx(td, "text-right")}>{r.totals.verdict}/{n}</td>
                  <td className={cx(td, "text-right")}>{r.totals.all_strict}/{n}</td>
                  <td className={cx(td, "text-right")}>{r.totals.all_lenient}/{n}</td>
                  <td className={cx(td, "text-right")}>{r.totals.traps_fallen}/{r.totals.traps}</td>
                  <td className={cx(td, "pr-0 text-right")}>{r.score.toFixed(1)}</td>
                </tr>
              ))}
              <tr className="border-b border-line text-ink-2">
                <th scope="row" className={cx(td, "text-left font-normal")}>{data.keyword_baseline.name}</th>
                <td className={cx(td, "text-right")}>{data.keyword_baseline.verdict}/{n}</td>
                <td className={cx(td, "text-right text-ink-3")} colSpan={4}>not scored</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3 max-w-[62ch] text-[13px] leading-relaxed text-ink-3">
          Weighted score out of 100: {Object.entries(data.weights).map(([k, v]) => `${k.replace("_", " ")} ${v}`).join(", ")}, each a share of cases; traps count the share not fallen. The weights are our choice; the columns are the primary result.
        </p>
      </div>

      <div className={panel}>
        <h3 className={h3}>Exact McNemar test, case by case</h3>
        <p className="mt-1 max-w-[62ch] text-[14.5px] text-ink-2">
          b: cases ActPath gets right and the model run does not. c: the reverse. Two-sided exact binomial p-value; below {data.alpha} is marked significant.
        </p>
        <div className="mt-3 overflow-x-auto focus-visible:outline-2 focus-visible:outline-gold" tabIndex={0} role="region" aria-label="McNemar test, table">
          <table className="w-full min-w-[34rem] border-t border-line text-[14.5px]">
            <thead>
              <tr className="border-b border-line">
                <th scope="col" className={th}>Model run</th>
                <th scope="col" className={cx(th, "text-right")}>Strict b, c</th>
                <th scope="col" className={cx(th, "text-right")}>p</th>
                <th scope="col" className={cx(th, "text-right")}>Lenient b, c</th>
                <th scope="col" className={cx(th, "pr-0 text-right")}>p</th>
              </tr>
            </thead>
            <tbody>
              {data.runs.map((r) => (
                <tr key={r.id} className="border-b border-line">
                  <th scope="row" className={cx(td, "text-left font-normal")}>{r.name}</th>
                  {(["strict", "lenient"] as const).map((m, i) => (
                    <Cells key={m} test={r.mcnemar[m]} last={i === 1} />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 max-w-[62ch] text-[14.5px] text-ink-2">
          <span className="font-semibold text-ink">Not significant at {data.alpha}:</span>{" "}
          {notSignificant.length ? notSignificant.join("; ") : "none"}.
          {" "}With {data.multiple_comparisons.tests} tests, a Bonferroni threshold of {data.multiple_comparisons.bonferroni_alpha.toFixed(4)} leaves {data.multiple_comparisons.significant_after_bonferroni.length} of them significant.
        </p>
        <p className="mt-2 max-w-[62ch] text-[13px] leading-relaxed text-ink-3">
          ActPath&apos;s published check also credits a provision it cites as a source. Scored on its listed duties only, exactly like the models, it is correct in {listed.all_strict}/{n} cases
          {data.actpath_listed_duties.not_credited.length ? ` (not credited: ${data.actpath_listed_duties.not_credited.join(", ").replace(/case_/g, "case ")})` : ""}; the report gives the tests for that scoring too.
        </p>
      </div>

      <div className={panel}>
        <h3 className={h3}>What differed on this set</h3>
        <ul className="mt-3 border-t border-line text-[14.5px] text-ink-2">
          <li className="border-b border-line py-2.5">
            Every model run returned the expected verdict in {range(data.runs.map((r) => r.totals.verdict))}/{n} cases.
          </li>
          <li className="border-b border-line py-2.5">
            Model runs listed all required provisions, strictly, in {range(data.runs.map((r) => r.totals.articles_strict))}/{n} cases.
          </li>
          {neverListed.length > 0 && (
            <li className="border-b border-line py-2.5">
              No run listed {neverListed.map((p, i) => (
                <span key={p}>{i > 0 && " or "}<span className="cite text-ink">{p}</span></span>
              ))} in the cases that require {neverListed.length === 1 ? "it" : "them"}.
            </li>
          )}
          {data.consistency.map((c) => (
            <li key={c.model} className="border-b border-line py-2.5">
              {c.model}, two fresh chats with the same prompt: same verdict in {c.same_verdict}/{c.cases}, identical provision list in {c.same_articles}/{c.cases}.
            </li>
          ))}
        </ul>
      </div>

      <div className={panel}>
        <h3 className={h3}>Caveats</h3>
        <ul className="mt-3 border-t border-line text-[14px] leading-relaxed text-ink-2">
          {data.caveats.map((c) => <li key={c} className="border-b border-line py-2.5">{c}</li>)}
        </ul>
        <p className="mt-3 text-[13px] text-ink-3">
          Answers collected on {data.run_date}; model names as each app displayed them. Prompt, raw answers and scorer: <span className="font-mono text-[12.5px]">submission/llm_baseline/</span>, <span className="font-mono text-[12.5px]">scripts/score_llm_baseline.py</span>.
        </p>
      </div>
    </div>
  );
}

const panel = "glass min-w-0 rounded-[24px] p-6 sm:p-8";
const h3 = "display text-[22px] leading-tight text-ink";

function Cells({ test, last }: { test: Test; last: boolean }) {
  return (
    <>
      <td className={cx(td, "text-right")}>{test.b}, {test.c}</td>
      <td className={cx(td, "text-right", last && "pr-0", !test.significant && "text-ink-3")}>
        {pValue(test.p)}
        <span className="ml-1.5 text-[12.5px] text-ink-3">{test.significant ? "significant" : "not significant"}</span>
      </td>
    </>
  );
}

function range(values: number[]) {
  if (!values.length) return "0";
  const low = Math.min(...values);
  const high = Math.max(...values);
  return low === high ? String(low) : `${low}–${high}`;
}
