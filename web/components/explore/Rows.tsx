import { cx } from "../ui";

/** A query value as readable text: lists become comma-separated so long paths wrap. */
export function cellText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(cellText).join(", ");
  return JSON.stringify(value);
}

/**
 * Query rows: a ruled table on wider screens; on phones each row becomes a short ruled list of
 * column and value, so nothing is cut off or needs sideways scrolling.
 */
export default function Rows({ columns, rows, limit = 20, mono = false }: {
  columns: string[]; rows: Record<string, unknown>[]; limit?: number; mono?: boolean;
}) {
  if (!columns.length) return null;
  const shown = rows.slice(0, limit);
  const value = mono ? "font-mono text-[12.5px]" : "";
  return (
    <div>
      <table className="hidden w-full text-left text-[13.5px] sm:table">
        <thead className="border-b border-white/20 text-[12.5px] text-ink-3"><tr>{columns.map((c) => <th key={c} className="py-2 pr-4 font-mono font-medium">{c}</th>)}</tr></thead>
        <tbody>
          {shown.map((row, i) => (
            <tr key={i} className="border-b border-line">
              {columns.map((c) => <td key={c} className={cx("max-w-[28rem] py-2 pr-4 align-top [overflow-wrap:anywhere]", value)}>{cellText(row[c])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <ol className="border-t border-white/20 sm:hidden">
        {shown.map((row, i) => (
          <li key={i} className="border-b border-line py-2.5">
            <dl className="grid grid-cols-[minmax(0,6.5rem)_minmax(0,1fr)] gap-x-3 gap-y-1 text-[14px]">
              {columns.map((c) => (
                <div key={c} className="contents">
                  <dt className="truncate font-mono text-[12px] leading-6 text-ink-3">{c}</dt>
                  <dd className={cx("leading-6 text-ink [overflow-wrap:anywhere]", value)}>{cellText(row[c])}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ol>
      {rows.length > limit && <p className="mt-2 text-[13px] text-ink-3">First {limit} of {rows.length} rows.</p>}
    </div>
  );
}
