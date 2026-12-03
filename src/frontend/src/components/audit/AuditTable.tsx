import { Link } from "react-router-dom";
import type { AuditRecord } from "@/types/sentinel";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ComplianceBadge, SeverityBadge } from "@/components/common/primitives";
import { categoryLabel, formatDateTime, formatMs, RISK_CLASSES } from "@/lib/format";
import { cn } from "@/lib/utils";

export function AuditTable({ items, testId = "audit-table" }: { items: AuditRecord[]; testId?: string }) {
  return (
    <Table data-testid={testId}>
      <TableHeader>
        <TableRow>
          <TableHead>Call ID</TableHead>
          <TableHead>Recorded</TableHead>
          <TableHead className="hidden md:table-cell">Agent</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Top severity</TableHead>
          <TableHead className="hidden lg:table-cell">Categories</TableHead>
          <TableHead className="text-right">Risk</TableHead>
          <TableHead className="hidden text-right sm:table-cell">Latency</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((a) => (
          <TableRow key={a.call_id} data-testid={`audit-row-${a.call_id}`}>
            <TableCell>
              <Link
                to={`/calls/${encodeURIComponent(a.call_id)}`}
                data-testid={`audit-open-${a.call_id}`}
                className="font-mono text-xs font-medium text-primary underline-offset-2 hover:underline"
              >
                {a.call_id}
              </Link>
            </TableCell>
            <TableCell className="text-xs text-muted-foreground">{formatDateTime(a.recorded_at ?? a.submitted_at)}</TableCell>
            <TableCell className="hidden font-mono text-xs md:table-cell">{a.agent_id ?? "—"}</TableCell>
            <TableCell><ComplianceBadge status={a.compliance_status} /></TableCell>
            <TableCell><SeverityBadge severity={a.max_severity} /></TableCell>
            <TableCell className="hidden max-w-56 truncate text-xs text-muted-foreground lg:table-cell">
              {a.categories.length ? a.categories.map(categoryLabel).join(", ") : "—"}
            </TableCell>
            <TableCell className={cn("text-right font-mono text-sm font-semibold tabular-nums", RISK_CLASSES[a.risk_category])}>
              {a.risk_score}
            </TableCell>
            <TableCell className="hidden text-right font-mono text-xs text-muted-foreground sm:table-cell">{formatMs(a.processing_ms)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
