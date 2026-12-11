"use client";

import { motion, useReducedMotion } from "framer-motion";
import { AlertTriangle, Check, Copy, type LucideIcon } from "lucide-react";
import { useState, type ButtonHTMLAttributes, type KeyboardEvent, type ReactNode } from "react";
import type { VerdictLabel } from "@/lib/types";

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(" ");
}

type Variant = "primary" | "secondary" | "ghost";
export function Button({ variant = "primary", className, children, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  const styles: Record<Variant, string> = {
    primary: "bg-gold font-semibold text-[#120d00] hover:bg-[#ffc93a] active:bg-gold-deep",
    secondary: "bg-white/[0.06] text-ink ring-1 ring-inset ring-line hover:bg-white/10",
    ghost: "text-ink-2 hover:text-ink hover:bg-white/[0.06]",
  };
  return (
    <button
      {...props}
      className={cx(
        "inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 py-2 text-[15px] font-medium transition-[color,background-color,transform] duration-300 active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-45",
        styles[variant], className,
      )}
    >
      {children}
    </button>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cx("animate-pulse rounded-control bg-line-2", className)} />;
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-r-control border-l-2 border-risk-banned bg-risk-banned-soft px-4 py-3 text-[14.5px] text-risk-banned">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="flex-1">{message}</div>
      {onRetry && <button onClick={onRetry} className="font-medium underline underline-offset-2">Try again</button>}
    </div>
  );
}

export const VERDICT_STYLE: Record<string, { fg: string; soft: string; ring: string; word: string }> = {
  PROHIBITED: { fg: "text-risk-banned", soft: "bg-risk-banned-soft", ring: "ring-risk-banned/30", word: "Prohibited" },
  "HIGH-RISK": { fg: "text-risk-high", soft: "bg-risk-high-soft", ring: "ring-risk-high/30", word: "High-risk" },
  TRANSPARENCY: { fg: "text-risk-info", soft: "bg-risk-info-soft", ring: "ring-risk-info/30", word: "Transparency duties" },
  GPAI: { fg: "text-risk-info", soft: "bg-risk-info-soft", ring: "ring-risk-info/30", word: "General-purpose AI" },
  MINIMAL: { fg: "text-risk-ok", soft: "bg-risk-ok-soft", ring: "ring-risk-ok/30", word: "Minimal risk" },
  "NOT HIGH-RISK": { fg: "text-risk-ok", soft: "bg-risk-ok-soft", ring: "ring-risk-ok/30", word: "Not high-risk" },
};
export function verdictStyle(label: VerdictLabel | string | undefined) {
  return VERDICT_STYLE[label ?? ""] ?? VERDICT_STYLE.MINIMAL;
}

const KEYWORDS = /\b(MATCH|OPTIONAL|WHERE|RETURN|WITH|UNWIND|AS|ORDER BY|ORDER|BY|LIMIT|DISTINCT|AND|OR|NOT|IN|EXISTS|COUNT|ANY SHORTEST|SHORTEST|CALL|YIELD|DESC|ASC|collect|coalesce|nodes|labels|length|left)\b/g;

function highlight(cypher: string): ReactNode[] {
  const out: ReactNode[] = [];
  const pattern = /(\$[a-zA-Z_]+)|(:[A-Z][A-Za-z]+)|(\[:[A-Z_|]+[^\]]*\])|("[^"]*"|'[^']*')/g;
  let last = 0;
  let key = 0;
  const pushPlain = (text: string) => {
    let i = 0;
    text.replace(KEYWORDS, (match, _g, offset: number) => {
      if (offset > i) out.push(text.slice(i, offset));
      out.push(<span key={`k${key++}`} className="kw">{match}</span>);
      i = offset + match.length;
      return match;
    });
    if (i < text.length) out.push(text.slice(i));
  };
  for (const match of cypher.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > last) pushPlain(cypher.slice(last, index));
    const cls = match[1] ? "par" : match[2] ? "lbl" : match[3] ? "rel" : "par";
    out.push(<span key={`t${key++}`} className={cls}>{match[0]}</span>);
    last = index + match[0].length;
  }
  if (last < cypher.length) pushPlain(cypher.slice(last));
  return out;
}

export function CypherBlock({ cypher, params, meta, className }: { cypher: string; params?: Record<string, unknown>; meta?: ReactNode; className?: string }) {
  const [copied, setCopied] = useState(false);
  const paramText = params && Object.keys(params).length ? JSON.stringify(params) : null;
  return (
    <div className={cx("overflow-hidden rounded-panel bg-code text-slate-200", className)}>
      <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-2 text-[12px] text-slate-400">
        <span className="font-mono">{meta ?? "Cypher"}</span>
        <button
          onClick={() => { void navigator.clipboard?.writeText(cypher); setCopied(true); setTimeout(() => setCopied(false), 1400); }}
          className="-my-2.5 inline-flex min-h-11 min-w-11 items-center justify-center gap-1 rounded-tag px-3 hover:bg-white/10 hover:text-white"
          aria-label="Copy Cypher"
        >
          {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre tabIndex={0} aria-label="Cypher query" className="cypher overflow-x-auto px-4 py-3 whitespace-pre focus-visible:outline-offset-[-2px]"><code>{highlight(cypher)}</code></pre>
      {paramText && <div className="cypher border-t border-white/10 px-4 py-2 text-slate-400">params <span className="par">{paramText}</span></div>}
    </div>
  );
}

export function Pill({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cx("inline-flex items-center gap-1 rounded-tag px-2 py-0.5 text-[12.5px] font-medium", className)}>{children}</span>;
}

export interface TabItem<T extends string> { id: T; label: string; icon?: LucideIcon; count?: number }

/**
 * One menu style for the whole app. "bar": a section menu ruled underneath, with a gold rule that
 * slides to the active item (gold marks "you are here"). "pill": a compact segmented control.
 * Icons are accepted for compatibility but not drawn: labels carry the meaning.
 */
export function Tabs<T extends string>({ items, value, onChange, label, variant = "pill", group, className }: {
  items: TabItem<T>[]; value: T; onChange: (id: T) => void; label: string; variant?: "bar" | "pill"; group: string; className?: string;
}) {
  const reduce = useReducedMotion();
  const spring = reduce ? { duration: 0 } : { type: "spring" as const, stiffness: 460, damping: 40 };
  const move = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = items.findIndex((t) => t.id === value);
    const next = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : -2;
    if (next === -2) return;
    e.preventDefault();
    const target = items[(next + items.length) % items.length];
    onChange(target.id);
    (e.currentTarget.querySelector(`[data-tab="${target.id}"]`) as HTMLButtonElement | null)?.focus();
  };
  if (variant === "bar") {
    return (
      <div role="tablist" aria-label={label} onKeyDown={move} className={cx("flex gap-5 overflow-x-auto border-b border-line [scrollbar-width:none] sm:gap-7", className)}>
        {items.map(({ id, label: text, count }) => {
          const on = id === value;
          return (
            <button key={id} data-tab={id} role="tab" aria-selected={on} tabIndex={on ? 0 : -1} onClick={() => onChange(id)}
              className={cx("relative flex shrink-0 items-baseline gap-1.5 pb-3 pt-2 text-[15px] transition-colors", on ? "font-semibold text-ink" : "text-ink-3 hover:text-ink")}>
              {text}
              {count !== undefined && <span className={cx("tnum text-[13px]", on ? "text-ink-2" : "text-ink-3")}>{count}</span>}
              {on && <motion.span layoutId={`${group}-bar`} transition={spring} className="absolute inset-x-0 -bottom-px h-[3px] bg-gold" />}
            </button>
          );
        })}
      </div>
    );
  }
  return (
    <div role="tablist" aria-label={label} onKeyDown={move} className={cx("seg max-w-full overflow-x-auto [scrollbar-width:none]", className)}>
      {items.map(({ id, label: text, count }) => {
        const on = id === value;
        return (
          <button key={id} data-tab={id} role="tab" aria-selected={on} tabIndex={on ? 0 : -1} onClick={() => onChange(id)}
            className={cx("relative flex shrink-0 items-baseline gap-1.5 whitespace-nowrap rounded-full px-4 py-2 text-[14.5px] font-medium transition-colors duration-300", on ? "text-[#120d00]" : "text-ink-2 hover:text-ink")}>
            {on && <motion.span layoutId={`${group}-pill`} transition={spring} className="absolute inset-0 rounded-full bg-gold" />}
            <span className="relative">{text}</span>
            {count !== undefined && <span className={cx("tnum relative text-[12.5px]", on ? "text-[#120d00]/70" : "text-ink-3")}>{count}</span>}
          </button>
        );
      })}
    </div>
  );
}
