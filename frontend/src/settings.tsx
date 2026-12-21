import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, qs, useApi } from "./api";
import { Panel } from "./ui";

const load = (key: string, fallback: string) => {
  try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; }
};
const save = (key: string, value: string) => {
  try { localStorage.setItem(key, value); } catch { /* storage unavailable */ }
};

export function Settings() {
  const demo = useApi<{ enabled: boolean; project_id: string | null }>("/demo/status");
  const client = useQueryClient();
  const [z, setZ] = useState(() => load("z", "3.5"));
  const [minCount, setMinCount] = useState(() => load("minCount", "5"));
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  async function run(path: string, done: (r: any) => string) {
    setBusy(true);
    setConfirming(false);
    try {
      const result = await api(path, { method: "POST" });
      setNote(done(result));
      await client.invalidateQueries();
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const id = demo.data?.project_id;
  return (
    <>
      <Panel title="Detection thresholds (demo project)">
        <label className="mr-3">Z-score <input className="field w-20" type="number" min="1" step="0.5" value={z} onChange={(e) => { setZ(e.target.value); save("z", e.target.value); }} /></label>
        <label className="mr-3">Minimum errors per hour <input className="field w-20" type="number" min="1" value={minCount} onChange={(e) => { setMinCount(e.target.value); save("minCount", e.target.value); }} /></label>
        <button className="field" disabled={busy || !id}
          onClick={() => run("/anomalies/detect" + qs({ project_id: id!, z, min_count: minCount }), () => "Detection re-run.")}>
          Re-run detection
        </button>
      </Panel>
      <Panel title="Demo data">
        <p className="mb-2">Synthetic data. Resetting replaces the demo project only.</p>
        <button className="field" disabled={busy || !demo.data?.enabled}
          onClick={() => (confirming ? run("/demo/reset", () => "Demo data reset.") : setConfirming(true))}>
          {confirming ? "Confirm reset" : "Reset demo data"}
        </button>
      </Panel>
      {(note || demo.error) && <p role="status">{note || demo.error?.message}</p>}
    </>
  );
}
