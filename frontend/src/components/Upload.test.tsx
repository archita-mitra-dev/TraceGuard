import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";
import { Logs } from "../pages/Logs";
import { Upload } from "./Upload";

afterEach(cleanup);
const show = (ui: ReactElement) =>
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
const respond = (body: object) => vi.fn().mockResolvedValue({ ok: true, json: async () => body });

test("upload reports parsing results", async () => {
  vi.stubGlobal("fetch", respond({ parsed: 3, skipped: 1, detected_format: "plain" }));
  show(<Upload path="/logs/upload" accept=".log" />);
  fireEvent.submit(screen.getByLabelText("File").closest("form")!);
  await screen.findByText("Parsed 3, skipped 1, format plain");
});

test("severity filter is sent to the backend", async () => {
  const fetch = respond({ items: [], total: 0, page: 1, page_size: 50 });
  vi.stubGlobal("fetch", fetch);
  show(<Logs />);
  fireEvent.change(screen.getByLabelText("Severity"), { target: { value: "error" } });
  await vi.waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes("severity=error"))).toBe(true));
});
