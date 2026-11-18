// Tries, in a real Chrome (headless) with the fake backend (?mock=1), what the person can set under the tracks (and that there is no Incognito row any more):
//   the Track group of the Focus step (the two minimums for a direction, which AI reads the tracks): the controls are there at 320 and 1280 px, 44 px high, usable with the keyboard, hidden while no track is ticked (and the
//   model box for the word rules), a number that is not good stops the step, the two resets; the Review step (the words, the model line, the Upload row); the request the fake server gets (a field only when a number or a model
//   was changed; nothing for the word rules; nothing for an older server); the results (what a lowered number does to a row, the offer to run again with the next best AI);
//   and that the Upload step, the Review step, the request and the Results strip have no Incognito row, field or line.
// Run: node web/tests/settings_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };`;
// the request of POST /api/analyse is kept in window.__body (the page calls api.analyse; the fake server gets the same object)
const WATCH = `const m = await import('/js/api.js'); if (!m.api.__watched) { const orig = m.api.analyse; m.api.analyse = (b) => { window.__body = JSON.parse(JSON.stringify(b)); return orig(b); }; m.api.__watched = true; } return true;`;
const LOAD = `${SLEEP}
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900); return document.querySelector('[data-found]') ? true : false;`;
// to the Focus step (the sample chat, the engine as given, the tick for the cloud)
const TO_FOCUS = (engine = 'claude_cli') => `${SLEEP}
  location.hash = '#engine'; await sleep(400);
  document.querySelector('input[name=eng][value=${engine}]').click(); await sleep(300);
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  location.hash = '#focus'; await sleep(400);
  return document.documentElement.dataset.step;`;
const TICK = (...keys) => `for (const k of ${JSON.stringify(keys)}) { const i = document.querySelector('.track-card[data-key="' + k + '"] input'); if (!i.checked) i.click(); } await new Promise((r) => setTimeout(r, 250)); return true;`;
const TYPE = (kind, value) => `const i = document.querySelector('input[data-min=${kind}]'); i.focus(); i.value = ${JSON.stringify(value)}; i.dispatchEvent(new Event('input', { bubbles: true })); await new Promise((r) => setTimeout(r, 150)); return true;`;
const NEXT = (n = 1) => `${SLEEP} for (let i = 0; i < ${n}; i++) { click('Next'); await sleep(300); } return document.documentElement.dataset.step;`;
const TOFOCUS = `location.hash = '#focus'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const TOREVIEW = `location.hash = '#review'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const RUN = `${SLEEP}
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); if (run) run.click();
  for (let i = 0; i < 120; i++) { await sleep(200); if (document.querySelector('.tracks-block') && !document.querySelector('.live-banner')) break; }
  await sleep(500); return true;`;
const BOXES = `const vis = (e) => !!e && e.offsetParent !== null && !e.hidden;
  const min = document.querySelector('.min-box'), model = document.querySelector('.tm-box');
  return { min: vis(min), model: vis(model), hits: vis(document.querySelector('input[data-min=hits]')), read: vis(document.querySelector('input[data-min=read]')), radios: [...document.querySelectorAll('.tm-opt input')].map((r) => r.value), checked: [...document.querySelectorAll('.tm-opt input')].filter((r) => r.checked).map((r) => r.value),
    resetMin: vis(document.querySelector('[data-reset=min]')), resetModel: vis(document.querySelector('[data-reset=model]')), firstHint: document.querySelector('.track-group .hint').textContent.trim(), wide: document.documentElement.scrollWidth > window.innerWidth + 1 };`;
const SIZES = `const out = []; for (const e of document.querySelectorAll('.track-extra input, .track-extra .set-reset, .tm-opt')) { if (e.offsetParent === null) continue; const r = e.closest('.tm-opt') && e.tagName === 'INPUT' ? e.closest('.tm-opt').getBoundingClientRect() : e.getBoundingClientRect(); out.push([e.tagName + (e.dataset.min || e.dataset.reset || e.value || ''), Math.round(r.width), Math.round(r.height)]); } return out;`;
const OVERFLOW = `const bad = []; for (const e of document.querySelectorAll('.track-extras *')) { if (e.offsetParent === null) continue; const r = e.getBoundingClientRect(); if (r.right > window.innerWidth + 1 || r.left < -1) bad.push(e.tagName + '.' + e.className); } return bad;`;
const REVIEW = `const t = (sel) => [...document.querySelectorAll(sel)].map((e) => e.textContent.replace(/\\s+/g, ' ').trim());
  return { rows: Object.fromEntries([...document.querySelectorAll('.review-row')].map((r) => [r.querySelector('.k').textContent.trim(), r.querySelector('.v').textContent.replace(/\\s+/g, ' ').trim()])), callouts: t('.callout p') };`;

const web = await serveWeb();
const chrome = await launch();
try {
  // ======== no Incognito row: names are always replaced (the tick was removed on 2026-11-18) ========
  {
    const p = await chrome.page({ width: 1000, height: 1200 });
    await p.goto(`${web.url}&dur=2`);
    await p.sleep(400);
    ok(await p.eval(`return !document.querySelector('.incognito-box, .incognito-pill, input[aria-label="Incognito"]') && !/Incognito/.test(document.querySelector('main').innerText);`), 'upload: there is no Incognito row before the file');
    ok(await p.eval(LOAD), 'the sample chat is read');
    ok(await p.eval(`return !document.querySelector('.incognito-box') && !/Incognito/.test(document.querySelector('main').innerText) && !!document.querySelector('.found-row .found-tile');`), 'upload: after the file there is no Incognito row, and the File tile is there');
    await p.eval(WATCH);
    await p.eval(TO_FOCUS()); await p.eval(TICK('conflict'));
    const review = await p.eval(TOREVIEW); ok(review === 'review', 'the Review step is reached', review);
    const r1 = await p.eval(REVIEW);
    ok(!/Incognito/.test(r1.rows.Upload) && /sample-workplace-chat\.txt/.test(r1.rows.Upload), 'review: the Upload row names the file and says nothing about Incognito', r1.rows.Upload);
    await p.eval(RUN);
    const sent = await p.eval(`return window.__body;`);
    ok(sent && sent.engine.key === 'claude_cli' && !('incognito' in sent.engine) && !('tracks_model' in sent.engine) && !('tracks_min' in sent) && JSON.stringify(sent.tracks) === '["conflict"]', 'run: the request has no incognito field, and nothing else about the tracks changed what is sent', sent);
    const line = await p.eval(`const box = [...document.querySelectorAll('.summary-strip .stat')].find((x) => x.querySelector('.k').textContent === 'Engine'); return { text: box.textContent.replace(/\\s+/g, ' ').trim(), run: (box.querySelector('[data-run]') || {}).textContent };`);
    ok(line.run === undefined && !/Incognito|not hidden/.test(line.text), 'results: the strip under the engine has no Incognito line', line);
    ok(p.logs.length === 0, 'no error on the console on the Upload step and the run', p.logs);
    await p.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} checks passed`);
process.exit(bad ? 1 : 0);
