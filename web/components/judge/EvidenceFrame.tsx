"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect } from "react";

/**
 * What changes on screen while Expert mode is on: a violet frame around the window, a cool glow
 * from the top, and a small bar at the bottom that says so and turns it off. It also marks the page
 * (`html[data-evidence]`) so the light floor and other styles can follow. Decorative parts are hidden
 * from assistive technology; the bar is a labelled region with a real button.
 */
export default function EvidenceFrame({ onTurnOff }: { onTurnOff: () => void }) {
  const reduce = useReducedMotion();
  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute("data-evidence", "on");
    return () => root.removeAttribute("data-evidence");
  }, []);
  const fade = reduce ? { initial: false as const } : { initial: { opacity: 0 }, animate: { opacity: 1 }, transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1] as const } };
  return (
    <>
      <motion.div aria-hidden {...fade} className="evidence-frame no-print" />
      <motion.div aria-hidden {...fade} className="evidence-aurora no-print" />
      <motion.aside
        aria-label="Expert mode"
        className="pointer-events-none no-print fixed inset-x-0 bottom-4 z-50 flex justify-center px-4 sm:bottom-6 lg:justify-end lg:px-8"
        initial={reduce ? false : { opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1], delay: reduce ? 0 : 0.1 }}
      >
        <div className="evidence-bar pointer-events-auto flex items-center gap-3 rounded-full py-1.5 pl-4 pr-1.5 sm:gap-4 sm:pl-5">
          <span aria-hidden className="evidence-dot" />
          <p className="text-[14px] font-medium text-ink sm:text-[15px]">
            Expert mode is on<span className="hidden text-ink-2 sm:inline">: graphs, queries and checks are shown</span>
          </p>
          <button onClick={onTurnOff}
            className="min-h-11 rounded-full px-4 text-[14px] font-semibold text-ink ring-1 ring-inset ring-white/20 transition-colors hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2">
            Turn off
          </button>
        </div>
      </motion.aside>
    </>
  );
}
