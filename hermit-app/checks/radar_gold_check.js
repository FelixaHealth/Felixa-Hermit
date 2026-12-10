// The Radar page is gold, shiny and pale on black. Run: NODE_PATH=$(npm root -g) node hermit-app/checks/radar_gold_check.js
const { chromium } = require('playwright'); const path = require('path');
const FILE = 'file://' + path.resolve(__dirname, '..', 'index.html');
const out = []; const ok = (n, c, x) => out.push({ name: n, ok: !!c, error: c ? undefined : String(x || '') });
const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const rgb = s => { const m = String(s).match(/rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)/); return m ? [+m[1], +m[2], +m[3]] : null; };
const OLD = /#5ef6ff|#3ddc84|#2bb7c9|#3dffa0|#4ff0ff|#06222b|#2bd4e8|#9ff0c0|#5ef0b4|#bfe7ee|#bff5dc|#eafff4|#9fb7bd|94,\s?246,\s?255|rgb\(94, 246, 255\)|rgb\(207, 239, 245\)|rgb\(159, 213, 222\)/i;
(async () => {
  const b = await chromium.launch(); const errs = [];
  async function open(w, h, look, bg) {
    const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: w < 500 });
    await c.addInitScript(([look, bg]) => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.look', look === 'light' ? 'plain' : 'gold'); if (bg) localStorage.setItem('felixa.rdbg', JSON.stringify({ s1: bg })); } catch (e) { } }, [look, bg]);
    const p = await c.newPage(); p.on('pageerror', e => errs.push(w + ' ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text()); });
    await p.goto(FILE); await p.waitForSelector('#rdsvg circle', { timeout: 15000 }); await p.waitForTimeout(1200); p._ctx = c; return p;
  }
  for (const look of ['dark', 'light']) {
    const p = await open(1280, 800, look);
    ok(look + ': the Radar renders (rings, labels, blips)', await p.evaluate(() => document.querySelectorAll('#rdsvg circle').length > 8 && document.querySelectorAll('#rdlabels text').length === 12 && document.querySelectorAll('#rdblips .rdb').length >= 1));
    ok(look + ': the default background is the black and gold one', (await p.evaluate(() => document.querySelector('#radar .chart').dataset.bg)) === 'gold');
    const html = await p.evaluate(() => document.getElementById('rdsvg').innerHTML);
    ok(look + ': none of the old cyan, green or teal values is left in the Radar drawing', !OLD.test(html), (html.match(OLD) || [''])[0]);
    const cs = await p.evaluate(() => { const g = id => getComputedStyle(document.querySelector(id)); const chip = document.querySelector('#radar .layt'); const sl = document.getElementById('rdscr');
      return { grid: g('#radar>.chart>#rdgrid').boxShadow + '|' + g('#radar>.chart>#rdgrid').backgroundImage, now: g('#rdnow').color, grp: g('#rdgrp').color, chip: getComputedStyle(chip).color + '|' + getComputedStyle(chip).borderColor + '|' + getComputedStyle(chip).backgroundImage, accent: getComputedStyle(sl).accentColor, sel: getComputedStyle(document.getElementById('rdspd')).borderColor + '|' + getComputedStyle(document.getElementById('rdspd')).color }; });
    ok(look + ': the controls, text and panel computed styles carry no old cyan', !OLD.test(JSON.stringify(cs)), JSON.stringify(cs).slice(0, 300));
    ok(look + ': the slider is gold', /rgb\(226, 182, 73\)/.test(cs.accent), cs.accent);
    // label contrast on the lightest part of the background
    const BGL = [0x24, 0x1a, 0x08];
    const cols = await p.evaluate(() => { const o = []; document.querySelectorAll('#rdlabels text').forEach(t => o.push(['label ' + t.textContent, getComputedStyle(t).fill])); document.querySelectorAll('#rdsvg text').forEach(t => { if (/^S\d$/.test(t.textContent)) o.push(['tick ' + t.textContent, getComputedStyle(t).fill]); }); o.push(['now', getComputedStyle(document.getElementById('rdnow')).color], ['group', getComputedStyle(document.getElementById('rdgrp')).color]); return o; });
    const bad = cols.filter(([n, c]) => { const v = rgb(c); return !v || ratio(v, BGL) < 4.5; });
    ok(look + ': every label and text on the black has contrast >= 4.5 (' + cols.length + ' texts)', bad.length === 0, JSON.stringify(bad.slice(0, 4)));
    const on = await p.evaluate(() => { const c = [...document.querySelectorAll('#radar .layt')].find(x => x.classList.contains('on') || x.getAttribute('aria-pressed') === 'true'); return c ? [getComputedStyle(c).color, getComputedStyle(c).backgroundImage] : null; });
    ok(look + ': a chip that is on is a gold metal fill with dark text (contrast >= 4.5 against the darkest gold)', on && /gradient/.test(on[1]) && ratio(rgb(on[0]), [0xB8, 0x86, 0x1E]) >= 4.5, JSON.stringify(on));
    await p._ctx.close();
  }
  // behaviour that must survive
  const p = await open(1280, 800, 'dark');
  ok('the slider still moves the time', await (async () => { await p.evaluate(() => { const b = document.getElementById('rdplay'); if (b && /pause/i.test(b.textContent)) b.click(); const s = document.getElementById('rdscr'); s.value = 100; s.dispatchEvent(new Event('input', { bubbles: true })); s.dispatchEvent(new Event('change', { bubbles: true })); }); await p.waitForTimeout(500); return /Message 100 of/.test(await p.textContent('#rdnow')); })());
  await p.click('#rdbgb'); await p.waitForSelector('.rdbgp'); const names = await p.$$eval('.rdbgp button', bs => bs.map(x => x.getAttribute('aria-label')));
  ok('the palette button lists the black and gold background first and the five others after it', names.length === 7 && names[0] === 'Black and gold', JSON.stringify(names));
  const seen = [];
  for (let i = 1; i < names.length; i++) { await p.click('.rdbgp button:nth-child(' + (i + 1) + ')'); await p.waitForTimeout(250); seen.push(await p.evaluate(() => document.querySelector('#radar .chart').dataset.bg)); await p.click('#rdbgb'); await p.waitForSelector('.rdbgp'); }
  ok('each palette changes the background', seen.length === 6 && new Set(seen).size === 6, JSON.stringify(seen));
  await p.click('.rdbgp button:nth-child(1)'); await p.waitForTimeout(250);
  ok('choosing black and gold again restores it, and it is stored', (await p.evaluate(() => document.querySelector('#radar .chart').dataset.bg)) === 'gold' && /gold/.test(await p.evaluate(() => localStorage.getItem('felixa.rdbg'))));
  await p._ctx.close();
  // the other palettes still draw with the gold chrome
  for (const k of ['space', 'midnight', 'nebula', 'ember', 'forest', 'graphite']) { const q = await open(1280, 800, 'dark', k); ok('palette ' + k + ': the Radar still draws with no errors', await q.evaluate(k2 => document.querySelector('#radar .chart').dataset.bg === k2 && document.querySelectorAll('#rdsvg circle').length > 8, k)); await q._ctx.close(); }
  for (const [w, h] of [[375, 812], [390, 844]]) { const q = await open(w, h, 'dark'); ok(w + ' px: no sideways scroll and the Radar fits', await q.evaluate(w2 => document.documentElement.scrollWidth <= w2 + 1 && document.getElementById('rdsvg').getBoundingClientRect().width <= w2, w)); await q._ctx.close(); }
  ok('no page or console errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await b.close();
  const failed = out.filter(s => !s.ok);
  console.log(JSON.stringify({ steps: out.length, failed: failed.length, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.log(JSON.stringify({ steps: out.length, failed: 1, failures: [{ name: 'crash', error: e.message }] })); process.exit(2); });
