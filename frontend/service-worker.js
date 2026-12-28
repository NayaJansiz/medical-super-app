// Lets the app open without internet. It keeps the app's own files and nothing
// else: answers from the API are never stored here (see src/offlineCopy.ts for
// the one copy of personal data). The build fills in the two values below.
const FILES = __FILES__;
const CACHE = "app-__VERSION__";

// On a slow line, or while the server wakes up, open the saved app instead.
const PAGE_WAIT_MS = 4000;

async function saveFiles() {
  const cache = await caches.open(CACHE);
  await Promise.all(
    FILES.map(async (path) => {
      const response = await fetch(path);
      const isPage = response.headers.get("content-type")?.includes("html");
      // The server answers unknown paths with the page itself. Never keep that
      // in the place of a script from an older version.
      if (!response.ok || isPage !== (path === "/")) {
        throw new Error(`Cannot save ${path}`);
      }
      await cache.put(path, response);
    }),
  );
}

async function removeOldFiles() {
  const names = await caches.keys();
  await Promise.all(
    names.filter((name) => name !== CACHE).map((name) => caches.delete(name)),
  );
  await self.clients.claim();
}

/** The newest page when the server answers in time, else the saved one. */
async function openPage(request) {
  const online = fetch(request).then((response) => {
    if (response.status >= 500) throw new Error("The server is not ready");
    return response;
  });
  const tooSlow = new Promise((_, reject) => {
    setTimeout(() => reject(new Error("Too slow")), PAGE_WAIT_MS);
  });
  try {
    return await Promise.race([online, tooSlow]);
  } catch {
    return (await caches.match("/")) ?? fetch(request);
  }
}

self.addEventListener("install", (event) => {
  self.skipWaiting();
  event.waitUntil(saveFiles());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(removeOldFiles());
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (request.mode === "navigate") {
    event.respondWith(openPage(request));
  } else if (url.pathname !== "/" && FILES.includes(url.pathname)) {
    event.respondWith(
      caches.match(url.pathname).then((saved) => saved ?? fetch(request)),
    );
  }
});
