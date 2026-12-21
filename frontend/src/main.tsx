import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, NavLink, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import "./index.css";
import { Settings } from "./settings";
import { Anomalies, Dashboard, Groups, Incidents, Landing, Logs, Tests } from "./pages";

const NAV = [["dashboard", "Dashboard"], ["logs", "Log explorer"], ["groups", "Error groups"], ["anomalies", "Anomalies"], ["tests", "Tests"], ["incidents", "Incidents"], ["settings", "Settings"]];

function Layout() {
  const go = useNavigate();
  return (
    <div className="min-h-full md:flex">
      <nav className="bg-sidebar border-line border-b md:border-r md:w-48 p-3 flex md:flex-col gap-1 overflow-x-auto">
        <NavLink to="/" className="font-semibold mr-3 md:mb-3">TraceGuard</NavLink>
        {NAV.map(([path, label]) => (
          <NavLink key={path} to={`/${path}`} className={({ isActive }) => `px-2 py-1 rounded whitespace-nowrap ${isActive ? "bg-elevated text-accent" : "text-fg2"}`}>{label}</NavLink>
        ))}
      </nav>
      <main className="flex-1 min-w-0 p-4 space-y-3">
        <form onSubmit={(e) => { e.preventDefault(); const q = new FormData(e.currentTarget).get("q") as string; go(`/logs?q=${encodeURIComponent(q)}`); }}>
          <input name="q" className="field w-full max-w-md" placeholder="Search all logs, then press Enter" aria-label="Search all logs" />
        </form>
        <Outlet />
      </main>
    </div>
  );
}

const client = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route element={<Layout />}>
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="logs" element={<Logs />} />
            <Route path="groups" element={<Groups />} />
            <Route path="anomalies" element={<Anomalies />} />
            <Route path="tests" element={<Tests />} />
            <Route path="incidents" element={<Incidents />} />
            <Route path="settings" element={<Settings />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
