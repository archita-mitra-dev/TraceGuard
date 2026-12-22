import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { State, Table } from "./ui";

test("shows loading, error and empty states", () => {
  const { rerender } = render(<State q={{ isPending: true, error: null }}>{() => null}</State>);
  expect(screen.getByText("Loading…")).toBeTruthy();
  rerender(<State q={{ isPending: false, error: new Error("Boom") }}>{() => null}</State>);
  expect(screen.getByRole("alert").textContent).toContain("Boom");
  rerender(<Table rows={[]} cols={[]} />);
  expect(screen.getByText(/Nothing here yet/)).toBeTruthy();
});
