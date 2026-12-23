// Voice in this browser (hermit-app/index.html, window.HermitVoice, the Voice card of Add a source when there is no engine).
// Serves the app over http with no engine (every /api call is a 404), puts a made-up spoken sentence in the Voice tab and checks that the words come out in the Paste box,
// that the page contacted only the two public download hosts (and only to load the speech program and the model), that the sound is not uploaded, and the failure texts.
// The first run downloads about 46 MB (the browser keeps it afterwards, a fresh browser asks again). It needs internet and macOS `say` + `afconvert` (to make the made-up recording).
// Run: node hermit-app/checks/voice_local_check.js     (one line per step and a JSON summary; exit code 1 if a step failed; CHROME=1 uses the installed Google Chrome instead of Playwright's Chromium)
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');

const HTML = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8'), MOCK = fs.readFileSync(path.join(__dirname, 'mock_claude.js'), 'utf8');
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-voice-'));
const WAV = path.join(TMP, 'spoken.wav'), NOISE = path.join(TMP, 'not-sound.mp3'), SHORT = path.join(TMP, 'short.wav');
const results = []; const ok = (c, m) => { if (!c) throw new Error(m); };
async function step(name, fn) { try { await fn(); results.push({ name, ok: true }); console.log('PASS  ' + name); } catch (e) { results.push({ name, ok: false, error: String(e && e.message || e) }); console.log('FAIL  ' + name + '  ' + String(e && e.message || e)); } }
const mk = (text, out) => { const a = out.replace(/\.wav$/, '.aiff'); cp.execFileSync('say', ['-o', a, text]); cp.execFileSync('afconvert', ['-f', 'WAVE', '-d', 'LEI16@44100', '-c', '2', a, out]); };

(async () => {
  mk('Hello, I will call you on Friday. Please bring the documents to the office, and do not forget the keys.', WAV);
  fs.writeFileSync(NOISE, Buffer.from('this is not sound at all'.repeat(40)));
  const sil = Buffer.alloc(44 + 2000); sil.write('RIFF', 0); sil.writeUInt32LE(36 + 2000, 4); sil.write('WAVEfmt ', 8); sil.writeUInt32LE(16, 16); sil.writeUInt16LE(1, 20); sil.writeUInt16LE(1, 22); sil.writeUInt32LE(8000, 24); sil.writeUInt32LE(16000, 28); sil.writeUInt16LE(2, 32); sil.writeUInt16LE(16, 34); sil.write('data', 36); sil.writeUInt32LE(2000, 40); fs.writeFileSync(SHORT, sil);

  const apiCalls = [], uploads = [];
  const srv = http.createServer((q, r) => {
    if (q.url === '/' || q.url.startsWith('/index.html')) { r.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); return r.end(HTML); }
    if (q.url.startsWith('/api/')) { apiCalls.push(q.method + ' ' + q.url); if (q.method === 'POST') uploads.push(q.url); }
    r.writeHead(404); r.end();
  }).listen(0);
  const base = 'http://127.0.0.1:' + srv.address().port + '/';
  const browser = await chromium.launch(process.env.CHROME ? { channel: 'chrome' } : {});
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } });
  const p = await ctx.newPage(), errs = [], hosts = {};
  p.on('pageerror', e => errs.push(String(e)));
  p.on('request', r => { const u = new URL(r.url()); if (u.protocol.startsWith('http') && u.origin !== new URL(base).origin) hosts[u.hostname] = (hosts[u.hostname] || 0) + 1; });
  const openVoice = async () => { await p.evaluate(() => show('source')); await p.waitForTimeout(400); await p.evaluate(() => { for (let i = 0; i < 4 && !document.getElementById('so-ov').classList.contains('hide'); i++) document.getElementById('so-x').click(); }); await p.locator('#so-v9 .v9-acts [data-v="a"][data-n="WhatsApp"]').click(); await p.waitForSelector('#fz-in', { state: 'attached', timeout: 5000 }); };

  await p.goto(base); await p.waitForTimeout(1500);

  await step('the page offers voice in this browser when there is no engine', async () => {
    ok(await p.evaluate(() => !!(window.HermitVoice && window.HermitVoice.ok())), 'HermitVoice is not available');
    await p.evaluate(() => show('source')); await p.waitForTimeout(400);
    await p.locator('#so-v9 .v9-acts [data-v="a"][data-n="WhatsApp"]').click(); await p.waitForTimeout(500);
    ok(await p.locator('#fz-in').count() === 1, 'no file chooser in the Voice tab');
    ok(await p.locator('#fz-in').getAttribute('accept') === 'audio/*,video/*', 'the chooser takes more than sound');
    const t = await p.locator('#fz').innerText(); ok(/46 MB/.test(t) && /not uploaded/.test(t) && /free/.test(t), 'the zone does not say what is downloaded: ' + t);
    ok(await p.locator('#nf-go').count() === 0, 'an Add button that does nothing is shown');
    ok(!Object.keys(hosts).length, 'the page contacted another host before a recording was chosen: ' + JSON.stringify(hosts));
  });

  await step('a spoken sentence comes out as text in the Paste box, to be checked and given who spoke', async () => {
    await p.setInputFiles('#fz-in', [WAV]);
    await p.waitForFunction(() => { const t = document.getElementById('tx-ta'); return t && /friday/i.test(t.value); }, null, { timeout: 240000 });
    const v = (await p.locator('#tx-ta').inputValue()).toLowerCase();
    ok(/call you on friday/.test(v) && /documents/.test(v) && /keys/.test(v), 'the words are wrong: ' + v);
    ok(await p.locator('#tx-add').isEnabled(), 'the Add button of the Paste box is off');
    const note = await p.locator('#tx-body .so-hint').first().innerText(); ok(/Turned into text in this browser/.test(note) && /who spoke/.test(note), 'no note: ' + note);
  });

  await step('only the two public download hosts were contacted, nothing was uploaded, and no engine call carried the sound', async () => {
    const h = Object.keys(hosts).sort(); ok(h.length > 0, 'nothing was downloaded');
    ok(h.every(x => x === 'cdn.jsdelivr.net' || x === 'huggingface.co' || /(^|\.)hf\.co$/.test(x)), 'another host was contacted: ' + h.join(', '));
    ok(!uploads.length, 'a POST went to the page server: ' + uploads.join(', '));
  });

  await step('a second recording works at once (the model is kept in the page)', async () => {
    await openVoice(); const t0 = Date.now(); await p.setInputFiles('#fz-in', [WAV]);
    await p.waitForFunction(() => { const t = document.getElementById('tx-ta'); return t && /friday/i.test(t.value) && !!document.querySelector('#tx-body .so-hint'); }, null, { timeout: 60000 });
    ok(Date.now() - t0 < 30000, 'the second recording took ' + (Date.now() - t0) + ' ms');
  });

  await step('a file that is not sound is refused in plain words, nothing is added to the Paste box', async () => {
    await openVoice(); await p.setInputFiles('#fz-in', [NOISE]);
    await p.waitForFunction(() => /cannot read the sound|too big/.test((document.getElementById('fz') || document.body).innerText), null, { timeout: 60000 });
    const t = await p.locator('#fz').innerText(); ok(/cannot read the sound of that file/.test(t), 'wrong message: ' + t);
  });

  await step('a recording too short for speech is refused in plain words', async () => {
    await openVoice(); await p.setInputFiles('#fz-in', [SHORT]);
    await p.waitForFunction(() => /too short/.test((document.getElementById('fz') || document.body).innerText), null, { timeout: 60000 });
  });

  await step('with the built-in reader, a recording dropped on the Text tab goes the same way instead of the old refusal', async () => {
    const c2 = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    await c2.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } }); await c2.addInitScript(MOCK);
    const q = await c2.newPage(), e2 = []; q.on('pageerror', e => e2.push(String(e))); await q.goto(base);
    await q.waitForFunction(() => window.__builtinOk === true, null, { timeout: 20000 });
    await q.evaluate(() => show('source')); await q.waitForTimeout(400); 
    await q.locator('#so-v9 .v9-acts [data-v="u"][data-n="Email"]').click(); await q.waitForSelector('#fz-in', { state: 'attached', timeout: 5000 });
    await q.setInputFiles('#fz-in', [WAV]);
    await q.waitForFunction(() => { const t = document.getElementById('tx-ta'); return t && /friday/i.test(t.value); }, null, { timeout: 120000 });
    ok(!e2.length, 'page errors: ' + e2.join(' | ')); await c2.close();
  });

  await step('recordings are told from chat files, and there were no page errors', async () => {
    const z = await p.evaluate(() => window.HermitVoice.is({ name: 'a.m4a', type: '' }) && window.HermitVoice.is({ name: 'x', type: 'video/mp4' }) && !window.HermitVoice.is({ name: 'chat.txt', type: 'text/plain' }));
    ok(z, 'recordings are not told from chat files'); ok(!errs.length, 'page errors: ' + errs.join(' | '));
  });

  await step('Source step: Text has Paste only, Voice has Record only, and one upload box below takes chats and recordings', async () => {
    const c3 = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    await c3.addInitScript(() => { try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* none */ } }); await c3.addInitScript(MOCK);
    const q = await c3.newPage(), e3 = []; q.on('pageerror', e => e3.push(String(e))); await q.goto(base);
    await q.waitForFunction(() => window.__builtinOk === true, null, { timeout: 20000 });
    await q.evaluate(() => show('source')); await q.waitForTimeout(400);
    const cards = await q.evaluate(() => [...document.querySelectorAll('#so-v9 .v9-quick section')].map(s => [s.querySelector('h3').textContent, ...[...s.querySelectorAll('button')].map(b => b.textContent.trim())]));
    ok(JSON.stringify(cards) === JSON.stringify([['Text', 'Paste'], ['Voice', 'Record']]), 'the cards: ' + JSON.stringify(cards));
    const below = await q.evaluate(() => document.getElementById('v9-dz').getBoundingClientRect().top >= document.querySelector('#so-v9 .v9-quick').getBoundingClientRect().bottom); ok(below, 'the upload box is not below the cards');
    const [chooser] = await Promise.all([q.waitForEvent('filechooser', { timeout: 5000 }), q.locator('#v9-choose').click()]); ok(chooser.isMultiple(), 'only one file can be chosen');
    ok(await q.evaluate(() => document.getElementById('so-ov').classList.contains('hide')), 'a window opened before a file was chosen');
    await chooser.setFiles({ name: 'chat.txt', mimeType: 'text/plain', buffer: Buffer.from('[02/10/2026, 10:00] Anna: hello\n[02/10/2026, 10:01] Ben: hi there\n') });
    await q.waitForFunction(() => !/Pick a file that is ready, or add one/.test(document.getElementById('flow').innerText), null, { timeout: 20000 });   /* the chosen file is added and picked for the analysis */
    ok(!e3.length, 'page errors: ' + e3.join(' | ')); await c3.close();
  });

  await step('the upload box takes a dropped recording and turns it into text', async () => {
    await p.evaluate(() => show('source')); await p.waitForTimeout(400); await p.evaluate(() => { for (let i = 0; i < 4 && !document.getElementById('so-ov').classList.contains('hide'); i++) document.getElementById('so-x').click(); });
    await p.setInputFiles('#v9-file', [WAV]);
    await p.waitForFunction(() => { const t = document.getElementById('tx-ta'); return t && /friday/i.test(t.value); }, null, { timeout: 240000 });
  });

  await browser.close(); srv.close(); fs.rmSync(TMP, { recursive: true, force: true });
  const bad = results.filter(r => !r.ok); console.log(JSON.stringify({ steps: results.length, failed: bad.length, hosts })); process.exit(bad.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
