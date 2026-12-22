import { Link } from "react-router-dom";
import { Chart } from "../components/Chart";
import { Badge, Panel, Sev, State, Table } from "../components/ui";
import { useApi } from "../services/api";
import type { DemoStatus } from "../types";

export function Dashboard() {
  const sum = useApi("/logs/summary");
  const trend = useApi("/errors/trends");
  const top = useApi("/errors/groups?page_size=5");
  const an = useApi("/anomalies?page_size=1");
  const flaky = useApi("/tests/flaky");
  const inc = useApi("/incidents?page_size=5");
  const demo = useApi<DemoStatus>("/demo/status");

  const stats = [
    ["Log entries", sum.data?.total],
    ["Error groups", sum.data?.error_group_count],
    ["Critical logs", sum.data?.by_severity.critical],
    ["Anomalies", an.data?.total],
    ["Flaky tests", flaky.data?.length],
  ];

  return (
    <div className="space-y-3">
      {demo.data?.seeded && (
        <div className="text-2xs text-fg2 border border-line rounded-md bg-surface px-3 py-1.5 flex items-center justify-between gap-2">
          <span>Showing metrics derived from stored records including <span className="text-warning font-medium">synthetic demo data</span>.</span>
          <Link to="/settings" className="text-accent hover:underline shrink-0">Reset demo</Link>
        </div>
      )}
      <dl className="grid grid-cols-2 md:grid-cols-5 border border-line rounded-md bg-surface divide-y md:divide-y-0 md:divide-x divide-line">
        {stats.map(([k, v]) => (
          <div key={k} className="p-3">
            <dt className="text-fg2 text-xs">{k}</dt>
            <dd className="text-xl font-semibold mt-0.5">{v ?? "–"}</dd>
          </div>
        ))}
      </dl>
      <Panel title="Error frequency (UTC, hourly)"><State q={trend}>{(d) => <Chart data={d} />}</State></Panel>
      <div className="grid lg:grid-cols-2 gap-3">
        <Panel title="Severity"><State q={sum}>{(d) => <Chart x="name" data={Object.entries(d.by_severity).map(([name, count]) => ({ name, count }))} />}</State></Panel>
        <Panel title="Log volume by service"><State q={sum}>{(d) => <Chart x="name" data={d.by_service} />}</State></Panel>
      </div>
      <Panel title="Service health overview">
        <State q={sum}>
          {(d) => (
            <Table
              rows={d.service_health ?? []}
              cols={[
                ["Service", (r) => <Link className="font-medium hover:text-accent" to={`/logs?q=${encodeURIComponent(r.service)}`}>{r.service}</Link>],
                ["Status", (r) => <Badge value={r.status} />],
                ["Logs", (r) => r.total],
                ["Warnings", (r) => r.warnings],
                ["Errors", (r) => r.errors],
                ["Critical", (r) => r.critical],
                ["Error rate", (r) => `${(r.error_rate * 100).toFixed(1)}%`],
              ]}
            />
          )}
        </State>
      </Panel>
      <div className="grid lg:grid-cols-2 gap-3">
        <Panel title="Top recurring errors"><State q={top}>{(d) => <Table rows={d.items} cols={[["Error", (r) => <Link to={`/groups?id=${r.id}`}>{r.title}</Link>], ["Count", (r) => r.occurrence_count]]} />}</State></Panel>
        <Panel title="Recent incidents"><State q={inc}>{(d) => <Table rows={d.items} cols={[["Incident", (r) => <Link to={`/incidents?id=${r.id}`}>{r.title}</Link>], ["Severity", (r) => <Sev s={r.severity} />]]} />}</State></Panel>
      </div>
    </div>
  );
}
