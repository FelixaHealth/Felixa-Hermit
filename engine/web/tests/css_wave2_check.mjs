// Long names, big text and the paper, with a real Chrome (audit FRONT-08, FRONT-09, FRONT-10 and FRONT-13: the style sheets).
//   * FRONT-08: a speaker name of 26 letters or more, a name of 36 letters with no space at all, and a long word in every sentence of the result. At 320, 360, 375, 768 and 1280 px, light and dark:
//     nothing sticks out sideways, no card cuts its content (the cards have overflow hidden, which look_check.mjs leaves out), no text is cut off, no text is printed on top of other text.
//   * FRONT-10: the same at 125, 150, 175 and 200 percent text size on a phone (320, 360, 375 px), and at 150 and 200 percent on a tablet and a laptop (768, 1280 px).
//   * Every walk also keeps the touch size (44 px on a phone) and, at the end, a whole focus ring at every stop of the Tab key.
//   * FRONT-13: the results are printed to PDF (A4 and Letter) with one pattern for every number of steps from 2 to 14. The text of a picture is 7 pt or more up to 6 steps, a title is on the same page
//     as its picture (up to 4 steps; from 5 steps it may be on the page before, wave 3), a pattern of 7 steps or more has no picture on paper (and says so), and nothing in the whole report is under 7 pt.
//   * FRONT-09: a span with the class no-print inside an answer card or the subtitle of the timeline is not on paper.
// It uses the fake backend (?mock=1) and serves the web folder itself on a free port of 127.0.0.1. PTB_WEB_ROOT points it at another copy of the web folder (the old one: the checks must fail there).
// Run: node web/tests/css_wave2_check.mjs     (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check; PTB_PRINT_KEEP=folder keeps the PDFs; PTB_CSS_QUICK=1 runs a smaller matrix)
// When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { findChrome, launch, PAPER, sleep } from './chrome_pdf.mjs';
import { lastInk, overlaps, pageText, readPdf } from './pdf_text.mjs';
import { serveWeb, WEB_ROOT as ROOT } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m) => { count++; if (!c) { bad++; console.log('FAIL', m); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const QUICK = !!process.env.PTB_CSS_QUICK;
const KEEP = process.env.PTB_PRINT_KEEP || '';
if (KEEP) mkdirSync(KEEP, { recursive: true });

// ---------- the data: the mock result and chat with long names in it ----------
const NAMES = {
  spaced: ['Alexandrina Montgomery-Smithson', 'Priscilla Featherstonhaugh-Wo', 'Bartholomew Fitzwilliam-Cholmondeley'],           // 26 letters and more, with spaces and a hyphen (the case of the audit)
  lastword: ['Alexander Featherstonhaugh', 'Priscilla Featherstonhaugh', 'Bartholomew Cholmondeleyson'],                              // the last word is long: it sat against the date of a message
  unbroken: ['Wolfeschlegelsteinhausenbergerdorff', 'xX_darkangel_gamer_1999_Xx_the_third', 'Maximilianoalexandrovichsmithjohnsonx'],    // no space, no hyphen: it can only be broken in the middle of the word
};
const TOKEN = 'Wolfeschlegelsteinhausenberger';
const SKIP = new Set(['id', 'key', 'upload_id', 'state', 'type', 'role', 'confidence', 'source', 'kind', 'category_id', 'pattern_id', 'at', 'period', 'first_at', 'last_at', 'from', 'to', 'stage', 'name_key', 'level_name', 'title', 'filename', 'format']);
const raw = (f) => JSON.parse(readFileSync(join(ROOT, 'mock', f), 'utf8'));
function withNames(set) {
  const n = NAMES[set], sub = (t) => t.replace(/\bMaya\b/g, n[0]).replace(/\bPriya\b/g, n[1]).replace(/\bJonas\b/g, n[2]);
  return { 'mock/result.json': sub(JSON.stringify(raw('result.json'))), 'mock/upload.json': sub(JSON.stringify(raw('upload.json'))) };
}
// a long word with no space goes into every sentence of the result, and every name is that word
function fuzz() {
  const walk = (v, key) => {
    if (Array.isArray(v)) return v.map((x) => walk(x, key));
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x, k)]));
    if (typeof v === 'string' && !SKIP.has(key)) {
      if (['actor', 'target', 'who', 'asking', 'answering'].includes(key) && v.length < 24 && /^[A-Z][a-z]+$/.test(v)) return TOKEN;
      if (v.length > 24 && /\s/.test(v) && !/^\d{4}-/.test(v)) { const i = v.indexOf(' ', Math.floor(v.length / 2)); return i > 0 ? `${v.slice(0, i)} ${TOKEN}${v.slice(i)}` : v; }
    }
    return v;
  };
  const names = { Maya: TOKEN, Priya: `${TOKEN}-2`, Jonas: `${TOKEN}-3` }, sub = (t) => t.replace(/\b(Maya|Priya|Jonas)\b/g, (m) => names[m]);
  return { 'mock/result.json': sub(JSON.stringify(walk(raw('result.json'), ''))), 'mock/upload.json': sub(JSON.stringify(raw('upload.json'))) };
}
// one pattern for every number of steps from 2 to 14: two speakers, quotes of two lines like the real ones
function stepsResult() {
  const r = raw('result.json'), base = r.patterns[0], st = base.mechanism.steps, pats = [];
  for (let k = 2; k <= 14; k++) {
    const p = JSON.parse(JSON.stringify(base));
    Object.assign(p, { id: `S${k}`, key: `steps_${k}`, name: `Pattern with ${k} steps`, min_level: 1, strength: 3, confidence: 'likely', roles: { asking: 'Marcus', answering: 'Priya' } });
    p.mechanism.steps = Array.from({ length: k }, (_, i) => ({ ...st[i % st.length], n: 10 + i, who: ['Marcus', 'Priya'][i % 2], role: ['asking', 'answering'][i % 2], excerpt: `Quote ${i + 1} of ${k}: asking again about the handover notes today please`, what_happens: ['Asks for something.', 'Says no or not now.', 'Says what the no costs them.'][i % 3], type: ['ask', 'limit', 'guilt'][i % 3] }));
    p.mechanism.loop = k >= 4 ? { repeats: 2, from_n: 12, to_n: 10 + k - 1 } : null;
    pats.push(p);
  }
  r.patterns = pats; r.pattern_map = pats.map((p) => ({ pattern_id: p.id, key: p.key, strength: p.strength, from_n: 10, to_n: 10 + p.mechanism.steps.length - 1 })); r.flags = r.flags.slice(0, 2);
  return { 'mock/result.json': JSON.stringify(r) };
}

// ---------- what is looked at in the page ----------
const PROBE = `
  document.getAnimations().forEach((a) => { try { a.finish(); } catch (e) { /* an endless one */ } });
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const scroller = (e) => { for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
  const nm = (e) => e.tagName.toLowerCase() + '.' + String(e.className.baseVal ?? e.className).split(' ')[0];
  const side = [];
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('.sr-only, .skip') || (e.closest('svg') && e.tagName !== 'svg')) continue;
    if (!vis(e) || scroller(e)) continue;
    const r = e.getBoundingClientRect();
    if (r.right > innerWidth + 1 || r.left < -1) side.push(nm(e) + ' [' + Math.round(r.left) + ',' + Math.round(r.right) + ']');
  }
  const SKIP = '.pic-thumb, .dg-host, .hist-bars, .lens, .live-banner, .panel, .tl-b, .stage-list, .bar, .bar > div, .lm-rail, .lm-fill, .rva-bar, .rva-seg, .rv-overlay, .pv-frame, .pv-pic, .swing-grid, .logo-tile, .btn, .pmap-track, .step-num, .choice-ico, .cat-count';
  const clipped = [];
  for (const e of document.querySelectorAll('#main *, .topbar *, .setup *, #chat-root *')) {
    if (!vis(e) || e.closest('svg, .sr-only') || e.matches('.cat-subs legend')) continue;                  // that legend is for a screen reader: 1 px, clipped on purpose
    const cs = getComputedStyle(e);
    if (!/hidden|clip/.test(cs.overflowX) || cs.textOverflow === 'ellipsis' || e.scrollWidth <= e.clientWidth + 1 || e.clientWidth < 3 || e.matches(SKIP)) continue;
    clipped.push(nm(e) + ' sw' + e.scrollWidth + '/cw' + e.clientWidth);
  }
  const inCard = [];                                     // a box inside a card that is wider than the card: the card cuts it (the cards have overflow hidden for their round corners)
  for (const card of document.querySelectorAll('article.flag, article.pt-card, article.hint-card, .ans, .cat, .bp-card, .choice-body, .callout, .stat')) {
    if (!vis(card)) continue;
    const cr = card.getBoundingClientRect(), bw = parseFloat(getComputedStyle(card).borderRightWidth) || 0;
    for (const x of card.querySelectorAll('*')) {
      if (x.closest('svg, .sr-only') || !vis(x) || scroller(x)) continue;
      if (x.getBoundingClientRect().right > cr.right - bw + 1) { inCard.push(nm(card) + ' > ' + nm(x)); break; }
    }
  }
  return { sw: document.documentElement.scrollWidth, iw: innerWidth, side: side.slice(0, 4), clipped: clipped.slice(0, 4), inCard: inCard.slice(0, 4) };`;
const OVERLAP = `
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05; };
  const rects = [], walker = document.createTreeWalker(document.querySelector('#main'), NodeFilter.SHOW_TEXT);
  for (let n; (n = walker.nextNode()); ) {
    const t = n.nodeValue.trim(), el = n.parentElement;
    if (!t || !el || el.closest('svg, .sr-only, script, style, [hidden], .cat-subs legend') || !vis(el)) continue;
    let hidden = false;                                                // what is inside a closed details is not on the screen (only its own summary is), also when the details is inside another one
    for (let d = el.closest('details'); d && !hidden; d = d.parentElement && d.parentElement.closest('details')) { if (!d.open) { const sm = el.closest('summary'); if (!(sm && sm.parentElement === d)) hidden = true; } }
    if (hidden) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    for (const r of range.getClientRects()) if (r.width > 3 && r.height > 3) rects.push({ l: r.left, r: r.right, t: r.top, b: r.bottom, el, txt: t.slice(0, 24) });
  }
  const out = [];
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i], b = rects[j];
    if (a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
    const ox = Math.min(a.r, b.r) - Math.max(a.l, b.l), oy = Math.min(a.b, b.b) - Math.max(a.t, b.t);
    if (ox > 2 && oy > Math.min(a.b - a.t, b.b - b.t) * 0.4) out.push(a.txt + ' / ' + b.txt);
  }
  return out.slice(0, 4);`;
// the things a finger can press, and how big they are (the same as in look_check.mjs)
const TARGETS = `
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const sel = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=slider]';
  const out = [], seen = new Set();
  for (const e of document.querySelectorAll(sel)) {
    if (e.closest('.sr-only')) continue;
    let t = e;
    if (e.tagName === 'INPUT' && (e.type === 'checkbox' || e.type === 'radio')) { const lab = e.closest('label'); if (lab) t = lab; }
    if (seen.has(t) || !vis(t)) continue; seen.add(t);
    const r = t.getBoundingClientRect();
    if (t.tagName === 'A' && getComputedStyle(t).display === 'inline') continue;
    out.push({ name: (t.tagName.toLowerCase() + '.' + String(t.className).split(' ')[0] + ' ' + (t.getAttribute('aria-label') || t.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 30)), w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, bar: t.matches('.tl-b'), mine: !t.matches('.pic-actions .btn, .pv-acts .btn, .pv-acts .input, .pv-seg span, .pv-foot .btn, .pic-btn') });
  }
  return out;`;
// the focus ring of the element that has the focus now: is there one, and is it whole? (the same as in look_check.mjs)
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

// ---------- the walk: from the first screen to the results, every state is looked at ----------
const servers = new Map();
async function serverFor(key, files) {
  if (!servers.has(key)) { const w = await serveWeb(); for (const [path, text] of Object.entries(files)) w.override(path, text); servers.set(key, w); }
  return servers.get(key);
}
const chrome = await launch();
async function walk({ set, files, width, dark = false, zoom = 100, extras = false, rings = false }) {
  const web = await serverFor(set, files);
  const touch = width < 800, tag = `${set} ${width}px ${zoom}% ${dark ? 'dark' : 'light'}`;
  const p = await chrome.page({ width, height: width < 600 ? 812 : 900, dark, touch });
  const click = (txt) => p.eval(`const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(${JSON.stringify(txt)}) && !x.disabled && x.offsetParent !== null); if (b) b.click(); return !!b;`);
  const hash = () => p.eval('return location.hash');
  const look = async (where, { overlap = true } = {}) => {
    const r = await p.eval(PROBE);
    ok(r.sw <= r.iw && r.side.length === 0, `${tag}, ${where}: nothing sticks out sideways (page ${r.sw} of ${r.iw} px) ${r.side.join(' | ')}`);
    ok(r.inCard.length === 0, `${tag}, ${where}: no card cuts what is in it ${r.inCard.join(' | ')}`);
    ok(r.clipped.length === 0, `${tag}, ${where}: no text is cut off ${r.clipped.join(' | ')}`);
    if (overlap) { const o = await p.eval(OVERLAP); ok(o.length === 0, `${tag}, ${where}: no text is printed on top of other text (${o.join(' | ')})`); }
    if (touch) {
      const small = (await p.eval(TARGETS)).filter((t) => (t.bar ? t.w < 23.5 || t.h < 43.5 : t.w < 43.5 || t.h < 43.5) && t.mine);
      ok(small.length === 0, `${tag}, ${where}: every control is at least 44 px (${small.length}: ${small.slice(0, 3).map((t) => `${t.name} ${t.w}x${t.h}`).join(' | ')})`);
    }
  };
  for (let k = 0; k < 3; k++) { await p.goto(web.url); await sleep(500); if (await p.eval(`return [...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat'))`)) break; }
  if (zoom !== 100) { await p.eval(`document.documentElement.style.fontSize = '${zoom}%'; return 1`); await sleep(250); }
  await click('Try the sample chat'); await sleep(900); await look('chat loaded');
  if (await p.eval(`const t = document.querySelector('.setup-toggle'); if (t && t.offsetParent !== null) { t.click(); return true; } return false`)) { await sleep(300); await look('your setup, open'); await p.eval(`document.querySelector('.setup-toggle')?.click(); return 1`); await sleep(200); }       // the summary of the setup is folded on a phone
  for (const want of ['#timeframe', '#volume', '#context', '#focus', '#sensitivity', '#engine', '#review']) {
    // Next is on at every step now (free navigation, 2026-11-03), so Word rules are picked as soon as the Engine step is shown (it used to be where Next waited for a cloud tick)
    for (let i = 0; i < 50; i++) { await click('Next'); await sleep(200); if ((await hash()) === '#engine') { await p.eval(`document.querySelector('input[name=eng][value=rules]')?.click(); return 1`); await sleep(200); } if ((await hash()) === want) break; }
    await sleep(300);
    if (want === '#volume') { await p.eval(`document.querySelector('button[name=volpick]')?.click(); return 1`); await sleep(300); }     // "Latest messages": the number box and the quick picks are there
    if (want === '#focus') { await p.eval(`document.querySelector('.cat-toggle')?.click(); return 1`); await sleep(250); }
    await look(want.slice(1));
  }
  await click('Run');
  for (let i = 0; i < 80; i++) { await sleep(300); if (await p.eval(`return !!document.querySelector('article.flag')`)) break; }
  await sleep(900);
  await look('results');
  await p.eval(`document.querySelectorAll('#main details').forEach((d) => { d.open = true; }); return 1`); await sleep(600);
  await look('results, all open');
  if (extras) {
    await p.eval(`document.querySelector('.rv-open-btn')?.click(); return 1`); await sleep(400); await look('card review', { overlap: false });
    await p.eval(`document.querySelector('.chat-launcher')?.click(); return 1`); await sleep(700); await look('chat', { overlap: false }); await p.key('Escape'); await sleep(300);
    await p.eval(`document.querySelector('#btn-help')?.click(); return 1`); await sleep(600); await look('help', { overlap: false }); await p.key('Escape'); await sleep(300);
    await p.eval(`document.querySelector('.rv-start')?.click(); return 1`); await sleep(900); await look('review queue', { overlap: false }); await p.key('Escape'); await sleep(300);
  }
  if (rings) {
    await p.eval(`document.activeElement.blur(); window.scrollTo(0, 0); return 1`);
    const bad2 = [];
    for (let i = 0; i < 45; i++) { await p.key('Tab'); const r = await p.eval(RING); if (r) bad2.push(r); }
    ok(bad2.length === 0, `${tag}: every stop of the Tab key shows a whole focus ring (${bad2.slice(0, 3).map((r) => `${r.el}: ${r.why}`).join(' | ')})`);
  }
  ok(p.logs.length === 0, `${tag}: no errors in the page (${p.logs.join(' | ')})`);
  await p.close();
}

try {
  const data = { spaced: withNames('spaced'), lastword: withNames('lastword'), unbroken: withNames('unbroken'), fuzz: fuzz() };
  const jobs = [];
  const add = (set, width, o = {}) => jobs.push({ set, files: data[set], width, ...o });
  // FRONT-08: long names, at the normal text size
  for (const w of QUICK ? [320] : [320, 360, 375]) for (const s of ['spaced', 'lastword', 'unbroken']) add(s, w);
  add('fuzz', 320, { rings: true, extras: true }); add('fuzz', 375, { extras: true }); add('fuzz', 320, { dark: true, rings: true });
  if (!QUICK) { add('fuzz', 360); add('fuzz', 768); add('fuzz', 1280, { rings: true }); add('spaced', 768, { dark: true }); add('spaced', 1280, { dark: true }); add('fuzz', 375, { dark: true }); }
  // FRONT-10: big text on a phone, with the sample names and with the long words
  for (const z of QUICK ? [200] : [125, 150, 175, 200]) { add('spaced', 375, { zoom: z }); add('fuzz', 320, { zoom: z }); }
  if (!QUICK) { add('spaced', 360, { zoom: 200, dark: true }); add('spaced', 320, { zoom: 150 }); add('fuzz', 375, { zoom: 175 }); add('spaced', 768, { zoom: 150 }); add('spaced', 1280, { zoom: 200 }); add('fuzz', 768, { zoom: 200 }); add('spaced', 375, { zoom: 200, extras: true }); add('spaced', 320, { zoom: 150, extras: true }); }
  for (let i = 0; i < jobs.length; i += 5) await Promise.all(jobs.slice(i, i + 5).map(walk));

  // ---------- FRONT-13 and FRONT-09: the paper ----------
  const web = await serveWeb(); web.override('mock/result.json', stepsResult()['mock/result.json']);
  const GO = `
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
    for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
    click('Try the sample chat'); await sleep(700);
    location.hash = '#engine'; await sleep(400);
    const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => r.value === 'rules'); if (pick) { pick.click(); await sleep(250); }
    click('Next'); await sleep(250);
    const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); if (run) run.click();
    for (let i = 0; i < 80; i++) { await sleep(300); if (document.querySelector('article.flag')) break; }
    await sleep(900);
    const s = document.querySelector('#main [role=slider]'); s.focus(); return 1;`;
  const p = await chrome.page({ width: 1280, height: 900 });         // the paper is laid out by Chrome itself (Page.printToPDF), at the width of the paper, from the picture that the screen drew
  await p.goto(web.url); await p.eval(GO);
  for (let i = 0; i < 3; i++) await p.key('ArrowRight');             // Level 4: every pattern is on the paper
  await sleep(700);
  // FRONT-09: the two sentences that talk about screen controls are not printed. The page puts the class no-print on a span in each of them; here the same span is put into an answer card and into the
  // subtitle of the timeline, to see that the class hides it on paper in these two places (the card is made here because the sample result has no answer card).
  await p.eval(`
    const root = document.querySelector('#main .panel-body > div');
    const box = document.createElement('div'); box.className = 'answers';
    const ans = document.createElement('div'); ans.className = 'ans ans-none';
    const line = document.createElement('p'); line.className = 'small muted'; line.append('Not detected at this level.');
    const s1 = document.createElement('span'); s1.className = 'no-print'; s1.textContent = ' ZZ-ANSWER-CARD-ONLY-ON-SCREEN'; line.append(s1);
    ans.append(line); box.append(ans); root.prepend(box);
    const t = document.querySelector('#main [data-anchor="sec:tl"] .section-title p') || document.querySelector('#main .section-title p');
    if (t) { const s2 = document.createElement('span'); s2.className = 'no-print'; s2.textContent = ' ZZ-TIMELINE-ONLY-ON-SCREEN'; t.append(s2); }
    return 1;`);
  const shown = await p.eval(`return [...document.querySelectorAll('.ans .no-print, [data-anchor="sec:tl"] .section-title .no-print')].filter((e) => e.textContent.includes('ZZ-')).map((e) => getComputedStyle(e).display)`);
  ok(shown.length === 2 && shown.every((d) => d !== 'none'), `on the screen the two test spans are there (they are hidden on paper only): ${shown.join(',')}`);
  const real = await p.eval(`return [...document.querySelectorAll('#main .no-print')].filter((e) => !e.textContent.includes('ZZ-') && e.closest('p')).map((e) => e.textContent.trim())`);     // the sentences that the page itself marks as for the screen only
  for (const paper of ['a4', 'letter']) {
    const bytes = await p.pdf(KEEP ? join(KEEP, `steps-${paper}.pdf`) : null, PAPER[paper]);
    const pages = readPdf(bytes), tag = `paper ${paper}`;
    const all = pages.flatMap((pg, i) => pg.chunks.filter((c) => c.text.trim()).map((c) => ({ ...c, page: i + 1 })));
    const text = pages.map(pageText).join('\n');
    ok(/Not detected at this level\./.test(text), `${tag}: the test card is on the paper (its sentence that is not for the screen only is there)`);
    ok(!/ZZ-ANSWER-CARD-ONLY/.test(text), `${tag}: a span with no-print inside an answer card is not on the paper`);
    ok(!/ZZ-TIMELINE-ONLY/.test(text), `${tag}: a span with no-print inside the subtitle of the timeline is not on the paper`);
    const flat = text.replace(/\s+/g, ' ');
    ok(real.every((t) => !t || !flat.includes(t)), `${tag}: the sentences that the page marks as for the screen only are not on the paper (${real.length} of them: ${real.filter((t) => t && flat.includes(t)).join(' | ')})`);
    const under = all.filter((c) => c.size < 6.99);
    ok(under.length === 0, `${tag}: nothing in the report is under 7 pt (${under.length} pieces, smallest ${under.length ? Math.min(...under.map((c) => c.size)).toFixed(2) : '-'} pt: ${under.slice(0, 3).map((c) => c.text.trim().slice(0, 14)).join(' | ')})`);
    ok(pages.every((pg) => overlaps(pg).length === 0), `${tag}: no text on top of other text`);
    const sparse = pages.map((pg, i) => [i + 1, lastInk(pg)]).filter(([i, ink]) => i < pages.length && ink < 0.2);
    ok(sparse.length === 0, `${tag}: no nearly empty page in the middle (${sparse.map(([i, ink]) => `${i} at ${Math.round(ink * 100)}%`).join(', ')})`);
    ok(pages.length <= 32, `${tag}: a report of 13 patterns is short (${pages.length} pages, at most 32; it was 34 on A4 and 36 on Letter before the pictures were left out from 7 steps)`);
    const rows = [];
    for (let k = 2; k <= 14; k++) {
      const quote = all.filter((c) => new RegExp(`Quote \\d+ of ${k}:`).test(c.text) && c.size < 9.8);              // the words of the picture (the list of messages prints them at 10 pt)
      const title = all.filter((c) => c.text.includes(`Pattern with ${k} steps`)).sort((a, b) => b.size - a.size)[0];
      const min = quote.length ? Math.min(...quote.map((c) => c.size)) : null, pic = [...new Set(quote.map((c) => c.page))];
      rows.push(`${k}: ${min == null ? 'no picture' : `${min.toFixed(1)} pt on page ${pic.join(',')}`}, title on page ${title ? title.page : '?'}`);
      if (k <= 6) {
        ok(min != null && min >= 6.99, `${tag}, ${k} steps: the text of the picture is 7 pt or more (${min == null ? 'no picture' : `${min.toFixed(2)} pt`})`);
        if (k <= 4) ok(title && pic.length === 1 && pic[0] === title.page, `${tag}, ${k} steps: the title is on the same page as its picture (title page ${title && title.page}, picture page ${pic.join(',')})`);       // from 5 steps the head and the picture are a page together: the title may be on the page before (wave 3, P-02)
        else ok(pic.length === 1, `${tag}, ${k} steps: the picture is whole on one page (pages ${pic.join(',')})`);
      } else {
        ok(min == null, `${tag}, ${k} steps: no picture on paper (it would be under 7 pt)`);
        const rowsOnPaper = all.filter((c) => new RegExp(`Quote \\d+ of ${k}:`).test(c.text)).length;
        ok(rowsOnPaper >= k, `${tag}, ${k} steps: all ${k} steps are in the list of messages (${rowsOnPaper} found)`);
      }
    }
    ok(/Too many steps for a picture on paper/.test(text), `${tag}: a pattern without a picture says why`);
    if (process.env.PTB_UI_VERBOSE) console.log(`${tag}: ${pages.length} pages; ${rows.join('; ')}`);
  }
  await p.close();
  // The words of a picture are 12.5 px on paper (11 and 12 px on the screen): none of them may go past the right side of its own box. (The lines were wrapped for the screen sizes; a line is never wider than its box minus 12 px.)
  const q = await chrome.page({ width: 1280, height: 900 });
  await q.goto(web.url); await q.eval(GO);
  for (let i = 0; i < 3; i++) await q.key('ArrowRight');
  await sleep(500); await q.media('print'); await sleep(600);
  const fit = await q.eval(`
    let checked = 0; const over = [];
    for (const svg of document.querySelectorAll('.pt-card svg.dg')) {
      if (!svg.getBoundingClientRect().width) continue;
      for (const g of svg.querySelectorAll('g.dg-step')) {
        const node = g.querySelector('rect.dg-node'); if (!node) continue;
        const nb = node.getBBox();
        for (const t of g.querySelectorAll('text')) { const b = t.getBBox(); checked++; if (b.x + b.width > nb.x + nb.width - 1 || b.x < nb.x + 1) over.push((t.textContent || '').slice(0, 28)); }
      }
    }
    return { checked, over: over.slice(0, 4), sizes: [...new Set([...document.querySelectorAll('.pt-card svg.dg text')].filter((t) => t.getBoundingClientRect().width).map((t) => getComputedStyle(t).fontSize))].join(',') };`);
  ok(fit.checked > 60 && fit.over.length === 0, `the words of the pictures stay inside their boxes at the paper sizes (${fit.checked} texts, sizes ${fit.sizes}; past the box: ${fit.over.join(' | ')})`);
  await q.close(); web.close();
} finally { await chrome.close(); for (const w of servers.values()) w.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} css checks (long names, big text, paper)${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
