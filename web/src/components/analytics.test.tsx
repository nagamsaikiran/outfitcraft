import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

vi.mock("next/script", () => ({
  default: ({ src, id }: { src?: string; id?: string }) => (
    <i data-testid="script">{src ?? id}</i>
  ),
}));

async function show(googleId: string) {
  vi.resetModules();
  vi.stubEnv("NEXT_PUBLIC_GOOGLE_ANALYTICS_ID", googleId);
  const { Analytics } = await import("./analytics");
  render(<Analytics />);
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

test("asks nothing and loads nothing without an ID", async () => {
  await show("");

  expect(document.body.textContent).toBe("");
});

test("loads analytics only after a visitor agrees", async () => {
  await show("G-TEST");
  expect(screen.queryAllByTestId("script")).toHaveLength(0);

  fireEvent.click(screen.getByRole("button", { name: "Allow" }));

  expect(screen.getAllByTestId("script")).toHaveLength(2);
  expect(screen.queryByRole("button")).toBeNull();
});

test("remembers a refusal", async () => {
  localStorage.setItem("analytics", "refused");
  await show("G-TEST");

  expect(document.body.textContent).toBe("");
});
