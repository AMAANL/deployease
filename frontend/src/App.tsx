import { useState } from "react";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { AuthPage } from "./pages/AuthPage";
import { API_URL } from "./lib/api";

function ProtectedHome() {
  const { user, loading, logout } = useAuth();
  const [mode, setMode] = useState<"login" | "signup">("login");

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-300">
        Checking your session...
      </main>
    );
  }

  if (!user) {
    return (
      <AuthPage
        mode={mode}
        onSwitchMode={() => setMode((m) => (m === "login" ? "signup" : "login"))}
      />
    );
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-6 bg-slate-950">
      <div className="max-w-lg w-full rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-xl">
        <span className="inline-block text-xs font-semibold uppercase tracking-wider text-emerald-400">
          Signed in ({user.role})
        </span>
        <h1 className="mt-2 text-2xl font-bold text-white">Hello from DeployEase</h1>
        <p className="mt-2 text-slate-300">
          You are logged in as <strong className="text-white">{user.email}</strong>.
        </p>

        <div className="mt-6 flex items-center gap-4">
          <button
            type="button"
            onClick={logout}
            className="rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-medium text-slate-100 hover:bg-slate-700"
          >
            Log out
          </button>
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

export default function App() {
  return (
    <AuthProvider>
      <ProtectedHome />
    </AuthProvider>
  );
}
