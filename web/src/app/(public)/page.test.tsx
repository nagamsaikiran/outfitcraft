import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import WelcomePage from "./page";

test("offers visitors the demo", () => {
  render(<WelcomePage />);

  expect(screen.getByText("Accounts are by invitation.")).toBeTruthy();
  const demo = screen.getByRole("link", { name: "Try the demo" });
  expect(demo.getAttribute("href")).toBe("/demo");
});
