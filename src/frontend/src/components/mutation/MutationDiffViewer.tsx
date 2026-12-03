import { ArrowRight } from "lucide-react";
import { RiskScoreGauge } from "@/components/audit/RiskScoreGauge";
import { ViolationList } from "@/components/audit/ViolationList";
import { ComplianceBadge, Panel } from "@/components/common/primitives";
import { cn } from "@/lib/utils";
import type { MutationRunResponse, TranscriptInput, Violation } from "@/types/sentinel";

function turnText(t: TranscriptInput | null, i: number): string {
  return t?.turns[i]?.text ?? "";
}

export function MutationDiffViewer({ result, base, mutated, focusPolicy }: {
  result: MutationRunResponse;
  base: TranscriptInput;
  mutated: TranscriptInput | null;
  focusPolicy: string | null;
}) {
  const delta = result.risk_delta;
  const focusChange = (list: Violation[]) => focusPolicy !== null && list.some((v) => v.policy_id === focusPolicy);
  const focusVerdict = focusPolicy
    ? focusChange(result.added) ? `${focusPolicy} newly triggered by the mutation`
      : focusChange(result.resolved) ? `${focusPolicy} no longer triggered after the mutation (missed / resolved)`
      : `${focusPolicy} outcome unchanged`
    : null;

  return (
    <div className="space-y-4" data-testid="mutation-diff">
      <div className="grid gap-4 md:grid-cols-[1fr_auto_1fr] md:items-center">
        <Panel title="Original audit" testId="mutation-original">
          <RiskScoreGauge compact score={result.original.risk_score} category={result.original.risk_category} testId="mutation-original-score" />
          <div className="mt-2 flex items-center gap-2 text-xs"><ComplianceBadge status={result.original.compliance_status} /> {result.original.violation_count} violation(s)</div>
        </Panel>
        <div className="flex flex-col items-center gap-1 text-center">
          <ArrowRight className="size-5 text-muted-foreground" aria-hidden />
          <span data-testid="mutation-risk-delta" className={cn("font-mono text-xl font-bold tabular-nums", delta > 0 ? "text-sev-critical" : delta < 0 ? "text-ok" : "text-muted-foreground")}>
            {delta > 0 ? `+${delta}` : delta}
          </span>
          <span className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">risk Δ</span>
        </div>
        <Panel title="Mutated audit" testId="mutation-mutated">
          <RiskScoreGauge compact score={result.mutated.risk_score} category={result.mutated.risk_category} testId="mutation-mutated-score" />
          <div className="mt-2 flex items-center gap-2 text-xs"><ComplianceBadge status={result.mutated.compliance_status} /> {result.mutated.violation_count} violation(s)</div>
        </Panel>
      </div>

      {focusVerdict && (
        <p data-testid="mutation-focus-verdict" className="rounded-md border bg-elevated/40 px-3 py-2 text-sm">
          <span className="font-semibold">Focus policy:</span> {focusVerdict}
        </p>
      )}

      <Panel title="Why the outcome changed" subtitle={`Engine re-executed twice in ${result.duration_ms.toFixed(2)}ms`} testId="mutation-explanation">
        <ol className="space-y-1.5">
          {result.explanation.map((line, i) => (
            <li key={i} className="flex gap-2 text-xs leading-relaxed" data-testid={`mutation-explanation-${i}`}>
              <span className="font-mono text-muted-foreground">{String(i + 1).padStart(2, "0")}</span>
              <span className={cn(line.startsWith("NEW") && "text-sev-critical", line.startsWith("RESOLVED") && "text-ok")}>{line}</span>
            </li>
          ))}
        </ol>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title={`Newly detected (${result.added.length})`} testId="mutation-added">
          <ViolationList violations={result.added} testId="mutation-added-list" emptyLabel="No new violations" />
        </Panel>
        <Panel title={`No longer detected (${result.resolved.length})`} testId="mutation-resolved">
          <ViolationList violations={result.resolved} testId="mutation-resolved-list" emptyLabel="No violations disappeared" />
        </Panel>
      </div>

      {mutated && (
        <Panel title="Transcript diff" subtitle="Changed turns only" testId="mutation-transcript-diff">
          <ul className="space-y-2">
            {base.turns.map((_, i) => turnText(base, i) !== turnText(mutated, i) ? (
              <li key={i} className="grid gap-2 md:grid-cols-2" data-testid={`mutation-turn-diff-${i}`}>
                <p className="rounded border-l-2 border-sev-critical/60 bg-sev-critical/5 px-2.5 py-1.5 text-xs line-through decoration-sev-critical/60">
                  <span className="mr-1 font-mono text-muted-foreground">#{i}</span>{turnText(base, i) || "∅"}
                </p>
                <p className="rounded border-l-2 border-ok/60 bg-ok/5 px-2.5 py-1.5 text-xs">
                  <span className="mr-1 font-mono text-muted-foreground">#{i}</span>{turnText(mutated, i) || "∅ (removed)"}
                </p>
              </li>
            ) : null)}
          </ul>
          {base.turns.every((_, i) => turnText(base, i) === turnText(mutated, i)) && (
            <p className="text-xs text-muted-foreground">Transcript text unchanged — the mutation targeted the policy set.</p>
          )}
        </Panel>
      )}
    </div>
  );
}
