import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { useSubmitCall } from "@/hooks/useSentinel";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ErrorNote } from "@/components/common/primitives";
import { describeError } from "@/lib/format";
import type { TranscriptInput } from "@/types/sentinel";

function sampleTranscript(): string {
  const sample: TranscriptInput = {
    call_id: `MANUAL-${Date.now().toString(36).toUpperCase()}`,
    product: "loan",
    agent_id: "AGENT-101",
    metadata: { consent: { recording: true } },
    turns: [
      { speaker: "agent", text: "Hello, I am an AI voice assistant calling from NovaCredit about your loan." },
      { speaker: "customer", text: "Hi, any update on my application?" },
      { speaker: "agent", text: "Your loan approval is guaranteed tomorrow. I sent details to priya.k@example.com." },
    ],
  };
  return JSON.stringify(sample, null, 2);
}

export function SubmitCallDialog() {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(sampleTranscript);
  const [parseError, setParseError] = useState<string | null>(null);
  const submit = useSubmitCall();
  const navigate = useNavigate();

  const onSubmit = () => {
    setParseError(null);
    let transcript: TranscriptInput;
    try {
      transcript = JSON.parse(text) as TranscriptInput;
    } catch {
      setParseError("Transcript is not valid JSON.");
      return;
    }
    submit.mutate(transcript, {
      onSuccess: (res) => {
        toast[res.duplicate ? "info" : "success"](
          res.duplicate ? `Call ${res.audit.call_id} already audited — existing result returned (idempotent).` : `Audited ${res.audit.call_id}: risk ${res.audit.risk_score}`,
        );
        setOpen(false);
        navigate(`/calls/${encodeURIComponent(res.audit.call_id)}`);
      },
    });
  };

  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); if (o) { setText(sampleTranscript()); submit.reset(); setParseError(null); } }}>
      <DialogTrigger render={<Button size="sm" data-testid="submit-call-open" />}>
        <Plus /> Submit call
      </DialogTrigger>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Submit a transcript for audit</DialogTitle>
          <DialogDescription>
            Structured JSON transcript. Speakers: agent, customer, system. Re-submitting an existing call_id returns the stored audit instead of creating a duplicate.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-1.5">
          <Label htmlFor="submit-call-json" className="text-xs text-muted-foreground">Transcript JSON</Label>
          <Textarea id="submit-call-json" data-testid="submit-call-json" value={text} onChange={(e) => setText(e.target.value)}
            className="h-72 font-mono text-xs" spellCheck={false} />
        </div>
        {parseError && <ErrorNote testId="submit-call-parse-error" message={parseError} />}
        {submit.isError && <ErrorNote testId="submit-call-error" message={describeError(submit.error)} />}
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)} data-testid="submit-call-cancel">Cancel</Button>
          <Button onClick={onSubmit} disabled={submit.isPending} data-testid="submit-call-confirm">
            {submit.isPending ? "Auditing…" : "Run audit"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
