export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export interface User {
  id: string;
  email: string;
  role: "user" | "admin";
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  slug: string;
  repo_url: string;
  branch: string;
  status: string;
  sleep_policy: string;
  isolation_level: string;
  created_at: string;
}

export interface Quota {
  used: number;
  max_projects: number;
}

export interface Deployment {
  id: string;
  project_id: string;
  status: string;
  framework: string | null;
  port: number;
  image_ref: string | null;
  secret_findings_count: number;
  container_id: string | null;
  live_url: string | null;
  build_logs: string;
  error_message: string | null;
  commit_sha: string | null;
  duration_seconds: number | null;
  restart_count: number;
  created_at: string;
  updated_at: string;
}

export interface EnvVarMasked {
  id: string;
  key: string;
  value: string;
  updated_at: string;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });
  if (!res.ok) {
    let message = "Something went wrong. Please try again.";
    try {
      const data = await res.json();
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg;
      }
    } catch {
      // Keep default friendly message
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}
