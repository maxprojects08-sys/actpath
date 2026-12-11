// Turns a verdict's evidence subgraph into a readable thread: one spine of stations, with the
// remaining citations hanging off the station they connect to. Nothing here knows any legal
// content: it only reads node types and relationship types returned by the API.
import type { EvidenceEdge, EvidenceNode } from "@/lib/types";

export interface Branch { node: EvidenceNode; rel: string; outgoing: boolean; depth: number }
export interface Station {
  node: EvidenceNode;
  /** Relationship from the previous station to this one (undefined for the first). */
  relIn?: string;
  /** True when the stored edge points from this station back to the previous one. */
  reversed?: boolean;
  /** Earlier versions of this node, linked by SUPERSEDED_BY (the law moved a date). */
  supersedes: EvidenceNode[];
  branches: Branch[];
}

const MERGE = "SUPERSEDED_BY";

export function buildPath(nodes: EvidenceNode[], edges: EvidenceEdge[], order: string[] = []): Station[] {
  if (!nodes.length) return [];
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const live = edges.filter((e) => byId.has(e.from) && byId.has(e.to));
  // A superseded node is shown as the "was" of its successor rather than as a station of its own.
  const superseded = new Map<string, string>();
  for (const e of live) if (e.type === MERGE) superseded.set(e.from, e.to);
  const usable = nodes.filter((n) => !superseded.has(n.id));
  const out = new Map<string, EvidenceEdge[]>();
  for (const e of live) {
    if (e.type === MERGE || superseded.has(e.from) || superseded.has(e.to)) continue;
    out.set(e.from, [...(out.get(e.from) ?? []), e]);
  }
  // Longest directed chain (graphs here have under 30 nodes), tie-broken towards one that ends on a date.
  const rank = (ids: string[]) => ids.length * 10 + (byId.get(ids[ids.length - 1])?.type === "ApplicationDate" ? 5 : 0)
    - (order.indexOf(ids[0]) === -1 ? 0 : order.indexOf(ids[0]) / 100);
  let best: string[] = [usable[0]?.id ?? nodes[0].id];
  const walk = (id: string, trail: string[]) => {
    const next = (out.get(id) ?? []).filter((e) => !trail.includes(e.to));
    if (!next.length && rank(trail) > rank(best)) best = trail;
    for (const e of next) walk(e.to, [...trail, e.to]);
  };
  for (const n of usable) walk(n.id, [n.id]);

  const spine = new Set(best);
  const stations: Station[] = best.map((id, i) => {
    const prev = best[i - 1];
    const edge = prev ? live.find((e) => e.from === prev && e.to === id) : undefined;
    return {
      node: byId.get(id)!, relIn: edge?.type, supersedes: [...superseded].filter(([, to]) => to === id).map(([from]) => byId.get(from)!),
      branches: [],
    };
  });
  const stationOf = new Map(stations.map((s) => [s.node.id, s]));
  // Everything else attaches to its nearest placed neighbour, breadth first.
  const placed = new Map<string, { station: Station; depth: number }>(stations.map((s) => [s.node.id, { station: s, depth: 0 }]));
  stations.forEach((s) => s.supersedes.forEach((n) => placed.set(n.id, { station: s, depth: 0 })));
  let grew = true;
  while (grew) {
    grew = false;
    for (const e of live) {
      if (e.type === MERGE && (stationOf.has(e.to) || stationOf.has(e.from))) continue;
      const a = placed.get(e.from), b = placed.get(e.to);
      if (a && !b && !spine.has(e.to)) { placed.set(e.to, { station: a.station, depth: a.depth + 1 }); a.station.branches.push({ node: byId.get(e.to)!, rel: e.type, outgoing: true, depth: a.depth + 1 }); grew = true; }
      else if (b && !a && !spine.has(e.from)) { placed.set(e.from, { station: b.station, depth: b.depth + 1 }); b.station.branches.push({ node: byId.get(e.from)!, rel: e.type, outgoing: false, depth: b.depth + 1 }); grew = true; }
    }
  }
  // A second date reached the same way as the final date (the same relationship from the same station)
  // is an earlier version of it whose SUPERSEDED_BY link was not part of this subgraph: show it as "Was".
  const end = stations[stations.length - 1];
  const beforeEnd = stations[stations.length - 2];
  if (end?.node.type === "ApplicationDate" && beforeEnd && end.relIn) {
    beforeEnd.branches = beforeEnd.branches.filter((b) => {
      const twin = b.depth === 1 && b.outgoing && b.rel === end.relIn && b.node.type === "ApplicationDate" && !!b.node.effective_date && b.node.effective_date < (end.node.effective_date ?? "");
      if (twin) end.supersedes.push(b.node);
      return !twin;
    });
  }
  // Orphans (no edge to anything shown) go on the first station so no cited node disappears.
  for (const n of nodes) if (!placed.has(n.id)) stations[0].branches.push({ node: n, rel: "", outgoing: true, depth: 1 });
  return stations;
}

/** Relationship types as lower-case words: PART_OF becomes "part of". */
export function relWords(type: string | undefined) {
  return (type ?? "").toLowerCase().replace(/_/g, " ");
}
