/* Felixa Hermit: service worker.
   Keeps a copy of the app on the device so it opens without a network, and lets the browser offer Install.
   Change VERSION when the file list changes; old copies are removed when the new worker takes over. */
const VERSION = 'hermit-v77';
const CORE = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-512-maskable.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION)
      .then((cache) => Promise.all(CORE.map((url) => cache.add(url).catch(() => {}))))   // one missing file does not stop the install
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('hermit-') && k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

const keep = (request, response) => {
  if (response && response.ok && response.type === 'basic') {
    const copy = response.clone();
    caches.open(VERSION).then((cache) => cache.put(request, copy)).catch(() => {});
  }
  return response;
};

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;                                  // only reads are kept
  if (request.headers.has('range')) return;                              // a video asks for a file in parts: the browser asks the server itself
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;                       // other sites: the browser handles them
  if (url.pathname.indexOf('/api/') !== -1) return;                      // live calls to a server are never kept
  if (url.pathname.indexOf('/voice/') !== -1) return;                    // the speech program and models are large: the browser keeps them itself

  if (request.mode === 'navigate') {                                     // the page: newest copy when online, kept copy when not
    event.respondWith(
      fetch(request, { cache: 'no-cache' }).then((response) => keep(request, response))      // always ask the server, never the browser's own older copy
        .catch(() => caches.match(request).then((hit) => hit || caches.match('index.html')).then((hit) => hit || caches.match('./')))
    );
    return;
  }
  event.respondWith(                                                      // everything else: kept copy at once, refreshed in the background
    caches.match(request).then((hit) => {
      const fresh = fetch(request).then((response) => keep(request, response)).catch(() => hit);
      return hit || fresh;
    })
  );
});
