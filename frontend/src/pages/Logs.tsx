import { Link, useSearchParams } from "react-router-dom";
import { DataList } from "../components/DataList";
import { Upload } from "../components/Upload";
import { Panel, Pre, Sev, State } from "../components/ui";
import { useSelected } from "../hooks/useSelected";
import { useApi } from "../services/api";
import type { Col } from "../types";
import { when } from "../utils/time";

export const logCols: Col[] = [
  ["Message", (r) => r.message],
  ["Time (UTC)", (r) => when(r.timestamp)],
  ["Severity", (r) => <Sev s={r.severity} />],
  ["Service", (r) => r.service ?? "unknown"],
];

export function Logs() {
  const [id, open] = useSelected();
  const q = useSearchParams()[0].get("q") ?? "";
  const one = useApi(id && `/logs/${id}`);
  return (
    <div className="space-y-3">
      <Panel title="Upload logs"><Upload path="/logs/upload" accept=".log,.txt,.out,.json,.jsonl,.ndjson" format /></Panel>
      {id && (
        <Panel title="Log entry">
          <State q={one}>
            {(d) => (
              <div className="space-y-2">
                <div className="flex flex-wrap gap-3 text-xs text-fg2">
                  <Sev s={d.severity} />
                  <span>Service: <strong className="text-fg">{d.service ?? "unknown"}</strong></span>
                  {d.environment && <span>Env: <strong className="text-fg">{d.environment}</strong></span>}
                  {d.request_id && <span className="font-mono">req={d.request_id}</span>}
                  {d.error_group && (
                    <Link to={`/groups?id=${d.error_group.id}`} className="text-accent hover:underline">
                      Group: {d.error_group.fingerprint}
                    </Link>
                  )}
                </div>
                <Pre>{d.raw}</Pre>
                {d.stack_trace && <Pre>{d.stack_trace}</Pre>}
              </div>
            )}
          </State>
        </Panel>
      )}
      <Panel title="Logs"><DataList key={q} path="/logs" cols={logCols} filters onRow={open} /></Panel>
    </div>
  );
}
