import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { useCalls, callFiltersToParams, type CallFilters } from "@/hooks/useSentinel";
import { AuditTable } from "@/components/audit/AuditTable";
import { SubmitCallDialog } from "@/components/audit/SubmitCallDialog";
import { EmptyState, ErrorNote, PageHeader, Panel, Skeleton } from "@/components/common/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { CATEGORY_LABELS, describeError } from "@/lib/format";

const SEVERITY_OPTS: Record<string, string> = { all: "All severities", critical: "Critical", high: "High", medium: "Medium", low: "Low", clean: "Clean (no violations)" };
const CATEGORY_OPTS: Record<string, string> = { all: "All categories", ...CATEGORY_LABELS };
const STATUS_OPTS: Record<string, string> = { all: "All statuses", compliant: "Compliant", non_compliant: "Non-compliant" };

const INITIAL: CallFilters = { query: "", severity: "all", category: "all", status: "all", dateFrom: "", dateTo: "", page: 0, pageSize: 15 };

function FilterSelect({ id, label, value, options, onChange }: {
  id: string; label: string; value: string; options: Record<string, string>; onChange: (v: string) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="text-xs text-muted-foreground">{label}</Label>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger id={id} data-testid={id} className="w-full" aria-label={label}>
          <SelectValue>{(v) => options[v as string] ?? String(v)}</SelectValue>
        </SelectTrigger>
        <SelectContent>
          {Object.entries(options).map(([k, v]) => (
            <SelectItem key={k} value={k} data-testid={`${id}-option-${k}`}>{v}</SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export default function CallExplorer() {
  const [filters, setFilters] = useState<CallFilters>(INITIAL);
  const params = useMemo(() => callFiltersToParams(filters), [filters]);
  const { data, isLoading, isError, error, isFetching } = useCalls(params);

  const update = (patch: Partial<CallFilters>) => setFilters((f) => ({ ...f, ...patch, page: patch.page ?? 0 }));
  const total = !isError ? data?.total ?? 0 : 0;
  const pages = Math.max(1, Math.ceil(total / filters.pageSize));

  return (
    <>
      <PageHeader
        overline="Call Audit Explorer"
        title="Inspect audited calls"
        description="Search and filter persisted audits, then open a call to see its PII-masked transcript, highlighted evidence and the exact arithmetic behind its risk score."
        actions={<SubmitCallDialog />}
      />

      <Panel testId="call-filters">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="space-y-1.5 lg:col-span-2">
            <Label htmlFor="filter-search" className="text-xs text-muted-foreground">Search</Label>
            <div className="relative">
              <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input id="filter-search" data-testid="filter-search" className="pl-8" placeholder="Call ID or agent ID"
                value={filters.query} onChange={(e) => update({ query: e.target.value })} />
            </div>
          </div>
          <FilterSelect id="filter-severity" label="Severity" value={filters.severity} options={SEVERITY_OPTS} onChange={(v) => update({ severity: v })} />
          <FilterSelect id="filter-category" label="Category" value={filters.category} options={CATEGORY_OPTS} onChange={(v) => update({ category: v })} />
          <FilterSelect id="filter-status" label="Compliance" value={filters.status} options={STATUS_OPTS} onChange={(v) => update({ status: v })} />
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1.5">
              <Label htmlFor="filter-date-from" className="text-xs text-muted-foreground">From</Label>
              <Input id="filter-date-from" data-testid="filter-date-from" type="date" value={filters.dateFrom} onChange={(e) => update({ dateFrom: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="filter-date-to" className="text-xs text-muted-foreground">To</Label>
              <Input id="filter-date-to" data-testid="filter-date-to" type="date" value={filters.dateTo} onChange={(e) => update({ dateTo: e.target.value })} />
            </div>
          </div>
        </div>
        <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground">
          <span data-testid="calls-result-count">{isLoading ? "Loading…" : `${total.toLocaleString()} matching audit(s)`}{isFetching && !isLoading ? " · refreshing" : ""}</span>
          <Button variant="ghost" size="xs" onClick={() => setFilters(INITIAL)} data-testid="filter-reset">Reset filters</Button>
        </div>
      </Panel>

      <Panel testId="calls-table-panel">
        {isError ? (
          <ErrorNote testId="calls-error" message={`Could not load audits: ${describeError(error)}`} />
        ) : isLoading ? (
          <Skeleton className="h-64 w-full" />
        ) : !data || data.items.length === 0 ? (
          <EmptyState testId="calls-empty" title="No audits match these filters" hint="Clear a filter or submit a new call for auditing." />
        ) : (
          <>
            <AuditTable items={data.items} testId="calls-table" />
            <div className="mt-3 flex items-center justify-end gap-2 text-xs">
              <span className="text-muted-foreground" data-testid="calls-page-indicator">Page {filters.page + 1} of {pages}</span>
              <Button variant="outline" size="icon-xs" aria-label="Previous page" data-testid="calls-prev-page"
                disabled={filters.page === 0} onClick={() => update({ page: filters.page - 1 })}><ChevronLeft /></Button>
              <Button variant="outline" size="icon-xs" aria-label="Next page" data-testid="calls-next-page"
                disabled={filters.page + 1 >= pages} onClick={() => update({ page: filters.page + 1 })}><ChevronRight /></Button>
            </div>
          </>
        )}
      </Panel>
    </>
  );
}
