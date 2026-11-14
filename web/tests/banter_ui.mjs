// Tries the banter level on the Context step in a real Chrome (headless) with the fake backend:
//   - the Context step has a Banter group (Strict, Standard, Relaxed) that starts at the level of the picked context and says where the level comes from
//   - a level the person picked stays picked when another context is picked; "Use the level of ..." puts the level of the context back
//   - the Review step and the Results page say which level the run used (the picked one, or the one the context starts at)
//   - 320 px: nothing sticks out sideways
// Run: node web/tests/banter_ui.mjs      (PTB_CHROME sets Chrome; PTB_SKIP_CHROME=1 leaves the checks out on purpose)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (t) => { const b = [...document.querySelectorAll('main button, .app-foot button, button.btn-primary')].find((x) => x.textContent.trim().startsWith(t) && !x.disabled); if (b) b.click(); return !!b; };
  const ctxPick = async (key) => { const r = document.querySelector('input[name=ctx][value=' + key + ']'); r.click(); await sleep(250); };
  const useRules = async () => { location.hash = '#engine'; await sleep(400); const r = [...document.querySelectorAll('input[type="radio"]')].find((x) => /rules/i.test(x.value) || /rules/i.test(x.closest('label')?.textContent || '')); if (r) { r.click(); await sleep(300); } };
  const state = () => { const g = document.querySelector('[data-banter]'); if (!g) return null;
    return { checked: (g.querySelector('input[name=banter]:checked') || {}).value || null, values: [...g.querySelectorAll('input[name=banter]')].map((x) => x.value).join(), labels: [...g.querySelectorAll('.seg label')].map((x) => x.textContent.trim()).join(),
      text: g.querySelector('.banter-text').textContent, origin: g.querySelector('.banter-origin').textContent, reset: !!g.querySelector('.banter-origin button') }; };`;
const web = await serveWeb();
const chrome = await launch();
const open = async (size = {}) => { const p = await chrome.page({ width: 1280, height: 1000, ...size }); await p.goto(`${web.url}&dur=2`); await p.sleep(500); return p; };
try {
  {
    const p = await open();
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(1000); location.hash = '#context'; await sleep(500); return 1;`);
    const a = await p.eval(`${SLEEP} return state();`);
    ok(a && a.values === 'strict,standard,relaxed' && a.labels === 'Strict,Standard,Relaxed', 'the Context step has the three banter levels, in this order', a);
    ok(a && a.checked === 'standard' && /Set by your context, General\./.test(a.origin) && !a.reset, 'General starts at Standard and says the context set it', a);
    ok(a && /A laugh or a friendly word can excuse a dig or an insult/.test(a.text), 'the words under the group say what the level does', a);
    ok(await p.eval(`return /Banter is friendly teasing and rough talk between people who joke\\./.test(document.querySelector('main').innerText) && /The Escalation, Conflict, Predictions and Workplace pages follow it\\. The other results do not change\\./.test(document.querySelector('main').innerText) && /It also sets how much banter Felixa lets pass when it reads escalation\\./.test(document.querySelector('main').innerText);`), 'the step explains what banter is, what the setting changes and what it leaves alone');
    ok(await p.eval(`const g = document.querySelector('[data-banter] .seg'); return g.getAttribute('role') === 'radiogroup' && !!g.getAttribute('aria-label') && !!document.getElementById('banter-l') && !!document.getElementById('banter-h');`), 'the group is a radio group with a name, for a screen reader');

    const b = await p.eval(`${SLEEP} await ctxPick('online_community'); return state();`);
    ok(b && b.checked === 'relaxed' && /Set by your context, Online community\./.test(b.origin) && /Mild digs and a plain/.test(b.text), 'Online community starts at Relaxed', b);
    const c = await p.eval(`${SLEEP} await ctxPick('customer_service'); const one = state(); await ctxPick('public_institutions'); const two = state(); await ctxPick('private'); return [one, two, state()];`);
    ok(c[0].checked === 'strict' && c[1].checked === 'strict' && c[2].checked === 'standard', 'Customer service and Public institutions start at Strict, Private at Standard', c.map((x) => x.checked));

    const d = await p.eval(`${SLEEP} await ctxPick('online_community'); document.querySelector('input[name=banter][value=strict]').click(); await sleep(200); return state();`);
    ok(d.checked === 'strict' && /You picked this level\./.test(d.origin) && d.reset && /does not make it disappear/.test(d.text), 'a picked level says it was picked, and offers to go back to the one of the context', d);
    const e = await p.eval(`${SLEEP} await ctxPick('general'); const one = state(); await ctxPick('customer_service'); return [one, state()];`);
    ok(e[0].checked === 'strict' && e[1].checked === 'strict' && /You picked this level\./.test(e[0].origin), 'a level the person picked stays when another context is picked', e);
    const f = await p.eval(`${SLEEP} await ctxPick('general'); click('Use the level of General'); await sleep(300); return state();`);
    ok(f.checked === 'standard' && /Set by your context, General\./.test(f.origin) && !f.reset, 'the button "Use the level of General" puts the level of the context back', f);
    ok(await p.eval(`${SLEEP} const r = document.querySelector('input[name=banter][value=relaxed]'); r.focus(); r.click(); await sleep(200); return document.activeElement === r && state().checked === 'relaxed';`), 'picking a level keeps the focus on it (the group is not drawn again)');
    ok(await p.eval(`${SLEEP} await ctxPick('general'); document.querySelector('input[name=banter][value=strict]').click(); await sleep(200); const b = document.querySelector('.banter-origin button'); b.focus(); b.click(); await sleep(300); const a = document.activeElement; return !!a && a.name === 'banter' && a.checked && a.value === 'standard';`), 'after "Use the level of General" the focus goes to the level in use (the button is gone with the old group), not to the top of the page');
    ok(await p.eval(`const g = document.querySelector('[data-banter] .seg'); const ids = (g.getAttribute('aria-describedby') || '').split(' '); return ids.includes('banter-h') && ids.includes('banter-t') && ids.every((i) => !!document.getElementById(i));`), 'the group is described by the hint and by the words of the level, so a screen reader says them when it enters the group');
    await p.close();
  }
  {                                                                                       // the Review step and the Results page
    const p = await open();
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(1000); await useRules(); location.hash = '#context'; await sleep(500); await ctxPick('online_community'); location.hash = '#review'; await sleep(500); return 1;`);
    const r = await p.eval(`return document.querySelector('main').innerText;`);
    ok(/Online community/.test(r) && /Banter: Relaxed/.test(r), 'the Review step shows the context with its banter level', r.slice(0, 400));
    await p.eval(`${SLEEP} click('Run'); for (let i = 0; i < 80 && !document.querySelector('.summary-strip'); i++) { await sleep(300); document.querySelector('[data-open-quick]')?.click(); } await sleep(500); return 1;`);
    const res = await p.eval(`const s = document.querySelector('.summary-strip'); return s ? s.innerText : null;`);
    ok(res && /Online community/.test(res) && /Banter: Relaxed/.test(res), 'the Results page says the run was read at Relaxed (the level of the context)', res);
    await p.eval(`${SLEEP} location.hash = '#context'; await sleep(500); document.querySelector('input[name=banter][value=strict]').click(); await sleep(300); location.hash = '#review'; await sleep(500); return 1;`);
    const chg = await p.eval(`return { main: document.querySelector('main').innerText, note: [...document.querySelectorAll('.setup-run-line')].map((x) => x.textContent).join(' ') };`);
    ok(/Banter: Strict/.test(chg.main) && /Your choices changed since this result/.test(chg.note), 'a level picked after a run says the choices changed', chg);
    await p.eval(`${SLEEP} click('Run'); for (let i = 0; i < 80 && !/Banter: Strict/.test(document.querySelector('.summary-strip')?.innerText || ''); i++) { await sleep(300); document.querySelector('[data-open-quick]')?.click(); } await sleep(500); return 1;`);
    const res2 = await p.eval(`const s = document.querySelector('.summary-strip'); return s ? s.innerText : null;`);
    ok(res2 && /Banter: Strict/.test(res2), 'a run with a picked level is read at that level', res2);
    await p.close();
  }
  {
    const p = await open({ width: 320, height: 700, touch: true });
    await p.eval(`${SLEEP} click('Try the sample chat'); await sleep(1000); location.hash = '#context'; await sleep(500); await ctxPick('online_community'); return 1;`);
    const r = await p.eval(`return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, seg: Math.round(document.querySelector('[data-banter] .seg').getBoundingClientRect().right) };`);
    ok(r.sw <= r.iw && r.seg <= r.iw, 'at 320 px the banter group does not stick out sideways', r);
    await p.close();
  }
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} banter checks, ${bad} failed` : `ok: ${count} banter checks passed`);
process.exit(bad ? 1 : 0);
