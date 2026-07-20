import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { aiAnalyze, analyzeRepository, ApiError, fetchDashboardMetrics, fetchReportHistory, generateReport } from "./api/client";
import { HealthTrendChart } from "./components/HealthTrendChart";
import { healthStatus, StatTile, StatTileSkeleton } from "./components/StatTile";
import {
  AlertIcon,
  FlagIcon,
  InboxIcon,
  MoonIcon,
  PulseIcon,
  RefreshIcon,
  SearchIcon,
  StackIcon,
  SunIcon,
} from "./components/icons";
import type { AIAnalysis, DashboardMetrics, ReportHistoryEntry } from "./types";

type Tab = "dashboard" | "history";
type Theme = "light" | "dark";

function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(() => {
    const stored = localStorage.getItem("projectpilot-theme");
    if (stored === "light" || stored === "dark") return stored;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("projectpilot-theme", theme);
  }, [theme]);

  return [theme, () => setTheme((t) => (t === "light" ? "dark" : "light"))];
}

function FeatureColumns({ analysis }: { analysis: AIAnalysis }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 20 }}>
      <div>
        <h2>Completed features</h2>
        {analysis.completed_features.length === 0 ? (
          <p className="empty-state">None reported.</p>
        ) : (
          <ul className="feature-list">
            {analysis.completed_features.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        )}
      </div>
      <div>
        <h2>Missing features</h2>
        {analysis.missing_features.length === 0 ? (
          <p className="empty-state">None reported.</p>
        ) : (
          <ul className="feature-list">
            {analysis.missing_features.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        )}
      </div>
      <div>
        <h2>Risks</h2>
        {analysis.risks.length === 0 ? (
          <p className="empty-state">None reported.</p>
        ) : (
          <ul className="feature-list risk-list">
            {analysis.risks.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

function HistoryTable({ reports }: { reports: ReportHistoryEntry[] }) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return reports;
    return reports.filter(
      (r) => r.repository.toLowerCase().includes(q) || r.next_task.toLowerCase().includes(q) || r.priority.toLowerCase().includes(q),
    );
  }, [reports, query]);

  if (reports.length === 0) {
    return (
      <div className="empty-state-block">
        <InboxIcon />
        <p>No reports yet -- run an analysis above to populate history.</p>
      </div>
    );
  }

  return (
    <>
      <div className="table-toolbar">
        <SearchIcon style={{ width: 14, height: 14, color: "var(--text-muted)", marginRight: -6 }} />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter by repository, task, or priority..."
          aria-label="Filter report history"
        />
        <span className="card-subtitle">
          {filtered.length} of {reports.length}
        </span>
      </div>
      <div className="table-scroll">
        <table className="history-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Repository</th>
              <th>Health</th>
              <th>Next task</th>
              <th>Priority</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => {
              const status = healthStatus(r.project_health);
              return (
                <tr key={r.report_id}>
                  <td>{new Date(r.date).toLocaleString()}</td>
                  <td>{r.repository}</td>
                  <td className="health-cell">
                    <span className="status-pill" style={{ backgroundColor: status.color }}>
                      <span className="dot" aria-hidden="true" />
                      {r.project_health}%
                    </span>
                  </td>
                  <td className="next-task-cell">{r.next_task}</td>
                  <td>{r.priority}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function App() {
  const [theme, toggleTheme] = useTheme();

  const [repository, setRepository] = useState("octocat/Hello-World");
  const [branch, setBranch] = useState("");
  const [tab, setTab] = useState<Tab>("dashboard");

  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AIAnalysis | null>(null);

  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [history, setHistory] = useState<ReportHistoryEntry[]>([]);
  const [loadingMetrics, setLoadingMetrics] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const tabRefs = useRef<Record<Tab, HTMLButtonElement | null>>({ dashboard: null, history: null });
  const [indicatorStyle, setIndicatorStyle] = useState<{ left: number; width: number }>({ left: 0, width: 0 });

  useEffect(() => {
    const el = tabRefs.current[tab];
    if (el) setIndicatorStyle({ left: el.offsetLeft, width: el.offsetWidth });
  }, [tab]);

  const loadMetrics = async (repo?: string, { silent = false }: { silent?: boolean } = {}) => {
    if (silent) setRefreshing(true);
    else setLoadingMetrics(true);
    try {
      const [metricsResult, historyResult] = await Promise.all([
        fetchDashboardMetrics(repo),
        fetchReportHistory(repo),
      ]);
      setMetrics(metricsResult);
      setHistory(historyResult.reports);
    } catch {
      // Dashboard metrics are supplementary; a fetch failure shouldn't block the page.
    } finally {
      setLoadingMetrics(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadMetrics();
  }, []);

  const runAnalysis = async (event: FormEvent) => {
    event.preventDefault();
    if (running || !repository.trim()) return;
    setRunning(true);
    setError(null);
    try {
      const analyzed = await analyzeRepository(repository.trim(), branch.trim() || undefined);
      const aiResult = await aiAnalyze(analyzed.repository_context);
      await generateReport(analyzed.repository, aiResult);
      setAnalysis(aiResult);
      await loadMetrics(analyzed.repository);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Analysis failed unexpectedly.");
    } finally {
      setRunning(false);
    }
  };

  const latestStatus = metrics?.latest_health != null ? healthStatus(metrics.latest_health) : null;
  const trend = metrics?.health_trend ?? [];
  const healthDelta = trend.length >= 2 ? trend[trend.length - 1].project_health - trend[trend.length - 2].project_health : null;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand">
          <div className="brand-mark">
            <PulseIcon style={{ width: 18, height: 18 }} />
          </div>
          <div className="brand-text">
            <h1>ProjectPilot AI</h1>
            <p>Always-on repository analysis &amp; daily roadmap recommendations</p>
          </div>
        </div>
        <div className="header-actions">
          <span className="live-badge">
            <span className="pulse-dot" aria-hidden="true" />
            Agent active
          </span>
          <button
            className={`icon-button${refreshing ? " spinning" : ""}`}
            onClick={() => loadMetrics(metrics?.repository ?? undefined, { silent: true })}
            aria-label="Refresh dashboard data"
            title="Refresh"
          >
            <RefreshIcon />
          </button>
          <button className="icon-button" onClick={toggleTheme} aria-label="Toggle color theme" title="Toggle theme">
            {theme === "dark" ? <SunIcon /> : <MoonIcon />}
          </button>
        </div>
      </header>

      <div className="card">
        <div className="card-head">
          <h2>Run analysis</h2>
          <span className="card-subtitle">Pulls repo context, scores it, and saves a report</span>
        </div>
        <form className="run-form" onSubmit={runAnalysis}>
          <div className="field">
            <label htmlFor="repository">Repository</label>
            <input
              id="repository"
              value={repository}
              onChange={(e) => setRepository(e.target.value)}
              placeholder="owner/repo"
              autoComplete="off"
            />
          </div>
          <div className="field">
            <label htmlFor="branch">Branch (optional)</label>
            <input id="branch" value={branch} onChange={(e) => setBranch(e.target.value)} placeholder="main" autoComplete="off" />
          </div>
          <button className="primary" type="submit" disabled={running || !repository.trim()}>
            {running && <span className="spinner" aria-hidden="true" />}
            {running ? "Running..." : "Run analysis now"}
          </button>
        </form>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          <AlertIcon />
          <span>{error}</span>
          <button className="dismiss" onClick={() => setError(null)} aria-label="Dismiss error">
            ✕
          </button>
        </div>
      )}

      <nav className="tabs">
        <button
          ref={(el) => {
            tabRefs.current.dashboard = el;
          }}
          className={tab === "dashboard" ? "active" : ""}
          onClick={() => setTab("dashboard")}
        >
          Dashboard
        </button>
        <button
          ref={(el) => {
            tabRefs.current.history = el;
          }}
          className={tab === "history" ? "active" : ""}
          onClick={() => setTab("history")}
        >
          History
        </button>
        <span className="tab-indicator" style={{ left: indicatorStyle.left, width: indicatorStyle.width }} />
      </nav>

      {tab === "dashboard" && (
        <div className="tab-panel">
          <div className="stat-row">
            {loadingMetrics ? (
              <>
                <StatTileSkeleton />
                <StatTileSkeleton />
                <StatTileSkeleton />
              </>
            ) : (
              <>
                <StatTile
                  label="Project health"
                  value={metrics?.latest_health != null ? `${metrics.latest_health}%` : "--"}
                  icon={<PulseIcon />}
                  statusLabel={latestStatus?.label}
                  statusColor={latestStatus?.color}
                  delta={healthDelta}
                />
                <StatTile label="Priority" value={metrics?.latest_priority ?? "--"} icon={<FlagIcon />} />
                <StatTile label="Reports recorded" value={String(metrics?.report_count ?? 0)} icon={<StackIcon />} />
              </>
            )}
          </div>

          <div className="card">
            <div className="card-head">
              <h2>Health score trend</h2>
              {metrics?.latest_date && (
                <span className="card-subtitle">Last run {new Date(metrics.latest_date).toLocaleString()}</span>
              )}
            </div>
            {loadingMetrics ? <div className="skeleton skeleton-chart" /> : <HealthTrendChart data={trend} />}
          </div>

          {analysis && (
            <div className="card">
              <h2>Recommended next task</h2>
              <p style={{ fontSize: 14, color: "var(--text-secondary)", marginBottom: 16 }}>
                <strong style={{ color: "var(--text-primary)" }}>{analysis.next_task}</strong> -- Priority:{" "}
                {analysis.priority}, estimated effort: {analysis.estimated_effort}
              </p>
              <FeatureColumns analysis={analysis} />
            </div>
          )}
        </div>
      )}

      {tab === "history" && (
        <div className="tab-panel card">
          <div className="card-head">
            <h2>Report history</h2>
          </div>
          <HistoryTable reports={history} />
        </div>
      )}
    </div>
  );
}
