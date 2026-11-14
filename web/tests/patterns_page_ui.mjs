// Tries the Pre-toxic Patterns pages in a real Chrome (headless) with the fake backend:
//   - the menu: Pre-toxic Patterns is above Escalation
//   - a page of boxes (one for each question that was asked: the boxes of the Results page)
//   - "View details" opens that box on a page of its own, with an arrow back (and the browser's Back button does the same)
//   - the notes with no analysis, "See the flags", 320 px with a finger
// Run: node web/tests/patterns_page_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb();
const chrome = await launch();
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 900, folds: true, ...size }); await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); await p.sleep(500); return p; };
const RUN = `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  await sleep(500); return 1;`;
const PAGE = `return { step: document.documentElement.dataset.step, hash: location.hash, h1: (document.querySelector('main h1') || {}).textContent, text: document.querySelector('main').innerText, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent };`;
try {
  {
    const p = await open();
    ok(await p.eval(`return [...document.querySelectorAll('.area-bar > li > button')].map((b) => b.textContent.trim()).slice(0, 7).join() === 'Workplace,Home,Analytics,Results,Pre-toxic Patterns,Escalation,Empathy';`), 'the menu lists Pre-toxic Patterns right above Escalation');
    await p.eval(`${SLEEP} location.hash = '#patterns'; await sleep(500); return 1;`);
    const r = await p.eval(PAGE);
    ok(r.step === 'patterns' && r.h1 === 'Pre-toxic Patterns' && r.area === 'Pre-toxic Patterns' && /There is no analysis in this visit yet/.test(r.text), 'with no analysis the page says so and offers to start one', r);
    await p.eval(`${SLEEP} location.hash = '#pattern'; await sleep(500); return 1;`);
    ok((await p.eval(PAGE)).step === 'pattern' && (await p.eval(PAGE)).h1 === 'Pre-toxic Patterns', 'the page of one pattern with nothing picked shows the boxes page (a reload does not break it)');
    ok(p.logs.length === 0, 'no error in the console (notes)', p.logs);
    await p.close();
  }
  {
    const p = await open();
    await p.eval(RUN); await p.eval(`${SLEEP} location.hash = '#patterns'; await sleep(600); return 1;`);
    const L = await p.eval(`const S = (await import('/js/state.js')).S, k = await import('/js/asked.js'); const want = k.askedOf(S.result).V.answers.map((a) => String(a.category_id));
      const cards = [...document.querySelectorAll('.pp-card')]; return { want, got: cards.map((c) => c.dataset.cat), views: cards.filter((c) => c.querySelector('.pp-view') && /View details/.test(c.querySelector('.pp-view').textContent)).length, small: cards.filter((c) => c.querySelector('.pp-view').getBoundingClientRect().height < 43.5).length,
        parts: cards.every((c) => c.querySelector('.pp-ico') && c.querySelector('.ans-cat') && c.querySelector('.pp-q') && c.querySelector('.pp-meta') && c.querySelector('.pp-conf')), panel: !!document.querySelector('.pp-panel'), on: document.querySelectorAll('.pp-card.on').length, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent, focus: [...document.querySelectorAll('.esc-page > p')].map((e) => e.textContent).join(' | ') };`);
    ok(L.got.length >= 4 && L.got.join() === L.want.join(), 'one box for each question that was asked, the same ones as on the Results page', L);
    ok(L.views === L.got.length && L.small === 0 && L.parts && L.area === 'Pre-toxic Patterns', 'every box has its icon, name, question, strength, how sure and a "View details" button of 44 px', L);
    ok(!L.panel && L.on === 0 && /Your focus: all categories\./.test(L.focus) && !/not about anyone as a person/.test(L.focus), 'no details panel beside the boxes, and the page says what the focus was', L);
    const pick = await p.eval(`const c = [...document.querySelectorAll('.pp-card')].find((x) => x.dataset.state === 'found') || document.querySelector('.pp-card'); const name = c.querySelector('.ans-cat').textContent; c.querySelector('.pp-view').click(); await new Promise((r) => setTimeout(r, 700)); return name;`);
    const D = await p.eval(`const k = document.querySelector('.pp-detail .pp-panel'); return { step: document.documentElement.dataset.step, hash: location.hash, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent, h3: k && k.querySelector('.pp-panel-head :is(h2,h3)') && k.querySelector('.pp-panel-head :is(h2,h3)').textContent, title: document.querySelector('main h1').textContent, back: document.querySelector('.pp-back') && document.querySelector('.pp-back').getAttribute('aria-label'), backH: document.querySelector('.pp-back') ? Math.round(document.querySelector('.pp-back').getBoundingClientRect().height) : 0, summary: k ? /Summary/.test(k.innerText) : false, cards: document.querySelectorAll('.pp-card').length, flagsBtn: k ? [...k.querySelectorAll('button')].some((b) => /^See the/.test(b.textContent.trim())) : false };`);
    ok(D.step === 'pattern' && D.hash === '#pattern' && D.h3 === pick && D.title === pick && D.summary && D.cards === 0 && D.area === 'Pre-toxic Patterns', 'a box opens its details on a page of its own (not beside the boxes), and the menu still marks Pre-toxic Patterns', { D, pick });
    ok(D.back === 'Back to Pre-toxic Patterns' && D.backH >= 43.5, 'the page has an arrow back, 44 px high, named for a screen reader', D);
    // "Show the flags" stays on the page: the flags of this question are drawn right there, and the button brings them into view
    const F = await p.eval(`const S = (await import('/js/state.js')).S, k = await import('/js/asked.js'); const a = k.askedOf(S.result).V.answers.find((x) => String(x.category_id) === S.askedCat); const want = k.flagsOf(k.askedOf(S.result).V.flags, a).length;
      const sec = document.getElementById('pp-flags'); const btn = [...document.querySelectorAll('.pp-detail .pp-panel button')].find((b) => /^Show the/.test(b.textContent.trim()));
      return { want, cards: sec ? sec.querySelectorAll('article.flag').length : -1, head: sec ? sec.querySelector('h2').textContent : '', btn: btn ? btn.textContent.trim() : null, review: sec ? sec.querySelectorAll('.rv, .rv-control, [data-review]').length : 0 };`);
    ok(F.cards === F.want && new RegExp(`\\(${F.want}\\)`).test(F.head), 'the flags of this question are drawn on the page itself, under the details', F);
    if (F.want > 0) {
      ok(/^Show the \d+ flags?$/.test(F.btn), 'the button says "Show the N flags"', F);
      await p.eval(`document.querySelector('.pp-detail .pp-panel button:not(.pp-back)'); [...document.querySelectorAll('.pp-detail .pp-panel button')].find((b) => /^Show the/.test(b.textContent.trim())).click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
      ok(await p.eval(`return document.documentElement.dataset.step === 'pattern' && document.activeElement && document.activeElement.id === 'pp-flags';`), 'it does not leave the page: the flags section takes the focus and comes into view');
    }
    // the Patterns Map of this question: a bar leads to that pattern on the Patterns Map, and a bar at the top leads back in one click
    const cat = await p.eval(`const S = (await import('/js/state.js')).S, k = await import('/js/asked.js'); const V = k.askedOf(S.result).V; const a = V.answers.find((x) => V.patterns.some((q) => (q.categories || []).map(String).includes(String(x.category_id)))); return a ? String(a.category_id) : null;`);
    ok(cat !== null, 'the sample result has a question with patterns on the map');
    await p.eval(`location.hash = '#patterns'; await new Promise((r) => setTimeout(r, 500)); document.querySelector('.pp-card[data-cat="${cat}"] .pp-view').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
    const M = await p.eval(`const S = (await import('/js/state.js')).S, k = await import('/js/asked.js'); const V = k.askedOf(S.result).V; const rel = V.patterns.filter((q) => (q.categories || []).map(String).includes('${cat}'));
      const sec = document.querySelector('.pp-map'); return { rel: rel.length, bars: sec ? sec.querySelectorAll('.pmap-bar').length : -1, go: !!(sec && sec.querySelector('[data-open-map]')), first: rel[0] && rel[0].id };`);
    ok(M.rel >= 1 && M.bars === M.rel && M.go, 'the page has "Patterns Map for this question": one bar for each pattern of the question, and a button that opens the map', M);
    const G = await p.eval(`const sec = document.querySelector('.pp-map'); const pics = [...sec.querySelectorAll('.pp-picture')]; const S = (await import('/js/state.js')).S, k = await import('/js/asked.js'); const V = k.askedOf(S.result).V; const rel = V.patterns.filter((q) => (q.categories || []).map(String).includes('${cat}'));
      const map = sec.querySelector('.pmap'), firstPic = pics[0]; const under = !!map && !!firstPic && (map.compareDocumentPosition(firstPic) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
      return { rel: rel.length, withSteps: rel.filter((q) => (q.mechanism?.steps || []).length || (q.mechanism?.generic_steps || []).length).length, pics: pics.length, names: pics.map((x) => x.querySelector('h3').textContent), want: rel.map((q) => q.name), svgs: sec.querySelectorAll('.pp-picture svg.dg').length, under, widest: Math.max(0, ...[...sec.querySelectorAll('.pp-picture svg.dg')].map((s) => Math.round(s.getBoundingClientRect().width))) , host: Math.round(sec.getBoundingClientRect().width) };`);
    ok(G.pics === G.withSteps && G.pics >= 1 && G.names.every((n) => G.want.includes(n)), 'under the map, each pattern of the question has its own pictures (named for the pattern)', G);
    ok(G.under && G.svgs >= G.pics && G.widest > 100 && G.widest <= G.host, 'the pictures are drawn, below the map, and fit the window', G);
    await p.eval(`document.querySelector('.pp-map .pmap-bar').click(); await new Promise((r) => setTimeout(r, 900)); return 1;`);
    const T = await p.eval(`const sel = [...document.querySelectorAll('.rtab-bar .tab[aria-selected="true"]')].map((t) => t.textContent.trim()); const el = document.activeElement; return { step: document.documentElement.dataset.step, sel, card: !!el && /^pattern-/.test(el.id), shown: !!el && el.offsetParent !== null, back: (document.querySelector('[data-back-patterns]') || {}).textContent, backH: document.querySelector('[data-back-patterns]') ? Math.round(document.querySelector('[data-back-patterns]').getBoundingClientRect().height) : 0 };`);
    ok(T.step === 'results' && T.sel.some((x) => /Patterns Map/.test(x)) && T.card && T.shown, 'a bar opens the Patterns Map at that exact pattern', T);
    ok(/^Back to Pre-toxic Patterns: /.test(T.back || '') && T.backH >= 43.5, 'a bar at the top says where the person came from, and its button is 44 px high', T);
    await p.eval(`document.querySelector('[data-back-patterns]').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
    let X = await p.eval(`return { step: document.documentElement.dataset.step, cat: (document.querySelector('.pp-detail .pp-panel-head :is(h2,h3)') || {}).textContent, bar: !!document.querySelector('[data-back-patterns]') };`);
    ok(X.step === 'pattern' && !!X.cat && !X.bar, 'one click on it goes back to the very page that was left, and the bar is gone', X);
    // leaving by the menu: no bar on the other pages (Home, Workplace ...), and the menu item leads back to the page that was left
    await p.eval(`document.querySelector('.area-bar [data-area=home]').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
    ok(await p.eval(`return document.documentElement.dataset.step === 'home' && !document.querySelector('[data-back-patterns], .back-bar');`), 'on Home there is no bar that leads back');
    await p.eval(`document.querySelector('.area-bar [data-area=workplace]').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
    ok(await p.eval(`return document.documentElement.dataset.step === 'workplace' && !document.querySelector('[data-back-patterns], .back-bar');`), 'on Workplace there is no bar that leads back');
    await p.eval(`document.querySelector('.area-bar [data-area=patterns]').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
    ok(await p.eval(`return document.documentElement.dataset.step === 'pattern' && !!document.querySelector('.pp-detail');`), 'the menu item Pre-toxic Patterns leads back to the page that was left');
    await p.eval(`document.querySelector('.pp-back').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
    let r = await p.eval(PAGE);
    ok(r.step === 'patterns' && r.h1 === 'Pre-toxic Patterns' && (await p.eval(`return document.querySelectorAll('.pp-card').length;`)) === L.got.length, 'the arrow goes back to the boxes', r);
    await p.eval(`document.querySelector('.pp-view').click(); await new Promise((r) => setTimeout(r, 500)); history.back(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
    r = await p.eval(PAGE);
    ok(r.step === 'patterns', "the browser's Back button goes back to the boxes too", r);
    ok(p.logs.length === 0, 'no error in the console (page)', p.logs);
    await p.close();
  }
  {
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN); await q.eval(`${SLEEP} location.hash = '#patterns'; await sleep(600); document.querySelector('.pp-view').click(); await sleep(700); return 1;`);
    for (const where of ['detail', 'list']) {
      if (where === 'list') await q.eval(`document.querySelector('.pp-back').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
      const s = await q.eval(`const small = [...document.querySelectorAll('main button, main summary')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => [e.textContent.trim().slice(0, 18), Math.round(e.getBoundingClientRect().height)]); return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, small };`);
      ok(s.sw <= s.iw && s.small.length === 0, `at 320 px (${where}) nothing sticks out sideways and the targets are big`, s);
    }
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} pattern page checks, ${bad} failed` : `ok: ${count} pattern page checks passed`);
process.exit(bad ? 1 : 0);
