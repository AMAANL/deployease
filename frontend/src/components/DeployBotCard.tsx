import { useState } from "react";
import { Badge, Card } from "./ui";

export interface DiagnosisMatch {
  id: string;
  title: string;
  plain_explanation: string;
  fix_steps: string[];
  severity: string;
  evidence_line_numbers: number[];
  evidence_lines: string[];
}

export function DeployBotCard({ matches }: { matches: DiagnosisMatch[] }) {
  const [showLines, setShowLines] = useState(false);
  if (matches.length === 0) return null;

  const top = matches[0];
  const tone = top.severity === "critical" || top.severity === "high" ? "bad" : "warn";

  return (
    <Card className="border-sky-500/40 bg-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-sky-400">
          DeployBot (Tier 0 — instant rule check)
        </span>
        <Badge tone={tone}>{top.severity}</Badge>
      </div>

      <h3 className="mt-2 text-lg font-bold text-white">What happened: {top.title}</h3>
      <p className="mt-2 text-sm text-slate-300">
        <strong className="text-white">Why:</strong> {top.plain_explanation}
      </p>

      <div className="mt-4">
        <h4 className="text-sm font-semibold text-white">How to fix:</h4>
        <ol className="mt-1.5 list-decimal list-inside space-y-1 text-sm text-slate-300">
          {top.fix_steps.map((step, i) => (
            <li key={i}>{step}</li>
          ))}
        </ol>
      </div>

      <div className="mt-4">
        <button
          type="button"
          onClick={() => setShowLines((s) => !s)}
          className="text-xs font-medium text-sky-400 hover:text-sky-300 underline underline-offset-4"
        >
          {showLines
            ? "Hide log lines"
            : `Show log lines (${top.evidence_line_numbers.map((n) => `#${n}`).join(", ")})`}
        </button>
        {showLines && (
          <pre className="mt-2 rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs text-rose-200 font-mono overflow-x-auto">
            {top.evidence_lines
              .map((line, i) => `L${top.evidence_line_numbers[i]}: ${line}`)
              .join("\n")}
          </pre>
        )}
      </div>
    </Card>
  );
}
