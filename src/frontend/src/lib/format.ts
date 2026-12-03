import type { ApiErrorDetail, Severity } from "@/types/sentinel";
import { ApiError } from "@/lib/api";

export const CATEGORY_LABELS: Record<string, string> = {
  pii: "PII Exposure",
  financial_promise: "Financial Promise",
  disclosure: "Missing Disclosure",
  consent: "Consent Violation",
  escalation: "Escalation Failure",
  custom: "Custom Rule",
};

export const SEVERITY_LABELS: Record<string, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

export const SEVERITY_ORDER: Severity[] = ["critical", "high", "medium", "low"];

// Severity -> token-driven classes (defined in index.css, AA contrast in both themes).
export const SEVERITY_CLASSES: Record<string, string> = {
  critical: "bg-sev-critical/15 text-sev-critical border-sev-critical/40",
  high: "bg-sev-high/15 text-sev-high border-sev-high/40",
  medium: "bg-sev-medium/15 text-sev-medium border-sev-medium/40",
  low: "bg-sev-low/15 text-sev-low border-sev-low/40",
};

export const SEVERITY_FILL: Record<string, string> = {
  critical: "var(--sev-critical)",
  high: "var(--sev-high)",
  medium: "var(--sev-medium)",
  low: "var(--sev-low)",
};

export const RISK_CLASSES: Record<string, string> = {
  clean: "text-ok",
  low: "text-sev-low",
  medium: "text-sev-medium",
  high: "text-sev-high",
  critical: "text-sev-critical",
  error: "text-muted-foreground",
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category;
}

export function formatNumber(value: number, digits = 0): string {
  return value.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function formatMs(value: number): string {
  if (value >= 1000) return `${(value / 1000).toFixed(2)}s`;
  if (value >= 10) return `${value.toFixed(1)}ms`;
  return `${value.toFixed(3)}ms`;
}

export function formatPct(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined) return "n/a";
  return `${value.toFixed(digits)}%`;
}

export function formatRatio(value: number | null | undefined, digits = 4): string {
  if (value === null || value === undefined) return "n/a";
  return value.toFixed(digits);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("en-US", {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// Pull a readable message out of the backend's structured error bodies.
export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    const body = error.body as { detail?: ApiErrorDetail | ApiErrorDetail[] | string } | null;
    const detail = body?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return `Request validation failed (${detail.length} issue(s))`;
    if (detail) {
      if (detail.errors?.length) return detail.errors.join("; ");
      if (detail.issues?.length) return detail.issues.map((i) => `${i.field}: ${i.message}`).join("; ");
      if (detail.message) return detail.message;
      if (detail.code) return detail.code;
    }
    return `Request failed (${error.status})`;
  }
  if (error instanceof Error) return error.message;
  return "Unexpected error";
}
