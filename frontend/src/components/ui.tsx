import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { Col } from "../types";

export const Panel = ({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) => (
  <section className="border border-line rounded-md bg-surface p-3 min-w-0">
    <div className="flex items-center justify-between gap-2 mb-2">
      <h2 className="font-semibold text-fg">{title}</h2>
      {action}
    </div>
    {children}
  </section>
);

export function Breadcrumbs({ items }: { items: { label: string; to?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-xs text-fg2 min-w-0">
      {items.map((item, i) => (
        <span key={`${item.label}-${i}`} className="flex items-center gap-1 min-w-0">
          {i > 0 && <ChevronRight className="w-3 h-3 text-fg3 shrink-0" />}
          {item.to ? (
            <Link to={item.to} className="hover:text-fg truncate">
              {item.label}
            </Link>
          ) : (
            <span className="text-fg font-medium truncate">{item.label}</span>
          )}
        </span>
      ))}
    </nav>
  );
}

export function State({ q, children }: { q: { isPending: boolean; error: Error | null; data?: any }; children: (d: any) => ReactNode }) {
  if (q.error) return <p role="alert" className="text-critical">{q.error.message}. Check that the API is running.</p>;
  if (q.isPending) return <p className="text-fg3">Loading…</p>;
  return <>{children(q.data)}</>;
}

export function Table({ cols, rows, onRow }: { cols: Col[]; rows: any[]; onRow?: (r: any) => void }) {
  if (!rows.length) return <p className="text-fg3 py-3">Nothing here yet. Upload data or change the filters.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <thead className="text-fg2 border-b border-line">
          <tr>{cols.map(([h]) => <th key={h} className="py-1.5 pr-4 font-medium text-xs whitespace-nowrap">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i} className="border-t border-line/70 align-top hover:bg-elevated/50 transition-colors">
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
    <div className="flex gap-3 items-center mt-3 text-fg2 text-xs">
      <button className="btn" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page} of {pages} ({data.total} total)</span>
      <button className="btn" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
    </div>
  );
}

export const Sev = ({ s }: { s: string }) => {
  const tone = {
    critical: "text-critical bg-critical/10 border-critical/30",
    error: "text-error bg-error/10 border-error/30",
    warning: "text-warning bg-warning/10 border-warning/30",
    info: "text-info bg-info/10 border-info/30",
    debug: "text-fg2 bg-elevated border-line",
  }[s] ?? "text-fg2 bg-elevated border-line";
  return <span className={`inline-block rounded px-1.5 py-0.5 text-2xs font-medium border ${tone}`}>{s}</span>;
};

export const Badge = ({ value }: { value: string }) => {
  const label = value.replace(/_/g, " ");
  const tone = {
    healthy: "text-success border-success/30 bg-success/10",
    stable: "text-success border-success/30 bg-success/10",
    warning: "text-warning border-warning/30 bg-warning/10",
    potentially_flaky: "text-warning border-warning/30 bg-warning/10",
    degraded: "text-error border-error/30 bg-error/10",
    consistently_failing: "text-critical border-critical/30 bg-critical/10",
    critical: "text-critical border-critical/30 bg-critical/10",
    insufficient_data: "text-fg2 border-line bg-elevated",
  }[value] ?? "text-fg2 border-line bg-elevated";
  return <span className={`inline-block rounded px-1.5 py-0.5 text-2xs font-medium border whitespace-nowrap ${tone}`}>{label}</span>;
};

export const Pre = ({ children }: { children: string }) => (
  <pre className="overflow-x-auto bg-elevated p-2 rounded text-xs font-mono">{children}</pre>
);
