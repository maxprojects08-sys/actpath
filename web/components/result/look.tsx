"use client";

import { motion, useReducedMotion } from "framer-motion";
import type { ReactNode } from "react";
import { cx } from "../ui";

/*
 * The dark "light floor" language for the result, duty, what-if and explore screens.
 * Shared tokens (page background, fonts, header) belong to the app shell; these are the
 * surfaces and marks those screens draw with. Colours follow the video brief: gold is the
 * accent, red only for high-risk and prohibited, teal only for safe, in force and verified.
 */
export const GOLD = "#f5b915";
export const GOLD_DEEP = "#d99a06";
export const RED = "#ff2b3d";
export const TEAL = "#19c3b0";
export const EASE = [0.22, 1, 0.36, 1] as const;

/** Dark glass: a vertical gradient, a hairline of white, large radius. */
export const glass = "border border-white/10 bg-[linear-gradient(180deg,rgba(20,26,40,0.92),rgba(9,12,20,0.92))]";
/** Small uppercase mono label at half white. */
export const monoLabel = "font-mono text-[12px] uppercase tracking-[0.18em] text-white/55 sm:text-[13px]";
/** Bricolage-style display numbers and headings. */
export const displayType = "font-display font-bold tracking-[-0.04em]";

export type Tone = "gold" | "red" | "teal" | "grey";

const ORB: Record<Tone, [string, string, string]> = {
  gold: ["#fff4c4", GOLD, "#9a6a00"],
  red: ["#ffb3ba", RED, "#8f0f1c"],
  teal: ["#b8fff4", TEAL, "#0a6b60"],
  grey: ["#d6dbe6", "#7c8496", "#3a404d"],
};

/** A glossy orb: white highlight top-left, the tone in the middle, a deep rim and an outer glow. */
export function Orb({ tone = "gold", size = 28, glow = true, className }: { tone?: Tone; size?: number; glow?: boolean; className?: string }) {
  const [hi, mid, rim] = ORB[tone];
  return (
    <span aria-hidden className={cx("relative inline-block shrink-0 rounded-full", className)}
      style={{
        width: size, height: size,
        background: `radial-gradient(circle at 32% 28%, ${hi} 0%, ${mid} 38%, ${rim} 100%)`,
        boxShadow: glow ? `0 0 ${Math.round(size * 0.6)}px ${Math.round(size * 0.12)}px ${mid}55` : undefined,
      }} />
  );
}

export const toneFor = (label?: string | null): Tone =>
  label === "PROHIBITED" || label === "HIGH-RISK" ? "red" : label === "NOT HIGH-RISK" || label === "MINIMAL" ? "teal" : "gold";

/**
 * A surface with an animated conic border in the spectrum colours (or one colour). The border is a
 * rotating gradient layer behind a glass face, so it needs no global keyframes.
 */
export function Ring({ children, className, radius = 28, width = 2, colors, still = false, innerClassName }: {
  children: ReactNode; className?: string; radius?: number; width?: number; colors?: string[]; still?: boolean; innerClassName?: string;
}) {
  const reduce = useReducedMotion();
  const stops = colors ?? [GOLD, "#ff8a3d", "#ff4f6d", "#7c6cff", TEAL, GOLD];
  return (
    <div className={cx("relative isolate overflow-hidden", className)} style={{ borderRadius: radius, padding: width }}>
      <motion.span aria-hidden className="absolute left-1/2 top-1/2 -z-10 aspect-square w-[max(200%,60rem)] -translate-x-1/2 -translate-y-1/2"
        style={{ background: `conic-gradient(from 0deg, ${stops.join(", ")})` }}
        animate={reduce || still ? undefined : { rotate: 360 }}
        transition={{ duration: 8, ease: "linear", repeat: Infinity }} />
      <div className={cx("relative h-full bg-[linear-gradient(180deg,rgb(20,26,40),rgb(9,12,20))]", innerClassName)} style={{ borderRadius: radius - width }}>
        {children}
      </div>
    </div>
  );
}

/** A fully rounded chip. Gold outline for citations, grey fill for secondary actions and later dates. */
export function Chip({ children, tone = "gold", className, as = "span", ...rest }: {
  children: ReactNode; tone?: "gold" | "grey" | "teal"; className?: string; as?: "span" | "button" | "a";
} & Record<string, unknown>) {
  const Tag = as as "span";
  return (
    <Tag {...rest} className={cx("inline-flex min-h-9 items-center rounded-full px-4 text-[15px] font-medium leading-none",
      tone === "gold" && "border border-[#f5b915]/45 bg-[#f5b915]/[0.06] text-[#f5b915]",
      tone === "grey" && "bg-white/[0.08] text-white/75",
      tone === "teal" && "border border-[#19c3b0]/50 bg-[#19c3b0]/[0.08] text-[#3fe0cc]",
      (as === "button" || as === "a") && "min-h-11 transition-colors hover:bg-white/[0.12] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5b915]",
      className)}>
      {children}
    </Tag>
  );
}

/** Rows and cards come in with a short stagger: a fade and an 8px rise, 60ms apart. */
export function useRise() {
  const reduce = useReducedMotion();
  return (i: number) => (reduce ? {} : {
    initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 },
    transition: { duration: 0.45, ease: EASE, delay: 0.06 * i },
  });
}

/**
 * A horizontal path of orbs on a 4px gold line: the line draws left to right with a small white
 * light travelling along it, and a ring pulses out from each orb as the light reaches it.
 */
export function OrbPath({ stops, size = 30, className, labelClassName }: {
  stops: { label: ReactNode; sub?: ReactNode; tone?: Tone }[]; size?: number; className?: string; labelClassName?: string;
}) {
  const reduce = useReducedMotion();
  const n = stops.length;
  const step = 0.42;
  return (
    <ol className={cx("relative grid", className)} style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
      {/* The line runs between the centres of the first and last orb. */}
      <li aria-hidden className="pointer-events-none absolute" style={{ left: `${50 / n}%`, right: `${50 / n}%`, top: size / 2 - 2, height: 4 }}>
        <motion.span className="absolute inset-0 rounded-full" style={{ background: GOLD, boxShadow: `0 0 12px ${GOLD}88`, originX: 0 }}
          initial={reduce ? false : { scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: step * (n - 1), ease: EASE, delay: 0.2 }} />
        {!reduce && (
          <motion.span className="absolute top-1/2 size-2.5 -translate-y-1/2 rounded-full bg-white" style={{ boxShadow: "0 0 12px 4px rgba(255,255,255,0.8)" }}
            initial={{ left: "0%", opacity: 0 }} animate={{ left: ["0%", "100%"], opacity: [0, 1, 1, 0] }}
            transition={{ duration: step * (n - 1), ease: "easeInOut", delay: 0.2, times: undefined }} />
        )}
      </li>
      {stops.map((s, i) => (
        <li key={i} className="relative flex min-w-0 flex-col items-center text-center">
          <span className="relative grid place-items-center" style={{ height: size }}>
            {!reduce && (
              <motion.span aria-hidden className="absolute rounded-full border-2" style={{ width: size, height: size, borderColor: s.tone === "red" ? RED : s.tone === "teal" ? TEAL : GOLD }}
                initial={{ scale: 1, opacity: 0 }} animate={{ scale: [1, 2.1], opacity: [0.7, 0] }}
                transition={{ duration: 0.7, ease: EASE, delay: 0.2 + step * i }} />
            )}
            <motion.span initial={reduce ? false : { scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
              transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 420, damping: 18, delay: 0.15 + step * i }}>
              <Orb tone={s.tone ?? "gold"} size={size} />
            </motion.span>
          </span>
          <span className={cx("mt-3 max-w-full text-[15px] font-medium leading-snug text-white sm:text-[17px]", labelClassName)}>{s.label}</span>
          {s.sub && <span className="mt-0.5 max-w-full font-mono text-[12px] text-white/55">{s.sub}</span>}
        </li>
      ))}
    </ol>
  );
}
