import { useState } from "react";
import { Gauge } from "lucide-react";
import { toast } from "sonner";
import { useRunBenchmark } from "@/hooks/useSentinel";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ErrorNote, Panel, RunningBar } from "@/components/common/primitives";
import { describeError, formatMs } from "@/lib/format";
import type { BenchmarkMode, BenchmarkRun, BenchmarkRunRequest } from "@/types/sentinel";

const BATCH_OPTIONS = [100, 500, 1000, 5000];
const CONCURRENCY_OPTIONS = [4, 16, 64];
const MODE_LABELS: Record<BenchmarkMode, string> = {
  sequential: "Sequential (baseline)",
  concurrent: "Bounded concurrent (threads)",
  multiprocess: "Multi-process pool",
};
const PROFILE_LABELS: Record<string, string> = { short: "Short (≈7 turns)", medium: "Medium (≈11 turns)", long: "Long (≈21 turns)", mixed: "Mixed" };
const MAX_N = 25000;

function toggle<T>(list: T[], value: T, on: boolean): T[] {
  return on ? Array.from(new Set([...list, value])) : list.filter((v) => v !== value);
}

export function BenchmarkRunner({ onComplete }: { onComplete: (run: BenchmarkRun) => void }) {
  const run = useRunBenchmark();
  const [form, setForm] = useState<BenchmarkRunRequest>({
    n: 5000, seed: 42, batch_sizes: [100, 1000], concurrency_levels: [16], modes: ["sequential", "concurrent"], length_profile: "medium",
  });
  const valid = form.n >= 10 && form.n <= MAX_N && form.modes.length > 0 && form.batch_sizes.length > 0 &&
    (!form.modes.some((m) => m !== "sequential") || form.concurrency_levels.length > 0);

  const execute = () =>
    run.mutate(form, {
      onSuccess: (res) => { onComplete(res); toast.success(`Benchmark complete: ${res.configurations.length} configuration(s) in ${formatMs(res.duration_ms)}`); },
    });

  return (
    <Panel title="Execute real benchmark" subtitle="Generates a seeded synthetic dataset and runs the engine — every number is measured" testId="performance-benchmark-runner">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="bench-n">Calls (max {MAX_N.toLocaleString()})</Label>
            <Input id="bench-n" data-testid="bench-n" type="number" min={10} max={MAX_N} value={form.n}
              onChange={(e) => setForm({ ...form, n: Number(e.target.value) })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="bench-seed">Random seed</Label>
            <Input id="bench-seed" data-testid="bench-seed" type="number" value={form.seed}
              onChange={(e) => setForm({ ...form, seed: Number(e.target.value) })} />
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="bench-profile">Transcript length</Label>
          <Select value={form.length_profile} onValueChange={(v: string) => setForm({ ...form, length_profile: v as BenchmarkRunRequest["length_profile"] })}>
            <SelectTrigger id="bench-profile" data-testid="bench-profile" className="w-full">
              <SelectValue>{(v) => PROFILE_LABELS[v as string] ?? String(v)}</SelectValue>
            </SelectTrigger>
            <SelectContent>
              {Object.entries(PROFILE_LABELS).map(([k, v]) => <SelectItem key={k} value={k}>{v}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <fieldset className="space-y-1.5">
          <legend className="text-sm font-medium">Execution modes</legend>
          {(Object.keys(MODE_LABELS) as BenchmarkMode[]).map((m) => (
            <label key={m} className="flex items-center gap-2 text-sm">
              <Checkbox data-testid={`bench-mode-${m}`} checked={form.modes.includes(m)}
                onCheckedChange={(c) => setForm({ ...form, modes: toggle(form.modes, m, Boolean(c)) })} />
              {MODE_LABELS[m]}
            </label>
          ))}
        </fieldset>
        <fieldset className="space-y-1.5">
          <legend className="text-sm font-medium">Batch sizes</legend>
          <div className="flex flex-wrap gap-3">
            {BATCH_OPTIONS.map((b) => (
              <label key={b} className="flex items-center gap-1.5 font-mono text-xs">
                <Checkbox data-testid={`bench-batch-${b}`} checked={form.batch_sizes.includes(b)}
                  onCheckedChange={(c) => setForm({ ...form, batch_sizes: toggle(form.batch_sizes, b, Boolean(c)).sort((x, y) => x - y) })} />
                {b}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="space-y-1.5">
          <legend className="text-sm font-medium">Concurrency / workers</legend>
          <div className="flex flex-wrap gap-3">
            {CONCURRENCY_OPTIONS.map((c) => (
              <label key={c} className="flex items-center gap-1.5 font-mono text-xs">
                <Checkbox data-testid={`bench-concurrency-${c}`} checked={form.concurrency_levels.includes(c)}
                  onCheckedChange={(on) => setForm({ ...form, concurrency_levels: toggle(form.concurrency_levels, c, Boolean(on)).sort((x, y) => x - y) })} />
                {c}
              </label>
            ))}
          </div>
        </fieldset>
        <Button className="w-full" onClick={execute} disabled={!valid || run.isPending} data-testid="btn-run-benchmark">
          <Gauge /> {run.isPending ? "Benchmark running…" : "Execute benchmark"}
        </Button>
        {!valid && <p className="text-xs text-sev-medium" data-testid="bench-invalid">Choose 10–{MAX_N.toLocaleString()} calls, at least one mode, batch size and (for parallel modes) concurrency level.</p>}
        {run.isPending && <RunningBar label="Generating dataset and executing every configuration…" />}
        {run.isError && <ErrorNote testId="bench-error" message={describeError(run.error)} />}
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          The full 100,000-call benchmark runs from the CLI: <span className="font-mono">python scripts/run_benchmark.py --n 100000</span>.
        </p>
      </div>
    </Panel>
  );
}
