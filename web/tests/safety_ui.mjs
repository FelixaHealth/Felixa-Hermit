// Tries the High Risk page (its own item of the menu) in a real Chrome (headless) with the fake backend:
//   - the menu: High Risk sits between Empathy and Review; no analysis: a plain note
//   - held matches (never an alert), questions, protective moves, the Sensitivity meter, What it reads (20), The 55 alerts (reference)
//   - 320 px with a finger
// Run: node web/tests/safety_ui.mjs      (PTB_CHROME sets Chrome)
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
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 900, folds: true, ...size }); await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); await p.sleep(500); return p; };
const RUN = (ticks) => `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
  location.hash = '#focus'; await sleep(500); for (const k of ${JSON.stringify(ticks)}) document.querySelector('.track-card[data-key="' + k + '"] input').click(); await sleep(300);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  return 1;`;
const PAGE = `return { step: document.documentElement.dataset.step, h1: (document.querySelector('main h1') || {}).textContent, text: document.querySelector('main').innerText, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent };`;
const GO = `${SLEEP} location.hash = '#safety'; await sleep(600); return 1;`;
try {
  {
    const p = await open();
    await p.eval(GO);
    let r = await p.eval(PAGE);
    ok(r.step === 'safety' && r.h1 === 'High Risk' && /There is no analysis in this visit yet/.test(r.text), 'with no analysis the High Risk page says so and offers to start one', r);
    const menu = await p.eval(`return [...document.querySelectorAll('.area-bar [data-area]')].filter((b) => !b.hidden).map((b) => b.textContent.trim());`);
    ok(menu.indexOf('High Risk') === menu.indexOf('Conflict') + 1 && menu.indexOf('Conflict') === menu.indexOf('Empathy') + 1 && menu.indexOf('Predictions') === menu.indexOf('High Risk') + 1 && menu.indexOf('Predictions') < menu.indexOf('Review'), 'Conflict, High Risk and Predictions are their own items of the menu, after Empathy and before Review', menu);
    await p.eval(RUN(['conflict'])); await p.eval(GO);
    r = await p.eval(PAGE);
    ok(r.step === 'safety' && /High Risk/.test(r.area || '') && r.h1 === 'High Risk', 'the menu marks High Risk when the page is open', r);
    const A = await p.eval(`const cards = [...document.querySelectorAll('.sf-card')]; const c = cards[0]; const tiles = [...document.querySelectorAll('#sf-panel > .esc-sums .esc-sum')].map((e) => e.innerText.replace(/\\s+/g, ' '));
      return { cards: cards.length, name: c && c.querySelector('h3').textContent, chip: c && c.querySelector('.sf-chip').textContent, boxes: c ? c.querySelectorAll('.sf-box').length : 0, q: c ? c.querySelectorAll('.sf-q li').length : 0, hot: c && c.classList.contains('hot'), evOpen: c && c.querySelector('details.pg-read').open, noPrint: c && c.querySelector('details.pg-read').classList.contains('no-print'),
        tiles, more: /show at a higher level/.test(document.querySelector('#sf-panel').innerText), foot: /does not mean a chat is safe/.test(document.querySelector('.sf-foot').innerText), text: document.querySelector('main').innerText, sens: document.querySelectorAll('.sens input').length, tabs: [...document.querySelectorAll('.esc-tabs [role=tab]')].map((b) => [b.textContent.trim(), Math.round(b.getBoundingClientRect().height)]) };`);
    ok(A.cards === 1 && A.name === 'Exposure threat for compliance' && /Held for a person to review/.test(A.chip) && A.boxes === 3 && A.q >= 3 && A.hot && A.evOpen === false && A.noPrint && /Held for review 1 matches/.test(A.tiles[0]) && /Detectors that read 8/.test(A.tiles[2]) && A.more && A.foot && A.sens === 4, 'at Balanced the page shows the held match with its pattern, questions and the messages behind a closed reviewer click, and says more show at a higher level', A);
    ok(A.tabs.length === 0 && !/The 55 alerts|What it reads/.test(A.text.replace(/What High Risk reads/g, '')), 'the High Risk page has no subtabs: the reference parts are in About', [A.tabs, (A.text.match(/.{30}(The 55 alerts|What it reads).{30}/) || [])[0]]);
    ok(!/\b(proven|proof|verdict|diagnos|accuracy)\b/i.test(A.text) && !/raised an alert|alert was raised/i.test(A.text) && /Nothing raises an alert/.test(A.text) && !/\b(manipulator|abuser|predator|criminal)\b/i.test(A.text), 'the page claims no proof, raises no alert and names no person as anything', A.text.slice(0, 160));
    await p.eval(`document.querySelector('[data-match=S001] details.pg-read summary').click(); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    ok(await p.eval(`return [...document.querySelectorAll('[data-match=S001] .cx-quote')].some((q) => q.offsetParent !== null && /Made-up words of message 30/.test(q.textContent));`), 'opening it shows the message (number, time, words)');
    // Review: each match can be reviewed in the Review section, and the teaching file takes the answer
    await p.eval(`document.querySelector('[data-review-match=S001]').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
    const RV = await p.eval(`const root = document.querySelector('.rv-overlay'); if (!root) return null; const art = root.querySelector('[data-exchange=S001]'); const card = root.querySelector('.rx-card');
      const out = { focus: document.activeElement === art, inReview: !!card, heading: card && card.querySelector('h3').textContent, read: !!art.querySelector('details.pg-read') };
      art.querySelector('input[value=right]').click(); card.querySelector('.pg-teach input[type=checkbox]').click(); await new Promise((r) => setTimeout(r, 100));
      const orig = URL.createObjectURL; URL.createObjectURL = (b) => { b.text().then((t) => { window.__sf = t; }); return orig.call(URL, b); };
      card.querySelector('.pg-teach button.btn-primary').click(); await new Promise((r) => setTimeout(r, 400)); URL.createObjectURL = orig; out.file = window.__sf; out.status = card.querySelector('.pg-teach [role=status]').textContent; return out;`);
    let sl = null; try { sl = JSON.parse((RV.file || '').trim().split('\n')[0]); } catch (e) { sl = null; }
    ok(RV && RV.focus && RV.inReview && /High Risk matches/.test(RV.heading) && RV.read && sl && sl.task === 'safety_match' && sl.match === 'S001' && sl.answer === 'right' && sl.detector === 'D15' && /Made-up words of message 30/.test(sl.messages[0].text) && /was saved to your Downloads folder\. 1 item is in it\./.test(RV.status), 'the Review button opens the Review section on that match, and the teaching file takes the answer (the messages, the detector, Right or Wrong)', { RV, sl });
    await p.key('Escape'); await p.sleep(400);
    const lvl = async (k) => p.eval(`document.querySelector('.sens input[value=${k}]').click(); await new Promise((r) => setTimeout(r, 400)); return { cards: document.querySelectorAll('.sf-card').length, tile: document.querySelector('#sf-panel > .esc-sums .esc-sum:nth-child(2)').innerText.replace(/\\s+/g, ' '), shared: (await import('/js/state.js')).S.sensitivity, say: document.querySelector('.sens-say').textContent };`);
    const sv = await lvl('sensitive'), cr = await lvl('careful');
    ok(sv.cards === 2 && /Questions to ask 1/.test(sv.tile) && sv.shared === 'sensitive' && /questions/.test(sv.say) && cr.cards === 1 && /Questions to ask 0/.test(cr.tile), 'the Sensitivity meter: Sensitive adds the question, Careful keeps the urgent one', { sv, cr });
    await lvl('balanced');
    await p.eval(`document.querySelector('.cf-info').click(); await new Promise((r) => setTimeout(r, 700)); const t = document.querySelector('[data-about=highrisk]'); [...t.querySelectorAll('details.ab-fold')][0].open = true; await new Promise((r) => setTimeout(r, 900)); return 1;`);
    const RD = await p.eval(`const t = document.querySelector('[data-about=highrisk]'); const d = [...t.querySelectorAll('.sf-read[data-detector]')]; return { n: d.length, ids: d.map((x) => x.dataset.detector).join(), open: d.filter((x) => x.open).length, first: d[0] && d[0].innerText.slice(0, 200), ai: [...t.querySelectorAll('.sf-read:not([data-detector]):not([data-alert])')].length, aiText: t.querySelector('.sf-airead') && t.querySelector('.sf-airead').innerText };`);
    ok(RD.n === 8 && RD.ids === 'D01,D02,D04,D06,D08,D09,D15,D16' && RD.open === 0 && /Direct threat or intimidation/.test(RD.first) && RD.ai === 2 && /12 behaviours/.test(RD.aiText) && /15 behaviours/.test(RD.aiText) && /second reading/.test(RD.aiText), 'About > High Risk > What it reads lists the eight detectors (coercion and danger) and the two AI readings, each folded away', RD);
    await p.eval(`const t = document.querySelector('[data-about=highrisk]'); [...t.querySelectorAll('details.ab-fold')][1].open = true; await new Promise((r) => setTimeout(r, 900)); return 1;`);
    const LB = await p.eval(`const t = document.querySelector('[data-about=highrisk]'); const d = [...t.querySelectorAll('.sf-read[data-alert]')]; return { n: d.length, first: d[0] && d[0].dataset.alert, last: d[d.length - 1] && d[d.length - 1].dataset.alert, read: d.filter((x) => /Read in part by/.test(x.querySelector('summary').textContent)).length, cats: t.querySelectorAll('select option').length };`);
    await p.eval(`const t = document.querySelector('[data-about=highrisk]'); const s = t.querySelector('select'); s.value = s.options[1].value; s.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
    const LB2 = await p.eval(`return document.querySelectorAll('[data-about=highrisk] .sf-read[data-alert]').length;`);
    ok(LB.n === 55 && LB.first === 'FBI-001' && LB.last === 'FBI-055' && LB.read === 12 && LB.cats > 2 && LB2 > 0 && LB2 < 55, 'About > High Risk > The 55 alerts: reference definitions, eight read in part (four by detectors, four by word rules), and a filter by group', { LB, LB2 });
    await p.eval(`document.querySelector('#overlay button[aria-label*=Close], #overlay .help-close, #overlay button')?.click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
    // the AI reading: a local model proposes, code proves; the person starts it, sees the time and the model, and the answer is merged and held
    const AI0 = await p.eval(`const c = document.querySelector('.sf-ai'); const sel = c && c.querySelector('select'); const b = c && c.querySelector('[data-ai-read]');
      return { has: !!c, models: sel ? [...sel.options].map((o) => o.textContent) : [], chosen: sel && sel.value, est: c && /About \\d+ (seconds|minutes) for 40 messages. Nothing leaves this computer\\./.test(c.innerText), btn: b && b.textContent.trim(), h: b && Math.round(b.getBoundingClientRect().height), cards: document.querySelectorAll('.sf-card').length };`);
    ok(AI0.has && AI0.models.length === 3 && AI0.chosen === 'qwen2.5:14b' && /Recommended/.test(AI0.models[1]) && AI0.est && AI0.btn === 'Read with the AI' && AI0.h >= 43.5 && AI0.cards === 1, 'the Held tab offers "Read with an AI": three local models (the recommended one chosen), the time it will take, and nothing leaves the computer', AI0);
    await p.eval(`document.querySelector('[data-ai-read]').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
    const AI1 = await p.eval(`const c = document.querySelector('.sf-ai'); return { status: c.querySelector('[role=status]') && c.querySelector('[role=status]').textContent, stop: [...c.querySelectorAll('button')].some((b) => /Stop reading/.test(b.textContent)) };`);
    for (let i = 0; i < 20 && !(await p.eval(`return !!document.querySelector('.sf-ai-done');`)); i++) await p.sleep(400);
    const AI2 = await p.eval(`const S = (await import('/js/state.js')).S; const cards = [...document.querySelectorAll('.sf-card')]; return { cards: cards.length, ai: cards.filter((c) => c.querySelector('.sf-chip.ai')).length, names: cards.map((c) => c.querySelector('h3').textContent), done: document.querySelector('.sf-ai-done').textContent, held: S.result.safety.held.length, summary: S.result.safety.summary.held, note: cards.find((c) => c.querySelector('.sf-chip.ai')).innerText.includes('Read by qwen2.5:14b') };`);
    ok(/Reading with qwen2.5:14b/.test(AI1.status || '') && AI1.stop && AI2.cards === 5 && AI2.ai === 4 && AI2.names.includes('Explicit intimidation for compliance') && AI2.names.includes('Dehumanising a group') && /Read by qwen2.5:14b/.test(AI2.done) && /4 matches added\. Every one is still held for a person\./.test(AI2.done) && AI2.held === 6 && AI2.summary === 6 && AI2.note, 'while it reads the page shows the model and a Stop button, then the matches are added, marked "Read by the AI", still held, with black flags for them', { AI1, AI2 });
    await p.eval(`location.hash = '#escalation'; await new Promise((r) => setTimeout(r, 700)); document.querySelectorAll('.esc-tabs [role=tab]')[1].click(); await new Promise((r) => setTimeout(r, 500)); return 1;`);
    ok(await p.eval(`return document.querySelectorAll('.esc-stage .esc-badge.b').length === 5;`), 'the black flags of the AI matches (coercion, violence and hate) are on the Escalation chart too (Balanced shows the urgent and the repeated ones)');
    ok(p.logs.length === 0, 'no error in the console (page)', p.logs);
    await p.close();
  }
  {
    const q = await open({ width: 320, height: 700, touch: true });
    await q.eval(RUN(['conflict'])); await q.eval(GO);
    const s = await q.eval(`const small = [...document.querySelectorAll('main button, main label, main summary')].filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map((e) => [e.tagName, (e.textContent || '').trim().slice(0, 16), Math.round(e.getBoundingClientRect().height)]); return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, small };`);
    ok(s.sw <= s.iw && s.small.length === 0, 'at 320 px nothing sticks out sideways and every control is 44 px high', s);
    await q.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} safety checks, ${bad} failed` : `ok: ${count} safety checks passed`);
process.exit(bad ? 1 : 0);
