import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { qs, useApi } from "../services/api";
import type { Col } from "../types";
import { localInputToUtc } from "../utils/time";
import { Pager, State, Table } from "./ui";

export function DataList({ path, cols, filters, onRow }: { path: string; cols: Col[]; filters?: boolean; onRow?: (r: any) => void }) {
  const [params] = useSearchParams();
  const [f, setF] = useState({ q: params.get("q") ?? "", severity: "", service: "", environment: "", start: "", end: "" });
  const [page, setPage] = useState(1);
  // datetime-local values are local wall-clock; the API expects UTC ISO strings.
  const query = {
    ...f,
    start: f.start ? localInputToUtc(f.start) : "",
    end: f.end ? localInputToUtc(f.end) : "",
  };
  const list = useApi(path + qs({ ...(filters ? query : {}), page }));
  const set = (k: string, v: string) => { setF({ ...f, [k]: v }); setPage(1); };
  return (
    <>
      {filters && (
        <div className="flex flex-wrap gap-2 mb-2">
          <input className="field" placeholder="Search" aria-label="Search" value={f.q} onChange={(e) => set("q", e.target.value)} />
          <select className="field" aria-label="Severity" value={f.severity} onChange={(e) => set("severity", e.target.value)}>
            <option value="">All severities</option>
            {["debug", "info", "warning", "error", "critical"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <input className="field" placeholder="Service" aria-label="Service" value={f.service} onChange={(e) => set("service", e.target.value)} />
          {path === "/logs" && (
            <>
              <input className="field" placeholder="Environment" aria-label="Environment" value={f.environment} onChange={(e) => set("environment", e.target.value)} />
              <label>From <input className="field" type="datetime-local" value={f.start} onChange={(e) => set("start", e.target.value)} /></label>
              <label>To <input className="field" type="datetime-local" value={f.end} onChange={(e) => set("end", e.target.value)} /></label>
            </>
          )}
        </div>
      )}
      <State q={list}>{(d) => <><Table rows={d.items} cols={cols} onRow={onRow} /><Pager data={d} page={page} setPage={setPage} /></>}</State>
    </>
  );
}
