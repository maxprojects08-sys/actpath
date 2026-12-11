"use client";

import { useCallback, useEffect, useState } from "react";
import { ErrorNote, Skeleton } from "../ui";

/* Shape of /coverage.json, written by `python -m scripts.coverage_report`. */
interface Kind { key: string; kind: string; present: number; official: number; wording_exact: number; missing: string[]; present_in_annex_text?: number }
interface Grounding {
  total: number; grounded_in_official_text: number; grounded_in_paragraph_or_point: number;
  not_grounded: string[]; article_level_only: string[];
}
interface Source { celex: string; sha256: string; url: string }
interface CoverageData {
  generated_by: string;
  sources: Record<string, Source>;
  graph_version: string;
  kinds: Kind[];
  paragraph_hashes: { count: number; graph_list_sha256: string; official_list_sha256: string; list_digest_definition: string };
  grounding: Record<string, Grounding>;
}

const th = "py-2 pr-4 text-left align-bottom text-[13px] font-medium text-ink-3";
const td = "py-2.5 pr-4 align-top tabular-nums";
const panel = "glass min-w-0 rounded-[24px] p-6 sm:p-8";
const h3 = "display text-[22px] leading-tight text-ink";
const cx = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(" ");
const label = (text: string) => text.charAt(0).toUpperCase() + text.slice(1).replace(/_/g, " ");

/** Judge-mode section: how much of the official EUR-Lex text is in the graph. Mounted in judge mode. */
/** `bare` drops the section heading and introduction, for use inside a panel that already names it. */
export default function Coverage({ bare = false }: { bare?: boolean }) {
  const [data, setData] = useState<CoverageData | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(() => {
    setFailed(false);
    fetch("/coverage.json")
      .then((response) => { if (!response.ok) throw new Error(String(response.status)); return response.json(); })
      .then((json: CoverageData) => setData(json))
      .catch(() => setFailed(true));
  }, []);
  useEffect(load, [load]);

  return (
    <section {...(bare ? { "aria-label": "Official text coverage" } : { "aria-labelledby": "official-text-coverage" })}>
      <div className="grid grid-cols-1 items-end gap-x-12 gap-y-6 lg:grid-cols-12">
        {!bare && <div className="lg:col-span-7">
          <p className="label">Checked against EUR-Lex</p>
          <h2 id="official-text-coverage" className="display mt-3 text-[36px] leading-[1.05] text-ink sm:text-[52px]">Official text <span className="text-gold">coverage</span></h2>
          <p className="mt-4 max-w-[52ch] text-[17px] leading-relaxed text-ink-2">
            Each kind of provision in the official EUR-Lex text, counted in the source and in the graph, with the wording compared character for character.
          </p>
        </div>}
        {data && (
          <ul className={`glass space-y-2 rounded-[24px] px-6 py-5 text-[13.5px] text-ink-3 ${bare ? "lg:col-span-12" : "lg:col-span-5"}`}>
            {Object.entries(data.sources).map(([name, source]) => (
              <li key={name} className="min-w-0">
                <a className="inline-flex min-h-11 items-center font-medium text-gold underline decoration-gold/40 underline-offset-4 hover:decoration-gold" href={source.url} target="_blank" rel="noreferrer">CELEX {source.celex}</a>
                <span className="block break-all font-mono text-[12px]">SHA-256 {source.sha256}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="mt-10 min-w-0">
        {failed && <ErrorNote message="The coverage numbers could not be loaded." onRetry={load} />}
        {!data && !failed && <Skeleton className="h-64" />}
        {data && <Body data={data} />}
      </div>
    </section>
  );
}

function Body({ data }: { data: CoverageData }) {
  const hashes = data.paragraph_hashes;
  const annexes = data.kinds.find((k) => k.key === "annexes");
  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
      <div className={panel}>
        <h3 className={h3}>Provisions in the graph</h3>
        <div className="mt-4 overflow-x-auto focus-visible:outline-2 focus-visible:outline-gold" tabIndex={0} role="region" aria-label="Provisions in the graph, table">
        <table className="w-full min-w-[30rem] mt-0 border-t border-line text-[14.5px]">
          <thead>
            <tr className="border-b border-line">
              <th scope="col" className={th}>Kind</th>
              <th scope="col" className={`${th} text-right`}>Present</th>
              <th scope="col" className={`${th} pr-0 text-right`}>Wording identical</th>
            </tr>
          </thead>
          <tbody>
            {data.kinds.map((k) => (
              <tr key={k.key} className="border-b border-line">
                <th scope="row" className={`${td} text-left font-normal`}>{label(k.kind)}</th>
                <td className={`${td} text-right`}>{k.present} of {k.official}</td>
                <td className={`${td} pr-0 text-right`}>{k.wording_exact} of {k.present}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      {data.kinds.filter((k) => k.present_in_annex_text !== undefined).map((k) => (
        <p key={k.key} className="mt-3 max-w-[62ch] text-[14.5px] text-ink-2">
          Two separate measures. Annexes with their full text, identical to the official text: {annexes ? `${annexes.wording_exact} of ${annexes.official}` : "see the table"}. {label(k.kind)} as their own nodes: {k.present} of {k.official}; the wording of {k.present_in_annex_text} of {k.official} is inside the full annex text, so none is missing as text.
        </p>
      ))}
      {data.kinds.filter((k) => k.missing.length > 0).map((k) => (
        <details key={k.key} className="mt-3">
          <summary className="flex min-h-11 cursor-pointer items-center text-[15px] font-semibold text-ink">
            {k.present_in_annex_text !== undefined ? `${label(k.kind)} not split out as their own nodes (text in the annex)` : `${label(k.kind)} missing as separate nodes`}: {k.missing.length}
          </summary>
          <ul className="mt-2 list-disc pl-5 text-[13.5px] text-ink-2">
            {k.missing.map((m) => <li key={m}>{m}</li>)}
          </ul>
        </details>
      ))}
      </div>

      <div className={panel}>
        <h3 className={h3}>Paragraph hashes</h3>
        <p className="mt-1 max-w-[62ch] text-[14.5px] text-ink-2">
          {hashes.count} paragraphs hashed. {hashes.graph_list_sha256 === hashes.official_list_sha256
            ? "The digest of the graph list equals the digest of the official list."
            : "The digest of the graph list differs from the digest of the official list."}
        </p>
        <p className="mt-2 break-all font-mono text-[12.5px] text-ink-3">{hashes.graph_list_sha256}</p>
        <p className="mt-1 text-[13px] text-ink-3">{hashes.list_digest_definition}.</p>
      </div>

      <div className={cx(panel, "xl:col-span-2")}>
        <h3 className={h3}>Duties grounded in official text</h3>
        <ul className="mt-3 border-t border-line text-[14.5px] text-ink-2">
          {Object.entries(data.grounding).map(([name, g]) => (
            <li key={name} className="border-b border-line py-2.5">
              {label(name)}: {g.grounded_in_official_text}/{g.total} grounded in official text,{" "}
              {g.grounded_in_paragraph_or_point}/{g.total} in a paragraph or point
              {g.article_level_only.length > 0 && `; ${g.article_level_only.length} cite a whole article and are grounded in it`}
              {g.not_grounded.length > 0 && `; not grounded: ${g.not_grounded.join(", ")}`}.
            </li>
          ))}
        </ul>
        <p className="mt-3 text-[13px] text-ink-3">
          Recorded run for graph version <span className="font-mono">{data.graph_version}</span> (<span className="font-mono">public/coverage.json</span>). Reproduce: <span className="font-mono">{data.generated_by}</span>.
        </p>
      </div>
    </div>
  );
}
