"use client";

import { AlertTriangle, Check, Copy } from "lucide-react";
import { useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { VerdictLabel } from "@/lib/types";

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(" ");
}

type Variant = "primary" | "secondary" | "ghost";
export function Button({ variant = "primary", className, children, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  const styles: Record<Variant, string> = {
    primary: "bg-ink text-white hover:bg-[#22305a] shadow-[0_1px_0_rgba(255,255,255,0.15)_inset,0_8px_24px_-12px_rgba(22,33,59,0.6)]",
    secondary: "bg-card text-ink ring-1 ring-line hover:ring-ink-3",
    ghost: "text-ink-2 hover:text-ink hover:bg-line-2",
  };
  return (
    <button
      {...props}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-[15px] font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed",
        styles[variant], className,
      )}
    >
      {children}
    </button>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cx("animate-pulse rounded-lg bg-line-2", className)} />;
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-xl bg-risk-banned-soft px-4 py-3 text-[14px] text-risk-banned">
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
    <div className={cx("overflow-hidden rounded-xl bg-code text-slate-200", className)}>
      <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-2 text-[12px] text-slate-400">
        <span className="font-mono">{meta ?? "Cypher"}</span>
        <button
          onClick={() => { void navigator.clipboard?.writeText(cypher); setCopied(true); setTimeout(() => setCopied(false), 1400); }}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-white/10 hover:text-white"
          aria-label="Copy Cypher"
        >
          {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="cypher overflow-x-auto px-4 py-3 whitespace-pre"><code>{highlight(cypher)}</code></pre>
      {paramText && <div className="cypher border-t border-white/10 px-4 py-2 text-slate-400">params <span className="par">{paramText}</span></div>}
    </div>
  );
}

export function Pill({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cx("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[12.5px] font-medium", className)}>{children}</span>;
}
