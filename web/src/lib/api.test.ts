import { afterEach, expect, test, vi } from "vitest";
import { fetchJson, sendJson, SIGN_IN_URL } from "./api";

const replace = vi.fn();

function answerWith(status: number, detail: string) {
  vi.stubGlobal("location", { replace });
  vi.stubGlobal("fetch", async () => Response.json({ detail }, { status }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  replace.mockClear();
});

test("asks to sign in when the session is over", async () => {
  answerWith(401, "Sign in to continue.");
  await expect(fetchJson("/api/items")).rejects.toThrow("Sign in to continue.");
  expect(replace).toHaveBeenCalledWith("/sign-in");
});

test("shows a wrong password on the sign-in page itself", async () => {
  answerWith(401, "The email or password is not right.");
  await expect(sendJson("POST", SIGN_IN_URL)).rejects.toThrow("not right");
  expect(replace).not.toHaveBeenCalled();
});
