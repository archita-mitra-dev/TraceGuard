import { Chart } from "../components/Chart";
import { DataList } from "../components/DataList";
import { Panel, Pre, Sev, State, Table } from "../components/ui";
import { useSelected } from "../hooks/useSelected";
import { useApi } from "../services/api";
import { when } from "../utils/time";
import { logCols } from "./Logs";

export function Groups() {
  const [id, open] = useSelected();
  const one = useApi(id && `/errors/groups/${id}`);
  return (
    <div className="space-y-3">
      {id && (
        <Panel title="Error group">
          <State q={one}>{(d) => (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Sev s={d.severity} />
                <p className="font-semibold text-sm">{d.title}</p>
              </div>
              <p className="text-fg2 text-xs">
                Fingerprint <code className="text-fg">{d.fingerprint}</code> · Occurrences: <strong className="text-fg">{d.occurrence_count}</strong> · Services: {d.services.join(", ") || "unknown"} · First {when(d.first_seen)} · Last {when(d.last_seen)}
              </p>
              <Chart data={d.timeline} />
              {d.grouping && (
                <div className="rounded border border-line bg-bg p-3 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-semibold text-xs">Why these errors are grouped</h3>
                    <span className="text-2xs text-fg3 font-mono">
                      cluster ≥ {d.grouping.similarity_threshold} · member ≥ {d.grouping.min_member_similarity}
                    </span>
                  </div>
                  <p className="text-xs text-fg2">{d.grouping.method}</p>
                  <div className="text-xs">
                    <span className="text-fg3">Normalized signature: </span>
                    <code className="font-mono text-fg break-all">{d.grouping.normalized_message}</code>
                  </div>
                  {d.grouping.shared_tokens?.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 text-2xs">
                      <span className="text-fg3">Shared tokens:</span>
                      {d.grouping.shared_tokens.map((tok: string) => (
                        <span key={tok} className="rounded border border-accent/30 bg-accent/10 text-accent px-1.5 py-0.5 font-mono">
                          {tok}
                        </span>
                      ))}
                    </div>
                  )}
                  {d.grouping.members?.length > 0 && (
                    <Table
                      rows={d.grouping.members}
                      cols={[
                        ["Fingerprint", (m) => <code className="font-mono text-xs">{m.fingerprint}</code>],
                        ["Normalized pattern", (m) => <span className="font-mono text-xs">{m.normalized}</span>],
                        ["Count", (m) => m.count],
                        ["Similarity", (m) => `${Math.round(m.similarity * 100)}%`],
                      ]}
                    />
                  )}
                </div>
              )}
              {d.representative_stack && (
                <div>
                  <h3 className="font-medium text-xs mb-1">Representative stack trace</h3>
                  <Pre>{d.representative_stack}</Pre>
                </div>
              )}
              <div>
                <h3 className="font-medium text-xs mb-1">Sample log entries</h3>
                <Table rows={d.sample_logs} cols={logCols} />
              </div>
            </div>
          )}</State>
        </Panel>
      )}
      <Panel title="Error groups">
        <DataList
          path="/errors/groups"
          filters
          onRow={open}
          cols={[
            ["Error", (r) => r.title],
            ["Count", (r) => r.occurrence_count],
            ["Severity", (r) => <Sev s={r.severity} />],
            ["Services", (r) => r.services.join(", ")],
            ["Last seen", (r) => when(r.last_seen)],
          ]}
        />
      </Panel>
    </div>
  );
}
