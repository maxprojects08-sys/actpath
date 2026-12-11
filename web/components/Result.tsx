"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/format";
import type { AuditProfilePayload, DemoItem, ScreenResponse, TimelineResponse } from "@/lib/types";
import type { Subject } from "./App";
import Drawer, { type DrawerRequest } from "./Drawer";
import EvidenceGraph from "./EvidenceGraph";
import { AgentPanel, Capabilities, QueryList, Results, StorePanel } from "./Judge";
import WhatIf from "./WhatIf";
import Coverage from "./judge/Coverage";
import ExhaustiveParity from "./judge/ExhaustiveParity";
import LlmBaseline from "./judge/LlmBaseline";
import WhatIfTransaction from "./judge/WhatIfTransaction";
import PathSummary from "./result/Overview";
import Loader from "./result/Loader";
import { DutyList, VerdictHero } from "./result/Verdict";
import DutyDetail from "./result/DutyDetail";
import YourWords from "./result/YourWords";
import Checking, { midSentence } from "./result/Checking";
import { EASE } from "./result/look";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { linkUnderstood } from "./result/understood";
import { DutyLedger, TimeRail } from "./result/Duties";
import LawChange from "./result/LawChange";
import { ErrorNote, Tabs, cx, verdictStyle } from "./ui";

const OPTION_LABEL: Record<string, string> = {
  provider: "We built it or sell it (provider)", deployer: "We use someone else's AI (deployer)", yes: "Yes", no: "No",
};

function TextButton({ children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...props} className="inline-flex min-h-11 items-center rounded-md px-2 py-1 font-medium sm:min-h-0 text-ink-2 hover:bg-line-2 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40">
      {children}
    </button>
  );
}

function Section({ id, title, lead, children, aside }: { id: string; title: string; lead?: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="print-break glass min-w-0 rounded-[24px] p-6 sm:p-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="max-w-2xl">
          <h2 id={id} className="display text-[24px] leading-tight text-ink sm:text-[28px]">{title}</h2>
          {lead && <p className="mt-2 text-[16px] text-ink-2">{lead}</p>}
        </div>
        {aside}
      </div>
      <div className="mt-5">{children}</div>
    </section>
  );
}

export default function Result({ judge, subject, onRestart, onSubject, page, onPage, onExplore }: {
  judge: boolean; subject: Subject; onRestart: () => void; onSubject: (s: Subject) => void;
  /** Opens the Act explorer from the result's "Explore the Act" button. */
  onExplore?: () => void;
  /** Which page to show: the full result, or What-if on its own (the header's What-if). Optional: without it the
   *  result follows ?tab=whatif and the "actpath:tab" event itself. */
  page?: "result" | "whatif"; onPage?: (p: "result" | "whatif") => void;
}) {
  const [screen, setScreen] = useState<ScreenResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [asOf, setAsOf] = useState(todayIso());
  const [travelling, setTravelling] = useState(false);
  const [drawer, setDrawer] = useState<DrawerRequest | null>(null);
  const [demo, setDemo] = useState<DemoItem | null>(null);
  const [graphView, setGraphView] = useState<"path" | "chain" | "full">("chain");
  const [checklistBusy, setChecklistBusy] = useState(false);
  // The detail sections behind the "go deeper" buttons. None is open at first: the first view is the verdict and the duties.
  type Tab = "none" | "duties" | "law" | "whatif" | "graph" | "hood";
  const [tab, setTab] = useState<Tab>("none");
  const sections = useRef<HTMLDivElement>(null);
  const [ownPage, setOwnPage] = useState<"result" | "whatif">("result");
  const whatifPage = (page ?? ownPage) === "whatif";
  // Leaving the What-if page: the app is told (prop, or the "actpath:view" event for the header), the URL drops ?tab=.
  const leaveWhatIf = () => {
    const url = new URL(window.location.href);
    url.searchParams.delete("tab");
    window.history.replaceState(window.history.state, "", url);
    if (onPage) onPage("result");
    else { setOwnPage("result"); window.dispatchEvent(new CustomEvent("actpath:view", { detail: "result" })); }
    window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  const [pendingScroll, setPendingScroll] = useState(false);

  // The header's What-if view opens this screen on its What-if section: by ?tab= on arrival and by an
  // "actpath:tab" event while the result is already showing.
  useEffect(() => {
    const valid = (t: unknown): t is Tab => t === "duties" || t === "law" || t === "whatif" || t === "graph" || (t === "hood" && judge);
    // "whatif" opens What-if as its own page; any other section returns to the full result on that section.
    const select = (t: unknown) => {
      if (!valid(t)) return;
      setOpenDuty(null);
      if (t === "whatif") { setOwnPage("whatif"); return; }
      setOwnPage("result"); setTab(t); if (t !== "duties") setPendingScroll(true);
    };
    select(new URLSearchParams(window.location.search).get("tab"));
    const onTab = (e: Event) => select((e as CustomEvent).detail);
    window.addEventListener("actpath:tab", onTab);
    return () => window.removeEventListener("actpath:tab", onTab);
  }, [judge]);
  const chooseTab = (t: Tab) => {
    const next = t === tab ? "none" : t;
    setTab(next);
    const url = new URL(window.location.href);
    if (next === "none") url.searchParams.delete("tab"); else url.searchParams.set("tab", next);
    window.history.replaceState(window.history.state, "", url);
    if (next !== "none") setPendingScroll(true);
  };
  // What-if is its own page: the app is told (prop), or the result switches itself and tells the header.
  const openWhatIf = () => {
    const url = new URL(window.location.href);
    url.searchParams.set("tab", "whatif");
    window.history.replaceState(window.history.state, "", url);
    if (onPage) onPage("whatif");
    else { setOwnPage("whatif"); window.dispatchEvent(new CustomEvent("actpath:view", { detail: "whatif" })); }
  };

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

  // The loading sequence runs once per subject; coming back from a duty or a section does not replay the reveal.
  const [revealed, setRevealed] = useState(false);
  const [played, setPlayed] = useState(false);
  const reduce = useReducedMotion();
  useEffect(() => {
    setScreen(null); setAsOf(todayIso()); setRevealed(false); setPlayed(false);
    void load();
    api.timeline(subject.input).then(setTimeline).catch(() => setTimeline(null));
    if (subject.demoId) api.demos().then((d) => setDemo(d.demos.find((x) => x.id === subject.demoId) ?? null)).catch(() => undefined);
  }, [subject, load]);

  // Arriving on the What-if page skips the reveal: going back to the full result shows it straight away.
  useEffect(() => { if (whatifPage && screen) { setRevealed(true); setPlayed(true); } }, [whatifPage, screen]);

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

  const titled = subject.name || demo?.title || "";
  const description = subject.description || demo?.description || "";
  // What the description is about, in everyday words, when the wizard recognised a topic.
  const topic = subject.understood?.find((u) => u.kind === "topic")?.label;
  const verdict = screen?.verdict;
  const style = verdictStyle(verdict?.label);
  const duties = screen?.duties ?? [];
  // Stops on the time rail: today, then only the dates on which some of these duties start.
  // Dates from the Act's calendar that start none of them would be empty stops, so they are left out.
  const starts = useMemo(() => {
    const out: Record<string, number> = {};
    for (const d of screen?.duties ?? []) if (d.applies_from && d.applies_from > todayIso()) out[d.applies_from] = (out[d.applies_from] ?? 0) + 1;
    return out;
  }, [screen?.duties]);
  const [railStarts, setRailStarts] = useState<Record<string, number>>({});
  useEffect(() => { if (asOf === todayIso() && Object.keys(starts).length) setRailStarts(starts); }, [starts, asOf]);
  const dates = useMemo(() => {
    const set = new Set(timeline?.dates.map((d) => d.date).filter((d) => railStarts[d]) ?? []);
    for (const d of Object.keys(railStarts)) set.add(d);
    set.add(todayIso());
    return [...set].filter((d) => d >= todayIso()).sort().slice(0, 5);
  }, [timeline, railStarts]);
  const active = duties.filter((d) => d.in_force_on_as_of).length;
  const groups = screen?.duties_by_deadline ?? [];
  // The facts the what-if can flip, as they stand for this system.
  const baseFacts = useMemo(() => {
    const p = ("profile" in subject.input ? subject.input.profile : (demo?.profile ?? {})) as Record<string, unknown>;
    return Object.fromEntries(["profiles_natural_persons", "direct_human_interaction", "deployer_is_public_body", "generates_synthetic_content"].map((k) => [k, p[k] === true]));
  }, [subject.input, demo]);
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

  const pathPart = useMemo(() => {
    if (!screen || !verdict?.evidence) return null;
    const ids = new Set(verdict.evidence.path_node_ids);
    const full = screen.evidence_graph.full;
    return { nodes: full.nodes.filter((n) => ids.has(n.id)), edges: full.edges.filter((e) => ids.has(e.from) && ids.has(e.to)) };
  }, [screen, verdict]);

  // How the typed description drove the answer: its phrases, tied to the stations they produced.
  const sources = useMemo(
    () => (pathPart && subject.understood?.length && subject.description ? linkUnderstood(subject.description, subject.understood, pathPart.nodes) : []),
    [pathPart, subject.understood, subject.description],
  );
  const showWords = sources.some((s) => s.at || s.nodeId);
  const [hot, setHot] = useState<number | null>(null);

  // The duty open in the detail view, and the one last opened (it keeps the spectrum border in the list).
  const [openDuty, setOpenDuty] = useState<number | null>(null);
  // Bring the chosen section into view once the result is on screen.
  useEffect(() => {
    if (!pendingScroll || !screen || openDuty !== null || !sections.current) return;
    setPendingScroll(false);
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    requestAnimationFrame(() => sections.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" }));
  }, [pendingScroll, screen, openDuty]);
  const [lastDuty, setLastDuty] = useState<string | null>(null);
  const openDutyAt = (i: number) => {
    if (i < 0 || !duties[i]) return;
    setOpenDuty(i); setLastDuty(duties[i].id); setPlayed(true);
    window.scrollTo({ top: 0, behavior: "auto" });
  };
  useEffect(() => { setOpenDuty(null); setLastDuty(null); }, [subject]);
  const profileRole = "profile" in subject.input ? subject.input.profile.role : (demo?.profile as Record<string, unknown> | undefined)?.role;
  const roleLabel = typeof profileRole === "string" && profileRole ? profileRole : null;
  // "CV formatting tool, used by you": the system's name or topic and the role, for the what-if heading.
  const subjectLine = [demo?.title ?? (topic ? topic : subject.name && subject.name !== "Your AI system" ? subject.name : null),
    roleLabel === "deployer" ? "used by you" : roleLabel === "provider" ? "built by you" : null].filter(Boolean).join(", ") || undefined;

  // What-if as its own page (the header's What-if): only the switches and the before/after panel.
  if (whatifPage && !screen?.needs_more_fact) {
    return (
      <div className="mx-auto max-w-[1200px] px-5 pt-4 sm:px-8">
        <div className="no-print mb-6 flex flex-wrap items-center justify-between gap-3">
          <button onClick={leaveWhatIf} className="inline-flex min-h-11 items-center gap-2 rounded-full text-[16px] font-medium text-ink-2 hover:text-ink">
            <span aria-hidden>&larr;</span> {verdict ? `Full result: ${style.word}` : "Full result"}
          </button>
          <TextButton onClick={onRestart}>New check</TextButton>
        </div>
        {error && <ErrorNote message={error} onRetry={() => void load()} />}
        {!screen && !error && <Checking subject={topic ?? (titled || undefined)} description={description || undefined} />}
        {verdict && screen && (
          <WhatIf page input={subject.input} current={screen} baseFacts={baseFacts} subjectLine={subjectLine} asOf={asOf === todayIso() ? undefined : asOf} judge={judge} />
        )}
        {judge && verdict && screen && <div className="mt-12"><WhatIfTransaction /></div>}
      </div>
    );
  }

  // The line above the verdict: what was checked, in a few words.
  const context = topic ? <>You described <span className="font-semibold text-ink-2">{midSentence(topic)}</span></>
    : titled && titled !== "Your AI system" ? <span className="font-semibold text-ink-2">{titled}</span>
    : description ? <span className="line-clamp-1" title={description}>&ldquo;{description}&rdquo;</span> : null;
  const toDuties = () => {
    const reduceNow = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById("duties")?.scrollIntoView({ behavior: reduceNow ? "auto" : "smooth", block: "start" });
  };
  // The ways to go deeper, after the duties. Sections open below; What-if and Explore are their own pages.
  const deeper: { id: string; label: string; onClick: () => void; panel?: Tab; busy?: boolean }[] = [
    { id: "graph", label: "See the graph path", panel: "graph", onClick: () => chooseTab("graph") },
    { id: "whatif", label: "What if…", onClick: openWhatIf },
    ...(duties.length > 0 ? [{ id: "duties", label: "Dates and evidence", panel: "duties" as Tab, onClick: () => chooseTab("duties") }] : []),
    ...(omnibus.length > 0 ? [{ id: "law", label: "How the dates changed", panel: "law" as Tab, onClick: () => chooseTab("law") }] : []),
    ...(onExplore ? [{ id: "explore", label: "Explore the Act", onClick: onExplore }] : []),
    { id: "checklist", label: checklistBusy ? "Preparing checklist" : "Download checklist", busy: checklistBusy, onClick: () => void downloadChecklist() },
    { id: "pdf", label: "Save as PDF", onClick: () => window.print() },
    ...(judge ? [{ id: "hood", label: "Under the hood", panel: "hood" as Tab, onClick: () => chooseTab("hood") }] : []),
  ];

  return (
    <div className="mx-auto max-w-[1200px] px-5 pt-4 sm:px-8">
      <div className="no-print flex min-h-11 items-center justify-end text-[14px]">
        <TextButton onClick={onRestart}>New check</TextButton>
      </div>

      {error && <div className="mt-8"><ErrorNote message={error} onRetry={() => void load()} /></div>}
      {!revealed && !error && (
        <Loader ready={screen !== null} subject={topic ?? (titled || undefined)} onFinished={() => setRevealed(true)} />
      )}

      {revealed && screen?.needs_more_fact && (
        <div className="mx-auto mt-10 max-w-2xl">
          <p className="text-[14px] text-ink-3">One more fact decides the result</p>
          <h1 id="verdict-title" className="display mt-2 text-[26px] font-semibold leading-tight sm:text-[30px]">{screen.needs_more_fact.question}</h1>
          <div className="mt-6 grid grid-cols-1 gap-2.5" role="group" aria-labelledby="verdict-title">
            {screen.needs_more_fact.options.map((o) => (
              <button key={o} onClick={() => void answer(o)}
                className="group flex min-h-[56px] items-center gap-4 rounded-control bg-card px-4 py-3 text-left shadow-[inset_0_0_0_1px_var(--color-line)] transition-shadow duration-150 hover:shadow-[inset_0_0_0_2px_var(--color-ink)] sm:px-5">
                <span aria-hidden className="grid size-[18px] shrink-0 place-items-center rounded-full border-2 border-ink-3/70 bg-card group-hover:border-ink" />
                <span className="text-[16px] font-medium leading-snug">{OPTION_LABEL[o] ?? o.charAt(0).toUpperCase() + o.slice(1)}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {revealed && verdict && screen && openDuty === null && (
        <>
          <VerdictHero verdict={verdict} context={context} role={roleLabel} play={!played} onDuties={duties.length > 0 ? toDuties : undefined} />

          <motion.div initial={played || reduce ? false : { opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: EASE, delay: 0.9 }}>
            <DutyList duties={duties} asOf={asOf} today={asOf === todayIso()} opened={lastDuty} onOpen={(d) => openDutyAt(duties.indexOf(d))} />

            <nav aria-labelledby="deeper-title" className="no-print mx-auto mt-12 max-w-[760px]">
              <h2 id="deeper-title" className="text-[14px] font-medium text-ink-3">Go deeper</h2>
              <ul className="mt-3 flex flex-wrap gap-2">
                {deeper.map((d) => {
                  const on = d.panel !== undefined && tab === d.panel;
                  return (
                    <li key={d.id}>
                      <button onClick={d.onClick} disabled={d.busy}
                        aria-expanded={d.panel ? on : undefined} aria-controls={d.panel ? `panel-${d.panel}` : undefined}
                        className={cx("pill min-h-10 px-4 py-1.5 text-[14px] font-medium transition-transform active:scale-[0.97] disabled:opacity-60", on && "pill-on")}>
                        {d.label}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </nav>
          </motion.div>

          <div ref={sections} className="scroll-mt-24">
            <div id="panel-duties" role="region" aria-label="Dates and evidence" className={cx("mt-10", tab === "duties" ? "" : "hidden print:block")}>
              {/* The calendar only matters when some duty starts later; otherwise the ledger says it all. */}
              {duties.some((d) => d.applies_from && d.applies_from > todayIso()) && (
                <div className="no-print"><TimeRail dates={dates} starts={railStarts} value={asOf} onChange={(d) => void travel(d)} total={duties.length} active={active} loading={travelling} /></div>
              )}
              <div className="mt-10 first:mt-0">
                <DutyLedger groups={groups} duties={duties} asOf={asOf}
                  onVerify={(duty) => duty.evidence && setDrawer({ kind: "verify", claimId: duty.evidence.claim_id, title: duty.plain_title, edges: screen.evidence_graph.full.edges })}
                  onGround={(duty) => setDrawer({ kind: "ground", dutyId: duty.id, title: duty.plain_title })} />
              </div>
            </div>

            {omnibus.length > 0 && (
              <div id="panel-law" role="region" aria-label="How the dates changed" className={cx("mt-10", tab === "law" ? "" : "hidden print:block")}>
                <LawChange dutyIds={duties.map((d) => d.id)} currentDate={omnibus[0]?.current_date ?? undefined} judge={judge} />
              </div>
            )}

            <AnimatePresence mode="wait">
              {tab === "graph" && (
                <motion.div key="graph" id="panel-graph" role="region" aria-label="The graph path" className="no-print mt-10"
                  initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.3, ease: EASE }}>
                  <PathSummary verdict={verdict} duties={duties} nodes={pathPart?.nodes ?? []} edges={pathPart?.edges ?? []} order={verdict.evidence?.path_node_ids} sources={sources}
                    onRecheck={verdict.evidence ? () => verdict.evidence && setDrawer({ kind: "verify", claimId: verdict.evidence.claim_id, title: `Why: ${style.word}`, edges: screen.evidence_graph.full.edges }) : undefined} />
                  {showWords && <div className="mt-8"><YourWords text={subject.description} sources={sources} hot={hot} onHot={setHot} /></div>}
                  <p className="mb-4 mt-8 max-w-[62ch] text-[15px] leading-relaxed text-ink-2">
                    Every box is a node in the Relate store and every line a stored relationship. Select a node to see its citation.
                  </p>
                  <Tabs className="mb-4 [&_button]:min-h-10" group="graph" label="Graph view" value={graphView} onChange={setGraphView}
                    items={[{ id: "chain", label: "Path and duties" }, { id: "path", label: "Path only" }, { id: "full", label: "Everything cited" }]} />
                  {graph && <EvidenceGraph key={graphView} group={graphView === "full"} nodes={graph.nodes} edges={graph.edges} asOf={asOf} highlightIds={verdict.evidence?.path_node_ids} height={graphView === "full" ? 640 : graphView === "path" ? 400 : 480} label="Evidence graph for this result" />}
                </motion.div>
              )}
            </AnimatePresence>

            {judge && tab === "hood" && (
              <div id="panel-hood" role="region" aria-label="Under the hood" className="mt-10 space-y-8">
                <Section id="how-computed" title="How this answer was computed" lead="Every step is a read-only Cypher query on the embedded store.">
                  <QueryList provenance={screen.provenance} />
                </Section>
                <Section id="store-title" title="The Relate store"><StorePanel /></Section>
                <div className="py-10"><Coverage /></div>
                <div className="py-10"><ExhaustiveParity /></div>
                <Section id="cap-title" title="Relate capabilities used"><Capabilities /></Section>
                <Section id="res-title" title="Measured results"><Results /></Section>
                <div className="py-10"><LlmBaseline /></div>
                <Section id="mcp-title" title="Ask the graph with an agent (MCP)"><AgentPanel /></Section>
              </div>
            )}
          </div>
        </>
      )}
      {verdict && openDuty !== null && duties[openDuty] && (
        <div className="mt-4 sm:mt-6">
          <DutyDetail duty={duties[openDuty]} index={openDuty} total={duties.length} verdict={verdict} judge={judge}
            onBack={() => setOpenDuty(null)}
            onPrev={openDuty > 0 ? () => openDutyAt(openDuty - 1) : undefined}
            onNext={openDuty < duties.length - 1 ? () => openDutyAt(openDuty + 1) : undefined} />
        </div>
      )}
      {verdict && (
        <p className="mt-12 hidden border-t border-line pt-4 text-[12px] text-ink-2 print:block">
          Screened with ActPath on {formatDate(todayIso(), true)} against graph {screen?.meta.graph_version}. Legal information, not legal advice.
        </p>
      )}
      <Drawer request={drawer} judge={judge} onClose={() => setDrawer(null)} />
    </div>
  );
}
