import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Panel } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useTheme } from "../hooks/useTheme";
import { api, qs, useApi } from "../services/api";
import type { DemoStatus, SystemConfig } from "../types";

const load = (key: string, fallback: string) => {
  try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; }
};
const save = (key: string, value: string) => {
  try { localStorage.setItem(key, value); } catch { /* storage unavailable */ }
};

export function Settings() {
  const demo = useApi<DemoStatus>("/demo/status");
  const cfg = useApi<SystemConfig>("/system/config");
  const client = useQueryClient();
  const toast = useToast();
  const { theme, setTheme } = useTheme();
  const [z, setZ] = useState(() => load("z", "3.5"));
  const [minCount, setMinCount] = useState(() => load("minCount", "5"));
  const [defaultWindow, setDefaultWindow] = useState(() => load("defaultWindow", "48h"));
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  async function run(path: string, done: (r: any) => string) {
    setBusy(true);
    setConfirming(false);
    try {
      const result = await api(path, { method: "POST" });
      const msg = done(result);
      setNote(msg);
      toast(msg, "success");
      await client.invalidateQueries();
    } catch (e) {
      const msg = (e as Error).message;
      setNote(msg);
      toast(msg, "error");
    } finally {
      setBusy(false);
    }
  }

  const id = demo.data?.project_id;
  const retentionLabel = cfg.data
    ? cfg.data.log_retention_days > 0
      ? `${cfg.data.log_retention_days} days`
      : "Disabled (keep forever)"
    : "–";

  return (
    <div className="space-y-3 max-w-4xl">
      <Panel title="Preferences (stored in browser)">
        <div className="flex flex-wrap gap-6 items-center">
          <label className="flex items-center gap-2">
            <span className="text-fg2">Theme</span>
            <select
              className="field"
              aria-label="Theme"
              value={theme}
              onChange={(e) => {
                const next = e.target.value === "light" ? "light" : "dark";
                setTheme(next);
                toast(`Switched to ${next} theme.`, "info");
              }}
            >
              <option value="dark">Dark</option>
              <option value="light">Light</option>
            </select>
          </label>
          <label className="flex items-center gap-2">
            <span className="text-fg2">Default time window</span>
            <select
              className="field"
              aria-label="Default time window"
              value={defaultWindow}
              onChange={(e) => {
                setDefaultWindow(e.target.value);
                save("defaultWindow", e.target.value);
                toast(`Default window set to ${e.target.value}.`, "info");
              }}
            >
              <option value="24h">Last 24 hours</option>
              <option value="48h">Last 48 hours</option>
              <option value="7d">Last 7 days</option>
              <option value="all">All stored data</option>
            </select>
          </label>
        </div>
      </Panel>

      <Panel title="Detection thresholds (demo project)">
        <div className="flex flex-wrap gap-3 items-center">
          <label className="flex items-center gap-2">
            <span className="text-fg2">Z-score</span>
            <input className="field w-20" type="number" min="1" step="0.5" value={z} onChange={(e) => { setZ(e.target.value); save("z", e.target.value); }} />
          </label>
          <label className="flex items-center gap-2">
            <span className="text-fg2">Minimum errors per hour</span>
            <input className="field w-20" type="number" min="1" value={minCount} onChange={(e) => { setMinCount(e.target.value); save("minCount", e.target.value); }} />
          </label>
          <button
            className="btn"
            disabled={busy || !id}
            onClick={() => run("/anomalies/detect" + qs({ project_id: id!, z, min_count: minCount }), (r) => `Detection re-run (${r.detected ?? 0} anomaly window(s)).`)}
          >
            Re-run detection
          </button>
        </div>
      </Panel>

      <Panel title="Server configuration & log retention (read-only)">
        <p className="text-fg2 text-xs mb-3">
          Configured via backend environment variables on startup. Set <code>LOG_RETENTION_DAYS</code> on the server to purge older non-demo logs.
        </p>
        <dl className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
          <div><dt className="text-fg3">Environment</dt><dd className="font-mono mt-0.5">{cfg.data?.environment ?? "–"}</dd></div>
          <div><dt className="text-fg3">Database engine</dt><dd className="font-mono mt-0.5">{cfg.data?.database_dialect ?? "–"}</dd></div>
          <div><dt className="text-fg3">Log retention</dt><dd className="font-mono mt-0.5">{retentionLabel}</dd></div>
          <div><dt className="text-fg3">Max upload size</dt><dd className="font-mono mt-0.5">{cfg.data ? `${cfg.data.max_upload_mb} MB` : "–"}</dd></div>
          <div><dt className="text-fg3">Max lines per upload</dt><dd className="font-mono mt-0.5">{cfg.data ? cfg.data.max_log_lines.toLocaleString() : "–"}</dd></div>
          <div><dt className="text-fg3">Rate limit</dt><dd className="font-mono mt-0.5">{cfg.data ? (cfg.data.rate_limit_per_minute > 0 ? `${cfg.data.rate_limit_per_minute}/min` : "Disabled") : "–"}</dd></div>
        </dl>
      </Panel>

      <Panel title="Demo data">
        <p className="text-fg2 mb-2">Synthetic data. Resetting replaces the demo project only.</p>
        <button
          className="btn"
          disabled={busy || !demo.data?.enabled}
          onClick={() => (confirming ? run("/demo/reset", () => "Demo data reset.") : setConfirming(true))}
        >
          {confirming ? "Confirm reset" : "Reset demo data"}
        </button>
      </Panel>

      {(note || demo.error) && <p role="status" className="text-xs text-fg2">{note || demo.error?.message}</p>}
    </div>
  );
}
