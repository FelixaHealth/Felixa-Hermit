// Looks at the picture list (the Upload step with pictures chosen) in a real Chrome, at the sizes of phones and a tablet, with a touch screen, and checks that the three buttons of every picture ("Move earlier", "Move later",
// "Remove") are at least 44 px wide and 44 px high, that they stay inside their picture, and that nothing sticks out sideways. The lead's first fix gave them 44 px in height only; at 320 px they were 28 px wide.
// It uses the fake backend (?mock=1&ocrdemo=choose: four pictures in the list) and serves the web folder itself on a free port of 127.0.0.1. PTB_WEB_ROOT points it at another copy of the web folder (the one from before the change,
// to see that this check fails there). Run: node web/tests/ocr_ui.mjs     (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check). When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { findChrome, launch, sleep } from './chrome_pdf.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m) => { count++; if (!c) { bad++; console.log('FAIL', m); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };

const SIZES = `
  const out = [];
  for (const card of document.querySelectorAll('.pic')) {
    const c = card.getBoundingClientRect();
    for (const e of card.querySelectorAll('.pic-actions button')) {
      const r = e.getBoundingClientRect();
      out.push({ name: (e.getAttribute('data-act') || e.textContent).trim(), w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, inside: r.left >= c.left - 0.5 && r.right <= c.right + 0.5 });
    }
  }
  return { out, cards: document.querySelectorAll('.pic').length, sw: document.documentElement.scrollWidth, iw: innerWidth };`;

const web = await serveWeb();
const chrome = await launch();
try {
  for (const width of [320, 360, 375, 414, 768]) {
    const p = await chrome.page({ width, height: width < 600 ? 812 : 1024, touch: true });
    await p.goto(`${web.url}&ocrdemo=choose`); await sleep(1200);
    const r = await p.eval(SIZES);
    ok(r.cards >= 2 && r.out.length === 3 * r.cards, `${width}: the list shows ${r.cards} pictures with three buttons each`);
    const small = r.out.filter((b) => b.w < 43.5 || b.h < 43.5);
    ok(small.length === 0, `${width}: every button of the picture list is at least 44 x 44 px (${small.length} are not: ${small.slice(0, 3).map((b) => `${b.name} ${b.w}x${b.h}`).join(' | ')})`);
    ok(r.out.every((b) => b.inside), `${width}: the buttons stay inside their picture`);
    ok(r.sw <= r.iw, `${width}: nothing sticks out sideways (page ${r.sw} of ${r.iw} px)`);
    ok(p.logs.length === 0, `${width}: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
} finally { await chrome.close(); web.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} picture list checks${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
