import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

type ApiState = "checking" | "ok" | "offline";

export default function App() {
  const [apiState, setApiState] = useState<ApiState>("checking");

  useEffect(() => {
    let active = true;
    fetch(`${API_URL}/health`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error("bad status"))))
      .then((data: { status?: string }) => {
        if (active) setApiState(data.status === "ok" ? "ok" : "offline");
      })
      .catch(() => {
        if (active) setApiState("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  const badgeClass =
    apiState === "ok"
      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/40"
      : apiState === "offline"
        ? "bg-rose-500/15 text-rose-300 border-rose-500/40"
        : "bg-amber-500/15 text-amber-300 border-amber-500/40";

  const badgeText =
    apiState === "ok"
      ? "API is running"
      : apiState === "offline"
        ? "API offline"
        : "Checking API...";

  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <div className="max-w-lg w-full rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-xl">
        <span className="inline-block text-xs font-semibold uppercase tracking-wider text-sky-400">
          Week 1 Skeleton
        </span>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-white">
          Hello from DeployEase
        </h1>
        <p className="mt-3 text-slate-300 leading-relaxed">
          Your beginner-friendly, security-first app hosting platform is up and running locally.
        </p>

        <div className="mt-6 flex items-center gap-3">
          <span className={`inline-flex items-center rounded-full border px-3 py-1 text-sm font-medium ${badgeClass}`}>
            {badgeText}
          </span>
          <a
            href={`${API_URL}/docs`}
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium text-sky-400 hover:text-sky-300 underline underline-offset-4"
          >
            Open API Docs
          </a>
        </div>
      </div>
    </main>
  );
}
