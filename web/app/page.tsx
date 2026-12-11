import { Suspense } from "react";
import App from "@/components/App";
import summary from "@/lib/summary.json";

/** Server-rendered summary for readers without JavaScript (curl, text browsers, crawlers).
 *  Every number comes from web/lib/summary.json, which scripts/export_web_summary.py writes from submission/. */
function NoScriptSummary() {
  return (
    <noscript>
      <main className="mx-auto max-w-[760px] px-6 py-12 text-ink">
        <h1 className="display text-[40px] leading-tight">Is your AI legal in the EU? ActPath</h1>
        <p className="mt-4 text-[17px] text-ink-2">
          ActPath screens an AI system against the EU AI Act. Every answer is a re-runnable Cypher path over one embedded Relate
          graph file. This page needs JavaScript for the interactive check; the key measured results are below.
        </p>
        <h2 className="display mt-8 text-[24px]">Measured results</h2>
        <p className="mt-2 text-[14px] text-ink-3">Recorded runs, copied from the reports in submission/ by {summary.generated_by}.</p>
        <table className="mt-3 w-full text-left text-[15px]">
          <tbody>
            {summary.rows.map((row) => (
              <tr key={row.label}>
                <th scope="row" className="py-1 pr-4 font-normal text-ink-2">{row.label}</th>
                <td className="py-1 font-semibold">{row.value[0]}/{row.value[1]}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <h2 className="display mt-8 text-[24px]">Links</h2>
        <ul className="mt-3 list-disc pl-6 text-[16px]">
          {summary.links.map((link) => (
            <li key={link.href}><a className="underline" href={link.href}>{link.label}</a></li>
          ))}
        </ul>
        <p className="mt-8 text-[14px] text-ink-2">Legal-information screening, not legal advice.</p>
      </main>
    </noscript>
  );
}

export default function Page() {
  return (
    <>
      <NoScriptSummary />
      <Suspense fallback={null}>
        <App />
      </Suspense>
    </>
  );
}
