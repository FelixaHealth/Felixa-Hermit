// Tries the Disagreement tab of the Escalation page in a real Chrome (headless) with the fake backend (made-up talks: one heated, one calm):
//   - the tab, the exchange picker, the four numbers, the chart (dots, stage strip, flags), the reading of one message, what could be offered
//   - a dot opens its message; a marked message has its words behind a click, an unmarked one has none; a calm disagreement gets no offer
//   - the keyboard, 320 px with a finger, no error in the console
// Run: node web/tests/talk_flow_ui.mjs      (PTB_CHROME sets Chrome)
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
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 900, folds: true, ...size }); await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); return p; };
const RUN = (ticks) => `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
  location.hash = '#focus'; await sleep(500); for (const k of ${JSON.stringify(ticks)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await sleep(300);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  return 1;`;
const GO = `${SLEEP} location.hash = '#escalation'; await sleep(600); for (let i = 0; i < 40 && !document.querySelector('.esc-tabs'); i++) await sleep(150); document.getElementById('esc-tab-disagreement').click(); await sleep(500); return 1;`;
const READ = `const q = (s) => [...document.querySelectorAll(s)]; return { tab: document.getElementById('esc-tab-disagreement').getAttribute('aria-selected'), ex: q('.tf-ex').map((b) => [b.textContent, b.getAttribute('aria-pressed')]), metrics: q('.tf-metric').map((m) => m.innerText.replace(/\\n+/g, ' | ')), dots: q('.tf-dot').length, sel: q('.tf-dot.sel').map((d) => d.getAttribute('data-i')), flags: q('.tf-flag-t').map((t) => t.textContent), stages: q('.tf-stage').length, read: (document.querySelector('.tf-read') || {}).innerText || '', offer: (document.querySelector('.tf-off') || {}).innerText || '', quote: q('.cx-quote').map((e) => e.textContent), wordBtn: q('.tf-read button').map((b) => b.textContent.trim()), review: q('[data-review-exchange]').length };`;
try {
  {
    const p = await open();
    await p.eval(RUN(['escalation'])); await p.eval(GO);
    let r = await p.eval(READ);
    ok(r.tab === 'true' && r.ex.length === 2 && r.ex[0][1] === 'true' && r.metrics.length === 4 && r.dots === 16 && r.stages === 16, 'the tab opens on the heated talk: two exchanges, four numbers, a dot and a stage cell for each of 16 messages', r);
    ok(r.flags.join() === 'Level falls,Answer in kind,First repair', 'the three turning points are flagged', r.flags);
    const fl = await p.eval(`const f = [...document.querySelectorAll('.tf-flag')].map((e) => e.getBoundingClientRect()); let over = 0; for (let i = 0; i < f.length; i++) for (let j = i + 1; j < f.length; j++) if (f[i].left < f[j].right && f[j].left < f[i].right && f[i].top < f[j].bottom && f[j].top < f[i].bottom) over++; const s = document.querySelector('.tf-svg').getBoundingClientRect(); return { n: f.length, over, inside: f.every((e) => e.left >= s.left - 1 && e.right <= s.right + 1 && e.bottom <= s.bottom + 1) };`);
    ok(fl.n === 3 && fl.over === 0 && fl.inside, 'the three flags do not sit on top of each other and all stay inside the chart', fl);
    ok(r.sel.join() === '9' && /Message 10/.test(r.read) && /Attack on the person/.test(r.read) && /Disagrees/.test(r.read) && /ESC-02 Personal attack/.test(r.read), 'it opens on the worst message, with its stance, what it does and its code', r.read);
    ok(/Stage now\s*\|?\s*S3/.test(r.metrics[0]) && /Forecast\s*\|?\s*High/.test(r.metrics[1]), 'the numbers say stage S3 and forecast High at that message', r.metrics);
    ok(/Review this exchange/.test(r.offer) && r.review === 1 && /Look at this exchange/.test(r.offer) && /Suggestions only/.test(r.offer), 'at S3 the offer is to look at the exchange, with the way into Review, and says it is only a suggestion', r.offer);
    ok(r.quote.length === 0 && r.wordBtn.some((t) => /Show the words/.test(t)), 'a marked message has its words behind a click, closed at first', r);
    await p.eval(`[...document.querySelectorAll('.tf-read button')].find((b) => /Show the words/.test(b.textContent)).click(); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(READ);
    ok(r.quote.length === 1 && /idiot|selfish|useless/i.test(r.quote[0]) && r.wordBtn.some((t) => /Hide the words/.test(t)), 'the click shows the words of that message and the button says Hide', r.quote);
    await p.eval(`document.querySelector('.tf-dot[data-i="2"]').dispatchEvent(new MouseEvent('click', { bubbles: true })); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(READ);
    ok(r.sel.join() === '2' && /Message 3/.test(r.read) && /No finding on this message/.test(r.read) && r.quote.length === 0 && r.wordBtn.length === 0, 'an unmarked message opens with no words and no button, and the words are closed again', r);
    ok(/Nothing to offer after this message \(stage S0\)/.test(r.offer) && /Stage now\s*\|?\s*S0/.test(r.metrics[0]), 'at S0 inside the heated talk there is nothing to offer yet', r.offer);
    await p.eval(`document.querySelector('.tf-dot[data-i="14"]').dispatchEvent(new MouseEvent('click', { bubbles: true })); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(READ);
    ok(/Stage now\s*\|?\s*S0/.test(r.metrics[0]) && /Owning it/.test(r.read) && /highest so far S3/.test(r.read), 'after two repairs the stage now is back at S0 while the highest so far stays S3', r.read);
    await p.eval(`document.querySelectorAll('.tf-ex')[1].click(); await new Promise((r) => setTimeout(r, 250)); return 1;`);
    r = await p.eval(READ);
    ok(r.ex[1][1] === 'true' && r.dots === 10 && r.flags.length === 0 && /Disagreement, none of it marked by the word rules\./.test(r.offer) && /Disagrees/.test(r.read) && /Stage now\s*\|?\s*S0/.test(r.metrics[0]) && /Forecast\s*\|?\s*Low/.test(r.metrics[1]), 'the talk with a disagreement and nothing marked has no flag, stage S0, forecast Low and nothing to offer', r);
    await p.eval(`document.querySelector('.tf-dot[data-i="5"]').focus(); return 1;`);
    await p.eval(`document.querySelector('.tf-dot[data-i="5"]').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    ok((await p.eval(`return [document.querySelector('.tf-dot.sel')?.getAttribute('data-i'), document.activeElement && document.activeElement.getAttribute('data-i')];`)).join() === '5,5', 'Enter on a dot picks it and keeps the focus on it');
    await p.eval(`document.querySelector('.tf-step [data-step="next"]').click(); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    const STEP = `return { sel: document.querySelector('.tf-dot.sel')?.getAttribute('data-i'), focus: document.activeElement && document.activeElement.getAttribute('data-step'), text: document.querySelector('.tf-step').innerText, prevOff: document.querySelector('.tf-step [data-step="prev"]').disabled, nextOff: document.querySelector('.tf-step [data-step="next"]').disabled };`;
    let st = await p.eval(STEP);
    ok(st.sel === '6' && st.focus === 'next' && /Message \d+ \(7 of 10 shown\)/.test(st.text) && !st.prevOff && !st.nextOff, 'Later message steps to the next dot and keeps the focus on that button', st);
    await p.eval(`const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); for (let i = 0; i < 12; i++) { const b = document.querySelector('.tf-step [data-step="next"]'); if (!b || b.disabled) break; b.click(); await sleep(80); } return 1;`);
    st = await p.eval(STEP);
    ok(st.sel === '9' && st.nextOff && !st.prevOff && st.focus === 'prev', 'at the last message Later is off and the focus moves to Earlier', st);
    await p.eval(`const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); for (let i = 0; i < 12; i++) { const b = document.querySelector('.tf-step [data-step="prev"]'); if (!b || b.disabled) break; b.click(); await sleep(80); } return 1;`);
    st = await p.eval(STEP);
    ok(st.sel === '0' && st.prevOff && !st.nextOff && st.focus === 'next', 'at the first message Earlier is off and the focus moves to Later', st);
    const T = await p.eval(`return document.querySelector('.tf-root').innerText;`);
    ok(!/\b(proven|proof|verdict|diagnos|accuracy)\b/i.test(T), 'the tab claims no proof', T.slice(0, 160));
    ok(!/\b[0-9]+ ?%/.test(T), 'the tab shows no percentage', T.slice(0, 160));
    ok(p.logs.length === 0, 'no error in the console (page)', p.logs);
    await p.close();
  }
  {
    const p = await open();
    await p.eval(`${SLEEP} location.hash = '#escalation'; await sleep(500); return 1;`);
    ok(/There is no analysis in this visit yet/.test(await p.eval(`return document.querySelector('main').innerText;`)), 'with no analysis the Escalation page says so (the new tab is not reached)');
    await p.close();
  }
  {
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN(['escalation'])); await q.eval(GO);
    const s = await q.eval(`const small = [...document.querySelectorAll('main button, main label, main summary')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => [e.tagName, (e.textContent || '').trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]); return { sw: document.documentElement.scrollWidth, iw: innerWidth, small, dots: document.querySelectorAll('.tf-dot').length };`);
    ok(s.dots === 16 && s.sw <= s.iw && s.small.length === 0, 'at 320 px nothing sticks out sideways and every control is 44 px high', s);
    await q.close();
  }
  {
    const p = await open();
    await p.eval(RUN(['escalation'])); await p.eval(GO);
    const Q = `const q = (s) => [...document.querySelectorAll(s)]; return { quote: q('.tf-root .cx-quote').map((e) => e.textContent), btn: q('.tf-read button').map((b) => b.textContent.trim()), notes: (document.querySelector('.tf-notes') || {}).innerText || '', text: document.querySelector('.tf-root').innerText, words: document.activeElement && document.activeElement.hasAttribute('data-words'), dot: document.activeElement && document.activeElement.getAttribute && document.activeElement.getAttribute('data-i'), ex: document.activeElement && document.activeElement.classList.contains('tf-ex') && document.activeElement.getAttribute('aria-pressed') };`;
    const wait = (ms) => `await new Promise((r) => setTimeout(r, ${ms})); return 1;`;
    let r = await p.eval(Q);
    ok(!/provisional|not validated|nothing here is proven/i.test(r.text), 'the tab carries no sentence of the kind "not proven / not validated" (the owner keeps those to About)', r.text.slice(0, 160));
    ok(!/Calm disagreement/i.test(r.text) && /disagreement, nothing marked/.test(r.text) && /No code was marked on this message|ESC-/.test(r.text), 'the tab has no all-clear wording: it says what was found (nothing marked)', r.text.slice(0, 200));
    await p.eval(`[...document.querySelectorAll('.tf-read button')].find((b) => /Show the words/.test(b.textContent)).click();` + wait(200));
    r = await p.eval(Q);
    ok(r.quote.length === 1 && r.words === true && /Hide the words/.test(r.btn.join()), 'after "Show the words" the words are open and the focus stays on the button', r);
    await p.eval(`document.getElementById('esc-tab-traction').click();` + wait(300));
    await p.eval(`document.getElementById('esc-tab-disagreement').click();` + wait(400));
    r = await p.eval(Q);
    ok(r.quote.length === 0 && /Show the words/.test(r.btn.join()), 'the words are closed again when the tab is left and opened again', r);
    await p.eval(`document.getElementById('esc-tab-disagreement').click();` + wait(100));
    await p.eval(`location.hash = '#home'; ` + wait(500));
    await p.eval(`[...document.querySelectorAll('.tf-read button')].length; location.hash = '#escalation'; ` + wait(700));
    r = await p.eval(Q);
    ok(r.quote.length === 0, 'the words are closed after leaving the page and coming back', r);
    await p.eval(`document.getElementById('esc-tab-disagreement') && document.getElementById('esc-tab-disagreement').click();` + wait(400));
    await p.eval(`document.querySelectorAll('.tf-ex')[1].click();` + wait(250));
    r = await p.eval(Q);
    ok(r.ex === 'true', 'after choosing an exchange the focus is on that exchange (a keyboard or screen reader user keeps their place)', r);
    await p.eval(`document.querySelectorAll('.tf-ex')[0].click();` + wait(250));
    await p.eval(`document.querySelector('.tf-dot[data-i="2"]').dispatchEvent(new MouseEvent('click', { bubbles: true }));` + wait(250));
    r = await p.eval(Q);
    ok(r.dot === '2', 'after a click on a dot the focus is on that dot', r);
    await p.eval(`document.querySelector('.tf-bar .cf-info').click();` + wait(700));
    r = await p.eval(`const d = document.getElementById('help-drawer'); const t = d && d.querySelector('[data-about=disagreement]'); const b = t && t.getBoundingClientRect(); return { open: !!d, h3: t && t.querySelector('h3').textContent, text: t ? t.innerText : '', visible: !!b && b.height > 0 };`);
    ok(r.open && r.h3 === 'Disagreement' && /word rules/.test(r.text) && /is not validated/.test(r.text) && /provisional/.test(r.text) && r.visible, 'the info button opens About at the Disagreement section, which holds the sentences about word rules and what is not validated', r);
    await p.eval(`document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));` + wait(500));
    r = await p.eval(`return { open: !!document.getElementById('help-drawer'), back: document.activeElement && document.activeElement.getAttribute('aria-label') };`);
    ok(!r.open && r.back === 'About the Disagreement tab', 'closing About puts the focus back on the info button', r);
    ok(p.logs.length === 0, 'no error in the console (second page)', p.logs);
    await p.close();
  }
  {
    // what the tab does with shapes of data that the mock does not have: a long talk cut to a window, numbers with four digits, missing optional fields, exchanges left out, a flag-only message
    const p = await open();
    const MK = `
      const mod = await import('./js/talk_flow.js');
      const mk = (count, first, extra = {}) => ({ version: 'x', bands: [], stages: { S0: 'Constructive / neutral', S1: 'x', S2: 'x', S3: 'x', S4: 'x' }, offers: { S0: [], S1: [], S2: [], S3: [], S4: [] }, notes: ['Read by word rules.'], summary: { found: 14, left_out: 2, exchanges: 12, heated: 0, calm_disagreements: 0, set_aside: 0 },
        exchanges: [{ episode_id: 'E001', link_basis: 'time', ns: [], window: { from_n: first, to_n: first + count - 1, total: 60, shown: count, before: { replies: 20, disagreeing: 7, helpful: 3 } }, turning_points: [], harm_ns: [], limitations: ['One thing.'], confidence_status: 'unassessed', review_status: 'not_reviewed',
          summary: { messages: 60, replies: 59, disagreeing: 10, agreeing: 2, helpful: 5, highest_stage: 'S0', highest_now: 'S0', resolved: false, turning_points: 0, set_aside: 0, calm_disagreement: false },
          messages: Array.from({ length: count }, (_, i) => ({ n: first + i, speaker: 'P' + (1 + (i % 2)), t: null, answers: i ? first + i - 1 : null, answers_speaker: i ? 'P' + (1 + ((i + 1) % 2)) : null, answers_basis: 'previous_speaker', stance: i === 0 ? 'none' : (i === 5 ? 'disagree' : 'neutral'), band: 1, what: 'Stating a view', moves: [], codes: [], frame: 'Said directly', stage: 'S0', stage_now: i % 3 === 0 ? 'S0' : 'S1', quote: null, forecast: 'low', forecast_why: [], answers_in_view: i > 0, turning: [], flagged: false })) }], ...extra });
      const host = document.createElement('div'); host.id = 'tf-test'; document.querySelector('main').append(host);
      const show = (T) => { host.replaceChildren(...mod.disagreementPanel({ talk_flow: T }, null, null).filter(Boolean)); };
      window.__tf = { mk, show, host };
      return 1;`;
    await p.eval(MK);
    await p.eval(`const { mk, show } = window.__tf; show(mk(36, 1203)); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    let r = await p.eval(`const q = (s) => [...document.querySelectorAll('#tf-test ' + s)]; return { caption: (q('.hm-sub')[0] || {}).textContent, nums: q('.tf-num').length, letters: [...new Set(q('.tf-sn').map((t) => t.textContent))], metrics: q('.tf-metric').map((m) => m.innerText.replace(/\\n+/g, ' | ')), left: q('.tf-small').map((e) => e.textContent).filter((t) => /exchanges are listed/.test(t)), flags: q('.tf-flag').length, svgH: q('.tf-svg')[0].getAttribute('viewBox') };`);
    ok(/36 of this talk's 60 messages are drawn \(message numbers 1203 to 1238\)/.test(r.caption) && !/Messages 1203 to 1238 of 60/.test(r.caption), 'the caption of a cut talk counts messages and says the message numbers apart', r.caption);
    ok(r.nums === 0, 'four-digit message numbers are not drawn inside the dots (they would be cut)', r.nums);
    ok(r.letters.every((t) => /^[0-4]$/.test(t)) && r.letters.length > 0, 'a strip of 36 narrow cells shows the stage as a digit, so it does not rest on colour alone', r.letters);
    ok(r.metrics.some((m) => /Disagreeing replies \| 8 of 25/.test(m)) && r.metrics.some((m) => /Helpful moves \| 3/.test(m)), 'the "so far" numbers start at the start of the talk, not at the window', r.metrics);
    ok(r.left.length === 1 && /12 of 14 exchanges are listed/.test(r.left[0]), 'the page says when exchanges were left out', r.left);
    await p.eval(`const { mk, show } = window.__tf; show(mk(10, 1)); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(`const q = (s) => [...document.querySelectorAll('#tf-test ' + s)]; return { nums: q('.tf-num').length, letters: [...new Set(q('.tf-sn').map((t) => t.textContent))], caption: (q('.hm-sub')[0] || {}).textContent };`);
    ok(r.nums === 10 && r.letters.every((t) => /^S[0-4]$/.test(t)), 'a small talk shows the numbers in the dots and S0 to S4 in the strip', r);
    // a flag-only message, a marked message without words, a turning point
    await p.eval(`const { mk, show } = window.__tf; const T = mk(10, 1); const m = T.exchanges[0].messages; m[5].flagged = true; m[5].codes = ['ESC-04 Pressure']; m[6].codes = ['ESC-02 Personal attack']; m[6].turning = ['falls']; m[6].quote = null; T.exchanges[0].summary.highest_stage = 'S0'; show(T); await new Promise((r) => setTimeout(r, 200)); document.querySelector('#tf-test .tf-dot[data-i="5"]').dispatchEvent(new MouseEvent('click', { bubbles: true })); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(`const t = document.querySelector('#tf-test .tf-read').innerText; return t;`);
    ok(/Part of a pattern the engine flagged/.test(r) && /Its words are not shown in this tab/.test(r) && !/Show the words/.test(r) && !/No finding on this message/.test(r), 'a message marked only by an engine flag says so and shows no words button', r);
    await p.eval(`document.querySelector('#tf-test .tf-dot[data-i="6"]').dispatchEvent(new MouseEvent('click', { bubbles: true })); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(`return { read: document.querySelector('#tf-test .tf-read').innerText, label: document.querySelector('#tf-test .tf-dot[data-i="6"]').getAttribute('aria-label'), titles: document.querySelectorAll('#tf-test .tf-dot title').length };`);
    ok(/Turning point\s*\|?\s*Level falls/.test(r.read.replace(/\n+/g, ' | ')) && /Turning point: Level falls/.test(r.label) && r.titles === 0, 'a turning point is in the reading and in the name of its dot, and a dot has one name only (no second title)', r);
    // fields that may be missing
    await p.eval(`const { mk, show } = window.__tf; const T = mk(6, 1); delete T.notes; delete T.stages; delete T.summary; const e = T.exchanges[0]; delete e.window; delete e.limitations; delete e.harm_ns; e.messages.forEach((m) => { delete m.codes; delete m.forecast_why; delete m.turning; delete m.flagged; }); show(T); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    r = await p.eval(`return { text: document.querySelector('#tf-test').innerText, dots: document.querySelectorAll('#tf-test .tf-dot').length };`);
    ok(r.dots === 6 && /This message/.test(r.text) && /No code was marked on this message/.test(r.text), 'a talk without the optional fields still draws, with nothing thrown', r.text.slice(0, 120));
    ok(p.logs.length === 0, 'no error in the console (odd data)', p.logs);
    await p.close();
  }
  {
    // a phone and big text
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN(['escalation'])); await q.eval(GO);
    const s = await q.eval(`const sc = document.querySelector('.tf-scroll'), d = document.querySelector('.tf-dot.sel .fill'); await new Promise((r) => setTimeout(r, 300)); const a = d.getBoundingClientRect(), b = sc.getBoundingClientRect(); return { scrolls: sc.scrollWidth > sc.clientWidth, left: Math.round(sc.scrollLeft), inView: a.left >= b.left - 1 && a.right <= b.right + 1, textPx: Math.round(parseFloat(getComputedStyle(document.querySelector('.tf-t')).fontSize) * (document.querySelector('.tf-svg').getBoundingClientRect().width / 640) * 10) / 10, page: document.documentElement.scrollWidth <= innerWidth };`);
    ok(s.scrolls && s.left > 0 && s.inView && s.page, 'on a phone the chart scrolls sideways inside its card, with the chosen dot in view, and the page does not scroll sideways', s);
    ok(s.textPx >= 11, 'the words of the chart keep a readable size on a phone (not squeezed with the chart)', s.textPx);
    await q.eval(`document.documentElement.style.fontSize = '32px'; await new Promise((r) => setTimeout(r, 400)); return 1;`);
    const big = await q.eval(`const out = [...document.querySelectorAll('.tf-root *')].filter((e) => !e.closest('.tf-scroll') && e.getBoundingClientRect().right > innerWidth + 1 && e.getBoundingClientRect().width > 0).map((e) => e.tagName + '.' + (e.className.baseVal !== undefined ? e.className.baseVal : e.className)); return { out: out.slice(0, 6), n: out.length, page: document.documentElement.scrollWidth <= innerWidth };`);
    ok(big.n === 0 && big.page, 'with the text at 200% on a narrow screen nothing of the tab is cut off at the right', big);
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} disagreement checks, ${bad} failed` : `ok: ${count} disagreement checks passed`);
process.exit(bad ? 1 : 0);
