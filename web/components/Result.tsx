"use client";

import { AnimatePresence, LayoutGroup, motion, useReducedMotion } from "framer-motion";
import { BadgeCheck, CalendarClock, ChevronDown, ListChecks, Network, Route, ExternalLink, FileText, History } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { countdownLabel, daysBetween, formatDate, todayIso } from "@/lib/format";
import type { AuditProfilePayload, DemoItem, DutyPayload, LawChangeResponse, ScreenResponse, TimelineResponse } from "@/lib/types";
import type { Subject } from "./App";
import Drawer, { type DrawerRequest } from "./Drawer";
import EvidenceGraph from "./EvidenceGraph";
import { AgentPanel, Capabilities, QueryList, Results, StorePanel } from "./Judge";
import WhatIf from "./WhatIf";
import VerdictPath from "./result/VerdictPath";
import { Button, CypherBlock, ErrorNote, Pill, Skeleton, Tabs, cx, verdictStyle, type TabItem } from "./ui";

const OPTION_LABEL: Record<string, string> = {
  provider: "We built it or sell it (provider)", deployer: "We use someone else's AI (deployer)", yes: "Yes", no: "No",
};

function TextButton({ children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...props} className="rounded-md px-2 py-1 font-medium text-ink-2 hover:bg-line-2 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40">
      {children}
    </button>
  );
}

function VerifiedBadge({ verified, onClick, label = "Verified" }: { verified: boolean; onClick: () => void; label?: string }) {
  return (
    <button onClick={onClick} disabled={!verified} className="inline-flex items-center gap-1 rounded-full bg-risk-ok-soft px-2.5 py-1 text-[12.5px] font-medium text-risk-ok ring-1 ring-risk-ok/20 hover:ring-risk-ok/60 disabled:opacity-50" title="Re-run the Cypher that proves this">
      <BadgeCheck className="size-3.5" aria-hidden /> {label}
    </button>
  );
}

function Section({ id, title, lead, children, aside }: { id: string; title: string; lead?: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="print-break">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="max-w-2xl">
          <h2 id={id} className="display text-[26px] font-semibold">{title}</h2>
          {lead && <p className="mt-1 text-[15px] text-ink-2">{lead}</p>}
        </div>
        {aside}
      </div>
      <div className="mt-5">{children}</div>
    </section>
  );
}

/** The signature control: move through the law's calendar and watch duties switch on. */
function TimeTravel({ dates, value, onChange, total, active, loading }: {
  dates: string[]; value: string; onChange: (d: string) => void; total: number; active: number; loading: boolean;
}) {
  const today = todayIso();
  const stops = dates.length ? dates : [today];
  const index = Math.max(0, stops.indexOf(value));
  const custom = !stops.includes(value);
  // Remember the previous count so a date change can say how many duties switched on or off.
  const [previous, setPrevious] = useState(active);
  const [delta, setDelta] = useState(0);
  useEffect(() => {
    if (loading) return;
    setDelta(active - previous);
    setPrevious(active);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, loading]);
  return (
    <div className="rounded-3xl bg-ink p-5 text-white sm:p-8">
      <div className="flex flex-wrap items-end justify-between gap-3 sm:gap-4">
        <div>
          <div className="flex items-center gap-2 text-[13px] text-white/60"><History className="size-4" aria-hidden /> Time travel</div>
          <div className="display mt-1 text-[22px] font-semibold leading-tight sm:text-[34px]" aria-live="polite">
            <span className="tabular-nums text-gold">{active}</span> of {total} duties apply on {formatDate(value, true)}
            <AnimatePresence>
              {delta !== 0 && (
                <motion.span key={`${value}-${delta}`} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                  className={cx("ml-3 inline-block rounded-full px-2.5 py-0.5 align-middle font-sans text-[14px] font-semibold", delta > 0 ? "bg-gold text-ink" : "bg-white/15 text-white")}>
                  {delta > 0 ? `+${delta} switch on` : `${delta} switch off`}
                </motion.span>
              )}
            </AnimatePresence>
          </div>
        </div>
        <label className="hidden items-center gap-2 text-[13px] text-white/70 sm:flex">
          Any date
          <input type="date" value={value} min="2024-08-01" max="2031-12-31" onChange={(e) => e.target.value && onChange(e.target.value)} className="rounded-lg bg-white/10 px-2 py-1 text-white [color-scheme:dark]" />
        </label>
      </div>
      <div className="relative mt-5 px-2 sm:mt-8" role="radiogroup" aria-label="Pick a date">
        <div className="absolute left-2 right-2 top-[9px] h-[3px] rounded-full bg-white/15" aria-hidden />
        <motion.div className="absolute left-2 top-[9px] h-[3px] rounded-full bg-gold" aria-hidden
          animate={{ width: custom ? "0%" : `calc(${stops.length > 1 ? (index / (stops.length - 1)) * 100 : 0}% - ${index === stops.length - 1 ? 16 : 0}px)` }} transition={{ type: "spring", damping: 26, stiffness: 200 }} />
        <div className="relative flex justify-between">
          {stops.map((d, i) => {
            const on = d === value;
            const passed = !custom && i <= index;
            return (
              <button key={d} role="radio" aria-checked={on} onClick={() => onChange(d)} className="group flex w-16 flex-col items-center gap-2 sm:w-24">
                <span className={cx("grid size-[21px] place-items-center rounded-full ring-4 ring-ink transition-colors", passed ? "bg-gold" : "bg-white/25 group-hover:bg-white/50")}>
                  {on && <span className="size-2 rounded-full bg-ink" />}
                </span>
                <span className={cx("text-center text-[11.5px] leading-tight sm:text-[12.5px]", on ? "font-semibold text-white" : "text-white/60")}>
                  {d === today ? "Today" : formatDate(d)}
                </span>
              </button>
            );
          })}
        </div>
      </div>
      {loading && <div className="mt-4 h-0.5 overflow-hidden rounded bg-white/10"><div className="h-full w-1/3 animate-[pulse_1s_ease-in-out_infinite] bg-gold" /></div>}
    </div>
  );
}

function DutyRow({ duty, asOf, onVerify, onGround }: { duty: DutyPayload; asOf: string; onVerify: () => void; onGround: () => void }) {
  const reduce = useReducedMotion();
  const [open, setOpen] = useState(false);
  const live = duty.in_force_on_as_of;
  const days = duty.applies_from ? daysBetween(asOf, duty.applies_from) : null;
  const moved = duty.original_applies_from && duty.original_applies_from !== duty.applies_from;
  return (
    <motion.li layout={!reduce} initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: live ? 1 : 0.6, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}
      className={cx("rounded-xl bg-card ring-1 transition-shadow", live ? "ring-line" : "ring-line-2", open && "shadow-[0_10px_24px_-18px_rgba(22,33,59,0.5)]")}>
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center gap-3 px-4 py-3 text-left">
        <span className={cx("size-2 shrink-0 rounded-full", live ? "bg-gold" : "bg-line")} aria-hidden />
        <span className="min-w-0 flex-1 truncate text-[15px] font-medium">{duty.plain_title}</span>
        <span className="hidden shrink-0 font-mono text-[11.5px] text-ink-3 sm:inline">{duty.article}</span>
        <span className="hidden shrink-0 sm:block">
          <Pill className={live ? "bg-gold-soft text-gold-ink" : "bg-line-2 text-ink-2"}>
            <CalendarClock className="size-3.5" aria-hidden />{live ? "Applies" : countdownLabel(days)}
          </Pill>
        </span>
        <ChevronDown className={cx("size-4 shrink-0 text-ink-3 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="px-4 pb-4 pl-9">
              <p className="text-[14px] leading-relaxed text-ink-2">{duty.plain_summary}</p>
              <div className="mt-3 flex flex-wrap items-center gap-2 text-[13px]">
                {duty.eurlex_url ? (
                  <a href={duty.eurlex_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-full bg-paper px-2.5 py-1 font-mono text-[12px] ring-1 ring-line hover:ring-ink-3">
                    {duty.article} <ExternalLink className="size-3" aria-hidden />
                  </a>
                ) : <span className="font-mono text-[12px] text-ink-3">{duty.article}</span>}
                <button onClick={onGround} className="inline-flex items-center gap-1 rounded-full bg-paper px-2.5 py-1 text-[12.5px] ring-1 ring-line hover:ring-ink-3"><FileText className="size-3.5" aria-hidden /> Exact wording</button>
                <VerifiedBadge verified={duty.verified} onClick={onVerify} />
                <span className="ml-auto text-[12.5px] text-ink-3">
                  From {formatDate(duty.applies_from)}
                  {moved && <> · <span className="line-through">{formatDate(duty.original_applies_from)}</span></>}
                </span>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.li>
  );
}

function LawChangePanel({ dutyIds, currentDate, judge }: { dutyIds: string[]; currentDate?: string; judge: boolean }) {
  const [data, setData] = useState<LawChangeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = dutyIds.join(",");
  useEffect(() => {
    let live = true;
    setData(null); setError(null);
    // The screen result names the date that moved, so an Annex I product gets the Annex I schedule.
    api.lawChange(key ? key.split(",") : [], currentDate)
      .then((d) => { if (live) setData(d); })
      .catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [key, currentDate]);
  if (error) return <ErrorNote message={error} />;
  if (!data) return <Skeleton className="h-40" />;
  const mine = data.affected_duties.filter((d) => d.in_your_result);
  return (
    <div className="rounded-3xl bg-card p-6 ring-1 ring-line sm:p-8">
      <div className="grid grid-cols-1 gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <div className="text-[13px] text-ink-3">{data.amending_act}</div>
          <div className="mt-2 flex items-center gap-3">
            <div className="rounded-xl bg-paper px-3 py-2 ring-1 ring-line">
              <div className="text-[11.5px] text-ink-3">Before</div>
              <div className="font-medium line-through decoration-risk-banned/60">{formatDate(data.original_date)}</div>
            </div>
            <span className="h-[2px] w-8 bg-gold" aria-hidden />
            <div className="rounded-xl bg-gold-soft px-3 py-2 ring-1 ring-gold/40">
              <div className="text-[11.5px] text-gold-ink">Now</div>
              <div className="font-semibold">{formatDate(data.current_date)}</div>
            </div>
          </div>
          <p className="mt-4 text-[15px] font-medium">{mine.length ? `${mine.length} of your duties moved` : `${data.affected_duties.length} duties moved`}</p>
          {judge && (
            <p className="mt-2 text-[13.5px] leading-relaxed text-ink-2">
              Both date nodes stay in the graph, linked by SUPERSEDED_BY, so ActPath answers for either version of the law. {data.affected_duties.length} duties hang off that date.
            </p>
          )}
          <p className="mt-3 text-[12px] text-ink-3">{data.current_source}</p>
        </div>
        <ul className="space-y-1.5">
          {(mine.length ? mine : data.affected_duties).slice(0, 9).map((d) => (
            <li key={d.id} className={cx("flex items-center gap-3 rounded-xl px-3 py-2 text-[13.5px]", d.in_your_result ? "bg-gold-soft ring-1 ring-gold/40" : "bg-paper")}>
              <span className={cx("size-1.5 rounded-full", d.in_your_result ? "bg-gold" : "bg-line")} aria-hidden />
              <span className="flex-1">{d.plain_title}</span>
              <span className="font-mono text-[11.5px] text-ink-3">{d.article}</span>
            </li>
          ))}
          {(mine.length ? mine : data.affected_duties).length > 9 && <li className="px-3 text-[12.5px] text-ink-3">and {(mine.length ? mine : data.affected_duties).length - 9} more</li>}
        </ul>
      </div>
      {judge && <CypherBlock className="mt-6" cypher={data.path_cypher} params={data.steps[0]?.params} meta={`law change · ${data.steps[0]?.rows} row · ${data.steps[0]?.ms.toFixed(1)} ms`} />}
    </div>
  );
}

export default function Result({ judge, subject, onRestart, onSubject }: {
  judge: boolean; subject: Subject; onRestart: () => void; onSubject: (s: Subject) => void;
}) {
  const [screen, setScreen] = useState<ScreenResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [asOf, setAsOf] = useState(todayIso());
  const [travelling, setTravelling] = useState(false);
  const [drawer, setDrawer] = useState<DrawerRequest | null>(null);
  const [demo, setDemo] = useState<DemoItem | null>(null);
  const [graphView, setGraphView] = useState<"path" | "chain" | "full">("path");
  const [checklistBusy, setChecklistBusy] = useState(false);
  type Tab = "duties" | "law" | "whatif" | "graph" | "hood";
  const [tab, setTab] = useState<Tab>("duties");

  // Only the newest request may update the screen: fast clicks through dates must not leave an older answer on top.
  const latest = useRef(0);
  const load = useCallback(async (date?: string) => {
    const ticket = ++latest.current;
    setError(null);
    try {
      const result = await api.screen(subject.input, date);
      if (ticket === latest.current) setScreen(result);
    } catch (e) { if (ticket === latest.current) setError(e instanceof Error ? e.message : "The screening failed."); }
    return ticket === latest.current;
  }, [subject.input]);

  useEffect(() => {
    setScreen(null); setAsOf(todayIso());
    void load();
    api.timeline(subject.input).then(setTimeline).catch(() => setTimeline(null));
    if (subject.demoId) api.demos().then((d) => setDemo(d.demos.find((x) => x.id === subject.demoId) ?? null)).catch(() => undefined);
  }, [subject, load]);

  const travel = async (date: string) => {
    setAsOf(date); setTravelling(true);
    if (await load(date === todayIso() ? undefined : date)) setTravelling(false);
  };

  const answer = async (value: string) => {
    if (!screen?.needs_more_fact) return;
    const base: AuditProfilePayload = "profile" in subject.input ? subject.input.profile : ((demo?.profile ?? {}) as AuditProfilePayload);
    const fact = screen.needs_more_fact.missing_fact;
    const patch: Partial<AuditProfilePayload> = fact === "role" ? { role: value as "provider" | "deployer", role_unclear: false } : fact === "human_final_decision" ? { human_final_decision: value === "yes" } : {};
    if (fact === "annex_iii_area") { onRestart(); return; }
    onSubject({ ...subject, input: { profile: { ...base, ...patch } }, demoId: undefined, name: subject.name || demo?.title || "", description: subject.description || demo?.description || "" });
  };

  const downloadChecklist = async () => {
    setChecklistBusy(true);
    try {
      const text = await api.checklist(subject.input);
      const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
      const a = document.createElement("a"); a.href = url; a.download = "actpath-checklist.md"; a.click(); URL.revokeObjectURL(url);
    } catch (e) { setError(e instanceof Error ? e.message : "The checklist could not be created."); }
    finally { setChecklistBusy(false); }
  };

  const name = subject.name || demo?.title || "Your AI system";
  const description = subject.description || demo?.description || "";
  const verdict = screen?.verdict;
  const style = verdictStyle(verdict?.label);
  const dates = useMemo(() => {
    const set = new Set(timeline?.dates.map((d) => d.date) ?? []);
    set.add(todayIso());
    return [...set].filter((d) => d >= todayIso() || d === todayIso()).sort().slice(0, 5);
  }, [timeline]);
  const duties = screen?.duties ?? [];
  const active = duties.filter((d) => d.in_force_on_as_of).length;
  const groups = screen?.duties_by_deadline ?? [];
  const dutyById = new Map(duties.map((d) => [d.id, d]));
  const profiles = "profile" in subject.input ? Boolean(subject.input.profile.profiles_natural_persons) : Boolean((demo?.profile as Record<string, unknown> | undefined)?.profiles_natural_persons);
  const graph = (() => {
    if (!screen) return undefined;
    if (graphView === "full") return screen.evidence_graph.full;
    if (graphView === "chain") return screen.evidence_graph.main_chain;
    // The verdict's own proof: only the nodes on its verified path and the relationships between them.
    const ids = new Set(verdict?.evidence?.path_node_ids ?? []);
    const full = screen.evidence_graph.full;
    const nodes = full.nodes.filter((n) => ids.has(n.id));
    return nodes.length ? { nodes, edges: full.edges.filter((e) => ids.has(e.from) && ids.has(e.to)) } : screen.evidence_graph.main_chain;
  })();
  const omnibus = screen?.omnibus_changes ?? [];
  const tabs: TabItem<Tab>[] = [
    { id: "duties", label: "Duties", count: duties.length },
    ...(omnibus.length > 0 ? [{ id: "law" as Tab, label: "Law change" }] : []),
    { id: "whatif", label: "What if" },
    { id: "graph", label: "Graph" },
    ...(judge ? [{ id: "hood" as Tab, label: "Under the hood" }] : []),
  ];

  const upcoming = groups.filter((g) => g.status === "upcoming" && g.date);
  const nowCount = groups.filter((g) => g.status === "in_force").reduce((n, g) => n + g.duty_ids.length, 0);
  const summary = (() => {
    if (!duties.length) return "No duties were found for these facts.";
    const parts = [
      ...(nowCount ? [`${nowCount} ${nowCount === 1 ? "applies" : "apply"} now`] : []),
      ...upcoming.map((g) => `${g.duty_ids.length} from ${formatDate(g.date, true)}`),
    ];
    const list = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : parts[0] ?? "";
    return `${duties.length} ${duties.length === 1 ? "duty" : "duties"} for you${list ? `: ${list}` : ""}.`;
  })();
  const pathPart = (() => {
    if (!screen || !verdict?.evidence) return null;
    const ids = new Set(verdict.evidence.path_node_ids);
    const full = screen.evidence_graph.full;
    return { nodes: full.nodes.filter((n) => ids.has(n.id)), edges: full.edges.filter((e) => ids.has(e.from) && ids.has(e.to)) };
  })();

  return (
    <div className="mx-auto max-w-6xl px-5 pt-8 sm:px-8 sm:pt-12">
      <section aria-labelledby="verdict-title">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
          <div className="min-w-0 max-w-2xl">
            <p className="text-[15px] font-medium text-ink">{name}</p>
            {description && <p className="mt-0.5 line-clamp-2 text-[14px] text-ink-3" title={description}>{description}</p>}
          </div>
          <div className="no-print -ml-2 flex shrink-0 items-center gap-1 text-[14px] sm:ml-0 sm:-mr-2">
            <TextButton onClick={downloadChecklist} disabled={!verdict || checklistBusy}>Checklist</TextButton>
            <TextButton onClick={() => window.print()} disabled={!verdict}>Save as PDF</TextButton>
            <TextButton onClick={onRestart}>New check</TextButton>
          </div>
        </div>

        {error && <div className="mt-8"><ErrorNote message={error} onRetry={() => void load()} /></div>}
        {!screen && !error && (
          <div className="mt-10 space-y-4" aria-label="Loading the result">
            <Skeleton className="h-16 w-72" /><Skeleton className="h-5 w-[min(100%,36rem)]" /><Skeleton className="mt-10 h-28" />
          </div>
        )}

        {screen?.needs_more_fact && (
          <div className="mt-10 max-w-2xl">
            <p className="text-[14px] text-ink-3">One more fact decides the result</p>
            <h1 id="verdict-title" className="display mt-2 text-[28px] font-semibold leading-tight sm:text-[34px]">{screen.needs_more_fact.question}</h1>
            <div className="mt-6 divide-y divide-line border-y border-line">
              {screen.needs_more_fact.options.map((o) => (
                <button key={o} onClick={() => void answer(o)}
                  className="block w-full px-1 py-4 text-left text-[17px] font-medium transition-colors hover:bg-card hover:px-3 focus-visible:px-3">
                  {OPTION_LABEL[o] ?? o.charAt(0).toUpperCase() + o.slice(1)}
                </button>
              ))}
            </div>
          </div>
        )}

        {verdict && (
          <>
            <div className="mt-8 sm:mt-10">
              <h1 id="verdict-title" className={cx("display text-[52px] font-semibold leading-[0.95] tracking-[-0.03em] sm:text-[80px]", style.fg)}>
                {style.word}
              </h1>
              <p className="mt-4 max-w-3xl text-[18px] font-medium leading-snug text-ink sm:text-[20px]">{verdict.plain_label}</p>
              <p className="mt-2 max-w-2xl text-[16px] leading-relaxed text-ink-2">{verdict.why} {summary}</p>
              {judge && (
                <button onClick={() => setTab("hood")} className="no-print mt-3 text-[14px] font-medium text-ink underline decoration-gold decoration-2 underline-offset-4 hover:decoration-ink">
                  See the {screen.provenance.query_count} Cypher queries behind this answer
                </button>
              )}
            </div>

            {pathPart && pathPart.nodes.length > 0 && (
              <div className="mt-10 border-t border-line pt-6 sm:mt-12">
                <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
                  <h2 className="text-[15px] font-semibold text-ink">The path through the Act</h2>
                  <p className="text-[13.5px] text-ink-3">
                    {verdict.verified ? "Each step is a relationship stored in the legal graph." : "This path could not be confirmed in the graph."}{" "}
                    <button onClick={() => verdict.evidence && setDrawer({ kind: "verify", claimId: verdict.evidence.claim_id, title: `Why: ${style.word}` })}
                      className="no-print font-medium text-ink underline decoration-line underline-offset-4 hover:decoration-ink">
                      Re-check it
                    </button>
                  </p>
                </div>
                <VerdictPath nodes={pathPart.nodes} edges={pathPart.edges} order={verdict.evidence?.path_node_ids} label={verdict.label} judge={judge} />
              </div>
            )}
          </>
        )}
      </section>

      {verdict && screen && (
        <>
          <div className="no-print sticky top-16 z-20 -mx-5 mt-14 bg-paper px-5 pt-2 sm:-mx-8 sm:px-8">
            <Tabs variant="bar" group="result" label="Result sections" items={tabs} value={tab} onChange={setTab} />
          </div>

          <div id="panel-duties" role="tabpanel" className={cx("mt-8", tab === "duties" ? "" : "hidden print:block")}>
            <TimeTravel dates={dates} value={asOf} onChange={(d) => void travel(d)} total={duties.length} active={active} loading={travelling} />
            <LayoutGroup>
              <div className="mt-8 space-y-6">
                {groups.map((group) => (
                  <div key={group.date ?? "none"}>
                    <div className="flex items-baseline justify-between gap-3 border-b border-line pb-2">
                      <h3 className="text-[15px] font-semibold">{group.date ? formatDate(group.date, true) : "No fixed date"}</h3>
                      <span className="text-[13px] text-ink-3">{group.heading}</span>
                    </div>
                    <ul className="mt-3 space-y-1.5">
                      <AnimatePresence>
                        {group.duty_ids.map((id) => dutyById.get(id)).filter(Boolean).map((duty) => (
                          <DutyRow key={duty!.id} duty={duty!} asOf={asOf}
                            onVerify={() => duty!.evidence && setDrawer({ kind: "verify", claimId: duty!.evidence.claim_id, title: duty!.plain_title })}
                            onGround={() => setDrawer({ kind: "ground", dutyId: duty!.id, title: duty!.plain_title })} />
                        ))}
                      </AnimatePresence>
                    </ul>
                  </div>
                ))}
              </div>
            </LayoutGroup>
          </div>

          {omnibus.length > 0 && (
            <div id="panel-law" role="tabpanel" className={cx("mt-8", tab === "law" ? "" : "hidden print:block")}>
              <LawChangePanel dutyIds={duties.map((d) => d.id)} currentDate={omnibus[0]?.current_date ?? undefined} judge={judge} />
            </div>
          )}

          <div id="panel-whatif" role="tabpanel" className={cx("mt-8", tab === "whatif" ? "" : "hidden")}>
            {profiles ? (
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-3xl bg-card p-6 ring-1 ring-line">
                <p className="text-[16px] font-medium">See one fact flip the verdict</p>
                <Button variant="secondary" onClick={() => onSubject({ input: { demo_id: "cv-formatting-tool" }, name: "", description: "", demoId: "cv-formatting-tool" })}>Open the what-if demo</Button>
              </div>
            ) : (
              <WhatIf input={subject.input} currentlyProfiles={profiles} asOf={asOf === todayIso() ? undefined : asOf} judge={judge} />
            )}
          </div>

          {tab === "graph" && (
            <div id="panel-graph" role="tabpanel" className="mt-8 no-print">
              <Tabs className="mb-4" group="graph" label="Graph view" value={graphView} onChange={setGraphView}
                items={[{ id: "path", label: "Verdict path", icon: Route }, { id: "chain", label: "With duties", icon: ListChecks }, { id: "full", label: "Full graph", icon: Network }]} />
              {graph && <EvidenceGraph key={graphView} nodes={graph.nodes} edges={graph.edges} asOf={asOf} highlightIds={verdict.evidence?.path_node_ids} height={graphView === "full" ? 640 : graphView === "path" ? 400 : 480} label="Evidence graph for this result" />}
            </div>
          )}

          {judge && tab === "hood" && (
            <div id="panel-hood" role="tabpanel" className="mt-8 space-y-14">
              <Section id="how-computed" title="How this answer was computed" lead="Every step is a read-only Cypher query on the embedded store.">
                <QueryList provenance={screen.provenance} />
              </Section>
              <Section id="store-title" title="The Relate store"><StorePanel /></Section>
              <Section id="cap-title" title="Relate capabilities used"><Capabilities /></Section>
              <Section id="res-title" title="Measured results"><Results /></Section>
              <Section id="mcp-title" title="Ask the graph with an agent (MCP)"><AgentPanel /></Section>
            </div>
          )}
        </>
      )}
      <Drawer request={drawer} judge={judge} onClose={() => setDrawer(null)} />
    </div>
  );
}
