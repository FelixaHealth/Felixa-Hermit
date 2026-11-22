// Tries the review feature in a real Chrome window (headless): the control on a card, the Review queue, the Review and teaching page, the edge cases, a phone, dark mode.
// It uses the fake backend (?mock=1), so it needs only a static server for the web folder, for example:  cd web && python3 -m http.server 8798
// Run: node web/tests/review_ui.mjs      (PTB_UI_URL sets the page, default http://127.0.0.1:8798/index.html; PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check)
// When Chrome or the page is not there it says so and ends quietly: check.mjs does not need it.
import { findChrome, launch } from './browser.mjs';

const PAGE = process.env.PTB_UI_URL || 'http://127.0.0.1:8798/index.html';
if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
try { const r = await fetch(PAGE, { signal: AbortSignal.timeout(3000) }); if (!r.ok) throw new Error(String(r.status)); }
catch { console.log(`skipped: there is no page at ${PAGE} (start a static server for the web folder, or set PTB_UI_URL)`); process.exit(0); }

let bad = 0, count = 0;
const ok = (c, m) => { count++; if (!c) { bad++; console.log('FAIL', m); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };

// the steps from the first screen to the results, with the sample chat and the engine asked for ("rules" or "ollama")
const GO = (engine) => `
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(700);
  location.hash = '#engine'; await sleep(400);
  const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => /${engine}/i.test(r.value) || /${engine}/i.test(r.closest('label')?.textContent || ''));
  if (pick) { pick.click(); await sleep(250); }
  click('Next'); await sleep(250);
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
  if (run) run.click();
  for (let i = 0; i < 60; i++) { await sleep(300); document.querySelector('[data-open-quick]')?.click(); if (document.querySelector('article.flag')) break; }          // the run stays on its progress page; the quick results are opened from it
  await sleep(500);
  document.querySelectorAll('.rtab-panel').forEach((q) => { q.hidden = false; });          // every part of the results at once (they are sub tabs on the page)
  return { flags: document.querySelectorAll('article.flag').length };`;
async function results(p, extra = '', engine = 'rules') {
  for (let i = 0; i < 3; i++) {                                         // a start that fails is tried again
    await p.goto(`${PAGE}?mock=1${extra}`);
    const r = await p.eval(GO(engine));
    if (r && r.flags) return r;
  }
  throw new Error('the results did not show');
}
const toEl = (p, sel, off = 120) => p.eval(`const e = document.querySelector(${JSON.stringify(sel)}); window.scrollTo({ top: window.scrollY + e.getBoundingClientRect().top - ${off}, behavior: 'instant' }); return true;`);
// the answer saved with the keyboard-free route: open the control on a card, pick, reason, save
const answer = (p, card, verdict, reason, tick = false) => p.eval(`const c = ${card}; if (!c.querySelector('.rv-panel')) c.querySelector('.rv-open-btn').click(); c.querySelector('.rv-v[data-v="${verdict}"] input').click(); c.querySelectorAll('.rv-chip')[${reason}].click();
  ${tick ? "c.querySelector('.rv-consent input[type=checkbox]')?.click();" : ''} [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click(); await new Promise((r) => setTimeout(r, 800)); return true;`);

const chrome = await launch();
try {
  // ---------- the control on a card, with real key presses
  {
    const p = await chrome.page();
    await results(p);
    const E = (b) => p.eval(b);
    ok(await E(`const n = document.querySelectorAll('.rv[data-rv]').length; return n > 0 && n === document.querySelectorAll('article.flag, article.pt-card, article.hint-card').length && !!document.querySelector('.rv-start');`), 'cards: every card has a review control, and the Review button is there');
    await E(`document.querySelector('article.flag').focus();`);
    await p.key('3');
    ok(await E(`const c = document.querySelector('article.flag'); return c.querySelector('.rv-verdicts').getAttribute('role') === 'radiogroup' && c.querySelector('.rv-v[data-v="wrong"] input').checked && document.activeElement === c.querySelector('.rv-v[data-v="wrong"] input') && c.querySelectorAll('.rv-chip').length === 6;`), 'cards: key 3 on a focused card opens it with Wrong, in a radio group, with its 6 reasons');
    ok(await E(`return [...document.querySelectorAll('article.flag .rv-actions .btn')].find((b) => b.textContent.includes('Save')).disabled;`), 'cards: Save waits for a reason');
    await p.key('1');
    await E(`document.querySelectorAll('article.flag .rv-chip').forEach((c) => c.click());`);
    ok(await E(`const c = document.querySelector('article.flag'); return c.querySelectorAll('.rv-chip[aria-pressed="true"]').length === 3 && c.querySelectorAll('.rv-chip[disabled]').length === 0;`), 'cards: Right has 3 reasons and all 3 can be picked, never more');
    await E(`const c = document.querySelector('article.flag'); c.querySelector('.rv-consent input[type=checkbox]').click(); const n = c.querySelector('.rv-name'); n.value = 'Anna 12345 @x'; n.dispatchEvent(new Event('input')); n.dispatchEvent(new Event('change'));`);
    ok(await E(`return document.querySelector('article.flag .rv-name').value === 'Anna 1234 x';`), 'cards: the name is cleaned (at most 4 digits, no @)');
    await E(`[...document.querySelectorAll('article.flag .rv-actions .btn')].find((b) => b.textContent.includes('Save')).click();`); await p.sleep(900);
    const done = await E(`return document.querySelector('article.flag .rv-done')?.textContent || '';`);
    ok(/Your view: Right/.test(done) && /The engine said: strength \d of 5, confidence \d+%/.test(done) && /You and the engine agree/.test(done) && /Kept on this computer/.test(done), 'cards: saved, with the engine words, the agreement and where it is kept');
    ok(await E(`return /Undo/.test(document.querySelector('.rv-toast-host')?.textContent || '') && /1\\//.test(document.querySelector('.rv-start').textContent);`), 'cards: an Undo message, and the Review button counts one');
    await E(`document.querySelector('.rv-toast-btn').click();`); await p.sleep(700);
    ok(await E(`return !document.querySelector('article.flag .rv-done') && /^Review0\\//.test(document.querySelector('.rv-start').textContent);`), 'cards: Undo takes the answer back');
    await E(`document.querySelector('article.flag .rv-open-btn').click();`);
    ok(await E(`return !document.querySelector('article.flag .rv-consent');`), 'cards: the tick is not asked again');
    await answer(p, `document.querySelector('article.flag')`, 'partly', 0);
    ok(/You see it differently/.test(await E(`return document.querySelector('article.flag .rv-done').textContent;`)), 'cards: Partly right says you see it differently');
    await E(`document.querySelector('article.flag .rv-change').click();`);
    await answer(p, `document.querySelector('article.flag')`, 'wrong', 1);
    ok(await E(`return document.querySelector('article.flag .rv-done').dataset.v === 'wrong' && /^Review1\\//.test(document.querySelector('.rv-start').textContent);`), 'cards: a changed answer replaces the first (the last one counts)');
    ok(p.logs.length === 0, `cards: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ---------- the Review queue
  {
    const p = await chrome.page();
    await results(p);
    const E = (b) => p.eval(b);
    await E(`document.querySelector('.rv-start').click();`); await p.sleep(700);
    ok(await E(`return !!document.querySelector('.rv-overlay[role=dialog]') && document.querySelector('.shell').hasAttribute('inert') && document.body.classList.contains('rv-open') && /Item 1 of \\d+/.test(document.querySelector('.rvq-pos').textContent) && document.activeElement.matches('[data-rvq-head]');`), 'queue: a full-screen dialog, the page behind is inert, "Item 1 of N", focus on the title');
    ok(await E(`const t = document.querySelector('.rvq-card').textContent; return /hidden until you answer/.test(document.querySelector('.rvq-engine').textContent) && !/strength \\d|Level \\d|\\d+%|Quite sure/.test(t);`), 'queue: the engine level and confidence are hidden until the answer (the switch is on)');
    await p.key('3'); await p.key('a'); await p.key('c');
    ok(await E(`return document.querySelector('.rvq-card .rv-v[data-v="wrong"] input').checked && document.querySelectorAll('.rvq-card .rv-chip[aria-pressed="true"]').length === 2;`), 'queue: the keys 3, A and C pick Wrong and two reasons');
    await p.key('s'); await p.sleep(800);
    ok(await E(`return /The engine said: strength \\d of 5, confidence \\d+%/.test(document.querySelector('.rvq-engine').textContent) && /You see it differently/.test(document.querySelector('.rvq-engine').textContent) && document.activeElement === document.querySelector('[data-fkey="rvq:next"]');`), 'queue: after S the engine words and the agreement show, and focus goes to "Next item"');
    ok(await E(`return /\\b1 reviewed/.test(document.querySelector('.rvq-pos').textContent) && document.querySelector('.rvq-bar').getAttribute('aria-valuenow') === '1';`), 'queue: the "reviewed" count and the bar are up to date as soon as the answer is saved (not one item later)');
    await p.key('Enter'); await p.sleep(500);
    ok(/Item 2 of/.test(await E(`return document.querySelector('.rvq-pos').textContent;`)), 'queue: Enter goes on');
    await p.key('ArrowRight'); await p.sleep(400); await p.key('ArrowLeft'); await p.sleep(400);
    ok(await E(`return /Skipped before/.test(document.querySelector('.rvq-tophead').textContent) && /1 reviewed/.test(document.querySelector('.rvq-pos').textContent);`), 'queue: the arrows skip and go back, and a skipped item says so');
    await E(`[...document.querySelectorAll('.rvq-head .btn')].find((b) => b.textContent.includes('Done')).click();`); await p.sleep(400);
    ok(/You reviewed 1 item: 1 wrong\./.test(await E(`return document.querySelector('.rvq-sum').textContent;`)), 'queue: the summary says "You reviewed 1 item: 1 wrong."');
    await p.key('Escape'); await p.sleep(400);
    ok(await E(`return !document.querySelector('.rv-overlay') && !document.querySelector('.shell').hasAttribute('inert') && document.activeElement === document.querySelector('.rv-start');`), 'queue: Esc closes it and focus returns to the Review button');
    ok(p.logs.length === 0, `queue: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ---------- undo after a change, keeping the answers later, and the order of the queue
  {
    const p = await chrome.page();
    const E = (b) => p.eval(b);
    await results(p);
    await answer(p, `document.querySelectorAll('article.flag')[0]`, 'partly', 0, true);
    await E(`document.querySelectorAll('article.flag')[0].querySelector('.rv-change').click();`);
    await answer(p, `document.querySelectorAll('article.flag')[0]`, 'wrong', 1);
    await E(`document.querySelector('.rv-toast-btn').click();`); await p.sleep(900);
    ok(await E(`return document.querySelectorAll('article.flag')[0].querySelector('.rv-done')?.dataset.v === 'partly';`), 'undo: after a change, Undo brings the earlier answer back');
    ok(await E(`const a = document.activeElement; return !!a && !!a.closest('article.flag .rv') && a.closest('article.flag') === document.querySelectorAll('article.flag')[0];`), 'undo: focus goes back to the control on the card (the Undo button is gone)');

    await results(p);
    await answer(p, `document.querySelectorAll('article.flag')[0]`, 'right', 0);
    await answer(p, `document.querySelectorAll('article.flag')[1]`, 'wrong', 2);
    ok(/not kept|only on this page/i.test(await E(`return document.querySelector('article.flag .rv-done').textContent;`)) && await E(`return !document.querySelectorAll('article.flag')[1].querySelector('.rv-consent');`), 'keep: without the tick an answer stays on the page, and the tick is asked only once');
    await E(`document.querySelector('.rv-start').click();`); await p.sleep(700);
    ok(await E(`return /only on this page/.test(document.querySelector('.rv-keep summary')?.textContent || '');`), 'keep: the queue offers, quietly, to keep the answers');
    await E(`document.querySelector('.rv-keep').open = true;`);
    ok(await E(`return document.querySelector('[data-keepbtn]').disabled;`), 'keep: the Keep button waits for the tick');
    await E(`document.querySelector('.rv-keep .rv-consent input[type=checkbox]').click(); document.querySelector('[data-keepbtn]').click();`); await p.sleep(1000);
    ok(await E(`const m = await import('./js/api.js'); const s = await m.api.reviewStatus(); return s.count === 2 && s.consent_given === true && !document.querySelector('.rv-keep');`), 'keep: both answers are kept and the offer is gone');
    await E(`document.querySelector('.rvq-opts').open = true; const s = document.querySelector('.rvq-opts select'); s.value = 'strongest'; s.dispatchEvent(new Event('change'));`); await p.sleep(300);
    ok(await E(`return /Strongest first can hint/.test(document.querySelector('.rvq-ordernote').textContent);`), 'order: strongest first warns that it can hint at what the engine thinks');
    await E(`const s = document.querySelector('.rvq-opts select'); s.value = 'chat'; s.dispatchEvent(new Event('change'));`); await p.sleep(300);
    ok(await E(`return document.querySelector('.rvq-ordernote').textContent === '' && document.querySelector('[data-fkey="rvq:back-item"]').disabled === /Item 1 of/.test(document.querySelector('.rvq-pos').textContent);`), 'order: the order of the chat has no warning, and Back is off on the first item');
    ok(p.logs.length === 0, `keep and undo: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ---------- the Review and teaching page
  {
    const p = await chrome.page({ height: 1000 });
    const E = (b) => p.eval(b);
    await results(p, '&reviews=12');
    await E(`document.getElementById('btn-teach').click();`); await p.sleep(1100);
    ok(/Too few reviews to teach anything yet: \d+ of 30/.test(await E(`return document.querySelector('.rva-body').innerText;`)), 'teaching: with 12 reviews it says too few, with the numbers');
    await E(`document.querySelector('[data-fkey="rva:export"]').click();`); await p.sleep(700);
    ok(/Not yet/.test(await E(`return document.querySelector('[data-part="teach"] .callout').innerText;`)), 'teaching: the button gives the refusal in plain words');
    await p.key('Escape'); await p.sleep(300);
    ok(await E(`return !document.querySelector('.rv-overlay') && document.activeElement === document.getElementById('btn-settings');`), 'teaching: Esc closes it and focus returns to the Settings button (its menu is closed)');

    await results(p, '&reviews=60');
    await E(`document.getElementById('btn-teach').click();`); await p.sleep(1100);
    ok(await E(`const t = document.querySelector('.rva-body').innerText; return /How often you and the engine agree/.test(t) && /Where the engine is weakest/.test(t) && /Why the engine was wrong/.test(t) && document.querySelectorAll('.rva-row').length >= 5 && document.querySelector('.rva-bar').getAttribute('aria-hidden') === 'true';`), 'teaching: the numbers, the bars (with the same numbers in words), the reasons and the weakest list');
    await E(`document.querySelector('[data-fkey="rva:export"]').click();`); await p.sleep(900);
    const teach = await E(`return document.querySelector('[data-part="teach"]').innerText;`);
    ok(/The teaching files are ready/.test(teach) && /held back/.test(teach) && /Not proven\. Small data/.test(teach) && /exports/.test(teach) && await E(`return document.querySelector('.rva-how').open;`), 'teaching: the files are made, the folder and the counts show, and the how-to opens');
    ok(await E(`const t = document.querySelector('.rva-how').innerText; return /Adapter/.test(t) && /Modelfile/.test(t) && /does not train anything/.test(t) && /does not download anything/.test(t);`), 'teaching: the how-to explains the adapter and the Modelfile, and says nothing is trained or downloaded');
    await E(`document.querySelector('[data-fkey="rva:check"]').click();`); await p.sleep(900);
    ok(/The word rules agree with you on \d+ percent of \d+ held-back examples/.test(await E(`return document.querySelector('.rva-eval-box').innerText;`)), 'teaching: "Evaluate against my reviews" tries the word rules on the held-back reviews');
    await E(`const s = document.querySelector('select[data-f="engine"]'); s.value = 'ollama'; s.dispatchEvent(new Event('change'));`); await p.sleep(900);
    const n = Number(await E(`return document.querySelector('.rva-tiles.two .v').textContent;`));
    ok(n > 0 && n < 60 && await E(`return document.querySelector('select[data-f="engine"]').value === 'ollama';`), `teaching: the engine filter narrows the numbers (${n} of 60) and keeps its choice`);
    await E(`const s = document.querySelector('select[data-f="engine"]'); s.value = ''; s.dispatchEvent(new Event('change'));`); await p.sleep(700);
    await E(`const d = document.querySelector('.rva-keptbox'); d.open = true; d.dispatchEvent(new Event('toggle'));`); await p.sleep(900);
    ok(await E(`const q = document.querySelector('.rva-quotes li'); return document.querySelectorAll('.rva-kept-row').length > 0 && !!q && /^P\\d/.test(q.textContent);`), 'teaching: every kept review can be looked at, with its masked quotes (P1, P2)');
    await E(`document.querySelector('.rva-kept-row .btn-danger').click();`); await p.sleep(400);
    ok(await E(`return !!document.querySelector('dialog[open]');`), 'teaching: deleting one review asks first');
    await E(`[...document.querySelectorAll('dialog[open] .btn')].find((b) => b.textContent.trim() === 'Delete').click();`); await p.sleep(1000);
    ok(/Reviews\n59/i.test(await E(`return document.querySelector('.rva-body').innerText;`)), 'teaching: one review is gone');
    await E(`document.querySelector('[data-fkey="rva:delete"]').click();`); await p.sleep(400);
    ok(await E(`return /All 59 reviews are deleted/.test(document.querySelector('dialog[open]').innerText);`), 'teaching: delete all asks first and says how many');
    await E(`[...document.querySelectorAll('dialog[open] .btn')].find((b) => b.textContent.trim() === 'Delete all').click();`); await p.sleep(1100);
    ok(/No reviews are kept yet/.test(await E(`return document.querySelector('.rva-body').innerText;`)), 'teaching: after delete all nothing is kept');
    ok(p.logs.length === 0, `teaching: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ---------- after "Delete all my reviews" the consent box is never pre-ticked: the person has to agree again
  {
    const p = await chrome.page();
    const E = (b) => p.eval(b);
    await results(p);
    await answer(p, `document.querySelectorAll('article.flag')[0]`, 'right', 0, true);
    ok(await E(`const m = await import('./js/api.js'); const s = await m.api.reviewStatus(); return s.count === 1 && s.consent_given === true;`), 'consent: one review is kept after the tick');
    await E(`document.getElementById('btn-teach').click();`); await p.sleep(1100);
    await E(`document.querySelector('[data-fkey="rva:delete"]').click();`); await p.sleep(400);
    await E(`[...document.querySelectorAll('dialog[open] .btn')].find((b) => b.textContent.trim() === 'Delete all').click();`); await p.sleep(1100);
    await E(`document.querySelector('[data-fkey="rva:close"]').click();`); await p.sleep(400);
    await E(`document.querySelectorAll('article.flag')[1].querySelector('.rv-open-btn').click();`); await p.sleep(300);
    ok(await E(`const t = document.querySelectorAll('article.flag')[1].querySelector('.rv-consent input[type=checkbox]'); return !!t && t.checked === false;`), 'consent: after Delete all the box is back and is not ticked (the person has to agree again)');
    ok(p.logs.length === 0, `consent after delete all: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ---------- a review file that cannot be read is not a dead end: the page says "You can remove it with Delete all my reviews", so that button must be there
  {
    const p = await chrome.page();
    const E = (b) => p.eval(b);
    await results(p, '&reviewdamaged=1');
    await E(`document.getElementById('btn-teach').click();`); await p.sleep(1100);
    ok(await E(`const t = document.querySelector('.rva-body').innerText; const b = document.querySelector('[data-fkey="rva:delete"]'); return /We could not load your reviews/.test(t) && /Delete all my reviews/.test(t) && !!b && !b.disabled;`), 'damaged file: the page says so and still offers Delete all my reviews, ready to press');
    await E(`document.querySelector('[data-fkey="rva:delete"]').click();`); await p.sleep(400);
    await E(`[...document.querySelectorAll('dialog[open] .btn')].find((b) => b.textContent.trim() === 'Delete all').click();`); await p.sleep(1200);
    ok(/No reviews are kept yet/.test(await E(`return document.querySelector('.rva-body').innerText;`)) && !/We could not load/.test(await E(`return document.querySelector('.rva-body').innerText;`)), 'damaged file: after Delete all the page works again');
    ok(p.logs.length === 0, `damaged file: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ---------- hints and patterns (the AI), and what happens when the AI is still reading
  {
    const p = await chrome.page();
    const E = (b) => p.eval(b);
    await results(p, '&dur=3', 'ollama');
    for (let i = 0; i < 40 && await E(`return !!document.querySelector('.live-banner');`); i++) await p.sleep(400);
    await p.sleep(600);
    await E(`const s = document.querySelector('[role="slider"]'); s.scrollIntoView({ block: 'center', behavior: 'instant' }); s.focus();`);
    await p.key('End'); await p.sleep(800);
    ok(await E(`return document.querySelectorAll('article.hint-card').length >= 2 && document.querySelectorAll('article.hint-card .rv').length === document.querySelectorAll('article.hint-card').length;`), 'hints: every hint card has the control');
    await E(`document.querySelector('article.hint-card').focus();`);
    await p.key('4');
    await E(`const c = document.querySelector('article.hint-card'); c.querySelectorAll('.rv-chip')[2].click(); c.querySelector('.rv-consent input[type=checkbox]')?.click(); [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click();`); await p.sleep(900);
    ok(/Your view: Not sure/.test(await E(`return document.querySelector('article.hint-card .rv-done')?.textContent || '';`)) && /strength \d of 3/.test(await E(`return document.querySelector('article.hint-card .rv-done').textContent;`)), 'hints: key 4 on a hint card, saved, and the engine words say "strength N of 3"');
    await answer(p, `document.querySelector('article.pt-card')`, 'partly', 1);
    ok(/The engine said: strength \d of 5, confidence/.test(await E(`return document.querySelector('article.pt-card .rv-done').textContent;`)), 'patterns: a pattern card is reviewed, with its level and confidence in the engine words');
    const total = await E(`return Number(document.querySelector('.rv-start').textContent.match(/\\/(\\d+)/)[1]);`);
    await E(`document.querySelector('.rv-start').click();`); await p.sleep(800);
    ok(total > await E(`return document.querySelectorAll('article.flag').length;`) && new RegExp(`Item \\d+ of ${total}\\b`).test(await E(`return document.querySelector('.rvq-pos').textContent;`)), 'queue: flags, patterns and hints are all in the queue, and it matches the count on the button');
    await p.key('Escape');
    ok(p.logs.length === 0, `hints and patterns: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();

    // an answer given while the AI still reads stays after it finishes
    const q = await chrome.page();
    await results(q, '&dur=9', 'ollama');
    const F = (b) => q.eval(b);
    await F(`document.querySelector('article.flag').focus();`);
    await q.key('1');
    await F(`const c = document.querySelector('article.flag'); c.querySelectorAll('.rv-chip')[0].click(); c.querySelector('.rv-consent input[type=checkbox]')?.click(); [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click();`); await q.sleep(800);
    const key = await F(`return document.querySelector('article.flag .rv').dataset.rv;`);
    for (let i = 0; i < 40 && await F(`return !!document.querySelector('.live-banner');`); i++) await q.sleep(500);
    await q.sleep(800);
    ok(await F(`return document.querySelectorAll('article.flag .rv[data-rv="${key}"] .rv-done').length === 1 && /^Review1\\//.test(document.querySelector('.rv-start').textContent);`), 'AI: an answer given on the quick results is still there when the AI has finished');
    await q.close();
  }

  // ---------- the edge cases
  {
    let p = await chrome.page();
    let E = (b) => p.eval(b);
    await results(p, '&reviewsoff=1');
    ok(await E(`return document.getElementById('btn-teach').hidden === true && !document.querySelector('.rv') && !document.querySelector('.rv-start');`), 'older server: no review button, no controls');
    await p.close();

    p = await chrome.page(); E = (b) => p.eval(b);
    await results(p, '&reviewfail=1');
    await E(`const c = document.querySelector('article.flag'); c.querySelector('.rv-open-btn').click(); c.querySelector('.rv-v[data-v="right"] input').click(); c.querySelectorAll('.rv-chip')[0].click(); [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click();`); await p.sleep(900);
    ok(await E(`const c = document.querySelector('article.flag'); return c.querySelector('.rv-note').textContent.length > 10 && !c.querySelector('.rv-done') && !!c.querySelector('.rv-panel');`), 'failed save: it says so, nothing shows as saved, and the person can try again');
    await p.close();

    p = await chrome.page(); E = (b) => p.eval(b);
    await results(p, '&dur=30', 'ollama');
    await E(`[...document.querySelectorAll('button')].find((b) => b.textContent.includes('Stop and keep these results')).click();`); await p.sleep(800);
    await answer(p, `document.querySelector('article.flag')`, 'right', 0, true);
    ok(/not kept|only on this page|gone/i.test(await E(`return document.querySelector('article.flag .rv-done')?.textContent || '';`)), 'stopped run: the answer stays on the page and says it is not kept');
    await p.close();

    p = await chrome.page(); E = (b) => p.eval(b);
    await results(p);
    await E(`document.querySelector('.chat-launcher').click();`); await p.sleep(500);
    ok(await E(`const c = [...document.querySelectorAll('.chat-chip')].map((x) => x.textContent); return c.includes('How do I review?') && c.length === 4;`), 'chat: the results stage has the extra idea "How do I review?"');
    await E(`[...document.querySelectorAll('.chat-chip')].find((c) => c.textContent === 'How do I review?').click();`); await p.sleep(600);
    ok(await E(`const t = [...document.querySelectorAll('.msg.bot')].pop().textContent; return /Review this/.test(t) && /never type any text/.test(t);`), 'chat: it explains the review in plain words (no model, no cloud tick needed)');
    await E(`const sb = [...document.querySelectorAll('.chat-status .btn')].find((b) => b.textContent.includes('simple answers')); if (sb) sb.click();`); await p.sleep(300);
    await E(`const i = document.querySelector('.chat-input'); i.value = 'where do I review the patterns?'; i.dispatchEvent(new Event('input')); document.querySelector('.chat-form').dispatchEvent(new Event('submit', { cancelable: true }));`); await p.sleep(700);
    ok(await E(`const t = [...document.querySelectorAll('.msg.bot')].pop().textContent; return /Review this/.test(t) && /Review and teaching/.test(t);`), 'chat: a typed question about reviewing gets the same fixed text');
    await p.close();
  }

  // ---------- a phone, light and dark
  {
    const p = await chrome.page({ width: 375, height: 812, touch: true });
    const E = (b) => p.eval(b);
    await results(p, '&reviews=60');
    const side = `const e = document.scrollingElement; return e.scrollWidth <= window.innerWidth + 1;`;
    ok(await E(side), 'phone: the results do not scroll sideways');
    await E(`const c = document.querySelector('article.flag'); c.querySelector('.rv-open-btn').click(); c.querySelector('.rv-v[data-v="partly"] input').click();`); await p.sleep(250);
    ok(await E(side) && await E(`return [...document.querySelectorAll('article.flag .rv-v')].every((l) => l.getBoundingClientRect().height >= 44) && getComputedStyle(document.querySelector('article.flag .rv-key')).display === 'none';`), 'phone: an open control fits, the answers are at least 44 px high and the key hints are hidden');
    await E(`document.querySelector('.rv-start').click();`); await p.sleep(700);
    ok(await E(`const q = document.querySelector('.rvq'); const f = document.querySelector('.rvq-foot').getBoundingClientRect(); return q.scrollWidth <= q.clientWidth + 1 && f.bottom <= window.innerHeight + 1;`), 'phone: the queue fits and its foot stays in view');
    await p.key('Escape'); await p.sleep(300);
    await E(`document.getElementById('btn-teach').click();`); await p.sleep(1100);
    await E(`document.querySelector('.rva-how').open = true;`); await p.sleep(200);
    ok(await E(`const s = document.querySelector('.rva-scroll'); const wide = [...s.querySelectorAll('*')].filter((e) => (e.checkVisibility ? e.checkVisibility({ contentVisibilityAuto: true }) : true) && e.tagName !== 'CODE' && e.getBoundingClientRect().right > window.innerWidth + 1); return s.scrollWidth <= s.clientWidth + 1 && wide.length === 0;`), 'phone: the teaching page fits, with the how-to open');
    await p.close();

    const d = await chrome.page({ dark: true, reduced: true });
    const D = (b) => d.eval(b);
    await results(d, '&reviews=40&consent=1');
    await D(`document.querySelector('article.flag').querySelector('.rv-open-btn').click();`);
    await answer(d, `document.querySelector('article.flag')`, 'wrong', 0);
    // the contrast of the words on the answer, as the browser draws them (WCAG, 4.5 and over)
    const contrast = await D(`
      const rgb = (s) => { const m = s.match(/[\\d.]+/g).map(Number); return { r: m[0], g: m[1], b: m[2], a: m.length > 3 ? m[3] : 1 }; };
      const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
      const back = (el) => { for (let e = el; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.a > 0.95) return c; } return rgb('rgb(35,26,20)'); };
      const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
      const at = (sel) => { const e = document.querySelector(sel); return +ratio(rgb(getComputedStyle(e).color), back(e)).toFixed(1); };
      return { scheme: getComputedStyle(document.documentElement).colorScheme, badge: at('article.flag .rv-badge'), reasons: at('article.flag .rv-reasons'), reveal: at('article.flag .rv-reveal'), kept: at('article.flag .rv-kept'), still: getComputedStyle(document.querySelector('article.flag .rv-reveal')).animationName };`);
    ok(contrast.scheme === 'dark' && contrast.badge >= 4.5 && contrast.reasons >= 4.5 && contrast.reveal >= 4.5 && contrast.kept >= 4.5, `dark: the words on a saved answer are readable (${JSON.stringify(contrast)})`);
    ok(contrast.still === 'none', 'reduced motion: the reveal does not move');
    await D(`document.getElementById('btn-teach').click();`); await d.sleep(1100);
    const adm = await D(`
      const rgb = (s) => { const m = s.match(/[\\d.]+/g).map(Number); return { r: m[0], g: m[1], b: m[2], a: m.length > 3 ? m[3] : 1 }; };
      const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
      const back = (el) => { for (let e = el; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.a > 0.95) return c; } return rgb('rgb(35,26,20)'); };
      const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
      return [...document.querySelectorAll('.rva-text, .rva-card h3, .rva-tile .v, .rva-caution-line, .rva-r-label')].map((e) => ratio(rgb(getComputedStyle(e).color), back(e)));`);
    ok(adm.length > 5 && adm.every((x) => x >= 4.5), `dark: the text on the teaching page is readable (lowest ${Math.min(...adm).toFixed(1)})`);
    await d.close();
  }
} catch (e) {
  bad++; console.log('FAIL the test stopped:', e.message);
} finally { await chrome.close(); }
console.log(bad ? `${bad} of ${count} page checks failed` : `ok: ${count} page checks passed (review in a real browser)`);
process.exit(bad ? 1 : 0);
