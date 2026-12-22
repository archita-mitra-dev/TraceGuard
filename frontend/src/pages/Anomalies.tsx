import { Link } from "react-router-dom";
import { DataList } from "../components/DataList";
import { Panel, Sev } from "../components/ui";
import { plusHour, when } from "../utils/time";

export const Anomalies = () => (
  <Panel title="Anomalies">
    <DataList
      path="/anomalies"
      cols={[
        ["Hour (UTC)", (r) => when(r.window_start)],
        ["Severity", (r) => <Sev s={r.severity} />],
        ["Service", (r) => r.service ?? "unknown"],
        ["Observed / average", (r) => `${r.observed} / ${r.baseline_mean.toFixed(1)}`],
        ["Why it was flagged", (r) => <>{r.explanation} <Link className="text-accent" to={`/groups?id=${r.error_group_id}`}>View group</Link></>],
        ["Action", (r) => <Link className="text-accent" to={`/incidents?start=${encodeURIComponent(r.window_start)}&end=${encodeURIComponent(plusHour(r.window_start))}`}>Create incident</Link>],
      ]}
    />
  </Panel>
);
