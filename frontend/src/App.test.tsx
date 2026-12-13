import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("App auth gate", () => {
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

  it("shows protected dashboard when session refresh succeeds", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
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
    } as Response);

    render(<App />);

    expect(await screen.findByText("Hello from DeployEase")).toBeInTheDocument();
    expect(screen.getByText("alice@example.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log out" })).toBeInTheDocument();
  });
});
