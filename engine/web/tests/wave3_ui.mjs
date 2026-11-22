// Tries the third wave of fixes in a real Chrome window (headless), with the fake backend (?mock=1). It serves the web folder itself on a free port of 127.0.0.1 and needs no other server.
//   P-07  names written right to left: the arrow between two names points from the sender to the receiver (in the flag cards), and every name is a <bdi> (cards, hints, patterns, the Upload step, the review queue)
//   P-08  the logo does not reload the page: the chat and the results stay; a key held leaves the click to the browser; a run that is going on is not stopped without asking
//   P-09  text read from pictures: a delete that fails is tried again, and "Delete my upload" does not say "deleted" while the text is still there
//   P-10  twelve "More questions" buttons with twelve names        P-06, P-12, P-13, P-14, DANGER-12, CO-03, V2-REG-LANG, RF2-01, V2-H1: the words on the screen
// PTB_WEB_ROOT points it at another copy of the web folder (the one from before the change, to see that these checks fail there).
// Run: node web/tests/wave3_ui.mjs      (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check). When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { findChrome, launch } from './browser.mjs';
import { serveWeb, WEB_ROOT } from './static_server.mjs';
import { WORDS } from './wave2_checks.mjs';
import { WORDS3 } from './wave3_checks.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };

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
async function open(extra = '', go = GO(), opts = {}) {
  for (let i = 0; i < 3; i++) {                                             // a start that fails is tried again
    const p = await chrome.page(opts);
    await p.goto(`${web.url}${extra}`);
    const r = await p.eval(go);
    if (r && (r.flags !== undefined || r.step !== undefined)) return p;
    await p.close();
  }
  throw new Error('the page did not get there');
}
const state = `const S = (await import('/js/state.js')).S, M = await import('/js/mock.js'), O = await import('/js/ocr_mock.js');`;
const mainText = `return document.querySelector('main').innerText;`;
const clickText = (sel, txt) => txt === 'Use a different chat' ? `const b = document.querySelector('.edit-file'); if (!b) return false; b.click(); return true;` : `const b = [...document.querySelectorAll(${JSON.stringify(sel)})].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)}) && !x.disabled); if (!b) return false; b.click(); return true;`;
const stepBtn = (name) => `const b = [...document.querySelectorAll('.step-btn')].find((x) => x.textContent.includes(${JSON.stringify(name)}) && !x.disabled); if (!b) return false; b.click(); return true;`;

// the mock chat with its three people written right to left (Arabic and Hebrew), in the result and in the Upload step
const NAMES = { Jonas: 'محمد عبد الرحمن الشمري', Maya: 'שרה לוי-כהן', Priya: 'نور' };
const swap = (o) => (Array.isArray(o) ? o.map(swap) : o && typeof o === 'object' ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k, swap(v)])) : (typeof o === 'string' && NAMES[o]) ? NAMES[o] : o);
const rtl = (f) => swap(JSON.parse(readFileSync(join(WEB_ROOT, f), 'utf8')));
try {
  // ---------- P-07: right-to-left names
  {
    web.override('mock/result.json', JSON.stringify(rtl('mock/result.json'))); web.override('mock/upload.json', JSON.stringify(rtl('mock/upload.json')));
    const u = await chrome.page({ width: 1100, height: 900 });
    await u.goto(web.url); await u.sleep(400);
    await u.eval(`const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150); [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Try the sample chat')).click(); await sleep(900); return 1;`);
    const up = await u.eval(`const pills = [...document.querySelectorAll('.who-pill')], rows = [...document.querySelectorAll('.msg-row .who')];
      return { pills: pills.length, pillBdi: pills.every((x) => x.firstElementChild && x.firstElementChild.tagName === 'BDI'), pillText: pills.map((x) => x.firstElementChild?.textContent).join('|'), rows: rows.length, rowBdi: rows.every((x) => x.firstElementChild && x.firstElementChild.tagName === 'BDI') };`);
    ok(up.pills === 3 && up.pillBdi && up.rows === 0 && /محمد/.test(up.pillText) && /שרה/.test(up.pillText), 'P-07, Upload step: the people are <bdi> (the first messages are no longer shown)', up);
    ok(u.logs.length === 0, `P-07: no errors on the Upload step (${u.logs.join(' | ')})`);
    await u.close();
    const p = await open('', GO('rules'), { width: 1100, height: 900 });
    const geo = await p.eval(`const out = [];
      for (const m of document.querySelectorAll('article.flag .flag-meta [aria-label="Messages from, toward"]')) {
        const names = [...m.querySelectorAll('.dir')], arrow = m.querySelector('.arrow');
        if (names.length !== 2 || !arrow) continue;
        const a = names[0].getBoundingClientRect(), r = arrow.getBoundingClientRect(), b = names[1].getBoundingClientRect();
        out.push({ tags: names.map((n) => n.tagName).join(), text: names.map((n) => n.textContent).join('>'), order: a.right <= r.left + 1 && r.right <= b.left + 1 });
      }
      return out;`);
    ok(geo.length >= 3 && geo.every((x) => x.tags === 'BDI,BDI' && x.order && /[֐-ۿ]/.test(x.text)), 'P-07, flag cards: with two right-to-left names the sender is left of the arrow and the receiver right of it, in every card', geo);
    const solo = await p.eval(`const one = [...document.querySelectorAll('article.flag .flag-meta [aria-label="Messages from, toward"]')].filter((m) => !m.querySelector('.arrow')); return { n: one.length, all: one.every((m) => m.querySelector('bdi.dir')) };`);
    ok(solo.all, 'P-07, flag cards: a flag with no one to receive it also has its name in a <bdi>', solo);
    const inner = await p.eval(`const who = [...document.querySelectorAll('article.flag .ev .who, article.hint-card .ev .who')]; const strip = [...document.querySelectorAll('.stat')].find((s) => /People/i.test(s.querySelector('.k')?.textContent || ''));
      return { who: who.length, bdi: who.every((w) => w.firstElementChild && w.firstElementChild.tagName === 'BDI'), dateStyle: who.some((w) => w.querySelector('span') && getComputedStyle(w.querySelector('span')).fontWeight === '400'), people: strip ? strip.querySelectorAll('bdi').length : -1, sub: strip ? strip.querySelector('.sub').textContent : '' };`);
    ok(inner.who >= 5 && inner.bdi && inner.dateStyle && inner.people === 3 && /محمد/.test(inner.sub), 'P-07, evidence and the People tile: the speakers are <bdi> (and the date beside them keeps its grey, regular style); the three people are three <bdi> with ", " between them', inner);
    const pat = await p.eval(`const cards = [...document.querySelectorAll('article.pt-card')];
      const whos = cards.flatMap((c) => [...c.querySelectorAll('.ev-main .who')]); const ce = cards.flatMap((c) => [...c.querySelectorAll('.pt-counter b')]); const flow = cards.flatMap((c) => [...c.querySelectorAll('.flow-step .small')]);
      return { cards: cards.length, whos: whos.length, whosBdi: whos.every((w) => !w.textContent.trim() || (w.firstElementChild && w.firstElementChild.tagName === 'BDI')), ce: ce.length, ceBdi: ce.every((b) => b.firstElementChild && b.firstElementChild.tagName === 'BDI'), flow: flow.length, flowBdi: flow.every((s) => s.firstElementChild && s.firstElementChild.tagName === 'BDI') };`);
    ok(pat.cards >= 1 && pat.whos >= 2 && pat.whosBdi && pat.ce >= 1 && pat.ceBdi && pat.flow >= 1 && pat.flowBdi, 'P-07, pattern cards: the speakers of the messages, the signs pointing the other way and the two moves are <bdi>', pat);
    await p.eval(`document.querySelector('.rv-start')?.click(); await new Promise((r) => setTimeout(r, 900)); return 1;`);
    const q = await p.eval(`const card = document.querySelector('.rvq-card'); if (!card) return null; const quotes = [...card.querySelectorAll('.rvq-qm > b')]; const line = card.querySelector('.rvq-left > p.muted');
      return { quotes: quotes.length, quotesBdi: quotes.every((b) => b.firstElementChild && b.firstElementChild.tagName === 'BDI'), line: line ? line.textContent : null, lineBdi: line ? line.querySelectorAll('bdi').length : -1 };`);
    ok(q && q.quotes >= 1 && q.quotesBdi && (q.line === null || (q.lineBdi >= 1 && /^Messages (from|between) /.test(q.line))), 'P-07, review queue: the speaker of every quote and the line "Messages from ... toward ..." have their names in <bdi>', q);
    ok(p.logs.length === 0, `P-07: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
    web.override('mock/result.json', null); web.override('mock/upload.json', null);
  }

  // ---------- P-08: the logo
  {
    const p = await open();
    const E = (b) => p.eval(b);
    await E(`${state} window.__m = 'still-here'; window.__dp = null; document.addEventListener('click', (e) => { if (e.target.closest && e.target.closest('a.brand')) { window.__dp = e.defaultPrevented; e.preventDefault(); } }); return 1;`);
    const before = await E(`${state} return { jobs: M.heldJobs().length, ups: M.heldUploads().length, flags: document.querySelectorAll('article.flag').length };`);
    await E(`document.querySelector('a.brand').click(); return 1;`); await p.sleep(700);
    const after = await E(`${state} return { m: window.__m, dp: window.__dp, hash: location.hash, jobs: M.heldJobs().length, ups: M.heldUploads().length, hasResult: !!S.result, hasUpload: !!S.upload, h1: document.querySelector('main h1')?.textContent, focus: document.activeElement === document.querySelector('main h1'), results: document.querySelector('.area-bar [data-area=results]')?.disabled === false, dialogs: document.querySelectorAll('dialog[open]').length };`);
    ok(before.flags > 0 && after.m === 'still-here' && after.dp === true && after.hash === '#upload' && after.hasResult && after.hasUpload && after.jobs === before.jobs && after.ups === before.ups && after.results && after.dialogs === 0, 'P-08: one click on the logo goes to the Upload step; the page is not reloaded, the chat and the results are still there (here and on the server), nothing is asked', { before, after });
    await E(`document.querySelector('.area-bar [data-area=results]').click(); return 1;`); await p.sleep(500);
    ok(await E(`return document.querySelectorAll('article.flag').length`) > 0, 'P-08: and "Results" in the steps leads back to the results');
    // a key held: the browser's own business (a new tab or window)
    const keys = await E(`const out = {}; const a = document.querySelector('a.brand');
      for (const [k, init] of [['ctrl', { ctrlKey: true }], ['meta', { metaKey: true }], ['shift', { shiftKey: true }], ['alt', { altKey: true }], ['middle', { button: 1 }], ['plain', {}]]) { window.__dp = null; a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...init })); out[k] = window.__dp; }
      return out;`);
    ok(keys.ctrl === false && keys.meta === false && keys.shift === false && keys.alt === false && keys.middle === false && keys.plain === true, 'P-08: a click with Ctrl, Cmd, Shift, Alt or the middle button is left to the browser (a new tab); only a plain click is taken', keys);
    ok(await E(`return document.querySelector('a.brand').getAttribute('href') === './'`), 'P-08: and the logo is still a link');
    // on the Upload step already: nothing is drawn again, so text that was typed is kept
    await p.close();
  }
  {
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(web.url); await p.sleep(500);
    await p.eval(`document.querySelector('#tab-paste').click(); await new Promise((r) => setTimeout(r, 100)); const ta = document.querySelector('textarea'); ta.value = 'Maya: Can you send it?\\nJonas: I will see.'; ta.dispatchEvent(new Event('input', { bubbles: true })); return 1;`);
    await p.eval(`document.querySelector('a.brand').click(); return 1;`); await p.sleep(400);
    ok(await p.eval(`return document.querySelector('textarea')?.value`) === 'Maya: Can you send it?\nJonas: I will see.', 'P-08: on the Upload step the logo draws nothing again: a text that was typed and not sent is still in the box');
    await p.close();
  }
  {
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&ocrdemo=check`); await p.sleep(500);
    await p.eval(`for (let i = 0; i < 80 && !/Check the text/.test(document.querySelector('main').innerText); i++) await new Promise((r) => setTimeout(r, 250)); return 1;`);
    await p.eval(`const ta = document.querySelector('.pv-text'); ta.value = 'my fixed words'; ta.dispatchEvent(new Event('input', { bubbles: true })); return 1;`);
    await p.eval(`document.querySelector('a.brand').click(); return 1;`); await p.sleep(400);
    ok(await p.eval(`return /Check the text/.test(document.querySelector('main').innerText) && document.querySelector('.pv-text').value === 'my fixed words'`), 'P-08: while the text of the pictures is being checked, the logo loses nothing of it');
    await p.close();
  }
  {
    // the AI reads and there is nothing to look at yet: the logo goes to the Upload step and asks and stops nothing (free navigation, 2026-11-03; before, it asked "Stop the AI?")
    const p = await open('&slow=1&partial=0', GO('claude', 'review'));
    const E = (b) => p.eval(b);
    await E(`${clickText('button.btn-primary', 'Run')}`); await p.sleep(900);
    ok(await E(`${state} return S.running && !S.result && M.heldJobs().length === 1`), 'P-08: (set-up) a run is going on and there are no results yet');
    await E(`document.querySelector('a.brand').click(); return 1;`); await p.sleep(700);
    const d = await E(`${state} const dlg = document.querySelector('dialog[open]'); return { dlg: dlg ? dlg.innerText.replace(/\\s+/g, ' ') : null, running: S.running, jobs: M.heldJobs().length, ups: M.heldUploads().length, hash: location.hash };`);
    ok(!d.dlg && d.running && d.jobs === 1 && d.ups === 1 && d.hash === '#upload', 'P-08: the logo during a run that has no results yet shows the Upload step, asks nothing and has stopped nothing (the run goes on)', d);
    await p.sleep(600);
    ok(await E(`${state} return S.running && M.heldJobs().length === 1 && !document.querySelector('dialog[open]')`), 'P-08: and the run is still going on a moment later');
    await p.close();
  }

  // ---------- P-09: the text read from pictures
  {
    const CHECK = `for (let i = 0; i < 80 && !/Check the text/.test(document.querySelector('main').innerText); i++) await new Promise((r) => setTimeout(r, 250)); await new Promise((r) => setTimeout(r, 400));
      const set = (txt, val) => { const l = [...document.querySelectorAll('label')].find((x) => x.textContent.includes(txt)); const i = l && (l.control || document.getElementById(l.getAttribute('for'))); if (i && !i.value) { i.value = val; i.dispatchEvent(new Event('input', { bubbles: true })); } };
      set('Who is on the left?', 'Maya'); set('Who is on the right?', 'Omar');
      for (const li of document.querySelectorAll('.pv-msg[data-side="unknown"]')) { const r = li.querySelector('input[type=radio][value=left]'); if (r) r.click(); }       // the messages the reader could not place get a side
      return 1;`;
    const CONTINUE = `[...document.querySelectorAll('button')].find((b) => b.textContent.trim().startsWith('Looks right, continue')).click(); for (let i = 0; i < 40 && !(await import('/js/state.js')).S.upload; i++) await new Promise((r) => setTimeout(r, 150)); return 1;`;
    // the first delete after "Looks right, continue" fails: the text is tried again by itself
    {
      const p = await chrome.page({ width: 1100, height: 900 });
      await p.goto(`${web.url}&ocrdemo=check&faildelete=500&failcount=1`); await p.sleep(400);
      await p.eval(CHECK);
      const id = await p.eval(`${state} return O.heldOcr().join();`);
      ok(id.length > 0, 'P-09: (set-up) the fake reader holds the text of the pictures', id);
      await p.eval(CONTINUE); await p.sleep(900);
      ok((await p.eval(`${state} return O.heldOcr().length`)) === 1, 'P-09: the first delete fails: the text is still held when the chat has been read', await p.eval(`${state} return O.heldOcr()`));
      await p.sleep(5200);
      const later = await p.eval(`${state} return { held: O.heldOcr().length, upload: !!S.upload };`);
      ok(later.held === 0 && later.upload, 'P-09: about 3 seconds later the page asks again, and the text is gone from the server', later);
      ok(p.logs.length === 0, `P-09: no errors in the page (${p.logs.join(' | ')})`);
      await p.close();
    }
    // "Delete my upload" at once: it tries the text again, and says "deleted" only when it is gone
    {
      const p = await chrome.page({ width: 1100, height: 900 });
      await p.goto(`${web.url}&ocrdemo=check&faildelete=500&failcount=1`); await p.sleep(400);
      await p.eval(CHECK); await p.eval(CONTINUE); await p.sleep(700);
      await p.eval(`document.getElementById('btn-delete').click(); return 1;`); await p.sleep(300);
      await p.eval(`[...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent.trim() === 'Delete').click(); return 1;`); await p.sleep(1400);
      const r = await p.eval(`${state} return { toast: document.getElementById('toast-host').innerText.trim(), held: O.heldOcr().length, ups: M.heldUploads().length };`);
      ok(r.toast === 'Your upload was deleted.' && r.held === 0 && r.ups === 0, 'P-09: "Delete my upload" right after a failed delete tries the picture text again, and says deleted when nothing is held any more', r);
      await p.close();
    }
    // every delete fails: "Delete my upload" does not say it was deleted
    {
      const p = await chrome.page({ width: 1100, height: 900 });
      await p.goto(`${web.url}&ocrdemo=check&faildelete=500`); await p.sleep(400);
      await p.eval(CHECK); await p.eval(CONTINUE); await p.sleep(700);
      await p.eval(`document.getElementById('btn-delete').click(); return 1;`); await p.sleep(300);
      await p.eval(`[...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent.trim() === 'Delete').click(); return 1;`); await p.sleep(1600);
      const r = await p.eval(`${state} return { toast: document.getElementById('toast-host').innerText.trim(), held: O.heldOcr().length };`);
      ok(r.toast === WORDS.DELETE_FAILED_TOAST && r.held === 1, 'P-09: when the server never lets go, "Delete my upload" says PTB could not delete it, not that it was deleted', r);
      await p.close();
    }
    // every other way out, and a delete that fails in two ways (the server says no, or does not answer): the text is tried again and is gone from the server a few seconds later
    const HELD = `${state} return O.heldOcr().length`;
    const EXITS = {
      'Back to the pictures': { url: 'ocrdemo=check', drive: async (p) => { await p.eval(`[...document.querySelectorAll('button')].find((b) => b.textContent.trim().startsWith('Back to the pictures')).click(); return 1;`); await p.sleep(400); await p.eval(`[...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent.trim() === 'Go back')?.click(); return 1;`); } },
      'Start over in the header': { url: 'ocrdemo=check', drive: async (p) => { await p.eval(`document.getElementById('btn-restart').click(); return 1;`); await p.sleep(300); await p.eval(`[...document.querySelectorAll('dialog[open] button')].find((b) => b.textContent.trim() === 'Start over').click(); return 1;`); } },
      'Looks right, continue, then Use a different chat': { url: 'ocrdemo=check', drive: async (p) => { await p.eval(CONTINUE); await p.sleep(600); await p.eval(`document.querySelector('.edit-file').click(); return 1;`); }, atOnce: true },
    };
    for (const kind of ['500', 'net']) {
      for (const [name, x] of Object.entries(EXITS)) {
        const p = await chrome.page({ width: 1100, height: 900 });
        await p.goto(`${web.url}&${x.url}&faildelete=${kind}&failcount=1`); await p.sleep(400);
        await p.eval(CHECK);
        await x.drive(p); await p.sleep(900);
        const first = await p.eval(HELD);
        if (!x.atOnce) { ok(first === 1, `P-09 (${name}, ${kind === '500' ? 'the server says no' : 'no answer from the server'}): the first delete fails, so the text is still held a moment after`, first); await p.sleep(5200); }
        ok((await p.eval(HELD)) === 0, `P-09 (${name}, ${kind === '500' ? 'the server says no' : 'no answer from the server'}): the text is gone from the server ${x.atOnce ? 'at once (the click tries the owed delete again)' : 'a few seconds later'}`, await p.eval(`${state} return O.heldOcr()`));
        ok(p.logs.length === 0, `P-09 (${name}, ${kind}): no errors in the page (${p.logs.join(' | ')})`);
        await p.close();
      }
    }
    // a read that is stopped, and a read that goes wrong: the same
    for (const [name, url, drive] of [['Stop while reading', 'ocrdemo=read&ocrslow=1', (p) => p.eval(`[...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Stop').click(); return 1;`)], ['a read that fails', 'ocrdemo=read&ocrfail=notext', () => Promise.resolve()]]) {
      const p = await chrome.page({ width: 1100, height: 900 });
      await p.goto(`${web.url}&${url}&faildelete=500&failcount=1`); await p.sleep(2500);
      await drive(p); await p.eval(`for (let i = 0; i < 60 && ${JSON.stringify(name)} !== 'Stop while reading' && !document.querySelector('.callout.error'); i++) await new Promise((r) => setTimeout(r, 250)); return 1;`);
      await p.sleep(5200);
      ok((await p.eval(HELD)) === 0, `P-09 (${name}): the text is gone from the server after the first delete failed`, await p.eval(`${state} return O.heldOcr()`));
      await p.close();
    }
  }

  // ---------- P-10: twelve buttons, twelve names
  {
    const p = await open('', GO('rules', 'review'));
    await p.eval(`${stepBtn('Focus')}`); await p.sleep(500);
    const t = await p.eval(`const cats = [...document.querySelectorAll('.cat')]; return cats.map((c) => ({ name: c.querySelector('.cat-name').textContent, label: c.querySelector('.cat-toggle').getAttribute('aria-label'), text: c.querySelector('.cat-toggle').textContent.trim(), n: c.querySelectorAll('.cat-subs input').length }));`);
    ok(t.length === 12 && t.every((c) => c.label === `More questions (${c.n}) about ${c.name}`) && new Set(t.map((c) => c.label)).size === 12 && t.every((c) => /^More questions \(\d\)$/.test(c.text)), 'P-10: twelve "More questions" buttons, each named "More questions (N) about <category>" (the visible words first and whole; wave 4, PG-06), the words on the button are the same as before', t.slice(0, 2));
    await p.eval(`const c = document.querySelector('.cat'); c.querySelector('.cat-toggle').click(); c.querySelector('.cat-subs input').click(); return 1;`); await p.sleep(300);
    const one = await p.eval(`const c = document.querySelector('.cat'); return { label: c.querySelector('.cat-toggle').getAttribute('aria-label'), text: c.querySelector('.cat-toggle').textContent.trim(), name: c.querySelector('.cat-name').textContent };`);
    ok(one.label === `More questions (4) about ${one.name}, 1 ticked` && /1 ticked/.test(one.text), 'P-10: a question that is ticked is in the name too ("..., 1 ticked")', one);
    // the hint under the typed question (P-06)
    const hint = await p.eval(`return document.querySelector('.free .hint').textContent;`);
    ok(hint === `${WORDS3.FOCUS_HINT_RULES} Say what you notice in the messages, not who someone is.`, 'P-06 (Word rules): the hint keeps "on this computer"', hint);
    ok(p.logs.length === 0, `P-10: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
    const c = await open('', GO('claude', 'review'));
    await c.eval(`${stepBtn('Focus')}`); await c.sleep(500);
    const h2 = await c.eval(`return document.querySelector('.free .hint').textContent;`);
    ok(h2 === `${WORDS3.FOCUS_HINT_AI} Say what you notice in the messages, not who someone is.` && /may go to the AI engine/.test(h2) && !/also go/.test(h2), 'P-06 (Claude): the hint says the words MAY go to the AI engine and a question with I, me or my often stays on this computer', h2);
    await c.close();
  }

  // ---------- the words on the screen
  {
    // P-12: the key errors; RF2-01: the page adds nothing to what the server said about a file it cannot read
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&fail=upload`); await p.sleep(500);
    await p.eval(`const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Try the sample chat')).click(); await sleep(900); return 1;`);
    const e = await p.eval(`const c = document.querySelector('.callout.error'); return c ? c.innerText.replace(/\\s+/g, ' ') : null;`);
    ok(e && /We could not read that file/.test(e) && /We could not find any messages in that file\./.test(e) && !/paste the text instead|Try another file type/i.test(e), 'RF2-01: a file the server cannot read shows the server\'s own words and nothing about pasting the text', e);
    const d = await p.eval(`const E = await import('/js/errors.js'); return { a: E.describeError({ code: 'no_key', message: 'Add your Anthropic API key first.' }), b: E.describeError({ code: 'key_invalid', message: 'x' }) };`);
    ok(d.a.text === WORDS3.NO_KEY_TEXT && d.b.text === WORDS3.KEY_INVALID_TEXT && !/Engine step|type it/.test(d.a.text + d.b.text), 'P-12: the two key errors say where a key comes from (ANTHROPIC_API_KEY or .env) and what to do', d);
    await p.close();
  }
  {
    // P-14, V2-H1: the results say "set aside"
    const p = await open('&handoff=1');
    const r = await p.eval(`const tile = [...document.querySelectorAll('.stat')].find((s) => /Need a person/i.test(s.querySelector('.k').textContent)); const care = [...document.querySelectorAll('.callout.care')].find((c) => /need a person/i.test(c.textContent));
      const keep = [...document.querySelectorAll('ul.principles li')].map((l) => l.textContent);
      return { tile: tile ? tile.querySelector('.sub').textContent : null, care: care ? [...care.querySelectorAll('h3, p')].map((x) => x.textContent).join(' ').replace(/\\s+/g, ' ') : null, keep, text: document.querySelector('main').innerText };`);
    ok(r.tile === 'set aside by Felixa' && r.care === 'Some messages need a person to look 2 messages need a real person to look. Felixa set them aside and did not use them for flags. If someone may be in danger, call your local emergency number.' && !/not read by Felixa|did not read/.test(r.text), 'P-14: the tile says "set aside by Felixa" and the notice says Felixa set the messages aside and did not use them for flags', r);
    ok(r.keep[r.keep.length - 1] === WORDS.DANGER_NOTE, 'V2-H1: "Please keep in mind" ends with the danger sentence, the lead\'s, letter for letter', r.keep);
    await p.close();
    const one = JSON.parse(readFileSync(join(WEB_ROOT, 'mock/result.json'), 'utf8')); one.summary.messages_handoff = 1;
    web.override('mock/result.json', JSON.stringify(one));
    const q = await open();
    const care = await q.eval(`const c = [...document.querySelectorAll('.callout.care')].find((x) => /need a person/i.test(x.textContent)); return c ? [...c.querySelectorAll('h3, p')].map((x) => x.textContent).join(' ').replace(/\\s+/g, ' ') : null;`);
    ok(care === 'Some messages need a person to look 1 message needs a real person to look. Felixa set it aside and did not use it for flags. If someone may be in danger, call your local emergency number.', 'P-14: for one message: "1 message needs a real person to look. Felixa set it aside and did not use it for flags."', care);
    await q.close(); web.override('mock/result.json', null);
  }
  {
    // DANGER-12: the picture check step says why it shows the text
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&ocrdemo=check`); await p.sleep(400);
    await p.eval(`for (let i = 0; i < 80 && !/Check the text/.test(document.querySelector('main').innerText); i++) await new Promise((r) => setTimeout(r, 250)); return 1;`);
    const n = await p.eval(`const notes = [...document.querySelectorAll('.pv-head .pic-note')].map((x) => x.textContent.trim()); return { notes, first: notes[0] };`);
    ok(n.first === WORDS3.THREAT_NOTE, 'DANGER-12: the check step starts its notes with "This is the text read from your picture. Words about threats or self-harm are set aside later and not analysed. ..."', n);
    await p.close();
  }
  {
    // P-13: Review and teaching
    const seeIntro = async (engine) => {
      const p = await chrome.page({ width: 1100, height: 900 });
      await p.goto(`${web.url}&reviews=40&consent=1`); await p.sleep(500);
      const r = await p.eval(`const S = (await import('/js/state.js')).S; for (let i = 0; i < 40 && document.getElementById('btn-teach').hidden; i++) await new Promise((r) => setTimeout(r, 150)); S.engine.key = ${JSON.stringify(engine)};
        document.getElementById('btn-teach').click(); await new Promise((r) => setTimeout(r, 1300));
        return { intro: document.querySelector('.rva-intro p')?.innerText.replace(/\\s+/g, ' '), keep: [...document.querySelectorAll('.rva-card p.small.muted')].map((x) => x.innerText.replace(/\\s+/g, ' ')).find((t) => /^Nothing is sent anywhere by Felixa/.test(t)), tick: !!document.querySelector('.rva-eval-box input[type=checkbox]') };`);
      await p.close(); return r;
    };
    const rules = await seeIntro('rules'), claude = await seeIntro('claude_cli'), ollama = await seeIntro('ollama');
    ok(rules.intro === `No login here. "Admin" means the person using this computer. ${WORDS3.STAYS}` && !rules.tick && /^Nothing is sent anywhere by Felixa\. If another/.test(rules.keep), 'P-13 (Word rules): there is no box under Evaluate, and the page says that everything stays on this computer', rules);
    ok(claude.intro === `No login here. "Admin" means the person using this computer. ${WORDS3.STAYS_CLOUD}` && claude.tick && claude.keep.startsWith(WORDS3.NOT_SENT_CLOUD), 'P-13 (Claude, a cloud engine): the box is there, and the page says that everything stays on this computer, unless you tick the box under Evaluate', claude);
    ok(ollama.intro === `No login here. "Admin" means the person using this computer. ${WORDS3.STAYS}` && ollama.tick, 'P-13 (Ollama): the box is there, but nothing can leave this computer, and the page does not say otherwise', ollama);
  }
  {
    // CO-03, V2-REG-LANG: the chat box
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(`${web.url}&chat=open`); await p.sleep(900);
    const r = await p.eval(`return { tick: document.querySelector('.chat-consent span')?.textContent, place: document.querySelector('.chat-input').placeholder, note: document.querySelector('.chat-foot[data-lang-note]')?.textContent, foot: [...document.querySelectorAll('.chat-foot')].map((x) => x.textContent) };`);
    ok(r.tick === WORDS.CHAT_TICK_SERVER(true) && r.place === 'Tick the box above to start', 'CO-03: before the tick, Ask Felixa shows the server\'s sentence for the Claude login, letter for letter', r);
    ok(r.note === WORDS3.CHAT_LANG_NOTE && r.foot.length === 1 && r.foot[0] === WORDS3.CHAT_LANG_NOTE, 'V2-REG-LANG: under the box: "Ask in English. A question in another language usually gets a short ready-made reply and is not sent to an AI."', r.foot);
    await p.eval(`document.querySelector('.chat-consent input').click(); return 1;`); await p.sleep(300);
    const after = await p.eval(`return { place: document.querySelector('.chat-input').placeholder, off: document.querySelector('.chat-input').disabled };`);
    ok(after.place === WORDS3.CHAT_PLACEHOLDER && !after.off, 'V2-REG-LANG: after the tick the box says "Type your question in English"', after);
    ok(p.logs.length === 0, `CO-03: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
    // an older server sends no words for the chat tick: the page has the same ones
    const old = JSON.parse(readFileSync(join(WEB_ROOT, 'mock/options.json'), 'utf8'));
    for (const e of old.engines) delete e.chat_consent_text;
    web.override('mock/options.json', JSON.stringify(old));
    const o = await chrome.page({ width: 1280, height: 900 });
    await o.goto(`${web.url}&chat=open`); await o.sleep(900);
    ok(await o.eval(`return document.querySelector('.chat-consent span')?.textContent`) === WORDS.CHAT_TICK_SERVER(true), 'CO-03: a server that sends no words for the chat tick: the page shows the same sentence from wording.js');
    await o.close(); web.override('mock/options.json', null);
    // the server's words win when it sends them (chat_consent_text of the engine), as on the Engine step
    const opt = JSON.parse(readFileSync(join(WEB_ROOT, 'mock/options.json'), 'utf8'));
    opt.engines.find((e) => e.key === 'claude_cli').chat_consent_text = 'The words of the server for the chat tick.';
    web.override('mock/options.json', JSON.stringify(opt));
    const q = await chrome.page({ width: 1280, height: 900 });
    await q.goto(`${web.url}&chat=open`); await q.sleep(900);
    ok(await q.eval(`return document.querySelector('.chat-consent span')?.textContent`) === 'The words of the server for the chat tick.', 'CO-03: when the server sends the words of the chat tick, the page shows those');
    await q.close(); web.override('mock/options.json', null);
    // with the Anthropic API picked the other sentence
    const k = await chrome.page({ width: 1280, height: 900 });
    await k.goto(`${web.url}&apikey=1&chat=open`); await k.sleep(700);
    await k.eval(`const S = (await import('/js/state.js')).S; S.engine.key = 'anthropic'; document.dispatchEvent(new Event('ptb:engine')); return 1;`); await k.sleep(400);
    ok(await k.eval(`return document.querySelector('.chat-consent span')?.textContent`) === WORDS.CHAT_TICK_SERVER(false), 'CO-03: with the Anthropic API the sentence has no "through my Claude login"');
    await k.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
