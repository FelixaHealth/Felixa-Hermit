// Tries the fourth wave of fixes of the page in a real Chrome (headless), with the fake backend (?mock=1). It serves the web folder itself on a free port of 127.0.0.1 and needs no other server.
//   PG-01  a finger drag on the sensitivity meter follows the finger (CDP touch events: the other suites only used the mouse); the same on the Results page; a second finger does not end it; an up-and-down finger is a scroll
//   PG-02  tapping or clicking a level label sets that level, also when big text puts the four labels two by two (320 to 768 px at 100 to 250 percent text), on the Sensitivity step and on Results
//   PG-03, PG-04, PG-05  nothing sticks out, is cut or lies on other text at 7 widths x 5 text sizes (the font-size setting of the browser) and at page zoom down to 320 CSS px, in 6 states of the page; the sticky columns stay under a taller header;
//                        the name boxes of the picture check have room; PTB_W4_OLD=<the web folder from before wave 3> also compares with that copy (the page may stick out in no state where that copy did not: the regression of wave 3)
//   PG-06  every button, and every list that opens under a card, has a name of its own that starts with its visible words      PG-07  the page says "ticked" only when the box is ticked
//   PG-08  Back from the back/forward cache keeps the checked picture text      PG-09  no "Stop the AI?" dialog any more (the logo, three quick Backs: the run goes on)      the keyboard on the meter and the Tab key at big text
// PTB_WEB_ROOT points it at another copy of the web folder (the one from before the change, to see that these checks fail there).
// Run: node web/tests/wave4_ui.mjs      (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check; PTB_W4_QUICK=1 runs a smaller matrix; PTB_W4_OLD=folder adds the comparison with the copy from before wave 3)
// When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { findChrome, launch, sleep } from './chrome_pdf.mjs';
import { serveWeb, WEB_ROOT } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const QUICK = !!process.env.PTB_W4_QUICK;

const web = await serveWeb();
const chrome = await launch();
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
// the browser's font-size setting (the root size, as a person sets it): 16 px is 100 percent
const setSize = async (p, px) => { await p.cdp('Page.setFontSizes', { fontSizes: { standard: px, fixed: Math.round(px * 13 / 16) } }); await sleep(300); };
// a page in a state: a window, a text size, touch or mouse; with the sample chat, at the step named by hash ('' = stay on the first screen), the engine Word rules
async function open({ w = 375, h = 812, px = 16, zoom = 1, touch = true, dark = false, hash = '', sample = true, query = '', results = false, base = null } = {}) {
  for (let i = 0; i < 3; i++) {                                              // a start that fails is tried again
    const p = await chrome.page({ width: w, height: h, touch, dark, reduced: true });
    if (px !== 16) await setSize(p, px);
    if (zoom !== 1) await p.cdp('Emulation.setDeviceMetricsOverride', { width: Math.round(w / zoom), height: Math.round(h / zoom), deviceScaleFactor: zoom, mobile: touch });          // the browser's zoom: the same screen, fewer CSS pixels
    await p.goto((base || web.url) + query);
    const r = await p.eval(`${SLEEP}
      const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) b.click(); return !!b; };
      for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
      if (${JSON.stringify(sample)}) { click('Try the sample chat'); await sleep(900); }
      if (${JSON.stringify(results)}) {                                       // Word rules, then Run: the Results page
        location.hash = '#engine'; await sleep(400);
        document.querySelector('input[name=eng][value=rules]')?.click(); await sleep(250);
        click('Next'); await sleep(250);
        click('Run'); for (let i = 0; i < 80 && !document.querySelector('article.flag'); i++) await sleep(250); await sleep(500);
        return { ready: !!document.querySelector('article.flag') };
      }
      if (${JSON.stringify(hash)}) { location.hash = ${JSON.stringify(hash)}; await sleep(600); }
      return { ready: !!document.querySelector('#main h1') };`);
    if (r && r.ready) return p;
    await p.close();
  }
  throw new Error('the page did not get there');
}
const level = (p) => p.eval(`return Number(document.querySelector('#main [role=slider]').getAttribute('aria-valuenow'))`);
const geo = (p) => p.eval(`const r = document.querySelector('#main .lm-rail').getBoundingClientRect(), t = document.querySelector('#main .lm-thumb').getBoundingClientRect(); return { l: r.left, r: r.right, w: r.width, ty: t.top + t.height / 2, tx: t.left + t.width / 2 };`);
// moves the level with the keys to Level 2 (the first draw is Level 2, the default)
const toLevel = async (p, n) => { await p.eval(`document.querySelector('#main [role=slider]').focus(); return 1`); const now = await level(p); for (let i = 0; i < Math.abs(n - now); i++) await p.key(n > now ? 'ArrowRight' : 'ArrowLeft'); await sleep(250); };
// a finger drag (CDP touch events, the same events a phone makes), and a mouse drag
const touchDrag = async (p, x0, y0, x1, y1 = y0, steps = 10) => {
  await p.cdp('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y: y0 }] });
  for (let i = 1; i <= steps; i++) { await p.cdp('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + (x1 - x0) * i / steps, y: y0 + (y1 - y0) * i / steps }] }); await sleep(25); }
  await p.cdp('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await sleep(450);
};
const mouseDrag = async (p, x0, y0, x1, steps = 10) => {
  await p.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: x0, y: y0, button: 'left', clickCount: 1 });
  for (let i = 1; i <= steps; i++) { await p.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x0 + (x1 - x0) * i / steps, y: y0, button: 'left', buttons: 1 }); await sleep(25); }
  await p.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x1, y: y0, button: 'left' });
  await sleep(450);
};
const mouseClick = async (p, x, y) => { await p.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 }); await p.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 }); await sleep(400); };
// the middle of the label of level k, scrolled to a place under the sticky header (a tap there must reach the label, not the header)
async function labelPoint(p, k) {
  for (let i = 0; i < 4; i++) {
    const r = await p.eval(`const hd = document.querySelector('.topbar').getBoundingClientRect(), e = document.querySelectorAll('#main .lm-label')[${k - 1}], b = e.getBoundingClientRect(); const st = getComputedStyle(document.querySelector('.topbar')).position === 'sticky' ? hd.bottom : 0;
      const x = b.left + b.width / 2, y = b.top + b.height / 2, top = document.elementFromPoint(x, y), hitIt = !!top && e.contains(top);
      if (!hitIt || b.top < st + 8 || b.bottom > innerHeight - 8) { window.scrollBy(0, b.top - st - Math.max(24, (innerHeight - st - b.height) / 2)); }
      return { x, y, hitIt, off: b.top < st + 8 || b.bottom > innerHeight - 8 };`);
    if (r.hitIt && !r.off) return r;
    await sleep(250);
  }
  return p.eval(`const b = document.querySelectorAll('#main .lm-label')[${k - 1}].getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, hitIt: false, off: true };`);
}

// what sticks out sideways and what text is cut off (as in look_check.mjs), and text that lies on other text (the round "Ask Felixa" button floats over the page on purpose and is left out)
const SIDE = `
  document.getAnimations().forEach((a) => { try { a.finish(); } catch (e) { /* an endless one */ } });
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const scroller = (e) => { for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
  const side = [];
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('.sr-only, .skip') || (e.closest('svg') && e.tagName !== 'svg')) continue;
    if (!vis(e) || scroller(e)) continue;
    const r = e.getBoundingClientRect();
    if (r.right > innerWidth + 1 || r.left < -1) side.push(e.tagName.toLowerCase() + '.' + String(e.className.baseVal ?? e.className).slice(0, 30) + ' [' + Math.round(r.left) + ',' + Math.round(r.right) + ']');
  }
  const cut = [];
  for (const e of document.querySelectorAll('#main *, .topbar *, .setup *')) {
    if (!vis(e) || e.closest('svg, .sr-only')) continue;
    const cs = getComputedStyle(e);
    const hasText = [...e.childNodes].some((n) => n.nodeType === 3 && n.nodeValue.trim().length > 2);
    if (!hasText || e.clientWidth < 3 || e.clientHeight < 3) continue;
    if ((/hidden|clip/.test(cs.overflowX) && e.scrollWidth > e.clientWidth + 2 && cs.textOverflow !== 'ellipsis') || (/hidden|clip/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 2)) {
      if (e.matches('.pic-thumb, .dg-host, .hist-bars, .lens, .panel, .tl-b, .bar, .lm-rail, .lm-fill, .rva-bar, .rva-seg, .welcome, .cat, .flag, .pt-card, .hint-card, .btn, .step-num, .choice-ico, .cat-count')) continue;
      cut.push(e.tagName.toLowerCase() + '.' + String(e.className).slice(0, 28) + ' "' + e.textContent.trim().slice(0, 24) + '" sw' + e.scrollWidth + '/cw' + e.clientWidth + ' sh' + e.scrollHeight + '/ch' + e.clientHeight);
    }
  }
  return { sw: document.documentElement.scrollWidth, iw: innerWidth, side: side.slice(0, 4), cut: cut.slice(0, 4) };`;
const OVER = `
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const items = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walker.nextNode()); ) {
    const t = n.nodeValue.trim(); if (t.length < 2) continue;
    const el = n.parentElement; if (!el || el.closest('svg, .sr-only, [aria-hidden=true], script, style, [inert], [hidden], .skip, .chat-launcher') || !vis(el)) continue;
    if (getComputedStyle(el).opacity === '0') continue;
    const rg = document.createRange(); rg.selectNodeContents(n);
    for (const r of rg.getClientRects()) {
      if (r.width < 2 || r.height < 4 || r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth) continue;
      const cx = Math.min(Math.max(r.left + r.width / 2, 0), innerWidth - 1), cy = Math.min(Math.max(r.top + r.height / 2, 0), innerHeight - 1);
      const top = document.elementFromPoint(cx, cy);
      if (!top || !(el.contains(top) || top.contains(el))) continue;
      let clipped = false;
      for (let a = el; a && a !== document.documentElement; a = a.parentElement) {
        const cs2 = getComputedStyle(a);
        if (a !== el && (cs2.overflowX === 'visible' && cs2.overflowY === 'visible')) continue;
        if (a === el && !/hidden|clip|auto|scroll/.test(cs2.overflowX + cs2.overflowY) && cs2.clip === 'auto') continue;
        const ar = a.getBoundingClientRect();
        if (ar.width < 3 || ar.height < 3 || cx < ar.left - 1 || cx > ar.right + 1 || cy < ar.top - 1 || cy > ar.bottom + 1) { clipped = true; break; }
      }
      if (clipped) continue;
      items.push({ t: t.slice(0, 22), el, r: [r.left, r.top, r.right, r.bottom] });
    }
  }
  const over = [];
  for (let i = 0; i < items.length && over.length < 6; i++) for (let j = i + 1; j < items.length && over.length < 6; j++) {
    const a = items[i], b = items[j];
    if (a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
    const ox = Math.min(a.r[2], b.r[2]) - Math.max(a.r[0], b.r[0]), oy = Math.min(a.r[3], b.r[3]) - Math.max(a.r[1], b.r[1]);
    if (ox > 3 && oy > 0.4 * Math.min(a.r[3] - a.r[1], b.r[3] - b.r[1])) over.push(a.t + ' ~ ' + b.t + ' @' + Math.round(a.r[0]) + ',' + Math.round(a.r[1]));
  }
  return over;`;

try {
  // ======== PG-01: a finger drag on the meter ========
  for (const [w, touch] of QUICK ? [[375, true], [1280, false]] : [[375, true], [768, true], [1280, false]]) for (const where of ['results']) {          // the meter is on the Results page only (the Sensitivity step is gone, owner request 2026-11-09)
    const p = await open({ w, h: w > 800 ? 900 : 812, touch, hash: where === 'sensitivity' ? '#sensitivity' : '', results: where === 'results' });
    await p.eval(`document.querySelector('#main .lm-labels').scrollIntoView({ block: 'center', behavior: 'instant' }); return 1`); await sleep(300);
    const kind = touch ? 'touch' : 'mouse', tag = `PG-01, ${w} px, ${kind}, ${where}`;
    const drag = touch ? touchDrag : mouseDrag;
    const cases = [['the thumb to the far right', 'thumb', 0.97, 4], ['the thumb to the far left', 'thumb', 0.03, 1], ['the rail from 20 percent to 60 percent', 0.2, 0.6, 3], ['the rail from 90 percent to 40 percent', 0.9, 0.4, 2]];
    for (const [name, from, to, want] of cases) {
      await toLevel(p, from === 0.9 ? 4 : 2);
      const g = await geo(p), x0 = from === 'thumb' ? g.tx : g.l + g.w * from, y0 = g.ty;
      await drag(p, x0, y0, g.l + g.w * to);
      const got = await level(p);
      ok(got === want, `${tag}: dragging ${name} ends at Level ${want} (got Level ${got})`);
    }
    if (touch) {
      // a drag that starts on a label (4 columns at 375 and 768 px), and a drag that is mostly up and down is a scroll, not a drag
      await toLevel(p, 2);
      const lp = await labelPoint(p, 3), g = await geo(p);
      await touchDrag(p, lp.x, lp.y, g.l + g.w * 0.95);
      ok((await level(p)) === 4, `${tag}: a drag that starts on a label follows the finger (Level ${await level(p)})`);
      await toLevel(p, 2);
      const g2 = await geo(p);
      await touchDrag(p, g2.tx, g2.ty, g2.tx + 2, g2.ty - 70);
      ok((await level(p)) === 2, `${tag}: a finger that goes up and down over the meter scrolls the page and changes nothing (Level ${await level(p)})`);
      // a second finger that touches and lifts in the middle of a drag does not end it
      await toLevel(p, 2);
      const g3 = await geo(p);
      await p.cdp('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: g3.tx, y: g3.ty, id: 1 }] });
      for (let i = 1; i <= 4; i++) { await p.cdp('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: g3.tx + 12 * i, y: g3.ty, id: 1 }] }); await sleep(25); }
      await p.cdp('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: g3.tx + 48, y: g3.ty, id: 1 }, { x: g3.l + 10, y: g3.ty, id: 2 }] });          // the second finger goes down on the rail ...
      await p.cdp('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: g3.tx + 50, y: g3.ty, id: 1 }] });                                               // ... and a list with the first finger only lets it go
      for (let i = 1; i <= 8; i++) { await p.cdp('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: g3.tx + 48 + (g3.r - 12 - g3.tx - 48) * i / 8, y: g3.ty, id: 1 }] }); await sleep(25); }
      await p.cdp('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await sleep(450);
      ok((await level(p)) === 4, `${tag}: a second finger that touches and lifts does not end the drag (Level ${await level(p)})`);
    }
    ok(p.logs.length === 0, `${tag}: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ======== PG-02: a level label sets its own level, also when big text puts the labels two by two ========
  {
    const jobs = [];
    for (const w of QUICK ? [320, 375] : [320, 360, 375, 412, 768]) for (const px of QUICK ? [16, 32] : [16, 24, 32, 40]) jobs.push({ w, px, where: 'results' });
    for (const w of QUICK ? [375] : [320, 375]) for (const px of QUICK ? [32] : [24, 32, 40]) jobs.push({ w, px, where: 'results' });
    jobs.push({ w: 375, px: 32, where: 'results', mouse: true }, { w: 320, px: 40, where: 'results', mouse: true }, { w: 375, px: 24, where: 'results', mouse: true }, { w: 1280, px: 32, where: 'results', mouse: true });
    const out = [];
    for (let i = 0; i < jobs.length; i += 4) await Promise.all(jobs.slice(i, i + 4).map(async (j) => {
      const touch = !j.mouse, p = await open({ w: j.w, h: j.w > 800 ? 900 : 812, px: j.px, touch, hash: j.where === 'sensitivity' ? '#sensitivity' : '', results: j.where === 'results' });
      const got = [], cols = await p.eval(`return getComputedStyle(document.querySelector('#main .lm-labels')).gridTemplateColumns.split(' ').length`);
      for (let k = 1; k <= 4; k++) {
        await toLevel(p, k === 2 ? 4 : k === 4 ? 1 : 2);                                        // start from a level that is not k
        const lp = await labelPoint(p, k);
        if (touch) await p.tap(lp.x, lp.y); else await mouseClick(p, lp.x, lp.y);
        await sleep(350);
        got.push({ k, level: await level(p), hit: lp.hitIt });
      }
      // a press on a label and a small shake of the mouse (3 px) keeps the level of the label; a bigger sideways drag follows the pointer
      let shake = null;
      if (!touch) {
        await toLevel(p, 1);
        const lp = await labelPoint(p, 3);
        await p.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: lp.x, y: lp.y, button: 'left', clickCount: 1 });
        for (const dx of [1, 3, 2, 3]) await p.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: lp.x + dx, y: lp.y, button: 'left', buttons: 1 });
        await p.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x: lp.x + 3, y: lp.y, button: 'left' }); await sleep(400);
        shake = await level(p);
      }
      out.push({ j, cols, got, shake, logs: p.logs.slice() });
      await p.close();
    }));
    for (const { j, cols, got, shake, logs } of out.sort((a, b) => a.j.where.localeCompare(b.j.where) || a.j.w - b.j.w || a.j.px - b.j.px)) {
      const tag = `PG-02, ${j.w} px, text ${j.px / 16 * 100} percent, ${j.mouse ? 'mouse' : 'touch'}, ${j.where} (labels in ${cols} columns)`;
      ok(got.every((g) => g.level === g.k), `${tag}: tapping the four labels sets Level 1, 2, 3, 4 (got ${got.map((g) => g.level).join(', ')}${got.some((g) => !g.hit) ? '; a label was covered' : ''})`);
      if (shake !== null) ok(shake === 3, `${tag}: a press on the label of Level 3 and a shake of 3 px keeps Level 3 (got ${shake})`);
      ok(logs.length === 0, `${tag}: no errors in the page (${logs.join(' | ')})`);
    }
  }

  // ======== PG-07: Review & run says "You ticked the box" only when the box is ticked ========
  // to the Review step with an engine; tick: tick the box of the cloud engine (or not)
  const goReview = (engine, tick) => `${SLEEP}
    const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) b.click(); return !!b; };
    for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
    click('Try the sample chat'); await sleep(900);
    location.hash = '#engine'; await sleep(400);
    const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => r.value === ${JSON.stringify(engine)}); if (pick) { pick.click(); await sleep(300); }
    const cb = document.querySelector('.consent input[type=checkbox]'); if (${JSON.stringify(!!tick)} && cb && !cb.checked) { cb.click(); await sleep(200); }
    click('Next'); await sleep(250);
    if (location.hash !== '#review') { location.hash = '#review'; await sleep(500); }
    return { hash: location.hash };`;
  for (const engine of ['claude_cli']) for (const tick of [false, true]) {
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&apikey=1`);
    await p.eval(goReview(engine, tick));
    // the box of the Review step, the line under the engine and the Run button
    const r = await p.eval(`const main = document.querySelector('main').innerText.replace(/\\s+/g, ' ');
      const warn = document.querySelector('main .callout.warn'); const runBtn = [...document.querySelectorAll('button.btn-primary')].find((b) => b.textContent.trim().startsWith('Run'));
      return { hash: location.hash, warn: warn ? warn.innerText.replace(/\\s+/g, ' ') : null, sub: [...document.querySelectorAll('.review-row')].find((x) => /Engine/.test(x.innerText))?.innerText.replace(/\\s+/g, ' '), main, disabled: runBtn ? runBtn.disabled : null };`);
    const tag = `PG-07, ${engine}, box ${tick ? 'ticked' : 'not ticked'}`;
    ok(r.hash === '#review' && r.warn, `${tag}: the Review step shows the yellow box`, r.hash);
    if (tick) {
      ok(/You ticked the box for this run\./.test(r.warn) && /Your text will be sent to Anthropic/.test(r.warn) && /Your text is sent to Anthropic/.test(r.sub), `${tag}: with the tick the box says so`, r.warn);
      ok(r.disabled === false, `${tag}: Run can be pressed`);
    } else {
      ok(!/ticked the box/i.test(r.warn) && !/ticked the box/i.test(r.main) && /Tick the box in the Engine step/.test(r.warn) && /Nothing is sent until you tick the box/.test(r.warn), `${tag}: without the tick the box does not say "You ticked the box" and says what to do`, r.warn);
      ok(!/Your text is sent to Anthropic/.test(r.sub) && /Nothing is sent until you tick the box/.test(r.sub), `${tag}: the line under the engine does not say the text is sent`, r.sub);
      ok(r.disabled === true, `${tag}: Run is off`);
    }
    ok(engine !== 'claude_cli' || /Claude login/.test(r.warn), `${tag}: the way in is named (${engine === 'claude_cli' ? 'Claude login' : 'own key'})`, r.warn);
    ok(engine !== 'anthropic' || /Your own key is used and billed/.test(r.warn), `${tag}: the key is named`, r.warn);
    ok(!/innerHTML/.test(String(p.logs)) && p.logs.length === 0, `${tag}: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // word rules: no box about Anthropic at all, and the Evaluate paragraph (Review and teaching) says what is true for the engine in use
  {
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(web.url);
    await p.eval(goReview('rules', false));
    const r = await p.eval(`return { warn: !!document.querySelector('main .callout.warn'), text: document.querySelector('main').innerText };`);
    ok(!r.warn && !/ticked the box/.test(r.text) && !/sent to Anthropic/.test(r.text), 'PG-07, Word rules: the Review step talks about no tick and no Anthropic', r.text.slice(0, 200));
    await p.close();
  }
  for (const [engine, cloud] of [['rules', false], ['ollama', false], ['claude_cli', true]]) {
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&reviews=40&consent=1`); await sleep(1300);
    await p.eval(`const S = (await import('/js/state.js')).S; S.engine.key = ${JSON.stringify(engine)}; return 1`);
    await p.eval(`document.getElementById('btn-teach').click(); return 1`); await sleep(1500);
    const t = await p.eval(`const box = document.querySelector('.rva-eval-box'); return box ? box.innerText.replace(/\\s+/g, ' ') : null;`);
    ok(t && (cloud ? /Nothing leaves this computer, unless you tick the box below\./.test(t) : /Nothing leaves this computer\./.test(t) && !/unless you tick the box below/.test(t)), `PG-07, Evaluate paragraph with ${engine}: the exception is named only when there is a cloud engine to tick`, t);
    await p.close();
  }

  // ======== PG-09: no "Stop the AI?" dialog any more (free navigation, 2026-11-03); a question is still open once ========
  const STATE = `const S = (await import('/js/state.js')).S, M = await import('/js/mock.js');`;
  const dialogs = (p) => p.eval(`return { open: document.querySelectorAll('dialog[open]').length, all: document.querySelectorAll('dialog').length, titles: [...document.querySelectorAll('dialog h2')].map((h) => h.textContent), ids: [...document.querySelectorAll('dialog h2')].map((h) => h.id) };`);
  const clickIn = (p, txt) => p.eval(`const b = [...document.querySelectorAll('dialog[open] button')].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)})); if (b) b.click(); return !!b;`);
  {
    // free navigation (2026-11-03): the logo in the first seconds of a run (no results yet) asks nothing; the quick results come while the person is on the Upload step and move nothing; the run is not stopped
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&dur=14`);
    await p.eval(goReview('claude_cli', true));
    await p.eval(`const b = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); b.click(); return 1`); await sleep(500);
    ok(await p.eval(`${STATE} return S.running && !S.result && M.heldJobs().length === 1`), 'PG-09: (set-up) the AI reads and there are no results yet');
    await p.eval(`document.querySelector('a.brand').click(); return 1`); await sleep(400);
    let d = await dialogs(p);
    ok(d.all === 0, 'PG-09: the logo asks nothing (no "Stop the AI?" any more)', d);
    for (let i = 0; i < 40 && !(await p.eval(`${STATE} return !!S.result`)); i++) await sleep(250);          // the quick results come while the person is on the Upload step
    const here = await p.eval(`${STATE} return { result: !!S.result, running: S.running, step: S.step, hash: location.hash, jobs: M.heldJobs().length, ups: M.heldUploads().length };`);
    ok(here.result && here.running && here.step === 'upload' && here.hash === '#upload' && here.jobs === 1 && here.ups === 1, 'PG-09: the quick results come while the person is on the Upload step: nothing moves, nothing stops', here);
    await p.eval(`document.querySelector('a.brand').click(); return 1`); await sleep(300);
    d = await dialogs(p);
    ok(d.all === 0 && (await p.eval(`${STATE} return S.running && M.heldJobs().length === 1`)), 'PG-09: a second click on the logo asks nothing and stops nothing', d);
    ok(p.logs.length === 0, `PG-09: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  {
    // three quick Backs of the browser during an AI run with quick results on the screen: no question, the run goes on, and the address says the step that is shown
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&dur=14`);
    await p.eval(goReview('claude_cli', true));
    await p.eval(`const b = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); b.click(); return 1`);
    for (let i = 0; i < 40 && !(await p.eval(`${STATE} return !!S.result && S.running`)); i++) await sleep(250);
    ok(await p.eval(`${STATE} return !!S.result && S.running`), 'PG-09: (set-up) quick results on the screen, the AI still reads');
    for (const h of ['#context', '#focus', '#engine']) { await p.eval(`location.hash = ${JSON.stringify(h)}; return 1`); await sleep(300); }          // the run stays on its progress page now, so the steps to go back through are made here
    await p.eval(`history.back(); history.back(); history.back(); return 1`); await sleep(900);
    let d = await dialogs(p);
    const kept = await p.eval(`${STATE} return { running: S.running, result: !!S.result, hash: location.hash, step: S.step, jobs: M.heldJobs().length };`);
    ok(d.all === 0 && kept.running && kept.result && kept.jobs === 1 && (kept.hash === '#' + kept.step || (kept.step === 'upload' && kept.hash === '')) && kept.step !== 'results', 'PG-09: three quick Backs ask nothing, the run and the quick results stay, and the address says the step that is shown', { d, kept });
    await p.eval(`history.forward(); history.forward(); history.forward(); return 1`); await sleep(700);
    const fwd = await p.eval(`${STATE} return { running: S.running, hash: location.hash, step: S.step, jobs: M.heldJobs().length };`);
    ok(fwd.running && fwd.jobs === 1 && fwd.hash === '#' + fwd.step, 'PG-09: and Forward goes back the same way, still with the run going on', fwd);
    ok(p.logs.length === 0, `PG-09: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  {
    // two different questions may be open together (they have different titles), the same one never twice
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(web.url); await sleep(500);
    const r = await p.eval(`const { confirmDialog } = await import('/js/ui.js');
      const a = confirmDialog({ title: 'First?', text: 'x', confirm: 'Yes' }), b = confirmDialog({ title: 'First?', text: 'other words', confirm: 'Yes' }), c = confirmDialog({ title: 'Second?', text: 'y', confirm: 'Yes' });
      const n1 = document.querySelectorAll('dialog').length, same = a === b;
      const within = (pr) => Promise.race([pr, new Promise((r) => setTimeout(() => r('no answer'), 1200))]);          // a dialog nobody answers must not hang the test
      document.querySelectorAll('dialog')[0].querySelector('.btn-primary').click(); const ra = await within(a), rb = await within(b);
      document.querySelectorAll('dialog')[document.querySelectorAll('dialog').length - 1].querySelector('.btn').click(); const rc = await within(c);
      const again = confirmDialog({ title: 'First?', text: 'x', confirm: 'Yes' }); const n2 = document.querySelectorAll('dialog').length; document.querySelector('dialog .btn').click(); await within(again);
      return { n1, same, ra, rb, rc, n2, left: document.querySelectorAll('dialog').length };`);
    ok(r.n1 === 2 && r.same && r.ra === true && r.rb === true && r.rc === false && r.n2 === 1 && r.left === 0, 'PG-09: confirmDialog: the same title shares one dialog and one answer, another title gets its own, and a closed question can be asked again', r);
    await p.close();
  }

  // ======== PG-03, PG-04, PG-05: nothing sticks out, is cut or lies on other text at bigger browser text ========
  {
    const jobs = [];
    for (const w of QUICK ? [320, 375, 1280] : [320, 360, 375, 412, 768, 1024, 1280]) for (const px of QUICK ? [24, 40] : [16, 20, 24, 32, 40]) jobs.push({ w, px });
    for (const [w, zoom] of QUICK ? [[1280, 2.5]] : [[768, 1.5], [768, 2], [1280, 2], [1280, 2.5], [1280, 4]]) jobs.push({ w, px: 16, zoom });          // the same with the browser's zoom (page zoom) instead of the text size: 1280 px at 400 percent is 320 CSS px, the width the web rules ask for
    const out = [];
    const walk = async ({ w, px, zoom = 1 }) => {
      const p = await open({ w, h: w > 900 ? 900 : 812, px, zoom, touch: w < 900, sample: false });
      const seen = [];
      const look = async (name) => {
        const r = await p.eval(SIDE), ov = await p.eval(OVER);
        seen.push({ name, sw: r.sw, iw: r.iw, side: r.side, cut: r.cut, ov });
      };
      await look('upload');
      await p.eval(`document.querySelector('#tab-paste')?.click(); return 1`); await sleep(250); await look('paste');
      await p.eval(`document.querySelector('#tab-file')?.click(); return 1`); await sleep(150);
      await p.eval(`${SLEEP} [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Try the sample chat'))?.click(); await sleep(900); return 1`); await look('loaded');
      for (const hash of ['#engine']) { await p.eval(`location.hash = ${JSON.stringify(hash)}; await new Promise((r) => setTimeout(r, 500)); return 1`); await look(hash.slice(1)); }
      await p.eval(goReview('rules', false)); await look('review');
      await p.eval(`${SLEEP} const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); run?.click(); for (let i = 0; i < 80 && !document.querySelector('article.flag'); i++) await sleep(250); await sleep(500); document.querySelector('#main [role=slider]')?.focus(); return 1`);
      for (let k = 0; k < 2; k++) await p.key('ArrowRight'); await sleep(500);
      await p.eval(`document.querySelectorAll('#main details').forEach((d) => { d.open = true; }); return 1`); await sleep(400); await look('results');
      out.push({ w, px, zoom: zoom !== 1 ? zoom : undefined, seen, logs: p.logs.slice() });
      await p.close();
    };
    for (let i = 0; i < jobs.length; i += 4) await Promise.all(jobs.slice(i, i + 4).map((j) => walk(j).catch((e) => out.push({ ...j, seen: [], err: String(e.message).slice(0, 160), logs: [] }))));
    for (const r of out.sort((a, b) => a.w - b.w || (a.zoom || 1) - (b.zoom || 1) || a.px - b.px)) {
      const tag = `PG-03/04/05, ${r.w} px, ${r.zoom ? `zoom ${r.zoom * 100} percent` : `text ${r.px / 16 * 100} percent`}`;
      if (r.err) { ok(false, `${tag}: the page was walked (${r.err})`); continue; }
      ok(r.seen.length >= 6, `${tag}: six states were looked at (${r.seen.length})`);
      const side = r.seen.filter((x) => x.sw > x.iw || x.side.length), cut = r.seen.filter((x) => x.cut.length), ov = r.seen.filter((x) => x.ov.length);
      ok(side.length === 0, `${tag}: nothing sticks out sideways (${side.map((x) => `${x.name}: ${x.sw}/${x.iw} ${x.side.join(' | ')}`).join(' ;; ')})`);
      ok(cut.length === 0, `${tag}: no text is cut off (${cut.map((x) => `${x.name}: ${x.cut.join(' | ')}`).join(' ;; ')})`);
      ok(ov.length === 0, `${tag}: no text lies on other text (${ov.map((x) => `${x.name}: ${x.ov.slice(0, 2).join(' | ')}`).join(' ;; ')})`);
      ok(r.logs.length === 0, `${tag}: no errors in the page (${r.logs.join(' | ')})`);
    }
  }

  // ======== PG-06: every button has a name of its own, and the name starts with the visible words ========
  {
    // a result in which two flags and two patterns share a title (as they do when the same thing happens between different people or at another time)
    const R = JSON.parse(readFileSync(join(WEB_ROOT, 'mock/result.json'), 'utf8'));
    const f0 = R.flags[0], f1 = JSON.parse(JSON.stringify(f0)), f2 = JSON.parse(JSON.stringify(f0));
    Object.assign(f1, { key: 'F-DUP-1', first_n: 101, last_n: 104, actor: 'Aisha', target: 'Tomas' });
    Object.assign(f2, { key: 'F-DUP-2', first_n: 205, last_n: 205, actor: 'Maya', target: 'Jonas' });
    R.flags = [f0, f1, f2, ...R.flags.slice(1)];
    const p0 = R.patterns[0], p1 = JSON.parse(JSON.stringify(p0));
    Object.assign(p1, { id: `${p0.id}-dup`, key: `${p0.key}_dup`, min_level: 1 });
    p1.mechanism.steps = p1.mechanism.steps.map((st) => ({ ...st, n: (st.n == null ? st.n : st.n + 200) }));
    if (p1.span) p1.span = { from_n: p1.span.from_n + 200, to_n: p1.span.to_n + 200 };
    R.patterns = [p0, p1, ...R.patterns.slice(1)];
    R.pattern_map = [...(R.pattern_map || []), { pattern_id: p1.id, key: p1.key, strength: p1.strength, from_n: p1.mechanism.steps[0].n, to_n: p1.mechanism.steps[p1.mechanism.steps.length - 1].n }];
    web.override('mock/result.json', JSON.stringify(R));
    const p = await open({ w: 1280, h: 900, touch: false, results: true });
    await p.eval(`document.querySelector('#main [role=slider]').focus(); return 1`); for (let k = 0; k < 2; k++) await p.key('ArrowRight'); await sleep(600);
    const r = await p.eval(`
      const names = (sel) => [...document.querySelectorAll(sel)].map((b) => ({ name: (b.getAttribute('aria-label') || b.textContent).replace(/\\s+/g, ' ').trim(), visible: b.textContent.replace(/\\s+/g, ' ').trim() }));
      return { review: names('#main button.rv-open-btn'), explain: names('#main button[data-fkey^="explain:"]'), flags: document.querySelectorAll('#main article.flag').length, cards: document.querySelectorAll('#main article.pt-card').length };`);
    const sums = await p.eval(`return [...document.querySelectorAll('#main summary[aria-label]')].map((b) => ({ name: b.getAttribute('aria-label').replace(/\\s+/g, ' ').trim(), visible: b.textContent.replace(/\\s+/g, ' ').trim() }));`);
    const uniq = (a) => new Set(a.map((x) => x.name)).size === a.length;
    ok(sums.length >= 12 && uniq(sums) && sums.every((x) => x.name.startsWith(x.visible + ', ')), `PG-06: the ${sums.length} lists that open under a card (Messages that show this, Messages in this pattern, How this pattern works, Read these steps as a list) have names of their own that start with their words`, sums.filter((x) => !x.name.startsWith(x.visible + ', ')).slice(0, 3));
    ok(r.review.length >= 5 && r.explain.length >= 2, `PG-06: (set-up) the page has ${r.review.length} Review buttons and ${r.explain.length} Explain buttons`, r);
    ok(uniq(r.review), 'PG-06: every Review this button has a name of its own, also when two flags or patterns have one title', r.review.map((x) => x.name));
    ok(uniq(r.explain), 'PG-06: every Explain this pattern button has a name of its own', r.explain.map((x) => x.name));
    ok(r.review.every((x) => x.name.toLowerCase().startsWith(x.visible.toLowerCase())) && r.explain.every((x) => x.name.toLowerCase().startsWith(x.visible.toLowerCase())), 'PG-06: every one of these names starts with the words on the button', [...r.review, ...r.explain].filter((x) => !x.name.toLowerCase().startsWith(x.visible.toLowerCase())));
    ok(r.review.some((x) => /messages 101 to 104, Aisha to Tomas/.test(x.name)) && r.review.some((x) => /message 205, Maya to Jonas/.test(x.name)), 'PG-06: a name says which messages and which people', r.review.map((x) => x.name).slice(0, 4));
    // after a review is saved, the Change button has a name of its own too
    await p.eval(`const c = document.getElementById('flag-F-DUP-1'); c.querySelector('.rv-open-btn').click(); await new Promise((r) => setTimeout(r, 250));
      c.querySelector('.rv-v[data-v="right"] input').click(); c.querySelectorAll('.rv-chip')[0].click(); c.querySelector('.rv-consent input[type=checkbox]')?.click();
      [...c.querySelectorAll('.rv-actions .btn')].find((b) => b.textContent.includes('Save')).click(); await new Promise((r) => setTimeout(r, 900)); return 1`);
    const ch = await p.eval(`return [...document.querySelectorAll('#main .rv-change')].map((b) => b.getAttribute('aria-label'))`);
    ok(ch.length >= 1 && ch.every((n) => /^Change my review of this (flag|pattern|hint): /.test(n)) && /messages 101 to 104, Aisha to Tomas/.test(ch.join('|')), 'PG-06: the Change button says which flag it is', ch);
    ok(p.logs.length === 0, `PG-06: no errors in the page (${p.logs.join(' | ')})`);
    web.override('mock/result.json', null);
    await p.close();
  }
  {
    // "More questions (N)": the visible words first and whole, then the category; twelve names
    const p = await open({ w: 1280, h: 900, touch: false, hash: '#focus' });
    const r = await p.eval(`const bs = [...document.querySelectorAll('#main .cat-more button[aria-expanded]')]; return bs.map((b) => ({ name: b.getAttribute('aria-label'), visible: [...b.childNodes].filter((n) => n.nodeType === 3 || !n.classList.contains('cat-count')).map((n) => n.textContent).join('').replace(/\\s+/g, ' ').trim() }));`);
    ok(r.length === 12 && new Set(r.map((x) => x.name)).size === 12, 'PG-06: twelve More questions buttons, twelve names', r.map((x) => x.name));
    ok(r.every((x) => x.name.startsWith(x.visible + ' about ')), 'PG-06: each name is the words on the button, then "about" and the category', r.slice(0, 2));
    await p.eval(`document.querySelector('#main .cat-more button[aria-expanded]').click(); await new Promise((r) => setTimeout(r, 200)); const cb = document.querySelector('#main .cat .sub input'); if (cb) cb.click(); await new Promise((r) => setTimeout(r, 200)); return 1`);
    const t = await p.eval(`return document.querySelector('#main .cat-more button[aria-expanded]').getAttribute('aria-label')`);
    ok(/^More questions \(\d+\) about .+, 1 ticked$/.test(t), 'PG-06: with a question ticked the name says so at the end', t);
    await p.close();
  }
  {
    // "Swap sides here": the name starts with the visible words, and every page of pictures has its own
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&ocrdemo=check`);
    await p.eval(`for (let i = 0; i < 80 && !/Check the text/.test(document.querySelector('main').innerText); i++) await new Promise((r) => setTimeout(r, 250)); return 1`); await sleep(500);
    const r = await p.eval(`return [...document.querySelectorAll('#main .pv-page-acts button[aria-label^="Swap"]')].map((b) => ({ name: b.getAttribute('aria-label'), visible: b.textContent.replace(/\\s+/g, ' ').trim() }));`);
    ok(r.length >= 2 && new Set(r.map((x) => x.name)).size === r.length && r.every((x) => x.name.toLowerCase().startsWith(x.visible.toLowerCase() + ',')), 'PG-06: every Swap sides here button has a name of its own that starts with its words', r);
    await p.close();
  }
  {
    const p = await open({ w: 1280, h: 900, touch: false, sample: false });
    const a = await p.eval(`const b = document.getElementById('btn-theme'); const l1 = b.getAttribute('aria-label'); b.click(); await new Promise((r) => setTimeout(r, 150)); return { l1, l2: b.getAttribute('aria-label'), vis: b.querySelector('.btn-label').textContent };`);
    ok(a.l1.startsWith(a.vis) && a.l2.startsWith(a.vis) && a.l1 !== a.l2, 'PG-06: the theme button name starts with its visible word, before and after a click', a);
    await p.close();
  }

  // ======== PG-08: Back from the back/forward cache keeps the checked picture text ========
  {
    const p = await chrome.page({ width: 1100, height: 900 });
    await p.goto(`${web.url}&ocrdemo=check`);
    await p.eval(`for (let i = 0; i < 80 && !/Check the text/.test(document.querySelector('main').innerText); i++) await new Promise((r) => setTimeout(r, 250)); return 1`); await sleep(500);
    const held = () => p.eval(`const O = await import('/js/ocr_mock.js'); return O.heldOcr().length`);
    ok((await held()) === 1, 'PG-08: (set-up) the picture text is checked and the fake reader holds it');
    const kept = await p.eval(`const m = await import('/js/ocr.js'); return typeof m.textOnPageHide === 'function' ? m.textOnPageHide({ persisted: true }) : 'the page has no such function (the old page let go of the text on every pagehide)';`); await sleep(500);
    ok(kept === false && (await held()) === 1, 'PG-08: a page that goes into the back/forward cache (persisted) keeps the text for the Back');
    await p.eval(`window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true })); window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); return 1`); await sleep(500);
    ok((await held()) === 1 && /Check the text/.test(await p.eval(`return document.querySelector('main').innerText`)), 'PG-08: the page is back, the text is still on the screen and on the (fake) server');
    const gone = await p.eval(`const m = await import('/js/ocr.js'); return typeof m.textOnPageHide === 'function' ? m.textOnPageHide({ persisted: false }) : false;`); await sleep(700);
    ok(gone === true && (await held()) === 0, 'PG-08: a page that really goes away (reload, closed tab, new address) still lets go of the text');
    ok(p.logs.length === 0, `PG-08: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }

  // ======== PG-05, a regression of wave 3: against the copy of the page from before wave 3 (PTB_W4_OLD=<its web folder>) the page sticks out in no more states than that copy did ========
  if (process.env.PTB_W4_OLD) {
    const old = await serveWeb(process.env.PTB_W4_OLD);
    const states = [];
    for (const w of QUICK ? [320, 375] : [320, 360, 375, 768, 1280]) for (const px of QUICK ? [24, 40] : [16, 20, 24, 32, 40]) states.push({ w, px });
    const count = async (base, { w, px }) => {
      const p = await open({ w, h: w > 900 ? 900 : 812, px, touch: w < 900, sample: false, base });
      const bad = [];
      const look = async (name) => { const r = await p.eval(SIDE); if (r.sw > r.iw || r.side.length) bad.push(name); };
      await look('upload');
      await p.eval(`document.querySelector('#tab-paste')?.click(); return 1`); await sleep(250); await look('paste');
      await p.eval(`document.querySelector('#tab-file')?.click(); return 1`); await sleep(150);
      await p.eval(`${SLEEP} [...document.querySelectorAll('button')].find((b) => b.textContent.includes('Try the sample chat'))?.click(); await sleep(900); return 1`); await look('loaded');
      for (const hash of ['#engine']) { await p.eval(`location.hash = ${JSON.stringify(hash)}; await new Promise((r) => setTimeout(r, 500)); return 1`); await look(hash.slice(1)); }
      await p.close();
      return bad;
    };
    let worse = [], olds = 0, news = 0;
    for (let i = 0; i < states.length; i += 4) await Promise.all(states.slice(i, i + 4).map(async (st) => {
      const [o, n] = [await count(`${old.url}`, st), await count(web.url, st)];
      olds += o.length; news += n.length;
      if (n.some((x) => !o.includes(x))) worse.push(`${st.w} px / ${st.px} px: new ${n.join(',')} old ${o.join(',')}`);
    }));
    ok(worse.length === 0, `PG-05: ${states.length} states (widths x text sizes x 5 steps of the setup): the page sticks out in no state where the copy from before wave 3 did not (old: ${olds} step-states stick out, new: ${news})`, worse);
    old.close();
  }

  // ======== PG-04: the label of a bar in the pattern map stays inside its bar (the bar is 44 px wide for a finger, and wider when the text is bigger) ========
  for (const [w, px, touch] of QUICK ? [[320, 40, true], [1280, 16, false]] : [[320, 40, true], [375, 32, true], [360, 24, true], [1280, 40, false], [1280, 16, false], [320, 16, true]]) {
    const p = await open({ w, h: w > 900 ? 900 : 812, px, touch, results: true });
    await p.eval(`document.querySelector('#main [role=slider]').focus(); return 1`); for (let k = 0; k < 2; k++) await p.key('ArrowRight'); await sleep(600);
    const r = await p.eval(`const bars = [...document.querySelectorAll('.pmap-bar')]; return { n: bars.length, spill: bars.filter((b) => { const s = b.querySelector('span'), br = b.getBoundingClientRect(), sr = s.getBoundingClientRect(); return sr.right > br.right + 1 || sr.left < br.left - 1; }).length, small: bars.filter((b) => b.getBoundingClientRect().width < 43.5 && ${JSON.stringify(touch)}).length, sw: document.documentElement.scrollWidth, iw: innerWidth, widths: bars.map((b) => Math.round(b.getBoundingClientRect().width)), blk: document.querySelector('.patterns-block')?.className, nf: String(globalThis.__PTB_NOFOLD) };`);
    const tag = `PG-04, pattern map, ${w} px, text ${px / 16 * 100} percent, ${touch ? 'touch' : 'mouse'}`;
    ok(r.n >= 3 && r.spill === 0, `${tag}: the label of every bar is inside its bar (${r.spill} of ${r.n} spill)`, r);
    ok(r.small === 0 && r.sw <= r.iw, `${tag}: on a touch screen a bar is at least 44 px wide, and the page is not wider than the screen`, r);
    await p.close();
  }

  // ======== PG-04: the two name boxes of the picture check have room for a name ========
  for (const [w, px, stacked] of QUICK ? [[320, 16, true], [1280, 16, false]] : [[320, 16, true], [375, 16, true], [360, 24, true], [412, 16, false], [768, 16, false], [1280, 16, false]]) {
    const p = await chrome.page({ width: w, height: 812, touch: w < 900, reduced: true });
    if (px !== 16) await setSize(p, px);
    await p.goto(`${web.url}&ocrdemo=check`);
    await p.eval(`for (let i = 0; i < 80 && !/Check the text/.test(document.querySelector('main').innerText); i++) await new Promise((r) => setTimeout(r, 250)); return 1`); await sleep(500);
    const r = await p.eval(`const ins = [...document.querySelectorAll('#main .pv-names input')].filter((i) => i.offsetParent); const rs = ins.map((i) => i.getBoundingClientRect()); return { n: ins.length, widths: rs.map((x) => Math.round(x.width)), stacked: rs.length > 1 && rs[1].top > rs[0].bottom - 2, iw: innerWidth, rem: parseFloat(getComputedStyle(document.documentElement).fontSize) };`);
    const tag = `PG-04, picture check, ${w} px, text ${px / 16 * 100} percent`;
    ok(r.n === 2 && r.stacked === stacked, `${tag}: the two name boxes are ${stacked ? 'one above the other' : 'side by side'}`, r);
    ok(!stacked || r.widths.every((x) => x >= Math.min(220, w - 120)), `${tag}: each name box has room for a long name (${r.widths.join(', ')} px)`, r);
    await p.close();
  }

  // ======== the sticky columns stay under a taller header (bigger text makes the header taller) ========
  for (const [w, px] of QUICK ? [[1280, 32]] : [[1280, 24], [1280, 32], [1920, 32]]) {
    const p = await open({ w, h: 900, px, touch: false, results: true });
    await p.eval(`document.querySelectorAll('#main details').forEach((d) => { d.open = true; }); window.scrollTo(0, 700); await new Promise((r) => setTimeout(r, 400)); return 1`);
    const r = await p.eval(`const hd = document.querySelector('.topbar').getBoundingClientRect(), set = document.querySelector('#setup').getBoundingClientRect(), st = document.querySelector('.sidenav').getBoundingClientRect(), stuck = getComputedStyle(document.querySelector('.sidenav')).position === 'sticky';          // the menu is the sticky column on the left; "Your setup" is there in Analytics only
      return { head: Math.round(hd.bottom), setup: set.height === 0 ? Math.round(hd.bottom) : Math.round(set.top), stepper: stuck ? Math.round(st.top) : 9999, scrolled: Math.round(window.scrollY), tall: document.documentElement.scrollHeight > innerHeight + 800, cols: getComputedStyle(document.querySelector('.shell')).gridTemplateColumns.split(' ').length };`);
    ok(r.scrolled > 300 && r.tall, `sticky, ${w} px, text ${px / 16 * 100} percent: (set-up) the page is long and scrolled`, r);
    ok(r.setup >= r.head - 1 && r.stepper >= r.head - 1, `sticky, ${w} px, text ${px / 16 * 100} percent: the setup and the steps are under the header, not behind it (header ends at ${r.head}, setup at ${r.setup}, steps at ${r.stepper})`, r);
    await p.close();
  }

  // ======== the keyboard at big text: the meter, the Tab key, the dialog ========
  for (const [w, px] of QUICK ? [[320, 40]] : [[320, 40], [375, 32], [1280, 24]]) {
    const p = await open({ w, h: w > 900 ? 900 : 812, px, touch: false, hash: '', results: true });
    const tag = `keyboard, ${w} px, text ${px / 16 * 100} percent`;
    await p.eval(`document.querySelector('#main [role=slider]').focus(); return 1`);
    for (const [key, want] of [['End', 4], ['Home', 1], ['ArrowRight', 2], ['ArrowRight', 3], ['ArrowLeft', 2], ['ArrowUp', 3], ['ArrowDown', 2]]) { await p.key(key); ok((await level(p)) === want, `${tag}: ${key} sets Level ${want}`); }
    // the focus ring of the thumb is inside the screen and the thumb can be reached after the heading
    const r = await p.eval(`const sl = document.querySelector('#main [role=slider]'); sl.focus(); const t = sl.querySelector('.lm-thumb').getBoundingClientRect(); return { ring: getComputedStyle(sl.querySelector('.lm-thumb')).outlineStyle, l: t.left, r: t.right, iw: innerWidth, active: document.activeElement === sl };`);
    ok(r.active && r.ring !== 'none' && r.l >= -1 && r.r <= r.iw + 1, `${tag}: the focus ring of the thumb shows, inside the screen`, r);
    // Tab walks through the controls of the step in order and nothing gets stuck
    await p.eval(`document.activeElement.blur(); window.scrollTo(0, 0); return 1`);
    const seen = new Set(); for (let i = 0; i < 40; i++) { await p.key('Tab'); seen.add(await p.eval(`const a = document.activeElement; return (a.id || a.className || a.tagName) + '|' + (a.getAttribute('aria-label') || a.textContent || '').slice(0, 20)`)); }
    ok(seen.size >= 12, `${tag}: Tab reaches ${seen.size} different controls in 40 presses`);
    ok(p.logs.length === 0, `${tag}: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
} finally { await chrome.close(); web.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} wave 4 page checks${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
