// The Claude and OpenAI switches (Settings > Claude and OpenAI), the same three as Felixa Phantom's Settings, and the layout fixes that came with them.
// Run: NODE_PATH=$(npm root -g) node hermit-app/checks/ai_switches_check.js     (one JSON summary; exit code 1 if a step failed)
const { chromium } = require('playwright'); const path = require('path');
const FILE = 'file://' + path.resolve(__dirname, '..', 'index.html');
const out = []; const ok = (n, c, x) => out.push({ name: n, ok: !!c, error: c ? undefined : String(x || '') });
(async () => {
  const b = await chromium.launch(); const errs = [];
  async function open(w, h, look, sw) {
    const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: w < 500 });
    await c.addInitScript(([look, sw]) => { try { sessionStorage.setItem('hermit-welcomed', '1'); localStorage.setItem('hermit.look', look === 'light' ? 'plain' : 'gold'); if (sw) localStorage.setItem('hermit.ai-switches', JSON.stringify(sw)); else localStorage.removeItem('hermit.ai-switches'); } catch (e) {} }, [look, sw]);
    const p = await c.newPage(); p.on('pageerror', e => errs.push(w + ' ' + e.message));
    await p.goto(FILE); await p.waitForTimeout(800); return p;
  }
  const engines = p => p.evaluate(() => { show('flow'); ANOPEN(2); return [...document.querySelectorAll('.an-eng .c-n b')].map(x => x.textContent); });
  const menuOpen = async (p, phone) => { if (phone) await p.click('#menubtn'); await p.click('#sbf-set'); await p.waitForTimeout(200); };

  // 1. the switches are in the Settings menu and default to on
  let p = await open(1280, 800, 'dark');
  await menuOpen(p, false);
  const items = await p.$$eval('.sbm .sbm-i span', s => s.map(x => x.textContent));
  ok('the Settings menu has "Claude and OpenAI"', items.includes('Claude and OpenAI'), items.join(', '));
  await p.getByRole('menuitem', { name: 'Claude and OpenAI' }).click();
  const st = await p.$$eval('#aisw-d input[data-k]', s => s.map(x => [x.dataset.k, x.checked, x.getAttribute('role')]));
  ok('the dialog has the three switches, Claude login, OpenAI login and OpenAI API key', JSON.stringify(st.map(x => x[0])) === '["claude","codex","openai"]', JSON.stringify(st));
  ok('all three are on by default, as in Phantom', st.every(x => x[1]), JSON.stringify(st));
  ok('each is a switch for screen readers', st.every(x => x[2] === 'switch'));
  ok('the dialog is open and visible', await p.evaluate(() => document.getElementById('aisw-d').open));
  let names = await engines(p);
  ok('engine step: "Your Claude login" and "Your OpenAI login" come first', names[0] === 'Your Claude login' && names[1] === 'Your OpenAI login', names.slice(0, 3).join(', '));
  ok('engine step: the GPT engines are listed', names.some(n => /^GPT/.test(n)));
  // 2. switching off removes them from every list, and is remembered
  await p.evaluate(() => { document.getElementById('aisw-d').close(); });
  await menuOpen(p, false); await p.getByRole('menuitem', { name: 'Claude and OpenAI' }).click();
  await p.click('#aisw-d input[data-k="codex"]'); await p.click('#aisw-d input[data-k="openai"]');
  ok('the status line says what is on and off', /OpenAI login off, OpenAI API key off/.test(await p.textContent('#aisw-m')));
  await p.click('#aisw-d .abt-x');
  names = await engines(p);
  ok('OpenAI login off: "Your OpenAI login" is gone from the engine step', !names.includes('Your OpenAI login'), names.join(', '));
  ok('OpenAI API key off: no GPT engine in the engine step', !names.some(n => /^GPT/.test(n)), names.join(', '));
  ok('Claude login still listed', names.includes('Your Claude login'));
  const picks = await p.evaluate(() => [ENGPICK.cheap, ENGPICK.bal, ENGPICK.best].map(i => ENG[i][4]));
  ok('the three picks never point at a switched-off engine', !picks.includes('OpenAI'), picks.join(', '));
  ok('Engines and prices lists no GPT engine', await p.evaluate(() => { usDraw(); return !/GPT-6/.test(document.getElementById('us-eng').textContent); }));
  const saved = await p.evaluate(() => localStorage.getItem('hermit.ai-switches'));
  ok('the choice is kept on this device', saved === '{"claude":true,"codex":false,"openai":false}', saved);
  // a picked engine whose switch goes off falls back to the balanced pick
  await p.evaluate(() => { HermitAI.set('claude', true); });
  await p.click('.an-eng >> text=Your Claude login');
  await p.evaluate(() => HermitAI.set('claude', false));
  names = await engines(p);
  ok('Claude login off while picked: the row goes and the balanced pick is chosen', !names.includes('Your Claude login') && await p.evaluate(() => document.querySelector('.an-eng[aria-checked="true"] b').textContent) === 'Claude Sonnet 5.5', names.join(', '));
  await p.context().close();

  // 3. layout: the Settings menu is fully visible above the footer, on a phone and a desktop, in both looks
  for (const [w, h] of [[390, 844], [1280, 800]]) for (const look of ['dark', 'light']) {
    p = await open(w, h, look);
    const y0 = await p.evaluate(() => scrollY);
    await menuOpen(p, w < 500);
    const r = await p.evaluate(() => { const m = document.querySelector('.sbm').getBoundingClientRect(), f = document.querySelector('.sb .sbf').getBoundingClientRect(); return { mb: m.bottom, ft: f.top, mt: m.top, y: scrollY }; });
    ok(`${w}px ${look}: the Settings menu sits above the footer, in sight`, r.mb <= r.ft + 1 && r.mt >= 0, JSON.stringify(r));
    ok(`${w}px ${look}: opening it does not scroll the page`, r.y === y0, r.y);
    await p.context().close();
  }
  // 4. light look: the open Analysis bar keeps white text on a dark fill
  p = await open(1280, 800, 'light');
  await p.evaluate(() => show('flow')); await p.waitForTimeout(400);
  const c = await p.evaluate(() => { const b = document.querySelector('.sb .nv.nvplus.on'), s = getComputedStyle(b); return [s.color, s.backgroundColor]; });
  ok('light look: the open Analysis bar is readable (white on dark)', c[0] === 'rgb(255, 255, 255)' && !/251, 241, 214/.test(c[1]), c.join(' on '));
  await p.context().close();

  ok('no page errors', !errs.length, errs.join(' | '));
  await b.close();
  const failed = out.filter(x => !x.ok);
  console.log(JSON.stringify({ steps: out.length, failed: failed.length, failures: failed }));
  process.exit(failed.length ? 1 : 0);
})();
