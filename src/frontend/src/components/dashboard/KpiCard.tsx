import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/common/primitives";

interface KpiCardProps {
  label: string;
  value: string | null;
  hint?: string;
  icon: LucideIcon;
  tone?: "ok" | "critical" | "warning" | "default";
  loading?: boolean;
  testId: string;
}

const TONE: Record<string, string> = {
  ok: "text-ok",
  critical: "text-sev-critical",
  warning: "text-sev-medium",
  default: "text-foreground",
};

export function KpiCard({ label, value, hint, icon: Icon, tone = "default", loading, testId }: KpiCardProps) {
  return (
    <div data-testid={testId} className="relative overflow-hidden rounded-lg border bg-panel p-4">
      <div className="flex items-center justify-between">
        <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">{label}</p>
        <Icon className={cn("size-4", TONE[tone])} aria-hidden />
      </div>
      {loading ? (
        <Skeleton className="mt-3 h-8 w-24" />
      ) : (
        <p data-testid={`${testId}-value`} className={cn("mt-2 font-mono text-2xl font-semibold tabular-nums tracking-tight", TONE[tone])}>
          {value ?? "—"}
        </p>
      )}
      {hint && <p className="mt-1 text-[11px] text-muted-foreground">{hint}</p>}
    </div>
  );
}
