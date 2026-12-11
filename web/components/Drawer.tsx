"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { BadgeCheck, ExternalLink, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { api } from "@/lib/api";
import { formatDate, ms } from "@/lib/format";
import type { DutyGroundingResponse, EvidenceNode, VerifyResponse } from "@/lib/types";
import { CypherBlock, ErrorNote, Skeleton, cx } from "./ui";

export type DrawerRequest =
  | { kind: "verify"; claimId: string; title: string }
  | { kind: "ground"; dutyId: string; title: string };

function Shell({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <>
      <motion.div className="fixed inset-0 z-50 bg-ink/30 backdrop-blur-[2px]" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
      <motion.div
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} transition={{ type: "spring", damping: 32, stiffness: 320 }}
        className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col overflow-y-auto bg-paper shadow-2xl focus:outline-none"
      >
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-line bg-paper/95 px-6 py-4 backdrop-blur">
          <div className="min-w-0 text-[15px] font-medium">{title}</div>
          <button onClick={onClose} className="rounded-full p-1.5 hover:bg-line-2" aria-label="Close"><X className="size-5" /></button>
        </div>
        <div className="px-6 py-6">{children}</div>
      </motion.div>
    </>
  );
}

const KIND: Record<string, string> = {
  AnnexIIIPoint: "Listed use", AnnexIIIArea: "Area", RiskCategory: "Risk class", Obligation: "Duty", Role: "Role",
  Article: "Article", ApplicationDate: "Date", Profiling: "Profiling rule", Exception: "Exception", LegalVersion: "Law version",
  TextParagraph: "Official text", TextArticle: "Official text", TextPoint: "Official text", Penalty: "Penalty",
  VoluntaryCode: "Voluntary code", ProhibitedPractice: "Prohibited practice",
};

/** A path that draws itself, one node at a time. */
export function PathChain({ nodes }: { nodes: EvidenceNode[] }) {
  const reduce = useReducedMotion();
  return (
    <ol className="relative">
      {nodes.map((node, i) => (
        <motion.li key={node.id + i} initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.16, duration: 0.3 }} className="relative flex gap-4 pb-4 last:pb-0">
          <div className="relative flex w-4 flex-col items-center">
            <span className={cx("z-10 mt-1.5 size-3 rounded-full ring-4 ring-paper", node.type === "Obligation" ? "bg-gold" : "bg-ink")} />
            {i < nodes.length - 1 && (
              <motion.span initial={reduce ? false : { scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ delay: 0.1 + i * 0.16, duration: 0.25 }} style={{ originY: 0 }} className="absolute top-3 h-[calc(100%+4px)] w-[2px] bg-gold" />
            )}
          </div>
          <div className="min-w-0 flex-1 rounded-xl bg-card px-3.5 py-2.5 ring-1 ring-line">
            <div className="flex items-center justify-between gap-2 text-[11.5px] text-ink-3">
              <span>{KIND[node.type] ?? node.type}</span>
              {node.eurlex_url && <a href={node.eurlex_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-ink">EUR-Lex <ExternalLink className="size-3" aria-hidden /></a>}
            </div>
            <div className="text-[14px] font-medium">{node.type === "ApplicationDate" ? formatDate(node.effective_date, true) : node.plain_title || node.title}</div>
            {node.article && node.type !== "ApplicationDate" && <div className="font-mono text-[11.5px] text-ink-3">{node.article}</div>}
          </div>
        </motion.li>
      ))}
    </ol>
  );
}

function VerifyBody({ claimId, judge }: { claimId: string; judge: boolean }) {
  const [data, setData] = useState<VerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [took, setTook] = useState<number | null>(null);
  useEffect(() => {
    let live = true;
    const started = performance.now();
    setData(null); setError(null);
    api.verify(claimId)
      .then((d) => { if (live) { setData(d); setTook(performance.now() - started); } })
      .catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [claimId]);
  if (error) return <ErrorNote message={error} />;
  if (!data) return <div className="space-y-3">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-14" />)}</div>;
  const byId = new Map(data.path.nodes.map((n) => [n.id, n]));
  const ordered = data.evidence.path_node_ids.map((id) => byId.get(id)).filter(Boolean) as EvidenceNode[];
  return (
    <div>
      <div className={cx("flex items-center gap-2 rounded-xl px-4 py-3 text-[14px]", data.evidence.verified ? "bg-risk-ok-soft text-risk-ok" : "bg-risk-banned-soft text-risk-banned")}>
        <BadgeCheck className="size-5" aria-hidden />
        <span className="font-medium">{data.evidence.verified ? "Re-checked just now: this path exists in the graph." : "This path could not be found again."}</span>
      </div>
      <p className="mt-4 text-[14px] text-ink-2">
        The claim carries a signed reference to the query that produced it. We ran that query again on the read-only graph
        {data.evidence.verified ? " and got the same path back." : ", but it did not return this path. Treat this claim as unconfirmed."}
      </p>
      <div className="mt-5"><PathChain nodes={ordered} /></div>
      <div className="mt-6">
        <CypherBlock cypher={data.evidence.cypher} params={data.evidence.params} meta={`${data.evidence.query_name} · ${ms(data.evidence.ms)} in the engine${took ? ` · ${ms(took)} round trip` : ""}`} />
      </div>
      {judge && <p className="mt-3 break-all font-mono text-[11px] text-ink-3">claim_id {claimId.slice(0, 64)}…</p>}
    </div>
  );
}

function GroundBody({ dutyId, judge }: { dutyId: string; judge: boolean }) {
  const [data, setData] = useState<DutyGroundingResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setData(null); setError(null);
    api.grounding(dutyId).then((d) => { if (live) setData(d); }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [dutyId]);
  if (error) return <ErrorNote message={error} />;
  if (!data) return <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-16" />)}</div>;
  const chain: EvidenceNode[] = [];
  const duty = data.nodes.find((n) => n.id === data.duty_id);
  if (duty) chain.push(duty);
  const contains = data.edges.filter((e) => e.type === "CONTAINS");
  const article = data.nodes.find((n) => contains.some((e) => e.from === n.id) && !contains.some((e) => e.to === n.id));
  if (article) chain.push(article);
  for (const p of data.paragraphs) { const node = data.nodes.find((n) => n.id === p.id); if (node && node.id !== article?.id) chain.push(node); }
  const penalty = data.nodes.find((n) => n.type === "Penalty");
  return (
    <div>
      <p className="text-[14px] text-ink-2">The duty is linked in the graph to the paragraph of the official text that creates it.</p>
      {data.paragraphs.map((p) => (
        <blockquote key={p.id} className="mt-4 rounded-2xl bg-card p-5 ring-1 ring-line">
          <div className="flex items-center justify-between gap-2 text-[12.5px] text-ink-3">
            <span className="font-mono">{p.reference}</span>
            {p.source_url && <a href={p.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-ink">Official text <ExternalLink className="size-3" aria-hidden /></a>}
          </div>
          <p className="mt-2 text-[15.5px] leading-relaxed">{p.wording}</p>
        </blockquote>
      ))}
      <div className="mt-6"><PathChain nodes={chain} /></div>
      {penalty && <p className="mt-4 rounded-xl bg-risk-high-soft px-4 py-3 text-[13.5px] text-risk-high">Ignoring it can be fined under {penalty.article}.</p>}
      {judge && data.steps.map((s, i) => <CypherBlock key={i} className="mt-5" cypher={s.cypher} params={s.params} meta={`${s.rows} rows · ${ms(s.ms)}`} />)}
    </div>
  );
}

export default function Drawer({ request, judge, onClose }: { request: DrawerRequest | null; judge: boolean; onClose: () => void }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  if (!mounted) return null;
  // Portal to <body>: the page transition transforms <main>, which would trap position: fixed.
  return createPortal(
    <AnimatePresence>
      {request && (
        <Shell key="drawer" title={request.title} onClose={onClose}>
          {request.kind === "verify" ? <VerifyBody claimId={request.claimId} judge={judge} /> : <GroundBody dutyId={request.dutyId} judge={judge} />}
        </Shell>
      )}
    </AnimatePresence>,
    document.body,
  );
}
