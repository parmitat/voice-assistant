import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { useCall } from "@/hooks/useSentinel";
import { TranscriptViewer } from "@/components/audit/TranscriptViewer";
import { RiskScoreGauge } from "@/components/audit/RiskScoreGauge";
import { ViolationList } from "@/components/audit/ViolationList";
import { ComplianceBadge, ErrorNote, PageHeader, Panel, Skeleton } from "@/components/common/primitives";
import { buttonVariants } from "@/components/ui/button";
import { describeError, formatDateTime, formatMs } from "@/lib/format";
import { ApiError } from "@/lib/api";

function MetaRow({ label, value, testId }: { label: string; value: React.ReactNode; testId?: string }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b py-1.5 text-xs last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span data-testid={testId} className="text-right font-mono">{value}</span>
    </div>
  );
}

export default function CallDetail() {
  const { callId = "" } = useParams();
  const { data, isLoading, isError, error } = useCall(callId);
  const audit = !isError ? data?.audit : undefined;
  const notFound = error instanceof ApiError && error.status === 404;

  return (
    <>
      <PageHeader
        overline="Call inspector"
        title={callId}
        description="Transcript shown with PII masked. Highlighted spans are the exact evidence each policy matched."
        actions={<Link to="/calls" data-testid="call-detail-back" className={buttonVariants({ variant: "outline", size: "sm" })}><ArrowLeft /> All calls</Link>}
      />
      {isError && <ErrorNote testId="call-detail-error" message={notFound ? `No audit exists for call "${callId}".` : describeError(error)} />}
      {isLoading && <Skeleton className="h-96 w-full" />}
      {audit && data && (
        <div className="grid gap-4 lg:grid-cols-5">
          <div className="space-y-4 lg:col-span-2">
            <Panel title="Risk assessment" testId="call-risk-panel">
              <RiskScoreGauge score={audit.risk_score} category={audit.risk_category} breakdown={audit.score_breakdown} testId="call-risk-score" />
            </Panel>
            <Panel title="Audit metadata" testId="call-metadata-panel">
              <MetaRow label="Compliance" value={<ComplianceBadge status={audit.compliance_status} testId="call-compliance-status" />} />
              <MetaRow label="Audit status" value={audit.status} testId="call-audit-status" />
              <MetaRow label="Violations" value={audit.violation_count} testId="call-violation-count" />
              <MetaRow label="Product" value={audit.product} />
              <MetaRow label="Agent" value={audit.agent_id ?? "—"} />
              <MetaRow label="Engine latency" value={formatMs(audit.processing_ms)} testId="call-processing-ms" />
              <MetaRow label="Recorded" value={formatDateTime(audit.recorded_at ?? audit.submitted_at)} />
              <MetaRow label="Engine version" value={audit.engine_version} />
              <MetaRow label="Policy set hash" value={audit.policy_set_hash} testId="call-policy-hash" />
              <div className="pt-2">
                <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">Policy versions at audit time</p>
                <div className="flex flex-wrap gap-1" data-testid="call-policy-versions">
                  {Object.entries(audit.policy_versions).map(([id, v]) => (
                    <span key={id} className="rounded border px-1.5 py-0.5 font-mono text-[10px]">{id} v{v}</span>
                  ))}
                </div>
              </div>
              {audit.error && <div className="pt-2"><ErrorNote message={audit.error} /></div>}
            </Panel>
          </div>
          <div className="space-y-4 lg:col-span-3">
            <Panel title="Violations & explanations" subtitle={`${audit.violation_count} deduplicated violation(s)`} testId="call-violations-panel">
              <ViolationList violations={audit.violations} testId="call-violations" />
            </Panel>
            <Panel title="Transcript" subtitle={`${data.turns.length} turns · PII masked`} testId="call-transcript-panel">
              <TranscriptViewer turns={data.turns} violations={audit.violations} />
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
