// The Radar lower panel (People, Patterns, Toxic, Expand) keeps its layout: the tab bar never sits on a row, a person's quotes are never cut, the one-line summary is never shortened,
// and Expand opens a panel that fits the screen. Run: NODE_PATH=$(npm root -g) node hermit-app/checks/radar_panel_check.js
const { chromium } = require('playwright'); const path = require('path');
const FILE = 'file://' + path.resolve(__dirname, '..', 'index.html');
const out = []; const ok = (n, c, x) => out.push({ name: n, ok: !!c, error: c ? undefined : String(x || '') });
const PANE = { ppl: '#rdppl', pat: '#rdpatw', tox: '#rdtoxw' }, TABNAME = { ppl: 'People', pat: 'Patterns', tox: 'Toxic' };
// Opened from a file, the page's own calls to /api/... (the members list, the licence) cannot work and each logs a console error. Those lines say nothing about the layout, so only they are skipped.
const fileApi = m => /file:\/\/\/api\//.test(m.text() + ' ' + ((m.location() || {}).url || ''));
(async () => {
  const b = await chromium.launch(); const errs = [];
  async function open(w, h, look) {
    const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: w < 500 });
    await c.addInitScript((look) => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.look', look === 'light' ? 'plain' : 'gold'); } catch (e) { } }, look);
    const p = await c.newPage(); p.on('pageerror', e => errs.push(w + ' ' + e.message)); p.on('console', m => { if (m.type() === 'error' && !fileApi(m)) errs.push('console: ' + m.text()); });
    await p.goto(FILE); await p.waitForSelector('#rdsvg circle', { timeout: 15000 }); await p.waitForTimeout(900);
    // stop the playback and go to the end of the demo chat, where every person has their marks
    await p.evaluate(() => { const b = document.getElementById('rdplay'); if (b && /pause/i.test(b.textContent)) b.click(); const s = document.getElementById('rdscr'); s.value = s.max; s.dispatchEvent(new Event('input', { bubbles: true })); });
    await p.waitForTimeout(500); p._ctx = c; return p;
  }
  for (const [w, h] of [[1280, 900], [390, 844]]) for (const look of ['light', 'dark']) {
    const p = await open(w, h, look), tag = w + ' px, ' + look + ': ';
    for (const t of ['ppl', 'pat', 'tox']) {
      await p.click('#rdtabs .chip[data-t="' + t + '"]'); await p.waitForTimeout(250);
      const r = await p.evaluate(([pane]) => {
        const tabs = document.getElementById('rdtabs').getBoundingClientRect(), card = document.getElementById('rdlow').closest('.chart').getBoundingClientRect();
        const el = document.querySelector(pane), first = el.querySelector('.rdph, .pcrow, p'), fr = first && first.getBoundingClientRect();
        return { gap: fr ? fr.top - tabs.bottom : null, inCard: tabs.left >= card.left - 1 && tabs.right <= card.right + 1 && tabs.top >= card.top - 1, side: document.documentElement.scrollWidth > innerWidth + 1,
          cutQuotes: [...el.querySelectorAll('.rdqs')].filter(q => q.scrollHeight > q.clientHeight + 1).length, cutSummary: [...el.querySelectorAll('.rdph>span:first-child')].filter(s => s.scrollWidth > s.clientWidth + 1).length };
      }, [PANE[t]]);
      ok(tag + TABNAME[t] + ': the tab bar sits above the first row, with room to spare', r.gap !== null && r.gap >= 4, JSON.stringify(r));
      ok(tag + TABNAME[t] + ': the tab bar stays inside the card, and the page has no sideways scroll', r.inCard && !r.side, JSON.stringify(r));
      if (t === 'ppl') { ok(tag + 'People: every quote of every person shows in full (no inner scroller)', r.cutQuotes === 0, JSON.stringify(r)); ok(tag + 'People: the one-line summary of each person is not shortened', r.cutSummary === 0, JSON.stringify(r)); }
    }
    await p.click('#rdtabs .chip[data-t="ppl"]'); await p.click('#rdfsb'); await p.waitForTimeout(300);
    const e = await p.evaluate(() => { const low = document.getElementById('rdlow'), r = low.getBoundingClientRect(), tabs = document.getElementById('rdtabs').getBoundingClientRect(), list = document.getElementById('rdppl').getBoundingClientRect(), close = document.getElementById('rdfsb').getBoundingClientRect();
      return { fixed: getComputedStyle(low).position === 'fixed', fits: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, tabsIn: tabs.top >= r.top && tabs.bottom <= r.bottom, listBelow: list.top >= tabs.bottom - 1 && list.bottom <= r.bottom + 1, closeIn: close.left >= r.left && close.right <= r.right + 1 && close.bottom <= r.bottom }; });
    ok(tag + 'Expand: the panel is fixed to the screen and fits it', e.fixed && e.fits, JSON.stringify(e));
    ok(tag + 'Expand: the tabs, the list and the Close button are all inside the panel, the list under the tabs', e.tabsIn && e.listBelow && e.closeIn, JSON.stringify(e));
    await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    ok(tag + 'Expand: Esc closes it', await p.evaluate(() => !document.getElementById('rdlow').classList.contains('rdfs')));
    await p._ctx.close();
  }
  ok('no page or console errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await b.close();
  const failed = out.filter(s => !s.ok);
  console.log(JSON.stringify({ steps: out.length, failed: failed.length, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.log(JSON.stringify({ steps: out.length, failed: 1, failures: [{ name: 'crash', error: e.message }] })); process.exit(2); });
