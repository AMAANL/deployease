import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("App workspace", () => {
  it("shows login form when no active session exists", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: "No active session found." }),
    } as Response);

    render(<App />);

    expect(await screen.findByText("Welcome back")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log in" })).toBeInTheDocument();
  });

  it("shows projects list and quota when signed in", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/refresh")) {
        return {
          ok: true,
          json: async () => ({
            access_token: "test-token",
            token_type: "bearer",
            user: {
              id: "u-1",
              email: "alice@example.com",
              role: "user",
              created_at: "2026-12-13T00:00:00Z",
            },
          }),
        } as Response;
      }
      if (url.endsWith("/api/projects/quota")) {
        return { ok: true, json: async () => ({ used: 1, max_projects: 3 }) } as Response;
      }
      return {
        ok: true,
        json: async () => [
          {
            id: "p-1",
            owner_id: "u-1",
            name: "Portfolio Site",
            slug: "portfolio-site",
            repo_url: "https://github.com/AMAANL/deployease",
            branch: "main",
            status: "not_deployed",
            sleep_policy: "smart",
            isolation_level: "strongest-available",
            created_at: "2026-12-13T00:00:00Z",
          },
        ],
      } as Response;
    });

    render(<App />);

    expect(await screen.findByText("Your Projects")).toBeInTheDocument();
    expect(await screen.findByText("Portfolio Site")).toBeInTheDocument();
    expect(screen.getByText("Free quota: 1 of 3 projects used")).toBeInTheDocument();
  });
});
