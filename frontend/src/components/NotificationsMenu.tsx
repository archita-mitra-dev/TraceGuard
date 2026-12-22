import { Bell } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../services/api";
import { when } from "../utils/time";

export function NotificationsMenu() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const an = useApi("/anomalies?page_size=3");
  const inc = useApi("/incidents?page_size=3");

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  const anomalyItems: any[] = an.data?.items ?? [];
  const incidentItems: any[] = inc.data?.items ?? [];
  const badgeCount = (an.data?.total ?? 0) + (inc.data?.total ?? 0);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        className="btn relative flex items-center justify-center p-1.5"
        aria-label="Notifications"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <Bell className="w-3.5 h-3.5 text-fg2" />
        {badgeCount > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[14px] h-[14px] px-0.5 rounded-full bg-critical text-bg text-[9px] font-semibold flex items-center justify-center">
            {badgeCount > 9 ? "9+" : badgeCount}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 mt-1.5 w-80 rounded-md border border-line bg-elevated shadow-xl z-40 p-2.5 space-y-2 text-xs">
          <div className="font-semibold text-fg flex items-center justify-between">
            <span>Alerts &amp; incidents</span>
            <span className="text-2xs text-fg3">{badgeCount} total</span>
          </div>
          {anomalyItems.length === 0 && incidentItems.length === 0 ? (
            <p className="text-fg3 py-2">No active anomalies or incidents.</p>
          ) : (
            <ul className="divide-y divide-line">
              {anomalyItems.map((a) => (
                <li key={a.id} className="py-1.5">
                  <Link to={`/groups?id=${a.error_group_id}`} onClick={() => setOpen(false)} className="block hover:text-accent">
                    <div className="font-medium text-warning">Anomaly · {a.service ?? "unknown"}</div>
                    <div className="text-2xs text-fg2 truncate">{a.observed} errors (avg {a.baseline_mean.toFixed(1)}) · {when(a.window_start)} UTC</div>
                  </Link>
                </li>
              ))}
              {incidentItems.map((i) => (
                <li key={i.id} className="py-1.5">
                  <Link to={`/incidents?id=${i.id}`} onClick={() => setOpen(false)} className="block hover:text-accent">
                    <div className="font-medium text-error">Incident · {i.title}</div>
                    <div className="text-2xs text-fg2">{i.occurrence_count} errors · {when(i.started_at)} UTC</div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <div className="flex justify-between pt-1 border-t border-line text-2xs text-accent">
            <Link to="/anomalies" onClick={() => setOpen(false)}>All anomalies</Link>
            <Link to="/incidents" onClick={() => setOpen(false)}>All incidents</Link>
          </div>
        </div>
      )}
    </div>
  );
}
