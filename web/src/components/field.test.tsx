import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { Field } from "./field";

const field = (
  <Field label="Warmth" value="light">
    <button type="button">warm</button>
  </Field>
);

test("shows what is chosen on one line on a phone", () => {
  const { unmount } = render(field);
  expect(screen.getByRole("group", { name: "Warmth" })).toBeTruthy();
  expect(screen.queryByText("light")).toBeNull();
  unmount();

  vi.stubGlobal("matchMedia", () => ({
    matches: true,
    addEventListener: () => {},
    removeEventListener: () => {},
  }));
  const { container } = render(field);
  expect(screen.getByText("light")).toBeTruthy();
  expect(container.querySelector("details")?.open).toBe(false);
});
