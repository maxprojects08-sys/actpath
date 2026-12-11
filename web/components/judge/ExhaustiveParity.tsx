"use client";

import { useCallback, useEffect, useState } from "react";
import { ErrorNote, Skeleton, cx } from "../ui";

/* Shape of /exhaustive_parity.json, written by `python -m scripts.exhaustive_parity`. Only the fields shown here. */
type Field = "verdict" | "articles" | "date";
interface Pattern {
  profiles: number; fields: Field[];
  facts: { article_5_practice: boolean; annex_iii_point: boolean; role: string; profiling: boolean; article_6_3_exception: boolean };
  graph_verdict: string; reference_verdict: string;
  articles_only_in_reference: string[]; articles_only_in_graph: string[]; examples: string[];
}
interface Summary {
  profiles: number; matching: number; field_matching: Record<Field, number>;
  all_combinations: number; excluded_invalid: number; validity_rule: string;
  dimensions: Record<string, (string | boolean)[]>;
  graph_verdicts: Record<string, number>;
  comparison: string; workers: number; seconds: number;
  mismatch_patterns: Pattern[];
  before_fix?: { profiles: number; matching: number; field_matching: Record<Field, number>; summary: string; root_cause: string; fix: string; commit: string };
  observations?: string[];
}

const FIELDS: Field[] = ["verdict", "articles", "date"];
const th = "py-2 pr-4 text-left align-bottom text-[13px] font-medium text-ink-3";
const td = "py-2.5 pr-4 align-top tabular-nums";
const panel = "glass min-w-0 rounded-[24px] p-6 sm:p-8";
const h3 = "display text-[22px] leading-tight text-ink";
const label = (key: string) => key.replace(/_/g, " ");

/** Judge-mode section: every valid input combination screened by the Cypher engine and the Python reference engine. */
/** `bare` drops the section heading and introduction, for use inside a panel that already names it. */
export default function ExhaustiveParity({ bare = false }: { bare?: boolean }) {
  const [data, setData] = useState<Summary | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(() => {
    setFailed(false);
    fetch("/exhaustive_parity.json")
      .then((response) => { if (!response.ok) throw new Error(String(response.status)); return response.json(); })
      .then((json: Summary) => setData(json))
      .catch(() => setFailed(true));
  }, []);
  useEffect(load, [load]);

  return (
    <section {...(bare ? { "aria-label": "Two engines, every combination" } : { "aria-labelledby": "exhaustive-parity" })}>
      <div className="grid grid-cols-1 items-end gap-x-12 gap-y-6 lg:grid-cols-12">
        {!bare && <div className="lg:col-span-7">
          <p className="label">Cypher engine vs reference engine</p>
          <h2 id="exhaustive-parity" className="display mt-3 text-[36px] leading-[1.05] text-ink sm:text-[52px]">Two engines, <span className="text-gold">every combination</span></h2>
          <p className="mt-4 max-w-[52ch] text-[17px] leading-relaxed text-ink-2">
            Every valid combination of the input facts below is screened by the Cypher engine behind the app and by an independent Python engine that never touches Relate. Verdict, article set and key date are compared.
          </p>
        </div>}
        <div className={`glass rounded-[24px] px-6 py-6 ${bare ? "lg:col-span-12" : "lg:col-span-5"} sm:px-8`}>
          {failed && <ErrorNote message="The exhaustive parity numbers could not be loaded." onRetry={load} />}
          {!data && !failed && <Skeleton className="h-32" />}
          {data && (
            <>
              <p className="display tnum text-[48px] leading-none text-gold sm:text-[64px]">{data.matching.toLocaleString("en")}/{data.profiles.toLocaleString("en")}</p>
              <p className="mt-3 text-[16px] text-ink-2">profiles matching on all three fields</p>
              {data.before_fix && (
                <p className="mt-4 border-t border-line pt-4 text-[15px] text-ink-2">
                  <span className="tnum font-semibold text-ink">{data.before_fix.matching.toLocaleString("en")}/{data.before_fix.profiles.toLocaleString("en")}</span> before a fix to the reference engine
                </p>
              )}
              <TemporalLine />
            </>
          )}
        </div>
      </div>
      {data && <Body data={data} />}
    </section>
  );
}

function Body({ data }: { data: Summary }) {
  const before = data.before_fix;
  return (
    <div className="mt-10 grid grid-cols-1 gap-6 xl:grid-cols-2">
      <div className={panel}>
        <h3 className={h3}>Inputs</h3>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[14.5px]">
          {Object.entries(data.dimensions).map(([key, values]) => (
            <div key={key} className="contents">
              <dt className="text-ink-3">{label(key)}</dt>
              <dd className="text-ink-2">{values.length} values</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 max-w-[62ch] text-[14.5px] leading-relaxed text-ink-2">
          <strong className="font-medium text-ink">Valid combinations.</strong> {data.validity_rule} {data.all_combinations} combinations in all, {data.excluded_invalid} excluded as invalid, {data.profiles} screened.
        </p>
        <p className="mt-3 text-[13px] text-ink-3">
          Recorded run, <span className="font-mono">public/exhaustive_parity.json</span> from <span className="font-mono">python -m scripts.exhaustive_parity</span>: {data.workers} worker processes, {data.seconds} s. Verdicts from the Cypher engine: {Object.entries(data.graph_verdicts).map(([k, v]) => `${k} ${v}`).join(", ")}.
        </p>
      </div>

      <div className={panel}>
        <h3 className={h3}>By field</h3>
        <div className="mt-3 overflow-x-auto focus-visible:outline-2 focus-visible:outline-gold" tabIndex={0} role="region" aria-label="Parity by field, table">
          <table className="w-full min-w-[22rem] border-t border-line text-[14.5px]">
            <thead>
              <tr className="border-b border-line">
                <th scope="col" className={th}>Field</th>
                {before && <th scope="col" className={cx(th, "text-right")}>Before fix</th>}
                <th scope="col" className={cx(th, "pr-0 text-right")}>Now</th>
              </tr>
            </thead>
            <tbody>
              {FIELDS.map((field) => (
                <tr key={field} className="border-b border-line">
                  <th scope="row" className={cx(td, "text-left font-normal capitalize")}>{field}</th>
                  {before && <td className={cx(td, "text-right text-ink-3")}>{before.field_matching[field]}/{before.profiles}</td>}
                  <td className={cx(td, "pr-0 text-right")}>{data.field_matching[field]}/{data.profiles}</td>
                </tr>
              ))}
              <tr className="border-b border-line font-semibold">
                <th scope="row" className={cx(td, "text-left")}>All three</th>
                {before && <td className={cx(td, "text-right text-ink-3")}>{before.matching}/{before.profiles}</td>}
                <td className={cx(td, "pr-0 text-right")}>{data.matching}/{data.profiles}</td>
              </tr>
            </tbody>
          </table>
        </div>
        {data.mismatch_patterns.length > 0 && (
          <ul className="mt-4 space-y-2 text-[14.5px] text-ink-2">
            {data.mismatch_patterns.map((p) => (
              <li key={p.examples[0]}>
                {p.profiles} profiles differ on {p.fields.join(", ")}: {p.graph_verdict} vs {p.reference_verdict}
                {p.articles_only_in_reference.length > 0 && `; reference only: ${p.articles_only_in_reference.join(", ")}`}
                {p.articles_only_in_graph.length > 0 && `; Cypher only: ${p.articles_only_in_graph.join(", ")}`}.
              </li>
            ))}
          </ul>
        )}
        {before && (
          <div className="mt-4 space-y-2 border-l-2 border-gold pl-4 text-[14.5px] leading-relaxed text-ink-2">
            <p>{before.summary}</p>
            <p>{before.root_cause}</p>
            <p>{before.fix}</p>
          </div>
        )}
      </div>

      {data.observations && data.observations.length > 0 && (
        <div className={cx(panel, "xl:col-span-2")}>
          <h3 className={h3}>Where both engines agree but a reviewer should look</h3>
          <ul className="mt-3 max-w-[90ch] list-disc space-y-2 pl-5 text-[14.5px] leading-relaxed text-ink-2">
            {data.observations.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

/* /temporal_eval.json, written by `python -m scripts.temporal_eval`. Only the fields shown here. */
interface Temporal { pairs: number; pairs_matching: number; cases: number; as_of_dates: string[]; generated_by: string }

/** One line: the duties active on each date, Relate engine vs reference engine. Hidden until loaded. */
function TemporalLine() {
  const [data, setData] = useState<Temporal | null>(null);
  useEffect(() => {
    fetch("/temporal_eval.json")
      .then((response) => (response.ok ? response.json() : null))
      .then((json: Temporal | null) => setData(json))
      .catch(() => setData(null));
  }, []);
  if (!data) return null;
  return (
    <p className="mt-4 border-t border-line pt-4 text-[15px] text-ink-2">
      <span className="tnum font-semibold text-ink">{data.pairs_matching}/{data.pairs}</span> case-date pairs with the same active duties ({data.cases} cases, {data.as_of_dates.length} dates, law as known before and after the Digital Omnibus). <span className="text-[13px] text-ink-3">Recorded run: <span className="font-mono">{data.generated_by}</span>.</span>
    </p>
  );
}
