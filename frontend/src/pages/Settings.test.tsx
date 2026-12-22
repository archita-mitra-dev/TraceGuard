import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Settings } from "./Settings";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("reset needs a second click to confirm", async () => {
  const fetch = vi.fn().mockImplementation(async (url: string) => {
    if (url.includes("/system/config")) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          environment: "development",
          demo_mode: true,
          max_upload_mb: 10,
          max_log_lines: 100000,
          log_retention_days: 0,
          rate_limit_per_minute: 120,
          database_dialect: "sqlite",
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({ enabled: true, project_id: "p1" }) };
  });
  vi.stubGlobal("fetch", fetch);

  await act(async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <Settings />
      </QueryClientProvider>,
    );
  });

  const btn = await screen.findByText("Reset demo data");
  expect((btn as HTMLButtonElement).disabled).toBe(false);
  const callsBeforeClick = fetch.mock.calls.length;

  await act(async () => {
    fireEvent.click(btn);
  });
  expect(fetch).toHaveBeenCalledTimes(callsBeforeClick);

  await act(async () => {
    fireEvent.click(screen.getByText("Confirm reset"));
  });
  expect(await screen.findByText("Demo data reset.")).toBeTruthy();
  expect(screen.getByText("Disabled (keep forever)")).toBeTruthy();
});
