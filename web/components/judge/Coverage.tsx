"use client";

import { useCallback, useEffect, useState } from "react";

/* Shape of /coverage.json, written by `python -m scripts.coverage_report`. */
interface Kind { key: string; kind: string; present: number; official: number; wording_exact: number; missing: string[] }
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
const label = (text: string) => text.charAt(0).toUpperCase() + text.slice(1).replace(/_/g, " ");

/** Judge-mode section: how much of the official EUR-Lex text is in the graph. Self-contained; not mounted yet. */
export default function Coverage() {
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
    <section className="mx-auto max-w-6xl px-5 pt-20 sm:px-8" aria-labelledby="official-text-coverage">
      <div className="grid grid-cols-1 gap-x-12 gap-y-6 border-t border-line pt-8 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <h2 id="official-text-coverage" className="display text-[28px] font-semibold leading-tight">Official text coverage</h2>
          <p className="mt-2 max-w-[40ch] text-[16px] text-ink-2">
            Each kind of provision in the official EUR-Lex text, counted in the source and in the graph, with the wording compared character for character.
          </p>
          {data && (
            <ul className="mt-4 space-y-1 text-[13px] text-ink-3">
              {Object.entries(data.sources).map(([name, source]) => (
                <li key={name}>
                  <a className="underline" href={source.url}>{source.celex}</a>{" "}
                  <span className="break-all font-mono text-[12px]">SHA-256 {source.sha256}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="min-w-0 lg:col-span-7">
          {failed && (
            <p role="alert" className="text-[14.5px] text-ink-2">
              The coverage numbers could not be loaded.{" "}
              <button type="button" className="underline" onClick={load}>Retry</button>
            </p>
          )}
          {!data && !failed && <div className="h-64 animate-pulse rounded bg-line" aria-hidden="true" />}
          {data && <Body data={data} />}
        </div>
      </div>
    </section>
  );
}

function Body({ data }: { data: CoverageData }) {
  const hashes = data.paragraph_hashes;
  return (
    <div className="space-y-10">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[30rem] border-t border-ink text-[14.5px]">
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

      {data.kinds.filter((k) => k.missing.length > 0).map((k) => (
        <details key={k.key} className="border-t border-line pt-3">
          <summary className="cursor-pointer text-[15px] font-semibold">
            {label(k.kind)} missing as separate nodes: {k.missing.length}
          </summary>
          <ul className="mt-2 list-disc pl-5 text-[13.5px] text-ink-2">
            {k.missing.map((m) => <li key={m}>{m}</li>)}
          </ul>
        </details>
      ))}

      <div>
        <h3 className="text-[17px] font-semibold">Paragraph hashes</h3>
        <p className="mt-1 max-w-[62ch] text-[14.5px] text-ink-2">
          {hashes.count} paragraphs hashed. {hashes.graph_list_sha256 === hashes.official_list_sha256
            ? "The digest of the graph list equals the digest of the official list."
            : "The digest of the graph list differs from the digest of the official list."}
        </p>
        <p className="mt-2 break-all font-mono text-[12.5px] text-ink-3">{hashes.graph_list_sha256}</p>
        <p className="mt-1 text-[13px] text-ink-3">{hashes.list_digest_definition}.</p>
      </div>

      <div>
        <h3 className="text-[17px] font-semibold">Duties grounded in official text</h3>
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
          Graph version <span className="font-mono">{data.graph_version}</span>. Reproduce: <span className="font-mono">{data.generated_by}</span>.
        </p>
      </div>
    </div>
  );
}
