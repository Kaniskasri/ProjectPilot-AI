import type {
  AIAnalysis,
  AnalyzeResponse,
  ApiErrorBody,
  DashboardMetrics,
  ReportHistoryEntry,
  ReportResponse,
} from "../types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    throw new ApiError(body.error ?? body.detail ?? `Request to ${path} failed (${response.status})`);
  }

  return response.json() as Promise<T>;
}

export function analyzeRepository(repository: string, branch?: string): Promise<AnalyzeResponse> {
  return request<AnalyzeResponse>("/analyze", {
    method: "POST",
    body: JSON.stringify({ repository, branch: branch || null }),
  });
}

export function aiAnalyze(repositoryContext: string): Promise<AIAnalysis> {
  return request<AIAnalysis>("/ai/analyze", {
    method: "POST",
    body: JSON.stringify({ repository_context: repositoryContext }),
  });
}

export function generateReport(repository: string, analysis: AIAnalysis): Promise<ReportResponse> {
  return request<ReportResponse>("/report", {
    method: "POST",
    body: JSON.stringify({ repository, analysis }),
  });
}

export function fetchDashboardMetrics(repository?: string): Promise<DashboardMetrics> {
  const query = repository ? `?repository=${encodeURIComponent(repository)}` : "";
  return request<DashboardMetrics>(`/dashboard/metrics${query}`);
}

export function fetchReportHistory(repository?: string): Promise<{ reports: ReportHistoryEntry[] }> {
  const query = repository ? `?repository=${encodeURIComponent(repository)}` : "";
  return request<{ reports: ReportHistoryEntry[] }>(`/reports${query}`);
}
