"use client";

import EvidenceGraph from "../EvidenceGraph";
import { AgentPanel, Capabilities, QueryList, Results, StorePanel } from "../Judge";
import { ms } from "@/lib/format";
import type { ScreenResponse } from "@/lib/types";
import Coverage from "./Coverage";
import ExhaustiveParity from "./ExhaustiveParity";
import Fold from "./Fold";
import LlmBaseline from "./LlmBaseline";

/**
 * The result's evidence page: the graph behind this answer, large and first; then the checks, each one
 * folded to a single row until opened. The queries that produced the answer start open.
 */
export default function HoodPanel({ screen, asOf }: { screen: ScreenResponse; asOf?: string }) {
  const graph = screen.evidence_graph.main_chain;
  const path = screen.verdict?.evidence?.path_node_ids;
  const p = screen.provenance;
  return (
    <div className="space-y-10">
      <section aria-labelledby="hood-graph">
        <h2 id="hood-graph" className="display text-center text-[28px] leading-tight text-ink sm:text-[40px]">The evidence for this answer</h2>
        <p className="mx-auto mt-2 max-w-[48ch] text-center text-[15.5px] text-ink-2">Each box is a stored node; the gold line is the path that proves the verdict.</p>
        <div className="mt-8">
          <EvidenceGraph nodes={graph.nodes} edges={graph.edges} asOf={asOf} highlightIds={path} height={620} label="Evidence graph for this answer" />
        </div>
      </section>
      <div className="space-y-3">
        <Fold title="The queries behind it" meta={`${p.query_count} queries, ${ms(p.total_ms)}`} open>
          <QueryList provenance={p} />
        </Fold>
        <Fold title="The store that answered" hint="One file, opened read-only, checked against its source."><StorePanel /></Fold>
        <Fold title="Official text coverage" hint="How much of the EUR-Lex text is in the graph."><Coverage bare /></Fold>
        <Fold title="Two engines, every combination" hint="The app's engine against an independent one."><ExhaustiveParity bare /></Fold>
        <Fold title="Measured results" hint="Scores on the evaluation set, with the command to reproduce each."><Results /></Fold>
        <Fold title="AI alone vs ActPath" hint="The same cases answered by general-purpose models."><LlmBaseline bare /></Fold>
        <Fold title="Relate features used"><Capabilities /></Fold>
        <Fold title="Ask the graph with an agent" hint="Relate's read-only MCP server."><AgentPanel /></Fold>
      </div>
    </div>
  );
}
