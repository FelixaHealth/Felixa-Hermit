// Looks at the page in a real Chrome at the sizes people use (a small phone 320, an Android phone 360, a phone 375, a tablet 768, a laptop 1280), in light and in dark, and checks:
//   * nothing sticks out sideways and no text is cut off, in every state: the steps, the results, the card review, the chat, the help, the Review queue
//     (the Review button used to run 11 px past the edge at 320, because a box in "What is going on" was wider than the screen and pushed the whole column out)
//   * on a phone and on any touch screen every control is at least 44 px high and wide; the bars of "Along the chat" are at least 24 px wide and 44 px high
//   * the pattern map: every label is at least 4.5 to 1, in light and dark, at every strength, and the bar is faded, not the words
//   * every stop of the Tab key shows a whole focus ring (not cut off by a box with overflow hidden)
// It uses the fake backend (?mock=1) and serves the web folder itself on a free port of 127.0.0.1. PTB_WEB_ROOT points it at another copy of the web folder.
// Run: node web/tests/look_check.mjs     (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check; PTB_SHOTS=folder saves a picture of the results at each size)
// When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { findChrome, launch, sleep } from './chrome_pdf.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m) => { count++; if (!c) { bad++; console.log('FAIL', m); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SHOTS = process.env.PTB_SHOTS || '';
if (SHOTS) mkdirSync(SHOTS, { recursive: true });

// what sticks out sideways (not counting what scrolls on purpose) and what text is cut off (not counting the ellipsis that is meant)
const PROBE = `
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
  const clipped = [];
  for (const e of document.querySelectorAll('#main *, .topbar *, .setup *')) {
    if (!vis(e) || e.closest('svg, .sr-only')) continue;
    const cs = getComputedStyle(e);
    if (!/hidden|clip/.test(cs.overflowX) || cs.textOverflow === 'ellipsis' || e.scrollWidth <= e.clientWidth + 1 || e.clientWidth < 3) continue;
    if (e.matches('.pic-thumb, .dg-host, .hist-bars, .dist-item, .lens, .live-banner, .panel, .tl-b, .stage-list, .bar, .bar > div, .lm-rail, .lm-fill, .rva-bar, .rva-seg, .welcome, .cat, .flag, .pt-card, .hint-card, .rv-overlay, .pv-frame, .pv-pic, .swing-grid, .logo-tile, .btn, .pmap-track, .step-num, .choice-ico, .cat-count, .rva-r-bar')) continue;
    clipped.push(e.tagName.toLowerCase() + '.' + String(e.className).slice(0, 30) + ' sw' + e.scrollWidth + '/cw' + e.clientWidth);
  }
  return { sw: document.documentElement.scrollWidth, iw: innerWidth, side: side.slice(0, 4), clipped: clipped.slice(0, 4) };`;

// the things a finger can press, and how big they are (a check box or radio button counts as the label around it)
const TARGETS = `
  document.getAnimations().forEach((a) => { try { a.finish(); } catch (e) { /* an endless one */ } });
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const sel = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=slider]';
  const out = [], seen = new Set();
  for (const e of document.querySelectorAll(sel)) {
    if (e.closest('.sr-only')) continue;
    let t = e;
    if (e.tagName === 'INPUT' && (e.type === 'checkbox' || e.type === 'radio')) { const lab = e.closest('label'); if (lab) t = lab; }
    if (e.closest('details:not([open])') && !e.closest('summary')) continue;          // inside a folded list: nothing there can be seen or pressed (the fold keeps its boxes, which can lie under the buttons)
    if (seen.has(t) || !vis(t)) continue; seen.add(t);
    const r = t.getBoundingClientRect();
    if (t.tagName === 'A' && getComputedStyle(t).display === 'inline') continue;          // a link inside a sentence
    if (t.matches('.skip') && r.bottom < 0 && false) continue;
    const inView = r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
    const el = inView ? document.elementFromPoint(Math.min(Math.max(r.left + r.width / 2, 0), innerWidth - 1), Math.min(Math.max(r.top + r.height / 2, 0), innerHeight - 1)) : null;
    const spills = ['BUTTON', 'A', 'LABEL', 'SUMMARY'].includes(t.tagName) && t.scrollWidth > t.clientWidth + 1 && !/hidden|clip|auto|scroll/.test(getComputedStyle(t).overflowX) && !t.matches('a.brand');         // the name is squeezed a little by the extra Mock mode badge of the fake backend
    out.push({ x: r.left, y: r.top, spills, hit: !!el && (t.contains(el) || el.contains(t)) && !t.matches('.chat-launcher'), name: (t.tagName.toLowerCase() + '.' + String(t.className).split(' ')[0] + ' ' + (t.getAttribute('aria-label') || t.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 34)), w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, bar: t.matches('.tl-b'), mine: !t.matches('.pic-actions .btn, .pv-acts .btn, .pv-acts .input, .pv-seg span, .pv-foot .btn, .pic-btn') });         // the picture pages set their own sizes in ocr.css, which is not looked at here
  }
  return out;`;

// the focus ring of the element that has the focus now: is there one, and is it whole?
const RING = `
  document.getAnimations().forEach((a) => { try { a.finish(); } catch (e) { /* an endless one */ } });
  const el = document.activeElement; if (!el || el === document.body) return null;
  const cands = [el, el.nextElementSibling, el.closest('label') && el.closest('label').querySelector('.choice-body, .cat-body, .rv-vb, span'), el.matches('.lm-slider') ? el.querySelector('.lm-thumb') : null].filter(Boolean);
  let best = null;
  for (const c of cands) { const cs = getComputedStyle(c); const w = parseFloat(cs.outlineWidth) || 0; if ((cs.outlineStyle !== 'none' && w >= 2) || (cs.boxShadow !== 'none' && /rgb/.test(cs.boxShadow) && c !== el)) { best = { c, w: w || 2, off: parseFloat(cs.outlineOffset) || 0, outline: cs.outlineStyle !== 'none' }; break; } }
  const label = (el.getAttribute('aria-label') || el.textContent || el.className).toString().trim().replace(/\\s+/g, ' ').slice(0, 40);
  if (!best) return { el: el.tagName.toLowerCase() + ':' + label, why: 'no ring' };
  const r = best.c.getBoundingClientRect(), grow = best.outline ? best.w + best.off : 3;
  const ring = { l: r.left - grow, t: r.top - grow, r: r.right + grow, b: r.bottom + grow };
  for (let a = best.c.parentElement; a && a !== document.documentElement; a = a.parentElement) {
    const s = getComputedStyle(a);
    if (!/hidden|clip|auto|scroll/.test(s.overflowX + s.overflowY)) continue;
    const ar = a.getBoundingClientRect();
    const L = ar.left + (parseFloat(s.borderLeftWidth) || 0), R = ar.right - (parseFloat(s.borderRightWidth) || 0), T = ar.top + (parseFloat(s.borderTopWidth) || 0), B = ar.bottom - (parseFloat(s.borderBottomWidth) || 0);
    const x = /hidden|clip|auto|scroll/.test(s.overflowX), y = /hidden|clip/.test(s.overflowY);
    if ((x && (ring.l < L - 0.5 || ring.r > R + 0.5)) || (y && (ring.t < T - 0.5 || ring.b > B + 0.5))) return { el: el.tagName.toLowerCase() + ':' + label, why: 'cut off by ' + a.tagName.toLowerCase() + '.' + String(a.className).slice(0, 24) };
  }
  return ring.l < -0.5 || ring.r > innerWidth + 0.5 ? { el: el.tagName.toLowerCase() + ':' + label, why: 'outside the screen' } : null;`;

// the labels of the pattern map: contrast against what is really behind them, and whether anything fades the words
const PMAP = `
  document.getAnimations().forEach((a) => { try { a.finish(); } catch (e) { /* an endless one */ } });
  const px = (v) => { const m = /rgba?\\(([^)]+)\\)/.exec(v); if (!m) return null; const a = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return { r: a[0], g: a[1], b: a[2], a: a.length > 3 ? a[3] : 1 }; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const out = [];
  for (const b of document.querySelectorAll('.pmap-bar')) {
    const span = b.querySelector('span') || b;
    const chain = []; for (let e = span; e; e = e.parentElement) chain.push(e);
    let bg = { r: 255, g: 255, b: 255 }, op = 1;
    for (const e of chain.reverse()) { const cs = getComputedStyle(e); op *= parseFloat(cs.opacity); const c = px(cs.backgroundColor); if (c && c.a > 0) bg = { r: bg.r * (1 - c.a) + c.r * c.a, g: bg.g * (1 - c.a) + c.g * c.a, b: bg.b * (1 - c.a) + c.b * c.a }; }
    const fg = px(getComputedStyle(span).color), a = fg.a * op;
    const mix = { r: fg.r * a + bg.r * (1 - a), g: fg.g * a + bg.g * (1 - a), b: fg.b * a + bg.b * (1 - a) };
    const l1 = lum(mix), l2 = lum(bg);
    out.push({ strength: b.className.replace('pmap-bar ', ''), ratio: Math.round((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05) * 100) / 100, opacity: op });
  }
  return out;`;

const web = await serveWeb();
const chrome = await launch();

// the steps from the first screen to the results; every state is looked at
async function walk(width, dark) {
  const tag = `${width}${dark ? ' dark' : ' light'}`;
  const touch = width < 900 || width === 1180;                         // 1180 is a tablet held wide: a touch screen with the labels in the header, and the chat beside the page
  const p = await chrome.page({ width, height: width < 600 ? 812 : 900, dark, touch });
  const probe = async (where) => {
    const r = await p.eval(PROBE);
    ok(r.sw <= r.iw && r.side.length === 0, `${tag}, ${where}: nothing sticks out sideways (page ${r.sw} of ${r.iw} px) ${r.side.join(' | ')}`);
    ok(r.clipped.length === 0, `${tag}, ${where}: no text is cut off ${r.clipped.join(' | ')}`);
    const all = await p.eval(TARGETS);
    const over = [];
    const top = all.filter((t) => t.hit);                               // what can really be pressed: not what lies under a drawer or a queue, and not the round Ask Felixa button that floats over the page on purpose
    for (let i = 0; i < top.length; i++) for (let j = i + 1; j < top.length; j++) {
      const a = top[i], b = top[j];
      const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
      if (ox > 4 && oy > 4) over.push(`${a.name} / ${b.name}`);
    }
    ok(over.length === 0, `${tag}, ${where}: no two controls on top of each other (${over.slice(0, 3).join(' | ')})`);
    const spill = all.filter((t) => t.spills && t.mine);
    ok(spill.length === 0, `${tag}, ${where}: the words of every control stay inside it (${spill.slice(0, 3).map((t) => t.name).join(' | ')})`);
    if (touch) {
      const small = all.filter((t) => (t.bar ? t.w < 24 - 0.5 || t.h < 44 - 0.5 : t.w < 43.5 || t.h < 43.5) && t.mine);
      ok(small.length === 0, `${tag}, ${where}: every control is at least 44 px (${small.length}: ${small.slice(0, 4).map((t) => `${t.name} ${t.w}x${t.h}`).join(' | ')})`);
    }
  };
  const hash = () => p.eval(`return location.hash`);
  const click = (txt) => p.eval(`const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)}) && !x.disabled && x.offsetParent !== null); if (b) b.click(); return !!b;`);
  for (let k = 0; k < 3; k++) {                                       // a start that fails is tried again
    await p.goto(web.url); await sleep(500);
    if (await p.eval(`return [...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat'))`)) break;
  }
  await probe('upload');
  await click('Paste text'); await sleep(300); await probe('paste text'); await click('Upload a file'); await sleep(200);
  await click('Try the sample chat'); await sleep(900); await probe('chat loaded');
  for (const want of ['#timeframe', '#volume', '#context', '#focus', '#sensitivity', '#engine', '#review']) {
    // The Engine step used to hold the person (Next was off until a cloud tick was given), which is where Word rules were picked. Next is on everywhere now (free navigation, 2026-11-03), so Word rules are picked as soon as the Engine step is shown.
    for (let i = 0; i < 50; i++) { await click('Next'); await sleep(200); if ((await hash()) === '#engine') { await p.eval(`document.querySelector('input[name=eng][value=rules]')?.click(); return 1`); await sleep(200); } if ((await hash()) === want) break; }
    await sleep(300); await probe(want.slice(1));
  }
  await click('Run');
  for (let i = 0; i < 80; i++) { await sleep(300); if (await p.eval(`return !!document.querySelector('article.flag')`)) break; }
  await sleep(900);
  await probe('results');
  await p.eval(`document.querySelectorAll('#main details').forEach((d) => { d.open = true; }); return 1`); await sleep(500);
  await probe('results, all open');
  // the pattern map, the timeline
  const pm = await p.eval(PMAP);
  ok(pm.length >= 4 && new Set(pm.map((x) => x.strength)).size >= 3, `${tag}: the pattern map has bars of several strengths (${pm.length} bars)`);
  ok(pm.every((x) => x.ratio >= 4.5 && x.opacity === 1), `${tag}: every pattern map label is at least 4.5 to 1 and not faded (${pm.filter((x) => x.ratio < 4.5 || x.opacity < 1).map((x) => `${x.strength} ${x.ratio} op ${x.opacity}`).join(', ')})`);
  if (SHOTS) { await p.eval(`window.scrollTo(0, 0); return 1`); await p.shot(join(SHOTS, `results-${width}-${dark ? 'dark' : 'light'}.png`)); }
  // keep the order of the next states: the card review, the chat, the help, the Review queue
  await p.eval(`document.querySelector('.rv-open-btn')?.click(); return 1`); await sleep(400); await probe('card review');
  await p.eval(`document.querySelector('.chat-launcher')?.click(); return 1`); await sleep(700); await probe('chat');
  await p.key('Escape'); await sleep(300);
  await p.eval(`document.querySelector('#btn-help')?.click(); return 1`); await sleep(600); await probe('help');
  await p.key('Escape'); await sleep(300);
  await p.eval(`document.querySelector('.rv-start')?.click(); return 1`); await sleep(900); await probe('review queue');
  await p.key('Escape'); await sleep(300);
  // the focus ring at every stop of the Tab key, from the top of the results
  await p.eval(`document.activeElement.blur(); window.scrollTo(0, 0); return 1`);
  const rings = [];
  for (let i = 0; i < 60; i++) { await p.key('Tab'); const r = await p.eval(RING); if (r) rings.push(r); }
  ok(rings.length === 0, `${tag}: every stop of the Tab key shows a whole focus ring (${rings.slice(0, 3).map((r) => `${r.el}: ${r.why}`).join(' | ')})`);
  ok(p.logs.length === 0, `${tag}: no errors in the page (${p.logs.join(' | ')})`);
  await p.close();
}

try {
  const combos = [];
  for (const width of [320, 360, 375, 768, 1180, 1280]) for (const dark of [false, true]) combos.push([width, dark]);          // 360 is the usual Android phone (it was left out before)
  for (let i = 0; i < combos.length; i += 5) await Promise.all(combos.slice(i, i + 5).map(([w, d]) => walk(w, d)));
} finally { await chrome.close(); web.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} look checks${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
