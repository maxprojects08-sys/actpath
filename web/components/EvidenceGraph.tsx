"use client";

import { Background, Controls, Handle, Position, ReactFlow, type Edge, type Node, type NodeProps, type ReactFlowInstance } from "@xyflow/react";
import { ExternalLink } from "lucide-react";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import { formatDate } from "@/lib/format";
import type { EvidenceEdge, EvidenceNode } from "@/lib/types";
import { cx } from "./ui";

type Status = "added" | "removed" | "unchanged";
export type GraphNode = EvidenceNode & { status?: Status };
export type GraphEdge = EvidenceEdge & { status?: Status };

const COLUMNS: string[][] = [
  ["Profiling", "Exception", "ExceptionCondition", "ExceptionTask", "ProhibitedPractice", "ModelCategory", "Scope", "ScopeCondition"],
  ["AnnexIIIPoint", "Transition"],
  ["AnnexIIIArea", "LegalVersion"],
  ["RiskCategory"],
  ["Obligation"],
  ["Role", "Article", "VoluntaryCode", "TextArticle", "TextParagraph", "TextPoint", "Penalty"],
  ["ApplicationDate"],
];
const TYPE_LABEL: Record<string, string> = {
  AnnexIIIPoint: "Listed use", AnnexIIIArea: "Area", RiskCategory: "Risk class", Obligation: "Duty", Role: "Role",
  Article: "Article", ApplicationDate: "Date", Profiling: "Profiling rule", Exception: "Exception", LegalVersion: "Law version",
  VoluntaryCode: "Voluntary code", ProhibitedPractice: "Prohibited practice", TextParagraph: "Official text", TextArticle: "Official text",
  TextPoint: "Official text", Penalty: "Penalty", Transition: "Transition",
};

function columnOf(type: string) {
  const index = COLUMNS.findIndex((c) => c.includes(type));
  return index === -1 ? 3 : index;
}

interface Data extends Record<string, unknown> {
  node: GraphNode; dim: boolean; highlight: boolean; vertical: boolean; compact: boolean; onSelect: (n: GraphNode) => void;
}

const LegalNodeCard = memo(function LegalNodeCard({ data }: NodeProps<Node<Data>>) {
  const { node, dim, highlight, vertical, compact, onSelect } = data;
  const status = node.status;
  return (
    <button
      onClick={() => onSelect(node)}
      className={cx(
        "rounded-xl border bg-card px-3 py-2 text-left shadow-sm transition-all hover:-translate-y-px hover:shadow-md focus-visible:outline-2 focus-visible:outline-gold",
        compact ? "w-[184px]" : "w-[204px]",
        highlight ? "border-gold ring-2 ring-gold/40" : "border-line",
        node.type === "Obligation" && !status && "border-l-[3px] border-l-gold",
        status === "added" && "border-risk-ok bg-risk-ok-soft",
        status === "removed" && "border-risk-banned/50 bg-risk-banned-soft opacity-70",
        dim && "opacity-30 grayscale",
      )}
    >
      <Handle type="target" position={vertical ? Position.Top : Position.Left} className="!size-1.5 !border-0 !bg-ink-3" />
      <div className="flex items-center justify-between gap-2 text-[10.5px] text-ink-3">
        <span>{TYPE_LABEL[node.type] ?? node.type}</span>
        {status && status !== "unchanged" && <span className={status === "added" ? "text-risk-ok" : "text-risk-banned"}>{status}</span>}
      </div>
      <div className={cx("line-clamp-2 text-[13px] font-medium leading-snug", status === "removed" && "line-through")}>
        {node.type === "ApplicationDate" ? formatDate(node.effective_date) : node.plain_title || node.title}
      </div>
      {node.article && node.type !== "ApplicationDate" && <div className="truncate font-mono text-[10.5px] text-ink-3">{node.article}</div>}
      <Handle type="source" position={vertical ? Position.Bottom : Position.Right} className="!size-1.5 !border-0 !bg-ink-3" />
    </button>
  );
});

const nodeTypes = { legal: LegalNodeCard };

// Card geometry used by the layout (px at zoom 1).
const CARD_W = 204, CARD_H = 84, COL_STEP = 262, ROW_STEP = 100;
const GRID_W = 184, GRID_STEP_X = 202, GRID_STEP_Y = 100, BAND_GAP = 60;
// Below this zoom a left-to-right layout gets hard to read, so dense graphs switch to top-to-bottom.
const READABLE_ZOOM = 0.72;

/**
 * Article nodes that are only reached by a duty's DEFINED_IN edge repeat the citation the duty card
 * already prints. In dense graphs they are folded into the duty card; nothing else is hidden.
 */
function foldCitationLeaves(nodes: GraphNode[], edges: GraphEdge[]) {
  const duties = nodes.filter((n) => n.type === "Obligation").length;
  if (duties < 6) return { nodes, edges, folded: 0 };
  const type = new Map(nodes.map((n) => [n.id, n.type]));
  const fold = new Set(nodes.filter((n) => n.type === "Article").map((n) => n.id));
  for (const e of edges) {
    if (fold.has(e.from)) fold.delete(e.from);
    if (fold.has(e.to) && !(e.type === "DEFINED_IN" && type.get(e.from) === "Obligation")) fold.delete(e.to);
  }
  return {
    nodes: nodes.filter((n) => !fold.has(n.id)),
    edges: edges.filter((e) => !fold.has(e.from) && !fold.has(e.to)),
    folded: fold.size,
  };
}

type Placed = { node: GraphNode; x: number; y: number; compact: boolean };

function layoutHorizontal(bands: GraphNode[][]): { placed: Placed[]; width: number; height: number } {
  const tallest = Math.max(1, ...bands.map((b) => b.length));
  const placed: Placed[] = [];
  bands.forEach((band, col) => {
    const offset = ((tallest - band.length) * ROW_STEP) / 2;
    band.forEach((node, row) => placed.push({ node, x: col * COL_STEP, y: offset + row * ROW_STEP, compact: false }));
  });
  return { placed, width: (bands.length - 1) * COL_STEP + CARD_W, height: (tallest - 1) * ROW_STEP + CARD_H };
}

function layoutVertical(bands: GraphNode[][], perRow: number): { placed: Placed[]; width: number; height: number } {
  const placed: Placed[] = [];
  let y = 0;
  let width = CARD_W;
  // Each band becomes one or more centred rows; big bands (the duties) wrap into a compact grid.
  const rows = bands.map((band) => {
    const compact = band.length > perRow;
    const per = compact ? Math.ceil(band.length / Math.ceil(band.length / perRow)) : band.length;
    const stepX = compact ? GRID_STEP_X : COL_STEP - 30;
    const w = compact ? GRID_W : CARD_W;
    width = Math.max(width, (Math.min(per, band.length) - 1) * stepX + w);
    return { band, compact, per, stepX, w };
  });
  for (const { band, compact, per, stepX, w } of rows) {
    const lines = Math.ceil(band.length / per);
    for (let line = 0; line < lines; line++) {
      const items = band.slice(line * per, line * per + per);
      const lineWidth = (items.length - 1) * stepX + w;
      const x0 = (width - lineWidth) / 2;
      items.forEach((node, i) => placed.push({ node, x: x0 + i * stepX, y, compact }));
      y += compact ? GRID_STEP_Y : ROW_STEP;
    }
    y += BAND_GAP - (compact ? GRID_STEP_Y - CARD_H : ROW_STEP - CARD_H);
  }
  return { placed, width, height: Math.max(CARD_H, y - BAND_GAP) };
}

export default function EvidenceGraph({ nodes: rawNodes, edges: rawEdges, asOf, highlightIds, height = 460, label }: {
  nodes: GraphNode[]; edges: GraphEdge[]; asOf?: string; highlightIds?: string[]; height?: number; label: string;
}) {
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const frame = useRef<HTMLDivElement>(null);
  const [frameWidth, setFrameWidth] = useState(1000);
  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setFrameWidth(Math.round(entry.contentRect.width)));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const { flowNodes, flowEdges, vertical, frameHeight, folded } = useMemo(() => {
    const { nodes, edges, folded } = foldCitationLeaves(rawNodes, rawEdges);
    const byColumn = new Map<number, GraphNode[]>();
    for (const node of nodes) {
      const col = columnOf(node.type);
      byColumn.set(col, [...(byColumn.get(col) ?? []), node]);
    }
    // Compact the layout: only columns that hold nodes take space.
    const bands = [...byColumn.keys()].sort((a, b) => a - b).map((col) =>
      [...(byColumn.get(col) ?? [])].sort((a, b) => (a.article || a.id).localeCompare(b.article || b.id, undefined, { numeric: true })));

    const usable = Math.max(280, frameWidth - 48);
    const horizontal = layoutHorizontal(bands);
    const fitH = Math.min(usable / horizontal.width, (height - 48) / horizontal.height, 1);
    const vertical = fitH < READABLE_ZOOM;
    const perRow = Math.max(2, Math.floor((usable / 0.86 - GRID_W) / GRID_STEP_X) + 1);
    const chosen = vertical ? layoutVertical(bands, perRow) : horizontal;
    // A vertical graph gets the height it needs at a readable zoom instead of being squeezed.
    const zoom = Math.min(1, usable / chosen.width);
    const frameHeight = vertical ? Math.min(1100, Math.max(height, Math.ceil(chosen.height * zoom + 56))) : height;

    const flowNodes: Node<Data>[] = chosen.placed.map(({ node, x, y, compact }) => ({
      id: node.id, type: "legal", position: { x, y }, draggable: false,
      data: {
        node, vertical, compact, onSelect: setSelected,
        dim: Boolean(asOf && node.effective_date && node.effective_date > asOf),
        highlight: Boolean(highlightIds?.includes(node.id)),
      },
    }));
    const ids = new Set(nodes.map((n) => n.id));
    const type = new Map(nodes.map((n) => [n.id, n.type]));
    const band = new Map(nodes.map((n) => [n.id, columnOf(n.type)]));
    const flowEdges: Edge[] = edges.filter((e) => ids.has(e.from) && ids.has(e.to)).map((edge, i) => {
      const hot = Boolean(highlightIds?.includes(edge.from) && highlightIds?.includes(edge.to));
      const changed = Boolean(edge.status && edge.status !== "unchanged");
      // Duty edges repeat by the dozen; their type is in the legend, so only the structural ones carry a label.
      const bulk = type.get(edge.from) === "Obligation" || type.get(edge.to) === "Obligation";
      const color = edge.status === "added" ? "#0f6e66" : edge.status === "removed" ? "#9b1c3a" : hot ? "#d99a06" : "#b7bfcd";
      return {
        id: `${edge.from}-${edge.type}-${edge.to}-${i}`, source: edge.from, target: edge.to,
        // In the vertical layout an edge inside one band is a short hop between neighbours: no room for a label.
        label: (hot || changed) && !(vertical && (bulk || band.get(edge.from) === band.get(edge.to))) ? edge.type : undefined,
        type: "smoothstep", animated: edge.status === "added" && !bulk,
        className: "edge-draw",
        style: {
          stroke: color, strokeWidth: hot || (changed && !bulk) ? 2.2 : bulk && vertical ? 1 : 1.3,
          strokeOpacity: bulk && vertical && !hot ? 0.55 : 1,
          strokeDasharray: edge.status === "removed" ? "4 4" : undefined,
        },
        labelStyle: { fontSize: 9.5, fill: "#66718c", fontFamily: "var(--font-mono)" },
        labelBgStyle: { fill: "#f6f7f9" },
      };
    });
    return { flowNodes, flowEdges, vertical, frameHeight, folded };
  }, [rawNodes, rawEdges, asOf, highlightIds, frameWidth, height]);

  // The frame is measured after the first paint, so fit again whenever the layout or the frame changes.
  const [flow, setFlow] = useState<ReactFlowInstance<Node<Data>, Edge> | null>(null);
  // A vertical graph's frame is then trimmed to the measured cards, so no empty band is left below.
  const [measured, setMeasured] = useState<number | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => setMeasured(null), [flowNodes]);
  const shownHeight = vertical && measured ? measured : frameHeight;
  useEffect(() => {
    if (!flow) return;
    const id = requestAnimationFrame(() => {
      if (vertical && measured === null) {
        const bounds = flow.getNodesBounds(flow.getNodes());
        if (bounds.width > 0) {
          const zoom = Math.min(1, (frameWidth - 48) / bounds.width);
          setMeasured(Math.min(1100, Math.max(Math.min(height, 360), Math.ceil(bounds.height * zoom + 48))));
          return;
        }
        // Cards are not measured yet: look again shortly.
        if (tick < 20) { setTimeout(() => setTick((t) => t + 1), 60); return; }
      }
      void flow.fitView({ padding: "24px", minZoom: 0.25, maxZoom: 1 });
    });
    return () => cancelAnimationFrame(id);
  }, [flow, flowNodes, frameWidth, frameHeight, vertical, measured, height, tick]);

  return (
    <div>
      <div ref={frame} className="relative overflow-hidden rounded-2xl bg-paper ring-1 ring-line" style={{ height: shownHeight }} role="figure" aria-label={label}>
        <ReactFlow
          key={vertical ? "v" : "h"}
          nodes={flowNodes}
          edges={flowEdges}
          nodeTypes={nodeTypes}
          onInit={setFlow}
          fitView
          fitViewOptions={{ padding: "24px", minZoom: 0.25, maxZoom: 1 }}
          minZoom={0.2}
          maxZoom={1.6}
          zoomOnScroll={false}
          preventScrolling={false}
          zoomOnPinch
          nodesConnectable={false}
          proOptions={{ hideAttribution: true }}
        >
          <Background gap={22} size={1} color="#d5dae3" />
          <Controls showInteractive={false} position="top-right" className="!shadow-sm" aria-label="Zoom controls" />
        </ReactFlow>

        {selected && (
          <div className="absolute bottom-3 left-3 right-3 z-10 rounded-xl bg-card p-4 shadow-lg ring-1 ring-line sm:left-auto sm:w-80" role="dialog" aria-label="Node details">
            <div className="flex items-start justify-between gap-3">
              <div className="text-[11.5px] text-ink-3">{TYPE_LABEL[selected.type] ?? selected.type}</div>
              <button onClick={() => setSelected(null)} className="text-[12px] text-ink-3 hover:text-ink" aria-label="Close details">Close</button>
            </div>
            <div className="mt-1 text-[14px] font-medium">{selected.plain_title || selected.title}</div>
            {selected.title !== selected.plain_title && <div className="mt-0.5 text-[12.5px] text-ink-3">{selected.title}</div>}
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[12.5px]">
              {selected.article && <><dt className="text-ink-3">Source</dt><dd className="font-mono">{selected.article}</dd></>}
              {selected.effective_date && <><dt className="text-ink-3">Applies from</dt><dd>{formatDate(selected.effective_date, true)}</dd></>}
              <dt className="text-ink-3">Node id</dt><dd className="truncate font-mono">{selected.id}</dd>
            </dl>
            {selected.eurlex_url && (
              <a href={selected.eurlex_url} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1 text-[13px] font-medium text-ink underline underline-offset-2">
                Read it on EUR-Lex <ExternalLink className="size-3.5" aria-hidden />
              </a>
            )}
          </div>
        )}
      </div>
      {folded > 0 && (
        <p className="mt-2 text-[12px] text-ink-3">
          {folded} Article {folded === 1 ? "node is" : "nodes are"} folded into the duty cards: each duty shows the article that defines it.
        </p>
      )}
    </div>
  );
}