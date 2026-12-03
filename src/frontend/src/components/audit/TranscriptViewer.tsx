import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import type { TurnOut, Violation } from "@/types/sentinel";

interface Span {
  start: number;
  end: number;
  violation: Violation;
}

// Merge overlapping evidence spans per turn so a highlight never nests.
function spansForTurn(turnIndex: number, violations: Violation[], textLength: number): Span[] {
  const spans = violations
    .filter((v) => v.evidence.turn_index === turnIndex && v.evidence.start !== null && v.evidence.end !== null)
    .map((v) => ({
      start: Math.max(0, v.evidence.start ?? 0),
      end: Math.min(textLength, v.evidence.end ?? 0),
      violation: v,
    }))
    .filter((s) => s.end > s.start)
    .sort((a, b) => a.start - b.start);
  const merged: Span[] = [];
  for (const span of spans) {
    const last = merged[merged.length - 1];
    if (last && span.start < last.end) {
      last.end = Math.max(last.end, span.end);
    } else {
      merged.push({ ...span });
    }
  }
  return merged;
}

function renderHighlighted(text: string, spans: Span[], turnIndex: number): ReactNode[] {
  const parts: ReactNode[] = [];
  let cursor = 0;
  spans.forEach((span, i) => {
    if (span.start > cursor) parts.push(text.slice(cursor, span.start));
    parts.push(
      <mark
        key={`${turnIndex}-${i}`}
        data-testid={`evidence-highlight-${turnIndex}-${i}`}
        title={`${span.violation.policy_id} — ${span.violation.reason}`}
        className="rounded-sm bg-evidence px-0.5 text-evidence-foreground underline decoration-sev-critical decoration-2 underline-offset-2"
      >
        {text.slice(span.start, span.end)}
      </mark>,
    );
    cursor = span.end;
  });
  if (cursor < text.length) parts.push(text.slice(cursor));
  return parts;
}

const SPEAKER_STYLE: Record<string, string> = {
  agent: "border-primary/50 bg-primary/5",
  customer: "border-border bg-elevated/40",
  system: "border-dashed border-muted-foreground/40 bg-transparent",
};

export function TranscriptViewer({ turns, violations, testId = "call-transcript-viewer" }: {
  turns: TurnOut[];
  violations: Violation[];
  testId?: string;
}) {
  const flaggedTurns = new Set(violations.map((v) => v.evidence.turn_index).filter((i): i is number => i !== null));

  return (
    <ol data-testid={testId} className="space-y-2">
      {turns.map((turn) => {
        const spans = spansForTurn(turn.index, violations, turn.text.length);
        const flagged = flaggedTurns.has(turn.index);
        return (
          <li
            key={turn.index}
            data-testid={`transcript-turn-${turn.index}`}
            className={cn(
              "rounded-md border-l-2 px-3 py-2",
              SPEAKER_STYLE[turn.speaker] ?? SPEAKER_STYLE.system,
              flagged && "ring-1 ring-sev-critical/50",
            )}
          >
            <div className="mb-1 flex items-center gap-2">
              <span className="font-mono text-[10px] text-muted-foreground">#{turn.index.toString().padStart(2, "0")}</span>
              <span className={cn("text-[10px] font-semibold uppercase tracking-[0.16em]", turn.speaker === "agent" ? "text-primary" : "text-muted-foreground")}>
                {turn.speaker}
              </span>
              {flagged && <span className="text-[10px] font-medium text-sev-critical">flagged</span>}
            </div>
            <p className="text-sm leading-relaxed">{renderHighlighted(turn.text, spans, turn.index)}</p>
          </li>
        );
      })}
    </ol>
  );
}
