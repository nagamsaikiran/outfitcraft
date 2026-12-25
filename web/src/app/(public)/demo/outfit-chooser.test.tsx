import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { OutfitChooser } from "./outfit-chooser";

const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

test("changes the outfit with the weather and on request", () => {
  render(<OutfitChooser />);
  expect(screen.queryByText("Green sweater")).toBeNull();

  press("cold");
  expect(screen.getByText("Green sweater")).toBeTruthy();
  expect(screen.getByText("Blue shirt")).toBeTruthy();

  press("Suggest another");
  expect(screen.getByText("White shirt")).toBeTruthy();
});
