/* The service worker of PTB. It makes the page installable and says so plainly when PTB is not running.
   It keeps ONE thing: the "PTB is not running" page with its style and mark. It never keeps a page of the app, a script, an answer of the server, an upload, a result or a chat, and it never asks any other website for anything.
   Every request goes straight to PTB, so a new version of the page is always the one that opens. */
const CACHE = 'ptb-offline-v1';
const KEEP = ['offline.html', 'css/base.css', 'assets/felixa-mark.png'];

self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(KEEP)).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const r = e.request;
  if (r.method !== 'GET' || r.mode !== 'navigate') return;                       // only the opening of a page: the browser handles every other request itself
  e.respondWith(fetch(r).catch(() => caches.match('offline.html')));             // PTB answers: show it. PTB does not answer: say so
});
