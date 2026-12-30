// How often the live Radar's alarm is right. It plays marked conversations through the real app (its own alarm steps and the engine's word rules) and counts.
//   node accuracy/live_alarms.js [file] [--sens careful|balanced|sensitive|very]      PY=python with the engine's requirements (default python3)
// The file: one line per turn, "Name: words" (the recording's "Download text" works as it is), a blank line between conversations.
// A person puts "!" in front of the line where it first turned tense; a conversation with no "!" stayed calm.
// Words only: no voice (loudness, speed) and no AI reading. Only a person's marks count; made-up chats show that it runs, not how accurate it is.
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const root = path.resolve(__dirname, '..'), app = path.join(root, 'hermit-app'), server = path.join(root, 'engine/server'), own = path.join(server, 'ptb_app');
const args = process.argv.slice(2), at = args.indexOf('--sens');
const SENS = ['careful', 'balanced', 'sensitive', 'very'], sens = at < 0 ? 1 : SENS.indexOf(args.splice(at, 2)[1]);
if (sens < 0) { console.error('--sens is one of: ' + SENS.join(', ')); process.exit(2); }
const file = args[0] || path.join(__dirname, 'live_alarms_example.txt');

function conversations(text) {
  return text.split(/\n\s*\n/).map((block) => block.split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#')).map((l) => {
    const marked = l.startsWith('!'), m = /^!?\s*(?:\[[\d:]+\]\s*)?([^:]{1,40}):\s*(.+)$/.exec(l);
    return m ? { who: m[1].trim(), text: m[2], marked } : null;
  }).filter(Boolean)).filter((c) => c.length);
}

// stands in for the on-device listener: the same word lists and early-sign words, given the typed line instead of a heard one
const EARLY = fs.readFileSync(path.join(own, 'voice_alert.js'), 'utf8').match(/^const EARLY = (\/.+\/i);$/m)[1];
const listener = (lines) => `import { step } from './report.js';
const EARLY = ${EARLY}, LINES = ${JSON.stringify(lines)}; let i = 0, tension = 0; const who = [];
postMessage({ ready: true });
const go = () => { if (i >= LINES.length) return; const l = LINES[i++]; if (who.indexOf(l.who) < 0) who.push(l.who);
  const next = step(tension, l.text, false); tension = next.tension;
  postMessage({ who: who.indexOf(l.who), line: l.text, kinds: next.hits.map((h) => h[0]), calm: next.calm.length > 0, early: EARLY.test(l.text), voice: { pitch: 1, level: 1, bright: 1 } });
  setTimeout(go, 1500); };
setTimeout(go, 1500); self.onmessage = () => {};`;

let lines = [];
const web = http.createServer((q, r) => {
  const u = q.url.split('?')[0];
  if (u.startsWith('/api/')) { const up = http.request({ host: '127.0.0.1', port: 8798, path: q.url, method: q.method, headers: { 'content-type': 'application/json' } }, (x) => { r.writeHead(x.statusCode, x.headers); x.pipe(r); }); up.on('error', () => { r.writeHead(502); r.end(); }); q.pipe(up); return; }
  const js = (body) => { r.writeHead(200, { 'content-type': 'text/javascript' }); r.end(body); };
  if (u.endsWith('/whisper/alert.js')) return js(listener(lines));
  if (u.endsWith('/whisper/report.js')) return js(fs.readFileSync(path.join(own, 'voice_report.js')));
  const f = u.startsWith('/voice/static/whisper/') ? path.join(root, 'engine/phantom/static/whisper', path.basename(u)) : path.join(app, u === '/' ? 'index.html' : u);
  if (!f.startsWith(root) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' }[path.extname(f)] || 'application/octet-stream' });
  r.end(q.method === 'HEAD' ? '' : fs.readFileSync(f));
});

const engine = spawn(process.env.PY || 'python3', ['-c', "import os,tempfile,uvicorn\nos.environ['PTB_DATA_DIR']=tempfile.mkdtemp();os.environ['HERMIT_PHANTOM']='1'\nfrom ptb_app.main import create_app\nuvicorn.run(create_app(),host='127.0.0.1',port=8798,log_level='error')"], { cwd: server, env: { ...process.env, PYTHONPATH: '.' }, stdio: ['ignore', 'ignore', 'inherit'] });
const up = () => new Promise((res) => { const t = setInterval(() => http.get('http://127.0.0.1:8798/', (x) => { x.resume(); clearInterval(t); res(); }).on('error', () => {}), 500); });

(async () => {
  const all = conversations(fs.readFileSync(file, 'utf8'));
  await up(); await new Promise((res) => web.listen(0, res));
  const browser = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
  let tense = 0, caught = 0, calm = 0, falseCalm = 0, early = 0; const late = [];
  for (let c = 0; c < all.length; c++) {
    lines = all[c];
    const context = await browser.newContext({ viewport: { width: 390, height: 800 }, permissions: ['microphone'], serviceWorkers: 'block' }), page = await context.newPage();
    await page.addInitScript((s) => localStorage.setItem('rec.sens', String(s)), sens);
    await page.goto('http://127.0.0.1:' + web.address().port + '/?go=1');
    await page.waitForFunction(() => window.HermitRec && window.LiveRadar);
    await page.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); window.HermitRec.open(''); });
    await page.waitForFunction(() => window.LiveRadar.count() > 0, null, { timeout: 30000 });
    let first = 0;      // the line at which the alarm first showed
    for (let n = 1; n <= lines.length; n++) {
      await page.waitForFunction((k) => window.LiveRadar.count() >= k, n, { timeout: 30000 });
      await page.waitForTimeout(1200);      // the server's reading of the line
      const word = await page.evaluate(() => { const s = document.querySelector('#hm-con .hc-verdict strong'); return s ? s.textContent : ''; });
      if (!first && (word === 'SLOW DOWN' || word === 'STOP')) first = n;
    }
    await context.close();
    const turn = lines.findIndex((l) => l.marked) + 1;
    let said;
    if (!turn) { calm++; if (first) falseCalm++; said = first ? 'FALSE ALARM at line ' + first : 'calm, no alarm'; }
    else { tense++; if (!first) said = 'MISSED (turned tense at line ' + turn + ')';
      else if (first < turn) { early++; said = 'EARLY: alarm at line ' + first + ', marked at ' + turn; }
      else { caught++; late.push(first - turn); said = 'caught, ' + (first - turn) + ' line(s) after'; } }
    console.log((c + 1) + '. ' + said);
  }
  late.sort((a, b) => a - b);
  console.log('\nSensitivity: ' + SENS[sens] + '. Conversations: ' + all.length + (all.length < 30 ? ' (under 30: too few to trust)' : ''));
  console.log('Tense: ' + caught + ' of ' + tense + ' caught, ' + (tense - caught - early) + ' missed, ' + early + ' alarmed early' + (late.length ? ', typical delay ' + late[late.length >> 1] + ' line(s)' : ''));
  console.log('Calm: ' + falseCalm + ' false alarm(s) in ' + calm);
  await browser.close(); web.close(); engine.kill();
})().catch((e) => { console.error(e.message); engine.kill(); process.exit(1); });
