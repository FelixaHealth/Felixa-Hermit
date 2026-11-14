// The style sheets and diagram.js, third audit (wave 3): P-01 to P-05 and P-11, with a real Chrome.
//   P-01  the pictures of a pattern on PAPER: 2 to 5 people and 3 to 7 steps, from windows of 1280, 1024 and 390 px, on A4 and Letter: the words of every picture of up to 6 steps print at 7.5 pt or more (7.8 to 9.4 measured),
//         nothing in the whole report is under 7 pt, a picture of 7 steps has none (and says so), the screen drawing is back after printing, and every picture of a page of 260 is drawn again for paper.
//   P-02  no page that is nearly empty in the middle of the report, for a card of 4, 5 and 6 steps that starts at every height of a page (a sweep, on A4 and Letter).
//   P-03  the strip "Warm and distant, step by step": 2 to 12 steps, 320 to 768 px, 100 to 200 percent text (the setting of the browser): no mark on top of another, none outside the strip, no cut word;
//         under 15 rem of room the three names are above the strip; at the normal size from 360 px the strip is what it was (names at the left, marks of 24 px).
//   P-04  Review and teaching: the numbers inside the bars of "Item by item" are whole at 200 percent text (320 to 768 px) and the bars are 26 px high at the normal size.
//   P-05  the font-size setting of the browser (Page.setFontSizes, not the html { font-size: 200% } trick) reaches ALL the text: at 32 px no piece of text is smaller than 22 px (the smallest text is 11 px), at 16 px nothing changed.
//   P-11  the tags "New" and "Changed" are not on paper.
// It uses the fake backend (?mock=1) and serves the web folder itself on a free port of 127.0.0.1. PTB_WEB_ROOT points it at another copy of the web folder (the old one: the checks must fail there).
// Run: node web/tests/wave3_css_checks.mjs     (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check; PTB_PRINT_KEEP=folder keeps the PDFs; PTB_W3_QUICK=1 runs a smaller matrix)
// When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { findChrome, launch, PAPER, sleep } from './chrome_pdf.mjs';
import { lastInk, overlaps, pageText, readPdf } from './pdf_text.mjs';
import { serveWeb, WEB_ROOT as ROOT } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m) => { count++; if (!c) { bad++; console.log('FAIL', m); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const QUICK = !!process.env.PTB_W3_QUICK;
const KEEP = process.env.PTB_PRINT_KEEP || '';
if (KEEP) mkdirSync(KEEP, { recursive: true });
const raw = (f) => JSON.parse(readFileSync(join(ROOT, 'mock', f), 'utf8'));

// ---------- the pages: from the first screen to the results with the sample chat (the fake backend), Word rules ----------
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
  return { flags: document.querySelectorAll('article.flag').length };`;

// ---------- the data: cards with a number of people and of steps ----------
const NAMES = ['Marcus', 'Priya', 'Dana', 'Omar', 'Lena'];
const LABELS = ['Asks for something.', 'Puts it off without a yes or a no.', 'Asks again, with a reason.'];
function card(base, id, name, k, lanes, tag, extra = {}) {
  const p = JSON.parse(JSON.stringify(base)), sp = (extra.names || NAMES).slice(0, lanes), st = base.mechanism.steps, off = extra.off || 0;
  Object.assign(p, { id, key: `k_${id}`, name, min_level: 1, strength: 3, confidence: 'likely', roles: { asking: sp[0], answering: sp[1] } });
  p.mechanism.steps = Array.from({ length: k }, (_, i) => ({ ...st[i % st.length], n: 10 + i + off, who: sp[i % sp.length], role: ['asking', 'answering', 'asking'][i % 3], excerpt: `${tag} q${i + 1}: asking again about the handover notes today please`, what_happens: LABELS[i % 3] }));
  p.mechanism.loop = k >= 4 ? { repeats: 2, from_n: 12 + off, to_n: 10 + k - 1 + off } : null;
  if (extra.evidence) p.evidence = Array.from({ length: extra.evidence }, (_, i) => ({ n: 900 + off + i, who: sp[i % sp.length], excerpt: `Extra message ${i + 1}, a bit long so that it takes a line or two${' and some more words to make it longer'.repeat((i + extra.evidence) % 3)}`, what_happens: (i + extra.evidence) % 2 ? 'Says something.' : '' }));
  return p;
}
function withPatterns(pats, flags = 2) {
  const r = raw('result.json');
  r.patterns = pats; r.pattern_map = pats.map((p) => ({ pattern_id: p.id, key: p.key, strength: p.strength, from_n: p.mechanism.steps[0].n, to_n: p.mechanism.steps[p.mechanism.steps.length - 1].n }));
  if (r.candidates) r.candidates.patterns = pats;
  r.flags = r.flags.slice(0, flags);
  return JSON.stringify(r);
}
const base = raw('result.json').patterns[0];
const PEOPLE = QUICK ? [2, 3, 5] : [2, 3, 4, 5], STEPS = [3, 4, 5, 6, 7];
const lanesCards = [];
{ let n = 0; for (const lanes of PEOPLE) for (const k of STEPS) { n++; lanesCards.push({ n, lanes, k, p: card(base, `L${n}`, `Card ${n}: ${k} steps, ${lanes} people`, k, lanes, `C${n}`, { off: n * 20 }) }); } }

const web = await serveWeb();
const chrome = await launch();
try {
  // ======== P-01: the pictures on paper ========
  web.override('mock/result.json', withPatterns(lanesCards.map((c) => c.p)));
  for (const win of QUICK ? [1280, 390] : [1280, 1024, 390]) {
    const p = await chrome.page({ width: win, height: 900, touch: win < 800 });
    await p.goto(web.url); await p.eval(GO);
    for (const paper of ['a4', 'letter']) {
      const tag = `P-01, window ${win}, ${paper}`;
      const pages = readPdf(await p.pdf(KEEP ? join(KEEP, `lanes-w${win}-${paper}.pdf`) : null, PAPER[paper]));
      const all = pages.flatMap((pg, i) => pg.chunks.filter((c) => c.text.trim()).map((c) => ({ ...c, page: i + 1 })));
      const per = {};
      for (const c of all) { const m = /C(\d+) q\d+/.exec(c.text); if (m && c.size < 9.8) (per[m[1]] = per[m[1]] || []).push(c.size); }     // the words of a picture (the list of messages prints them at 10 pt)
      const small = all.filter((c) => c.size < 6.99);
      ok(small.length === 0, `${tag}: nothing in the report is under 7 pt (${small.length} pieces, smallest ${small.length ? Math.min(...small.map((c) => c.size)).toFixed(2) : '-'} pt: ${small.slice(0, 3).map((c) => c.text.trim().slice(0, 16)).join(' | ')})`);
      const rows = [];
      for (const c of lanesCards) {
        const sizes = per[c.n], min = sizes ? Math.min(...sizes) : null;
        if (c.k <= 6) ok(min != null && min >= 7.5, `${tag}, ${c.k} steps, ${c.lanes} people: the words of the picture are 7.5 pt or more (${min == null ? 'no picture' : `${min.toFixed(2)} pt`})`);
        else ok(min == null, `${tag}, ${c.k} steps, ${c.lanes} people: no picture on paper (${min == null ? 'none' : `${min.toFixed(2)} pt`})`);
        rows.push(`${c.lanes}p${c.k}s ${min == null ? '-' : min.toFixed(1)}`);
      }
      ok(/Too many steps for a picture on paper/.test(pages.map(pageText).join('\n')), `${tag}: a pattern without a picture says why`);
      ok(pages.every((pg) => overlaps(pg).length === 0), `${tag}: no text on top of other text`);
      ok(pages.every((pg, i) => i === pages.length - 1 || lastInk(pg) >= 0.2), `${tag}: no nearly empty page in the middle (${pages.map((pg, i) => [i + 1, Math.round(lastInk(pg) * 100)]).filter(([i, ink]) => i < pages.length && ink < 20).map(([i, ink]) => `${i} at ${ink}%`).join(', ')})`);
      if (process.env.PTB_UI_VERBOSE) console.log(`${tag}: ${pages.length} pages; ${rows.join('; ')}`);
    }
    // after printing the screen drawing is back: a picture with a column for every person where the window is wide, and not the drawing for paper
    const back = await p.eval(`const svgs = [...document.querySelectorAll('.pt-card .pt-diagram svg.dg')]; return { n: svgs.length, paper: svgs.filter((s) => s.classList.contains('dg-paper')).length, wide: svgs.filter((s) => s.classList.contains('dg-wide')).length, widths: [...new Set(svgs.map((s) => s.getAttribute('width')))] };`);
    ok(back.n === lanesCards.length && back.paper === 0, `P-01, window ${win}: after printing no picture is the one for paper (${back.paper} of ${back.n})`);
    if (win >= 1000) ok(back.wide > 0 && !back.widths.includes('560'), `P-01, window ${win}: after printing the pictures with several people have their columns again (${back.wide} wide, widths ${back.widths.join(',')})`);
    ok(p.logs.length === 0, `P-01, window ${win}: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // the words of a picture for paper stay inside their boxes, also with names of 26 letters or more
  {
    const long = ['Alexandrina Montgomery-Smithson', 'Priscilla Featherstonhaugh-Wo', 'Bartholomew Fitzwilliam-Cholmondeley', 'Wolfeschlegelsteinhausenbergerdorff', 'Maximilianoalexandrovichsmithjohnsonx'];
    web.override('mock/result.json', withPatterns([5, 6].flatMap((k) => [3, 5].map((lanes) => card(base, `N${k}${lanes}`, `Names ${k} steps ${lanes} people`, k, lanes, `N${k}${lanes}`, { names: long })))));
    const q = await chrome.page({ width: 1280, height: 900 });
    await q.goto(web.url); await q.eval(GO);
    await q.eval(`window.dispatchEvent(new Event('beforeprint')); return 1`); await sleep(400); await q.media('print'); await sleep(600);
    const fit = await q.eval(`
      let checked = 0; const over = []; let paper = 0;
      for (const svg of document.querySelectorAll('.pt-card .pt-diagram svg.dg')) {
        if (!svg.getBoundingClientRect().width) continue;
        if (svg.classList.contains('dg-paper')) paper++;
        for (const g of svg.querySelectorAll('g.dg-step')) {
          const node = g.querySelector('rect.dg-node'); if (!node) continue;
          const nb = node.getBBox();
          for (const t of g.querySelectorAll('text')) { const b = t.getBBox(); checked++; if (b.x + b.width > nb.x + nb.width - 1 || b.x < nb.x + 1) over.push((t.textContent || '').slice(0, 28)); }
        }
      }
      return { checked, paper, over: over.slice(0, 4), sizes: [...new Set([...document.querySelectorAll('.pt-card svg.dg text')].filter((t) => t.getBoundingClientRect().width).map((t) => getComputedStyle(t).fontSize))].join(',') };`);
    ok(fit.paper === 4 && fit.checked > 60 && fit.over.length === 0, `P-01: the words of the pictures for paper stay inside their boxes with long names (${fit.paper} pictures for paper, ${fit.checked} texts, sizes ${fit.sizes}; past the box: ${fit.over.join(' | ')})`);
    await q.media(''); await q.close();
  }
  // many pictures: every one that is on the page is drawn again for paper (a picture is made before its card is put on the page, so a list that forgets the new ones loses them)
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(web.url);
    const r = await p.eval(`
      const { mountDiagram } = await import('/js/diagram.js');
      const spec = (k) => ({ title: 't', desc: 'd', lanes: ['Ann', 'Bo'], nodes: Array.from({ length: k }, (_, i) => ({ lane: i % 2, who: ['Ann', 'Bo'][i % 2], role: 'asking', label: 'Asks for something.', quote: 'Please.', n: i + 1, type: 'ask' })), loop: null });
      const hosts = [];
      for (let i = 0; i < 260; i++) { const host = document.createElement('div'); host.className = 'dg-host'; host.style.width = '700px'; hosts.push(host); mountDiagram(host, spec(3)); }
      const box = document.createElement('div'); box.append(...hosts); document.body.append(box);                 // the boxes come into the document after they were all made
      await new Promise((r) => setTimeout(r, 400));
      const screen = hosts.filter((h) => h.querySelector('svg.dg-wide')).length;
      window.dispatchEvent(new Event('beforeprint')); await new Promise((r) => setTimeout(r, 200));
      const paper = hosts.filter((h) => h.querySelector('svg.dg-paper')).length;
      window.dispatchEvent(new Event('afterprint')); await new Promise((r) => setTimeout(r, 200));
      const back = hosts.filter((h) => h.querySelector('svg.dg-wide') && !h.querySelector('svg.dg-paper')).length;
      return { screen, paper, back, n: hosts.length };`);
    ok(r.n === 260 && r.screen === 260 && r.paper === 260 && r.back === 260, `P-01: 260 pictures: on the screen ${r.screen}, for paper ${r.paper}, back on the screen ${r.back}`);
    await p.close();
  }

  // ======== P-02: no nearly empty page in the middle, for a card that starts at every height of a page ========
  // Pairs of cards: A has k messages in its list (k = 1 to 45, texts of different lengths) and starts a new page; B (4, 5 or 6 steps) follows it, so B starts at every height of the page.
  for (const steps of QUICK ? [5] : [4, 5, 6]) {
    const pats = [];
    for (let k = 1; k <= (QUICK ? 24 : 45); k++) { pats.push(card(base, `A${k}`, `Aaaa ${k}`, 2, 2, `Aaaa${k}`, { off: k * 100, evidence: k }), card(base, `B${k}`, `Bbbb ${k}`, steps, 2, `Bbbb${k}`, { off: k * 100 + 50 })); }
    web.override('mock/result.json', withPatterns(pats));
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(web.url); await p.eval(GO);
    await p.eval(`const st = document.createElement('style'); st.media = 'print'; st.textContent = '[id^="pattern-A"] { break-before: page; }'; document.head.append(st); return 1`);
    for (const paper of ['a4', 'letter']) {
      const pages = readPdf(await p.pdf(KEEP ? join(KEEP, `sweep${steps}-${paper}.pdf`) : null, PAPER[paper]));
      const sparse = pages.map((pg, i) => [i + 1, Math.round(lastInk(pg) * 100)]).filter(([i, ink]) => i < pages.length && ink < 20);
      ok(sparse.length === 0, `P-02, a card of ${steps} steps at every height of a page, ${paper}: no page is nearly empty in the middle (${pages.length} pages; ${sparse.map(([i, ink]) => `${i} at ${ink}%`).join(', ')})`);
      ok(pages.every((pg) => overlaps(pg).length === 0), `P-02, ${steps} steps, ${paper}: no text on top of other text`);
    }
    await p.close();
  }

  // ======== P-03: the strip "Warm and distant, step by step" ========
  const swingResult = (n) => {
    const r = raw('result.json'), p = r.patterns.find((x) => x.key === 'push_pull'), st = JSON.parse(JSON.stringify(p.mechanism.steps));
    const types = ['pull', 'push', 'ask', 'pull', 'push', 'limit'];
    p.mechanism.steps = Array.from({ length: n }, (_, i) => ({ ...st[i % st.length], n: 10 + i * 3, type: types[i % types.length], excerpt: `Step ${i + 1} of ${n}` }));
    p.mechanism.loop = null; r.patterns = [p]; r.pattern_map = [{ pattern_id: p.id, key: p.key, strength: p.strength, from_n: 10, to_n: 10 + n * 3 }]; if (r.candidates) r.candidates.patterns = [p];
    return JSON.stringify(r);
  };
  const SWING = `
    const g = document.querySelector('.swing-grid'); if (!g) return null;
    const gr = g.getBoundingClientRect(), dots = [...g.querySelectorAll('.swing-dot')], labs = [...g.querySelectorAll('.swing-lab')];
    const R = (e) => e.getBoundingClientRect();
    let overlapping = 0, outside = 0, digitsCut = 0;
    for (let i = 0; i < dots.length; i++) {
      const a = R(dots[i]);
      if (a.left < gr.left - 0.5 || a.right > gr.right + 0.5 || a.top < gr.top - 0.5 || a.bottom > gr.bottom + 0.5) outside++;
      if (dots[i].scrollWidth > dots[i].clientWidth + 1) digitsCut++;
      for (let j = i + 1; j < dots.length; j++) { const c = R(dots[j]); const ox = Math.min(a.right, c.right) - Math.max(a.left, c.left), oy = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top); if (ox > 1.5 && oy > 1.5) overlapping++; }
    }
    let labelOnDot = 0, labelCut = 0;
    for (const l of labs) { const a = R(l); if (l.scrollWidth > l.clientWidth + 1) labelCut++; for (const d of dots) { const c = R(d); if (Math.min(a.right, c.right) - Math.max(a.left, c.left) > 1 && Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top) > 1) labelOnDot++; } }
    const above = labs.every((l) => R(l).bottom <= Math.min(...dots.map((d) => R(d).top)) + 1);
    return { n: dots.length, overlapping, outside, digitsCut, labelOnDot, labelCut, above, gridCut: g.scrollWidth > g.clientWidth + 1, gridW: Math.round(gr.width), dot: Math.round(R(dots[0]).width * 10) / 10, cols: getComputedStyle(g).gridTemplateColumns.split(' ')[0], rowH: Math.round(R(labs[0]).height), pageW: document.documentElement.scrollWidth, iw: innerWidth };`;
  const widths = QUICK ? [320, 375] : [320, 360, 375, 390, 412, 768], zooms = [100, 125, 150, 175, 200], ns = QUICK ? [6, 12] : [2, 4, 6, 8, 12];
  const jobs = [];
  for (const n of ns) for (const w of widths) jobs.push({ n, w });
  const done = [];
  for (let i = 0; i < jobs.length; i += 5) {
    await Promise.all(jobs.slice(i, i + 5).map(async ({ n, w }) => {
      const s = await serveWeb(); s.override('mock/result.json', swingResult(n));
      const p = await chrome.page({ width: w, height: 812, touch: true, reduced: true });
      await p.goto(s.url); await p.eval(GO);
      await p.eval(`document.querySelector('#main [role=slider]').focus(); return 1`); for (let k = 0; k < 3; k++) await p.key('ArrowRight'); await sleep(500);        // Level 4: every pattern shows
      for (const z of zooms) {
        await p.cdp('Page.setFontSizes', { fontSizes: { standard: Math.round(16 * z / 100), fixed: 13 } }); await sleep(350);
        const m = await p.eval(SWING);
        done.push({ n, w, z, m });
      }
      await p.cdp('Page.setFontSizes', { fontSizes: { standard: 16, fixed: 13 } });
      await p.close(); s.close();
    }));
  }
  for (const { n, w, z, m } of done.sort((a, b) => a.n - b.n || a.w - b.w || a.z - b.z)) {
    const tag = `P-03, strip of ${n} steps, ${w} px, ${z}% text`;
    if (!m) { ok(false, `${tag}: the strip is on the page`); continue; }
    ok(m.n === n && m.overlapping === 0, `${tag}: no mark on top of another (${m.overlapping} pairs)`);
    ok(m.outside === 0 && !m.gridCut, `${tag}: no mark outside the strip (${m.outside} outside, strip ${m.gridW} px, cut ${m.gridCut})`);
    ok(m.digitsCut === 0 && m.labelCut === 0 && m.labelOnDot === 0, `${tag}: no number or name is cut, no name is on a mark (${m.digitsCut} numbers, ${m.labelCut} names, ${m.labelOnDot} names on a mark)`);
    ok(m.pageW <= m.iw, `${tag}: the page is not wider than the screen (${m.pageW} of ${m.iw} px)`);
    const room = m.gridW / (Math.round(16 * z / 100));                                                // the strip is as wide as its container: in rem
    if (Math.abs(room - 15) < 0.15) { /* on the line: either way is right */ }
    else if (room < 15) ok(m.above && m.cols === '0px', `${tag}: under 15 rem (${room.toFixed(1)}) the three names are above the strip (above ${m.above}, first column ${m.cols})`);
    else ok(!m.above && m.cols !== '0px', `${tag}: from 15 rem (${room.toFixed(1)}) the names are at the left (above ${m.above}, first column ${m.cols})`);
    if (z === 100 && n <= 6 && w >= 360) ok(m.dot === 24 && m.rowH === 32 && m.cols === '84px', `${tag}: at the normal size the strip is what it was (marks ${m.dot} px, rows ${m.rowH} px, names column ${m.cols})`);
    if (z === 100 && w === 320 && n <= 7) ok(m.dot === 24, `${tag}: at the normal size a mark is 24 px also when the names are above (${m.dot} px)`);
  }

  // ======== P-04: the bars of "Item by item" in Review and teaching ========
  const BARS = `
    const bars = [...document.querySelectorAll('.rva-bar')]; const out = { n: bars.length, cut: 0, short: 0, h: [], numbers: 0, pageW: document.documentElement.scrollWidth, iw: innerWidth };
    for (const bar of bars) {
      const br = bar.getBoundingClientRect(); out.h.push(Math.round(br.height * 10) / 10);
      for (const b of bar.querySelectorAll('.rva-seg b')) { out.numbers++; const r = b.getBoundingClientRect(); if (r.top < br.top - 0.5 || r.bottom > br.bottom + 0.5) out.cut++; }
      if (bar.scrollHeight > bar.clientHeight + 1) out.short++;
    }
    return out;`;
  for (const w of QUICK ? [320, 768] : [320, 360, 390, 600, 768]) for (const z of [100, 200]) {
    const s = await serveWeb();
    const p = await chrome.page({ width: w, height: 800, touch: true, reduced: true });
    await p.goto(s.url.replace('?mock=1', '?mock=1&reviews=40&consent=1')); await sleep(900);
    await p.cdp('Page.setFontSizes', { fontSizes: { standard: 16 * z / 100, fixed: 13 } }); await sleep(300);
    await p.eval(`document.getElementById('btn-teach').click(); return 1`); await sleep(1100);
    const m = await p.eval(BARS);
    const tag = `P-04, Review and teaching, ${w} px, ${z}% text`;
    ok(m.n >= 3 && m.numbers >= 3, `${tag}: the bars with numbers are there (${m.n} bars, ${m.numbers} numbers)`);
    ok(m.cut === 0 && m.short === 0, `${tag}: no number is cut off (${m.cut} cut, ${m.short} bars with more than they show)`);
    if (z === 100) ok(m.h.every((h) => Math.abs(h - 26) < 0.6), `${tag}: a bar is 26 px high at the normal size (${[...new Set(m.h)].join(', ')})`);
    ok(m.pageW <= m.iw, `${tag}: the page is not wider than the screen (${m.pageW} of ${m.iw} px)`);
    await p.close(); s.close();
  }

  // ======== P-05: the font-size setting of the browser reaches all the text ========
  // Page.setFontSizes is the setting "font size" of the browser (the root font size changes, as it does for a person who sets it); the old checks only wrote html { font-size: 200% }.
  const TEXTS = `
    const out = []; const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = walker.nextNode()); ) {
      const t = n.nodeValue.trim(), el = n.parentElement; if (!t || !el || el.closest('svg, .sr-only, script, style, [hidden], noscript')) continue;
      const r = el.getBoundingClientRect(); if (!r.width || !r.height || getComputedStyle(el).visibility === 'hidden') continue;
      out.push({ cls: el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0], fs: parseFloat(getComputedStyle(el).fontSize), t: t.slice(0, 24) });
    }
    return out;`;
  const setSize = async (p, px) => { await p.cdp('Page.setFontSizes', { fontSizes: { standard: px, fixed: Math.round(px * 13 / 16) } }); await sleep(350); };
  const viewport = (c) => /^(h1|p)\.(bp-headline|)$/.test(c) || c.startsWith('h1.') || c.startsWith('p.bp-headline');              // sizes written with vw (a heading that grows with the window): not exactly 2 times
  const textAt = async (p, name, ratio16) => {
    await setSize(p, 16);
    const a = await p.eval(TEXTS), body16 = await p.eval(`return getComputedStyle(document.body).fontSize`);
    const min16 = Math.min(...a.map((x) => x.fs));
    ok(a.length > 5 && min16 >= 10.9, `P-05, ${name}: at 16 px the smallest text is as it was, 11 px (${min16}; ${a.length} pieces)`);
    for (const px of [20, 24, 32, 48]) {
      await setSize(p, px);
      const b = await p.eval(TEXTS), body = await p.eval(`return getComputedStyle(document.body).fontSize`);
      const small = b.filter((x) => x.fs < 0.68 * px);
      ok(body === `${px}px`, `P-05, ${name}, ${px} px: the text of the body follows the setting (${body})`);
      ok(small.length === 0, `P-05, ${name}, ${px} px: no piece of text is smaller than 0.68 of the setting (${small.length} of ${b.length}: ${[...new Set(small.map((x) => x.cls))].slice(0, 6).join(', ')})`);
      if (px === 32) {
        const by = new Map();                                                                                   // the same piece of text in both lists (some are left out when the text is big: the names under a strength bar)
        for (const x of a) { const k = `${x.cls}|${x.t}`; (by.get(k) || by.set(k, []).get(k)).push(x); }
        const pairs = [];
        for (const x of b) { const q = by.get(`${x.cls}|${x.t}`); if (q && q.length) pairs.push([x, q.shift()]); }
        const off = pairs.filter(([x, y]) => !viewport(x.cls) && Math.abs(x.fs / y.fs - 2) > 0.05).map(([x, y]) => `${x.cls} ${y.fs} -> ${x.fs}`);
        ok(pairs.length > 0.9 * b.length && off.length === 0, `P-05, ${name}: every piece of text is exactly twice as big at 32 px as at 16 px (${pairs.length} of ${b.length} compared; ${off.length} are not: ${[...new Set(off)].slice(0, 4).join(' | ')})`);
      }
    }
    await setSize(p, 16);
  };
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(web.url); await sleep(500);
    const steps = [['the first screen', async () => {}], ['the chat is loaded', async () => { await p.eval(`const b = [...document.querySelectorAll('button')].find((x) => x.textContent.includes('Try the sample chat')); if (b) b.click(); return 1`); await sleep(900); }],
      ['the Review step', async () => { for (let i = 0; i < 7; i++) { await p.eval(`const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith('Next') && !x.disabled && x.offsetParent !== null); if (b) b.click(); return 1`); await sleep(260); if (i === 5) await p.eval(`document.querySelector('input[name=eng][value=rules]')?.click(); return 1`); } await sleep(300); }],
      ['the results', async () => { await p.eval(`const run = [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')); if (run) run.click(); return 1`); for (let i = 0; i < 80; i++) { await sleep(300); if (await p.eval(`return !!document.querySelector('article.flag')`)) break; } await sleep(700); }]];
    for (const [name, go] of steps) { await go(); await textAt(p, name); }
    await p.eval(`document.querySelectorAll('#main details').forEach((d) => { d.open = true; }); return 1`); await sleep(500);
    await textAt(p, 'the results, every card open');
    await p.close();
  }
  for (const [name, q, act] of [['Review and teaching', '&reviews=40&consent=1', `document.getElementById('btn-teach').click(); return 1`], ['the chat', '&chat=demo', null], ['the pictures page', '&ocrdemo=check&ocrgroup=1', null]]) {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(web.url + q); await sleep(900);
    if (act) { await p.eval(act); await sleep(1000); }
    await textAt(p, name);
    await p.close();
  }

  // ======== P-11: "New" and "Changed" are not on paper ========
  {
    web.override('mock/result.json', null);
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(web.url); await p.eval(GO);
    await p.eval(`
      const { S } = await import('/js/state.js');
      const r = S.result; const ids = r.patterns.map((x) => x.id), flags = r.flags.map((f) => f.key);
      S.change = { text: 'Two patterns and a flag were added.', hintsAdded: 0, patternsAdded: 2, patterns: new Set(ids.slice(0, 2)), hints: new Set(), flags: new Set(flags.slice(0, 1)), changedFlags: new Set(flags.slice(1, 2)), idMap: {} };
      document.querySelector('#main [role=slider]').focus(); return 1`);
    await p.key('ArrowRight'); await p.key('ArrowLeft'); await sleep(700);                                 // the page is drawn again, now with the tags
    const tags = await p.eval(`return [...document.querySelectorAll('.new-tag')].map((e) => e.textContent.trim())`);
    ok(tags.includes('New') && tags.includes('Changed'), `P-11: on the screen the page shows the tags (${tags.join(', ')})`);
    const pages = readPdf(await p.pdf(KEEP ? join(KEEP, 'tags.pdf') : null, PAPER.a4));
    const found = pages.flatMap((pg) => pg.chunks.map((c) => c.text.trim())).filter((t) => t === 'New' || t === 'Changed');
    ok(found.length === 0, `P-11: the tags "New" and "Changed" are not on the paper (${found.length} found)`);
    await p.media('print'); await sleep(300);
    const shown = await p.eval(`return [...document.querySelectorAll('.new-tag')].filter((e) => getComputedStyle(e).display !== 'none').length`);
    ok(shown === 0, `P-11: every tag has display none on paper (${shown} shown)`);
    await p.media(''); await p.close();
  }
} finally { await chrome.close(); web.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} wave 3 checks (paper, strip, review bars, font size, tags)${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
