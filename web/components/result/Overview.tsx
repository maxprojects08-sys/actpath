"use client";

import { useMemo } from "react";
import { formatDate } from "@/lib/format";
import type { DutyPayload, EvidenceEdge, EvidenceNode, VerdictPayload } from "@/lib/types";
import { cx, verdictStyle } from "../ui";
import { Chip, OrbPath, glass, toneFor } from "./look";
import { buildPath } from "./path";
import type { Source } from "./understood";

/** "Article 26(2)" reads as "Art 26(2)" in the duty list; anything else is shown as the API gives it. */
export const shortArticle = (a: string) => a.replace(/^Articles?\s+/, (m) => (m.startsWith("Articles") ? "Arts " : "Art "));

/** The status chip: "In force" only when the API says the duty applies on the date shown; otherwise its start date. */
export function DutyStatus({ duty }: { duty: DutyPayload }) {
  if (duty.in_force_on_as_of) return <Chip tone="teal" className="shrink-0">In force</Chip>;
  return <Chip tone="grey" className="shrink-0 whitespace-nowrap">{duty.applies_from ? `From ${formatDate(duty.applies_from)}` : "No fixed date"}</Chip>;
}

/**
 * The verdict's path in short: your AI, the fact it rests on, the verdict and the duties, with the
 * link that re-runs the path in the graph. Shown behind "See the graph path".
 */
export default function PathSummary({ verdict, duties, nodes, edges, order, sources, onRecheck }: {
  verdict: VerdictPayload; duties: DutyPayload[];
  nodes: EvidenceNode[]; edges: EvidenceEdge[]; order?: string[];
  sources: Source[]; onRecheck?: () => void;
}) {
  const style = verdictStyle(verdict.label);
  // The short path: your AI, the facts the verdict rests on (not the area, class or date), the verdict, the duties.
  const stops = useMemo(() => {
    const stations = buildPath(nodes, edges, order);
    const candidates = stations.filter((s) => !["AnnexIIIArea", "RiskCategory", "ApplicationDate", "Obligation", "Article", "Role"].includes(s.node.type));
    // One fact keeps the card readable: the listed use or banned practice when the path has one.
    const facts = (candidates.filter((s) => ["AnnexIIIPoint", "ProhibitedPractice"].includes(s.node.type)).slice(0, 1).length
      ? candidates.filter((s) => ["AnnexIIIPoint", "ProhibitedPractice"].includes(s.node.type)) : candidates).slice(0, 1);
    const fromWords = (id: string) => sources.find((s) => s.nodeId === id && s.at)?.fact.phrase;
    return [
      { label: "Your AI" },
      ...facts.map((s) => {
        const phrase = fromWords(s.node.id);
        return { label: s.node.plain_title || s.node.title, sub: phrase ? `from “${phrase}”` : undefined };
      }),
      { label: style.word, tone: toneFor(verdict.label) },
      { label: `${duties.length} ${duties.length === 1 ? "duty" : "duties"}` },
    ];
  }, [nodes, edges, order, sources, style.word, verdict.label, duties.length]);

  // The legal basis: the citations on the verdict's own path (risk class first). A citation contained in a longer one is left out.
  const basis = useMemo(() => {
    const onPath = nodes.filter((n) => n.type !== "ApplicationDate" && n.article);
    const ranked = [...onPath.filter((n) => n.type === "RiskCategory" || n.type === "ProhibitedPractice"), ...onPath.filter((n) => n.type !== "RiskCategory" && n.type !== "ProhibitedPractice")];
    const cites = [...new Set(ranked.map((n) => n.article))];
    return cites.filter((c) => !cites.some((o) => o !== c && o.includes(c))).slice(0, 3);
  }, [nodes]);

  return (
    <div className={cx(glass, "rounded-[20px] px-4 pb-5 pt-6 sm:px-8")}>
      <OrbPath stops={stops} size={22} labelClassName="sm:text-[15px] text-[13.5px]" />
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        {basis.length > 0 ? (
          <ul className="flex flex-wrap gap-2" aria-label="Legal basis">
            {basis.map((b) => <li key={b}><Chip className="min-h-7 px-3 text-[13px]">{b}</Chip></li>)}
          </ul>
        ) : <span />}
        {onRecheck && (
          <button onClick={onRecheck} className="no-print min-h-11 rounded-full px-2 text-[14px] font-medium text-white/70 underline decoration-white/25 underline-offset-4 hover:text-white hover:decoration-white/60 sm:min-h-0">
            {verdict.verified ? "Re-check this path in the graph" : "This path could not be confirmed: check it"}
          </button>
        )}
      </div>
    </div>
  );
}
