import { useCallback, useEffect, useState } from "react";
import { LogViewer } from "../components/LogViewer";
import { Badge, Button, Card } from "../components/ui";
import { API_URL, apiFetch, type Deployment, type Project } from "../lib/api";

interface ProjectDetailPageProps {
  project: Project;
  token: string;
  onBack: () => void;
  onDelete: (id: string) => Promise<void>;
}

export function ProjectDetailPage({ project, token, onBack, onDelete }: ProjectDetailPageProps) {
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deployments, setDeployments] = useState<Deployment[]>([]);
  const [buildLogLines, setBuildLogLines] = useState<string[]>([]);
  const [runtimeLogLines, setRuntimeLogLines] = useState<string[]>([]);
  const [deploying, setDeploying] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const latest = deployments[0] ?? null;

  const loadDeployments = useCallback(async () => {
    try {
      const list = await apiFetch<Deployment[]>(
        `/api/projects/${project.id}/deployments`,
        {},
        token
      );
      setDeployments(list);
      if (list[0]?.build_logs) {
        setBuildLogLines(list[0].build_logs.split("\n"));
      }
    } catch {
      // Keep UI calm when offline in unit tests
    }
  }, [project.id, token]);

  useEffect(() => {
    void loadDeployments();
  }, [loadDeployments]);

  useEffect(() => {
    if (!latest || (latest.status !== "queued" && latest.status !== "building")) return;
    const wsBase = API_URL.replace(/^http/, "ws");
    const ws = new WebSocket(
      `${wsBase}/api/ws/deployments/${latest.id}/logs?token=${encodeURIComponent(token)}`
    );
    ws.onmessage = (event) => {
      setBuildLogLines((prev) => [...prev, String(event.data)]);
    };
    ws.onclose = () => {
      void loadDeployments();
    };
    return () => ws.close();
  }, [latest, token, loadDeployments]);

  async function handleDeploy() {
    setActionError(null);
    setDeploying(true);
    try {
      setBuildLogLines([]);
      await apiFetch<Deployment>(
        `/api/projects/${project.id}/deployments`,
        { method: "POST" },
        token
      );
      await loadDeployments();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not start deployment.");
    } finally {
      setDeploying(false);
    }
  }

  async function handleLoadRuntimeLogs() {
    if (!latest) return;
    try {
      const data = await apiFetch<{ lines: string[] }>(
        `/api/deployments/${latest.id}/runtime-logs`,
        {},
        token
      );
      setRuntimeLogLines(data.lines);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not load runtime logs.");
    }
  }

  async function handleConfirmDelete() {
    setDeleting(true);
    try {
      await onDelete(project.id);
    } finally {
      setDeleting(false);
    }
  }

  const liveUrl = latest?.live_url ?? `http://${project.slug}.localtest.me`;
  const statusTone =
    latest?.status === "running"
      ? "good"
      : latest?.status === "failed"
        ? "bad"
        : "warn";

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <button
            type="button"
            onClick={onBack}
            className="text-sm text-sky-400 hover:text-sky-300 mb-2"
          >
            ← Back to projects
          </button>
          <h1 className="text-2xl font-bold text-white">{project.name}</h1>
          <p className="text-sm text-slate-400 mt-1">
            {project.repo_url} · {project.branch}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={statusTone}>{latest?.status ?? "Not deployed"}</Badge>
          <Button onClick={handleDeploy} disabled={deploying}>
            {deploying ? "Queueing..." : "Deploy"}
          </Button>
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {actionError}
        </div>
      )}

      <Card>
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          App Health & Live URL
        </h2>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span
              className={`h-3 w-3 rounded-full ${
                latest?.status === "running"
                  ? "bg-emerald-400"
                  : latest?.status === "failed"
                    ? "bg-rose-400"
                    : "bg-amber-400"
              }`}
              aria-hidden="true"
            />
            <p className="text-white font-medium">
              {latest?.status === "running"
                ? "Running fine"
                : latest?.status === "failed"
                  ? latest.error_message || "Last deploy failed — check build logs below."
                  : "Waiting for deployment."}
            </p>
          </div>
          {latest?.status === "running" && (
            <a
              href={liveUrl}
              target="_blank"
              rel="noreferrer"
              className="text-sm font-medium text-sky-400 hover:text-sky-300 underline underline-offset-4"
            >
              Open {liveUrl}
            </a>
          )}
        </div>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <h3 className="text-sm font-medium text-slate-400">Sleep policy</h3>
          <p className="mt-1 text-lg font-semibold text-white">{project.sleep_policy}</p>
          <p className="mt-1 text-xs text-slate-400">Saves free memory while nobody is visiting.</p>
        </Card>
        <Card>
          <h3 className="text-sm font-medium text-slate-400">Isolation level</h3>
          <p className="mt-1 text-lg font-semibold text-white">{project.isolation_level}</p>
          <p className="mt-1 text-xs text-slate-400">
            L1 hardened defaults (non-root, read-only FS, cap-drop ALL, PID/RAM/CPU caps).
          </p>
        </Card>
      </div>

      <LogViewer
        title="Build logs"
        lines={buildLogLines}
        filename={`${project.slug}-build-logs.txt`}
      />

      <div className="space-y-2">
        <div className="flex justify-end">
          <Button variant="secondary" onClick={handleLoadRuntimeLogs} disabled={!latest}>
            Refresh runtime logs
          </Button>
        </div>
        <LogViewer
          title="Runtime logs"
          lines={runtimeLogLines}
          filename={`${project.slug}-runtime-logs.txt`}
        />
      </div>

      <Card className="border-rose-500/30">
        <h3 className="text-sm font-semibold text-rose-200">Danger zone</h3>
        <p className="mt-1 text-sm text-slate-400">
          Deleting removes this project from your dashboard and frees up 1 slot in your quota.
        </p>
        <div className="mt-4 flex items-center gap-3">
          {!confirming ? (
            <Button variant="danger" onClick={() => setConfirming(true)}>
              Delete project
            </Button>
          ) : (
            <>
              <Button variant="danger" onClick={handleConfirmDelete} disabled={deleting}>
                {deleting ? "Deleting..." : "Confirm delete"}
              </Button>
              <Button variant="secondary" onClick={() => setConfirming(false)}>
                Cancel
              </Button>
            </>
          )}
        </div>
      </Card>
    </div>
  );
}
