"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Check, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { api } from "@/lib/api";
import { ms } from "@/lib/format";
import type { DutyGroundingResponse, EvidenceEdge, VerifyResponse } from "@/lib/types";
import VerdictPath from "./result/VerdictPath";
import { CypherBlock, ErrorNote, Skeleton, cx } from "./ui";

export type DrawerRequest =
  /** `edges`: the result's own relationships, used when the re-check returns only the path's nodes. */
  | { kind: "verify"; claimId: string; title: string; edges?: EvidenceEdge[] }
  | { kind: "ground"; dutyId: string; title: string };

function Shell({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      // Keep keyboard focus inside the open drawer.
      if (e.key === "Tab" && ref.current) {
        const items = ref.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled]), [tabindex]:not([tabindex='-1'])");
        if (!items.length) return;
        const first = items[0], last = items[items.length - 1];
        if (e.shiftKey && (document.activeElement === first || document.activeElement === ref.current)) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("keydown", onKey); before?.focus?.(); };
  }, [onClose]);
  return (
    <>
      <motion.div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} aria-hidden />
      <motion.div
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-title"
        initial={reduce ? { opacity: 0 } : { x: "100%" }} animate={reduce ? { opacity: 1 } : { x: 0 }} exit={reduce ? { opacity: 0 } : { x: "100%" }}
        transition={{ type: "tween", duration: 0.24, ease: [0.2, 0.7, 0.2, 1] }}
        className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col overflow-y-auto border-l border-line bg-[#0b0f1a] shadow-[0_24px_80px_-20px_rgba(0,0,0,0.8)] focus:outline-none"
      >
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-line bg-paper px-6 py-4">
          <h2 id="drawer-title" className="display min-w-0 text-[20px] font-semibold leading-snug">{title}</h2>
          <button onClick={onClose} className="-mr-3 shrink-0 rounded-control p-3 text-ink-2 hover:bg-line-2 hover:text-ink" aria-label="Close"><X className="size-5" aria-hidden /></button>
        </div>
        <div className="px-6 pb-10 pt-6">{children}</div>
      </motion.div>
    </>
  );
}

function Loading() {
  return <div className="space-y-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className={cx("h-12", i % 2 === 1 && "w-4/5")} />)}</div>;
}

function VerifyBody({ claimId, judge, known }: { claimId: string; judge: boolean; known?: EvidenceEdge[] }) {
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
  if (!data) return <Loading />;
  const ok = data.evidence.verified;
  const ids = new Set(data.path.nodes.map((n) => n.id));
  const order = data.evidence.path_node_ids;
  // Prefer the relationships the engine returned; otherwise those of the result; otherwise the stored order.
  const edges = data.path.edges.length ? data.path.edges
    : known?.filter((e) => ids.has(e.from) && ids.has(e.to)).length ? known.filter((e) => ids.has(e.from) && ids.has(e.to))
    : order.slice(1).map((id, i) => ({ from: order[i], to: id, type: "" }));
  return (
    <div>
      <p className={cx("flex items-start gap-2.5 border-l-2 pl-3 text-[15.5px] font-medium", ok ? "border-risk-ok text-ink" : "border-risk-banned text-risk-banned")} role="status">
        {ok && <Check className="mt-0.5 size-4 shrink-0 text-risk-ok" aria-hidden />}
        {ok ? "Re-checked just now: this path exists in the graph." : "This path could not be found again. Treat this claim as unconfirmed."}
      </p>
      <p className="mt-3 text-[14.5px] leading-relaxed text-ink-2">
        The claim carries a signed reference to the query that produced it. ActPath ran that query again on the read-only graph
        {ok ? " and got the same path back." : ", but it did not return this path."}
      </p>
      <div className="mt-8">
        <VerdictPath vertical nodes={data.path.nodes} edges={edges} order={order} judge={judge} ariaLabel="The path that was re-checked" />
      </div>
      <CypherBlock className="mt-8" cypher={data.evidence.cypher} params={data.evidence.params}
        meta={`${data.evidence.query_name}, ${ms(data.evidence.ms)} in the engine${took ? `, ${ms(took)} round trip` : ""}`} />
      {judge && <p className="mt-3 break-all font-mono text-[11.5px] text-ink-3">claim_id {claimId.slice(0, 64)}…</p>}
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
  if (!data) return <Loading />;
  const penalty = data.nodes.find((n) => n.type === "Penalty");
  const order = [data.duty_id, ...data.paragraphs.map((p) => p.id)];
  return (
    <div>
      {data.paragraphs.map((p) => (
        <figure key={p.id} className="mb-8">
          <figcaption className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <span className="cite text-[15px] font-semibold text-ink">{p.reference}</span>
            {p.source_url && <a href={p.source_url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center text-[13.5px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink sm:min-h-0">Official text on EUR-Lex</a>}
          </figcaption>
          <blockquote className="display mt-3 max-w-[68ch] border-l-[3px] border-gold pl-4 text-[17px] font-normal leading-[1.6] text-ink">
            {p.wording}
          </blockquote>
        </figure>
      ))}
      {penalty && (
        <p className="mb-8 border-l-2 border-risk-high pl-3 text-[14.5px] text-ink-2">
          Not doing this can lead to a fine under <span className="cite font-semibold text-risk-high">{penalty.article}</span>.
        </p>
      )}
      <h3 className="mb-5 text-[14px] font-semibold text-ink">Where it sits in the graph</h3>
      <VerdictPath vertical nodes={data.nodes} edges={data.edges} order={order} judge={judge} ariaLabel="How this duty connects to the official text" />
      {judge && data.steps.map((s, i) => (
        <CypherBlock key={i} className="mt-6" cypher={s.cypher} params={s.params} meta={`${s.rows} ${s.rows === 1 ? "row" : "rows"} in ${ms(s.ms)}`} />
      ))}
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
          {request.kind === "verify" ? <VerifyBody claimId={request.claimId} judge={judge} known={request.edges} /> : <GroundBody dutyId={request.dutyId} judge={judge} />}
        </Shell>
      )}
    </AnimatePresence>,
    document.body,
  );
}
