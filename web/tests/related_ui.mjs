// "See in Escalation / Conflict / High Risk" on the patterns of the Patterns Map (the demo result, fake backend with &demo=1): a button only where there is something in the same messages, and a way back.
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';
if (!findChrome()) { if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose'); process.exit(0); } console.log('FAIL: Chrome was not found'); process.exit(1); }
let bad = 0, count = 0;
const ok = (c, m, x) => { count++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb(); const chrome = await launch();
try {
  const p = await chrome.page({ width: 1280, height: 900, folds: true });
  await p.goto(`${web.url}&dur=2&home=1&demo=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1&demo=1`); await p.sleep(900);
  const openMap = () => p.eval(`${SLEEP} location.hash = '#results'; await sleep(900); [...document.querySelectorAll('.tab')].find((t) => t.textContent.trim() === 'Patterns Map').click(); await sleep(700); return 1;`);
  await openMap();
  const A = await p.eval(`const cards = [...document.querySelectorAll('.pt-card')]; return { cards: cards.length, withAny: cards.filter((c) => c.querySelector('[data-related]')).length, kinds: [...new Set([...document.querySelectorAll('[data-related]')].map((b) => b.dataset.related))].sort(), labels: [...new Set([...document.querySelectorAll('[data-related]')].map((b) => b.textContent.trim()))].sort() };`);
  ok(A.cards >= 1 && A.withAny >= 1, 'patterns with something in the same messages have related buttons', A);
  const none = await p.eval(`const { relatedLinks } = await import('/js/related.js'); const { S } = await import('/js/state.js'); const x = relatedLinks(S.result, { mechanism: { steps: [{ n: 99999 }] } }); const y = relatedLinks(S.result, { mechanism: { steps: [] } }); return [x.conflict, x.escalation, x.safety, y.conflict, y.escalation, y.safety];`);
  ok(none.every((v) => !v), 'a pattern with no message in common with a page gets no button for it', none);
  ok(A.kinds.includes('escalation') && A.labels.every((l) => /^See in (Escalation|Conflict|High Risk)$/.test(l)), 'the buttons are named See in Escalation, See in Conflict, See in High Risk', A.labels);
  for (const kind of A.kinds) {
    await openMap();
    const pid = await p.eval(`const b = document.querySelector('[data-related=${kind}]'); const id = b.closest('.pt-card').id; b.click(); await new Promise((r) => setTimeout(r, 1200)); return id;`);
    const r = await p.eval(`return { step: document.documentElement.dataset.step, back: [...document.querySelectorAll('[data-related-back]')].map((b) => b.textContent.trim()) };`);
    ok(r.step === kind && r.back.length === 1 && /Back to Patterns Map/.test(r.back[0]), `See in ${kind} opens that page with a way back`, r);
    await p.eval(`document.querySelector('[data-related-back]').click(); await new Promise((r) => setTimeout(r, 1200)); return 1;`);
    const b = await p.eval(`return { step: document.documentElement.dataset.step, tab: (document.querySelector('.tab[aria-selected=true]') || {}).textContent, card: !!document.getElementById('${pid}') };`);
    ok(b.step === 'results' && /Patterns Map/.test(b.tab || '') && b.card, `Back from ${kind} returns to the Patterns Map`, b);
  }
  await p.eval(`document.querySelector('.area-bar [data-area=conflict]').click(); await new Promise((r) => setTimeout(r, 800)); return 1;`);
  ok(!(await p.eval(`return !!document.querySelector('[data-related-back]');`)), 'the back button is gone when the page is opened from the menu');
  ok(p.logs.length === 0, 'no error in the console', p.logs);
  await p.close();
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} related checks, ${bad} failed` : `ok: ${count} related checks passed`);
process.exit(bad ? 1 : 0);
