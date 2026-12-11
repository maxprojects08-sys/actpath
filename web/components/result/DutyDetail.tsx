"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { DutyGroundingResponse, DutyPayload, VerdictPayload } from "@/lib/types";
import { CypherBlock, ErrorNote, Skeleton, cx, verdictStyle } from "../ui";
import { DutyStatus } from "./Overview";
import { Chip, EASE, OrbPath, displayType, monoLabel, toneFor, useRise } from "./look";

/** "Article 26(2)" gives "Article 26" and "Paragraph 2"; a reference that does not parse is shown whole. */
function splitReference(ref: string): { article: string; paragraph?: string } {
  const m = /^(Article\s+\d+[a-z]?)\((\d+[a-z]?)\)/i.exec(ref.trim());
  return m ? { article: m[1], paragraph: `Paragraph ${m[2]}` } : { article: ref };
}

/**
 * The binding sentence is the first one that says what someone "shall" or "must" do. The wording is the
 * API's verbatim text; only its leading paragraph number is set apart.
 */
function markBinding(wording: string): { number?: string; before: string; binding: string; after: string } {
  const numbered = /^\s*(\(?\d+[a-z]?[.)])\s+/.exec(wording);
  const text = numbered ? wording.slice(numbered[0].length) : wording;
  const sentences = text.match(/[^.;:]+(?:[.;:](?=\s|$)|$)/g) ?? [text];
  const at = sentences.findIndex((s) => /\b(shall|must)\b/i.test(s));
  if (at < 0) return { number: numbered?.[1], before: "", binding: "", after: text };
  const before = sentences.slice(0, at).join("");
  const binding = sentences[at];
  return { number: numbered?.[1], before, binding: binding.replace(/^\s+/, ""), after: text.slice(before.length + binding.length) };
}

/**
 * One duty, straight to the law: the path from the verdict through the duty and its article to the
 * exact paragraph, then that paragraph on a paper card with its binding sentence marked.
 */
export default function DutyDetail({ duty, index, total, verdict, judge, onBack, onPrev, onNext }: {
  duty: DutyPayload; index: number; total: number; verdict: VerdictPayload; judge: boolean;
  onBack: () => void; onPrev?: () => void; onNext?: () => void;
}) {
  const reduce = useReducedMotion();
  const rise = useRise();
  const [data, setData] = useState<DutyGroundingResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showQuery, setShowQuery] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    setData(null); setError(null); setShowQuery(false);
    api.grounding(duty.id).then(setData).catch((e: Error) => setError(e.message));
    heading.current?.focus();
  }, [duty.id]);

  const paragraph = data?.paragraphs[0];
  const ref = splitReference(paragraph?.reference ?? duty.article);
  const container = data?.nodes.find((n) => n.type === "TextArticle")?.title;
  const style = verdictStyle(verdict.label);
  const marked = paragraph ? markBinding(paragraph.wording) : null;
  const eurlex = paragraph?.source_url ?? duty.eurlex_url;

  return (
    <article aria-labelledby="duty-title" className="mx-auto max-w-[1320px]">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button onClick={onBack} className="min-h-11 rounded-full px-1 text-[15px] font-medium text-white/70 hover:text-white focus-visible:outline-2 focus-visible:outline-[#f5b915]">
          <span aria-hidden>&larr;</span> All {total} duties
        </button>
        <div className="flex items-center gap-1">
          {onPrev && <button onClick={onPrev} className="min-h-11 rounded-full px-3 text-[14px] text-white/60 hover:text-white focus-visible:outline-2 focus-visible:outline-[#f5b915]">Previous duty</button>}
          {onNext && <button onClick={onNext} className="min-h-11 rounded-full px-3 text-[14px] text-white/60 hover:text-white focus-visible:outline-2 focus-visible:outline-[#f5b915]">Next duty</button>}
        </div>
      </div>

      <motion.p {...rise(0)} className={cx(monoLabel, "mt-4 text-center")}>Duty {index + 1} of {total}</motion.p>
      <motion.h1 {...rise(1)} id="duty-title" ref={heading} tabIndex={-1}
        className={cx(displayType, "mx-auto mt-4 max-w-[22ch] text-center text-[36px] leading-[1.05] text-white outline-none sm:text-[56px] 2xl:text-[64px]")}>
        {duty.plain_title}
      </motion.h1>
      <motion.div {...rise(2)} className="mt-4 flex justify-center"><DutyStatus duty={duty} /></motion.div>

      <div className="mx-auto mt-12 max-w-[1500px] sm:mt-16">
        <OrbPath size={44} labelClassName="sm:!text-[22px]"
          stops={[
            { label: style.word, tone: toneFor(verdict.label) },
            { label: "This duty", sub: duty.article },
            { label: container ?? ref.article },
            ...(ref.paragraph ? [{ label: ref.paragraph }] : []),
          ]} />
      </div>

      <motion.section {...rise(4)} aria-label="The exact wording" className="mx-auto mt-14 max-w-[1320px] rounded-[28px] bg-[#f4f6fa] px-6 py-7 text-[#0b1220] sm:rounded-[36px] sm:px-14 sm:py-12">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          <p className="font-mono text-[13px] uppercase tracking-[0.16em] text-[#4a5468] sm:text-[15px]">
            AI Act · {ref.article}{ref.paragraph ? ` · ${ref.paragraph}` : ""}
          </p>
          {duty.verified && <p className="text-[15px] font-semibold text-[#0b7a6d] sm:text-[17px]"><span aria-hidden>&#10003;</span> Verified in the graph</p>}
        </div>
        {error && <div className="mt-5"><ErrorNote message={error} /></div>}
        {!data && !error && <div className="mt-6 space-y-3"><Skeleton className="h-7" /><Skeleton className="h-7 w-4/5" /></div>}
        {data && !paragraph && <p className="mt-5 text-[18px] text-[#3a4458]">The graph links this duty to {duty.article}, but holds no paragraph text for it.</p>}
        {marked && (
          <blockquote className="mt-5 font-sans text-[20px] leading-[1.6] sm:text-[30px] sm:leading-[1.55]">
            {marked.number && <span className="mr-2 text-[#4a5468]">{marked.number}</span>}
            {marked.before}
            {marked.binding && <mark className="bg-[#f5b915]/45 text-inherit [box-decoration-break:clone]">{marked.binding}</mark>}
            {marked.after}
          </blockquote>
        )}
      </motion.section>

      <motion.div {...rise(5)} className="mt-10 flex flex-wrap justify-center gap-3">
        {eurlex && <Chip as="a" href={eurlex} target="_blank" rel="noreferrer" className="min-h-11">Open the article</Chip>}
        {data && data.steps.length > 0 && (
          <Chip as="button" tone="grey" className="min-h-11" aria-expanded={showQuery} aria-controls="duty-query" onClick={() => setShowQuery(!showQuery)}>
            {showQuery ? "Hide the graph query" : "Show the graph query"}
          </Chip>
        )}
      </motion.div>
      <AnimatePresence initial={false}>
        {showQuery && data && (
          <motion.div id="duty-query" key="q" initial={reduce ? false : { opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={reduce ? undefined : { opacity: 0, height: 0 }}
            transition={{ duration: 0.4, ease: EASE }} className="mx-auto mt-6 max-w-[1320px] space-y-4 overflow-hidden">
            {data.steps.map((s, i) => <CypherBlock key={i} cypher={s.cypher} params={s.params} meta={`${s.rows} ${s.rows === 1 ? "row" : "rows"} in ${s.ms.toFixed(1)} ms, read-only`} />)}
          </motion.div>
        )}
      </AnimatePresence>
      {judge && duty.applies_from && (
        <p className="mt-8 text-center font-mono text-[12.5px] text-white/50">duty {duty.id}, applies from {formatDate(duty.applies_from, true)}</p>
      )}
    </article>
  );
}
