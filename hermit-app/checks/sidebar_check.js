// Checks the side menu of hermit-app/index.html (the Felixa design): the animated logo, the order and names of the groups and pages, search, Collapse all, "/" and the light and dark looks.
// Run: node hermit-app/checks/sidebar_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path');
const APP = path.join(__dirname, '..'), PORT = 19550 + Math.floor(Math.random() * 300);
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: APP, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), cx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 1300, height: 1000 } }), pg = await cx.newPage(), errs = [], bad = [];
  const ok = (c, w) => { if (!c) bad.push(w); }; pg.on('pageerror', e => errs.push(e.message));
  await pg.route('**/api/**', r => r.fulfill({ status: 404, body: '{}' }));
  await pg.route('**/api/gate/products', r => r.fulfill({ status: 200, contentType: 'application/json', body: '{"hermit":true,"phantom":true,"requested":{}}' }));
  await pg.goto(`http://127.0.0.1:${PORT}/index.html`); await pg.waitForTimeout(2000); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
  const openAll = () => pg.evaluate(() => { document.querySelectorAll('#sbar .grpbtn[aria-controls]').forEach(b => { b.setAttribute('aria-expanded', 'true'); const c = document.getElementById(b.getAttribute('aria-controls')); if (c) c.classList.remove('hide'); }); });
  const seen = () => pg.evaluate(() => [...document.querySelectorAll('#sbar .grpbtn,#sbar .nv')].filter(e => e.offsetParent && !e.closest('.hide')).map(e => e.textContent.replace(/[▸›+]/g, '').trim()).filter(Boolean));
  // the logo
  const lg = await pg.evaluate(() => { const v = document.getElementById('sbx-logo'); return v && { tag: v.tagName, loop: v.loop, muted: v.muted, auto: v.autoplay, w: Math.round(v.getBoundingClientRect().width), dur: v.duration, paused: v.paused }; });
  ok(lg && lg.tag === 'VIDEO' && lg.loop && lg.muted && lg.auto && lg.w >= 80 && lg.dur > 10, 'an animated logo sits at the top: a muted, looping video'); ok(lg && !lg.paused, 'and it plays');
  await pg.click('#sbx-logo', { force: true }); await pg.waitForTimeout(250); ok(await pg.evaluate(() => document.getElementById('sbx-logo').paused), 'pressing the logo pauses it');
  await pg.click('#sbx-logo', { force: true }); await pg.waitForTimeout(250); ok(await pg.evaluate(() => !document.getElementById('sbx-logo').paused), 'and pressing it again plays it');
  // names and order
  await openAll(); await pg.waitForTimeout(300);
  const groups = await pg.evaluate(() => [...document.querySelectorAll('#sbar .nvplus,#sbar .grpbtn')].filter(e => e.offsetParent).map(e => e.textContent.replace(/[▸+]/g, '').trim()));
  ok(groups.join('|') === 'Raid Night Guild|Analysis|Community|Reports|Live|Appendix', 'the groups: workspace, Analysis, Community, Reports, Live, Appendix: ' + groups.join('|'));
  const reports = await pg.evaluate(() => [...document.querySelectorAll('#rp-items > .nv')].map(e => e.textContent.replace(/[▸›]/g, '').trim()));
  ok(reports.join('|') === 'Review|Stage Chart|Pattern Map|Pre-toxic Patterns|Toxic Patterns|De-escalation|Individual Profiles|Insights', 'Reports: ' + reports.join('|'));
  ok((await pg.evaluate(() => [...document.querySelectorAll('#lv-items > .nv')].map(e => e.textContent.trim()).join('|'))) === 'Connect|Radar|Moderation', 'Live: Connect, Radar, Moderation');
  ok((await pg.evaluate(() => [...document.querySelectorAll('#ap-items > .nv')].map(e => e.textContent.replace(/[▸›]/g, '').trim()).join('|'))).startsWith('Running an Analysis|Felixa Chat|Behaviour Patterns'), 'Appendix starts with Running an Analysis, Felixa Chat, Behaviour Patterns');
  await pg.evaluate(() => document.querySelector('#lv-items [data-s="moderation"]').click()); await pg.waitForTimeout(300);
  ok(await pg.evaluate(() => document.querySelector('main > section:not(.hide)').id) === 'radar', 'Moderation opens the Radar');
  // search
  await pg.fill('#sbx-q', 'toxic'); await pg.waitForTimeout(250); let v = await seen();
  ok(v.includes('Pre-toxic Patterns') && v.includes('Toxic Patterns') && !v.includes('Insights') && !v.includes('Connect'), 'search "toxic" keeps the matching pages and hides the rest: ' + v.slice(0, 12).join('|'));
  await pg.fill('#sbx-q', 'zzz'); await pg.waitForTimeout(250); ok(await pg.evaluate(() => !document.querySelector('.sbx-none').classList.contains('sbx-hide')), 'a search with no match says so');
  await pg.fill('#sbx-q', 'live'); await pg.waitForTimeout(250); v = await seen(); ok(v.includes('Live') && v.includes('Connect') && v.includes('Radar') && !v.includes('Review'), 'a group name keeps the whole group');
  await pg.fill('#sbx-q', ''); await pg.waitForTimeout(250); v = await seen(); ok(v.includes('Review') && v.includes('Connect') && v.includes('Insights'), 'clearing the search brings everything back');
  // Collapse all / Expand all
  await openAll(); await pg.waitForTimeout(200); ok(await pg.textContent('#sbx-all') === 'Collapse all', 'with groups open the button says Collapse all');
  await pg.click('#sbx-all'); await pg.waitForTimeout(250); ok(await pg.evaluate(() => [...document.querySelectorAll('#sbar .grpbtn[aria-controls]')].filter(b => b.id !== 'wp-fold' && b.id !== 'hm-fold' && b.offsetParent).every(b => b.getAttribute('aria-expanded') === 'false')) && await pg.textContent('#sbx-all') === 'Expand all', 'Collapse all folds every group and the button then says Expand all');
  await pg.click('#sbx-all'); await pg.waitForTimeout(250); ok(await pg.textContent('#sbx-all') === 'Collapse all' && (await seen()).includes('Review'), 'Expand all opens them again');
  // "/" goes to the search
  await pg.evaluate(() => document.activeElement && document.activeElement.blur()); await pg.keyboard.press('/'); ok(await pg.evaluate(() => document.activeElement.id) === 'sbx-q', 'the / key goes to the search');
  await pg.keyboard.press('Escape');
  // the footer
  ok((await pg.evaluate(() => [...document.querySelectorAll('.sbf-in .sbf-l')].filter(e => e.offsetParent).map(e => e.textContent).join())) === 'Settings,Dark mode,Login', 'the footer: Settings, Dark mode, Login');
  // light and dark
  const panel = () => pg.evaluate(() => getComputedStyle(document.getElementById('sbar')).backgroundColor);
  const light = await panel(); await pg.click('#sbf-look'); await pg.waitForTimeout(400); const dark = await panel();
  ok(light === 'rgb(255, 255, 255)' && dark === 'rgb(19, 20, 25)', 'light by default, dark in Dark mode: ' + light + ' / ' + dark);
  ok(await pg.evaluate(() => { const g = document.getElementById('rp-fold'), c = getComputedStyle(g); return c.backgroundImage.includes('linear-gradient') && g.getBoundingClientRect().height >= 35; }), 'a group has its soft gradient and a 36 px bar');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
