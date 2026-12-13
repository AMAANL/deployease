import { useCallback, useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Badge, Button, Card, EmptyState } from "./components/ui";
import { API_URL, apiFetch, type Project, type Quota } from "./lib/api";
import { AuthPage } from "./pages/AuthPage";
import { NewProjectWizard } from "./pages/NewProjectWizard";
import { ProjectDetailPage } from "./pages/ProjectDetailPage";

type View =
  | { kind: "list" }
  | { kind: "new" }
  | { kind: "detail"; projectId: string };

function Workspace() {
  const { user, token, loading, logout } = useAuth();
  const [authMode, setAuthMode] = useState<"login" | "signup">("login");
  const [view, setView] = useState<View>({ kind: "list" });
  const [projects, setProjects] = useState<Project[]>([]);
  const [quota, setQuota] = useState<Quota>({ used: 0, max_projects: 3 });
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!token) return;
    try {
      setError(null);
      const [projectList, quotaInfo] = await Promise.all([
        apiFetch<Project[]>("/api/projects", {}, token),
        apiFetch<Quota>("/api/projects/quota", {}, token),
      ]);
      setProjects(projectList);
      setQuota(quotaInfo);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load projects.");
    }
  }, [token]);

  useEffect(() => {
    if (token) {
      void loadData();
    }
  }, [token, loadData]);

  async function handleDelete(projectId: string) {
    if (!token) return;
    await apiFetch(`/api/projects/${projectId}`, { method: "DELETE" }, token);
    await loadData();
    setView({ kind: "list" });
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-300">
        Checking your session...
      </main>
    );
  }

  if (!user || !token) {
    return (
      <AuthPage
        mode={authMode}
        onSwitchMode={() => setAuthMode((m) => (m === "login" ? "signup" : "login"))}
      />
    );
  }

  const selectedProject =
    view.kind === "detail" ? projects.find((p) => p.id === view.projectId) ?? null : null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col md:flex-row">
      <aside className="w-full md:w-64 border-b md:border-b-0 md:border-r border-slate-800 bg-slate-900/60 p-5 flex flex-col gap-6">
        <div>
          <span className="text-lg font-bold text-white">DeployEase</span>
          <p className="text-xs text-slate-400 mt-0.5">Beginner-friendly PaaS</p>
        </div>

        <nav className="flex md:flex-col gap-2">
          <button
            type="button"
            onClick={() => setView({ kind: "list" })}
            className={`text-left rounded-lg px-3 py-2 text-sm font-medium ${
              view.kind === "list"
                ? "bg-sky-500/15 text-sky-300"
                : "text-slate-300 hover:bg-slate-800"
            }`}
          >
            Projects
          </button>
          <button
            type="button"
            onClick={() => setView({ kind: "new" })}
            className={`text-left rounded-lg px-3 py-2 text-sm font-medium ${
              view.kind === "new"
                ? "bg-sky-500/15 text-sky-300"
                : "text-slate-300 hover:bg-slate-800"
            }`}
          >
            + New Project
          </button>
          <a
            href={`${API_URL}/docs`}
            target="_blank"
            rel="noreferrer"
            className="text-left rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800"
          >
            API Docs
          </a>
        </nav>

        <div className="mt-auto space-y-3 pt-4 border-t border-slate-800">
          <div className="text-xs text-slate-400">
            <p className="truncate font-medium text-slate-200">{user.email}</p>
            <p className="mt-0.5">Role: {user.role}</p>
          </div>
          <Button variant="secondary" className="w-full" onClick={logout}>
            Log out
          </Button>
        </div>
      </aside>

      <main className="flex-1 p-6 md:p-10">
        {error && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
          >
            {error}
          </div>
        )}

        {view.kind === "new" && (
          <NewProjectWizard
            token={token}
            onCancel={() => setView({ kind: "list" })}
            onCreated={async (project) => {
              await loadData();
              setView({ kind: "detail", projectId: project.id });
            }}
          />
        )}

        {view.kind === "detail" && selectedProject && (
          <ProjectDetailPage
            project={selectedProject}
            token={token}
            onBack={() => setView({ kind: "list" })}
            onDelete={handleDelete}
          />
        )}

        {view.kind === "list" && (
          <div className="max-w-4xl space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h1 className="text-2xl font-bold text-white">Your Projects</h1>
                <p className="text-sm text-slate-400">
                  Free quota: {quota.used} of {quota.max_projects} projects used
                </p>
              </div>
              <Button onClick={() => setView({ kind: "new" })}>New Project</Button>
            </div>

            {projects.length === 0 ? (
              <EmptyState
                title="No projects yet"
                description="Connect a public GitHub repository to create your first project."
                action={<Button onClick={() => setView({ kind: "new" })}>Create your first project</Button>}
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {projects.map((project) => (
                  <button
                    key={project.id}
                    type="button"
                    onClick={() => setView({ kind: "detail", projectId: project.id })}
                    className="text-left"
                  >
                    <Card className="h-full hover:border-sky-500/50 transition">
                      <div className="flex items-start justify-between gap-3">
                        <h2 className="text-lg font-semibold text-white">{project.name}</h2>
                        <Badge tone="warn">Not deployed</Badge>
                      </div>
                      <p className="mt-2 text-xs text-slate-400 truncate">{project.repo_url}</p>
                      <div className="mt-4 flex flex-wrap gap-2">
                        <Badge>{project.sleep_policy}</Badge>
                        <Badge>{project.isolation_level}</Badge>
                      </div>
                    </Card>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Workspace />
    </AuthProvider>
  );
}
