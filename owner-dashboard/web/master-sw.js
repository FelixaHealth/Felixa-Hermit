/* Felixa Master: a service worker that lets the browser offer Install. It keeps nothing: every page and number comes from the server, so a signed-out or paused account is never shown from a copy. */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});
