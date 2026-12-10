// Felixa Phantom: lets the browser offer to install the app from the sign-in and opening pages, before anyone is signed in.
// It is served at /pwa.js, outside the sign-in, like /sw.js. Inside the workspace app.js does the same and adds the Install button.
if ('serviceWorker' in navigator && (location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(location.hostname))) navigator.serviceWorker.register('/sw.js').catch(() => {});

// An Install bar on the pages people reach first (opening and sign-in pages), so a phone can add Phantom to the home screen right away.
// Chrome and Edge offer a one-tap install. iPhone and iPad (Safari) have no install prompt, so the bar shows the two taps that do it.
(() => {
  const standalone = () => { try { return !!(navigator.standalone || (window.matchMedia && matchMedia('(display-mode: standalone)').matches)); } catch (e) { return false; } };
  const KEY = 'felixa-install-bar-hidden';
  let hidden = false;
  try { hidden = localStorage.getItem(KEY) === '1'; } catch (e) { /* private mode */ }
  if (standalone() || hidden || !document.body) return;
  const ua = navigator.userAgent || '';
  const ios = /iPad|iPhone|iPod/.test(ua) || (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1);
  const android = /Android/.test(ua);
  if (!ios && !android && !('onbeforeinstallprompt' in window)) return;           // a desktop browser without install support
  let offer = null, bar = null;
  const make = (text, withButton) => {
    if (bar) bar.remove();
    bar = document.createElement('div');
    bar.setAttribute('role', 'region'); bar.setAttribute('aria-label', 'Install Felixa Phantom');
    bar.style.cssText = 'position:fixed;left:12px;right:12px;bottom:12px;z-index:99;display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:center;padding:12px 14px;border-radius:14px;background:#0f4a2e;color:#fff;font:600 15px/1.35 system-ui,sans-serif;box-shadow:0 10px 30px rgba(0,0,0,.5)';
    const span = document.createElement('span'); span.textContent = text; span.style.flex = '1 1 200px'; bar.appendChild(span);
    if (withButton) {
      const go = document.createElement('button'); go.type = 'button'; go.textContent = 'Install';
      go.style.cssText = 'min-height:44px;padding:0 22px;border:0;border-radius:999px;background:#fff;color:#0f4a2e;font:700 16px system-ui,sans-serif;cursor:pointer';
      go.addEventListener('click', async () => { if (!offer) return; const o = offer; offer = null; o.prompt(); await o.userChoice.catch(() => {}); bar && bar.remove(); });
      bar.appendChild(go);
    }
    const x = document.createElement('button'); x.type = 'button'; x.textContent = 'Not now'; x.setAttribute('aria-label', 'Hide this');
    x.style.cssText = 'min-height:44px;padding:0 14px;border:1px solid rgba(255,255,255,.5);border-radius:999px;background:transparent;color:#fff;font:600 14px system-ui,sans-serif;cursor:pointer';
    x.addEventListener('click', () => { try { localStorage.setItem(KEY, '1'); } catch (e) { /* private mode */ } bar.remove(); });
    bar.appendChild(x); document.body.appendChild(bar);
  };
  window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); offer = e; make('Install Felixa Phantom on this phone. It opens like any app.', true); });
  window.addEventListener('appinstalled', () => { offer = null; if (bar) bar.remove(); });
  if (ios) make('Install Phantom: tap the Share button in Safari, then Add to Home Screen, then Add.', false);
  else if (android) setTimeout(() => { if (!offer && !bar) make('Install Phantom: tap the ⋮ menu in Chrome, then Install app, then Install.', false); }, 2500);
})();
