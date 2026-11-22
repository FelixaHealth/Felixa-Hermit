// Prints the results page to a PDF with a real Chrome (the same engine as "Save as PDF") and checks the paper:
//   * no text printed on top of other text (what a page break through a grid or flex box did before)
//   * no blank page and no nearly empty page in the middle, and a page count that stays small
//   * no button, field or slider on the paper (the bars of the charts stay), no stepper, no header, no chat, no meter
//   * dark ink on white paper, also when the screen is dark (the theme button, or the dark setting of the system)
//   * no big grid or flex box in the print layout (the cause of the overprinting), and every picture of a pattern smaller than a page
//   * nothing lost: every flag and pattern name is in the PDF, and the level that was shown is written in words
// It uses the fake backend (?mock=1) and serves the web folder itself on a free port of 127.0.0.1, so it needs nothing else. PTB_WEB_ROOT points it at another copy of the web folder.
// Run: node web/tests/print_check.mjs     (PTB_CHROME sets Chrome; PTB_PRINT_KEEP=folder keeps the PDFs there; PTB_UI_VERBOSE=1 lists every check)
// Without Chrome it checks only the style sheets (the colours of the paper) and says so: check.mjs does not need Chrome.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { findChrome, launch, PAPER, sleep } from './chrome_pdf.mjs';
import { lastInk, overlaps, pageText, readPdf } from './pdf_text.mjs';
import { serveWeb, WEB_ROOT as ROOT } from './static_server.mjs';

let bad = 0, count = 0;
const ok = (c, m) => { count++; if (!c) { bad++; console.log('FAIL', m); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const css = (f) => readFileSync(join(ROOT, 'css', f), 'utf8');

// ---------- the style sheets (no Chrome needed) ----------
{
  const print = css('print.css');
  // every colour that the dark theme changes must be put back to its light value on paper, or dark ink would be printed on dark fills
  const block = (src, head) => { const i = src.indexOf(head); if (i < 0) return ''; let d = 0, j = src.indexOf('{', i); const from = j; for (; j < src.length; j++) { if (src[j] === '{') d++; else if (src[j] === '}' && --d === 0) break; } return src.slice(from + 1, j); };
  const names = (b) => [...b.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]);
  const dark = new Set();
  for (const f of ['base.css', 'patterns.css', 'review.css']) {
    const src = css(f);
    for (const n of names(block(src, ':root[data-theme="dark"]'))) dark.add(n);
    for (const n of names(block(src, ':root:not([data-theme="light"])'))) dark.add(n);
  }
  const paper = new Set(names(block(print.slice(print.indexOf('@media print')), ':root')));
  const missing = [...dark].filter((n) => !paper.has(n));
  ok(dark.size > 40 && missing.length === 0, `print css: every colour the dark theme changes is put back for the paper (missing: ${missing.join(' ')})`);
  ok(/color-scheme:\s*light\s*!important/.test(print), 'print css: the paper says it is light');
  ok(/\.panel-body > div \{ display: block !important/.test(print), 'print css: the box that the page makes a grid with its style attribute is a block on paper');
  // the light values are copied from base.css, so they must not drift apart
  const light = (src) => Object.fromEntries([...src.slice(0, src.indexOf('@media (prefers-color-scheme: dark)')).matchAll(/(--[\w-]+)\s*:\s*(#[0-9a-f]{3,8})\b/gi)].map((m) => [m[1], m[2].toLowerCase()]));
  const mine = Object.fromEntries([...print.matchAll(/(--[\w-]+)\s*:\s*(#[0-9a-f]{3,8})\s*!important/gi)].map((m) => [m[1], m[2].toLowerCase()]));
  const intended = new Set(['--paper', '--surface', '--surface-2', '--ink', '--ink-2', '--ink-3', '--line', '--line-strong']);
  const drift = [];
  for (const f of ['base.css', 'patterns.css']) for (const [k, v] of Object.entries(light(css(f)))) if (mine[k] && mine[k] !== v && !intended.has(k)) drift.push(`${k} ${v} / ${mine[k]}`);
  ok(drift.length === 0, `print css: the light colours are the same as in base.css and patterns.css (${drift.join(', ')})`);
}

// ---------- a real Chrome ----------
if (!findChrome()) { console.log(`${bad ? 'FAILED' : 'ok'}: ${count} style sheet checks. The page checks were skipped: Chrome was not found (set PTB_CHROME to its path)`); process.exit(bad ? 1 : 0); }

const web = await serveWeb();
const PAGE = web.url;
const KEEP = process.env.PTB_PRINT_KEEP || '';
if (KEEP) mkdirSync(KEEP, { recursive: true });

const GO = `
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (txt) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(txt) && !x.disabled && x.offsetParent !== null); if (b) { b.click(); return true; } return false; };
  for (let i = 0; i < 40 && ![...document.querySelectorAll('button')].some((b) => b.textContent.includes('Try the sample chat')); i++) await sleep(150);
  click('Try the sample chat'); await sleep(700);
  location.hash = '#engine'; await sleep(400);
  const pick = [...document.querySelectorAll('input[type="radio"]')].find((r) => r.value === 'rules');
  if (pick) { pick.click(); await sleep(250); }
  click('Next'); await sleep(250);
  const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run'));
  if (run) run.click();
  for (let i = 0; i < 80; i++) { await sleep(300); if (document.querySelector('article.flag')) break; }
  await sleep(900);
  return { flags: document.querySelectorAll('article.flag').length };`;
async function results(p, { theme = '', level = 0 } = {}) {
  for (let i = 0; i < 3; i++) {                                         // a start that fails is tried again
    await p.goto(PAGE);
    if (theme) await p.eval(`document.documentElement.setAttribute('data-theme', ${JSON.stringify(theme)}); return 1`);
    const r = await p.eval(GO);
    if (r && r.flags) {
      if (level) {                                                      // move the meter on the results page: no new run
        await p.eval(`document.querySelector('#main [role=slider]').focus(); return 1`);
        const cur = Number(await p.eval(`return document.querySelector('#main [role=slider]').getAttribute('aria-valuenow')`));
        for (let k = 0; k < Math.abs(level - cur); k++) await p.key(level > cur ? 'ArrowRight' : 'ArrowLeft');
        await sleep(600);
      }
      return r;
    }
  }
  throw new Error('the results did not show');
}

// what the page looks like on paper, with the print style sheet on (the emulation keeps the screen width, so only the kinds of boxes and the colours count, not the wrapping)
const PAPER_DOM = `
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const label = (e) => (e.getAttribute('aria-label') || e.textContent || e.className).toString().trim().replace(/\\s+/g, ' ').slice(0, 50);
  const controls = [...document.querySelectorAll('button, [role=slider], input, select, textarea, a[href], [role=button]')].filter((e) => vis(e) && !e.matches('.tl-b, .pmap-bar')).map((e) => e.tagName.toLowerCase() + ':' + label(e));
  const shown = (sel) => [...document.querySelectorAll(sel)].some(vis);
  const frame = { topbar: shown('header.topbar'), stepper: shown('#stepper'), setup: shown('#setup'), chat: shown('#chat-root *'), meter: shown('#main .lens, #main [role=slider]'), strip: shown('.privacy-strip') };
  const big = [...document.querySelectorAll('#main *')].filter((e) => !e.closest('svg') && vis(e) && /grid|flex/.test(getComputedStyle(e).display) && e.getBoundingClientRect().height > 250).map((e) => e.tagName.toLowerCase() + '.' + String(e.className).slice(0, 30) + ' ' + getComputedStyle(e).display + ' ' + Math.round(e.getBoundingClientRect().height));
  const svgs = [...document.querySelectorAll('svg.dg')].filter(vis).map((s) => Math.round(s.getBoundingClientRect().height));
  const px = (v) => { const m = /rgba?\\(([^)]+)\\)/.exec(v); if (!m) return null; const a = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return { r: a[0], g: a[1], b: a[2], a: a.length > 3 ? a[3] : 1 }; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const behind = (el) => { let bg = { r: 255, g: 255, b: 255 }; const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e); for (const e of chain.reverse()) { const c = px(getComputedStyle(e).backgroundColor); if (c && c.a > 0) bg = { r: bg.r * (1 - c.a) + c.r * c.a, g: bg.g * (1 - c.a) + c.g * c.a, b: bg.b * (1 - c.a) + c.b * c.a }; } return bg; };
  const poor = [];
  const walker = document.createTreeWalker(document.querySelector('#main'), NodeFilter.SHOW_TEXT);
  for (let n; (n = walker.nextNode()); ) {
    const t = n.nodeValue.trim(); const el = n.parentElement;
    if (!t || !el || el.closest('svg, .sr-only, [aria-hidden=true]') || !vis(el)) continue;
    const cs = getComputedStyle(el), fg = px(cs.color); if (!fg) continue;
    if (/gradient/.test(getComputedStyle(el).backgroundImage) || [...(function* () { for (let e = el; e; e = e.parentElement) yield e; })()].some((e) => /gradient/.test(getComputedStyle(e).backgroundImage) && px(getComputedStyle(e).backgroundColor) === null)) continue;
    const o = [...(function* () { for (let e = el; e; e = e.parentElement) yield parseFloat(getComputedStyle(e).opacity); })()].reduce((a, b) => a * b, 1);
    const bg = behind(el), l1 = lum({ r: fg.r * fg.a * o + bg.r * (1 - fg.a * o), g: fg.g * fg.a * o + bg.g * (1 - fg.a * o), b: fg.b * fg.a * o + bg.b * (1 - fg.a * o) }), l2 = lum(bg);
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    if (ratio < 4.5) poor.push(ratio.toFixed(2) + ' ' + t.slice(0, 40) + ' [' + String(el.className).slice(0, 24) + ']');
  }
  const names = [...document.querySelectorAll('article.flag h3, article.flag h4, article.pt-card h3, article.pt-card h4')].filter(vis).map((e) => e.textContent.trim());
  return { controls, frame, big, svgs, poor, names, bodyBg: getComputedStyle(document.body).backgroundColor, level: /Shown at (Level \\d)/.exec(document.querySelector('.print-head')?.textContent || '')?.[1] || '' };`;

const norm = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '');

const chrome = await launch();
try {
  // the reader of PDFs is tried on two made-up pages first: one where a box is split by a page break the way the old report was (text over text), and one that is clean
  {
    const p = await chrome.page({ width: 800, height: 900 });
    const page = (body) => `data:text/html;charset=utf-8,${encodeURIComponent(`<!doctype html><meta charset=utf-8><style>body{margin:0;font:16px/1.4 sans-serif}.a{position:absolute;left:40px;width:300px}</style>${body}`)}`;
    await p.goto(page('<div class="a" style="top:100px">The first line of the first box</div><div class="a" style="top:104px;left:60px">Another line printed over it</div><p style="margin-top:300px">Plain text below.</p>'));
    const dirty = readPdf(await p.pdf(null, PAPER.a4));
    ok(dirty.length === 1 && overlaps(dirty[0]).length > 0, 'the overlap finder sees text printed over text');
    await p.goto(page('<div class="a" style="top:100px">The first line of the first box</div><div class="a" style="top:140px">Another line below it</div><p style="margin-top:300px">Plain text below.</p>'));
    const clean = readPdf(await p.pdf(null, PAPER.a4));
    ok(clean.length === 1 && overlaps(clean[0]).length === 0 && /Another line below it/.test(pageText(clean[0])), 'the overlap finder is quiet on clean text, and reads the words');
    await p.close();
  }
  // a result that is much longer than any real one: a flag with 30 messages (a card taller than a page) and a pattern with 14 steps (the most there can be)
  const extreme = (() => {
    const r = JSON.parse(readFileSync(join(ROOT, 'mock', 'result.json'), 'utf8'));
    const f = r.flags[0], e0 = f.evidence[0];
    f.evidence = Array.from({ length: 30 }, (_, i) => ({ ...e0, n: 3 + i, text: `Made-up message number ${i + 1} that is a bit long, so that the card is taller than a page and has to go on over the next one.` }));
    const pat = JSON.parse(JSON.stringify(r.patterns[0])), st = pat.mechanism.steps;
    pat.mechanism.steps = Array.from({ length: 14 }, (_, i) => ({ ...st[i % st.length], n: 10 + i, who: ['Marcus', 'Priya'][i % 2], role: ['asking', 'answering'][i % 2], excerpt: `Made-up step ${i + 1} of a very long pattern` }));
    Object.assign(pat, { name: 'A very long made-up pattern', id: 'pt_long', key: 'long_pattern' });
    r.patterns.splice(1, 0, pat);
    return JSON.stringify(r);
  })();
  const CASES = [
    { id: 'a4-light', paper: 'a4', theme: '', dark: false, level: 0 },
    { id: 'a4-extreme', paper: 'a4', theme: '', dark: false, level: 0, extreme: true },
    { id: 'letter-dark-theme', paper: 'letter', theme: 'dark', dark: false, level: 0 },
    { id: 'a4-dark-system-level4', paper: 'a4', theme: '', dark: true, level: 4 },
  ];
  for (const c of CASES) {
    const p = await chrome.page({ width: 1000, height: 1300, dark: c.dark });
    web.override('mock/result.json', c.extreme ? extreme : null);
    await results(p, { theme: c.theme, level: c.level });
    await p.media('print'); await sleep(500);
    const dom = await p.eval(PAPER_DOM);
    const bytes = await p.pdf(KEEP ? join(KEEP, `${c.id}.pdf`) : null, PAPER[c.paper]);
    const pages = readPdf(bytes);
    const tag = `${c.id}`;
    const bad2 = pages.map((pg, i) => [i + 1, overlaps(pg)]).filter(([, o]) => o.length);
    ok(pages.length > 3, `${tag}: the PDF has pages (${pages.length})`);
    ok(bad2.length === 0, `${tag}: no text on top of other text (pages ${bad2.map(([i, o]) => `${i}: "${o[0][0]}" over "${o[0][1]}"`).join('; ')})`);
    const empty = pages.map((pg, i) => [i + 1, lastInk(pg), pg.chunks.length]).filter(([i, ink, n]) => i < pages.length && (n === 0 || ink < 0.2));
    ok(empty.length === 0, `${tag}: no blank or nearly empty page in the middle (pages ${empty.map(([i, ink]) => `${i} at ${Math.round(ink * 100)}%`).join(', ')})`);
    ok(pages.length <= (c.extreme ? 30 : 19), `${tag}: a short report (${pages.length} pages, at most ${c.extreme ? 30 : 19})`);
    const fill = pages.slice(0, -1).reduce((a, pg) => a + lastInk(pg), 0) / Math.max(1, pages.length - 1);
    ok(fill >= 0.6, `${tag}: the pages are well filled (on average ${Math.round(fill * 100)}% down)`);
    const all = norm(pages.map(pageText).join('\n'));
    const lost = dom.names.filter((n) => !all.includes(norm(n)));
    ok(dom.names.length >= 12 && lost.length === 0, `${tag}: every flag and pattern name is in the PDF (${dom.names.length} names, missing: ${lost.join(', ')})`);
    if (c.extreme) ok(Array.from({ length: 30 }, (_, i) => `Made-up message number ${i + 1} `).every((t) => all.includes(norm(t))), `${tag}: all 30 messages of the long card are in the PDF, the card goes on over the next pages`);
    ok(/Shown at Level \d/.test(pages[0] ? pageText(pages[0]) : ''), `${tag}: the first page says which level was shown, in words`);
    ok(dom.level !== '', `${tag}: the report header names the level`);
    ok(dom.controls.length === 0, `${tag}: no button, field or slider on the paper (${dom.controls.slice(0, 6).join(' | ')})`);
    ok(!Object.values(dom.frame).some(Boolean), `${tag}: no header, stepper, setup, chat or meter on the paper (${JSON.stringify(dom.frame)})`);
    ok(dom.big.length === 0, `${tag}: no big grid or flex box on the paper (${dom.big.slice(0, 4).join(' | ')})`);
    ok(dom.svgs.length > 0 && dom.svgs.every((h) => h <= 815), `${tag}: every picture of a pattern fits on a page (heights ${dom.svgs.join(', ')} px; at most 215 mm = 813 px, a page holds 979 px on Letter and 1045 px on A4 inside its margins)`);       // was 700: the pictures are bigger now (audit FRONT-13), and a pattern of 7 steps or more has no picture on paper
    ok(dom.bodyBg === 'rgb(255, 255, 255)' || dom.bodyBg === 'rgba(0, 0, 0, 0)', `${tag}: white paper (${dom.bodyBg})`);
    ok(dom.poor.length === 0, `${tag}: dark ink on light paper, 4.5 to 1 or better everywhere (${dom.poor.slice(0, 4).join(' | ')})`);
    ok(p.logs.length === 0, `${tag}: no errors in the page (${p.logs.join(' | ')})`);
    if (KEEP) writeFileSync(join(KEEP, `${c.id}.txt`), pages.map((pg, i) => `--- page ${i + 1} (down to ${Math.round(lastInk(pg) * 100)}%)\n${pageText(pg)}`).join('\n'));
    await p.close();
  }
} finally { await chrome.close(); web.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} print checks${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
