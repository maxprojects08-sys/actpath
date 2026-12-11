"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import Header from "./Header";
import Landing from "./Landing";
import Wizard from "./Wizard";
import Result from "./Result";
import Explore from "./Explore";
import type { ScreenInput } from "@/lib/api";

export type View = "home" | "wizard" | "result" | "explore";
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

  useEffect(() => {
    setJudge(params.get("mode") === "judge");
    const initial = params.get("view");
    if (initial === "explore") setView("explore");
    const demo = params.get("demo");
    if (demo) {
      setSubject({ input: { demo_id: demo }, name: "", description: "", demoId: demo });
      setView("result");
    }
  }, [params]);

  const toggleJudge = useCallback(() => {
    setJudge((value) => {
      const next = !value;
      const url = new URL(window.location.href);
      if (next) url.searchParams.set("mode", "judge"); else url.searchParams.delete("mode");
      window.history.replaceState(null, "", url.toString());
      return next;
    });
  }, []);

  // After the first screen, each new view takes focus so keyboard and screen-reader users start at its top.
  const moved = useRef(false);
  const mainRef = useCallback((el: HTMLElement | null) => {
    if (!el) return;
    if (moved.current) el.focus({ preventScroll: true });
  }, []);

  const go = useCallback((next: View) => {
    moved.current = true;
    setView(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  const openResult = useCallback((next: Subject) => {
    moved.current = true;
    setSubject(next);
    go("result");
  }, [go]);

  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only z-50 rounded-control bg-ink px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-3">Skip to content</a>
      <Header judge={judge} onToggleJudge={toggleJudge} view={view} onNavigate={go} />
      <AnimatePresence mode="wait">
        <motion.main
          id="main"
          ref={mainRef}
          tabIndex={-1}
          className="focus:outline-none"
          key={view + (subject?.demoId ?? subject?.name ?? "")}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18, ease: "linear" }}
        >
          {view === "home" && <Landing judge={judge} onAsk={(text) => { setDraft(text); go("wizard"); }} onDemo={openResult} onExplore={() => go("explore")} />}
          {view === "wizard" && <Wizard judge={judge} initialText={draft} onDone={openResult} onCancel={() => { setDraft(""); go("home"); }} />}
          {view === "result" && subject && <Result judge={judge} subject={subject} onRestart={() => { setDraft(""); go("home"); }} onSubject={openResult} />}
          {view === "explore" && <Explore judge={judge} />}
        </motion.main>
      </AnimatePresence>
      <footer className="no-print mx-auto max-w-6xl px-5 pb-10 pt-24 text-[14px] text-ink-3 sm:px-8">
        <div className="flex flex-col gap-2 border-t border-line pt-5 sm:flex-row sm:items-baseline sm:justify-between">
          <p><span className="font-medium text-ink-2">Legal information, not legal advice.</span> Every answer links to the official text on EUR-Lex.</p>
          <p>
            Built on one embedded Relate file.{" "}
            <a className="underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink-3" href="https://github.com/maxprojects08-sys/actpath">Source on GitHub</a>
          </p>
        </div>
      </footer>
    </div>
  );
}
