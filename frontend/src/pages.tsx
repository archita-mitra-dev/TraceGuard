import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, BASE, qs, useApi } from "./api";
import { Pager, Panel, Sev, State, Table, when, type Col } from "./ui";

const Chart = ({ data, x = "window_start" }: { data: any[]; x?: string }) =>
  data.length ? (
    <ResponsiveContainer width="100%" height={180}>
      <BarChart data={data}>
        <XAxis dataKey={x} tickFormatter={(v) => String(v).slice(5, 16).replace("T", " ")} stroke="var(--text-3)" />
        <YAxis allowDecimals={false} width={32} stroke="var(--text-3)" />
        <Tooltip contentStyle={{ background: "var(--elevated)", border: "1px solid var(--border)" }} />
        <Bar dataKey="count" fill="var(--accent)" isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  ) : <p className="text-fg3">No data yet.</p>;

export function Upload({ path, accept, format }: { path: string; accept: string; format?: boolean }) {
  const cache = useQueryClient();
  const formats = useApi(format ? "/logs-formats" : null);
  const m = useMutation({
    mutationFn: (body: FormData) => api(path, { method: "POST", body }),
    onSuccess: () => cache.invalidateQueries(),
  });
  return (
    <form className="flex flex-wrap gap-2 items-center" onSubmit={(e) => { e.preventDefault(); m.mutate(new FormData(e.currentTarget)); }}>
      <input type="file" name="file" accept={accept} required aria-label="File" />
      {format && (
        <select name="format" className="field" aria-label="Log format">
          <option value="auto">Detect format</option>
          {(formats.data?.formats ?? []).filter((f: any) => (f.id ?? f) !== "auto").map((f: any) => <option key={f.id ?? f} value={f.id ?? f}>{f.label ?? f.id ?? f}</option>)}
        </select>
      )}
      <button className="btn" disabled={m.isPending}>{m.isPending ? "Uploading…" : "Upload"}</button>
      <span role="status" className={m.error ? "text-critical" : "text-success"}>
        {m.error?.message ?? (m.data && (m.data.parsed !== undefined
          ? `Parsed ${m.data.parsed}, skipped ${m.data.skipped}, format ${m.data.detected_format}`
          : `Added ${m.data.executions} test runs`))}
      </span>
    </form>
  );
}

export function Dashboard() {
  const sum = useApi("/logs/summary"), trend = useApi("/errors/trends"), top = useApi("/errors/groups?page_size=5");
  const an = useApi("/anomalies?page_size=1"), flaky = useApi("/tests/flaky"), inc = useApi("/incidents?page_size=5");
  const stats = [
    ["Log entries", sum.data?.total], ["Error groups", sum.data?.error_group_count], ["Critical logs", sum.data?.by_severity.critical],
    ["Anomalies", an.data?.total], ["Flaky tests", flaky.data?.length],
  ];
  return (
    <>
      <dl className="grid grid-cols-2 md:grid-cols-5 border border-line rounded-md bg-surface">
        {stats.map(([k, v]) => <div key={k} className="p-3"><dt className="text-fg2">{k}</dt><dd className="text-xl font-semibold">{v ?? "–"}</dd></div>)}
      </dl>
      <Panel title="Error frequency (UTC, hourly)"><State q={trend}>{(d) => <Chart data={d} />}</State></Panel>
      <div className="grid lg:grid-cols-2 gap-3">
        <Panel title="Severity"><State q={sum}>{(d) => <Chart x="name" data={Object.entries(d.by_severity).map(([name, count]) => ({ name, count }))} />}</State></Panel>
        <Panel title="Log volume by service"><State q={sum}>{(d) => <Chart x="name" data={d.by_service} />}</State></Panel>
        <Panel title="Top recurring errors"><State q={top}>{(d) => <Table rows={d.items} cols={[["Error", (r) => <Link to={`/groups?id=${r.id}`}>{r.title}</Link>], ["Count", (r) => r.occurrence_count]]} />}</State></Panel>
        <Panel title="Recent incidents"><State q={inc}>{(d) => <Table rows={d.items} cols={[["Incident", (r) => <Link to={`/incidents?id=${r.id}`}>{r.title}</Link>], ["Severity", (r) => <Sev s={r.severity} />]]} />}</State></Panel>
      </div>
    </>
  );
}

function List({ path, cols, filters, onRow }: { path: string; cols: Col[]; filters?: boolean; onRow?: (r: any) => void }) {
  const [params] = useSearchParams();
  const [f, setF] = useState({ q: params.get("q") ?? "", severity: "", service: "", environment: "", start: "", end: "" });
  const [page, setPage] = useState(1);
  const list = useApi(path + qs({ ...(filters ? f : {}), page }));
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
          {path === "/logs" && <>
            <input className="field" placeholder="Environment" aria-label="Environment" value={f.environment} onChange={(e) => set("environment", e.target.value)} />
            <label>From (UTC) <input className="field" type="datetime-local" value={f.start} onChange={(e) => set("start", e.target.value)} /></label>
            <label>To (UTC) <input className="field" type="datetime-local" value={f.end} onChange={(e) => set("end", e.target.value)} /></label>
          </>}
        </div>
      )}
      <State q={list}>{(d) => <><Table rows={d.items} cols={cols} onRow={onRow} /><Pager data={d} page={page} setPage={setPage} /></>}</State>
    </>
  );
}

const useSelected = () => {
  const [p, setP] = useSearchParams();
  return [p.get("id"), (r: any) => setP({ id: r.id })] as const;
};
const Pre = ({ children }: { children: string }) => <pre className="overflow-x-auto bg-elevated p-2 rounded text-xs font-mono">{children}</pre>;
const logCols: Col[] = [["Message", (r) => r.message], ["Time (UTC)", (r) => when(r.timestamp)], ["Severity", (r) => <Sev s={r.severity} />], ["Service", (r) => r.service ?? "unknown"]];

export function Logs() {
  const [id, open] = useSelected();
  const q = useSearchParams()[0].get("q") ?? "";
  const one = useApi(id && `/logs/${id}`);
  return (
    <>
      <Panel title="Upload logs"><Upload path="/logs/upload" accept=".log,.txt,.out,.json,.jsonl,.ndjson" format /></Panel>
      {id && <Panel title="Log entry"><State q={one}>{(d) => <><Pre>{d.raw}</Pre>{d.stack_trace && <Pre>{d.stack_trace}</Pre>}</>}</State></Panel>}
      <Panel title="Logs"><List key={q} path="/logs" cols={logCols} filters onRow={open} /></Panel>
    </>
  );
}

export function Groups() {
  const [id, open] = useSelected();
  const one = useApi(id && `/errors/groups/${id}`);
  return (
    <>
      {id && (
        <Panel title="Error group">
          <State q={one}>{(d) => (
            <div className="space-y-2">
              <p className="font-semibold">{d.title}</p>
              <p className="text-fg2">Fingerprint {d.fingerprint}. Services: {d.services.join(", ") || "unknown"}. First {when(d.first_seen)}, last {when(d.last_seen)}.</p>
              <Chart data={d.timeline} />
              {d.representative_stack && <Pre>{d.representative_stack}</Pre>}
              <Table rows={d.sample_logs} cols={logCols} />
            </div>
          )}</State>
        </Panel>
      )}
      <Panel title="Error groups">
        <List path="/errors/groups" filters onRow={open} cols={[["Error", (r) => r.title], ["Count", (r) => r.occurrence_count], ["Severity", (r) => <Sev s={r.severity} />], ["Services", (r) => r.services.join(", ")], ["Last seen", (r) => when(r.last_seen)]]} />
      </Panel>
    </>
  );
}

const plusHour = (s: string) => new Date(Date.parse(s.slice(0, 19) + "Z") + 3600e3).toISOString().slice(0, 16);

export const Anomalies = () => (
  <Panel title="Anomalies">
    <List path="/anomalies" cols={[
      ["Hour (UTC)", (r) => when(r.window_start)], ["Severity", (r) => <Sev s={r.severity} />], ["Service", (r) => r.service ?? "unknown"],
      ["Observed / average", (r) => `${r.observed} / ${r.baseline_mean.toFixed(1)}`],
      ["Why it was flagged", (r) => <>{r.explanation} <Link className="text-accent" to={`/groups?id=${r.error_group_id}`}>View group</Link></>],
      ["Action", (r) => <Link className="text-accent" to={`/incidents?start=${r.window_start.slice(0, 16)}&end=${plusHour(r.window_start)}`}>Create incident</Link>],
    ]} />
  </Panel>
);

export function Tests() {
  const [id, open] = useSelected();
  const one = useApi(id && `/tests/${id}`);
  return (
    <>
      <Panel title="Upload JUnit report"><Upload path="/tests/upload" accept=".xml" /></Panel>
      {id && (
        <Panel title="Test history">
          <State q={one}>{(d) => <><p>{d.name}: {d.explanation}</p><Table rows={d.history} cols={[["Run (UTC)", (r) => when(r.executed_at)], ["Status", (r) => r.status], ["Seconds", (r) => r.duration_seconds], ["Message", (r) => r.message ?? ""]]} /></>}</State>
        </Panel>
      )}
      <Panel title="Tests">
        <List path="/tests" onRow={open} cols={[["Test", (r) => `${r.class_name}.${r.name}`], ["Classification", (r) => r.classification.replace("_", " ")], ["Failure rate", (r) => `${Math.round(r.failure_rate * 100)}%`], ["Flips", (r) => r.transitions], ["Runs", (r) => r.total]]} />
      </Panel>
    </>
  );
}

export function Incidents() {
  const [id, open] = useSelected();
  const [p] = useSearchParams();
  const cache = useQueryClient();
  const report = useApi(id && `/incidents/${id}/report`);
  const create = useMutation({
    mutationFn: (body: object) => api("/incidents", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    onSuccess: (r) => { cache.invalidateQueries(); open(r); },
  });
  return (
    <>
      <Panel title="New incident (times in UTC)">
        <form key={p.toString()} className="flex flex-wrap gap-2 items-center" onSubmit={(e) => { e.preventDefault(); create.mutate(Object.fromEntries(new FormData(e.currentTarget))); }}>
          <input className="field" name="title" placeholder="Title" aria-label="Title" required />
          <input className="field" name="start" type="datetime-local" aria-label="Start" defaultValue={p.get("start") ?? ""} required />
          <input className="field" name="end" type="datetime-local" aria-label="End" defaultValue={p.get("end") ?? ""} required />
          <button className="btn" disabled={create.isPending}>Create incident</button>
          {create.error && <span role="alert" className="text-critical">{create.error.message}</span>}
        </form>
      </Panel>
      {id && (
        <Panel title="Report">
          <State q={report}>{(r) => (
            <div className="space-y-2">
              <p className="font-semibold">{r.title} (<Sev s={r.severity} />, confidence {r.confidence})</p>
              <p className="text-fg2">{r.occurrences} errors in {r.affected_services.join(", ") || "unknown services"}</p>
              {[["Symptoms", r.symptoms], ["Possible causes", r.possible_causes], ["Investigate", r.investigation_steps]].map(([h, items]: any) => (
                <div key={h}><h3 className="font-medium">{h}</h3><ul className="list-disc pl-5">{items.map((x: string) => <li key={x}>{x}</li>)}</ul></div>
              ))}
              <h3 className="font-medium">Timeline and evidence</h3>
              <Table rows={r.timeline} cols={[["Time (UTC)", (e) => when(e.time)], ["Type", (e) => e.kind], ["Detail", (e) => <span className="font-mono text-xs break-all">{e.detail}</span>]]} />
              <p className="flex gap-4 text-accent">
                <a href={`${BASE}/incidents/${id}/report?format=markdown`} target="_blank" rel="noreferrer">Open Markdown</a>
                <a href={`${BASE}/incidents/${id}/report`} target="_blank" rel="noreferrer">Open JSON</a>
              </p>
            </div>
          )}</State>
        </Panel>
      )}
      <Panel title="Incidents"><List path="/incidents" onRow={open} cols={[["Title", (r) => r.title], ["Severity", (r) => <Sev s={r.severity} />], ["Started", (r) => when(r.started_at)], ["Errors", (r) => r.occurrence_count]]} /></Panel>
    </>
  );
}

export const Landing = () => (
  <div className="max-w-2xl mx-auto p-6 py-16 space-y-4">
    <h1 className="text-3xl font-semibold leading-tight">Your logs have answers. TraceGuard finds the patterns.</h1>
    <p className="text-fg2">Turn raw application logs into failure intelligence: group recurring errors, detect spikes, spot flaky tests and investigate faster.</p>
    <ol className="list-decimal pl-5"><li>Upload logs or JUnit reports.</li><li>Review grouped errors and anomalies.</li><li>Create an incident report with evidence.</li></ol>
    <Link className="btn inline-block" to="/dashboard">Open dashboard</Link>
  </div>
);
