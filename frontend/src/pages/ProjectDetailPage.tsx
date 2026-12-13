import { useState } from "react";
import { Badge, Button, Card } from "../components/ui";
import { type Project } from "../lib/api";

interface ProjectDetailPageProps {
  project: Project;
  onBack: () => void;
  onDelete: (id: string) => Promise<void>;
}

export function ProjectDetailPage({ project, onBack, onDelete }: ProjectDetailPageProps) {
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);

  async function handleConfirmDelete() {
    setDeleting(true);
    try {
      await onDelete(project.id);
    } finally {
      setDeleting(false);
    }
  }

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
          <p className="text-sm text-slate-400 mt-1">{project.repo_url} · {project.branch}</p>
        </div>
        <Badge tone="warn">Not deployed yet</Badge>
      </div>

      <Card>
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          App Health (Placeholder)
        </h2>
        <div className="mt-3 flex items-center gap-3">
          <span className="h-3 w-3 rounded-full bg-amber-400" aria-hidden="true" />
          <p className="text-white font-medium">
            Waiting for first deploy — build pipeline arrives in Week 4.
          </p>
        </div>
        <p className="mt-2 text-sm text-slate-400">
          Once deployed, this card will show a traffic light (running fine / sleeping / problem) and plain-language metrics.
        </p>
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
          <p className="mt-1 text-xs text-slate-400">Automatically uses the safest runtime your server supports.</p>
        </Card>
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
