import { afterEach, expect, test, vi } from "vitest";
import { readyTime, sendPhotos } from "./uploads";

vi.mock("./shrink-photo", () => ({ shrinkPhoto: async (file: File) => file }));

afterEach(() => vi.unstubAllGlobals());

test("one photo that fails does not stop the others", async () => {
  const urls: string[] = [];
  let photos = 0;
  vi.stubGlobal("fetch", async (url: string) => {
    urls.push(url);
    if (url === "/api/uploads") return Response.json({ id: "7" });
    if (url.endsWith("/complete")) return new Response(null, { status: 204 });
    return ++photos === 2
      ? Response.json({ detail: "Not a photo." }, { status: 422 })
      : Response.json(null, { status: 202 });
  });
  const files = ["a", "b", "c", "d", "e"].map((name) => new File([], name));
  const onSent = vi.fn();

  const wishes = {
    parts: ["top" as const],
    tell_by_email: false,
    tell_by_phone: false,
  };
  const notSent = await sendPhotos(files, wishes, onSent);

  expect(notSent).toEqual([{ name: "b", reason: "Not a photo." }]);
  expect(onSent).toHaveBeenCalledTimes(5);
  expect(urls.at(-1)).toBe("/api/uploads/7/complete");
});

test("the day is only named when it is another day", () => {
  const now = new Date(2026, 11, 25, 9, 0);

  expect(readyTime(new Date(2026, 11, 25, 21, 40), now)).toMatch(/^9:40/);
  expect(readyTime(new Date(2026, 11, 26, 9, 5), now)).toMatch(/^Saturday/);
});
