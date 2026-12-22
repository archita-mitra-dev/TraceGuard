import {
  Activity,
  AlertTriangle,
  FileText,
  FlaskConical,
  LayoutDashboard,
  Layers,
  Moon,
  Search,
  Settings as SettingsIcon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { Suspense } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { NotificationsMenu } from "../components/NotificationsMenu";
import { Breadcrumbs } from "../components/ui";
import { useTheme } from "../hooks/useTheme";
import { useApi } from "../services/api";
import type { DemoStatus } from "../types";

const NAV = [
  { path: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { path: "logs", label: "Log explorer", icon: FileText },
  { path: "groups", label: "Error groups", icon: Layers },
  { path: "anomalies", label: "Anomalies", icon: Activity },
  { path: "tests", label: "Tests", icon: FlaskConical },
  { path: "incidents", label: "Incidents", icon: AlertTriangle },
  { path: "settings", label: "Settings", icon: SettingsIcon },
];

const ROUTE_LABELS = Object.fromEntries(NAV.map((n) => [`/${n.path}`, n.label]));

export function AppLayout() {
  const go = useNavigate();
  const { pathname, search } = useLocation();
  const { theme, toggleTheme } = useTheme();
  const demo = useApi<DemoStatus>("/demo/status");
  const currentLabel = ROUTE_LABELS[pathname] ?? "Workspace";
  const hasDetail = new URLSearchParams(search).has("id");

  return (
    <div className="min-h-full md:flex bg-bg text-fg">
      <nav className="bg-sidebar border-line border-b md:border-r md:w-52 p-3 flex md:flex-col gap-1 overflow-x-auto shrink-0">
        <NavLink to="/" className="flex items-center gap-2 font-semibold mr-3 md:mb-4 px-2 py-1 tracking-tight shrink-0">
          <ShieldCheck className="w-4 h-4 text-accent" />
          <span>TraceGuard</span>
        </NavLink>
        {NAV.map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={`/${path}`}
            className={({ isActive }) =>
              `flex items-center gap-2 px-2 py-1.5 rounded whitespace-nowrap text-xs transition-colors ${
                isActive ? "bg-elevated text-accent font-medium" : "text-fg2 hover:text-fg hover:bg-elevated/50"
              }`
            }
          >
            <Icon className="w-3.5 h-3.5 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
        {demo.data?.seeded && (
          <div className="hidden md:block mt-auto pt-3 border-t border-line">
            <span className="inline-block text-2xs text-warning bg-warning/10 border border-warning/30 rounded px-2 py-0.5">
              Synthetic demo data
            </span>
          </div>
        )}
      </nav>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="border-b border-line bg-sidebar/80 px-4 py-2 flex flex-wrap items-center justify-between gap-2">
          <Breadcrumbs
            items={[
              { label: "TraceGuard", to: "/dashboard" },
              { label: currentLabel, to: hasDetail ? pathname : undefined },
              ...(hasDetail ? [{ label: "Detail" }] : []),
            ]}
          />
          <div className="flex items-center gap-2 flex-1 justify-end min-w-[200px]">
            <form
              className="relative w-full max-w-xs"
              onSubmit={(e) => {
                e.preventDefault();
                const q = new FormData(e.currentTarget).get("q") as string;
                go(`/logs?q=${encodeURIComponent(q)}`);
              }}
            >
              <Search className="w-3.5 h-3.5 text-fg3 absolute left-2 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input name="q" className="field w-full pl-7 text-xs" placeholder="Search all logs, press Enter" aria-label="Search all logs" />
            </form>
            <NotificationsMenu />
            <button
              type="button"
              className="btn p-1.5 flex items-center justify-center"
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              onClick={toggleTheme}
            >
              {theme === "dark" ? <Sun className="w-3.5 h-3.5 text-fg2" /> : <Moon className="w-3.5 h-3.5 text-fg2" />}
            </button>
          </div>
        </header>
        <main className="flex-1 min-w-0 p-4 space-y-3">
          <Suspense fallback={<p className="text-fg3 text-xs">Loading view…</p>}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
