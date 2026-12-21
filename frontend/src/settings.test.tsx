import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { Settings } from "./settings";

test("reset needs a second click to confirm", async () => {
  const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ enabled: true, project_id: "p1" }) });
  vi.stubGlobal("fetch", fetch);
  render(<QueryClientProvider client={new QueryClient()}><Settings /></QueryClientProvider>);
  await vi.waitFor(() => expect((screen.getByText("Reset demo data") as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByText("Reset demo data"));
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText("Confirm reset"));
  await screen.findByText("Demo data reset.");
});
