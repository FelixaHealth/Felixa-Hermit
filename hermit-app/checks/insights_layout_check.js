// The Insights page keeps its layout: a column of cards no wider than 1200 px with the page title on its left edge, text in lines that are easy to read, no sideways scroll,
// four level tiles with the current level marked, strength bands that match their numbers, sections that fold and open, and a page that holds up when the result is calm, has no
// big picture, has very long names, or is missing. Run: NODE_PATH=$(npm root -g) node hermit-app/checks/insights_layout_check.js
const { chromium } = require('playwright'); const path = require('path');
const FILE = 'file://' + path.resolve(__dirname, '..', 'index.html');
const out = []; const ok = (n, c, x) => out.push({ name: n, ok: !!c, error: c ? undefined : String(x || '') });
const HEADINGS = ['What we noticed', 'At each level of the meter', 'Flags by kind of behaviour', 'Limits of this reading', 'Ways to reduce conflict and escalation', 'For each pre-toxic behaviour'];
// Opened from a file, the page's own calls to /api/... (the members list, the licence) cannot work and each logs a console error. Those lines say nothing about the layout, so only they are skipped.
const fileApi = m => /file:\/\/\/api\//.test(m.text() + ' ' + ((m.location() || {}).url || ''));
(async () => {
  const b = await chromium.launch(); const errs = [];
  async function open(w, h, look) {
    const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: w < 500 });
    await c.addInitScript((look) => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.look', look === 'light' ? 'plain' : 'gold'); } catch (e) { } }, look);
    const p = await c.newPage(); p.on('pageerror', e => errs.push(w + ' ' + e.message)); p.on('console', m => { if (m.type() === 'error' && !fileApi(m)) errs.push('console: ' + m.text()); });
    await p.goto(FILE); await p.waitForSelector('#rdsvg circle', { timeout: 15000 }); await p.waitForTimeout(700);
    await p.evaluate(() => document.querySelector('.nv[data-s="insights"]').click()); await p.waitForTimeout(700);
    p._ctx = c; return p;
  }
  // what sticks out of the column of cards, and whether the page scrolls sideways
  const fit = () => { const pane = document.getElementById('pn-insights'), pr = pane.getBoundingClientRect();
    return { side: document.documentElement.scrollWidth > innerWidth + 1, paneW: Math.round(pr.width), out: [...pane.querySelectorAll('*')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.right > pr.right + 1.5 || r.left < pr.left - 1.5); }).length }; };
  const shown = (p, sel) => p.evaluate((sel) => { const e = document.querySelector(sel); return !!e && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().height > 0; }, sel);

  for (const [w, h] of [[1905, 1168], [1280, 900], [768, 1024], [390, 844]]) for (const look of ['light', 'dark']) {
    const p = await open(w, h, look), tag = w + ' px, ' + look + ': ';
    const r = await p.evaluate((HEADINGS) => {
      const pane = document.getElementById('pn-insights'), pr = pane.getBoundingClientRect(), title = document.querySelector('#results>.top h1').getBoundingClientRect();
      const heads = [...pane.querySelectorAll('h3')].filter(e => e.getBoundingClientRect().height > 0).map(e => e.textContent.trim());
      const tiles = [...pane.querySelectorAll('.in-lv')], cur = tiles.filter(t => t.getAttribute('aria-current') === 'true');
      const fams = [...pane.querySelectorAll('.in-fam')].map(f => { const s = f.querySelector('.in-fam-s'); return s ? { on: s.querySelectorAll('.meter-bands i.on').length, said: +(s.querySelector('b') || {}).textContent } : null; }).filter(Boolean);
      const wide = [...pane.querySelectorAll('#in-big p, #in-noticed>li')].map(e => Math.round(e.getBoundingClientRect().width));
      return { side: document.documentElement.scrollWidth > innerWidth + 1, paneW: Math.round(pr.width), titleOff: Math.round(Math.abs(title.left - pr.left)), out: [...pane.querySelectorAll('*')].filter(e => { const q = e.getBoundingClientRect(); return q.width > 0 && (q.right > pr.right + 1.5 || q.left < pr.left - 1.5); }).length,
        widest: Math.max(0, ...wide), tiles: tiles.length, cur: cur.length, curText: cur[0] ? cur[0].textContent : '', level: PTB.res.summary.sensitivity.level, fams: fams.length, famsBad: fams.filter(f => f.on !== f.said).length,
        missing: HEADINGS.filter(t => !heads.some(x => x.startsWith(t))), tips: pane.querySelectorAll('.st-general>li').length, found: pane.querySelectorAll('.st-card.found').length, bareLists: [...pane.querySelectorAll('ul')].filter(u => u.getAttribute('role') !== 'list').length };
    }, HEADINGS);
    ok(tag + 'no sideways scroll, and nothing sticks out of the column of cards', !r.side && r.out === 0, JSON.stringify(r));
    ok(tag + 'the column is at most 1200 px wide, and the page title starts on its left edge', r.paneW <= 1201 && r.titleOff <= 1, JSON.stringify(r));
    ok(tag + 'the big picture and the notes are not stretched across the screen (no line box wider than 1000 px)', r.widest > 0 && r.widest <= 1000, JSON.stringify(r));
    ok(tag + 'the four levels are tiles, and the level of this chat is the one marked as current', r.tiles === 4 && r.cur === 1 && r.curText.includes('Level ' + r.level), JSON.stringify(r));
    ok(tag + 'the strength bands of each kind of behaviour match the number beside them', r.fams > 0 && r.famsBad === 0, JSON.stringify(r));
    ok(tag + 'every heading of the page shows: ' + HEADINGS.length + ' of ' + HEADINGS.length, r.missing.length === 0, JSON.stringify(r.missing));
    ok(tag + 'eight ways to reduce conflict, and a card for each behaviour found in the chat', r.tips === 8 && r.found > 0, JSON.stringify(r));
    ok(tag + 'every list keeps its list role (the list marker style is removed)', r.bareLists === 0, JSON.stringify(r));
    await p._ctx.close();
  }

  // sections fold and open, and "The other behaviours" opens with its cards
  for (const [w, h, look] of [[1280, 900, 'light'], [390, 844, 'dark']]) {
    const p = await open(w, h, look), tag = w + ' px, ' + look + ': ', probes = ['#in-big', '#pn-insights .in-cols', '#pn-insights .in-ways', '#pn-insights .st-cards'];
    const all = async () => (await Promise.all(probes.map(s => shown(p, s)))); const btn = p.locator('#pn-insights .fold-btn').first();
    const before = await all(); await btn.click(); await p.waitForTimeout(350); const folded = await all(), ex1 = await btn.getAttribute('aria-expanded'); await btn.click(); await p.waitForTimeout(350); const back = await all(), ex2 = await btn.getAttribute('aria-expanded');
    ok(tag + 'Hints folds away every card and opens them again', before.every(Boolean) && folded.every(v => !v) && ex1 === 'false' && back.every(Boolean) && ex2 === 'true', JSON.stringify({ before, folded, back, ex1, ex2 }));
    const sum = p.locator('#pn-insights .st-more > summary'); await sum.scrollIntoViewIfNeeded(); await sum.click(); await p.waitForTimeout(300);
    const d = await p.evaluate(() => { const x = document.querySelector('#pn-insights .st-more'), cards = [...x.querySelectorAll('.st-card')]; return { open: x.open, cards: cards.length, shown: cards.filter(c => c.getBoundingClientRect().height > 0).length, side: document.documentElement.scrollWidth > innerWidth + 1 }; });
    ok(tag + 'The other behaviours opens with all of its cards in view, without a sideways scroll', d.open && d.cards > 0 && d.shown === d.cards && !d.side, JSON.stringify(d));
    await sum.click(); await p.waitForTimeout(200);
    ok(tag + 'The other behaviours closes again', await p.evaluate(() => !document.querySelector('#pn-insights .st-more').open));
    await p._ctx.close();
  }

  // a calm chat, a result with no big picture, very long names, and no result at all
  for (const [w, h, look] of [[1280, 900, 'light'], [390, 844, 'dark']]) {
    const p = await open(w, h, look), tag = w + ' px, ' + look + ': ';
    await p.evaluate(() => { window.__orig = JSON.parse(JSON.stringify(PTB.res)); });
    const run = async (mutate) => { await p.evaluate(mutate); await p.evaluate(() => document.dispatchEvent(new Event('ptb-result'))); await p.waitForTimeout(350); };
    const tiles = () => p.evaluate(() => { const t = [...document.querySelectorAll('#pn-insights .in-lv')]; return { n: t.length, cur: t.filter(x => x.getAttribute('aria-current') === 'true').length }; });
    await run(() => { const r = JSON.parse(JSON.stringify(window.__orig)); r.flags = []; r.patterns = []; r.families = []; r.summary.notes = []; r.level_counts.forEach(l => { l.flags = 0; l.patterns = 0; l.hints = 0; }); r.big_picture = { headline: 'A calm chat', paragraph: 'No flag reached this level.', what_to_check: [] }; r.tracks = []; PTB.res = r; });
    let f = await p.evaluate(fit), t = await tiles();
    ok(tag + 'a calm chat: the big picture and the four tiles stay, and the cards with nothing to show are gone', await shown(p, '#in-big') && t.n === 4 && t.cur === 1 && !(await shown(p, '#in-fams-card')) && !(await shown(p, '#in-notes-card')) && !f.side && f.out === 0, JSON.stringify({ t, f }));
    await run(() => { const r = JSON.parse(JSON.stringify(window.__orig)); r.big_picture = null; PTB.res = r; });
    f = await p.evaluate(fit); t = await tiles();
    ok(tag + 'no big picture: the headline box is gone and the rest of the page stays', !(await shown(p, '#in-big')) && await shown(p, '#in-noticed') && t.n === 4 && !f.side && f.out === 0, JSON.stringify({ t, f }));
    await run(() => { const r = JSON.parse(JSON.stringify(window.__orig)); r.families = [{ id: 'X', name: 'A very long name for a kind of behaviour that goes on and on without any break to see how the row wraps in a narrow card', count: 12, max_level: 5 }, { id: 'Y', name: 'Averyveryveryveryveryveryveryveryveryveryveryveryveryverylongwordwithoutspaces', count: 1, max_level: 1 }].concat(r.families); r.big_picture.headline = 'P A and P B and P C keep going back and forth about who owes whom, then turn on each other in a way that grows with every message that follows it'; PTB.res = r; });
    f = await p.evaluate(fit);
    ok(tag + 'very long names wrap inside their cards (nothing sticks out, no sideways scroll)', !f.side && f.out === 0, JSON.stringify(f));
    await run(() => { PTB.res = null; });
    ok(tag + 'no result yet: the page still shows its notes and the ways to reduce conflict', await p.evaluate(() => document.querySelectorAll('#in-noticed>li').length >= 1 && document.querySelectorAll('#pn-insights .st-general>li').length === 8));
    await p._ctx.close();
  }
  ok('no page or console errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await b.close();
  const failed = out.filter(s => !s.ok);
  console.log(JSON.stringify({ steps: out.length, failed: failed.length, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.log(JSON.stringify({ steps: out.length, failed: 1, failures: [{ name: 'crash', error: e.message }] })); process.exit(2); });
