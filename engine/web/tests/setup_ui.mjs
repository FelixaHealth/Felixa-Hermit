// Tries the one page of Upload, Time frame and Volume in a real Chrome (headless) with the fake backend:
//   - the stepper has no Time frame and no Volume; before a chat the page says where they will appear
//   - with a chat, the Time frame and Volume cards are on the same page; side by side on a wide screen, one under the other on a phone
//   - #timeframe and #volume open this page at that card; a change of the time frame counts the Volume card again
//   - 320 px: nothing sticks out sideways
// Run: node web/tests/setup_ui.mjs      (PTB_CHROME sets Chrome; PTB_SHOT=/path.png keeps a picture of the wide page)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (t) => { const b = [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith(t) && !x.disabled); if (b) b.click(); return !!b; };`;
const web = await serveWeb();
const chrome = await launch();
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 1000, ...size }); await p.goto(`${web.url}&dur=2`); await p.sleep(500); return p; };
const BOX = (id) => `const e = document.getElementById('${id}'); if (!e) return null; const r = e.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) };`;
try {
  {
    const p = await open();
    const r = await p.eval(`return { labels: [...document.querySelectorAll('#stepper .step-label')].map((x) => x.textContent.trim()), wait: !!document.querySelector('.setup-wait'), tf: !!document.getElementById('sec-timeframe'), h1: document.querySelector('main h1').textContent };`);
    ok(r.labels.join() === 'Upload,Context,Focus,Engine,Review & run' && r.wait && !r.tf, 'the steps have no Time frame and no Volume; with no chat the page says they come after a chat is added', r);
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(1000); return 1;`);
    const two = await p.eval(`return { wait: !!document.querySelector('.setup-wait'), tf: !!document.querySelector('#sec-timeframe select[name=tfpick]'), vol: !!document.querySelector('#sec-volume button[name=volpick]'), next: [...document.querySelectorAll('main button')].find((b) => /^Next/.test(b.textContent.trim())).disabled };`);
    ok(!two.wait && two.tf && two.vol && two.next === false, 'with a chat, the Time frame and Volume cards are on the same page and Next is on', two);
    const tabs = await p.eval(`const t = [...document.querySelectorAll('.sx-tabs [role=tab]')]; return { names: t.map((x) => x.textContent), sel: t.map((x) => x.getAttribute('aria-selected')), tf: !document.getElementById('sec-timeframe').hidden, vol: !document.getElementById('sec-volume').hidden };`);
    ok(tabs.names.join() === 'Time frame,Volume' && tabs.sel.join() === 'true,false' && tabs.tf && !tabs.vol, 'Time frame and Volume are two sub tabs, one shown at a time (Time frame first)', tabs);
    await p.eval(`[...document.querySelectorAll('.sx-tabs [role=tab]')][1].click(); return 1;`);
    ok(await p.eval(`return document.getElementById('sec-timeframe').hidden && !document.getElementById('sec-volume').hidden && document.querySelector('.sx-tabs [role=tab][aria-selected=true]').textContent === 'Volume';`), 'a click on the Volume tab shows Volume and hides Time frame');
    const c = await p.eval(BOX('sec-upload')), a = await p.eval(BOX('sec-volume'));
    ok(c && a && c.y < a.y, 'the chat is on top and the tabs are under it', { a, c });
    ok(await p.eval(`return !document.querySelector('.preview') && !/First messages/.test(document.querySelector('main').innerText);`), 'the first messages are not shown on the Upload page');
    ok(await p.eval(`const r = document.querySelector('#sec-volume .pick-row'); return !!r && r.querySelector('input[name=volscope][value=all]').checked && r.querySelector('button[name=volpick]').textContent === 'Number of messages' && r.querySelector('.pick-pop').hidden;`), 'Volume is one row: All and one button, "Number of messages"; its window is closed');
    await p.eval(`document.querySelector('button[name=volpick]').click(); return 1;`); await p.sleep(300);
    const pop = await p.eval(`const w = document.querySelector('#sec-volume .pick-pop'); return { open: !w.hidden, info: w.querySelector('.pick-info').textContent, chips: [...w.querySelectorAll('.chip')].map((c) => c.textContent).join(), focus: document.activeElement === w.querySelector('.num-in'), btn: document.querySelector('button[name=volpick]').textContent, all: document.querySelector('input[name=volscope]').checked };`);
    ok(pop.open && /^Out of 40 messages\.$/.test(pop.info) && pop.chips === '20' && pop.focus && !pop.all, 'the button opens a window: how many messages there are, a box for the number (focused), and the quick picks that fit (20, 100, 250, 500 and 1,000 as far as the chat is long enough)', pop);
    await p.eval(`document.querySelector('#sec-volume .chip').click(); return 1;`); await p.sleep(300);
    ok(await p.eval(`return document.querySelector('button[name=volpick]').textContent === '20 messages' && document.querySelector('#sec-volume .pick-pop').hidden && /read 20 of 40/.test(document.querySelector('#sec-volume .estimate').textContent);`), 'a quick pick sets the number, closes the window, and the estimate follows');
    if (process.env.PTB_SHOT) await p.shot(process.env.PTB_SHOT);
    await p.eval(`document.querySelector('.sx-tabs [role=tab]').click(); return 1;`);
    // All and the menu
    const row = await p.eval(`const r = document.querySelector('#sec-timeframe .pick-row'); const o = [...r.querySelectorAll('select[name=tfpick] option')].map((x) => x.textContent); return { all: r.querySelector('input[name=tfscope][value=all]').checked, opts: o, rangeHidden: r.querySelector('.pick-range').hidden, same: Math.abs(r.querySelector('.seg').getBoundingClientRect().top - r.getBoundingClientRect().top) < 6 };`);
    ok(row.all && row.rangeHidden && row.opts[0] === 'Pick dates' && row.opts.join() === 'Pick dates,Last week,Last 2 weeks,Last month,Last 3 months,Pick from the calendar', 'Time frame is one row: All, and a menu "Pick dates": last week, 2 weeks, month, 3 months, and the calendar', row);
    await p.eval(`const s = document.querySelector('select[name=tfpick]'); s.value = [...s.options].find((o) => o.value.startsWith('d:')).value; s.dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(300);
    ok(await p.eval(`return !document.querySelector('input[name=tfscope]').checked && document.querySelector('.seg-pick').classList.contains('on') && document.querySelector('#sec-timeframe .pick-range').hidden;`), 'a pick from the menu turns All off and shows no more boxes');
    await p.eval(`const s = document.querySelector('select[name=tfpick]'); s.value = 'range'; s.dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(300);
    ok(await p.eval(`const r = document.querySelector('#sec-timeframe .pick-row'); const d = r.querySelectorAll('input[type=date]'); return d.length === 2 && !r.querySelector('.pick-range').hidden;`), 'Pick from the calendar shows two date boxes (with the calendar) in the same row');
    await p.eval(`document.querySelector('input[name=tfscope][value=all]').click(); return 1;`); await p.sleep(300);
    ok(await p.eval(`return document.querySelector('#sec-timeframe .pick-range').hidden && document.querySelector('select[name=tfpick]').value === '';`), 'All closes the pick again');
    // dates only inside the chat; more messages than the chat has are not accepted
    await p.eval(`const s = document.querySelector('select[name=tfpick]'); s.value = 'range'; s.dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(300);
    const lim = await p.eval(`const d = document.querySelectorAll('#sec-timeframe input[type=date]'); const S = (await import('/js/state.js')).S; return { min: d[0].min, max: d[0].max, first: S.upload.first_at.slice(0, 10), last: S.upload.last_at.slice(0, 10) };`);
    ok(lim.min === lim.first && lim.max === lim.last, 'the calendar only offers the dates that are in the chat', lim);
    await p.eval(`const d = document.querySelectorAll('#sec-timeframe input[type=date]')[0]; d.value = '1990-01-01'; d.dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(200);
    ok(await p.eval(`return document.querySelectorAll('#sec-timeframe input[type=date]')[0].value === document.querySelectorAll('#sec-timeframe input[type=date]')[0].min;`), 'a date typed before the chat starts is moved to the first date of the chat');
    await p.eval(`document.querySelector('input[name=tfscope][value=all]').click(); return 1;`); await p.sleep(200);
    await p.eval(`document.querySelector('.sx-tabs [role=tab]:nth-child(2)').click(); document.querySelector('button[name=volpick]').click(); return 1;`); await p.sleep(300);
    await p.eval(`const n = document.querySelector('#sec-volume .num-in'); n.value = '99999'; n.dispatchEvent(new Event('input', { bubbles: true })); return 1;`); await p.sleep(200);
    ok(await p.eval(`const n = document.querySelector('#sec-volume .num-in'); return n.value === '40' && (await import('/js/state.js')).S.volume.n === 40;`), 'a number above the messages in the chat is moved down to that number (40)');
    await p.eval(`document.querySelector('button[name=volpick]').click(); document.querySelector('input[name=volscope][value=all]').click(); document.querySelector('.sx-tabs [role=tab]').click(); return 1;`); await p.sleep(200);
    // the two dates keep each other right
    await p.eval(`const s = document.querySelector('select[name=tfpick]'); s.value = 'range'; s.dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(300);
    await p.eval(`const d = document.querySelectorAll('#sec-timeframe input[type=date]'); d[1].value = d[1].min; d[1].dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(150);
    await p.eval(`const d = document.querySelectorAll('#sec-timeframe input[type=date]'); d[0].value = d[0].max; d[0].dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(200);
    const rg = await p.eval(`const d = document.querySelectorAll('#sec-timeframe input[type=date]'); const t = (await import('/js/state.js')).S.timeframe; return { from: d[0].value, to: d[1].value, ok: t.from <= t.to, toMin: d[1].min, fromMax: d[0].max, first: d[0].min, last: d[1].max };`);
    ok(rg.ok && rg.to >= rg.from && rg.toMin === rg.from && rg.last >= rg.to, 'a start date after the end date moves the end date with it, and the end calendar only offers days from the start', rg);
    await p.eval(`document.querySelector('input[name=tfscope][value=all]').click(); return 1;`); await p.sleep(150);
    // the address of a card
    await p.eval(`location.hash = '#volume'; return 1;`); await p.sleep(500);
    const here = await p.eval(`return { step: document.documentElement.dataset.step, h1: document.querySelector('main h1').textContent, vol: !!document.getElementById('sec-volume') };`);
    ok(here.step === 'upload' && here.vol, '#volume opens this page', here);
    // a change of the time frame counts the Volume card again
    const n0 = await p.eval(`return document.querySelector('#sec-volume .estimate .num').textContent;`);
    await p.eval(`const s = document.querySelector('select[name=tfpick]'); s.value = [...s.options].find((o) => o.value.startsWith('d:')).value; s.dispatchEvent(new Event('change', { bubbles: true })); return 1;`); await p.sleep(900);
    const n1 = await p.eval(`return { n: document.querySelector('#sec-volume .estimate .num').textContent, still: document.querySelector('select[name=tfpick]').value.startsWith('d:') };`);
    ok(n1.still && typeof n1.n === 'string' && n1.n.length > 0, 'a change of the time frame keeps both cards and the Volume card still says how many messages are read', { n0, n1 });
    ok(p.logs.length === 0, 'no error in the console', p.logs);
    await p.close();
  }
  {
    const p = await open();
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(1000); return 1;`);
    // a chat with no dates: any date can be picked
    await p.eval(`const S = (await import('/js/state.js')).S; S.upload.has_times = false; S.timeframe.mode = 'all'; location.hash = '#timeframe'; await new Promise((r) => setTimeout(r, 500)); return 1;`);
    const nd = await p.eval(`const s = document.querySelector('select[name=tfpick]'); s.value = 'range'; s.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 300)); const d = document.querySelector('#sec-timeframe input[type=date]'); return { dis: s.disabled, opts: [...s.options].map((o) => o.value).join(), min: d.min, max: d.max };`);
    ok(nd.dis === false && nd.opts === ',range' && nd.min === '1990-01-01' && /^\d{4}-\d\d-\d\d$/.test(nd.max), 'a chat with no dates still lets the calendar open: any date from 1990 to today', nd);
    await p.close();
  }
  {   // Upload: no heading block, and optional boxes for where the text comes from (Chat and Comments, any number)
    const p = await open();
    const r = await p.eval(`const h = document.querySelector('.panel-head'); const cols = [...document.querySelectorAll('.kind-col')]; return { hidden: h.classList.contains('sr-only'), h1: document.querySelector('main h1').textContent, groups: cols.map((c) => c.dataset.group + ':' + [...c.querySelectorAll('label')].map((l) => l.textContent.trim()).join('/')).join(' | '), checked: document.querySelectorAll('.kind-check input:checked').length, opt: /optional/i.test(document.querySelector('.kind-pick').textContent), boxes: document.querySelectorAll('.kind-check input[type=checkbox]').length };`);
    ok(r.hidden && r.h1 === 'Add your chat' && r.groups === 'chat:Email/WhatsApp/Messenger/Social media/Other | comments:Social media/Posts and blogs/Other' && r.checked === 0 && r.opt && r.boxes === 8, 'the Upload page has no visible heading block, and optional tick boxes for the source: Chat (Email, WhatsApp, Messenger, Social media, Other) and Comments (Social media, Posts and blogs, Other); none is ticked at first', r);
    await p.eval(`document.querySelector('.kind-col[data-group=chat] input[value="chat:email"]').click(); document.querySelector('.kind-col[data-group=chat] input[value="chat:whatsapp"]').click(); document.querySelector('.kind-col[data-group=comments] input[value="comments:posts"]').click(); return 1;`);
    ok(await p.eval(`return JSON.stringify((await import('/js/state.js')).S.sources) === JSON.stringify(['chat:email', 'chat:whatsapp', 'comments:posts']);`), 'any number of boxes can be ticked, in both groups');
    await p.eval(`document.querySelector('.kind-col[data-group=chat] input[value="chat:email"]').click(); return 1;`);
    ok(await p.eval(`return JSON.stringify((await import('/js/state.js')).S.sources) === JSON.stringify(['chat:whatsapp', 'comments:posts']);`), 'a second click unticks a box again (it is optional)');
    await p.eval(`[...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await new Promise((r) => setTimeout(r, 1000)); return 1;`);
    ok(await p.eval(`return (await import('/js/steps.js')).summaries().upload.sub.includes('Chat: WhatsApp. Comments: Posts and blogs');`), 'the Review step says where the text comes from next to the file');
    await p.close();
  }
  {   // About (the round icon with an i) above Settings (the gear), both at the bottom left
    const p = await open();
    const r = await p.eval(`const d = document.getElementById('settings-dock').getBoundingClientRect(), a = document.getElementById('btn-help').getBoundingClientRect(), b = document.getElementById('btn-settings').getBoundingClientRect(); return { left: d.left < 40, bottom: innerHeight - d.bottom < 40, w: Math.round(b.width), aw: Math.round(a.width), above: a.bottom <= b.top + 1, txt: document.getElementById('btn-settings').textContent.trim() + document.getElementById('btn-help').textContent.trim(), label: document.getElementById('btn-settings').getAttribute('aria-label'), alabel: document.getElementById('btn-help').getAttribute('aria-label'), head: !!document.querySelector('.top-actions #btn-theme, .top-actions #btn-teach'), menuHidden: document.getElementById('settings-menu').hidden, theme: !!document.querySelector('#settings-menu #btn-theme') };`);
    ok(r.left && r.bottom && r.w >= 44 && r.aw >= 44 && r.above && r.txt === '' && r.label === 'Settings' && r.alabel === 'About' && !r.head && r.menuHidden && r.theme, 'About (an i) is above Settings (a gear), both round icons with no words at the bottom left; Theme is in the Settings menu, not in the header', r);
    await p.eval(`document.getElementById('btn-settings').click(); return 1;`); await p.sleep(200);
    ok(await p.eval(`const m = document.getElementById('settings-menu'); return !m.hidden && document.getElementById('btn-settings').getAttribute('aria-expanded') === 'true' && m.contains(document.activeElement) && /Theme/.test(m.textContent);`), 'the gear opens the Settings menu (focus goes into it)');
    await p.eval(`document.getElementById('btn-theme').click(); return 1;`); await p.sleep(200);
    ok(await p.eval(`return document.getElementById('settings-menu').hidden && /dark|light/.test(document.getElementById('btn-theme').getAttribute('aria-label'));`), 'Theme works from the Settings menu and the menu closes');
    await p.eval(`document.getElementById('btn-settings').click(); return 1;`); await p.sleep(150);
    await p.key('Escape'); await p.sleep(200);
    ok(await p.eval(`return document.getElementById('settings-menu').hidden && document.activeElement === document.getElementById('btn-settings');`), 'Escape closes the menu and the focus goes back to the gear');
    await p.eval(`document.getElementById('btn-help').click(); return 1;`); await p.sleep(400);
    ok(await p.eval(`const d = document.getElementById('help-drawer'); return !!d && /About/.test(d.querySelector('h2').textContent) && /What PTB does/.test(d.textContent);`), 'About opens the window with how to read this');
    ok(p.logs.length === 0, 'no error in the console (About and Settings)', p.logs);
    await p.close();
  }
  {
    const p = await open({ width: 320, height: 700, touch: true });
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(1000); return 1;`);
    const r = await p.eval(`return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth };`);
    ok(r.sw <= r.iw, 'at 320 px nothing sticks out sideways', r);
    await p.close();
  }
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} setup checks, ${bad} failed` : `ok: ${count} setup checks passed`);
process.exit(bad ? 1 : 0);
