"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { View } from "./App";
import { Logo } from "./Logo";
import { cx } from "./ui";

/** Graph size for the masthead, summed from /api/graph/stats. Read once per page load. */
let cachedStats: { nodes: number; rels: number } | null = null;

/** Masthead: the mark, a segmented pill nav in the centre, graph stats and the "Under the hood" switch on the right. */
export default function Header({ judge, onToggleJudge, view, onNavigate }: {
  judge: boolean; onToggleJudge: () => void; view: View; onNavigate: (view: View) => void;
}) {
  const [stats, setStats] = useState(cachedStats);
  useEffect(() => {
    if (cachedStats) return;
    api.stats().then((s) => {
      cachedStats = {
        nodes: s.nodes.reduce((n, x) => n + x.node_count, 0),
        rels: s.relationships.reduce((n, x) => n + x.relationship_count, 0),
      };
      setStats(cachedStats);
    }).catch(() => undefined);
  }, []);

  const items: { target: View; label: string; on: boolean }[] = [
    { target: "home", label: "Screen", on: view === "home" || view === "wizard" || (view === "result") },
    { target: "whatif", label: "What-if", on: view === "whatif" },
    { target: "explore", label: "Explore", on: view === "explore" },
  ];
  const fmt = (n: number) => n.toLocaleString("en");

  return (
    <header className="sticky top-0 z-40 bg-paper/70 backdrop-blur-md">
      <div className="mx-auto grid h-[88px] max-w-[1920px] grid-cols-[auto_1fr_auto] items-center gap-3 px-4 sm:px-8 lg:h-[144px] lg:px-16">
        <button onClick={() => onNavigate("home")} className="flex min-h-11 min-w-11 items-center gap-2.5 rounded-full px-1 py-1" aria-label="ActPath, start a new check">
          <Logo size={34} />
          <span className="display hidden text-[30px] leading-none tracking-[-0.03em] text-ink min-[420px]:inline lg:text-[34px]">ActPath</span>
        </button>
        <nav aria-label="Main" className="justify-self-center">
          <div className="seg">
            {items.map(({ target, label, on }) => (
              <button key={target} onClick={() => onNavigate(target)} aria-current={on ? "page" : undefined}
                className={cx("min-h-11 whitespace-nowrap rounded-full px-3 py-2 text-[14px] font-semibold transition-colors duration-300 sm:px-7 sm:py-2.5 sm:text-[20px]",
                  on ? "bg-gold text-[#120d00]" : "text-ink-2 hover:text-ink")}>
                {label}
              </button>
            ))}
          </div>
        </nav>
        <div className="flex items-center justify-end gap-5">
          {stats && (
            <span className="label hidden whitespace-nowrap text-[15px] tracking-[0.12em] xl:inline">
              Graph · {fmt(stats.nodes)} nodes · {fmt(stats.rels)} rels
            </span>
          )}
          {/* r3-fe2: the evidence switch. Same `judge` flag; the label says what a visitor gets. */}
          <button role="switch" aria-checked={judge} onClick={onToggleJudge} title={judge ? "Hide the evidence" : "Show the evidence"}
            className={cx("evidence-switch group inline-flex min-h-11 min-w-11 items-center justify-center gap-2.5 rounded-full py-1.5 transition-colors duration-300 lg:px-3.5",
              judge ? "text-ink lg:bg-[rgba(124,108,255,0.16)] lg:ring-1 lg:ring-inset lg:ring-[rgba(157,145,255,0.55)]" : "text-ink-2 hover:text-ink lg:ring-1 lg:ring-inset lg:ring-white/15 lg:hover:ring-white/30")}>
            <span aria-hidden className={cx("relative inline-flex h-[20px] w-9 shrink-0 items-center rounded-full ring-1 ring-inset transition-colors duration-300",
              judge ? "bg-[#7c6cff] ring-[#9d91ff] shadow-[0_0_16px_rgba(124,108,255,0.7)]" : "bg-white/[0.06] ring-white/25 group-hover:ring-white/40")}>
              <span className={cx("absolute size-3.5 rounded-full transition-transform duration-300", judge ? "translate-x-[19px] bg-white" : "translate-x-[3px] bg-ink-3")} />
            </span>
            <span className="hidden whitespace-nowrap text-[14px] font-semibold lg:inline">Show the evidence</span>
            <span className="sr-only lg:hidden">Show the evidence</span>
          </button>
        </div>
      </div>
    </header>
  );
}
