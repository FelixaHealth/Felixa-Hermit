// Tries the Results page in a real Chrome (headless) with the fake backend: the sub tabs, the Sensitivity Meter with its "i", the icons at the top, About, and the run that stays on its progress page until it is finished.
// Run: node web/tests/results_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb();
const chrome = await launch();
try {
  const p = await chrome.page({ width: 1280, height: 900, folds: true });
  await p.goto(`${web.url}&dur=4&home=0`); await p.sleep(500);
  const steps = await p.eval(`return [...document.querySelectorAll('#stepper .step-label')].map((x) => x.textContent.trim()).join();`);
  ok(steps === 'Upload,Context,Focus,Engine,Review & run', 'Analytics has five steps and no Sensitivity step', steps);
  ok(await p.eval(`return [...document.querySelectorAll('.area-bar > li > button')].map((b) => b.textContent.trim()).filter(Boolean).join() === 'Workplace,Home,Analytics,Results,Review' || [...document.querySelectorAll('.area-bar > li > button')].map((b) => b.textContent.trim()).join().startsWith('Workplace,Home,Analytics,Results');`), 'the menu says Workplace, Home, Analytics, Results (and Review)');
  ok(await p.eval(`return document.getElementById('btn-download').disabled && document.getElementById('btn-print').disabled;`), 'before a result the Save and Print icons are off');
  await p.eval(`${SLEEP} [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900); location.hash = '#engine'; await sleep(400); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300); location.hash = '#review'; await sleep(500); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); await sleep(300); return 1;`);
  const during = await p.eval(`return { step: document.documentElement.dataset.step, area: document.documentElement.dataset.area, running: /Reading your chat/.test(document.querySelector('main').innerText) };`);
  ok(during.step === 'review' && during.area === 'new' && during.running, 'after Run the page stays in Analytics and shows the progress', during);
  await p.sleep(1500);
  const pct = await p.eval(`const r = document.querySelector('.pulse'); const m = document.querySelector('#stepper .step-mark, .area-bar .step-mark'); return { ring: !!r && !!r.querySelector('.pulse-ring'), pct: r ? r.querySelector('.pulse-pct').textContent : null, mark: m ? m.textContent.trim() : null };`);
  ok(pct.ring && /^\d+%$/.test(pct.pct) && (pct.mark === '' || pct.mark === null), 'the percent of the run is in the circle of "Reading the chat", and the mark at the side has no number', pct);
  await p.eval(`${SLEEP} for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250); return 1;`); await p.sleep(500);
  const done = await p.eval(`return { step: document.documentElement.dataset.step, tabs: [...document.querySelectorAll('.rtab-bar .tab')].map((t) => t.textContent).join(), setup: getComputedStyle(document.getElementById('setup')).display, dl: !document.getElementById('btn-download').disabled, pr: !document.getElementById('btn-print').disabled, head: !!document.querySelector('main .made-with, main .result-top, main .export-row') };`);
  ok(done.step === 'results' && /^Overview,Flags,Patterns Map,Insights/.test(done.tabs) && done.setup === 'none' && done.dl && done.pr && !done.head, 'when the run is finished Results opens with its sub tabs, no Your setup panel, the Save and Print icons on, and none of the old header lines', done);
  const meter = await p.eval(`const h = document.querySelector('.lens h2'); const i = document.querySelector('.lens .about-i'); return { title: h && h.textContent, i: !!i, label: i && i.getAttribute('aria-label') };`);
  ok(meter.title === 'Sensitivity Meter' && meter.i && /Sensitivity Meter/.test(meter.label), 'the meter is called Sensitivity Meter and has an "i" next to it', meter);
  ok(await p.eval(`const c = document.querySelector('.lens .lm-card'); return !!c && c.hidden && getComputedStyle(c).display === 'none';`), 'the explanation of the level is hidden at first');
  await p.eval(`const l = [...document.querySelectorAll('.lens .lm-label')][3]; l.dispatchEvent(new PointerEvent('pointerover', { bubbles: true })); return 1;`); await p.sleep(200);
  const tip = await p.eval(`const c = document.querySelector('.lens .lm-card'); const r = c.getBoundingClientRect(); return { shown: !c.hidden, text: c.textContent.replace(/\\s+/g, ' '), visible: r.width > 100 && r.height > 40 };`);
  ok(tip.shown && tip.visible && /Level 4 Very sensitive/.test(tip.text) && /Weak signs/.test(tip.text), 'hovering over a level shows its explanation under the meter (the one of that level, not of the chosen one)', tip);
  await p.eval(`document.querySelector('.lens .lm').dispatchEvent(new PointerEvent('pointerleave')); return 1;`); await p.sleep(150);
  ok(await p.eval(`return document.querySelector('.lens .lm-card').hidden;`), 'and it hides again when the pointer leaves');
  await p.eval(`document.querySelector('.lens .about-i').click(); return 1;`); await p.sleep(500);
  const about = await p.eval(`const d = document.getElementById('help-drawer'); const m = d && d.querySelector('[data-about=meter]'); return { open: !!d, h3: m && m.querySelector('h3').textContent, text: m && m.textContent, focus: !!m && document.activeElement === m };`);
  ok(about.open && about.h3 === 'Sensitivity Meter' && /does not measure the chat/.test(about.text) && /Level 1, Careful/.test(about.text) && about.focus, 'the "i" opens About at the Sensitivity Meter, with the description', about);
  await p.key('Escape'); await p.sleep(300);
  await p.eval(`[...document.querySelectorAll('.rtab-bar .tab')][1].click(); return 1;`);
  ok(await p.eval(`return !document.getElementById('rp-flags').hidden && document.getElementById('rp-overview').hidden && !!document.querySelector('#rp-flags article.flag');`), 'a click on the Flags tab shows the flags and hides the overview');
  ok(await p.eval(`const h = document.querySelector('#rp-insights .hints-block h2'); return !document.querySelector('#rp-flags .hints-block') && (!h || h.textContent === 'Hints from Felixa');`), 'the hints are on the Insights tab, called "Hints from Felixa", and not on the Flags tab');
  ok(await p.eval(`return !document.querySelector('#rp-flags input[type=search]') && !/^Search$/m.test(document.getElementById('rp-flags').innerText);`), 'the flags have no Search box');
  await p.eval(`document.querySelector('.lens-fold').click(); return 1;`); await p.sleep(200);
  ok(await p.eval(`const l = document.querySelector('.lens'); return l.classList.contains('lens-folded') && getComputedStyle(l.querySelector('.lens-body')).display === 'none' && document.querySelector('.lens-fold').getAttribute('aria-expanded') === 'false';`), 'the Sensitivity Meter card can be folded with its round button');
  await p.eval(`document.querySelector('.lens-fold').click(); return 1;`); await p.sleep(200);
  ok(await p.eval(`return !document.querySelector('.lens').classList.contains('lens-folded') && getComputedStyle(document.querySelector('.lens-body')).display !== 'none';`), 'and opened again (it starts open)');
  ok(p.logs.length === 0, 'no error in the console (Results)', p.logs);
  // Insights: the Hints (what we noticed, ways to reduce conflict and escalation, ways for each pre-toxic behaviour)
  await p.eval(`document.getElementById('rt-insights').click(); return 1;`); await p.sleep(300);
  const ST = await p.eval(`const b = document.querySelector('.st-block'); const cards = [...b.querySelectorAll('.st-card')]; return { h2: b.querySelector('h2').textContent, h3: [...b.querySelectorAll('h3')].map((e) => e.textContent), obs: b.querySelectorAll('.st-list:not(.st-general) > li').length, general: b.querySelectorAll('.st-general > li').length, cards: cards.length, tips: cards.every((c) => c.querySelectorAll('.st-list li').length === 3), found: b.querySelectorAll('.st-card.found').length, more: !!b.querySelector('details.st-more'), text: b.innerText, hints: !!document.querySelector('.hints-block'), over: document.documentElement.scrollWidth <= document.documentElement.clientWidth };`);
  ok(ST.h2 === 'Hints' && ST.h3.slice(0, 3).join('|') === 'What we noticed|Ways to reduce conflict and escalation|For each pre-toxic behaviour' && ST.obs >= 1 && ST.general === 8 && ST.cards === 12 && ST.tips && ST.more && ST.hints && ST.over && !/\b(proof|proven|diagnos|verdict|accuracy)\b/i.test(ST.text), 'Insights opens with Hints: what we noticed, eight ways to reduce conflict and escalation, and three ways for each of the 12 pre-toxic behaviours (the ones found first), above the hints of the AI', ST);

  await p.close();
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} results checks, ${bad} failed` : `ok: ${count} results checks passed`);
process.exit(bad ? 1 : 0);
