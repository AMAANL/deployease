import { useEffect, useRef } from "react";
import { Button } from "./ui";

interface LogViewerProps {
  title: string;
  lines: string[];
  filename?: string;
}

export function LogViewer({ title, lines, filename = "deployease-logs.txt" }: LogViewerProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [lines.length]);

  function handleDownload() {
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          {title}
        </span>
        <Button variant="secondary" onClick={handleDownload} className="px-3 py-1 text-xs">
          Download logs
        </Button>
      </div>
      <pre className="max-h-80 overflow-y-auto p-4 text-xs leading-relaxed text-slate-200 font-mono whitespace-pre-wrap break-words">
        {lines.length > 0 ? lines.join("\n") : "No logs yet."}
        <div ref={bottomRef} />
      </pre>
    </div>
  );
}
