import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Slides } from "./slides";

afterEach(cleanup);

test("the dots move the slides, and follow them", () => {
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(300);
  const onShow = vi.fn();
  render(
    <Slides names={["One", "Two"]} start={0} onShow={onShow} canSwipe>
      {[<p key="1">first</p>, <p key="2">second</p>]}
    </Slides>,
  );
  const row = screen.getByText("first").parentElement!.parentElement!;
  row.scrollTo = vi.fn();

  fireEvent.click(screen.getByRole("button", { name: "Two" }));
  expect(row.scrollTo).toHaveBeenCalledWith({ left: 300, behavior: "smooth" });

  row.scrollLeft = 290;
  fireEvent.scroll(row);
  expect(onShow).toHaveBeenCalledWith(1);
  const dot = screen.getByRole("button", { name: "Two" });
  expect(dot.getAttribute("aria-current")).toBe("true");
});
