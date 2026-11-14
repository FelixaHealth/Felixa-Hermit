// Tries, in a real Chrome (headless) with the fake backend (?mock=1): the time and the price that the page shows for a run in which no category is read (only the tracks), and the Review line that names the model that reads the
// tracks (Claude: Sonnet, the stronger model; the local engine: the strongest model installed; a run that already uses Sonnet). The fake server sends no "fixed_seconds" and "per_message_seconds" (the real one does,
// estimate.options_block), so the numbers are put into a copy of mock.js for the second part.
// Run: node web/tests/window_estimate.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };`;
const OPEN = `${SLEEP}
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(900);
  location.hash = '#engine'; await sleep(400);
  return document.documentElement.dataset.step;`;
const PICK = (engine) => `${SLEEP}
  document.querySelector('input[name=eng][value=${engine}]').click(); await sleep(300);
  const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); }
  return true;`;
const NEXT = (n = 1) => `${SLEEP} for (let i = 0; i < ${n}; i++) { click('Next'); await sleep(250); } return document.documentElement.dataset.step;`;
const TOFOCUS = `location.hash = '#focus'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const TOREVIEW = `location.hash = '#review'; await new Promise((r) => setTimeout(r, 400)); return document.documentElement.dataset.step;`;
const TICK = (...keys) => `for (const k of ${JSON.stringify(keys)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await new Promise((r) => setTimeout(r, 200)); return true;`;
const SEC = `const S = (await import('/js/steps.js')); const e = S.engineEstimate(); const st = await import('/js/state.js'); return { sec: e, line: S.tracksModelLine ? S.tracksModelLine() : null };`;
const REVIEW = `${SLEEP} location.hash = '#review'; await sleep(400); return [...document.querySelectorAll('.callout')].map((c) => c.textContent.replace(/\\s+/g, ' ').trim());`;

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
const web = await serveWeb(); const chrome = await launch();
try {
  for (const [engine, wantLine] of [['claude_cli', /The tracks are read with Sonnet[ 0-9.]*, the stronger model\./], ['ollama', /The tracks are read with Qwen 2\.5 14B, the strongest model installed\./]]) {
    const p = await chrome.page({ width: 1100, height: 1000 }); await p.goto(`${web.url}&dur=2`);
    await p.eval(OPEN); await p.eval(PICK(engine)); await p.eval(TOFOCUS); await p.eval(TICK('empathy', 'conflict'));
    const all = await p.eval(SEC);
    await p.eval(`document.querySelector('.all-card input').click();`); await p.sleep(200);
    const none = await p.eval(SEC);
    ok(all.sec > 0 && none.sec > 0 && none.sec < all.sec, `${engine}: the time shown for a run with no category is the time of the tracks only, so it is less than the time of the whole run`, { all: all.sec, none: none.sec });
    const rev = await p.eval(REVIEW);
    ok(wantLine.test(rev.join(' ')), `${engine}: the Review step (with no category read) says which model reads the tracks`, rev);
    await p.close();
  }

  // the time and the price shown for a run in which no category is read   (mutants P25, P26, P27)
  {
    const mock = readFileSync(join(dirname(fileURLToPath(import.meta.url)), '..', 'js', 'mock.js'), 'utf8');
    const patched = mock.replace('estimate: { overhead: 1.0, engines:', 'estimate: { fixed_seconds: 5, per_message_seconds: 0.02, overhead: 1.0, engines:');
    if (patched === mock) throw new Error('the patch did not apply');
    web.override('js/mock.js', patched);          // the real server sends these two numbers (estimate.options_block); the page's fake one does not
    const p = await chrome.page({ width: 1100, height: 1000 }); await p.goto(`${web.url}&dur=2&msgs=1500`);
    await p.eval(OPEN); await p.eval(PICK('claude_cli')); await p.eval(TOFOCUS); await p.eval(TICK('empathy', 'conflict'));
    const STEP = (name) => ['Time frame', 'Volume'].includes(name) ? `${SLEEP} location.hash = '#${name === 'Volume' ? 'volume' : 'timeframe'}'; await sleep(450); return document.documentElement.dataset.step;` : `${SLEEP} const b = [...document.querySelectorAll('.step-btn')].find((x) => x.textContent.includes(${JSON.stringify(name)}) && !x.disabled); if (!b) return false; b.click(); await sleep(350); return document.documentElement.dataset.step;`;
    const TAGS = `const c = document.querySelector('input[name=eng][value=claude_cli]').closest('.choice'); return [...c.querySelectorAll('.cost-line .tag:last-child')].map((e) => e.textContent.replace(/\\s+/g, ' ').trim());`;          // the time and the price on the card of the Claude engine
    const NSEC = `const S = (await import('/js/steps.js')), st = await import('/js/state.js'); return { sec: S.engineEstimate(), n: st.S.upload.messages };`;
    await p.eval(STEP('Engine')); const allTags = await p.eval(TAGS);
    await p.eval(STEP('Focus')); const all = await p.eval(NSEC);
    await p.eval(`document.querySelector('.all-card input').click();`); await p.sleep(200);
    const none = await p.eval(NSEC); await p.eval(STEP('Engine')); const noneTags = await p.eval(TAGS);
    const reads = Math.ceil(0.97 * none.n), calls = 2 * Math.ceil(reads / 30), want = Math.round(5 + 0.02 * none.n + (calls * 4.5) / 3);          // fixed + per message + two passes: Empathy has a pass of its own, so Empathy and Conflict are 2 passes (Sonnet 4.5 s a call, 3 calls at once)
    ok(none.sec === want, 'the time shown for a run with no category is the fixed time, the time for each message and the Tracks pass and the Empathy pass, and nothing else', { none: none.sec, want, all: all.sec });
    const usd = (t) => (t.join(' ').match(/\$(\d+\.\d\d)/g) || []).map((x) => Number(x.slice(1)));
    ok(allTags.length > 0 && noneTags.length > 0 && usd(noneTags).length > 0 && usd(noneTags).every((v, i) => v < usd(allTags)[i]), 'the price shown for a run with no category is less than the price of the whole run', { allTags, noneTags });
    await p.close(); web.override('js/mock.js', null);
  }

  // the time and the price the page shows are the server's, with the server's own numbers (the grid written by tests/test_estimate_grid.py): Empathy alone, Empathy and others, others without Empathy
  {
    const here = dirname(fileURLToPath(import.meta.url)), grid = JSON.parse(readFileSync(join(here, 'fixtures', 'estimate_grid.json'), 'utf8'));
    const mock = readFileSync(join(here, '..', 'js', 'mock.js'), 'utf8'), from = "o.engine_modes = { ...(o.engine_modes || {}), ...engineModes() };";
    if (!mock.includes(from)) throw new Error('the patch did not apply');
    web.override('js/mock.js', mock.replace(from, `o.engine_modes = ${JSON.stringify(grid.options.engine_modes)}; const SERVER_MODES = ${JSON.stringify(grid.options.modes)}; o.engines.forEach((e) => { if (SERVER_MODES[e.key]) e.modes = SERVER_MODES[e.key]; });`));
    const TAGS = `const c = document.querySelector('input[name=eng][value=claude_cli]').closest('.choice'); return [...c.querySelectorAll('.cost-line .tag:last-child')].map((e) => e.textContent.replace(/\\s+/g, ' ').trim());`;          // the time and the price on the card of the Claude engine
    const NSEC = `const S = (await import('/js/steps.js')), st = await import('/js/state.js'); return { sec: S.engineEstimate(), n: S.estimateRead() };`;
    const GO = (name) => `${SLEEP} const b = [...document.querySelectorAll('.step-btn')].find((x) => x.textContent.includes(${JSON.stringify(name)}) && !x.disabled); if (!b) return false; b.click(); await sleep(350); return document.documentElement.dataset.step;`;
    for (const [keys, ticked, empathy] of [[[], 0, false], [['empathy'], 1, true], [['empathy', 'conflict', 'escalation'], 3, true], [['conflict'], 1, false]]) {
      const p = await chrome.page({ width: 1100, height: 1000 }); await p.goto(`${web.url}&dur=2&msgs=1000`);
      await p.eval(OPEN); await p.eval(PICK('claude_cli')); await p.eval(TOFOCUS); if (keys.length) await p.eval(TICK(...keys));
      const got = await p.eval(NSEC); const rev = (await p.eval(REVIEW)).join(' '); await p.eval(GO('Engine')); const tags = await p.eval(TAGS);
      const want = grid.cases.find((c) => c.engine === 'claude_cli' && c.model === 'haiku' && c.mode === 'screening' && c.n === got.n && c.ticked === ticked && c.empathy === empathy && !c.chosen);
      const usd = Number((/\$(\d+\.\d\d)/.exec(tags[0] || '') || [])[1]);
      ok(got.n === 1000 && want && got.sec === Math.round(want.seconds) && Math.abs(usd - want.usd) <= 0.0051, `${keys.join(' + ') || 'no track'}: the time and the price on the Claude card are the server's (${want ? Math.round(want.seconds) : '?'} s, $${want ? want.usd.toFixed(2) : '?'})`, { got, tags, want });
      await p.close();
    }
    web.override('js/mock.js', null);
  }

  // a run that already uses the stronger model says so without "the stronger model"   (mutant P29b)
  {
    const p = await chrome.page({ width: 1100, height: 1000 }); await p.goto(`${web.url}&dur=2`);
    await p.eval(OPEN);
    await p.eval(`${SLEEP} document.querySelector('input[name=eng][value=claude_cli]').click(); await sleep(300); const sel = document.querySelector('select.input'); sel.value = 'sonnet'; sel.dispatchEvent(new Event('change', { bubbles: true })); await sleep(200); const cb = document.querySelector('.consent input[type=checkbox]'); if (cb && !cb.checked) { cb.click(); await sleep(200); } return true;`);
    await p.eval(TOFOCUS); await p.eval(TICK('empathy')); const rev = await p.eval(REVIEW);
    ok(!/the stronger model/.test(rev.join(' ')), 'a run that already uses Sonnet says nothing about "the stronger model"', rev);
    await p.close();
  }
} finally { await chrome.close(); web.close(); }
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
