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
export interface Subject { input: ScreenInput; name: string; description: string; demoId?: string; understood?: Understood[] }

export default function App() {
  const params = useSearchParams();
  const [judge, setJudge] = useState(false);
  const [view, setView] = useState<View>("home");
  const [subject, setSubject] = useState<Subject | null>(null);
  const [draft, setDraft] = useState("");
  const [draftRole, setDraftRole] = useState<Role | undefined>(undefined);

  // Read the address once, on arrival. Later URL updates (replaceState) are written by the app itself
  // and must not pull the view back to a demo result.
  const readUrl = useRef(false);
  useEffect(() => {
    if (readUrl.current) return;
    readUrl.current = true;
    setJudge(params.get("mode") === "judge");
    const initial = params.get("view");
    if (initial === "explore") setView("explore");
    const demo = params.get("demo");
    if (demo) {
      setSubject({ input: { demo_id: demo }, name: "", description: "", demoId: demo });
      setView(params.get("tab") === "whatif" ? "whatif" : "result");
    }
  }, [params]);

  const toggleJudge = useCallback(() => {
    // The address is written outside the state updater: updating the router while React renders is an error.
    const next = !judge;
    const url = new URL(window.location.href);
    if (next) url.searchParams.set("mode", "judge"); else url.searchParams.delete("mode");
    window.history.replaceState(null, "", url.toString());
    setJudge(next);
  }, [judge]);

  // After the first screen, each new view takes focus so keyboard and screen-reader users start at its top.
  const moved = useRef(false);
  const mainRef = useCallback((el: HTMLElement | null) => {
    if (!el) return;
    if (moved.current) el.focus({ preventScroll: true });
  }, []);

  const go = useCallback((next: View) => {
    moved.current = true;
    // What-if is a page of the result: open the current subject (or an example) on it. The result is told by
    // its `page` prop; ?tab=whatif keeps the address shareable.
    const url = new URL(window.location.href);
    if (next === "whatif") {
      setSubject((s) => s ?? { input: { demo_id: WHATIF_DEMO }, name: "", description: "", demoId: WHATIF_DEMO });
      url.searchParams.set("tab", "whatif");
    } else url.searchParams.delete("tab");
    window.history.replaceState(null, "", url.toString());
    setView(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  // The result can leave its What-if page on its own (an "actpath:view" event): keep the header in step.
  useEffect(() => {
    const onView = (e: Event) => { if ((e as CustomEvent).detail === "result") setView((v) => (v === "whatif" ? "result" : v)); };
    window.addEventListener("actpath:view", onView);
    return () => window.removeEventListener("actpath:view", onView);
  }, []);

  const openResult = useCallback((next: Subject) => {
    moved.current = true;
    setSubject(next);
    go("result");
  }, [go]);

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
          className="focus:outline-none"
          key={(view === "whatif" ? "result" : view) + (subject?.demoId ?? subject?.name ?? "")}
          // One motion for every change of view: a short fade with a slight lift (a plain fade with reduced motion).
          // MotionConfig reducedMotion="user" drops the lift for people who ask for less motion; the fade stays.
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
        >
          {view === "home" && <Landing judge={judge} onAsk={(text, role) => { setDraft(text); setDraftRole(role); go("wizard"); }} onDemo={openResult} onExplore={() => go("explore")} />}
          {view === "wizard" && <Wizard judge={judge} initialText={draft} initialRole={draftRole} onDone={openResult} onCancel={() => { setDraft(""); go("home"); }} />}
          {(view === "result" || view === "whatif") && subject && <Result judge={judge} subject={subject} page={view === "whatif" ? "whatif" : "result"} onPage={(p) => go(p)} onRestart={() => { setDraft(""); go("home"); }} onSubject={openResult} onExplore={() => go("explore")} />}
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
