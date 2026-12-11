"use client";

import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import Header from "./Header";
import Landing from "./Landing";
import Wizard from "./Wizard";
import IntroGate from "./IntroGate";
import EvidenceFrame from "./judge/EvidenceFrame";
import dynamic from "next/dynamic";

// The result and the explorer carry the graph renderer; load them when first needed, not on the home page.
const Result = dynamic(() => import("./Result"), { ssr: false });
const Explore = dynamic(() => import("./Explore"), { ssr: false });
import type { ScreenInput } from "@/lib/api";
import type { Role } from "@/lib/types";

export type View = "home" | "wizard" | "result" | "whatif" | "explore";
/** The example a fresh What-if opens on when nothing has been checked yet. */
const WHATIF_DEMO = "cv-formatting-tool";
/** A fact the wizard read from the person's own description, and the words it came from. `kind: "topic"`
 * is the everyday subject ("Email spam filtering"), listed first; the rest are facts the Act looks at. */
export interface Understood { key: string; label: string; phrase?: string; cite?: string; detail?: string; edit?: string; kind?: "topic" | "fact" }
/** What one browser history entry shows. */
interface HistoryEntry { view: View; subject: Subject | null; draft: string; draftRole?: Role }
export interface Subject { input: ScreenInput; name: string; description: string; demoId?: string; understood?: Understood[] }

export default function App() {
  const params = useSearchParams();
  const [judge, setJudge] = useState(false);
  const [view, setView] = useState<View>("home");
  const [subject, setSubject] = useState<Subject | null>(null);
  const [draft, setDraft] = useState("");
  const [draftRole, setDraftRole] = useState<Role | undefined>(undefined);

  // The view and subject as they stand, for the history entries written below.
  const now = useRef<{ view: View; subject: Subject | null; draft: string; draftRole?: Role }>({ view, subject, draft, draftRole });
  now.current = { view, subject, draft, draftRole };

  /**
   * Each view is a history entry, so the browser's Back and Forward move between views and a refresh keeps
   * the place. The address says what can be shared (?view=explore, ?demo=, ?tab=whatif, ?mode=judge);
   * the entry's state carries the rest (a described system, the text being checked).
   */
  const record = useCallback((entry: HistoryEntry, push: boolean) => {
    const url = new URL(window.location.href);
    for (const key of ["view", "demo", "tab"]) url.searchParams.delete(key);
    if (entry.view === "explore") url.searchParams.set("view", "explore");
    if ((entry.view === "result" || entry.view === "whatif") && entry.subject?.demoId) url.searchParams.set("demo", entry.subject.demoId);
    if (entry.view === "whatif") url.searchParams.set("tab", "whatif");
    const state = { ...(push ? {} : window.history.state ?? {}), actpath: entry };
    if (push) window.history.pushState(state, "", url.toString()); else window.history.replaceState(state, "", url.toString());
  }, []);

  // Read the address once, on arrival. Later URL updates are written by the app itself and must not pull
  // the view back to a demo result.
  const readUrl = useRef(false);
  useEffect(() => {
    if (readUrl.current) return;
    readUrl.current = true;
    setJudge(params.get("mode") === "judge");
    const initial = params.get("view");
    const demo = params.get("demo") ?? (params.get("tab") === "whatif" ? WHATIF_DEMO : null);
    let entry: HistoryEntry = { view: "home", subject: null, draft: "" };
    if (demo) entry = { view: params.get("tab") === "whatif" ? "whatif" : "result", subject: { input: { demo_id: demo }, name: "", description: "", demoId: demo }, draft: "" };
    else if (initial === "explore") entry = { view: "explore", subject: null, draft: "" };
    // A refresh keeps the entry this tab already had (a described system is not in the address).
    const saved = (window.history.state as { actpath?: HistoryEntry } | null)?.actpath;
    if (saved && (saved.subject?.demoId ?? null) === (entry.subject?.demoId ?? null) && (saved.view === "explore") === (entry.view === "explore")
      && (!demo || saved.view === entry.view)) entry = saved;
    setView(entry.view); setSubject(entry.subject); setDraft(entry.draft); setDraftRole(entry.draftRole);
    // Keep the address's own ?tab= (a result section) on arrival; the Result reads it.
    const tab = params.get("tab");
    record(entry, false);
    if (tab && tab !== "whatif" && entry.view === "result") {
      const url = new URL(window.location.href); url.searchParams.set("tab", tab);
      window.history.replaceState(window.history.state, "", url.toString());
    }
  }, [params, record]);

  // Back and Forward: show the view the entry recorded.
  useEffect(() => {
    const onPop = (e: PopStateEvent) => {
      const entry = (e.state as { actpath?: HistoryEntry } | null)?.actpath;
      if (!entry) return;
      moved.current = true;
      setView(entry.view); setSubject(entry.subject); setDraft(entry.draft); setDraftRole(entry.draftRole);
      window.scrollTo({ top: 0 });
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const toggleJudge = useCallback(() => {
    // The address is written outside the state updater: updating the router while React renders is an error.
    const next = !judge;
    const url = new URL(window.location.href);
    if (next) url.searchParams.set("mode", "judge"); else url.searchParams.delete("mode");
    window.history.replaceState(window.history.state, "", url.toString());
    setJudge(next);
  }, [judge]);

  // After the first screen, each new view takes focus so keyboard and screen-reader users start at its top.
  const moved = useRef(false);
  const mainRef = useCallback((el: HTMLElement | null) => {
    if (!el) return;
    if (moved.current) el.focus({ preventScroll: true });
  }, []);

  const go = useCallback((next: View, nextSubject?: Subject, text?: { draft: string; draftRole?: Role }) => {
    moved.current = true;
    // What-if is a page of the result: open the current subject (or an example) on it. The result is told by
    // its `page` prop; ?tab=whatif keeps the address shareable.
    const cur = now.current;
    let subj = nextSubject ?? cur.subject;
    if (next === "whatif" && !subj) subj = { input: { demo_id: WHATIF_DEMO }, name: "", description: "", demoId: WHATIF_DEMO };
    const entry: HistoryEntry = { view: next, subject: subj, draft: text ? text.draft : cur.draft, draftRole: text ? text.draftRole : cur.draftRole };
    // A new entry for a new place; the same place again only updates the address.
    record(entry, !(cur.view === next && cur.subject === subj));
    setSubject(subj); setDraft(entry.draft); setDraftRole(entry.draftRole);
    setView(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [record]);

  // The result can leave its What-if page on its own (an "actpath:view" event): keep the header in step.
  useEffect(() => {
    const onView = (e: Event) => { if ((e as CustomEvent).detail === "result") setView((v) => (v === "whatif" ? "result" : v)); };
    window.addEventListener("actpath:view", onView);
    return () => window.removeEventListener("actpath:view", onView);
  }, []);

  const openResult = useCallback((next: Subject) => go("result", next), [go]);

  return (
    <MotionConfig reducedMotion="user">
    <div className="min-h-screen">
      <a href="#main" className="sr-only z-50 rounded-full bg-gold px-4 py-2 font-semibold text-[#120d00] focus:not-sr-only focus:fixed focus:left-4 focus:top-3">Skip to content</a>
      <IntroGate />
      <Header judge={judge} onToggleJudge={toggleJudge} view={view} onNavigate={go} />
      {judge && <EvidenceFrame onTurnOff={toggleJudge} />}
      <AnimatePresence mode="wait">
        <motion.main
          id="main"
          ref={mainRef}
          tabIndex={-1}
          // At least a screen tall, so the footer does not jump while a view loads or changes.
          className="min-h-[calc(100svh-4rem)] focus:outline-none"
          key={(view === "whatif" ? "result" : view) + (subject?.demoId ?? subject?.name ?? "")}
          // One motion for every change of view: a short fade with a slight lift (a plain fade with reduced motion).
          // MotionConfig reducedMotion="user" drops the lift for people who ask for less motion; the fade stays.
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
        >
          {view === "home" && <Landing judge={judge} onAsk={(text, role) => go("wizard", undefined, { draft: text, draftRole: role })} onDemo={openResult} onExplore={() => go("explore")} />}
          {view === "wizard" && <Wizard judge={judge} initialText={draft} initialRole={draftRole} onDone={openResult} onCancel={() => go("home", undefined, { draft: "" })} />}
          {(view === "result" || view === "whatif") && subject && <Result judge={judge} subject={subject} page={view === "whatif" ? "whatif" : "result"} onPage={(p) => go(p)} onRestart={() => go("home", undefined, { draft: "" })} onSubject={openResult} onExplore={() => go("explore")} />}
          {view === "explore" && <Explore judge={judge} />}
        </motion.main>
      </AnimatePresence>
      <footer className="no-print mx-auto max-w-[1440px] px-4 pb-6 pt-16 sm:px-8">
        <div className="flex flex-col gap-2 text-[13px] text-ink-3 sm:flex-row sm:items-baseline sm:justify-between">
          <p className="font-medium text-ink-2">Legal-information screening, not legal advice.</p>
          <p>
            Every answer links to the official text on EUR-Lex.{" "}
            <a className="inline-flex min-h-11 items-center underline decoration-white/20 underline-offset-4 hover:text-ink hover:decoration-white/60" href="https://github.com/maxprojects08-sys/actpath">Source on GitHub</a>
          </p>
        </div>
      </footer>
    </div>
    </MotionConfig>
  );
}
