// The single data layer: every legal fact on screen comes from these calls to the ActPath API.
import type {
  ActNodeResponse, ActSearchResponse, AuditProfilePayload, BenchmarkResponse, DecisionLayerResponse, DemosResponse,
  DutyGroundingResponse, ExploreQueriesResponse, ExploreRunResponse, HealthResponse, IntakeResponse,
  FactReasonsResponse, LawChangeResponse, ScreenResponse, StoreStats, TimelineResponse, VerifyResponse, WhatIfResponse,
} from "./types";

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("The ActPath engine could not be reached. Check your connection and try again.", 0);
  }
  if (!response.ok) {
    let message = `The engine answered with status ${response.status}.`;
    try {
      const body = (await response.json()) as { error?: { message?: string }; detail?: unknown };
      if (body.error?.message) message = body.error.message;
    } catch { /* keep the status message */ }
    throw new ApiError(message, response.status);
  }
  const type = response.headers.get("content-type") ?? "";
  return (type.includes("application/json") ? response.json() : response.text()) as Promise<T>;
}

const post = <T,>(path: string, body: unknown) => call<T>(path, { method: "POST", body: JSON.stringify(body) });

export type ScreenInput = { demo_id: string } | { profile: AuditProfilePayload };

export const api = {
  health: () => call<HealthResponse>("/api/health"),
  demos: () => call<DemosResponse>("/api/demos"),
  benchmark: () => call<BenchmarkResponse>("/api/benchmark"),
  stats: () => call<StoreStats>("/api/graph/stats"),
  decisionLayer: () => call<DecisionLayerResponse>("/api/graph/decision-layer"),
  intake: (description: string) => post<IntakeResponse>("/api/intake", { description }),
  screen: (input: ScreenInput, asOf?: string) => post<ScreenResponse>("/api/screen", { ...input, ...(asOf ? { as_of: asOf } : {}) }),
  timeline: (input: ScreenInput) => post<TimelineResponse>("/api/timeline", input),
  whatIf: (input: ScreenInput, changes: Record<string, unknown>, asOf?: string) =>
    post<WhatIfResponse>("/api/what-if", { ...input, changes, ...(asOf ? { as_of: asOf } : {}) }),
  verify: (claimId: string) => call<VerifyResponse>(`/api/verify?claim_id=${encodeURIComponent(claimId)}`),
  checklist: (input: ScreenInput) => {
    const query = "demo_id" in input ? `demo_id=${encodeURIComponent(input.demo_id)}` : `profile=${encodeURIComponent(JSON.stringify(input.profile))}`;
    return call<string>(`/api/checklist?${query}`);
  },
  exploreQueries: () => call<ExploreQueriesResponse>("/api/explore/queries"),
  exploreRun: (queryId: string, params?: Record<string, unknown>) => post<ExploreRunResponse>("/api/explore/run", { query_id: queryId, params: params ?? {} }),
  actSearch: (q: string) => call<ActSearchResponse>(`/api/act/search?q=${encodeURIComponent(q)}`),
  actNode: (id: string) => call<ActNodeResponse>(`/api/act/node?id=${encodeURIComponent(id)}`),
  grounding: (dutyId: string) => call<DutyGroundingResponse>(`/api/duty/grounding?duty_id=${encodeURIComponent(dutyId)}`),
  heldout: () => call<{ source: string; summary: string; metrics: { label: string; count: number; total: number }[] }>("/api/heldout"),
  lawChange: (dutyIds: string[], currentDate?: string) =>
    post<LawChangeResponse>("/api/law-change", { duty_ids: dutyIds, ...(currentDate ? { current_date: currentDate } : {}) }),
  intakeReasons: () => call<FactReasonsResponse>("/api/intake/reasons"),
};
