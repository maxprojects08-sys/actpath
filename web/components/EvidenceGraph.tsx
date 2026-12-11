"use client";

import { Background, Handle, Position, ReactFlow, type Edge, type Node, type NodeProps } from "@xyflow/react";
import { ExternalLink } from "lucide-react";
import { memo, useMemo, useState } from "react";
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
  node: GraphNode; dim: boolean; highlight: boolean; onSelect: (n: GraphNode) => void;
}

const LegalNodeCard = memo(function LegalNodeCard({ data }: NodeProps<Node<Data>>) {
  const { node, dim, highlight, onSelect } = data;
  const status = node.status;
  return (
    <button
      onClick={() => onSelect(node)}
      className={cx(
        "w-[204px] rounded-xl border bg-card px-3 py-2 text-left shadow-sm transition-all hover:shadow-md",
        highlight ? "border-gold ring-2 ring-gold/40" : "border-line",
        node.type === "Obligation" && !status && "border-l-[3px] border-l-gold",
        status === "added" && "border-risk-ok bg-risk-ok-soft",
        status === "removed" && "border-risk-banned/50 bg-risk-banned-soft opacity-70",
        dim && "opacity-30 grayscale",
      )}
    >
      <Handle type="target" position={Position.Left} className="!size-1.5 !border-0 !bg-ink-3" />
      <div className="flex items-center justify-between gap-2 text-[10.5px] text-ink-3">
        <span>{TYPE_LABEL[node.type] ?? node.type}</span>
        {status && status !== "unchanged" && <span className={status === "added" ? "text-risk-ok" : "text-risk-banned"}>{status}</span>}
      </div>
      <div className={cx("line-clamp-2 text-[13px] font-medium leading-snug", status === "removed" && "line-through")}>
        {node.type === "ApplicationDate" ? formatDate(node.effective_date) : node.plain_title || node.title}
      </div>
      {node.article && node.type !== "ApplicationDate" && <div className="truncate font-mono text-[10.5px] text-ink-3">{node.article}</div>}
      <Handle type="source" position={Position.Right} className="!size-1.5 !border-0 !bg-ink-3" />
    </button>
  );
});

const nodeTypes = { legal: LegalNodeCard };

export default function EvidenceGraph({ nodes, edges, asOf, highlightIds, height = 460, label }: {
  nodes: GraphNode[]; edges: GraphEdge[]; asOf?: string; highlightIds?: string[]; height?: number; label: string;
}) {
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const { flowNodes, flowEdges } = useMemo(() => {
    const byColumn = new Map<number, GraphNode[]>();
    for (const node of nodes) {
      const col = columnOf(node.type);
      byColumn.set(col, [...(byColumn.get(col) ?? []), node]);
    }
    const tallest = Math.max(1, ...[...byColumn.values()].map((c) => c.length));
    const ROW = 92;
    const flowNodes: Node<Data>[] = [];
    // Compact the layout: only columns that hold nodes take horizontal space.
    const used = [...byColumn.keys()].sort((a, b) => a - b);
    for (const [column, list] of byColumn) {
      const col = used.indexOf(column);
      const sorted = [...list].sort((a, b) => (a.article || a.id).localeCompare(b.article || b.id));
      const offset = ((tallest - sorted.length) * ROW) / 2;
      sorted.forEach((node, row) => {
        const future = Boolean(asOf && node.effective_date && node.effective_date > asOf);
        flowNodes.push({
          id: node.id, type: "legal", position: { x: col * 262, y: offset + row * ROW },
          data: { node, dim: future, highlight: Boolean(highlightIds?.includes(node.id)), onSelect: setSelected },
          draggable: false,
        });
      });
    }
    const ids = new Set(nodes.map((n) => n.id));
    const flowEdges: Edge[] = edges.filter((e) => ids.has(e.from) && ids.has(e.to)).map((edge, i) => {
      const hot = highlightIds?.includes(edge.from) && highlightIds?.includes(edge.to);
      const color = edge.status === "added" ? "#0f6e66" : edge.status === "removed" ? "#9b1c3a" : hot ? "#d99a06" : "#b7bfcd";
      return {
        id: `${edge.from}-${edge.type}-${edge.to}-${i}`, source: edge.from, target: edge.to, label: hot || (edge.status && edge.status !== "unchanged") ? edge.type : undefined,
        type: "smoothstep", animated: edge.status === "added",
        className: "edge-draw",
        style: { stroke: color, strokeWidth: hot || edge.status === "added" ? 2.2 : 1.3, strokeDasharray: edge.status === "removed" ? "4 4" : undefined },
        labelStyle: { fontSize: 9.5, fill: "#66718c", fontFamily: "var(--font-mono)" },
        labelBgStyle: { fill: "#f6f7f9" },
      };
    });
    return { flowNodes, flowEdges };
  }, [nodes, edges, asOf, highlightIds]);

  return (
    <div className="relative overflow-hidden rounded-2xl bg-paper ring-1 ring-line" style={{ height }} role="figure" aria-label={label}>
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.16, minZoom: 0.5, maxZoom: 1 }}
        minZoom={0.2}
        maxZoom={1.6}
        nodesConnectable={false}
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={22} size={1} color="#d5dae3" />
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
  );
}
