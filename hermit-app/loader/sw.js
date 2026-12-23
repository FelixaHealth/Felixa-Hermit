/* Felixa Hermit loader: service worker (docs/LICENSE_API.md, "Strict install").
   It keeps the small loader (this page, the manifest, the icons) so the installed app starts without a network, and it answers app.html ONLY from the copy the loader stored
   after the master approved this person. It never asks the network or the host for app.html: with no stored copy the answer is 404, so the public server cannot give the app out.
   Change VERSION when the loader file list changes; old copies of the loader are removed when the new worker takes over. The stored app (cache hermit-app-v1) is never removed here. */
const VERSION = 'hermit-loader-v52';
const APP_CACHE = 'hermit-app-v1';
const CORE = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-512-maskable.png', 'icons/felixa-logo.webp', 'icons/felixa-infinity.js', 'icons/felixa-form.js', 'icons/felixa-form-logo.webp', 'icons/hermit-form-logo.png', 'icons/welcome-logo-poster.webp', 'icons/welcome-full-poster.webp', 'icons/felixa-infinity-poster.webp', 'icons/phantom-form-logo.png', 'icons/felixa-signin-logo.webp'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION)
      .then((cache) => Promise.all(CORE.map((url) => cache.add(url).catch(() => {}))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('hermit-loader-') && k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

const isApp = (url) => url.origin === self.location.origin && url.pathname.endsWith('/app.html');

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (isApp(url)) {
    event.respondWith(
      caches.open(APP_CACHE)
        .then((cache) => cache.match(new Request(new URL('app.html', self.registration.scope).href)))
        .then((hit) => (hit && request.mode === 'navigate' && !url.searchParams.has('go')) ? null : hit)      // opened from a link, not by the loader: start at the Welcome screen, then Set up
        .then((hit) => hit || (request.mode === 'navigate' ? Response.redirect(new URL('?welcome=1', self.registration.scope).href, 302) : null) || new Response('Hermit is not on this device yet. Open the start page and ask for access.', { status: 404, headers: { 'Content-Type': 'text/plain; charset=utf-8' } }))
    );
    return;
  }
  if (url.origin !== self.location.origin) return;       // the master and everything else go straight to the network
  event.respondWith(
    fetch(request).then((response) => {
      if (response && response.ok && response.type === 'basic') { const copy = response.clone(); caches.open(VERSION).then((cache) => cache.put(request, copy)).catch(() => {}); }
      return response;
    }).catch(() => caches.open(VERSION).then((cache) => cache.match(request, { ignoreSearch: true })).then((hit) => hit || (request.mode === 'navigate' ? caches.open(VERSION).then((c) => c.match('index.html')) : undefined)).then((hit) => hit || Response.error()))
  );
});
