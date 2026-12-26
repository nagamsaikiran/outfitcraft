import { describe, expect, it } from "vitest";
import { findProblem, newStop } from "./trips";

const moab = { name: "Moab, Utah", latitude: 38.57, longitude: -109.55 };

describe("findProblem", () => {
  it.each([
    ["accepts stops in order", ["2027-01-10", "2027-01-13"], "2027-01-17"],
    ["accepts a day trip", ["2027-01-10"], "2027-01-10"],
  ])("%s", (_, days, lastDay) => {
    const stops = days.map((day) => newStop(moab, day));
    expect(findProblem(stops, lastDay)).toBeUndefined();
  });

  it.each([
    ["a stop before the last one", ["2027-01-10", "2027-01-10"], "2027-01-17"],
    ["coming home too early", ["2027-01-10"], "2027-01-09"],
    ["a missing day", ["2027-01-10", ""], "2027-01-17"],
    ["a very long trip", ["2027-01-10"], "2027-02-09"],
  ])("refuses %s", (_, days, lastDay) => {
    const stops = days.map((day) => newStop(moab, day));
    expect(findProblem(stops, lastDay)).toBeDefined();
  });

  it("refuses a stop without a place", () => {
    const stops = [newStop(undefined, "2027-01-10")];
    expect(findProblem(stops, "2027-01-12")).toBeDefined();
  });
});
