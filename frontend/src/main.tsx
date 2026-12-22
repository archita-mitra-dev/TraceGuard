import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { lazy, Suspense } from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { ToastProvider } from "./context/ToastContext";
import "./index.css";
import { AppLayout } from "./layouts/AppLayout";

const Landing = lazy(() => import("./pages/Landing").then((m) => ({ default: m.Landing })));
const Dashboard = lazy(() => import("./pages/Dashboard").then((m) => ({ default: m.Dashboard })));
const Logs = lazy(() => import("./pages/Logs").then((m) => ({ default: m.Logs })));
const Groups = lazy(() => import("./pages/Groups").then((m) => ({ default: m.Groups })));
const Anomalies = lazy(() => import("./pages/Anomalies").then((m) => ({ default: m.Anomalies })));
const Tests = lazy(() => import("./pages/Tests").then((m) => ({ default: m.Tests })));
const Incidents = lazy(() => import("./pages/Incidents").then((m) => ({ default: m.Incidents })));
const Settings = lazy(() => import("./pages/Settings").then((m) => ({ default: m.Settings })));

const client = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={client}>
      <ToastProvider>
        <BrowserRouter>
          <Suspense fallback={<p className="text-fg3 p-6 text-xs">Loading…</p>}>
            <Routes>
              <Route path="/" element={<Landing />} />
              <Route element={<AppLayout />}>
                <Route path="dashboard" element={<Dashboard />} />
                <Route path="logs" element={<Logs />} />
                <Route path="groups" element={<Groups />} />
                <Route path="anomalies" element={<Anomalies />} />
                <Route path="tests" element={<Tests />} />
                <Route path="incidents" element={<Incidents />} />
                <Route path="settings" element={<Settings />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  </React.StrictMode>,
);
