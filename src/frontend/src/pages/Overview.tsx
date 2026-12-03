import { Link } from "react-router-dom";
import { Activity, AlertOctagon, CheckCircle2, Clock, PhoneCall, ShieldAlert } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useOverview } from "@/hooks/useSentinel";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { AuditTable } from "@/components/audit/AuditTable";
import { EmptyState, ErrorNote, PageHeader, Panel, Skeleton } from "@/components/common/primitives";
import { buttonVariants } from "@/components/ui/button";
import { categoryLabel, describeError, formatMs, formatNumber, formatPct } from "@/lib/format";

const tooltipStyle = {
  background: "var(--popover)",
  border: "1px solid var(--border)",
  borderRadius: 6,
  fontSize: 12,
  color: "var(--popover-foreground)",
};

export default function Overview() {
  const { data, isLoading, isError, error } = useOverview();
  const live = !isError ? data : undefined;

  const distribution = (live?.distribution ?? []).map((d) => ({ ...d, label: categoryLabel(d.category) }));
  const trend = live?.trend ?? [];

  return (
    <>
      <PageHeader
        overline="Overview"
        title="Safety & invariant telemetry"
        description="Live aggregates computed from persisted audit results. Every figure below is derived from audits the engine actually executed — nothing is hard-coded."
        actions={<Link to="/calls" data-testid="overview-open-explorer" className={buttonVariants({ variant: "outline", size: "sm" })}>Open audit explorer</Link>}
      />
      {isError && <ErrorNote testId="overview-error" message={`Dashboard data unavailable: ${describeError(error)}`} />}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <KpiCard testId="kpi-total-calls" label="Calls audited" icon={PhoneCall} loading={isLoading}
          value={live ? formatNumber(live.total_audits) : null} hint="persisted audit results" />
        <KpiCard testId="kpi-compliant-calls" label="Compliant calls" icon={CheckCircle2} tone="ok" loading={isLoading}
          value={live ? formatNumber(live.compliant) : null} hint={live ? `${formatNumber(live.non_compliant)} non-compliant` : undefined} />
        <KpiCard testId="kpi-compliance-rate" label="Compliance rate" icon={Activity} tone="ok" loading={isLoading}
          value={live ? formatPct(live.compliance_rate) : null} hint="compliant / audited" />
        <KpiCard testId="kpi-violations-total" label="Violations" icon={ShieldAlert} tone="warning" loading={isLoading}
          value={live ? formatNumber(live.violations_total) : null} hint="deduplicated, all severities" />
        <KpiCard testId="kpi-critical-violations" label="Critical" icon={AlertOctagon} tone="critical" loading={isLoading}
          value={live ? formatNumber(live.critical_violations) : null} hint="critical-severity violations" />
        <KpiCard testId="kpi-avg-latency" label="Avg engine latency" icon={Clock} loading={isLoading}
          value={live ? formatMs(live.avg_processing_ms) : null} hint={live ? `p95 ${formatMs(live.p95_processing_ms)} · last 1,000` : undefined} />
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Panel className="lg:col-span-3" title="Violation distribution by category" subtitle="Count of persisted violations" testId="chart-violation-distribution">
          {isLoading ? <Skeleton className="h-64 w-full" /> : distribution.length === 0 ? (
            <EmptyState title="No violations recorded yet" hint="Submit calls or run the seed script to populate the audit store." />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={distribution} layout="vertical" margin={{ left: 8, right: 16 }}>
                  <CartesianGrid horizontal={false} stroke="var(--border)" />
                  <XAxis type="number" allowDecimals={false} tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} stroke="var(--border)" />
                  <YAxis type="category" dataKey="label" width={130} tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} stroke="var(--border)" />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--muted)" }} />
                  <Bar isAnimationActive={false} dataKey="count" name="Violations" fill="var(--chart-1)" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Panel>
        <Panel className="lg:col-span-2" title="Compliance trend" subtitle="Daily compliance rate (%) · last 14 recorded days" testId="chart-compliance-trend">
          {isLoading ? <Skeleton className="h-64 w-full" /> : trend.length === 0 ? (
            <EmptyState title="No trend data yet" />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trend} margin={{ left: -12, right: 8 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                  <XAxis dataKey="date" tickFormatter={(d: string) => d.slice(5)} tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} stroke="var(--border)" />
                  <YAxis domain={[0, 100]} tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} stroke="var(--border)" />
                  <Tooltip contentStyle={tooltipStyle} formatter={(value: number, name: string) => [name === "Compliance %" ? `${value}%` : value, name]} />
                  <Line isAnimationActive={false} type="linear" dataKey="compliance_rate" name="Compliance %" stroke="var(--chart-2)" strokeWidth={2} dot={{ r: 2 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Panel>
      </div>

      <Panel title="Recent audit activity" subtitle="Latest 10 persisted audits" testId="feed-recent-audits">
        {isLoading ? <Skeleton className="h-40 w-full" /> : !live || live.recent.length === 0 ? (
          <EmptyState title="No audits yet" hint="Run `python seed.py` in backend/ or submit a call from the audit explorer." />
        ) : (
          <AuditTable items={live.recent} testId="recent-audits-table" />
        )}
      </Panel>
    </>
  );
}
