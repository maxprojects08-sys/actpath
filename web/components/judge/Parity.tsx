import parity from "@/public/parity_wasm.json";

/**
 * Native vs WASM parity, from the recorded run in submission/parity_wasm.json (stable fields copied
 * to public/parity_wasm.json). The numbers come from that file, never from this component.
 */
export function paritySentence() {
  const rl = parity.ai_act_rl;
  return `${parity.identical}/${parity.total} read-only queries identical (${rl.identical}/${rl.total} also match the native .rl); recorded run, ${parity.source}`;
}

export const parityOk = parity.identical === parity.total && parity.ai_act_rl.identical === parity.ai_act_rl.total;

