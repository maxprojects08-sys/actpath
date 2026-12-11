"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, ms } from "@/lib/format";
import type { LawChangeResponse } from "@/lib/types";
import { CypherBlock, ErrorNote, Skeleton, cx } from "../ui";

/** Splits a trailing URL off a source string so it can be a link. */
function Source({ text, label }: { text: string; label: string }) {
  const match = text.match(/^(.*?)[\s.]*(https?:\/\/\S+)$/);
  return (
    <p className="text-[13px] leading-relaxed text-ink-3">
      <span className="text-ink-2">{label}</span> {match ? match[1] : text}
      {match && <>{" "}<a href={match[2]} target="_blank" rel="noreferrer" className="relative underline decoration-line underline-offset-4 after:absolute after:-inset-x-2 after:-inset-y-3 after:content-[''] hover:text-ink hover:decoration-ink">EUR-Lex</a></>}
    </p>
  );
}

/** How the Digital Omnibus moved the date: the old date, the thread to the new one, and the duties that moved with it. */
export default function LawChange({ dutyIds, currentDate, judge }: { dutyIds: string[]; currentDate?: string; judge: boolean }) {
  const reduce = useReducedMotion();
  const [data, setData] = useState<LawChangeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const key = dutyIds.join(",");
  useEffect(() => {
    let live = true;
    setData(null); setError(null);
    api.lawChange(key ? key.split(",") : [], currentDate)
      .then((d) => { if (live) setData(d); })
      .catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [key, currentDate]);
  if (error) return <ErrorNote message={error} />;
  if (!data) return <div className="space-y-4"><Skeleton className="h-14 w-96 max-w-full" /><Skeleton className="h-32" /></div>;
  const mine = data.affected_duties.filter((d) => d.in_your_result);
  const others = data.affected_duties.filter((d) => !d.in_your_result);
  return (
    <div className="grid grid-cols-1 gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div>
        <p className="text-[14px] text-ink-3">{data.amending_act}</p>
        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-0">
          <div className="display whitespace-nowrap text-[26px] font-semibold text-ink-3 sm:text-[28px]">
            <s className="decoration-risk-banned/70 decoration-2">{formatDate(data.original_date, true)}</s>
          </div>
          <span aria-hidden className="hidden shrink-0 items-center sm:mx-4 sm:flex">
            <span className="size-[12px] rounded-full border-2 border-ink-3 bg-paper" />
            <motion.span initial={reduce ? false : { scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 0.5, delay: 0.1 }}
              style={{ originX: 0 }} className="h-[3px] w-12 bg-gold" />
            <span className="size-[14px] rounded-full bg-gold" />
          </span>
          <div className="display whitespace-nowrap text-[26px] font-semibold text-ink sm:text-[28px]">{formatDate(data.current_date, true)}</div>
        </div>
        <p className="mt-4 max-w-md text-[16px] leading-relaxed text-ink-2">
          {mine.length
            ? `${mine.length} of your ${mine.length === 1 ? "duty starts" : "duties start"} on the new date.`
            : `${data.affected_duties.length} duties in the Act start on the new date.`}
          {judge && ` Both date nodes stay in the graph, linked by SUPERSEDED_BY, so the engine can answer for either version of the law.`}
        </p>
        <div className="mt-6 space-y-2 border-l-2 border-gold pl-4">
          <Source label="Before:" text={data.original_source} />
          <Source label="Now:" text={data.current_source} />
        </div>
      </div>
      <div>
        <ul className="border-t border-ink">
          {(mine.length ? mine : others).map((d) => (
            <li key={d.id} className="flex items-baseline justify-between gap-4 border-b border-line py-2.5 text-[15px]">
              <span className="text-ink">{d.plain_title}</span>
              <span className="cite shrink-0 text-[14px] text-ink-2">{d.article}</span>
            </li>
          ))}
        </ul>
        {mine.length > 0 && others.length > 0 && (
          <div className="no-print mt-4">
            <button onClick={() => setAll(!all)} aria-expanded={all} className="inline-flex min-h-11 items-center text-left text-[14px] sm:min-h-0 text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">
              {all ? "Hide" : "Show"} the {others.length} other duties in the Act that moved
            </button>
            {all && (
              <ul className="mt-3">
                {others.map((d) => (
                  <li key={d.id} className={cx("flex items-baseline justify-between gap-4 border-b border-line-2 py-2 text-[14px] text-ink-2")}>
                    <span>{d.plain_title}</span>
                    <span className="cite shrink-0 text-[13px] text-ink-3">{d.article}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
      {judge && data.steps[0] && (
        <CypherBlock className="lg:col-span-2" cypher={data.path_cypher} params={data.steps[0].params}
          meta={`Law change query, ${data.steps[0].rows} ${data.steps[0].rows === 1 ? "row" : "rows"} in ${ms(data.steps[0].ms)}`} />
      )}
    </div>
  );
}
