import { useState } from "react";
import { History, Pencil, Plus } from "lucide-react";
import { toast } from "sonner";
import { useCreatePolicy, usePolicies, usePolicyVersions, useUpdatePolicy } from "@/hooks/useSentinel";
import { CategoryTag, EmptyState, ErrorNote, PageHeader, Panel, SeverityBadge, Skeleton } from "@/components/common/primitives";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { CATEGORY_LABELS, describeError, formatDateTime, SEVERITY_LABELS } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Policy, PolicyCategory, Severity } from "@/types/sentinel";

// Starter rule templates per category — mirror the engine's rule schemas
// (backend/engine/policies.py::validate_policy_rule is the source of truth).
const RULE_TEMPLATES: Record<PolicyCategory, Record<string, unknown>> = {
  custom: { kind: "regex_match", patterns: ["\\bpre-approved\\b"], exclusions: [], scope: "agent", reason: "Agent used prohibited marketing language." },
  pii: { scope: "agent", max_per_call: 10 },
  financial_promise: { variant: "promise", negation_exclusions: true, require_financial_context: true },
  disclosure: { applies_to_products: ["*"], description: "Required disclosure", required_any: ["\\bterms and conditions\\b"] },
  consent: { mode: "pre_interaction", consent_field: "recording", restricted_keywords: "\\b(?:payment|OTP)\\b" },
  escalation: { trigger_keywords: "\\b(?:legal action|lawyer|ombudsman)\\b", label: "legal threat" },
};

function Toggle({ checked, onChange, label, testId, disabled }: {
  checked: boolean; onChange: (v: boolean) => void; label: string; testId: string; disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      data-testid={testId}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        "relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-[background-color,border-color] duration-150 disabled:opacity-50",
        checked ? "border-primary bg-primary" : "border-input bg-muted",
      )}
    >
      <span className={cn("block size-3.5 rounded-full bg-background shadow transition-transform duration-150", checked ? "translate-x-4.5" : "translate-x-0.5")} />
    </button>
  );
}

interface EditorState {
  mode: "create" | "edit";
  policy_id: string;
  name: string;
  description: string;
  category: PolicyCategory;
  severity: Severity;
  enabled: boolean;
  ruleText: string;
}

function editorFrom(policy?: Policy): EditorState {
  if (policy) {
    return {
      mode: "edit", policy_id: policy.policy_id, name: policy.name, description: policy.description,
      category: policy.category, severity: policy.severity, enabled: policy.enabled,
      ruleText: JSON.stringify(policy.rule, null, 2),
    };
  }
  return {
    mode: "create", policy_id: "POL-CUSTOM-001", name: "", description: "", category: "custom",
    severity: "medium", enabled: true, ruleText: JSON.stringify(RULE_TEMPLATES.custom, null, 2),
  };
}

function PolicyEditor({ state, onClose }: { state: EditorState; onClose: () => void }) {
  const [form, setForm] = useState(state);
  const [localError, setLocalError] = useState<string | null>(null);
  const create = useCreatePolicy();
  const update = useUpdatePolicy();
  const pending = create.isPending || update.isPending;
  const serverError = create.error ?? update.error;

  const save = () => {
    setLocalError(null);
    let rule: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(form.ruleText);
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) throw new Error("not an object");
      rule = parsed as Record<string, unknown>;
    } catch {
      setLocalError("Rule configuration must be a JSON object.");
      return;
    }
    if (!form.name.trim()) {
      setLocalError("Policy name is required.");
      return;
    }
    const done = (verb: string) => () => { toast.success(`Policy ${form.policy_id} ${verb}`); onClose(); };
    if (form.mode === "create") {
      create.mutate({ policy_id: form.policy_id.trim(), name: form.name.trim(), description: form.description,
        category: form.category, severity: form.severity, enabled: form.enabled, rule }, { onSuccess: done("created") });
    } else {
      update.mutate({ policyId: form.policy_id, patch: { name: form.name.trim(), description: form.description, severity: form.severity, rule } },
        { onSuccess: done("updated — version bumped") });
    }
  };

  return (
    <Dialog open onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="sm:max-w-2xl" data-testid="policy-editor">
        <DialogHeader>
          <DialogTitle>{form.mode === "create" ? "Create policy" : `Edit ${form.policy_id}`}</DialogTitle>
          <DialogDescription>
            Rules are validated server-side against the engine's schema (regexes compiled, fields typed). Editing rule, severity or text creates a new version; historical audits keep the version they were evaluated with.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="policy-id">Policy ID</Label>
            <Input id="policy-id" data-testid="policy-form-id" value={form.policy_id} disabled={form.mode === "edit"}
              onChange={(e) => setForm({ ...form, policy_id: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="policy-name">Name</Label>
            <Input id="policy-name" data-testid="policy-form-name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="policy-category">Category</Label>
            <Select value={form.category} disabled={form.mode === "edit"}
              onValueChange={(v: string) => setForm({ ...form, category: v as PolicyCategory, ruleText: JSON.stringify(RULE_TEMPLATES[v as PolicyCategory], null, 2) })}>
              <SelectTrigger id="policy-category" data-testid="policy-form-category" className="w-full">
                <SelectValue>{(v) => CATEGORY_LABELS[v as string] ?? String(v)}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {Object.entries(CATEGORY_LABELS).map(([k, v]) => <SelectItem key={k} value={k}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="policy-severity">Severity</Label>
            <Select value={form.severity} onValueChange={(v: string) => setForm({ ...form, severity: v as Severity })}>
              <SelectTrigger id="policy-severity" data-testid="policy-form-severity" className="w-full">
                <SelectValue>{(v) => SEVERITY_LABELS[v as string] ?? String(v)}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {Object.entries(SEVERITY_LABELS).map(([k, v]) => <SelectItem key={k} value={k} data-testid={`policy-form-severity-${k}`}>{v}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="policy-description">Description</Label>
            <Input id="policy-description" data-testid="policy-form-description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="policy-rule">Rule conditions (JSON)</Label>
            <Textarea id="policy-rule" data-testid="policy-form-rule" className="h-44 font-mono text-xs" spellCheck={false}
              value={form.ruleText} onChange={(e) => setForm({ ...form, ruleText: e.target.value })} />
          </div>
        </div>
        {localError && <ErrorNote testId="policy-form-local-error" message={localError} />}
        {serverError && <ErrorNote testId="policy-form-server-error" message={describeError(serverError)} />}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} data-testid="policy-form-cancel">Cancel</Button>
          <Button onClick={save} disabled={pending} data-testid="policy-form-save">{pending ? "Validating…" : "Save policy"}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function VersionSheet({ policyId, onClose }: { policyId: string | null; onClose: () => void }) {
  const { data, isLoading, isError, error } = usePolicyVersions(policyId);
  return (
    <Sheet open={Boolean(policyId)} onOpenChange={(o) => { if (!o) onClose(); }}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-lg" data-testid="policy-versions-sheet">
        <SheetHeader>
          <SheetTitle>{policyId} — version history</SheetTitle>
          <SheetDescription>Immutable snapshots. Audits reference the version they were evaluated with.</SheetDescription>
        </SheetHeader>
        <div className="space-y-3 px-4 pb-6">
          {isLoading && <Skeleton className="h-32 w-full" />}
          {isError && <ErrorNote message={describeError(error)} />}
          {data?.items.map((v) => (
            <div key={v.version} className="rounded-md border p-3" data-testid={`policy-version-${v.version}`}>
              <div className="flex items-center gap-2 text-xs">
                <span className="rounded bg-primary/15 px-1.5 py-0.5 font-mono font-semibold text-primary">v{v.version}</span>
                <span className="capitalize text-muted-foreground">{v.reason}</span>
                <span className="ml-auto text-muted-foreground">{formatDateTime(v.created_at)}</span>
              </div>
              <div className="mt-2 flex items-center gap-2"><SeverityBadge severity={v.snapshot.severity} /><span className="text-xs">{v.snapshot.name}</span></div>
              <pre className="mt-2 max-h-40 overflow-auto rounded bg-muted/60 p-2 font-mono text-[10px] leading-relaxed">{JSON.stringify(v.snapshot.rule, null, 2)}</pre>
            </div>
          ))}
        </div>
      </SheetContent>
    </Sheet>
  );
}

export default function Policies() {
  const { data, isLoading, isError, error } = usePolicies();
  const update = useUpdatePolicy();
  const [editor, setEditor] = useState<EditorState | null>(null);
  const [versionsFor, setVersionsFor] = useState<string | null>(null);
  const policies = !isError ? data?.items ?? [] : [];

  const toggle = (p: Policy, enabled: boolean) =>
    update.mutate({ policyId: p.policy_id, patch: { enabled } }, {
      onSuccess: () => toast.success(`${p.policy_id} ${enabled ? "enabled" : "disabled"} — applies to new audits only`),
      onError: (e) => toast.error(describeError(e)),
    });

  return (
    <>
      <PageHeader
        overline="Policy Management"
        title="Policy registry"
        description="Policies are data, not code: each carries a category, severity, enabled flag, versioned rule configuration and creation timestamp. Disabled policies are never evaluated."
        actions={<Button size="sm" onClick={() => setEditor(editorFrom())} data-testid="policy-create-open"><Plus /> New policy</Button>}
      />
      <Panel testId="policy-management-table">
        {isError ? <ErrorNote testId="policies-error" message={`Could not load policies: ${describeError(error)}`} /> :
          isLoading ? <Skeleton className="h-64 w-full" /> :
          policies.length === 0 ? <EmptyState title="No policies in the registry" hint="Run the seed script to load the default policy set." /> : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Enabled</TableHead>
                  <TableHead>Policy</TableHead>
                  <TableHead className="hidden md:table-cell">Category</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Version</TableHead>
                  <TableHead className="hidden lg:table-cell">Created</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {policies.map((p) => (
                  <TableRow key={p.policy_id} data-testid={`policy-row-${p.policy_id}`} className={cn(!p.enabled && "opacity-60")}>
                    <TableCell>
                      <Toggle checked={p.enabled} label={`Enable ${p.policy_id}`} testId={`policy-toggle-${p.policy_id}`}
                        disabled={update.isPending} onChange={(v) => toggle(p, v)} />
                    </TableCell>
                    <TableCell className="max-w-md whitespace-normal">
                      <p className="font-mono text-xs font-semibold">{p.policy_id}</p>
                      <p className="text-sm">{p.name}</p>
                      <p className="hidden text-xs text-muted-foreground xl:block">{p.description}</p>
                    </TableCell>
                    <TableCell className="hidden md:table-cell"><CategoryTag category={p.category} /></TableCell>
                    <TableCell><SeverityBadge severity={p.severity} testId={`policy-severity-${p.policy_id}`} /></TableCell>
                    <TableCell className="font-mono text-xs" data-testid={`policy-version-${p.policy_id}`}>v{p.version}</TableCell>
                    <TableCell className="hidden text-xs text-muted-foreground lg:table-cell">{formatDateTime(p.created_at)}</TableCell>
                    <TableCell className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button variant="ghost" size="icon-sm" aria-label={`Version history for ${p.policy_id}`} data-testid={`policy-versions-${p.policy_id}`}
                          onClick={() => setVersionsFor(p.policy_id)}><History /></Button>
                        <Button variant="ghost" size="icon-sm" aria-label={`Edit ${p.policy_id}`} data-testid={`policy-edit-${p.policy_id}`}
                          onClick={() => setEditor(editorFrom(p))}><Pencil /></Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
      </Panel>
      {editor && <PolicyEditor state={editor} onClose={() => setEditor(null)} />}
      <VersionSheet policyId={versionsFor} onClose={() => setVersionsFor(null)} />
    </>
  );
}
