"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

/** sessionStorage key: the intro plays once per browser session. */
export const INTRO_KEY = "actpath:intro";
/**
 * The intro video, e.g. "/intro.mp4" in web/public. Until it is set, the gate renders nothing.
 * Set NEXT_PUBLIC_INTRO_SRC at build time, or put the path here.
 */
const INTRO_SRC = process.env.NEXT_PUBLIC_INTRO_SRC ?? "";
/** Query parameters that mean "take me somewhere specific": the intro never stands in front of them. */
const DEEP_LINK = ["view", "tab", "demo", "mode"];

/**
 * The slot for the opening intro. It plays once per session in front of the app, and is skipped for
 * deep links (?view, ?tab, ?demo), Expert mode (?mode=judge), reduced motion and when no video is set.
 * "Skip intro" or Esc ends it at once; so does the end of the video, or a video that fails to load.
 */
export default function IntroGate() {
  const [state, setState] = useState<"unknown" | "playing" | "done">(INTRO_SRC ? "unknown" : "done");
  const skipRef = useRef<HTMLButtonElement>(null);

  // Decided before the first paint, so the app never flashes in front of the intro.
  useLayoutEffect(() => {
    if (!INTRO_SRC) return;
    let play = true;
    try {
      const params = new URLSearchParams(window.location.search);
      if (DEEP_LINK.some((k) => params.has(k))) play = false;
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) play = false;
      if (window.sessionStorage.getItem(INTRO_KEY)) play = false;
      if (play) window.sessionStorage.setItem(INTRO_KEY, "seen");
    } catch { play = false; }
    setState(play ? "playing" : "done");
  }, []);

  // Hand focus back to the page: the ask box on the home page, else the main region.
  const end = useCallback(() => {
    setState("done");
    requestAnimationFrame(() => (document.querySelector<HTMLElement>("#main textarea") ?? document.getElementById("main"))?.focus({ preventScroll: true }));
  }, []);

  useEffect(() => {
    if (state !== "playing") return;
    skipRef.current?.focus({ preventScroll: true });
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") end(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [state, end]);

  if (!INTRO_SRC) return null;
  return (
    <AnimatePresence>
      {state !== "done" && (
        <motion.div key="intro" role="dialog" aria-modal="true" aria-label="ActPath intro"
          className="fixed inset-0 z-[60] flex items-center justify-center bg-paper"
          initial={false} exit={{ opacity: 0 }} transition={{ duration: 0.45, ease: "easeOut" }}>
          {state === "playing" && (
            <>
              <video src={INTRO_SRC} autoPlay muted playsInline onEnded={end} onError={end}
                className="h-full w-full object-contain" aria-hidden />
              <button ref={skipRef} onClick={end}
                className="absolute right-4 top-4 inline-flex min-h-10 items-center rounded-full border border-white/15 bg-black/40 px-4 text-[14px] font-medium text-ink-2 backdrop-blur transition-transform hover:text-ink active:scale-[0.97] sm:right-8 sm:top-5">
                Skip intro
              </button>
            </>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
