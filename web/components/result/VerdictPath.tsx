"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { formatDate } from "@/lib/format";
import type { EvidenceEdge, EvidenceNode } from "@/lib/types";
import { cx } from "../ui";
import { kindOf } from "./labels";
import { buildPath, relWords, type Station } from "./path";
import type { Source } from "./understood";

/** Matches a media query on the client; false during the server render. */
export function useMedia(query: string) {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const m = window.matchMedia(query);
    const update = () => setOn(m.matches);
    update();
    m.addEventListener("change", update);
    return () => m.removeEventListener("change", update);
  }, [query]);
  return on;
}

const RISK_DOT: Record<string, string> = {
  PROHIBITED: "bg-risk-banned", "HIGH-RISK": "bg-risk-high", TRANSPARENCY: "bg-risk-info", GPAI: "bg-risk-info",
  MINIMAL: "bg-risk-ok", "NOT HIGH-RISK": "bg-risk-ok",
};

function title(node: EvidenceNode) {
  return node.type === "ApplicationDate" ? formatDate(node.effective_date, true) : node.plain_title || node.title;
}

function Citation({ node, className }: { node: EvidenceNode; className?: string }) {
  if (!node.article || node.type === "Article" || node.article === title(node)) return null;
  return node.eurlex_url ? (
    <a href={node.eurlex_url} target="_blank" rel="noreferrer" className={cx("relative underline decoration-line-2 decoration-1 underline-offset-[3px] after:absolute after:inset-x-0 after:-inset-y-3 after:content-[''] hover:text-ink hover:decoration-ink-3", className)}>
      {node.article}
    </a>
  ) : <span className={className}>{node.article}</span>;
}

function StationBody({ station, judge, added, source, lit }: { station: Station; judge: boolean; added?: boolean; source?: Source; lit?: boolean }) {
  const { node } = station;
  return (
    <div className="min-w-0">
      <div className="text-[12.5px] text-ink-3">
        {kindOf(node.type)}
        {added && <span className="ml-2 whitespace-nowrap font-medium text-risk-ok">New</span>}
      </div>
      <div className={cx("mt-0.5 font-medium leading-snug text-ink", node.type === "ApplicationDate" ? "display text-[20px]" : "text-[15px]")}>
        {title(node)}
      </div>
      {station.supersedes.map((was) => (
        <div key={was.id} className="mt-1 text-[13px] text-ink-2">
          Was <s className="decoration-risk-banned/70">{title(was)}</s>
        </div>
      ))}
      <Citation node={node} className="cite mt-1 block text-[13.5px] leading-snug text-ink-2" />
      {source && (
        <p className={cx("-mx-1.5 mt-2 w-fit rounded-[2px] px-1.5 text-[13px] leading-snug text-ink-2 transition-colors duration-150", lit && "bg-gold-soft")}>
          <sup className="tnum mr-1 text-[11px] font-semibold text-gold-ink">{source.n}</sup>
          {source.fact.phrase && source.at ? <>From your words &ldquo;<span className="text-ink">{source.fact.phrase}</span>&rdquo;</> : "From your description"}
        </p>
      )}
      {station.branches.length > 0 && (
        <ul className="mt-3 space-y-1.5 border-l border-line pl-3">
          {station.branches.map((b) => (
            <li key={b.node.id} className={cx("text-[13px] leading-snug text-ink-2", b.depth > 1 && "ml-3")}>
              {b.outgoing ? (
                <><span className={cx("text-ink-3", judge && "font-mono text-[11.5px]")}>{judge ? b.rel : relWords(b.rel)}</span>{" "}
                <span className="text-ink">{title(b.node)}</span></>
              ) : (
                <><span className="text-ink">{title(b.node)}</span>{" "}
                <span className={cx("text-ink-3", judge && "font-mono text-[11.5px]")}>{judge ? b.rel : relWords(b.rel)} this</span></>
              )}
              {b.node.article && b.node.type !== "Article" && b.node.article !== title(b.node) && (
                <> <Citation node={b.node} className="cite text-ink-3" /></>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * The verdict drawn as the path the engine walked through the legal graph: one gold thread from the
 * first fact to the date the duties apply, each station carrying its citation. This is the one
 * orchestrated motion on the page: the thread draws itself once when the verdict arrives.
 */
export default function VerdictPath({ nodes, edges, order, label, judge, vertical = false, ariaLabel = "How the Act leads to this verdict", added, sources, hot, onHot }: {
  nodes: EvidenceNode[]; edges: EvidenceEdge[]; order?: string[]; label?: string; judge: boolean;
  /** Node ids to mark as new, when comparing two paths. */
  added?: string[];
  /** Always stack the stations, for narrow containers such as the drawer. */
  vertical?: boolean; ariaLabel?: string;
  /** Facts from the person's description that produced stations, and the one currently pointed at. */
  sources?: Source[]; hot?: number | null; onHot?: (n: number | null) => void;
}) {
  const stations = useMemo(() => buildPath(nodes, edges, order), [nodes, edges, order]);
  const reduce = useReducedMotion();
  const wideScreen = useMedia(stations.length > 4 ? "(min-width: 1024px)" : "(min-width: 768px)");
  const wide = wideScreen && !vertical;
  if (!stations.length) return null;
  const step = 0.32;
  const draw = (i: number) => (reduce ? { duration: 0 } : { delay: 0.25 + i * step, duration: step, ease: [0.45, 0, 0.2, 1] as const });
  const pop = (i: number) => (reduce ? { duration: 0 } : { delay: 0.2 + i * step, duration: 0.25 });

  return (
    <ol
      aria-label={ariaLabel}
      className={cx(wide ? "grid gap-x-6" : "flex flex-col")}
      style={wide ? { gridTemplateColumns: `repeat(${stations.length}, minmax(0, 1fr))` } : undefined}
    >
      {stations.map((station, i) => {
        const last = i === stations.length - 1;
        const next = stations[i + 1];
        // A risk class only takes the verdict colour when the verdict is that class (not for an exemption).
        const risk = (station.node.type === "RiskCategory" || station.node.type === "ProhibitedPractice") && label !== "NOT HIGH-RISK" ? RISK_DOT[label ?? ""] : undefined;
        const dot = (
          <motion.span
            initial={reduce ? false : { scale: 0.4, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={pop(i)}
            className={cx(
              "relative z-10 block shrink-0 rounded-full",
              last ? "size-[14px] bg-gold ring-4 ring-paper" : risk ? cx("size-[12px] ring-4 ring-paper", risk) : "size-[12px] border-2 border-ink bg-paper ring-4 ring-paper print:bg-white print:ring-white",
            )}
            aria-hidden
          />
        );
        const source = sources?.find((s) => s.nodeId === station.node.id);
        const lit = source !== undefined && hot === source.n;
        const linkProps = source ? {
          id: `station-${station.node.id}`, tabIndex: -1,
          onMouseEnter: () => onHot?.(source.n), onMouseLeave: () => onHot?.(null),
        } : {};
        const rel = next?.relIn && (
          <span className={cx("bg-paper px-1.5 text-[12px] leading-none text-ink-3 print:bg-white", judge && "font-mono text-[11px]")}>
            {judge ? next.relIn : relWords(next.relIn)}
          </span>
        );
        if (wide) {
          return (
            <li key={station.node.id} {...linkProps} className="relative min-w-0 scroll-mt-32 pt-1 outline-none">
              <div className="relative flex h-[14px] items-center">
                {dot}
                {!last && (
                  <>
                    <motion.span aria-hidden initial={reduce ? false : { scaleX: 0 }} animate={{ scaleX: 1 }} transition={draw(i)}
                      style={{ originX: 0 }} className="absolute left-[6px] right-[-30px] top-1/2 h-[3px] -translate-y-1/2 bg-gold" />
                    <motion.span initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={pop(i + 0.6)}
                      className="absolute left-[calc(50%+12px)] top-1/2 z-10 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap">{rel}</motion.span>
                  </>
                )}
              </div>
              <motion.div initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={pop(i)} className="mt-4 pr-2">
                <StationBody station={station} judge={judge} added={added?.includes(station.node.id)} source={source} lit={lit} />
              </motion.div>
            </li>
          );
        }
        return (
          <li key={station.node.id} {...linkProps} className="relative flex scroll-mt-32 gap-4 outline-none">
            <div className="relative flex w-[14px] shrink-0 flex-col items-center pt-[4px]">
              {dot}
              {!last && (
                <motion.span aria-hidden initial={reduce ? false : { scaleY: 0 }} animate={{ scaleY: 1 }} transition={draw(i)}
                  style={{ originY: 0 }} className="absolute bottom-[-4px] top-[10px] w-[3px] bg-gold" />
              )}
            </div>
            <motion.div initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={pop(i)} className="min-w-0 flex-1 pb-2">
              <StationBody station={station} judge={judge} added={added?.includes(station.node.id)} source={source} lit={lit} />
              {rel && <div className="-ml-1.5 mt-3 mb-1">{rel}</div>}
            </motion.div>
          </li>
        );
      })}
    </ol>
  );
}
