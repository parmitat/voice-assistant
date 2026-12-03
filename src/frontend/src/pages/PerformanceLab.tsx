import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useBenchmarkHistory } from "@/hooks/useSentinel";
import { BenchmarkRunner } from "@/components/performance/BenchmarkRunner";
import { EmptyState, ErrorNote, PageHeader, Panel, Skeleton, Stat } from "@/components/common/primitives";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { describeError, formatDateTime, formatMs, formatNumber, formatRatio } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { BenchmarkConfig, BenchmarkRun } from "@/types/sentinel";

const tooltipStyle = { background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 6, fontSize: 12, color: "var(--popover-foreground)" };
const configLabel = (c: BenchmarkConfig) => `${c.mode === "sequential" ? "seq" : c.mode === "concurrent" ? "conc" : "proc"} b${c.batch_size}${c.mode === "sequential" ? "" : ` ×${c.concurrency}`}`;

function RunReport({ run }: { run: BenchmarkRun }) {
  const best = run.configurations.reduce<BenchmarkConfig | null>((acc, c) => (!acc || c.throughput_cps > acc.throughput_cps ? c : acc), null);
  const chartData = run.configurations.map((c) => ({ name: configLabel(c), throughput: c.throughput_cps, p50: c.p50_ms, p95: c.p95_ms, p99: c.p99_ms }));
  const failed = run.configurations.reduce((s, c) => s + c.failed, 0);
  const completed = run.configurations.reduce((s, c) => s + c.completed, 0);
  const d = run.detection;

  return (
    <div className="space-y-4" data-testid="benchmark-report">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Records / config" value={formatNumber(run.params.n)} hint={`seed ${run.params.seed} · ${run.params.length_profile}`} testId="bench-total-records" />
        <Stat label="Peak throughput" value={best ? `${formatNumber(best.throughput_cps)}/s` : "—"} hint={best ? configLabel(best) : undefined} tone="ok" testId="bench-peak-throughput" />
        <Stat label="p50 / p95 / p99" value={best ? `${best.p50_ms.toFixed(2)} / ${best.p95_ms.toFixed(2)} / ${best.p99_ms.toFixed(2)}` : "—"} hint="ms per call · best config" testId="bench-latency-percentiles" />
        <Stat label="Audits ok / failed" value={`${formatNumber(completed)} / ${formatNumber(failed)}`} hint="across all configurations" tone={failed ? "critical" : "default"} testId="bench-success-failed" />
        <Stat label="Precision" value={formatRatio(d.precision)} hint={`TP ${formatNumber(d.tp)} · FP ${formatNumber(d.fp)}`} testId="bench-precision" />
        <Stat label="Recall" value={formatRatio(d.recall)} hint={`FN ${formatNumber(d.fn)}`} testId="bench-recall" />
        <Stat label="False-positive rate" value={formatRatio(d.fpr, 5)} hint="FP / (FP + TN), per call×policy" testId="bench-fpr" />
        <Stat label="False-negative rate" value={formatRatio(d.fnr, 5)} hint="FN / (FN + TP)" testId="bench-fnr" />
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title="Throughput by configuration" subtitle="calls / second (local engine)" testId="chart-throughput">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ left: -4, right: 8 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" tick={{ fill: "var(--muted-foreground)", fontSize: 10 }} stroke="var(--border)" />
                <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} stroke="var(--border)" />
                <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--muted)" }} />
                <Bar isAnimationActive={false} dataKey="throughput" name="calls/s" fill="var(--chart-1)" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title="Latency percentiles" subtitle="per-call engine time (ms)" testId="chart-latency">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ left: -4, right: 8 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" tick={{ fill: "var(--muted-foreground)", fontSize: 10 }} stroke="var(--border)" />
                <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} stroke="var(--border)" />
                <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--muted)" }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar isAnimationActive={false} dataKey="p50" fill="var(--chart-2)" />
                <Bar isAnimationActive={false} dataKey="p95" fill="var(--chart-3)" />
                <Bar isAnimationActive={false} dataKey="p99" fill="var(--chart-4)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <Panel title="Sequential vs concurrent · batch-size comparison" testId="bench-config-table">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Mode</TableHead><TableHead>Batch</TableHead><TableHead>Workers</TableHead>
              <TableHead className="text-right">Wall time</TableHead><TableHead className="text-right">Throughput</TableHead>
              <TableHead className="text-right">Avg</TableHead><TableHead className="text-right">p50</TableHead>
              <TableHead className="text-right">p95</TableHead><TableHead className="text-right">p99</TableHead><TableHead className="text-right">Failed</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {run.configurations.map((c, i) => (
              <TableRow key={i} data-testid={`bench-config-row-${i}`} className={cn(c === best && "bg-ok/5")}>
                <TableCell className="text-xs">{c.mode}</TableCell>
                <TableCell className="font-mono text-xs">{c.batch_size}</TableCell>
                <TableCell className="font-mono text-xs">{c.mode === "sequential" ? "1" : c.concurrency}</TableCell>
                <TableCell className="text-right font-mono text-xs">{formatMs(c.wall_ms)}</TableCell>
                <TableCell className="text-right font-mono text-xs font-semibold">{formatNumber(c.throughput_cps)}/s</TableCell>
                <TableCell className="text-right font-mono text-xs">{c.avg_ms.toFixed(3)}</TableCell>
                <TableCell className="text-right font-mono text-xs">{c.p50_ms.toFixed(3)}</TableCell>
                <TableCell className="text-right font-mono text-xs">{c.p95_ms.toFixed(3)}</TableCell>
                <TableCell className="text-right font-mono text-xs">{c.p99_ms.toFixed(3)}</TableCell>
                <TableCell className={cn("text-right font-mono text-xs", c.failed > 0 && "text-sev-critical")}>{c.failed}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground" data-testid="bench-note">{run.note}</p>
      </Panel>
    </div>
  );
}

export default function PerformanceLab() {
  const history = useBenchmarkHistory();
  const [selected, setSelected] = useState<BenchmarkRun | null>(null);
  const runs = !history.isError ? history.data?.items ?? [] : [];
  const current = selected ?? runs[0] ?? null;

  return (
    <>
      <PageHeader
        overline="Performance Lab"
        title="Engine throughput & detection quality"
        description="Benchmarks execute on demand against seeded synthetic data with planted ground truth. Throughput is local engine throughput — database persistence is deliberately excluded and is slower end-to-end."
      />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,340px)_1fr]">
        <div className="space-y-4">
          <BenchmarkRunner onComplete={setSelected} />
          <Panel title="Performance history" subtitle="Persisted benchmark runs" testId="bench-history">
            {history.isLoading ? <Skeleton className="h-24 w-full" /> : history.isError ? (
              <ErrorNote message={describeError(history.error)} />
            ) : runs.length === 0 ? <EmptyState title="No benchmark runs yet" /> : (
              <ul className="space-y-1">
                {runs.map((r) => {
                  const peak = Math.max(...r.configurations.map((c) => c.throughput_cps));
                  return (
                    <li key={r.id}>
                      <button
                        type="button"
                        data-testid={`bench-history-${r.id}`}
                        onClick={() => setSelected(r)}
                        className={cn("flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs transition-[background-color] duration-150 hover:bg-muted",
                          current?.id === r.id && "bg-muted")}
                      >
                        <span className="font-mono">{formatNumber(r.params.n)}</span>
                        <span className="text-muted-foreground">calls · {r.configurations.length} cfg</span>
                        <span className="ml-auto font-mono">{formatNumber(peak)}/s</span>
                        <span className="text-muted-foreground">{formatDateTime(r.started_at)}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </Panel>
        </div>
        <div>
          {current ? <RunReport run={current} /> : (
            <EmptyState testId="bench-empty" title="No benchmark executed yet" hint="Run a benchmark — results appear only after a real execution completes." />
          )}
        </div>
      </div>
    </>
  );
}
