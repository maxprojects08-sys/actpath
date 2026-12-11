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
import LlmBaseline from "./judge/LlmBaseline";
import VerdictPath from "./result/VerdictPath";
import YourWords from "./result/YourWords";
import Checking, { midSentence } from "./result/Checking";
import { linkUnderstood } from "./result/understood";
import { DutyLedger, TimeRail } from "./result/Duties";
import LawChange from "./result/LawChange";
import { Button, ErrorNote, Tabs, cx, verdictStyle, type TabItem } from "./ui";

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
  const [graphView, setGraphView] = useState<"path" | "chain" | "full">("chain");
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

  const titled = subject.name || demo?.title || "";
  const name = titled || "Your AI system";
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
    if (nowCount === duties.length) return `${duties.length === 1 ? "Your 1 duty applies" : `All ${duties.length} of your duties apply`} now.`;
    const list = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : parts[0] ?? "";
    return `${duties.length} ${duties.length === 1 ? "duty" : "duties"} for you${list ? `: ${list}` : ""}.`;
  })();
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

  return (
    <div className="mx-auto max-w-6xl px-5 pt-8 sm:px-8 sm:pt-12">
      <section aria-labelledby="verdict-title">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
          <div className="min-w-0 max-w-2xl">
            {topic ? (
              <>
                <p className="text-[15px] text-ink-2">You described <span className="font-semibold text-ink">{midSentence(topic)}</span>.</p>
                {description && !showWords && screen && <p className="mt-0.5 line-clamp-2 text-[14px] text-ink-3" title={description}>&ldquo;{description}&rdquo;</p>}
              </>
            ) : showWords && verdict ? (
              // The description is read back under the path, so only a real system name is worth repeating here.
              demo?.title ? <p className="text-[15px] font-medium text-ink">{demo.title}</p> : null
            ) : !screen ? (
              <p className="text-[15px] font-medium text-ink">{name}</p>
            ) : titled || !description ? (
              <>
                <p className="text-[15px] font-medium text-ink">{name}</p>
                {description && <p className="mt-0.5 line-clamp-2 text-[14px] text-ink-3" title={description}>{description}</p>}
              </>
            ) : (
              <p className="line-clamp-2 text-[15px] text-ink-2" title={description}>&ldquo;{description}&rdquo;</p>
            )}
          </div>
          <div className="no-print -ml-2 flex shrink-0 items-center gap-1 text-[14px] sm:ml-0 sm:-mr-2">
            {verdict && <span className="hidden sm:contents">
              <TextButton onClick={downloadChecklist} disabled={checklistBusy}>{checklistBusy ? "Preparing checklist" : "Checklist"}</TextButton>
              <TextButton onClick={() => window.print()}>Save as PDF</TextButton>
            </span>}
            <TextButton onClick={onRestart}>New check</TextButton>
          </div>
        </div>

        {error && <div className="mt-8"><ErrorNote message={error} onRetry={() => void load()} /></div>}
        {!screen && !error && (
          <Checking subject={topic ?? (titled || undefined)} description={description || undefined} />
        )}

        {screen?.needs_more_fact && (
          <div className="mt-10 max-w-2xl">
            <p className="text-[14px] text-ink-3">One more fact decides the result</p>
            <h1 id="verdict-title" className="display mt-2 text-[28px] font-semibold leading-tight sm:text-[34px]">{screen.needs_more_fact.question}</h1>
            <div className="mt-8 grid grid-cols-1 gap-2.5" role="group" aria-labelledby="verdict-title">
              {screen.needs_more_fact.options.map((o) => (
                <button key={o} onClick={() => void answer(o)}
                  className="group flex min-h-[60px] items-center gap-4 rounded-control bg-card px-4 py-4 text-left shadow-[inset_0_0_0_1px_var(--color-line)] transition-shadow duration-150 hover:shadow-[inset_0_0_0_2px_var(--color-ink)] sm:px-5">
                  <span aria-hidden className="grid size-[18px] shrink-0 place-items-center rounded-full border-2 border-ink-3/70 bg-card group-hover:border-ink" />
                  <span className="text-[17px] font-medium leading-snug sm:text-[18px]">{OPTION_LABEL[o] ?? o.charAt(0).toUpperCase() + o.slice(1)}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {verdict && (
          <>
            <div className="mt-8 sm:mt-10">
              <h1 id="verdict-title" className={cx("display text-[40px] font-semibold leading-[1.05] sm:text-[48px]", style.fg)}>
                {style.word}
              </h1>
              <p className="mt-4 max-w-3xl text-[18px] font-medium leading-snug text-ink sm:text-[20px]">{verdict.plain_label}</p>
              <p className="mt-2 max-w-[62ch] text-[16px] leading-relaxed text-ink-2">{verdict.why}</p>
              <p className="mt-3 max-w-[62ch] text-[16px] font-medium leading-relaxed text-ink">{summary}</p>
              {judge && (
                <button onClick={() => setTab("hood")} className="no-print mt-3 inline-flex min-h-11 items-center sm:min-h-0 text-left text-[14px] font-medium text-ink underline decoration-gold decoration-2 underline-offset-4 hover:decoration-ink">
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
                    <button onClick={() => verdict.evidence && setDrawer({ kind: "verify", claimId: verdict.evidence.claim_id, title: `Why: ${style.word}`, edges: screen.evidence_graph.full.edges })}
                      className="no-print relative font-medium text-ink underline decoration-line underline-offset-4 after:absolute after:-inset-3 after:content-[''] hover:decoration-ink">
                      Re-check it
                    </button>
                  </p>
                </div>
                {showWords && <YourWords text={subject.description} sources={sources} hot={hot} onHot={setHot} />}
                <VerdictPath nodes={pathPart.nodes} edges={pathPart.edges} order={verdict.evidence?.path_node_ids} label={verdict.label} judge={judge}
                  sources={sources} hot={hot} onHot={setHot} />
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
            {/* The calendar only matters when some duty starts later; otherwise the ledger says it all. */}
            {duties.some((d) => d.applies_from && d.applies_from > todayIso()) && (
              <div className="no-print"><TimeRail dates={dates} starts={railStarts} value={asOf} onChange={(d) => void travel(d)} total={duties.length} active={active} loading={travelling} /></div>
            )}
            <div className="mt-10 first:mt-0">
              <DutyLedger groups={groups} duties={duties} asOf={asOf}
                onVerify={(duty) => duty.evidence && setDrawer({ kind: "verify", claimId: duty.evidence.claim_id, title: duty.plain_title, edges: screen.evidence_graph.full.edges })}
                onGround={(duty) => setDrawer({ kind: "ground", dutyId: duty.id, title: duty.plain_title })} />
            </div>
            <div className="no-print mt-8 flex flex-wrap items-center gap-x-6 gap-y-2">
              <p className="text-[15px] text-ink-2">Take these {duties.length === 1 ? "duty" : `${duties.length} duties`} with you:</p>
              <div className="-ml-2 flex items-center gap-1 text-[14.5px]">
                <TextButton onClick={downloadChecklist} disabled={checklistBusy}>{checklistBusy ? "Preparing checklist" : "Download the checklist"}</TextButton>
                <TextButton onClick={() => window.print()}>Save as PDF</TextButton>
              </div>
            </div>
          </div>

          {omnibus.length > 0 && (
            <div id="panel-law" role="tabpanel" className={cx("mt-8", tab === "law" ? "" : "hidden print:block")}>
              <LawChange dutyIds={duties.map((d) => d.id)} currentDate={omnibus[0]?.current_date ?? undefined} judge={judge} />
            </div>
          )}

          <div id="panel-whatif" role="tabpanel" className={cx("mt-8", tab === "whatif" ? "" : "hidden")}>
            {profiles ? (
              <div className="max-w-2xl">
                <h2 className="display text-[26px] font-semibold leading-tight">What if it did not profile people?</h2>
                <p className="mt-2 text-[15.5px] leading-relaxed text-ink-2">
                  This system profiles people, so the comparison starts from a tool that does not. Open the example and switch profiling on to watch the verdict change.
                </p>
                <Button variant="secondary" className="mt-5 min-h-11" onClick={() => onSubject({ input: { demo_id: "cv-formatting-tool" }, name: "", description: "", demoId: "cv-formatting-tool" })}>Open the what-if example</Button>
              </div>
            ) : (
              <WhatIf input={subject.input} currentlyProfiles={profiles} asOf={asOf === todayIso() ? undefined : asOf} judge={judge} />
            )}
          </div>

          {tab === "graph" && (
            <div id="panel-graph" role="tabpanel" className="mt-8 no-print">
              <p className="mb-5 max-w-[62ch] text-[15px] leading-relaxed text-ink-2">
                Every box is a node in the Relate store and every line a stored relationship. Select a node to see its citation.
              </p>
              <Tabs className="mb-4" group="graph" label="Graph view" value={graphView} onChange={setGraphView}
                items={[{ id: "chain", label: "Path and duties" }, { id: "path", label: "Path only" }, { id: "full", label: "Everything cited" }]} />
              {graph && <EvidenceGraph key={graphView} group={graphView === "full"} nodes={graph.nodes} edges={graph.edges} asOf={asOf} highlightIds={verdict.evidence?.path_node_ids} height={graphView === "full" ? 640 : graphView === "path" ? 400 : 480} label="Evidence graph for this result" />}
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
              <div className="-mx-5 sm:-mx-8 [&>section]:pt-0"><LlmBaseline /></div>
              <Section id="mcp-title" title="Ask the graph with an agent (MCP)"><AgentPanel /></Section>
            </div>
          )}
        </>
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
