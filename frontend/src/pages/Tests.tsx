import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DataList } from "../components/DataList";
import { Upload } from "../components/Upload";
import { Badge, Panel, State, Table } from "../components/ui";
import { useSelected } from "../hooks/useSelected";
import { useApi } from "../services/api";
import { when } from "../utils/time";

const TEST_BAR_COLOR: Record<string, string> = {
  potentially_flaky: "var(--warning)",
  consistently_failing: "var(--critical)",
  stable: "var(--success)",
  insufficient_data: "var(--text-3)",
};

export function Tests() {
  const [id, open] = useSelected();
  const one = useApi(id && `/tests/${id}`);
  const chartQuery = useApi("/tests?page_size=25");
  return (
    <div className="space-y-3">
      <Panel title="Upload JUnit report"><Upload path="/tests/upload" accept=".xml" /></Panel>
      <Panel title="Failure rate by test (%)">
        <State q={chartQuery}>
          {(d) => {
            const rows = (d.items ?? []).map((t: any) => ({
              name: t.name,
              rate: Math.round(t.failure_rate * 100),
              classification: t.classification,
            }));
            if (!rows.length) return <p className="text-fg3">No test results yet.</p>;
            return (
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={rows}>
                  <XAxis dataKey="name" stroke="var(--text-3)" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
                  <YAxis domain={[0, 100]} width={36} stroke="var(--text-3)" tick={{ fontSize: 11 }} unit="%" />
                  <Tooltip
                    formatter={(v: any) => [`${v}%`, "Failure rate"]}
                    contentStyle={{ background: "var(--elevated)", border: "1px solid var(--border)", fontSize: 12 }}
                  />
                  <Bar dataKey="rate" isAnimationActive={false}>
                    {rows.map((r: any) => (
                      <Cell key={r.name} fill={TEST_BAR_COLOR[r.classification] ?? "var(--accent)"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            );
          }}
        </State>
      </Panel>
      {id && (
        <Panel title="Test history">
          <State q={one}>
            {(d) => (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-semibold">{d.class_name}.{d.name}</span>
                  <Badge value={d.classification} />
                  <span className="text-fg2">Score {d.score} · Avg {d.average_duration.toFixed(2)}s</span>
                </div>
                <p className="text-fg2 text-xs">{d.explanation}</p>
                <Table rows={d.history} cols={[["Run (UTC)", (r) => when(r.executed_at)], ["Status", (r) => r.status], ["Seconds", (r) => r.duration_seconds], ["Message", (r) => r.message ?? ""]]} />
              </div>
            )}
          </State>
        </Panel>
      )}
      <Panel title="Tests">
        <DataList
          path="/tests"
          onRow={open}
          cols={[
            ["Test", (r) => `${r.class_name}.${r.name}`],
            ["Classification", (r) => <Badge value={r.classification} />],
            ["Failure rate", (r) => `${Math.round(r.failure_rate * 100)}%`],
            ["Flips", (r) => r.transitions],
            ["Runs", (r) => r.total],
          ]}
        />
      </Panel>
    </div>
  );
}
