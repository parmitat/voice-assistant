import type { ReactNode } from "react";
import { AlertTriangle, Inbox } from "lucide-react";
import { cn } from "@/lib/utils";
import { CATEGORY_LABELS, SEVERITY_CLASSES, SEVERITY_LABELS } from "@/lib/format";

export function PageHeader({ overline, title, description, actions }: {
  overline: string;
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4 border-b pb-5 md:flex-row md:items-end md:justify-between">
      <div className="max-w-3xl">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-primary">{overline}</p>
        <h1 data-testid="page-title" className="mt-1.5 font-heading text-2xl font-bold tracking-tight sm:text-3xl">
          {title}
        </h1>
        {description && <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Panel({ title, subtitle, actions, children, className, testId }: {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  testId?: string;
}) {
  return (
    <section data-testid={testId} className={cn("rounded-lg border bg-panel", className)}>
      {(title || actions) && (
        <div className="flex items-start justify-between gap-3 border-b px-4 py-3">
          <div>
            {title && <h2 className="font-heading text-sm font-semibold tracking-tight">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>}
          </div>
          {actions}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function SeverityBadge({ severity, testId }: { severity: string | null | undefined; testId?: string }) {
  if (!severity) {
    return (
      <span data-testid={testId} className="inline-flex items-center rounded border border-ok/40 bg-ok/10 px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase text-ok">
        clean
      </span>
    );
  }
  return (
    <span
      data-testid={testId}
      aria-label={`Severity ${SEVERITY_LABELS[severity] ?? severity}`}
      className={cn("inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase", SEVERITY_CLASSES[severity])}
    >
      {severity}
    </span>
  );
}

export function ComplianceBadge({ status, testId }: { status: string; testId?: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    compliant: { label: "Compliant", cls: "border-ok/40 bg-ok/10 text-ok" },
    non_compliant: { label: "Non-compliant", cls: "border-sev-critical/40 bg-sev-critical/10 text-sev-critical" },
    unknown: { label: "Failed audit", cls: "border-muted-foreground/40 bg-muted text-muted-foreground" },
  };
  const entry = map[status] ?? map.unknown;
  return (
    <span data-testid={testId} className={cn("inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium", entry.cls)}>
      {entry.label}
    </span>
  );
}

export function CategoryTag({ category }: { category: string }) {
  return (
    <span className="inline-flex items-center rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
      {CATEGORY_LABELS[category] ?? category}
    </span>
  );
}

export function EmptyState({ title, hint, testId }: { title: string; hint?: ReactNode; testId?: string }) {
  return (
    <div data-testid={testId} className="flex flex-col items-center justify-center gap-2 rounded-md border border-dashed px-6 py-10 text-center">
      <Inbox className="size-5 text-muted-foreground" aria-hidden />
      <p className="text-sm font-medium">{title}</p>
      {hint && <p className="max-w-md text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function ErrorNote({ message, testId }: { message: string; testId?: string }) {
  return (
    <div role="alert" data-testid={testId} className="flex items-start gap-2 rounded-md border border-sev-critical/40 bg-sev-critical/10 px-3 py-2.5 text-sm text-sev-critical">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>{message}</span>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("animate-pulse rounded-md bg-muted", className)} />;
}

export function RunningBar({ label }: { label: string }) {
  return (
    <div role="status" className="space-y-1.5">
      <p className="text-xs text-muted-foreground">{label}</p>
      <div className="relative h-1 overflow-hidden rounded bg-muted">
        <div className="animate-scan absolute inset-y-0 w-1/4 bg-primary" />
      </div>
    </div>
  );
}

export function Stat({ label, value, hint, testId, tone }: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  testId?: string;
  tone?: "ok" | "critical" | "warning" | "default";
}) {
  const toneCls = tone === "ok" ? "text-ok" : tone === "critical" ? "text-sev-critical" : tone === "warning" ? "text-sev-medium" : "";
  return (
    <div data-testid={testId} className="rounded-md border bg-elevated/40 px-3 py-2.5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">{label}</p>
      <p className={cn("mt-1 font-mono text-lg font-semibold tabular-nums tracking-tight", toneCls)}>{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-muted-foreground">{hint}</p>}
    </div>
  );
}
