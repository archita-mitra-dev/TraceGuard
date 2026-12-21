import type { ReactNode } from "react";

export const Panel = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="border border-line rounded-md bg-surface p-3 min-w-0">
    <h2 className="font-semibold mb-2">{title}</h2>
    {children}
  </section>
);

export function State({ q, children }: { q: { isPending: boolean; error: Error | null; data?: any }; children: (d: any) => ReactNode }) {
  if (q.error) return <p role="alert" className="text-critical">{q.error.message}. Check that the API is running.</p>;
  if (q.isPending) return <p className="text-fg3">Loading…</p>;
  return <>{children(q.data)}</>;
}

export type Col = [string, (row: any) => ReactNode];

export function Table({ cols, rows, onRow }: { cols: Col[]; rows: any[]; onRow?: (r: any) => void }) {
  if (!rows.length) return <p className="text-fg3 py-3">Nothing here yet. Upload data or change the filters.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <thead className="text-fg2">
          <tr>{cols.map(([h]) => <th key={h} className="py-1 pr-4 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i} className="border-t border-line align-top">
              {cols.map(([h, f], j) => (
                <td key={h} className="py-1.5 pr-4">
                  {j === 0 && onRow ? <button className="text-left hover:text-accent" onClick={() => onRow(r)}>{f(r)}</button> : f(r)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ data, page, setPage }: { data: any; page: number; setPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  return (
    <div className="flex gap-3 items-center mt-3 text-fg2">
      <button className="btn" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page} of {pages} ({data.total} total)</span>
      <button className="btn" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
    </div>
  );
}

export const Sev = ({ s }: { s: string }) => (
  <span className={{ critical: "text-critical", error: "text-error", warning: "text-warning" }[s] ?? "text-fg2"}>{s}</span>
);

export const when = (s?: string | null) => (s ? s.slice(0, 16).replace("T", " ") : "No time");
