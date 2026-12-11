"use client";

import type { View } from "./App";
import { Logo } from "./Logo";
import { cx } from "./ui";

/** A quiet masthead: the mark, two places to go, and the "Under the hood" switch. No icons, no pills. */
export default function Header({ judge, onToggleJudge, view, onNavigate }: {
  judge: boolean; onToggleJudge: () => void; view: View; onNavigate: (view: View) => void;
}) {
  const link = (target: View, label: string, short?: string) => {
    const on = view === target || (target === "home" && (view === "wizard" || view === "result"));
    return (
      <button
        onClick={() => onNavigate(target)}
        aria-current={on ? "page" : undefined}
        className={cx(
          "relative h-16 px-1 text-[15px] transition-colors",
          "after:absolute after:inset-x-1 after:bottom-0 after:h-[3px] after:transition-colors",
          on ? "text-ink after:bg-gold" : "text-ink-2 after:bg-transparent hover:text-ink hover:after:bg-line",
        )}
      >
        {short ? <><span className="sm:hidden">{short}</span><span className="hidden sm:inline">{label}</span></> : label}
      </button>
    );
  };
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-paper/95 backdrop-blur-sm supports-[backdrop-filter]:bg-paper/85">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-5 sm:px-8">
        <button onClick={() => onNavigate("home")} className="-ml-1 flex items-center gap-2 rounded-control px-1 py-1" aria-label="ActPath, start a new check">
          <Logo size={26} />
          {/* Below 380 px the mark stands alone so the nav fits even with enlarged text spacing. */}
          <span className="display hidden text-[21px] font-semibold leading-none tracking-[-0.01em] min-[380px]:inline">ActPath</span>
        </button>
        <nav className="flex items-center gap-4 sm:gap-6" aria-label="Main">
          <span className="hidden sm:contents">{link("home", "Check an AI")}</span>
          {link("explore", "Explore the Act", "Explore")}
          <button
            role="switch"
            aria-checked={judge}
            onClick={onToggleJudge}
            className="group inline-flex items-center gap-2 rounded-control py-1.5 text-[15px] text-ink-2 hover:text-ink"
          >
            <span aria-hidden className={cx("relative inline-flex h-[18px] w-8 shrink-0 items-center rounded-full ring-1 ring-inset transition-colors",
              judge ? "bg-ink ring-ink" : "bg-card ring-ink-3/60 group-hover:ring-ink-3")}>
              <span className={cx("absolute size-3 rounded-full transition-transform", judge ? "translate-x-[16px] bg-gold" : "translate-x-[3px] bg-ink-3")} />
            </span>
            <span className={judge ? "text-ink" : undefined}>Under the hood</span>
          </button>
        </nav>
      </div>
    </header>
  );
}
