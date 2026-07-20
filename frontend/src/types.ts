export interface AnalyzeResponse {
  repository: string;
  language: string;
  recent_commits: number;
  files_analyzed: number;
  repository_context: string;
}

export interface AIAnalysis {
  project_health: number;
  completed_features: string[];
  missing_features: string[];
  next_task: string;
  priority: string;
  estimated_effort: string;
  risks: string[];
}

export interface ReportResponse {
  subject: string;
  markdown_body: string;
  html_body: string;
}

export interface ReportHistoryEntry {
  report_id: string;
  repository: string;
  date: string;
  project_health: number;
  next_task: string;
  priority: string;
  summary: string;
}

export interface DashboardMetrics {
  repository: string | null;
  latest_health: number | null;
  latest_next_task: string | null;
  latest_priority: string | null;
  latest_date: string | null;
  report_count: number;
  health_trend: ReportHistoryEntry[];
}

export interface ApiErrorBody {
  error?: string;
  detail?: string;
}
