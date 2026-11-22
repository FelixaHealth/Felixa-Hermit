// The Predictions page in a real Chrome (headless) with the fake backend: four cards with ranges and folded reasons, honest test lines, weights, Compare, AI reasons, the About document.
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';
if (!findChrome()) { if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose'); process.exit(0); } console.log('FAIL: Chrome was not found'); process.exit(1); }
let bad = 0, count = 0;
const ok = (c, m, x) => { count++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb(); const chrome = await launch();
try {
  const p = await chrome.page({ width: 1280, height: 900, folds: true });
  await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); await p.sleep(500);
  await p.eval(`${SLEEP} location.hash = '#predictions'; await sleep(600); return 1;`);
  ok(await p.eval(`return /no analysis in this visit yet/.test(document.querySelector('main').innerText) && document.querySelector('main h1').textContent === 'Predictions';`), 'with no analysis the page says so');
  await p.eval(`${SLEEP}
    location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
    location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
    location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
    for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
    location.hash = '#predictions'; await sleep(1500); return 1;`);
  const A = await p.eval(`const q = (s) => [...document.querySelectorAll(s)]; return { step: document.documentElement.dataset.step, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent, cards: q('.pr-card').map((c) => c.dataset.card), big: q('.pr-big').map((e) => e.innerText.replace(/\\s+/g, ' ')), svgs: q('.pr-svg').length, pills: q('.pr-pill').map((e) => e.textContent), tests: q('.pr-test').map((e) => e.textContent), folded: q('.pr-card details').every((d) => !d.open), chips: q('.pr-chip').map((e) => e.textContent), text: document.querySelector('main').innerText, weights: q('.pr-wgrid input').length };`);
  ok(A.step === 'predictions' && /Predictions/.test(A.area || ''), 'the menu marks Predictions', A);
  ok(A.cards.join() === 'escalation,conflict,empathy,healthy' && A.svgs >= 3, 'four cards, each with its chart', A.cards);
  ok(A.big.filter((t) => /\d+% \(\d+% to \d+%\)/.test(t)).length >= 3, 'each forecast shows a chance with its range', A.big);
  ok(A.tests.every((t) => /Not tested|Tested/.test(t)) && A.tests.some((t) => /Not tested: needs about \d+ messages/.test(t)), 'a chat that is too short for a test says so', A.tests);
  ok(A.folded && A.weights === 5, 'the reasons are folded and the five weights can be changed');
  ok(!/\b(safe|guarantee|99%)\b/i.test(A.text) || /never means safe/i.test(A.text), 'no promise of safety or accuracy');
  const before = await p.eval(`return document.querySelector('[data-card=escalation] .pr-big').innerText;`);
  await p.eval(`const i = document.querySelector('.pr-wgrid input'); const w = i.closest('details'); w.open = true; i.value = '3'; i.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 600)); return 1;`);
  const after = await p.eval(`return { v: document.querySelector('[data-card=escalation] .pr-big').innerText, kept: document.querySelector('.pr-wgrid input').value };`);
  ok(after.kept === '3', 'a weight can be changed', after);
  await p.eval(`document.querySelector('.pr-weights .btn').click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
  ok(await p.eval(`return document.querySelector('.pr-wgrid input').value === '1';`), 'Reset the weights puts them back');
  await p.eval(`document.querySelector('[data-ai-reasons]').closest('details').open = true; return 1;`);
  await p.eval(`document.querySelector('[data-ai-reasons]').click(); await new Promise((r) => setTimeout(r, 1000)); return 1;`);
  ok(await p.eval(`return /reasons added/.test(document.querySelector('.pr-ai').innerText);`), 'the AI adds reasons');
  await p.eval(`document.querySelector('[data-card=escalation] details').open = true; return 1;`);
  ok(await p.eval(`return /message/.test(document.querySelector('[data-card=escalation] details').innerText) && /sharper/.test(document.querySelector('[data-card=escalation]').innerText);`), 'the AI reasons show in the card, with message numbers');
  await p.eval(`[...document.querySelectorAll('.pr-seg button')].find((b) => b.textContent === 'Compare').click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
  const C = await p.eval(`return { rows: document.querySelectorAll('.pr-table tbody tr').length, head: [...document.querySelectorAll('.pr-table thead th')].map((e) => e.textContent), cells: document.querySelectorAll('.pr-cell').length };`);
  ok(C.rows >= 1 && C.head.join() === 'Chat,Escalation,Conflict,Empathy,Healthy talk,Tested' && C.cells >= 4, 'Compare shows the chats of the organization in one table', C);
  await p.eval(`document.querySelector('.cf-info').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
  ok(await p.eval(`const t = document.querySelector('[data-about=predictive]'); return !!t && /Predictive analytics/.test(t.querySelector('h3').textContent) && t.querySelectorAll('details').length >= 5 && /99% accurate, and none is claimed/.test(t.innerText);`), 'the info button opens About at "Predictive analytics", folded in parts, with no accuracy claim');
  ok(p.logs.length === 0, 'no error in the console', p.logs);
  await p.close();
  const q = await chrome.page({ width: 320, height: 700, touch: true });
  await q.goto(`${web.url}&dur=2&home=1`); await q.eval(`localStorage.clear(); return 1;`); await q.goto(`${web.url}&dur=2&home=1`); await q.sleep(500);
  await q.eval(`${SLEEP}
    location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
    location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
    location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
    for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
    location.hash = '#predictions'; await sleep(1500); return 1;`);
  const s = await q.eval(`const small = [...document.querySelectorAll('main button, main summary, main label')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => [e.tagName, (e.textContent || '').trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]); return { sw: document.documentElement.scrollWidth, iw: innerWidth, small };`);
  ok(s.sw <= s.iw && s.small.length === 0, 'at 320 px nothing sticks out sideways and every control is 44 px high', s);
  await q.close();
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} prediction page checks, ${bad} failed` : `ok: ${count} prediction page checks passed`);
process.exit(bad ? 1 : 0);
