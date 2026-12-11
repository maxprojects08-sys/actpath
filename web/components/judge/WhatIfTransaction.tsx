"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { WhatIfResponse } from "@/lib/types";
import { ErrorNote, Skeleton } from "../ui";

/* Shape of /what_if_transaction.json, written by `python -m scripts.export_what_if_transaction`. Only the
   store checksums are read from it: they are taken on the server around a run, so the page cannot see them live. */
interface WhatIfTransactionData {
  generated_by: string;
  endpoint: string;
  request: { demo_id: string; changes: Record<string, unknown>; as_of?: string };
  execution: { transaction: string; store: string; write_probe: string };
  steps: string[];
  verdict_before: string;
  verdict_after: string;
  added_duties: string[];
  removed_duties: string[];
  canonical_store: { path: string; sha256_unchanged: boolean };
  served_snapshot: { sha256_unchanged: boolean };
}

const yesNo = (value: boolean) => (value ? "yes" : "no");

/** The example request, the same one the recorded run uses. It is sent live to POST /api/what-if. */
const REQUEST = { demo_id: "cv-formatting-tool", changes: { profiles_natural_persons: true }, as_of: "2027-12-02" };

/** Judge-mode note: the what-if runs on a disposable copy inside a Relate transaction that is rolled back. */
export default function WhatIfTransaction() {
  const [live, setLive] = useState<WhatIfResponse | null>(null);
  const [record, setRecord] = useState<WhatIfTransactionData | null>(null);
  const [failed, setFailed] = useState<string | null>(null);

  const load = useCallback(() => {
    setFailed(null); setLive(null);
    api.whatIf({ demo_id: REQUEST.demo_id }, REQUEST.changes, REQUEST.as_of).then(setLive).catch((e: Error) => setFailed(e.message));
    fetch("/what_if_transaction.json")
      .then((response) => { if (!response.ok) throw new Error(String(response.status)); return response.json(); })
      .then((json: WhatIfTransactionData) => setRecord(json))
      .catch(() => setRecord(null));
  }, []);
  useEffect(load, [load]);

  const execution = live?.execution;
  const rolledBack = execution?.transaction === "rolled_back";
  const data = live && execution ? {
    execution, verdict_before: live.before.verdict?.label ?? "", verdict_after: live.after.verdict?.label ?? "",
    added: live.delta.added_duties.length, removed: live.delta.removed_duties.length,
  } : null;

  return (
    <section className="glass rounded-[36px] p-6 sm:p-10" aria-labelledby="what-if-transaction">
      <div>
        <p className="label">Expert mode</p>
        <h2 id="what-if-transaction" className="display mt-3 text-[28px] leading-tight text-ink sm:text-[36px]">
          {data && !rolledBack ? "What-if did not report a rollback" : "What-if ran in a rolled-back transaction"}
        </h2>
        <p className="mt-3 max-w-[60ch] text-[16px] leading-relaxed text-ink-2">
          Changing a fact never touches the legal graph. Both screenings run on a disposable copy of the Relate store, inside one transaction that is rolled back at the end. Below, the example system&apos;s what-if is run live against the API now, not the system on this page.
        </p>

        {failed && <div className="mt-6"><ErrorNote message={`The live what-if run failed: ${failed}`} onRetry={load} /></div>}
        {!data && !failed && <Skeleton className="mt-6 h-40 w-full" />}

        {data && (
          <div className="mt-8 grid grid-cols-1 gap-10 lg:grid-cols-2">
            <dl className="grid min-w-0 grid-cols-1 gap-x-6 gap-y-1 text-[14.5px] sm:grid-cols-[max-content_minmax(0,1fr)] sm:gap-y-2.5 [&_code]:break-all [&_code]:font-mono [&_code]:text-[13px] [&_code]:text-gold [&_dd]:mb-2 sm:[&_dd]:mb-0">
              <dt className="text-ink-3">Request</dt>
              <dd><code>POST /api/what-if</code> · demo <code>{REQUEST.demo_id}</code> · live</dd>
              <dt className="text-ink-3">Change</dt>
              <dd><code>{JSON.stringify(REQUEST.changes)}</code> · as of {REQUEST.as_of}</dd>
              <dt className="text-ink-3">Transaction</dt>
              <dd><code>{data.execution.transaction}</code></dd>
              <dt className="text-ink-3">Store</dt>
              <dd>{data.execution.store}</dd>
              <dt className="text-ink-3">Probe write</dt>
              <dd><code>{data.execution.write_probe}</code></dd>
              <dt className="text-ink-3">Verdict</dt>
              <dd>{data.verdict_before} → {data.verdict_after}</dd>
              <dt className="text-ink-3">Duties added / removed</dt>
              <dd className="tabular-nums">{data.added} / {data.removed}</dd>
              {record && <>
                <dt className="text-ink-3">{record.canonical_store.path} unchanged</dt>
                <dd>{yesNo(record.canonical_store.sha256_unchanged)} (SHA-256 before and after; recorded run)</dd>
                <dt className="text-ink-3">Served snapshot unchanged</dt>
                <dd>{yesNo(record.served_snapshot.sha256_unchanged)} (recorded run)</dd>
              </>}
            </dl>
            <div>
              <h3 className="display text-[22px] leading-tight text-ink">How it runs</h3>
              <ol className="mt-3 list-decimal space-y-2 pl-5 text-[14.5px] leading-relaxed text-ink-2 marker:font-mono marker:text-gold">
                {(record?.steps ?? []).map((step) => <li key={step}>{step}</li>)}
              </ol>
              <p className="mt-4 text-[13px] text-ink-3">
                Execution, verdicts and duty counts: this live request. Steps and store checksums: the recorded run in <code className="font-mono">public/what_if_transaction.json</code>{record && <>, from <code className="font-mono">{record.generated_by}</code></>}.
              </p>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
