"use client";

import { ChevronDown } from "lucide-react";
import { useState, type ReactNode } from "react";
import { cx } from "../ui";

/**
 * A detail panel that stays folded until asked for: one row with a title, an optional short hint and
 * a meta value, opening in place. Children mount only once opened, so folded panels fetch nothing.
 */
export default function Fold({ title, hint, meta, open: initial = false, children, className }: {
  title: string; hint?: string; meta?: ReactNode; open?: boolean; children: ReactNode; className?: string;
}) {
  const [open, setOpen] = useState(initial);
  const [seen, setSeen] = useState(initial);
  return (
    <details open={open} className={cx("fold glass rounded-[24px]", className)}
      onToggle={(e) => { const now = (e.currentTarget as HTMLDetailsElement).open; setOpen(now); if (now) setSeen(true); }}>
      <summary className="flex min-h-14 items-center gap-4 rounded-[24px] px-5 py-3.5 hover:bg-white/[0.03] sm:px-7">
        <span className="min-w-0 flex-1">
          <span className="block text-[17px] font-semibold leading-snug text-ink sm:text-[18px]">{title}</span>
          {hint && <span className="mt-0.5 block text-[14px] leading-snug text-ink-3">{hint}</span>}
        </span>
        {meta && <span className="hidden shrink-0 text-[14px] tabular-nums text-ink-2 sm:inline">{meta}</span>}
        <ChevronDown aria-hidden className="fold-chevron size-5 shrink-0 text-ink-3 transition-transform duration-300" />
      </summary>
      {seen && <div className="min-w-0 border-t border-line px-5 pb-6 pt-5 sm:px-7 sm:pb-8">{children}</div>}
    </details>
  );
}
