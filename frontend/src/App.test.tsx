import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("App", () => {
  it("renders the greeting and API docs link", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok" }),
    } as Response);

    render(<App />);

    expect(screen.getByText("Hello from DeployEase")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open API Docs" })).toBeInTheDocument();
    expect(await screen.findByText("API is running")).toBeInTheDocument();
  });
});
