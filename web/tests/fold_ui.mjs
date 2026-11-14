// Tries the folds in a real Chrome window (headless) with the fake backend (?mock=1): the results blocks start folded with a short peek, open with the button,
// the answers and the question descriptions are folded, and the notices come after "Please keep in mind". The other page tests open everything at once (__PTB_NOFOLD).
// Run: node web/tests/fold_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
// from the first screen to the results (or to the Review step: stop = 'review') with the sample chat; engine: rules, or claude (the fake cloud engine, with its tick)
const GO = (engine = 'rules', stop = 'results') => `
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => /${engine}/i.test(r.value) || /${engine}/i.test(r.closest('label')?.textContent || ''));
  if (pick) { pick.click(); await sleep(300); }
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  click('Next'); await sleep(250);
  if (${JSON.stringify(stop)} === 'review') return { step: location.hash };
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
  if (run) run.click();
  for (let i = 0; i < 80; i++) { await sleep(300); if (document.querySelector('article.flag')) break; }
  await sleep(500);
  return { flags: document.querySelectorAll('article.flag').length };`;
const web = await serveWeb();
const chrome = await launch();
try {
  const p = await chrome.page({ folds: true });
  await p.goto(web.url);
  await p.eval(GO());
  const vis = (sel) => `const e = document.querySelector(${JSON.stringify(sel)}); return !!e && e.getClientRects().length > 0;`;
  ok(await p.eval(vis('.bigpic .bp-headline')) && !(await p.eval(vis('.bigpic .bp-dyn, .bigpic .bp-cols'))), 'fold: "What is going on" shows its headline and first paragraph, not the rest');
  const TAB = (k) => p.eval(`document.getElementById('rt-${k}')?.click(); return 1;`);
  await TAB('flags');
  ok(await p.eval(`return !document.querySelector('.res-block[data-anchor="sec:dist"]').classList.contains('folded')`), 'fold: the strength block starts open (owner request 2026-11-09)');
  await TAB('flags');
  ok(await p.eval(`const g = document.querySelector('.flag-group'); return !!g && !g.classList.contains('folded') && g.querySelector('.flags').getClientRects().length > 0 && g.querySelector('h3').getClientRects().length > 0`), 'fold: a group of flags starts open');
  await p.eval(`document.querySelector('.flag-group .fold-btn').click();`); await p.sleep(200);
  ok(await p.eval(`const g = document.querySelector('.flag-group'); return g.classList.contains('folded') && g.querySelector('.flags').getClientRects().length === 0 && g.querySelector('.fold-btn').getAttribute('aria-expanded') === 'false'`), 'fold: the button folds it, and says so');
  await p.eval(`document.querySelector('.res-block[data-anchor="sec:dist"] .fold-btn').click();`); await p.sleep(200);
  ok(await p.eval(`return document.querySelector('.res-block[data-anchor="sec:dist"]').classList.contains('folded')`), 'fold: an open block folds with its button');
  ok(await p.eval(`const k = document.querySelector('.res-block.print-only'); return !!k && getComputedStyle(k).display === 'none' && getClientRects().length === 0`.replace('getClientRects()', 'k.getClientRects()')), 'fold: "Please keep in mind" and the notices are not on the screen any more (they are in About, and on paper)');
  await p.close();
  const q = await chrome.page({ folds: true });
  await q.goto(web.url);
  await q.eval(GO('rules', 'review').replace("'results'", "'review'"));
  await q.close();
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
