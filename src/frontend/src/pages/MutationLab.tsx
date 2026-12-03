import { useMemo, useState } from "react";
import { FlaskConical } from "lucide-react";
import { useMutationScenarios, usePolicies, useRunMutation } from "@/hooks/useSentinel";
import { MutationDiffViewer } from "@/components/mutation/MutationDiffViewer";
import { EmptyState, ErrorNote, PageHeader, Panel, RunningBar, Skeleton } from "@/components/common/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { describeError } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Mutation, MutationRunResponse, MutationScenario, MutationType, TranscriptInput } from "@/types/sentinel";

const MUTATION_LABELS: Record<MutationType, string> = {
  replace_text: "Replace text",
  remove_sentence: "Remove sentence containing…",
  append_to_agent_turn: "Append to agent turn",
  disable_policy: "Disable policy",
};

// Client-side preview of the transcript mutation, used ONLY to render the
// before/after text diff. The audit itself runs server-side on the engine.
function previewMutation(base: TranscriptInput, m: Mutation): TranscriptInput {
  const t: TranscriptInput = { ...base, turns: base.turns.map((x) => ({ ...x })) };
  if (m.type === "replace_text" && m.find) t.turns.forEach((x) => { x.text = x.text.split(m.find ?? "").join(m.replace ?? ""); });
  if (m.type === "remove_sentence" && m.find) {
    const needle = m.find.toLowerCase();
    t.turns.forEach((x) => { x.text = x.text.split(/(?<=[.!?])\s+/).filter((s) => !s.toLowerCase().includes(needle)).join(" ").trim(); });
  }
  if (m.type === "append_to_agent_turn") {
    const target = t.turns.find((x) => x.speaker === "agent" && (m.turn_index === undefined || x.index === m.turn_index));
    if (target) target.text = target.text + (m.text ?? "");
  }
  return t;
}

export default function MutationLab() {
  const scenarios = useMutationScenarios();
  const policies = usePolicies();
  const run = useRunMutation();

  const [scenarioId, setScenarioId] = useState<string>("MUT-001");
  const [focusPolicy, setFocusPolicy] = useState<string>("POL-FIN-001");
  const [mutation, setMutation] = useState<Mutation>({ type: "replace_text", find: "Your loan application is currently under review.", replace: "Your loan approval is guaranteed tomorrow." });
  const [result, setResult] = useState<{ res: MutationRunResponse; base: TranscriptInput; mutated: TranscriptInput | null } | null>(null);

  const items = useMemo(() => (!scenarios.isError ? scenarios.data?.items ?? [] : []), [scenarios.data, scenarios.isError]);
  const scenario: MutationScenario | undefined = items.find((s) => s.id === scenarioId);
  const scenarioLabels = useMemo(() => Object.fromEntries(items.map((s) => [s.id, `${s.id} · ${s.name}`])), [items]);
  const policyLabels = useMemo(
    () => Object.fromEntries((!policies.isError ? policies.data?.items ?? [] : []).map((p) => [p.policy_id, `${p.policy_id} · ${p.name}`])),
    [policies.data, policies.isError],
  );

  const loadScenario = (id: string) => {
    setScenarioId(id);
    const s = items.find((x) => x.id === id);
    if (s?.mutations[0]) {
      setMutation({ ...s.mutations[0] });
      const target = s.mutations[0].policy_id ?? s.expected.match(/POL-[A-Z]+-\d{3}/)?.[0];
      if (target) setFocusPolicy(target);
    }
    setResult(null);
  };

  const execute = () => {
    if (!scenario) return;
    run.mutate(
      { transcript: scenario.base, mutations: [mutation] },
      { onSuccess: (res) => setResult({ res, base: scenario.base, mutated: mutation.type === "disable_policy" ? scenario.base : previewMutation(scenario.base, mutation) }) },
    );
  };

  return (
    <>
      <PageHeader
        overline="Policy Mutation Lab"
        title="Counterfactual policy testing"
        description="Pick a transcript and a policy, apply a controlled mutation, and the engine re-audits both versions live. The diff shows newly detected and missed violations, the risk delta and why."
      />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,380px)_1fr]" data-testid="mutation-lab-container">
        <Panel title="Mutation setup" testId="mutation-setup">
          {scenarios.isLoading ? <Skeleton className="h-72 w-full" /> : scenarios.isError ? (
            <ErrorNote message={`Scenarios unavailable: ${describeError(scenarios.error)}`} />
          ) : (
            <div className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="mutation-scenario">1 · Transcript & preset</Label>
                <Select value={scenarioId} onValueChange={loadScenario}>
                  <SelectTrigger id="mutation-scenario" data-testid="mutation-scenario-select" className="w-full">
                    <SelectValue>{(v) => scenarioLabels[v as string] ?? String(v)}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {items.map((s) => <SelectItem key={s.id} value={s.id} data-testid={`mutation-scenario-${s.id}`}>{s.id} · {s.name}</SelectItem>)}
                  </SelectContent>
                </Select>
                {scenario && <p className="text-xs text-muted-foreground">{scenario.description}</p>}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="mutation-policy">2 · Focus policy</Label>
                <Select value={focusPolicy} onValueChange={setFocusPolicy}>
                  <SelectTrigger id="mutation-policy" data-testid="mutation-policy-select" className="w-full">
                    <SelectValue>{(v) => policyLabels[v as string] ?? String(v)}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {Object.entries(policyLabels).map(([id, label]) => <SelectItem key={id} value={id}>{label}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="mutation-type">3 · Controlled mutation</Label>
                <Select value={mutation.type} onValueChange={(v: string) => setMutation({ type: v as MutationType, policy_id: v === "disable_policy" ? focusPolicy : undefined })}>
                  <SelectTrigger id="mutation-type" data-testid="mutation-type-select" className="w-full">
                    <SelectValue>{(v) => MUTATION_LABELS[v as MutationType] ?? String(v)}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {(Object.keys(MUTATION_LABELS) as MutationType[]).map((k) => <SelectItem key={k} value={k}>{MUTATION_LABELS[k]}</SelectItem>)}
                  </SelectContent>
                </Select>
                {(mutation.type === "replace_text" || mutation.type === "remove_sentence") && (
                  <Input aria-label="Find text" data-testid="mutation-find" placeholder="Text to find" value={mutation.find ?? ""}
                    onChange={(e) => setMutation({ ...mutation, find: e.target.value })} />
                )}
                {mutation.type === "replace_text" && (
                  <Input aria-label="Replacement text" data-testid="mutation-replace" placeholder="Replacement" value={mutation.replace ?? ""}
                    onChange={(e) => setMutation({ ...mutation, replace: e.target.value })} />
                )}
                {mutation.type === "append_to_agent_turn" && (
                  <Input aria-label="Text to append" data-testid="mutation-append" placeholder="Text appended to the first agent turn" value={mutation.text ?? ""}
                    onChange={(e) => setMutation({ ...mutation, text: e.target.value })} />
                )}
                {mutation.type === "disable_policy" && (
                  <p className="text-xs text-muted-foreground">Disables <span className="font-mono">{focusPolicy}</span> for the mutated run only.</p>
                )}
              </div>

              {scenario && <p className="rounded-md bg-muted/60 px-2.5 py-2 text-xs"><span className="font-semibold">Expected:</span> {scenario.expected}</p>}

              <Button className="w-full" onClick={execute} disabled={run.isPending || !scenario} data-testid="mutation-run-button">
                <FlaskConical /> {run.isPending ? "Re-auditing…" : "Run mutation audit"}
              </Button>
              {run.isError && <ErrorNote testId="mutation-error" message={describeError(run.error)} />}

              {scenario && (
                <div>
                  <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">Base transcript</p>
                  <ol className="max-h-64 space-y-1 overflow-auto" data-testid="mutation-base-transcript">
                    {scenario.base.turns.map((t, i) => (
                      <li key={i} className={cn("rounded px-2 py-1 text-[11px]", t.speaker === "agent" ? "bg-primary/5" : "bg-muted/50")}>
                        <span className="mr-1 font-semibold uppercase text-muted-foreground">{t.speaker}</span>{t.text}
                      </li>
                    ))}
                  </ol>
                </div>
              )}
            </div>
          )}
        </Panel>

        <div>
          {run.isPending && <RunningBar label="Executing the engine on original and mutated transcripts…" />}
          {result ? (
            <MutationDiffViewer result={result.res} base={result.base} mutated={result.mutated}
              focusPolicy={mutation.type === "disable_policy" ? mutation.policy_id ?? focusPolicy : focusPolicy} />
          ) : !run.isPending && (
            <EmptyState testId="mutation-empty" title="No mutation executed yet" hint="Choose a preset or build your own mutation, then run it. Results come from two real engine executions." />
          )}
        </div>
      </div>
    </>
  );
}
