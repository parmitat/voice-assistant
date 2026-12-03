import { cn } from "@/lib/utils";
import { RISK_CLASSES, SEVERITY_FILL } from "@/lib/format";
import type { ScoreBreakdown } from "@/types/sentinel";
import { SeverityBadge } from "@/components/common/primitives";

// Semi-circular gauge + transparent breakdown of how the score was computed.
export function RiskScoreGauge({ score, category, breakdown, compact = false, testId = "risk-score" }: {
  score: number;
  category: string;
  breakdown?: ScoreBreakdown | null;
  compact?: boolean;
  testId?: string;
}) {
  const radius = 52;
  const circumference = Math.PI * radius;
  const filled = (Math.min(100, Math.max(0, score)) / 100) * circumference;
  const stroke =
    category === "clean" ? "var(--ok)" :
    category === "critical" ? "var(--sev-critical)" :
    category === "high" ? "var(--sev-high)" :
    category === "medium" ? "var(--sev-medium)" : "var(--sev-low)";

  return (
    <div data-testid={testId} className="space-y-4">
      <div className="flex items-center gap-4">
        <svg viewBox="0 0 128 72" className={compact ? "h-16 w-28" : "h-20 w-36"} role="img" aria-label={`Risk score ${score} of 100`}>
          <path d="M 12 66 A 52 52 0 0 1 116 66" fill="none" stroke="var(--muted)" strokeWidth="10" strokeLinecap="round" />
          <path
            d="M 12 66 A 52 52 0 0 1 116 66"
            fill="none"
            stroke={stroke}
            strokeWidth="10"
            strokeLinecap="round"
            strokeDasharray={`${filled} ${circumference}`}
          />
          <text x="64" y="62" textAnchor="middle" className="fill-foreground font-mono text-[22px] font-semibold">{score}</text>
        </svg>
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">Risk score / 100</p>
          <p data-testid={`${testId}-category`} className={cn("font-heading text-lg font-bold capitalize", RISK_CLASSES[category])}>
            {category}
          </p>
          <p className="text-[11px] text-muted-foreground">Heuristic score — not a calibrated probability</p>
        </div>
      </div>
      {breakdown && !compact && (
        <div className="space-y-2" data-testid={`${testId}-breakdown`}>
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">Severity contributions</p>
          {breakdown.contributions.length === 0 ? (
            <p className="text-xs text-muted-foreground">No violations — score is 0.</p>
          ) : (
            <ul className="space-y-1.5">
              {breakdown.contributions.map((c, i) => (
                <li key={`${c.policy_id}-${i}`} className="flex items-center gap-2 text-xs" data-testid={`score-contribution-${i}`}>
                  <span className="h-1.5 rounded-full" style={{ width: `${Math.max(6, c.weight * 1.6)}px`, background: SEVERITY_FILL[c.severity] }} aria-hidden />
                  <SeverityBadge severity={c.severity} />
                  <span className="font-mono">{c.policy_id}</span>
                  <span className="ml-auto font-mono tabular-nums">+{c.weight}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="rounded-md bg-muted/60 px-2.5 py-2 font-mono text-[11px] leading-relaxed text-muted-foreground">
            score = min(100, Σ weights) = min(100, {breakdown.raw_score}) = <span className="text-foreground">{breakdown.score}</span>
            <br />
            weights: {Object.entries(breakdown.weights).map(([k, v]) => `${k}=${v}`).join(", ")}
          </div>
        </div>
      )}
    </div>
  );
}
