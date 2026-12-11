"use client";

import { motion, useReducedMotion } from "framer-motion";

// A quiet, decorative network behind the hero: a few nodes, one gold path that pulses slowly.
const NODES = [
  [60, 80], [180, 40], [300, 120], [420, 60], [540, 150], [660, 90], [780, 170], [900, 70],
  [120, 220], [260, 260], [400, 230], [560, 300], [700, 250], [860, 290], [980, 200],
] as const;
const EDGES = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [0, 8], [8, 9], [9, 10], [10, 11], [11, 12], [12, 13], [13, 14], [2, 10], [4, 11], [6, 13], [7, 14]] as const;
const PATH = [8, 9, 10, 2, 3, 4, 11, 12];

export default function Backdrop({ tone = "light" }: { tone?: "light" | "dark" }) {
  const dark = tone === "dark";
  const base = dark ? "#ffffff" : "#16213b";
  const reduce = useReducedMotion();
  const d = PATH.map((n, i) => `${i ? "L" : "M"}${NODES[n][0]} ${NODES[n][1]}`).join(" ");
  return (
    <svg className={"pointer-events-none absolute inset-0 h-full w-full " + (dark ? "[mask-image:radial-gradient(ellipse_at_50%_45%,transparent_30%,black_80%)]" : "[mask-image:radial-gradient(ellipse_at_70%_30%,black,transparent_75%)]")} viewBox="0 0 1040 340" preserveAspectRatio="xMidYMid slice" aria-hidden>
      {EDGES.map(([a, b]) => (
        <line key={`${a}-${b}`} x1={NODES[a][0]} y1={NODES[a][1]} x2={NODES[b][0]} y2={NODES[b][1]} stroke={base} strokeOpacity={dark ? 0.09 : 0.07} strokeWidth="1" />
      ))}
      <motion.path
        d={d} fill="none" stroke="#d99a06" strokeOpacity={dark ? 0.55 : 0.35} strokeWidth={dark ? 2 : 1.6} strokeLinecap="round"
        initial={{ pathLength: reduce ? 1 : 0 }} animate={{ pathLength: 1 }}
        transition={reduce ? { duration: 0 } : { duration: 3.2, ease: "easeInOut", repeat: Infinity, repeatType: "reverse", repeatDelay: 1.5 }}
      />
      {NODES.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r={PATH.includes(i) ? 3.2 : 2.4} fill={PATH.includes(i) ? "#d99a06" : base} fillOpacity={PATH.includes(i) ? (dark ? 0.9 : 0.45) : (dark ? 0.18 : 0.12)} />
      ))}
    </svg>
  );
}
