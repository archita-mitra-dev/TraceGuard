import type { ReactNode } from "react";

export type Theme = "dark" | "light";
export type ToastKind = "success" | "error" | "info";
export type Col = [string, (row: any) => ReactNode];

export interface DemoStatus {
  enabled: boolean;
  seeded: boolean;
  project_id: string | null;
}

export interface SystemConfig {
  environment: string;
  demo_mode: boolean;
  max_upload_mb: number;
  max_log_lines: number;
  log_retention_days: number;
  rate_limit_per_minute: number;
  database_dialect: string;
}

export interface ServiceHealthItem {
  service: string;
  total: number;
  warnings: number;
  errors: number;
  critical: number;
  error_rate: number;
  status: string;
}
