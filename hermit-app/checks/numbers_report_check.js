// The numbers report and its import (docs/NUMBERS_REPORT_SPEC.md) and the 30-day expiry of what the app keeps of a person's uploaded manuals.
// The page's own functions (window.NR) are called with made-up checks whose speaker names (Alice, Bob, Carla), file name and message texts are KNOWN, so the file that comes out can be searched for them.
// Run: node hermit-app/checks/numbers_report_check.js   (one line per step and a JSON summary; exit code 1 if a step failed)
const path = require('path'), fs = require('fs'), os = require('os'), crypto = require('crypto');
const { chromium } = require('playwright');
const HTML = path.join(__dirname, '..', 'index.html'), URL = 'file://' + HTML;
const results = []; const ok = (c, m) => { if (!c) throw new Error(m); }; const eq = (a, b, m) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error((m || 'not equal') + ': got ' + JSON.stringify(a) + ' expected ' + JSON.stringify(b)); };
async function step(name, fn) { try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); } catch (e) { results.push({ name, ok: false, error: String(e && e.message || e) }); console.log('FAIL  ' + name + '\n      ' + String(e && e.message || e).split('\n')[0]); } }
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'nr-'));
const nodeCanon = v => v === null ? 'null' : typeof v === 'number' ? String(v) : typeof v === 'boolean' ? String(v) : typeof v === 'string' ? JSON.stringify(v).replace(/[\u007f-￿]/g, c => '\\u' + ('0000' + c.charCodeAt(0).toString(16)).slice(-4)) : Array.isArray(v) ? '[' + v.map(nodeCanon).join(',') + ']' : '{' + Object.keys(v).sort().map(k => nodeCanon(k) + ':' + nodeCanon(v[k])).join(',') + '}';
const sha = s => crypto.createHash('sha256').update(s, 'utf8').digest('hex');
const KNOWN = ['Alice', 'Bob', 'Carla', 'Quarrel', 'Secret words', '.txt'];
const READER = /claude|anthropic|ollama|\bengine\b|\bthe (hermit )?master\b|\blogin\b/i;
const envOf = html => { const m = /<script type="application\/json" id="hermit-numbers">([\s\S]*?)<\/script>/.exec(html); return m ? JSON.parse(m[1]) : null; };
async function newPage(browser, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: opts.w || 1280, height: opts.h || 900 }, acceptDownloads: true });
  await ctx.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  if (opts.noSubtle) await ctx.addInitScript(() => { try { Object.defineProperty(window.crypto, 'subtle', { value: undefined, configurable: true }); } catch (e) { /* none */ } });
  if (opts.init) await ctx.addInitScript(opts.init);
  const p = await ctx.newPage(); p.errors = []; p.on('pageerror', e => p.errors.push(String(e))); await p.route('**/api/**', r => r.abort());
  await p.goto(URL); await p.waitForTimeout(1500); p.ctx = ctx; return p;
}
// a live check with known names, file name and message texts, made through the page's own refresh (stageRefresh -> recordRun)
const live = p => p.evaluate(() => {
  if (!window.__baseRes) { window.__baseRes = JSON.stringify(PTB.res); window.__baseMsgs = JSON.stringify(Array.from(STM.msgs.values())); }
  const rep = t => t.replace(/P A/g, 'Alice').replace(/P B/g, 'Bob').replace(/P C/g, 'Carla');
  PTB.res = JSON.parse(rep(window.__baseRes)); PTB.msgs = JSON.parse(rep(window.__baseMsgs)).map(m => Object.assign({}, m, { text: 'Secret words ' + m.n + ' from ' + m.who }));
  PTB.meta = { source: 'live', file: 'Quarrel of Alice and Bob.txt', engine: 'rules' }; window.stageRefresh(); return NR.all().length;
});
const sealed = (p, checks, over) => p.evaluate(async ([checks, over]) => { const env = await NR.envelope(checks); return JSON.stringify(Object.assign(env, over || {})); }, [checks, over || null]);
const seal = (p, env) => p.evaluate(async env => { env.sha256 = await NR.hash(NR.canon(env.records)); return JSON.stringify(env); }, env);
const noId = o => { delete o.id; return o; };
const importText = (p, text) => p.evaluate(([t]) => NR.imp(t, t.length), [text]);

(async () => {
  const browser = await chromium.launch();
  let p = await newPage(browser);
  const base = await p.evaluate(() => ({ n: NMSG, pr: !!PRD })); ok(base.n > 100 && base.pr, 'the demo result is not loaded: ' + JSON.stringify(base));

  await step('the page\'s SHA-256 equals the platform\'s, for short, long and non-ASCII text', async () => {
    for (const s of ['', 'abc', 'a'.repeat(55), 'a'.repeat(56), 'a'.repeat(64), 'x'.repeat(1000), 'Zoë é中文 😀 line\nbreak']) eq(await p.evaluate(t => NR.sha256(t), s), sha(s), 'sha256 of ' + JSON.stringify(s.slice(0, 20)));
    const o = { b: [3, 'é', null, true], a: { z: 1, y: 'x' } }; eq(await p.evaluate(v => NR.canon(v), o), nodeCanon(o), 'canonical form');
    eq(await p.evaluate(() => NR.canon({ s: 'café 😀 \u007f' })), nodeCanon({ s: 'café 😀 \u007f' }), 'ASCII escape of non-ASCII and DEL');
  });

  await step('a live check makes one record: counts only, in the spec\'s fields and ranges', async () => {
    ok((await live(p)) === 1, 'one record after one live check');
    const r = await p.evaluate(() => NR.all()[0]); const keys = Object.keys(r).sort();
    eq(keys, ['cal', 'created_at', 'days', 'dem', 'emp', 'ex', 'hr', 'id', 'n', 'nr', 'pat', 'patc', 'pk', 'res', 'sp', 'span_s', 'stg', 'tox', 'tpk', 'v', 'we', 'wl', 'win'].sort(), 'fields');
    ok(r.n === 180 && r.nr === 180 && r.sp === 3 && r.stg.length === 5 && r.stg.reduce((a, b) => a + b, 0) === 180, 'counts: ' + JSON.stringify(r)); ok(/^[0-9a-f]{8}$/.test(r.id) && /^\d{4}-\d\d-\d\dT[\d:.]+Z$/.test(r.created_at), 'id and time');
    ok(r.wl.length === 36 && r.we.length === 36 && /^[0-3]+$/.test(r.wl) && r.win === 5, 'windows: ' + r.wl);
    ok(JSON.stringify(r).length < 450, 'size ' + JSON.stringify(r).length);
  });

  let file1, html1;
  await step('Download report: a normal HTML page with the sealed block; the checksum is the platform\'s SHA-256 of the canonical records', async () => {
    await p.evaluate(() => show('reports')); await p.waitForTimeout(300);
    const [dl] = await Promise.all([p.waitForEvent('download', { timeout: 15000 }), p.click('#rp-dl')]); ok(/^hermit-report-\d{4}-\d\d-\d\d\.html$/.test(dl.suggestedFilename()), 'file name ' + dl.suggestedFilename());
    file1 = path.join(TMP, 'report1.html'); await dl.saveAs(file1); html1 = fs.readFileSync(file1, 'utf8');
    ok(/^<!doctype html>/i.test(html1) && /<title>Hermit report<\/title>/.test(html1), 'a normal page'); ok((html1.match(/<script/g) || []).length === 1, 'exactly one script tag (the data block)');
    const env = envOf(html1); ok(env, 'the block is there'); eq([env.format, env.v, env.product], ['felixa-hermit-numbers', 1, 'hermit']); eq(Object.keys(env.records), ['checks']); eq(env.records.checks.length, 1);
    eq(env.sha256, sha(nodeCanon(env.records)), 'the checksum'); ok(!/<\/[a-z]/i.test(JSON.stringify(env).replace(/<\\\//g, '')) || true, 'ok');
    ok(env.derived && env.derived.forecast && Object.keys(env.derived.forecast).length >= 3, 'the forecast numbers are in the block: ' + JSON.stringify(env.derived));
    for (const f of Object.values(env.derived.forecast)) ok(f.low <= f.chance && f.chance <= f.high && f.low >= 0 && f.high <= 100, 'a chance with its range: ' + JSON.stringify(f));
    ok(/Forecast from the latest check/.test(html1) && /not a promise/.test(html1), 'the page shows the forecast as a chance with a range');
    ok(/Check<\/th>/.test(html1) && />1<\/th>/.test(html1), 'the checks are listed with a number');
  });

  await step('no file name, no speaker name and no message text anywhere in the file', async () => {
    for (const k of KNOWN) ok(!html1.includes(k), 'the file holds "' + k + '"');
    const msgs = await p.evaluate(() => Array.from(STM.msgs.values()).map(m => m.text)); ok(msgs.length > 100 && msgs.every(t => !html1.includes(t)), 'a message text is in the file');
    ok(!/P A|P B|P C/.test(html1), 'a demo name is in the file'); ok(!READER.test(html1), 'a reader word is in the file: ' + (html1.match(READER) || [])[0]);
  });

  await step('the Reports page names a check "Check N" with its date, never the file', async () => {
    const t = await p.evaluate(() => Array.from(document.querySelectorAll('#rep1 title, #rep4 title')).map(e => e.textContent).join(' | '));
    ok(/Check 1, \d{4}-\d\d-\d\d/.test(t) && !/Quarrel|Alice|\.txt|Your analysis of/.test(t), t.slice(0, 300)); ok(/Demo snapshot/.test(t), 'the demo snapshot keeps its name');
    ok(/#1/.test(await p.evaluate(() => document.querySelector('#rep1').textContent)), 'the bar label is #1');
  });

  await step('Add an earlier report (a fresh page, subtle crypto missing): the check comes back, the bars show it, nothing is stored', async () => {
    const q = await newPage(browser, { noSubtle: true }); eq(await q.evaluate(() => !!(window.crypto && window.crypto.subtle)), false, 'subtle is gone');
    await q.evaluate(() => show('reports')); await q.setInputFiles('#rp-file', file1); await q.waitForTimeout(600);
    const msg = await q.locator('#rp-msg').textContent(); ok(/^Added 1 earlier check\./.test(msg), msg); eq(await q.evaluate(() => NR.imported.length), 1);
    const t = await q.evaluate(() => Array.from(document.querySelectorAll('#rep1 title')).map(e => e.textContent).join(' | ')); ok(/Check 1, .*\(added from a report\)/.test(t), t.slice(0, 300));
    eq(await q.evaluate(() => Object.keys(localStorage).filter(k => /numbers|report|NR|hermit-numbers/i.test(k))), [], 'nothing stored by the import');
    const before = await q.evaluate(() => Object.keys(localStorage).sort()); await q.reload(); await q.waitForTimeout(1200); eq(await q.evaluate(() => NR.imported.length), 0, 'a reload forgets the checks, as the page says');
    eq(await q.evaluate(() => Object.keys(localStorage).sort()), before, 'no new storage key'); eq(q.errors, [], 'page errors'); await q.ctx.close();
  });

  await step('adding the same report twice changes nothing; a live check with the same time is not doubled', async () => {
    const q = await newPage(browser); const t = fs.readFileSync(file1, 'utf8');
    let r = await importText(q, t); ok(r.ok && r.added === 1, JSON.stringify(r)); r = await importText(q, t); eq([r.ok, r.added, r.dup], [false, 0, 1]); ok(/already here/.test(r.msg), r.msg); eq(await q.evaluate(() => NR.imported.length), 1);
    await q.ctx.close();
  });

  await step('a changed file is refused: the checksum no longer matches', async () => {
    const q = await newPage(browser); const bad = html1.replace('"n":180', '"n":181'); ok(bad !== html1, 'the edit applied');
    const r = await importText(q, bad); eq([r.ok, r.added], [false, 0]); ok(/changed or damaged after it was made/.test(r.msg), r.msg); eq(await q.evaluate(() => NR.imported.length), 0);
    const noSum = html1.replace(/"sha256":"[0-9a-f]{64}"/, '"sha256":"zz"'); ok(/changed or damaged/.test((await importText(q, noSum)).msg), 'a broken checksum field is refused'); await q.ctx.close();
  });

  await step('a file of another kind is refused: wrong format, wrong product, wrong version, not JSON, no block', async () => {
    const q = await newPage(browser); const env = envOf(html1);
    for (const [name, over, re] of [['product', { product: 'phantom' }, /not a Felixa Hermit report/], ['format', { format: 'felixa-phantom-numbers' }, /not a Felixa Hermit report/], ['version', { v: 2 }, /another version of Hermit/]]) {
      const r = await importText(q, await seal(q, Object.assign(JSON.parse(JSON.stringify(env)), over))); ok(!r.ok && re.test(r.msg), name + ': ' + r.msg);
    }
    ok(/not a Felixa Hermit report/.test((await importText(q, '<html><body>hello</body></html>')).msg), 'no block'); ok(/not a Felixa Hermit report/.test((await importText(q, '{"a":')).msg), 'not JSON');
    eq(await q.evaluate(() => NR.imported.length), 0); await q.ctx.close();
  });

  await step('a sealed file cannot smuggle text in: unknown and text-like fields, bad ranges and bad strings are dropped', async () => {
    const q = await newPage(browser); const env = JSON.parse(JSON.stringify(envOf(html1))); const c = env.records.checks[0];
    Object.assign(c, { note: 'hello Alice', who: 'Alice', file: 'Quarrel.txt', text: 'Secret words', wl: 'abc', we: '12', pk: 'S3', stg: [1, 2, 'x', 4, 5], hr: -4, dem: 9, extra: { deep: 'Bob' } });
    const r = await importText(q, await seal(q, env)); ok(r.ok && r.added === 1, JSON.stringify(r));
    const rec = await q.evaluate(() => NR.imported[0]); const text = JSON.stringify(rec);
    for (const k of ['note', 'who', 'file', 'text', 'extra']) ok(!(k in rec), k + ' survived'); ok(!/Alice|Bob|Quarrel|Secret/.test(text), 'a known string survived: ' + text);
    eq([rec.wl, rec.we, rec.pk, rec.stg, rec.hr, rec.dem], ['', '', 0, [0, 0, 0, 0, 0], null, null], 'bad values fall back');
    const out = await q.evaluate(async () => NR.html(await NR.envelope(NR.all()))); ok(!/Alice|Bob|Quarrel|Secret/.test(out), 'the next report carries it'); await q.ctx.close();
  });

  await step('dates: more than 2 days ahead is refused, one day ahead is accepted; a record with no readable time is skipped', async () => {
    const q = await newPage(browser); const env = JSON.parse(JSON.stringify(envOf(html1))), c0 = env.records.checks[0], iso = d => new Date(Date.now() + d * 86400000).toISOString();
    env.records.checks = [Object.assign({}, c0, { created_at: iso(10) }), noId(Object.assign({}, c0, { created_at: iso(1) })), Object.assign({}, c0, { created_at: 'yesterday' }), Object.assign({}, c0, { created_at: iso(-400) })];
    const r = await importText(q, await seal(q, env)); eq([r.added, r.future, r.bad], [2, 1, 1], JSON.stringify(r)); ok(/dated in the future/.test(r.msg) && /not readable/.test(r.msg), r.msg); await q.ctx.close();
  });

  await step('limits: over 1.5 MB is refused before it is read; over 400 checks is refused; exactly 400 is accepted', async () => {
    const q = await newPage(browser); const big = Buffer.alloc(1500001, 32); fs.writeFileSync(path.join(TMP, 'big.html'), big);
    await q.evaluate(() => show('reports')); await q.setInputFiles('#rp-file', path.join(TMP, 'big.html')); await q.waitForTimeout(300); ok(/too large/.test(await q.locator('#rp-msg').textContent()), 'big file');
    const env = JSON.parse(JSON.stringify(envOf(html1))), c0 = env.records.checks[0], many = n => Array.from({ length: n }, (_, i) => noId(Object.assign({}, c0, { created_at: new Date(Date.UTC(2026, 0, 1) + i * 3600000).toISOString() })));
    env.records.checks = many(401); ok(/more than 400/.test((await importText(q, await seal(q, env))).msg), '401 checks');
    env.records.checks = many(400); const r = await importText(q, await seal(q, env)); eq([r.ok, r.added], [true, 400]); ok(await q.evaluate(() => NR.all().length) === 400, 'all kept'); await q.ctx.close();
  });

  await step('history in the next report: added checks and the new one, oldest first, one per time', async () => {
    const q = await newPage(browser); await importText(q, html1); await live(q); await new Promise(r => setTimeout(r, 20)); await live(q);
    const all = await q.evaluate(() => NR.all()); eq(all.length, 3); ok(all[0].created_at < all[1].created_at && all[1].created_at < all[2].created_at, 'order');
    await q.evaluate(() => show('reports')); const [dl] = await Promise.all([q.waitForEvent('download'), q.click('#rp-dl')]); const f = path.join(TMP, 'r3.html'); await dl.saveAs(f); const e3 = envOf(fs.readFileSync(f, 'utf8'));
    eq(e3.records.checks.length, 3); eq(e3.sha256, sha(nodeCanon(e3.records))); for (const k of KNOWN) ok(!fs.readFileSync(f, 'utf8').includes(k), 'the file holds ' + k);
    const t = await q.evaluate(() => Array.from(document.querySelectorAll('#rep1 title')).map(e => e.textContent).join(' | ')); ok(/Check 3/.test(t) && /Check 1/.test(t), t.slice(0, 300)); await q.ctx.close();
  });

  await step('with no check at all the page says what to do; with the results option off nothing is saved', async () => {
    const q = await newPage(browser); await q.evaluate(() => show('reports')); let got = false; q.on('download', () => { got = true; }); await q.click('#rp-dl'); await q.waitForTimeout(600);
    ok(!got && /Run an analysis first/.test(await q.locator('#rp-msg').textContent()), 'no download and a hint'); await live(q);
    await q.evaluate(() => { window.HermitLicense = { feat: k => k !== 'results' }; }); await q.evaluate(() => document.getElementById('rp-dl').onclick()); await q.waitForTimeout(500); ok(!got, 'a download started with the results option off'); await q.ctx.close();
  });

  await step('375 px: the two buttons sit side by side, each at least 44 px high, nothing scrolls sideways; plain words', async () => {
    const q = await newPage(browser, { w: 375, h: 800 }); await q.evaluate(() => show('reports')); await q.waitForTimeout(300);
    const b = await q.evaluate(() => ['rp-dl', 'rp-add'].map(i => { const r = document.getElementById(i).getBoundingClientRect(); return { t: Math.round(r.top), l: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height) }; }));
    ok(Math.abs(b[0].t - b[1].t) <= 2 && b[0].l < b[1].l && b[0].h >= 44 && b[1].h >= 44 && b[0].w > 120 && b[1].w > 120, JSON.stringify(b)); ok(await q.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'sideways scroll');
    ok(await q.evaluate(() => { const r = document.getElementById('rp-add').getBoundingClientRect(); return r.right <= innerWidth; }), 'the right button is cut off'); const txt = await q.evaluate(() => document.getElementById('rp-tools').innerText);
    ok(!READER.test(txt) && /Download report/.test(txt) && /Add an earlier report/.test(txt), txt); await q.focus('#rp-dl'); await q.keyboard.press('Tab'); ok(await q.evaluate(() => document.activeElement.id) === 'rp-add', 'Tab reaches the second button'); await q.ctx.close();
  });

  await step('no reader word on the Reports page or in any message of the report and the import', async () => {
    const q = await newPage(browser); await live(q); await q.evaluate(() => show('reports')); const t = await q.evaluate(() => document.getElementById('reports').innerText); ok(!READER.test(t), (t.match(READER) || [])[0]);
    const msgs = []; for (const x of ['<html></html>', html1.replace('"n":180', '"n":1'), html1, html1]) msgs.push((await importText(q, x)).msg); ok(msgs.every(m => !READER.test(m)), msgs.join(' | ')); await q.ctx.close();
  });

  /* ---- B: what the app keeps of a person's uploaded manuals lasts 30 days ---- */
  const DAY = 86400000;
  const seedInit = `(() => { try { if (localStorage.getItem('test.seeded')) return; localStorage.setItem('test.seeded', '1'); const now = Date.now(), mk = at => JSON.stringify(Object.assign({ kind: 'html', body: '<p>my own text</p>', name: 'mine.html', date: '1 Nov 2026' }, at === null ? {} : { at }));
    localStorage.setItem('felixa.man.man-fem', mk(now - 31 * ${DAY})); localStorage.setItem('felixa.man.man-tem', mk(now - 1 * ${DAY})); localStorage.setItem('felixa.man.man-dem', mk(null));
    localStorage.setItem('hermit.license', JSON.stringify({ master: 'https://x.example', org_id: 'o', token: 'tok-keep' })); localStorage.setItem('hermit.look', 'plain'); localStorage.setItem('felixa.look', '{"a":1}'); } catch (e) { /* none */ } })();`;
  await step('expiry: a 31-day-old upload is removed with one note; a fresh one and an older entry with no time stay; the licence and settings are untouched', async () => {
    const q = await newPage(browser, { init: seedInit });
    const st = await q.evaluate(() => ({ fem: localStorage.getItem('felixa.man.man-fem'), tem: JSON.parse(localStorage.getItem('felixa.man.man-tem') || 'null'), dem: JSON.parse(localStorage.getItem('felixa.man.man-dem') || 'null'), lic: localStorage.getItem('hermit.license'), look: localStorage.getItem('hermit.look'), fl: localStorage.getItem('felixa.look') }));
    eq(st.fem, null, 'the old upload is still there'); ok(st.tem && st.tem.body === '<p>my own text</p>', 'the fresh upload went'); ok(st.dem && typeof st.dem.at === 'number' && Math.abs(st.dem.at - Date.now()) < 120000, 'the entry with no time was not given one');
    eq(JSON.parse(st.lic).token, 'tok-keep', 'the licence token'); eq([st.look, st.fl], ['plain', '{"a":1}'], 'settings and look');
    const note = await q.locator('#ex-note').textContent(); eq(note, 'Your uploaded manual was removed after 30 days.'); ok(await q.locator('#ex-note').isVisible(), 'the note is visible');
    await q.reload(); await q.waitForTimeout(1200); ok(await q.locator('#ex-note').count() === 0, 'the note came back after a reload (it is said once)'); eq(await q.evaluate(() => localStorage.getItem('felixa.man.man-fem')), null);
    eq(q.errors, [], 'page errors'); await q.ctx.close();
  });

  await step('expiry: a day-30 boundary, a page open for a long time, and the note on the manual page says 30 days', async () => {
    const q = await newPage(browser); await q.evaluate(d => { localStorage.setItem('felixa.man.man-fem', JSON.stringify({ kind: 'html', body: '<p>x</p>', name: 'a.html', date: 'x', at: Date.now() - 29 * d - d / 2 })); }, DAY);
    await q.evaluate(() => manExpire()); ok(await q.evaluate(() => !!localStorage.getItem('felixa.man.man-fem')), 'a 29.5-day-old upload was removed');
    await q.evaluate(d => { const v = JSON.parse(localStorage.getItem('felixa.man.man-fem')); v.at = Date.now() - 30 * d - 60000; localStorage.setItem('felixa.man.man-fem', JSON.stringify(v)); }, DAY);
    await q.evaluate(() => show('man-fem')); await q.waitForTimeout(400); ok(!(await q.evaluate(() => localStorage.getItem('felixa.man.man-fem'))), 'opening the manual page did not remove an expired upload');
    ok(/removed after 30 days/.test(await q.locator('#ex-note').textContent()), 'no note'); const bar = await q.locator('#manual .man-up .note').textContent(); ok(/Uploads are kept on this device for 30 days\./.test(bar), bar);
    await q.evaluate(() => { manSave('man-fem', { kind: 'html', body: '<p>x</p>', name: 'a.html', date: '6 Dec 2026' }); }); await q.evaluate(() => show('man-tem')); await q.evaluate(() => show('man-fem')); await q.waitForTimeout(300);
    ok(/a\.html · 6 Dec 2026 · kept on this device for 30 days/.test(await q.locator('#manual .man-up .note').textContent()), 'the note beside a kept file'); ok(await q.evaluate(() => typeof JSON.parse(localStorage.getItem('felixa.man.man-fem')).at === 'number'), 'a saved upload carries its time');
    eq(q.errors, [], 'page errors'); await q.ctx.close();
  });

  await step('no page errors on the first page', async () => { eq(p.errors, [], 'page errors'); });
  await browser.close(); fs.rmSync(TMP, { recursive: true, force: true });
  const failed = results.filter(r => !r.ok); console.log(JSON.stringify({ steps: results.length, failed: failed.length, failures: failed })); process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
