"use client";

import { Code2, Search } from "lucide-react";
import type { View } from "./App";
import { cx } from "./ui";

export function Logo() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden>
      <circle cx="5" cy="21" r="3.2" fill="#16213b" />
      <circle cx="14" cy="9" r="3.2" fill="#16213b" />
      <circle cx="23" cy="17" r="3.2" fill="#d99a06" />
      <path d="M5 21 L14 9 L23 17" fill="none" stroke="#d99a06" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function Header({ judge, onToggleJudge, view, onNavigate }: {
  judge: boolean; onToggleJudge: () => void; view: View; onNavigate: (view: View) => void;
}) {
  const link = (target: View, label: string) => (
    <button
      onClick={() => onNavigate(target)}
      aria-current={view === target ? "page" : undefined}
      className={cx("rounded-full px-3 py-1.5 text-[14px] transition-colors", view === target ? "bg-line-2 text-ink" : "text-ink-2 hover:text-ink")}
    >
      {label}
    </button>
  );
  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-paper/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-5 sm:px-8">
        <button onClick={() => onNavigate("home")} className="flex items-center gap-2.5" aria-label="ActPath home">
          <Logo />
          <span className="display text-[21px] font-semibold">ActPath</span>
        </button>
        <nav className="flex items-center gap-1" aria-label="Main">
          <span className="hidden sm:contents">
            {link("wizard", "Screen a system")}
            {link("explore", "Explore the Act")}
          </span>
          <button onClick={() => onNavigate("explore")} className="grid size-9 place-items-center rounded-full text-ink-2 hover:bg-line-2 sm:hidden" aria-label="Explore the Act">
            <Search className="size-4" aria-hidden />
          </button>
          <button
            role="switch"
            aria-checked={judge}
            onClick={onToggleJudge}
            className={cx(
              "ml-2 inline-flex items-center gap-2 rounded-full py-1.5 pl-2 pr-3 text-[13.5px] font-medium ring-1 transition-colors",
              judge ? "bg-ink text-white ring-ink" : "bg-card text-ink-2 ring-line hover:ring-ink-3",
            )}
          >
            <span className={cx("relative inline-flex h-5 w-9 items-center rounded-full transition-colors", judge ? "bg-gold" : "bg-line")}>
              <span className={cx("absolute size-4 rounded-full bg-white shadow transition-transform", judge ? "translate-x-[18px]" : "translate-x-0.5")} />
            </span>
            <Code2 className="size-4" aria-hidden />
            <span className="hidden min-[400px]:inline">Under the hood</span>
            <span className="min-[400px]:hidden">Judge</span>
          </button>
        </nav>
      </div>
    </header>
  );
}
