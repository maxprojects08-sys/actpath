"use client";

import { motion, useReducedMotion } from "framer-motion";
import { Maximize2, Minimize2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { api } from "@/lib/api";
import type { DecisionLayerResponse } from "@/lib/types";
import { kindOf } from "../result/labels";

interface Star { id: string; label: string; title: string; x: number; y: number; r: number }
interface Link { a: number; b: number }

/** Colours by kind of node, from the light-floor spectrum. Only the colour, never the meaning, is fixed here. */
const KIND_COLOUR: Record<string, string> = {
  Obligation: "#f5b915", Article: "#7c6cff", AnnexIIIPoint: "#ff8a3d", AnnexIIIArea: "#ff8a3d", ProhibitedPractice: "#ff4f6d",
  RiskCategory: "#ff4f6d", ApplicationDate: "#19c3b0", Role: "#19c3b0", LegalVersion: "#19c3b0", Transition: "#19c3b0",
};
const colourOf = (label: string) => KIND_COLOUR[label] ?? "#9aa3b8";

/** A small force layout, run once: links pull, everything repels, a weak pull to the centre keeps it round. */
function layout(nodes: { id: string; label: string; title: string }[], pairs: [string, string][], w: number, h: number) {
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const links: Link[] = pairs.map(([a, b]) => ({ a: index.get(a) ?? -1, b: index.get(b) ?? -1 })).filter((l) => l.a >= 0 && l.b >= 0 && l.a !== l.b);
  const degree = new Array(nodes.length).fill(0);
  links.forEach((l) => { degree[l.a]++; degree[l.b]++; });
  // Deterministic start: a golden-angle spiral, so the picture is the same on every visit.
  const pos = nodes.map((_, i) => {
    const a = i * 2.399963, d = Math.sqrt(i + 0.5) / Math.sqrt(nodes.length);
    return { x: w / 2 + Math.cos(a) * d * w * 0.45, y: h / 2 + Math.sin(a) * d * h * 0.45, vx: 0, vy: 0 };
  });
  const k = Math.sqrt((w * h) / Math.max(1, nodes.length)) * 0.9;
  for (let iter = 0; iter < 260; iter++) {
    const t = 1 - iter / 260;
    for (let i = 0; i < pos.length; i++) {
      for (let j = i + 1; j < pos.length; j++) {
        const dx = pos[i].x - pos[j].x, dy = pos[i].y - pos[j].y;
        const d2 = Math.max(16, dx * dx + dy * dy);
        const f = (k * k) / d2 * 1.3;
        pos[i].vx += dx * f / Math.sqrt(d2); pos[i].vy += dy * f / Math.sqrt(d2);
        pos[j].vx -= dx * f / Math.sqrt(d2); pos[j].vy -= dy * f / Math.sqrt(d2);
      }
    }
    for (const l of links) {
      const p = pos[l.a], q = pos[l.b];
      const dx = q.x - p.x, dy = q.y - p.y, d = Math.max(1, Math.hypot(dx, dy));
      const f = (d - k * 0.8) / d * 0.04;
      p.vx += dx * f; p.vy += dy * f; q.vx -= dx * f; q.vy -= dy * f;
    }
    for (const p of pos) {
      p.vx += (w / 2 - p.x) * 0.0015; p.vy += (h / 2 - p.y) * 0.0015;
      const sp = Math.hypot(p.vx, p.vy), cap = 12 * t + 0.5;
      if (sp > cap) { p.vx *= cap / sp; p.vy *= cap / sp; }
      p.x = Math.min(w - 20, Math.max(20, p.x + p.vx)); p.y = Math.min(h - 20, Math.max(20, p.y + p.vy)); p.vx *= 0.5; p.vy *= 0.5;
    }
  }
  const stars: Star[] = nodes.map((n, i) => ({ ...n, x: pos[i].x, y: pos[i].y, r: Math.min(11, 3.5 + Math.sqrt(degree[i]) * 1.4) }));
  return { stars, links };
}

/**
 * The decision layer, read live from the store (GET /api/graph/decision-layer), as a constellation of
 * small coloured dots with faint links. It can be panned by dragging and zoomed with pinch, Ctrl/Cmd and
 * the wheel, the buttons, or + / - / 0 on the focused picture; nodes the reader's passage grounds are lit.
 */
export default function Constellation({ highlight, className, width = 1000, height = 900, fullscreen, onToggleFullscreen }: {
  highlight?: Set<string>; className?: string;
  /** The drawing's own coordinate size: match the frame's shape so the graph fills it. */
  width?: number; height?: number;
  /** When given, a full-screen toggle joins the zoom buttons. */
  fullscreen?: boolean; onToggleFullscreen?: () => void;
}) {
  const reduce = useReducedMotion();
  const W = width, H = height;
  const [layer, setLayer] = useState<DecisionLayerResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [view, setView] = useState({ x: 0, y: 0, k: 1 });
  const [hover, setHover] = useState<Star | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);

  useEffect(() => {
    let live = true;
    setFailed(false);
    api.decisionLayer()
      .then((data) => { if (live) setLayer(data); })
      .catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, [attempt]);
  // Fetched once; laid out again only when the frame's shape changes (e.g. full screen), then fitted.
  const graph = useMemo(() => (layer ? layout(layer.nodes, layer.links.map(([a, b]) => [a, b] as [string, string]), W, H) : null), [layer, W, H]);
  useEffect(() => { setView({ x: 0, y: 0, k: 1 }); }, [graph]);

  // Pinch, or Ctrl/Cmd and the wheel, zooms around the pointer. A plain wheel keeps scrolling the page,
  // so a large graph never traps the reader.
  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const rect = el.getBoundingClientRect();
      const px = ((e.clientX - rect.left) / rect.width) * W, py = ((e.clientY - rect.top) / rect.height) * H;
      setView((v) => {
        const k = Math.min(6, Math.max(0.6, v.k * Math.exp(-e.deltaY * 0.0015)));
        return { k, x: px - ((px - v.x) * k) / v.k, y: py - ((py - v.y) * k) / v.k };
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [graph, W, H]);

  const zoom = (f: number) => setView((v) => {
    const k = Math.min(6, Math.max(0.6, v.k * f));
    return { k, x: W / 2 - ((W / 2 - v.x) * k) / v.k, y: H / 2 - ((H / 2 - v.y) * k) / v.k };
  });
  const lit = useMemo(() => (highlight && highlight.size ? highlight : null), [highlight]);
  const kinds = useMemo(() => {
    const seen = new Map<string, number>();
    graph?.stars.forEach((s) => seen.set(s.label, (seen.get(s.label) ?? 0) + 1));
    return [...seen.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6);
  }, [graph]);

  const fit = () => setView({ x: 0, y: 0, k: 1 });
  const onKey = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key === "+" || e.key === "=") { e.preventDefault(); zoom(1.3); }
    else if (e.key === "-" || e.key === "_") { e.preventDefault(); zoom(1 / 1.3); }
    else if (e.key === "0") { e.preventDefault(); fit(); }
  };

  if (failed) return (
    <div className={cx2("grid place-items-center", className)}>
      <p className="max-w-sm text-center text-[15px] text-white/60">
        The graph could not be loaded from the store. Search still works.
        <button onClick={() => setAttempt((n) => n + 1)} className="mt-3 block w-full text-[14px] text-white/80 underline underline-offset-4 hover:text-white">Try again</button>
      </p>
    </div>
  );

  return (
    <div className={cx2("relative flex flex-col", className)}>
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`The decision layer of the Act as a graph: ${graph?.stars.length ?? 0} nodes and ${graph?.links.length ?? 0} relationships. Drag to pan; pinch, the buttons or the + and - keys zoom; 0 fits.`}
        tabIndex={0} onKeyDown={onKey}
        className="min-h-0 w-full flex-1 cursor-grab touch-none select-none rounded-[24px] focus-visible:outline-2 focus-visible:outline-[#f5b915] active:cursor-grabbing"
        onPointerDown={(e) => { (e.target as Element).setPointerCapture?.(e.pointerId); drag.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y }; }}
        onPointerMove={(e) => {
          if (!drag.current || !svg.current) return;
          const rect = svg.current.getBoundingClientRect();
          setView((v) => ({ ...v, x: drag.current!.vx + ((e.clientX - drag.current!.x) / rect.width) * W, y: drag.current!.vy + ((e.clientY - drag.current!.y) / rect.height) * H }));
        }}
        onPointerUp={() => { drag.current = null; }} onPointerLeave={() => { drag.current = null; }}>
        <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
          {graph?.links.map((l, i) => {
            const a = graph.stars[l.a], b = graph.stars[l.b];
            const on = lit && lit.has(a.id) && lit.has(b.id);
            return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={on ? "#f5b915" : "#ffffff"} strokeOpacity={on ? 0.8 : lit ? 0.05 : 0.12} strokeWidth={(on ? 2 : 0.8) / view.k} />;
          })}
          {graph?.stars.map((s, i) => {
            const on = !lit || lit.has(s.id);
            return (
              <g key={s.id}>
                {/* A lit node grows and gets a ring, so even one lit node is easy to find. */}
                {on && lit && <circle cx={s.x} cy={s.y} r={(s.r * 1.6 + 9) / Math.sqrt(view.k)} fill="none" stroke={colourOf(s.label)} strokeOpacity={0.55} strokeWidth={1.5 / view.k} />}
                <motion.circle cx={s.x} cy={s.y} r={(on && lit ? s.r * 1.6 : s.r) / Math.sqrt(view.k)} fill={colourOf(s.label)}
                  initial={reduce ? false : { opacity: 0 }} animate={{ opacity: on ? 0.95 : lit ? 0.22 : 0.9 }}
                  transition={{ duration: 0.5, delay: reduce || lit ? 0 : Math.min(1.2, i * 0.006) }}
                  style={{ filter: on && lit ? `drop-shadow(0 0 8px ${colourOf(s.label)})` : undefined }}
                  onPointerEnter={() => setHover(s)} onPointerLeave={() => setHover(null)} />
              </g>
            );
          })}
        </g>
      </svg>
      {hover && (
        <p className="pointer-events-none absolute left-4 top-4 max-w-sm rounded-2xl border border-white/10 bg-[#0b1020]/90 px-4 py-2 text-[14px] text-white">
          <span className="block font-mono text-[11.5px] uppercase tracking-[0.14em] text-white/55">{kindOf(hover.label)}</span>
          {hover.title}
        </p>
      )}
      <div className="flex shrink-0 justify-end gap-3 pt-3 md:absolute md:bottom-4 md:right-4 md:gap-2 md:pt-0">
        {[["Zoom in", 1.3, "+"], ["Zoom out", 1 / 1.3, "−"]].map(([label, f, sign]) => (
          <button key={label as string} onClick={() => zoom(f as number)} aria-label={label as string} title={label as string}
            className={CONTROL + " size-11 text-[20px]"}>{sign as string}</button>
        ))}
        <button onClick={fit} title="Fit the whole graph" className={CONTROL + " h-11 px-4 text-[14px]"}>Fit</button>
        {onToggleFullscreen && (
          <button onClick={onToggleFullscreen} aria-pressed={!!fullscreen} aria-label={fullscreen ? "Exit full screen" : "Full screen"} title={fullscreen ? "Exit full screen (Esc)" : "Full screen"}
            className={CONTROL + " size-11"}>
            {fullscreen ? <Minimize2 aria-hidden className="size-[18px]" /> : <Maximize2 aria-hidden className="size-[18px]" />}
          </button>
        )}
      </div>
      {kinds.length > 0 && (
        <ul className="absolute bottom-6 left-4 right-56 hidden flex-wrap gap-x-4 gap-y-1 text-[13px] text-white/60 md:flex" aria-label="Colours">
          {kinds.map(([label]) => <li key={label} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full" style={{ background: colourOf(label) }} />{kindOf(label)}</li>)}
        </ul>
      )}
    </div>
  );
}

const CONTROL = "grid place-items-center rounded-full border border-white/15 bg-white/[0.06] text-white/80 hover:bg-white/[0.12] focus-visible:outline-2 focus-visible:outline-[#f5b915]";

function cx2(...c: (string | undefined | false)[]) { return c.filter(Boolean).join(" "); }
