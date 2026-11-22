// A small Chrome driver for the print and size checks (print_check.mjs, touch_check.mjs).
// It is the launch code of browser.mjs (a headless Chrome over a pipe: no network port, nothing installed) plus what those checks need and browser.mjs does not give:
// printToPDF (what "Save as PDF" makes), the print media type, a phone with touch, a taller screenshot of the whole page, and the raw protocol call.
// browser.mjs itself is not changed. Chrome is found like there: PTB_CHROME, or the usual places. A fresh profile folder is made for each start and removed at the end.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function findChrome() {
  const fixed = [process.env.PTB_CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium'].filter(Boolean);
  for (const f of fixed) if (existsSync(f)) return f;
  for (const name of ['google-chrome', 'chromium', 'chromium-browser']) {
    const r = spawnSync('which', [name], { encoding: 'utf8' });
    if (r.status === 0 && r.stdout.trim()) return r.stdout.trim();
  }
  return null;
}

// Paper sizes in inches, as printToPDF wants them.
export const PAPER = { a4: { paperWidth: 8.27, paperHeight: 11.69 }, letter: { paperWidth: 8.5, paperHeight: 11 } };

export async function launch(chrome = findChrome()) {
  if (!chrome) throw new Error('Chrome was not found');
  const profile = mkdtempSync(join(tmpdir(), 'ptb-ui-'));
  const proc = spawn(chrome, ['--headless=new', '--remote-debugging-pipe', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--force-color-profile=srgb', '--mute-audio',
    '--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows',      // several pages can be open at once and none of them is slowed down
    `--user-data-dir=${profile}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const to = proc.stdio[3], from = proc.stdio[4];
  let buf = Buffer.alloc(0), id = 0;
  const pending = new Map(), listeners = new Set();
  from.on('data', (d) => {
    buf = Buffer.concat([buf, d]);
    let i;
    while ((i = buf.indexOf(0)) >= 0) {
      const msg = JSON.parse(buf.subarray(0, i).toString('utf8'));
      buf = buf.subarray(i + 1);
      if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); } else for (const l of listeners) l(msg);
    }
  });
  const send = (method, params = {}, sessionId) => new Promise((res, rej) => {
    const n = ++id;
    pending.set(n, (m) => (m.error ? rej(new Error(`${method}: ${m.error.message}`)) : res(m.result)));
    to.write(`${JSON.stringify({ id: n, method, params, ...(sessionId ? { sessionId } : {}) })}\0`);
  });
  const on = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };

  // width and height in CSS pixels; dark and reduced switch the two media settings; touch gives a phone (no hover, touch points)
  async function page({ width = 1280, height = 900, dark = false, reduced = false, touch = false, folds = false } = {}) {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const s = (m, p) => send(m, p, sessionId);
    await s('Page.enable'); await s('Runtime.enable'); await s('Log.enable');
    const logs = [];
    on((m) => {
      if (m.sessionId !== sessionId) return;
      if (m.method === 'Runtime.exceptionThrown') logs.push(`exception: ${m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text}`);
      if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') logs.push(`console: ${m.params.args.map((a) => a.value ?? a.description ?? '').join(' ')}`);
    });
    if (!folds) await s('Page.addScriptToEvaluateOnNewDocument', { source: 'globalThis.__PTB_NOFOLD = 1;' });          // the page tests look at everything at once; fold_ui.mjs tests the folds
    await s('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: touch });
    if (touch) await s('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
    const features = () => [{ name: 'prefers-color-scheme', value: dark ? 'dark' : 'light' }, { name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' }];
    await s('Emulation.setEmulatedMedia', { features: features() });
    const KEYS = { Enter: 13, Escape: 27, ArrowRight: 39, ArrowLeft: 37, Tab: 9, ' ': 32, ArrowDown: 40, ArrowUp: 38, End: 35, Home: 36 };
    return {
      logs,
      async goto(url) {
        let done; const loaded = new Promise((r) => { done = r; });
        const off = on((m) => { if (m.sessionId === sessionId && m.method === 'Page.loadEventFired') done(); });
        await s('Page.navigate', { url }); await Promise.race([loaded, sleep(8000)]); off();
        await sleep(300);
      },
      // runs a function body in the page and returns its value (it may be async)
      async eval(body) {
        const r = await s('Runtime.evaluate', { expression: `(async () => { ${body} })()`, awaitPromise: true, returnByValue: true, userGesture: true });
        if (r.exceptionDetails) throw new Error(`page error: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
        return r.result.value;
      },
      // a real key press, so key handlers and focus behave as for a person
      async key(key) {
        const k = { key, code: key.length === 1 ? `Key${key.toUpperCase()}` : key, windowsVirtualKeyCode: key.length === 1 ? key.toUpperCase().charCodeAt(0) : KEYS[key] || 0 };
        await s('Input.dispatchKeyEvent', { type: 'keyDown', ...k, text: key.length === 1 ? key : key === 'Enter' ? '\r' : undefined });
        await s('Input.dispatchKeyEvent', { type: 'keyUp', ...k });
        await sleep(120);
      },
      async tap(x, y) { await s('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }); await s('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await sleep(150); },
      async shot(path) { const r = await s('Page.captureScreenshot', { format: 'png' }); writeFileSync(path, Buffer.from(r.data, 'base64')); return path; },
      // the whole page in one picture (the height is capped)
      async shotFull(path, maxH = 12000) {
        const lm = await s('Page.getLayoutMetrics'); const w = Math.ceil(lm.cssContentSize.width), h = Math.min(Math.ceil(lm.cssContentSize.height), maxH);
        const r = await s('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: w, height: h, scale: 1 } });
        writeFileSync(path, Buffer.from(r.data, 'base64')); return { path, w, h };
      },
      // what "Save as PDF" makes: returns the bytes (and writes them when a path is given)
      async pdf(path, paper = PAPER.a4, extra = {}) {
        const r = await s('Page.printToPDF', { printBackground: true, preferCSSPageSize: false, ...paper, ...extra });
        const bytes = Buffer.from(r.data, 'base64');
        if (path) writeFileSync(path, bytes);
        return bytes;
      },
      // 'print' or 'screen' (the colour scheme and the motion setting stay as they were)
      async media(type) { await s('Emulation.setEmulatedMedia', { media: type, features: features() }); },
      cdp: (m, p) => s(m, p),
      sleep,
      async close() { await send('Target.closeTarget', { targetId }).catch(() => {}); },
    };
  }
  return {
    page,
    // Waits for Chrome to end (it is stopped after 2 seconds at most) and then removes the profile folder, so that no test run leaves 150 MB behind.
    async close() {
      try { await send('Browser.close'); } catch { /* already gone */ }
      await new Promise((done) => { const t = setTimeout(() => { proc.kill(); done(); }, 2000); const end = () => { clearTimeout(t); done(); }; proc.once('exit', end); if (proc.exitCode !== null) end(); });
      try { rmSync(profile, { recursive: true, force: true }); } catch { /* the folder is removed by the system sooner or later */ }
    },
  };
}
