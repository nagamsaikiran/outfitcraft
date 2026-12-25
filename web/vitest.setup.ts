import { vi } from "vitest";

// jsdom has no layout, so tests see the wide version of every page.
vi.stubGlobal("matchMedia", () => ({
  matches: false,
  addEventListener: () => {},
  removeEventListener: () => {},
}));
