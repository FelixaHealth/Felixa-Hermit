// Tries PTB as an app in a real Chrome (headless):
//   - the page can be installed: a manifest with a name, a start address, a window of its own and icons, and a service worker that only says "PTB is not running" (it keeps no page, no script and no answer of the server)
//   - on a desktop window (from 1180 px) the app is a frame: the window never scrolls, the header and the menu stay where they are, the page and "Your setup" scroll inside it
//   - Home and Workplace fill the width: no empty strip beside the content
//   - below 1180 px the page scrolls as before (a phone, a narrow window)
// Run: node web/tests/pwa_ui.mjs      (PTB_CHROME sets Chrome)
import { readFileSync, existsSync } from 'node:fs';
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const root = new URL('..', import.meta.url).pathname;

/* ======== the files ======== */
const man = JSON.parse(readFileSync(`${root}manifest.webmanifest`, 'utf8'));
ok(man.name === 'Felixa PTB' && man.short_name === 'PTB' && man.display === 'standalone' && man.start_url && man.scope === '/' && man.background_color && man.theme_color, 'the manifest names the app and asks for a window of its own', man);
ok(man.icons.some((i) => i.sizes === '192x192' && i.purpose === 'any') && man.icons.some((i) => i.sizes === '512x512' && i.purpose === 'any') && man.icons.some((i) => i.purpose === 'maskable') && man.icons.every((i) => existsSync(`${root}${i.src}`)), 'the manifest has the icons (192, 512 and a maskable one) and every file is there');
const sw = readFileSync(`${root}sw.js`, 'utf8');
ok(!/\/api/.test(sw.replace(/\/\*[\s\S]*?\*\//g, '')) && !/cache\.put|\.put\(/.test(sw) && !/https?:\/\//.test(sw.replace(/\/\*[\s\S]*?\*\//g, '')), 'the service worker never touches /api, never stores an answer and asks no other website');
ok(/KEEP = \['offline\.html'/.test(sw) && existsSync(`${root}offline.html`), 'the one thing it keeps is the "PTB is not running" page');
const html = readFileSync(`${root}index.html`, 'utf8');
ok(/rel="manifest" href="manifest\.webmanifest"/.test(html) && /rel="apple-touch-icon"/.test(html) && /name="theme-color"/.test(html) && !/<script(?![^>]*src=)/.test(html) && !/ style="/.test(html), 'the page links the manifest, the touch icon and the theme colour, with no inline script and no inline style (the CSP stays strict)');

const web = await serveWeb();
const chrome = await launch();
const open = async (w, h, hash = '#home', seed) => {
  const p = await chrome.page({ width: w, height: h, folds: true });
  await p.goto(`${web.url}&dur=2&home=1`);
  await p.eval(`localStorage.clear(); ${seed || ''} return 1;`);
  await p.goto(`${web.url}&dur=2&home=1${hash}`); await p.sleep(500);
  return p;
};
const ORGS = `localStorage.setItem('ptb.workspaces', JSON.stringify({ active: 'a', items: [{ id: 'a', name: 'Northside Health', kind: 'Healthcare', size: '51 to 200 people', groups: [{ name: 'Managers', type: 'team' }, { name: 'Sales', type: 'team' }, { name: 'Staff chat', type: 'community' }] }, { id: 'b', name: 'Harbor Logistics', kind: 'Company' }, { id: 'c', name: 'Evening Run Club', kind: 'Other', purpose: 'community' }] }));`;
const RESULT = `${SLEEP} location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250); await sleep(600); return 1;`;
const FRAME = `const m = document.getElementById('main'), t = document.querySelector('.topbar').getBoundingClientRect(), n = document.getElementById('side-menu').getBoundingClientRect();
  return { wScroll: document.scrollingElement.scrollHeight - innerHeight, y: scrollY, mScroll: m.scrollHeight - m.clientHeight, mTop: m.scrollTop, oy: getComputedStyle(m).overflowY, topbar: Math.round(t.top), menuTop: Math.round(n.top), menuBottom: Math.round(n.bottom), ih: innerHeight };`;
try {
  /* ======== installable ======== */
  {
    const p = await open(1280, 800);
    const r = await p.eval(`const res = await fetch('manifest.webmanifest'); const j = await res.json(); const imgs = await Promise.all(j.icons.map((i) => new Promise((ok) => { const im = new Image(); im.onload = () => ok(im.naturalWidth + 'x' + im.naturalHeight); im.onerror = () => ok('x'); im.src = i.src; })));
      const reg = await Promise.race([navigator.serviceWorker.ready.then((g) => !!g.active), new Promise((rs) => setTimeout(() => rs(false), 5000))]);
      const off = await fetch('offline.html'); return { type: res.headers.get('content-type'), imgs, sizes: j.icons.map((i) => i.sizes), reg, off: off.status, secure: isSecureContext };`);
    ok(r.secure && r.reg, 'the service worker is registered and active (127.0.0.1 counts as a secure place)', r);
    ok(r.imgs.every((s, i) => s === r.sizes[i]), 'every icon is the size the manifest says', r);
    ok(r.off === 200, 'the "PTB is not running" page is served');
    const errs = await p.cdp('Page.getInstallabilityErrors');
    ok(Array.isArray(errs.installabilityErrors) && errs.installabilityErrors.length === 0, 'Chrome finds nothing in the way of installing the page', errs.installabilityErrors);
    const kept = await p.eval(`const names = await caches.keys(); const out = []; for (const n of names) { const c = await caches.open(n); out.push(...(await c.keys()).map((k) => new URL(k.url).pathname)); } return out.sort();`);
    ok(kept.join() === '/assets/felixa-mark.png,/css/base.css,/offline.html', 'nothing but the offline page, its style and the mark is kept', kept);
    ok(p.logs.length === 0, 'no error in the console (service worker)', p.logs);
    await p.close();
  }
  /* ======== the frame ======== */
  for (const [name, hash, seed, after] of [['Home with no analysis', '#home', ORGS], ['Workplace', '#workplace', ORGS], ['Upload', '#upload', ORGS], ['Results', '#home', ORGS, RESULT]]) {
    const p = await open(1280, 800, hash, seed);
    if (after) { await p.eval(after); }
    let r = await p.eval(FRAME);
    ok(r.wScroll <= 0 && r.y === 0, `${name}: the window does not scroll (1280 x 800)`, r);
    ok(r.oy === 'auto' && r.topbar === 0, `${name}: the page scrolls in its own pane, under a header that stays`, r);
    if (r.mScroll > 40 || after) {
      await p.eval(`document.getElementById('main').scrollTop = 400; return 1;`); await p.sleep(200);
      const s = await p.eval(FRAME);
      ok(s.y === 0 && s.topbar === 0 && s.menuTop === r.menuTop && s.menuBottom === r.menuBottom && s.mTop > 0, `${name}: scrolling the page moves neither the header nor the menu`, { before: r, after: s });
    }
    await p.close();
  }
  /* ======== no empty space ======== */
  {
    const p = await open(1440, 900, '#workplace', ORGS);
    const r = await p.eval(`const m = document.getElementById('main').getBoundingClientRect(); const cards = [...document.querySelectorAll('.wp-card')].map((c) => c.getBoundingClientRect()); const add = document.querySelector('.wp-add').getBoundingClientRect();
      return { mL: Math.round(m.left), mR: Math.round(m.right), active: cards.filter((c, i) => document.querySelectorAll('.wp-card')[i].dataset.active === 'true').map((c) => [Math.round(c.left), Math.round(c.right)]), others: cards.length, right: Math.round(Math.max(...cards.map((c) => c.right), add.right)) };`);
    ok(r.active.length === 1 && r.active[0][1] >= r.mR - 40 && r.right >= r.mR - 40, 'Workplace uses the whole width: the active organization runs to the right edge', r);
    await p.eval(`${SLEEP} location.hash = '#workplace'; return 1;`);
    await p.close();
    const q = await open(1440, 900, '#home', ORGS); await q.eval(RESULT); await q.eval(`${SLEEP} location.hash = '#home'; await sleep(700); return 1;`);
    const h = await q.eval(`const m = document.getElementById('main').getBoundingClientRect(); const t = [...document.querySelectorAll('.hm-tile')].map((e) => e.getBoundingClientRect()); const foot = document.querySelector('.hm-foot').getBoundingClientRect(); const f = document.getElementById('main').getBoundingClientRect();
      return { mR: Math.round(m.right), maxR: Math.round(Math.max(...t.map((e) => e.right))), tiles: t.length, footBottom: Math.round(foot.bottom), footerTop: Math.round(f.bottom), ih: innerHeight, scroll: document.getElementById('main').scrollHeight - document.getElementById('main').clientHeight };`);
    ok(h.tiles === 7 && h.maxR >= h.mR - 60, 'Home: the tiles run to the right edge', h);
    ok(h.footBottom <= h.footerTop + 2 || h.scroll > 0, 'Home: the last row ends above the line at the bottom, or the page scrolls inside its pane', h);
    await q.close();
  }
  /* ======== narrower than 1180 px: the page scrolls as before ======== */
  {
    const p = await open(1100, 800, '#home', ORGS); await p.eval(RESULT); await p.eval(`${SLEEP} location.hash = '#results'; await sleep(600); return 1;`);
    const r = await p.eval(`return { oy: getComputedStyle(document.getElementById('main')).overflowY, bodyOy: getComputedStyle(document.body).overflowY, topbarPos: getComputedStyle(document.querySelector('.topbar')).position };`);
    ok(r.oy !== 'auto' && r.bodyOy !== 'hidden' && r.topbarPos === 'sticky', 'under 1180 px the window scrolls as before (header sticky, no inner pane)', r);
    await p.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} app checks, ${bad} failed` : `ok: ${count} app checks passed`);
process.exit(bad ? 1 : 0);
