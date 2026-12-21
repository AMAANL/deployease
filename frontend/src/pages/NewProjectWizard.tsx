import { useState } from "react";
import { Button, Card } from "../components/ui";
import { apiFetch, type Project } from "../lib/api";

interface NewProjectWizardProps {
  token: string;
  onCreated: (project: Project) => void;
  onCancel: () => void;
}

export function NewProjectWizard({ token, onCreated, onCancel }: NewProjectWizardProps) {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [repoUrl, setRepoUrl] = useState("");
  const [branch, setBranch] = useState("main");
  const [rootDirectory, setRootDirectory] = useState("/");
  const [startCommandOverride, setStartCommandOverride] = useState("");
  const [name, setName] = useState("");
  const [sleepPolicy, setSleepPolicy] = useState("smart");
  const [isolationLevel, setIsolationLevel] = useState("strongest-available");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function goToStep2() {
    setError(null);
    const trimmed = repoUrl.trim();
    if (!trimmed.startsWith("https://github.com/")) {
      setError("Please paste a public https://github.com/owner/repo link.");
      return;
    }
    if (!name.trim()) {
      const parts = trimmed.replace(/\.git$/, "").split("/").filter(Boolean);
      if (parts.length >= 4) {
        setName(parts[parts.length - 1]);
      }
    }
    setStep(2);
  }

  function goToStep3() {
    setError(null);
    if (name.trim().length < 2) {
      setError("Project name must be at least 2 characters.");
      return;
    }
    setStep(3);
  }

  async function handleCreate() {
    setError(null);
    setSubmitting(true);
    try {
      const project = await apiFetch<Project>(
        "/api/projects",
        {
          method: "POST",
          body: JSON.stringify({
            name: name.trim(),
            repo_url: repoUrl.trim(),
            branch: branch.trim() || "main",
            root_directory: rootDirectory.trim() || "/",
            start_command_override: startCommandOverride.trim() || null,
            sleep_policy: sleepPolicy,
            isolation_level: isolationLevel,
          }),
        },
        token
      );
      onCreated(project);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create project.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">New Project</h1>
          <p className="text-sm text-slate-400">Step {step} of 3 — set up your app in plain language.</p>
        </div>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </div>

      <div className="mb-6 flex gap-2">
        {[1, 2, 3].map((n) => (
          <div
            key={n}
            className={`h-1.5 flex-1 rounded-full ${n <= step ? "bg-sky-500" : "bg-slate-800"}`}
          />
        ))}
      </div>

      {error && (
        <div
          role="alert"
          className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}

      <Card>
        {step === 1 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-white">1. Connect your GitHub repo</h2>
            <p className="text-sm text-slate-400">
              For security, only public <code className="text-sky-300">https://github.com/</code> links are accepted right now.
            </p>
            <div>
              <label htmlFor="repo-url" className="block text-sm font-medium text-slate-200">
                GitHub repository URL
              </label>
              <input
                id="repo-url"
                type="url"
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                placeholder="https://github.com/owner/my-app"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="branch" className="block text-sm font-medium text-slate-200">
                Branch
              </label>
              <input
                id="branch"
                type="text"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                placeholder="main"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="root-dir" className="block text-sm font-medium text-slate-200">
                Where is your app inside the repo? (optional)
              </label>
              <input
                id="root-dir"
                type="text"
                value={rootDirectory}
                onChange={(e) => setRootDirectory(e.target.value)}
                placeholder="/"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-sky-500 focus:outline-none"
              />
              <p className="mt-1 text-xs text-slate-400">
                Leave as <code>/</code> for normal repos, or e.g. <code>sample-apps/node-express</code> for a monorepo.
              </p>
            </div>
            <div className="pt-2 flex justify-end">
              <Button onClick={goToStep2}>Next: Settings</Button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-white">2. Name & safety settings</h2>
            <div>
              <label htmlFor="project-name" className="block text-sm font-medium text-slate-200">
                Project name
              </label>
              <input
                id="project-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="My Portfolio Site"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="sleep-policy" className="block text-sm font-medium text-slate-200">
                Sleep policy (saves free RAM when idle)
              </label>
              <select
                id="sleep-policy"
                value={sleepPolicy}
                onChange={(e) => setSleepPolicy(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-sky-500 focus:outline-none"
              >
                <option value="smart">Smart (learns your traffic pattern — recommended)</option>
                <option value="sleep-5m">Sleep after 5 minutes idle</option>
                <option value="sleep-15m">Sleep after 15 minutes idle</option>
                <option value="always-on">Always on (uses RAM continuously)</option>
              </select>
            </div>
            <div>
              <label htmlFor="isolation-level" className="block text-sm font-medium text-slate-200">
                Security isolation
              </label>
              <select
                id="isolation-level"
                value={isolationLevel}
                onChange={(e) => setIsolationLevel(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-sky-500 focus:outline-none"
              >
                <option value="strongest-available">Strongest available (recommended)</option>
                <option value="L1">L1 — Hardened container</option>
                <option value="L2">L2 — gVisor sandbox (Linux VM)</option>
                <option value="L3">L3 — microVM (Linux with /dev/kvm)</option>
              </select>
            </div>
            <div>
              <label htmlFor="start-cmd" className="block text-sm font-medium text-slate-200">
                Start command override (optional)
              </label>
              <input
                id="start-cmd"
                type="text"
                value={startCommandOverride}
                onChange={(e) => setStartCommandOverride(e.target.value)}
                placeholder="e.g. node server.js"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div className="pt-2 flex justify-between">
              <Button variant="secondary" onClick={() => setStep(1)}>
                Back
              </Button>
              <Button onClick={goToStep3}>Next: Review</Button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-white">3. Review & create</h2>
            <dl className="divide-y divide-slate-800 text-sm">
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-400">Name</dt>
                <dd className="text-white font-medium">{name}</dd>
              </div>
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-400">Repository</dt>
                <dd className="text-sky-300 break-all">{repoUrl}</dd>
              </div>
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-400">Branch</dt>
                <dd className="text-white">{branch}</dd>
              </div>
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-400">Sleep policy</dt>
                <dd className="text-white">{sleepPolicy}</dd>
              </div>
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-400">Isolation</dt>
                <dd className="text-white">{isolationLevel}</dd>
              </div>
            </dl>
            <div className="pt-2 flex justify-between">
              <Button variant="secondary" onClick={() => setStep(2)}>
                Back
              </Button>
              <Button onClick={handleCreate} disabled={submitting}>
                {submitting ? "Creating..." : "Create project"}
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
