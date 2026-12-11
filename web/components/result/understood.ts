import type { EvidenceNode } from "@/lib/types";
import type { Understood } from "../App";

/** One fact the description settled, with where its words sit and the path station it produced. */
export interface Source {
  /** Mark number shared by the words and the station; 0 when the fact is not on the path. */
  n: number;
  fact: Understood;
  /** Character range of the phrase in the description, when the phrase is found there. */
  at?: [number, number];
  /** Id of the path node this fact led to, when it is on the verdict's path. */
  nodeId?: string;
}

const norm = (s: string) => s.toLowerCase().replace(/[\s,]+/g, " ").trim();

/** Facts settled by a flag, and the kind of path node each one leads to when it is on the path. */
const FLAG_NODE: Record<string, (n: EvidenceNode) => boolean> = {
  direct_human_interaction: (n) => n.type === "Obligation" && /^Article 50\(1\)/.test(n.article ?? ""),
  generates_synthetic_content: (n) => n.type === "Obligation" && /^Article 50\(2\)/.test(n.article ?? ""),
  emotion_recognition: (n) => n.type === "ProhibitedPractice" || (n.type === "AnnexIIIPoint" && /1\(c\)/.test(n.title)),
  biometric_categorisation: (n) => n.type === "ProhibitedPractice" || (n.type === "AnnexIIIPoint" && /1\(b\)/.test(n.title)),
  provides_gpai_model: (n) => /gpai|general-purpose/i.test(n.id + " " + n.title),
  uses_gpai_model: (n) => /gpai|general-purpose/i.test(n.id + " " + n.title),
};

function nodeFor(fact: Understood, nodes: EvidenceNode[]): EvidenceNode | undefined {
  if (fact.key === "role") return nodes.find((n) => n.type === "Role");
  if (fact.key.startsWith("use-")) {
    const code = norm(fact.key.slice(4));
    return nodes.find((n) => n.type === "AnnexIIIPoint" && (norm(n.title).endsWith(`point ${code}`) || norm(n.article ?? "").endsWith(`point ${code}`)));
  }
  if (fact.key.startsWith("ban-")) return nodes.find((n) => n.type === "ProhibitedPractice") ?? nodes.find((n) => n.id === "prohibited_practices");
  const match = FLAG_NODE[fact.key];
  return match ? nodes.find(match) : undefined;
}

/**
 * Ties each fact read from the description to its words and to the path station it produced.
 * Linked facts are numbered in reading order; a station takes the first fact that reaches it.
 */
export function linkUnderstood(text: string, facts: Understood[], pathNodes: EvidenceNode[]): Source[] {
  const lower = text.toLowerCase();
  const found = facts.map((fact) => {
    const i = fact.phrase ? lower.indexOf(fact.phrase.toLowerCase()) : -1;
    return { fact, at: i < 0 ? undefined : ([i, i + fact.phrase!.length] as [number, number]) };
  });
  found.sort((a, b) => (a.at?.[0] ?? Infinity) - (b.at?.[0] ?? Infinity));
  const taken = new Set<string>();
  const marks: [number, number][] = [];
  let n = 0;
  return found.map(({ fact, at }) => {
    // Overlapping phrases keep the first; the later fact is still listed, just not underlined twice.
    const free = at && !marks.some((m) => at[0] < m[1] && at[1] > m[0]);
    if (free) marks.push(at);
    const node = nodeFor(fact, pathNodes);
    const nodeId = node && !taken.has(node.id) ? node.id : undefined;
    if (nodeId) taken.add(nodeId);
    return { n: nodeId ? ++n : 0, fact, at: free ? at : undefined, nodeId };
  });
}
