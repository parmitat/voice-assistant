import type { Violation } from "@/types/sentinel";
import { CategoryTag, EmptyState, SeverityBadge } from "@/components/common/primitives";

export function ViolationList({ violations, testId = "violation-list", emptyLabel = "No violations detected" }: {
  violations: Violation[];
  testId?: string;
  emptyLabel?: string;
}) {
  if (violations.length === 0) return <EmptyState testId={`${testId}-empty`} title={emptyLabel} hint="Every enabled policy was evaluated and none matched." />;
  return (
    <ul data-testid={testId} className="space-y-2.5">
      {violations.map((v, i) => (
        <li key={`${v.policy_id}-${i}`} data-testid={`${testId}-item-${i}`} className="rounded-md border bg-elevated/30 p-3">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={v.severity} />
            <span className="font-mono text-xs font-medium">{v.policy_id}</span>
            <span className="text-xs text-muted-foreground">v{v.policy_version}</span>
            <CategoryTag category={v.category} />
            <span className="ml-auto font-mono text-[11px] text-muted-foreground">
              {v.evidence.turn_index !== null ? `turn ${v.evidence.turn_index}` : v.evidence.kind}
            </span>
          </div>
          <p className="mt-1.5 text-sm font-medium">{v.policy_name}</p>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{v.reason}</p>
          <blockquote className="mt-2 border-l-2 border-sev-critical/60 bg-background/60 px-2.5 py-1.5 font-mono text-[11px] leading-relaxed" data-testid={`${testId}-evidence-${i}`}>
            {v.evidence.text}
          </blockquote>
        </li>
      ))}
    </ul>
  );
}
