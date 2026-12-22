import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { DataList } from "../components/DataList";
import { Panel, Sev, State, Table } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useSelected } from "../hooks/useSelected";
import { api, BASE, useApi } from "../services/api";
import { localInputToUtc, toLocalInput, when } from "../utils/time";

export function Incidents() {
  const [id, open] = useSelected();
  const [p] = useSearchParams();
  const cache = useQueryClient();
  const toast = useToast();
  const report = useApi(id && `/incidents/${id}/report`);
  const create = useMutation({
    mutationFn: (body: object) => api("/incidents", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    onSuccess: (r) => {
      cache.invalidateQueries();
      toast(`Incident "${r.title}" created.`, "success");
      open(r);
    },
    onError: (e: Error) => toast(e.message, "error"),
  });
  return (
    <div className="space-y-3">
      <Panel title="New incident (times in your local timezone)">
        <form key={p.toString()} className="flex flex-wrap gap-2 items-center" onSubmit={(e) => {
          e.preventDefault();
          const body = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
          body.start = localInputToUtc(body.start);
          body.end = localInputToUtc(body.end);
          create.mutate(body);
        }}>
          <input className="field" name="title" placeholder="Title" aria-label="Title" required />
          <input className="field" name="start" type="datetime-local" aria-label="Start" defaultValue={p.get("start") ? toLocalInput(p.get("start")!) : ""} required />
          <input className="field" name="end" type="datetime-local" aria-label="End" defaultValue={p.get("end") ? toLocalInput(p.get("end")!) : ""} required />
          <button className="btn" disabled={create.isPending}>Create incident</button>
          {create.error && <span role="alert" className="text-critical">{create.error.message}</span>}
        </form>
      </Panel>
      {id && (
        <Panel title="Report">
          <State q={report}>{(r) => (
            <div className="space-y-2">
              <p className="font-semibold flex items-center gap-2">{r.title} <Sev s={r.severity} /> <span className="text-xs font-normal text-fg2">confidence: {r.confidence}</span></p>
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
      <Panel title="Incidents">
        <DataList
          path="/incidents"
          onRow={open}
          cols={[
            ["Title", (r) => r.title],
            ["Severity", (r) => <Sev s={r.severity} />],
            ["Started", (r) => when(r.started_at)],
            ["Errors", (r) => r.occurrence_count],
          ]}
        />
      </Panel>
    </div>
  );
}
