import { useCallback, useEffect, useState, type FormEvent } from "react";
import { DeployBotCard, type DiagnosisMatch } from "../components/DeployBotCard";
import { LogViewer } from "../components/LogViewer";
import { Badge, Button, Card } from "../components/ui";
import { API_URL, apiFetch, type Deployment, type EnvVarMasked, type Project } from "../lib/api";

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
  const [envVars, setEnvVars] = useState<EnvVarMasked[]>([]);
  const [envKey, setEnvKey] = useState("");
  const [envValue, setEnvValue] = useState("");
  const [buildLogLines, setBuildLogLines] = useState<string[]>([]);
  const [runtimeLogLines, setRuntimeLogLines] = useState<string[]>([]);
  const [diagnosis, setDiagnosis] = useState<DiagnosisMatch[]>([]);
  const [deploying, setDeploying] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const latest = deployments[0] ?? null;

  const loadAll = useCallback(async () => {
    try {
      const [list, vars] = await Promise.all([
        apiFetch<Deployment[]>(`/api/projects/${project.id}/deployments`, {}, token),
        apiFetch<EnvVarMasked[]>(`/api/projects/${project.id}/env-vars`, {}, token),
      ]);
      setDeployments(list);
      setEnvVars(vars);
      if (list[0]?.build_logs) {
        setBuildLogLines(list[0].build_logs.split("\n"));
      }
      if (list[0] && (list[0].status === "failed" || list[0].status === "unhealthy")) {
        const diag = await apiFetch<{ tier: number; matches: DiagnosisMatch[] }>(
          `/api/deployments/${list[0].id}/diagnosis`,
          {},
          token
        );
        setDiagnosis(diag.matches);
      } else {
        setDiagnosis([]);
      }
    } catch {
      // Keep UI calm when offline in unit tests
    }
  }, [project.id, token]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!latest || (latest.status !== "queued" && latest.status !== "building")) return;
    let ws: WebSocket | null = null;
    let cancelled = false;
    const wsBase = API_URL.replace(/^http/, "ws");

    apiFetch<{ ticket: string }>(
      `/api/deployments/${latest.id}/ws-ticket`,
      { method: "POST" },
      token
    )
      .then(({ ticket }) => {
        if (cancelled) return;
        ws = new WebSocket(
          `${wsBase}/api/ws/deployments/${latest.id}/logs?ticket=${encodeURIComponent(ticket)}`
        );
        ws.onmessage = (event) => {
          setBuildLogLines((prev) => [...prev, String(event.data)]);
        };
        ws.onclose = () => {
          void loadAll();
        };
      })
      .catch(() => {
        // Fallback: polling via next action
      });

    return () => {
      cancelled = true;
      ws?.close();
    };
  }, [latest, token, loadAll]);

  async function runAction(label: string, path: string, confirmText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setActionError(null);
    setDeploying(true);
    try {
      await apiFetch(path, { method: "POST" }, token);
      await loadAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : `Could not ${label}.`);
    } finally {
      setDeploying(false);
    }
  }

  async function handleDeploy() {
    setBuildLogLines([]);
    await runAction("deploy", `/api/projects/${project.id}/deployments`);
  }

  async function handleSaveEnvVar(e: FormEvent) {
    e.preventDefault();
    setActionError(null);
    try {
      await apiFetch<EnvVarMasked>(
        `/api/projects/${project.id}/env-vars`,
        {
          method: "PUT",
          body: JSON.stringify({ key: envKey.trim().toUpperCase(), value: envValue }),
        },
        token
      );
      setEnvKey("");
      setEnvValue("");
      await loadAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save secret.");
    }
  }

  async function handleDeleteEnvVar(envId: string, key: string) {
    if (!window.confirm(`Remove environment variable ${key}? Redeploy to apply.`)) return;
    await apiFetch(`/api/projects/${project.id}/env-vars/${envId}`, { method: "DELETE" }, token);
    await loadAll();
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
      : latest?.status === "failed" || latest?.status === "unhealthy"
        ? "bad"
        : "warn";

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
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
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={statusTone}>{latest?.status ?? "Not deployed"}</Badge>
          <Button onClick={handleDeploy} disabled={deploying}>
            {deploying ? "Working..." : latest ? "Redeploy" : "Deploy"}
          </Button>
          {latest && latest.status !== "running" && (
            <Button
              variant="secondary"
              onClick={() => runAction("start", `/api/deployments/${latest.id}/start`)}
            >
              Start
            </Button>
          )}
          {latest && latest.status === "running" && (
            <>
              <Button
                variant="secondary"
                onClick={() =>
                  runAction(
                    "restart",
                    `/api/deployments/${latest.id}/restart`,
                    "Restart this app? Visitors may see a brief pause."
                  )
                }
              >
                Restart
              </Button>
              <Button
                variant="secondary"
                onClick={() =>
                  runAction(
                    "stop",
                    `/api/deployments/${latest.id}/stop`,
                    "Stop this app? It will go offline until you start it again."
                  )
                }
              >
                Stop
              </Button>
            </>
          )}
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
                  : latest?.status === "failed" || latest?.status === "unhealthy"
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
                  : latest?.status === "unhealthy"
                    ? "App crashed repeatedly (unhealthy). Check logs before restarting."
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

      <Card>
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          Environment Variables (Encrypted at Rest)
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Saved values are encrypted and never shown again. Redeploy after making changes.
        </p>

        <form onSubmit={handleSaveEnvVar} className="mt-4 flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            required
            placeholder="KEY_NAME"
            value={envKey}
            onChange={(e) => setEnvKey(e.target.value)}
            className="sm:w-48 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          />
          <input
            type="password"
            required
            placeholder="Secret value"
            value={envValue}
            onChange={(e) => setEnvValue(e.target.value)}
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          />
          <Button type="submit">Save</Button>
        </form>

        {envVars.length > 0 && (
          <ul className="mt-4 divide-y divide-slate-800 text-sm">
            {envVars.map((v) => (
              <li key={v.id} className="py-2 flex items-center justify-between gap-4">
                <span className="font-mono text-sky-300">{v.key}</span>
                <div className="flex items-center gap-3">
                  <span className="text-slate-500">{v.value}</span>
                  <button
                    type="button"
                    onClick={() => handleDeleteEnvVar(v.id, v.key)}
                    className="text-xs text-rose-300 hover:text-rose-200"
                  >
                    Remove
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card>
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          Deployment History
        </h2>
        {deployments.length === 0 ? (
          <p className="mt-2 text-sm text-slate-400">No deployments yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-800 text-sm">
            {deployments.map((d, idx) => (
              <li key={d.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone={d.status === "running" || d.status === "built" ? "good" : d.status === "failed" ? "bad" : "warn"}>
                      {d.status}
                    </Badge>
                    <span className="font-mono text-xs text-slate-300">
                      {d.commit_sha ? d.commit_sha.slice(0, 7) : d.id.slice(0, 8)}
                    </span>
                    {d.duration_seconds !== null && (
                      <span className="text-xs text-slate-400">{d.duration_seconds}s</span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {new Date(d.created_at).toLocaleString()}
                  </p>
                </div>
                {idx > 0 && d.image_ref && ["built", "running", "stopped"].includes(d.status) && (
                  <Button
                    variant="secondary"
                    className="px-3 py-1 text-xs"
                    onClick={() =>
                      runAction(
                        "rollback",
                        `/api/deployments/${d.id}/rollback`,
                        "Roll back to this previous version?"
                      )
                    }
                  >
                    Rollback
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {diagnosis.length > 0 && <DeployBotCard matches={diagnosis} />}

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
