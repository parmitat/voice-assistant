import { useState } from "react";
import { CheckCircle2, Play, XCircle } from "lucide-react";
import { toast } from "sonner";
import { useRunSuite, useTestCatalog, useTestHistory } from "@/hooks/useSentinel";
import { EmptyState, ErrorNote, PageHeader, Panel, RunningBar, Skeleton, Stat } from "@/components/common/primitives";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { describeError, formatDateTime, formatMs } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { CatalogEntry, CheckResult, SuiteName, SuiteResponse } from "@/types/sentinel";

function ResultRow({ entry, result }: { entry: CatalogEntry; result?: CheckResult }) {
  return (
    <li data-testid={`check-${entry.id}`} className={cn("rounded-md border px-3 py-2.5", result && !result.passed && "border-sev-critical/50 bg-sev-critical/5")}>
      <div className="flex items-start gap-3">
        <span className="mt-0.5">
          {!result ? <span className="block size-4 rounded-full border border-dashed border-muted-foreground" aria-label="Not run" /> :
            result.passed ? <CheckCircle2 className="size-4 text-ok" aria-label="Passed" /> : <XCircle className="size-4 text-sev-critical" aria-label="Failed" />}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-semibold">{entry.id}</span>
            <span className="text-sm font-medium">{entry.name}</span>
            {entry.kind && <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">{entry.kind.replace("_", " ")}</span>}
            {result && <span className="ml-auto font-mono text-[11px] text-muted-foreground" data-testid={`check-${entry.id}-duration`}>{formatMs(result.duration_ms)}</span>}
          </div>
          <p className="mt-0.5 text-xs text-muted-foreground">{entry.description}</p>
          {result && (
            <p data-testid={`check-${entry.id}-detail`} className={cn("mt-1.5 font-mono text-[11px] leading-relaxed", result.passed ? "text-muted-foreground" : "text-sev-critical")}>
              {result.passed ? "✓ " : "✗ "}{result.detail}
            </p>
          )}
        </div>
      </div>
    </li>
  );
}

export default function InvariantLab() {
  const catalog = useTestCatalog();
  const history = useTestHistory();
  const run = useRunSuite();
  const [last, setLast] = useState<SuiteResponse | null>(null);

  const latest = last ?? (!history.isError ? history.data?.items[0] : undefined) ?? null;
  const byId = new Map((latest?.results ?? []).map((r) => [r.id, r]));

  const execute = (suite: SuiteName) =>
    run.mutate(suite, {
      onSuccess: (res) => {
        setLast(res);
        toast[res.failed === 0 ? "success" : "error"](`${res.suite}: ${res.passed}/${res.total} passed in ${formatMs(res.duration_ms)}`);
      },
    });

  const cat = !catalog.isError ? catalog.data : undefined;

  return (
    <>
      <PageHeader
        overline="Invariant Test Lab"
        title="System invariants & adversarial suite"
        description="Each check executes the real engine (and the real persistence layer for I1, I8, I11) and reports measured results. Nothing here is pre-recorded."
        actions={
          <>
            <Button size="sm" variant="outline" disabled={run.isPending} onClick={() => execute("adversarial")} data-testid="btn-run-adversarial">Run adversarial</Button>
            <Button size="sm" variant="outline" disabled={run.isPending} onClick={() => execute("invariants")} data-testid="btn-run-invariants">Run invariants</Button>
            <Button size="sm" disabled={run.isPending} onClick={() => execute("all")} data-testid="btn-run-invariant-suite"><Play /> Run all suites</Button>
          </>
        }
      />
      {run.isPending && <RunningBar label="Executing suites against the live engine…" />}
      {run.isError && <ErrorNote testId="suite-run-error" message={describeError(run.error)} />}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5" data-testid="suite-summary">
        <Stat label="Last suite" value={latest?.suite ?? "—"} hint={latest ? formatDateTime(latest.started_at) : "not run yet"} testId="suite-name" />
        <Stat label="Total checks" value={latest?.total ?? "—"} testId="suite-total" />
        <Stat label="Passed" value={latest?.passed ?? "—"} tone="ok" testId="suite-passed" />
        <Stat label="Failed" value={latest?.failed ?? "—"} tone={latest && latest.failed > 0 ? "critical" : "default"} testId="suite-failed" />
        <Stat label="Execution time" value={latest ? formatMs(latest.duration_ms) : "—"} testId="suite-duration" />
      </div>

      {catalog.isError && <ErrorNote message={`Test catalog unavailable: ${describeError(catalog.error)}`} />}
      {catalog.isLoading ? <Skeleton className="h-96 w-full" /> : cat && (
        <Tabs defaultValue="invariants">
          <TabsList>
            <TabsTrigger value="invariants" data-testid="tab-invariants">Invariants ({cat.invariants.length})</TabsTrigger>
            <TabsTrigger value="adversarial" data-testid="tab-adversarial">Adversarial ({cat.adversarial.length})</TabsTrigger>
            <TabsTrigger value="history" data-testid="tab-history">Run history</TabsTrigger>
          </TabsList>
          <TabsContent value="invariants">
            <ul className="mt-3 grid gap-2 lg:grid-cols-2" data-testid="invariant-list">
              {cat.invariants.map((e) => <ResultRow key={e.id} entry={e} result={byId.get(e.id)} />)}
            </ul>
          </TabsContent>
          <TabsContent value="adversarial">
            <ul className="mt-3 grid gap-2 lg:grid-cols-2" data-testid="adversarial-list">
              {cat.adversarial.map((e) => <ResultRow key={e.id} entry={e} result={byId.get(e.id)} />)}
            </ul>
          </TabsContent>
          <TabsContent value="history">
            <Panel testId="suite-history">
              {!history.data || history.data.items.length === 0 ? <EmptyState title="No suite runs recorded yet" /> : (
                <ul className="divide-y">
                  {history.data.items.map((h) => (
                    <li key={h.id} className="flex items-center gap-3 py-2 text-xs">
                      <span className={cn("size-2 rounded-full", h.failed === 0 ? "bg-ok" : "bg-sev-critical")} aria-hidden />
                      <span className="font-mono">{h.suite}</span>
                      <span>{h.passed}/{h.total} passed</span>
                      <span className="text-muted-foreground">{formatMs(h.duration_ms)}</span>
                      <span className="ml-auto text-muted-foreground">{formatDateTime(h.started_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </TabsContent>
        </Tabs>
      )}
    </>
  );
}
