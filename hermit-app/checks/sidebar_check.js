// Checks the side menu of hermit-app/index.html (the joint Hermit + Phantom design: always black): the animated logo, the order and names of the groups and pages, search, Collapse all, "/" and the light and dark looks.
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
  const seen = () => pg.evaluate(() => [...document.querySelectorAll('#sbar .grpbtn,#sbar .nv')].filter(e => e.offsetParent && !e.closest('.hide')).map(e => [...e.childNodes].filter(n => !(n.classList && n.classList.contains('sx2-al'))).map(n => n.textContent).join('').replace(/[▸›+]/g, '').trim()).filter(Boolean));
  // the logo
  const lg = await pg.evaluate(() => { const v = document.getElementById('sbx-logo'); return v && { tag: v.tagName, loop: v.loop, muted: v.muted, auto: v.autoplay, w: Math.round(v.getBoundingClientRect().width), dur: v.duration, paused: v.paused }; });
  ok(lg && lg.tag === 'VIDEO' && lg.loop && lg.muted && lg.auto && lg.w >= 80 && lg.dur > 10, 'an animated logo sits at the top: a muted, looping video'); ok(lg && !lg.paused, 'and it plays');
  await pg.click('#sbx-logo', { force: true }); await pg.waitForTimeout(250); ok(await pg.evaluate(() => document.getElementById('sbx-logo').paused), 'pressing the logo pauses it');
  await pg.click('#sbx-logo', { force: true }); await pg.waitForTimeout(250); ok(await pg.evaluate(() => !document.getElementById('sbx-logo').paused), 'and pressing it again plays it');
  // names and order
  await openAll(); await pg.waitForTimeout(300);
  const groups = await pg.evaluate(() => [...document.querySelectorAll('#sbar .nvplus,#sbar .grpbtn')].filter(e => e.offsetParent).map(e => [...e.childNodes].filter(n => !(n.classList && n.classList.contains('sx2-al'))).map(n => n.textContent).join('').replace(/[▸+]/g, '').trim()));
  ok(groups.join('|') === 'Raid Night Guild|Analysis|Community|Escalation|Live|Help', 'the groups: workspace, Analysis, Community, Escalation, Live, Help: ' + groups.join('|'));
  const reports = await pg.evaluate(() => [...document.querySelectorAll('#rp-items > .nv:not([hidden])')].map(e => e.textContent.replace(/[▸›]/g, '').trim()));
  ok(reports.join('|') === 'Stage Chart|Pattern Map|Pre-toxic Patterns|Toxic Patterns|De-escalation|Individual Profiles|Insights', 'Escalation (no Review row): ' + reports.join('|'));
  ok((await pg.evaluate(() => [...document.querySelectorAll('#lv-items > .nv:not([hidden])')].map(e => e.textContent.trim()).join('|'))) === 'Connect|Radar', 'Live: Connect, Radar (Moderation is not listed)');
  ok((await pg.evaluate(() => [...document.querySelectorAll('#ap-items > .nv')].map(e => e.textContent.replace(/[▸›]/g, '').trim()).join('|')))=== 'Decipher|Running an Analysis|Felixa Chat|Behaviour Patterns|Manuals', 'Help: Decipher, Running an Analysis, Felixa Chat, Behaviour Patterns, Manuals');
  await pg.evaluate(() => document.querySelector('#lv-items [data-s="moderation"]').click()); await pg.waitForTimeout(300);
  ok(await pg.evaluate(() => document.querySelector('main > section:not(.hide)').id) === 'radar', 'Moderation opens the Radar');
  // search
  await pg.fill('#sbx-q', 'toxic'); await pg.waitForTimeout(250); let v = await seen();
  ok(v.includes('Pre-toxic Patterns') && v.includes('Toxic Patterns') && !v.includes('Insights') && !v.includes('Connect'), 'search "toxic" keeps the matching pages and hides the rest: ' + v.slice(0, 12).join('|'));
  await pg.fill('#sbx-q', 'zzz'); await pg.waitForTimeout(250); ok(await pg.evaluate(() => !document.querySelector('.sbx-none').classList.contains('sbx-hide')), 'a search with no match says so');
  await pg.fill('#sbx-q', 'live'); await pg.waitForTimeout(250); v = await seen(); ok(v.includes('Live') && v.includes('Connect') && v.includes('Radar') && !v.includes('Insights'), 'a group name keeps the whole group');
  await pg.fill('#sbx-q', ''); await pg.waitForTimeout(250); v = await seen(); ok(v.includes('Stage Chart') && v.includes('Connect') && v.includes('Insights'), 'clearing the search brings everything back');
  // Collapse all / Expand all
  await openAll(); await pg.waitForTimeout(200); ok(await pg.textContent('#sbx-all') === 'Collapse all', 'with groups open the button says Collapse all');
  await pg.click('#sbx-all'); await pg.waitForTimeout(250); ok(await pg.evaluate(() => [...document.querySelectorAll('#sbar .grpbtn[aria-controls]')].filter(b => b.id !== 'wp-fold' && b.id !== 'hm-fold' && b.offsetParent).every(b => b.getAttribute('aria-expanded') === 'false')) && await pg.textContent('#sbx-all') === 'Expand all', 'Collapse all folds every group and the button then says Expand all');
  await pg.click('#sbx-all'); await pg.waitForTimeout(250); ok(await pg.textContent('#sbx-all') === 'Collapse all' && (await seen()).includes('Stage Chart'), 'Expand all opens them again');
  // "/" goes to the search
  await pg.evaluate(() => document.activeElement && document.activeElement.blur()); await pg.keyboard.press('/'); ok(await pg.evaluate(() => document.activeElement.id) === 'sbx-q', 'the / key goes to the search');
  await pg.keyboard.press('Escape');
  // the footer: Dark mode and Logout only; Settings sits under Live
  ok((await pg.evaluate(() => [...document.querySelectorAll('.sbf-in .sbf-l')].filter(e => e.offsetParent).map(e => e.textContent).join())) === 'Dark mode,Logout', 'the footer: Dark mode, Logout');
  ok(await pg.evaluate(() => { const s = document.getElementById('sx2-set'), l = document.getElementById('lv-items'), h = document.getElementById('ap-fold'); return !!s && l.nextElementSibling === s && s.nextElementSibling.contains(h) || s.nextElementSibling === h; }), 'Settings sits right under Live, and Help right under Settings');
  ok(await pg.evaluate(() => { const s = document.querySelector('#sx2-set svg path'); return !!s && s.getAttribute('stroke') === '#efc884'; }), 'Settings has the gold gear');
  // always black: the same in a light page and in a dark page; the switch changes the pages only
  const panel = () => pg.evaluate(() => { const c = getComputedStyle(document.getElementById('sbar')); return c.backgroundColor + ' ' + (c.backgroundImage.match(/rgb\([^)]*\)/g) || []).join(' '); });
  const lum = t => { const m = t.match(/\d+/g).map(Number); return (m[0] + m[1] + m[2]) / 3; };
  const light = await panel(), pageLight = await pg.evaluate(() => getComputedStyle(document.body).backgroundColor);
  await pg.click('#sbf-look'); await pg.waitForTimeout(400); const dark = await panel(), pageDark = await pg.evaluate(() => getComputedStyle(document.body).backgroundColor);
  ok(lum(light) < 30 && lum(dark) < 30 && pageLight !== pageDark, 'the menu is black in a light page and in a dark page, and the switch changed the page: ' + light + ' / ' + dark + ' | ' + pageLight + ' / ' + pageDark);
  // the title and the arrow are two controls
  await pg.evaluate(() => { document.querySelectorAll('#sbar .grpbtn[aria-controls]').forEach(b => { if (b.id !== 'wp-fold') { b.setAttribute('aria-expanded', 'false'); const c = document.getElementById(b.getAttribute('aria-controls')); if (c) c.classList.add('hide'); } }); });
  const open = id => pg.evaluate(i => document.getElementById(i).getAttribute('aria-expanded') === 'true', id), sec = () => pg.evaluate(() => document.querySelector('main > section:not(.hide)').id);
  await pg.click('#rp-fold ~ .sx2-chev'); await pg.waitForTimeout(200); ok(await open('rp-fold') && await sec() !== 'results', 'the Escalation arrow only opens the group');
  await pg.click('#rp-fold ~ .sx2-chev'); await pg.waitForTimeout(200); ok(!(await open('rp-fold')), 'and a second press closes it');
  await pg.click('#rp-fold'); await pg.waitForTimeout(400); ok(await open('rp-fold') && await sec() === 'results', 'the Escalation title opens the group and its Review page');
  await pg.click('#rp-fold'); await pg.waitForTimeout(300); ok(await open('rp-fold') && await sec() === 'results', 'a second press on the title keeps the group open');
  await pg.click('#cm-fold ~ .sx2-chev'); await pg.waitForTimeout(250); ok(await open('cm-fold') && await sec() === 'results', 'the Community arrow only opens its group (the page stays)');
  await pg.click('#cm-fold ~ .sx2-chev'); await pg.waitForTimeout(250); ok(!(await open('cm-fold')), 'and closes it again');
  await pg.click('#cm-fold'); await pg.waitForTimeout(800); ok(await open('cm-fold') && await sec() === 'phantom', 'the Community title opens the group and the Community overview');
  ok(await pg.evaluate(() => [...document.querySelectorAll('#cm-items > .nv:not([hidden])')].map(e => e.textContent.trim()).join('|')) === 'Vibe Check|Sentiment|Badges & Alerts|Heated Language|Empathy', 'Community lists Vibe Check, Sentiment, Badges & Alerts, Heated Language, Empathy (no Overview, no High Risk)');
  // search words: Overview finds Community, Review finds Escalation
  await pg.evaluate(() => document.querySelectorAll('#sbar .grpbtn[aria-controls]').forEach(b => { if (b.id !== 'wp-fold') { b.setAttribute('aria-expanded', 'false'); const c = document.getElementById(b.getAttribute('aria-controls')); if (c) c.classList.add('hide'); } }));
  await pg.fill('#sbx-q', 'overview'); await pg.waitForTimeout(250); v = await seen(); ok(v.includes('Community') && !v.includes('Escalation') && !v.includes('Live'), 'searching Overview finds Community: ' + v.slice(0, 6).join('|'));
  await pg.fill('#sbx-q', 'review'); await pg.waitForTimeout(250); v = await seen(); ok(v.includes('Escalation') && !v.includes('Community'), 'searching Review finds Escalation: ' + v.slice(0, 6).join('|'));
  await pg.fill('#sbx-q', 'settings'); await pg.waitForTimeout(250); ok(await pg.evaluate(() => !document.getElementById('sx2-set').classList.contains('sbx-hide')), 'searching Settings finds Settings');
  await pg.fill('#sbx-q', 'zzz'); await pg.waitForTimeout(250); ok(await pg.evaluate(() => document.getElementById('sx2-set').classList.contains('sbx-hide')), 'and a word that matches nothing hides it');
  await pg.focus('#sbx-q'); await pg.keyboard.press('Escape'); await pg.waitForTimeout(250); ok((await pg.inputValue('#sbx-q')) === '' && (await pg.evaluate(() => !document.getElementById('sx2-set').classList.contains('sbx-hide'))), 'Escape clears the search');
  // Settings opens the Settings menu under its own row; Help children open their pages
  await pg.click('#sx2-set'); await pg.waitForTimeout(300); ok(await pg.evaluate(() => { const m = document.querySelector('#sbar .sbm'); return !!m && m.previousElementSibling && m.previousElementSibling.id === 'sx2-set' && [...m.querySelectorAll('.sbm-i')].some(b => /Environment/.test(b.textContent)); }), 'Settings opens the Settings menu right under its row');
  await pg.click('#sx2-set'); await pg.waitForTimeout(200); ok(await pg.evaluate(() => !document.querySelector('#sbar .sbm')), 'and a second press closes it');
  await pg.evaluate(() => { const b = document.getElementById('ap-fold'); b.setAttribute('aria-expanded', 'true'); document.getElementById('ap-items').classList.remove('hide'); });
  for (const [k, sid] of [['deciphier', 'deciphier'], ['man-run', 'manual'], ['man-chat', 'manual'], ['bpt', 'bpt']]) { await pg.evaluate(x => document.querySelector('#ap-items > [data-s="' + x + '"]').click(), k); await pg.waitForTimeout(350); ok(await sec() === sid, 'Help: ' + k + ' opens ' + sid + ' (got ' + await sec() + ')'); }
  await pg.evaluate(() => document.querySelector('#ap-items > [data-s="deciphier"]').click()); await pg.waitForTimeout(300);
  ok(await pg.evaluate(() => !/Deciphier/.test(document.body.innerText) && /Decipher/.test(document.querySelector('#deciphier h1').textContent)), 'the Decipher page and menu use the spelling Decipher');
  ok(await pg.evaluate(() => { const g = document.getElementById('rp-fold'), c = getComputedStyle(g); return c.backgroundImage.includes('linear-gradient') && g.getBoundingClientRect().height >= 35; }), 'a group has its soft gradient and a 36 px bar');
  // a phone: the menu is a drawer, every row is easy to touch, and nothing runs off the screen
  { const mx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }), ph = await mx.newPage();
    await ph.route('**/api/**', r => r.fulfill({ status: 404, body: '{}' })); await ph.route('**/api/gate/products', r => r.fulfill({ status: 200, contentType: 'application/json', body: '{"hermit":true,"phantom":true,"requested":{}}' }));
    await ph.goto(`http://127.0.0.1:${PORT}/index.html`); await ph.waitForTimeout(2000); await ph.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); document.getElementById('sbar').classList.add('open'); document.querySelectorAll('#sbar .grpbtn[aria-controls]').forEach(x => { if (x.id !== 'wp-fold') { x.setAttribute('aria-expanded', 'true'); const c = document.getElementById(x.getAttribute('aria-controls')); if (c) c.classList.remove('hide'); } }); }); await ph.waitForTimeout(500);
    const m = await ph.evaluate(() => { const sb = document.getElementById('sbar').getBoundingClientRect(); const rows = [...document.querySelectorAll('#sbar .grpbtn:not(#wp-fold),#sbar .nv,#sbar .sx2-set,#sbar .sbf-b')].filter(e => e.offsetParent && !e.closest('.hide') && !e.hidden && !e.classList.contains('nvsub')); return { w: Math.round(sb.width), right: Math.round(sb.right), short: rows.filter(e => e.getBoundingClientRect().height < 39).map(e => e.textContent.trim().slice(0, 18)), wide: rows.filter(e => e.getBoundingClientRect().right > sb.right + 1).map(e => e.textContent.trim().slice(0, 18)), scroll: document.getElementById('sbar').scrollWidth <= document.getElementById('sbar').clientWidth + 1 }; });
    ok(m.right <= 390 && m.short.length === 0 && m.wide.length === 0 && m.scroll, 'on a phone the menu fits, every row is at least 40 px tall and nothing runs sideways: ' + JSON.stringify(m)); await mx.close(); }
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); process.exit(bad.length ? 1 : 0);
})();
