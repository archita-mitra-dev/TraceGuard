import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  FileText,
  FlaskConical,
  GitBranch,
  Layers,
  Search,
  ShieldCheck,
} from "lucide-react";
import { Link } from "react-router-dom";
import { BASE } from "../services/api";

const FEATURES = [
  {
    icon: FileText,
    title: "Multi-format log parsing",
    body: "Auto-detects Python logging, Spring Boot, Nginx, JSON Lines, structured JSON, and plain text with multiline stack traces and malformed-line reporting.",
  },
  {
    icon: Layers,
    title: "ML error grouping",
    body: "Normalizes dynamic tokens, generates stable SHA-1 fingerprints, and clusters similar messages with TF-IDF cosine similarity and DBSCAN.",
  },
  {
    icon: Activity,
    title: "Statistical anomaly detection",
    body: "Flags unusual hourly error spikes with a robust median/MAD z-score and minimum-history safeguards—no noisy alerts on small samples.",
  },
  {
    icon: FlaskConical,
    title: "Flaky test intelligence",
    body: "Ingests JUnit XML reports, tracks pass/fail transitions across runs, and separates inconsistent tests from consistently failing ones.",
  },
  {
    icon: AlertTriangle,
    title: "Evidence-backed incidents",
    body: "Builds deterministic incident summaries with timelines, symptoms, suggested investigation steps, and Markdown or JSON export.",
  },
  {
    icon: Search,
    title: "Global search & filtering",
    body: "Search across messages, exception types, request IDs, and stack traces with backend-side pagination, severity, service, and date filters.",
  },
];

const STEPS = [
  {
    n: "01",
    title: "Ingest logs or test reports",
    body: "Upload raw application logs (.log, .txt, .jsonl, .json) or JUnit XML results. Malformed lines are skipped safely and summarized.",
  },
  {
    n: "02",
    title: "Group, detect & score",
    body: "TraceGuard fingerprints recurring failures, clusters wording variants with CPU-friendly scikit-learn, and spots statistically significant hourly spikes.",
  },
  {
    n: "03",
    title: "Investigate & export reports",
    body: "Drill into stack traces, inspect grouping similarity scores, review flaky test histories, and export structured Markdown/JSON incident reports.",
  },
];

const PREVIEW_BARS = [14, 18, 12, 16, 15, 22, 19, 14, 21, 17, 13, 18, 24, 16, 15, 88, 20, 14];

const PREVIEW_GROUPS = [
  { title: "Database connection failed for host db-<NUM>", svc: "orders", count: 141, sev: "error" },
  { title: "Request to gateway timed out after <NUM> ms", svc: "payments", count: 96, sev: "error" },
  { title: "Authentication token expired for user <NUM>", svc: "auth", count: 92, sev: "error" },
  { title: "High memory usage: heap at <NUM> percent", svc: "search", count: 87, sev: "warning" },
];

export function Landing() {
  const docsUrl = BASE.replace(/\/api\/v1\/?$/, "") + "/docs";

  return (
    <div className="min-h-screen bg-bg text-fg">
      <header className="sticky top-0 z-20 border-b border-line bg-sidebar/95 backdrop-blur">
        <div className="max-w-6xl mx-auto px-5 h-12 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2 font-semibold tracking-tight">
            <ShieldCheck className="w-4 h-4 text-accent" />
            <span>TraceGuard</span>
          </Link>
          <nav className="hidden sm:flex items-center gap-5 text-xs text-fg2">
            <a href="#features" className="hover:text-fg">Features</a>
            <a href="#how-it-works" className="hover:text-fg">How it works</a>
            <a href="#architecture" className="hover:text-fg">Architecture</a>
            <a href={docsUrl} target="_blank" rel="noreferrer" className="hover:text-fg">API docs</a>
          </nav>
          <Link to="/dashboard" className="btn text-xs text-accent border-accent/40 hover:border-accent">
            Explore Demo
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-5">
        <section className="py-16 md:py-20 grid lg:grid-cols-12 gap-10 items-center border-b border-line">
          <div className="lg:col-span-6 space-y-5">
            <p className="inline-flex items-center gap-2 text-2xs uppercase tracking-wider text-accent border border-accent/30 bg-accent/10 rounded px-2 py-0.5">
              Understand failures. Find patterns. Fix faster.
            </p>
            <h1 className="text-3xl md:text-4xl font-semibold leading-tight tracking-tight">
              Your logs have answers. TraceGuard finds the patterns.
            </h1>
            <p className="text-sm text-fg2 leading-relaxed max-w-xl">
              Turn raw application logs into actionable failure intelligence. Discover recurring errors, detect anomalies and investigate software failures faster.
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-1.5 rounded px-4 py-2 text-xs font-medium bg-accent text-bg hover:bg-accent-hover transition-colors"
              >
                Explore Demo
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
              <a
                href={docsUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded px-4 py-2 text-xs font-medium border border-line bg-surface hover:bg-elevated transition-colors"
              >
                <BookOpen className="w-3.5 h-3.5 text-fg2" />
                View Documentation
              </a>
            </div>
            <p className="text-2xs text-fg3">
              No paid AI APIs · No Redis required · CPU-friendly scikit-learn · Runs free on Vercel, Render &amp; Neon/Supabase
            </p>
          </div>

          <div className="lg:col-span-6">
            <div className="rounded-md border border-line bg-surface overflow-hidden">
              <div className="flex items-center justify-between px-3 py-2 border-b border-line bg-elevated text-2xs text-fg2">
                <span className="font-mono">traceguard / dashboard</span>
                <span className="border border-line rounded px-1.5 py-0.5 text-fg3">Preview · Synthetic demo format</span>
              </div>
              <div className="p-3 space-y-3">
                <div className="grid grid-cols-4 gap-2 text-center">
                  {[
                    ["Logs", "8.1k"],
                    ["Groups", "4"],
                    ["Anomalies", "1"],
                    ["Flaky", "2"],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded border border-line bg-bg px-2 py-1.5">
                      <div className="text-2xs text-fg3">{k}</div>
                      <div className="font-semibold text-sm font-mono">{v}</div>
                    </div>
                  ))}
                </div>
                <div className="rounded border border-line bg-bg p-2.5">
                  <div className="flex items-center justify-between text-2xs text-fg3 mb-2">
                    <span>Hourly error frequency (UTC)</span>
                    <span className="text-critical">Spike detected · z=26.3</span>
                  </div>
                  <div className="flex items-end gap-1 h-16">
                    {PREVIEW_BARS.map((h, i) => (
                      <div
                        key={i}
                        className={`flex-1 rounded-t-sm ${h > 50 ? "bg-critical" : "bg-accent/70"}`}
                        style={{ height: `${h}%` }}
                      />
                    ))}
                  </div>
                </div>
                <div className="rounded border border-line bg-bg divide-y divide-line text-2xs">
                  {PREVIEW_GROUPS.map((g) => (
                    <div key={g.title} className="px-2.5 py-1.5 flex items-center justify-between gap-2">
                      <span className="truncate font-mono text-fg2">{g.title}</span>
                      <span className="flex items-center gap-2 shrink-0">
                        <span className="text-fg3">{g.svc}</span>
                        <span className={g.sev === "error" ? "text-error" : "text-warning"}>{g.count}</span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="features" className="py-14 border-b border-line">
          <div className="mb-8">
            <h2 className="text-xl font-semibold">Core engineering capabilities</h2>
            <p className="text-fg2 text-xs mt-1">Purpose-built modules for triaging application failures without manual log grepping.</p>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {FEATURES.map(({ icon: Icon, title, body }) => (
              <div key={title} className="rounded-md border border-line bg-surface p-4 space-y-2">
                <Icon className="w-4 h-4 text-accent" />
                <h3 className="font-semibold text-sm">{title}</h3>
                <p className="text-xs text-fg2 leading-relaxed">{body}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="how-it-works" className="py-14 border-b border-line">
          <div className="mb-8">
            <h2 className="text-xl font-semibold">How it works</h2>
            <p className="text-fg2 text-xs mt-1">From raw log lines to exportable incident evidence in three steps.</p>
          </div>
          <div className="grid md:grid-cols-3 gap-3">
            {STEPS.map((s) => (
              <div key={s.n} className="rounded-md border border-line bg-surface p-4 space-y-2">
                <span className="font-mono text-xs text-accent">{s.n}</span>
                <h3 className="font-semibold text-sm">{s.title}</h3>
                <p className="text-xs text-fg2 leading-relaxed">{s.body}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="architecture" className="py-14">
          <div className="mb-6">
            <h2 className="text-xl font-semibold">Architecture overview</h2>
            <p className="text-fg2 text-xs mt-1">A modular monolith designed for predictable CPU, memory, and free-tier deployment.</p>
          </div>
          <div className="rounded-md border border-line bg-surface p-5">
            <div className="grid md:grid-cols-5 gap-2 items-center text-xs">
              {[
                ["React + Vite UI", "Vercel / Cloudflare Pages"],
                ["FastAPI REST API", "Validation, rate limit, CORS"],
                ["Parsers & ML", "Regex, TF-IDF, DBSCAN, MAD"],
                ["Services", "Anomalies, Flaky, Incidents"],
                ["PostgreSQL / SQLite", "SQLAlchemy + Alembic"],
              ].map(([title, sub], i) => (
                <div key={title} className="flex items-center gap-2">
                  <div className="flex-1 rounded border border-line bg-bg px-3 py-2.5 text-center">
                    <div className="font-semibold">{title}</div>
                    <div className="text-2xs text-fg3 mt-0.5">{sub}</div>
                  </div>
                  {i < 4 && <GitBranch className="hidden md:block w-3.5 h-3.5 text-fg3 rotate-90 shrink-0" />}
                </div>
              ))}
            </div>
            <p className="text-2xs text-fg3 mt-4">
              Trade-off: heavy uploads run in-process without a queue or Redis worker. Upload byte and line limits keep single free-tier instances responsive.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-line py-6 text-xs text-fg3">
        <div className="max-w-6xl mx-auto px-5 flex flex-wrap items-center justify-between gap-2">
          <span>TraceGuard — Open-source failure intelligence</span>
          <div className="flex items-center gap-4">
            <Link to="/dashboard" className="hover:text-fg">Explore Demo</Link>
            <a href={docsUrl} target="_blank" rel="noreferrer" className="hover:text-fg">Swagger API Docs</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
