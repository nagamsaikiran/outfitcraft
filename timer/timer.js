// Always awake, unlike the API, which sleeps when nobody visits. It wakes the
// API when a morning message is due, and keeps the pictures that emails show.

const PICTURE_SECONDS = 7 * 24 * 60 * 60;

export default {
  async scheduled(event, env) {
    const next = await env.STORE.get("next");
    if (!next || Date.parse(next) > Date.now()) return;

    // The API answers by setting the next time. Until it does, this tries again.
    const response = await fetch(`${env.API_ADDRESS}/api/reminder/due`, {
      method: "POST",
      headers: { Authorization: `Bearer ${env.TIMER_SECRET}` },
    });
    if (!response.ok) throw new Error(`The API answered ${response.status}.`);
  },

  async fetch(request, env) {
    const path = new URL(request.url).pathname.slice(1);
    const isPicture = path.startsWith("pictures/");

    if (request.method === "PUT") {
      if (!(await isFromApi(request, env)))
        return new Response("Wrong key.", { status: 401 });
      if (path === "next") {
        await env.STORE.put(path, await request.text());
      } else if (isPicture) {
        await env.STORE.put(path, await request.arrayBuffer(), {
          expirationTtl: PICTURE_SECONDS,
        });
      }
      return new Response(null, { status: 204 });
    }

    const picture = isPicture && (await env.STORE.get(path, "stream"));
    if (!picture) return new Response("Not found.", { status: 404 });
    return new Response(picture, {
      headers: {
        "Content-Type": "image/jpeg",
        "Cache-Control": "private, max-age=86400",
      },
    });
  },
};

async function isFromApi(request, env) {
  if (!env.TIMER_SECRET) return false;
  const [given, expected] = await Promise.all(
    [
      request.headers.get("Authorization") ?? "",
      `Bearer ${env.TIMER_SECRET}`,
    ].map((text) =>
      crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)),
    ),
  );
  return crypto.subtle.timingSafeEqual(given, expected);
}
