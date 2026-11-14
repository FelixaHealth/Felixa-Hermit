// A tiny Chrome driver for the page tests (tests/review_ui.mjs). It talks to a headless Chrome over a pipe (the DevTools protocol), so it opens no network port and installs nothing.
// Chrome is found in PTB_CHROME, or in the usual places. A fresh profile folder is made for each start and removed when Chrome is closed.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync } from 'node:fs';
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

export async function launch(chrome = findChrome()) {
  if (!chrome) throw new Error('Chrome was not found');
  const profile = mkdtempSync(join(tmpdir(), 'ptb-ui-'));
  const proc = spawn(chrome, ['--headless=new', '--remote-debugging-pipe', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--force-color-profile=srgb', '--mute-audio',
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
    if (!folds) await s('Page.addScriptToEvaluateOnNewDocument', { source: 'globalThis.__PTB_NOFOLD = 1;' });          // the tests look at everything at once; fold_ui.mjs tests the folds
    await s('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: touch });
    if (touch) await s('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
    await s('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: dark ? 'dark' : 'light' }, { name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' }] });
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
      async resize(w, h) { await s('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: touch }); await sleep(250); },          // the window of the browser changes its size (the Empathy window floats from 1100 px and is a sheet below)
      async shot(path) { const r = await s('Page.captureScreenshot', { format: 'png' }); (await import('node:fs')).writeFileSync(path, Buffer.from(r.data, 'base64')); return path; },
      // more emulated media on top of the colour scheme and the motion of this page, for example [{ name: 'forced-colors', value: 'active' }]
      async media(extra = []) { await s('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: dark ? 'dark' : 'light' }, { name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' }, ...extra] }); },
      async cdp(method, params = {}) { return s(method, params); },          // a raw call to Chrome (the installability of the page, for one)
      sleep,
      async close() { await send('Target.closeTarget', { targetId }).catch(() => {}); },
    };
  }
  return {
    page,
    // Waits for Chrome to end (it is stopped after 2 seconds at most) and then removes the profile folder, so that no test run leaves 150 MB behind, also when the script ends right after this call.
    async close() {
      try { await send('Browser.close'); } catch { /* already gone */ }
      await new Promise((done) => { const t = setTimeout(() => { proc.kill(); done(); }, 2000); const end = () => { clearTimeout(t); done(); }; proc.once('exit', end); if (proc.exitCode !== null) end(); });
      try { rmSync(profile, { recursive: true, force: true }); } catch { /* the folder is removed by the system sooner or later */ }
    },
  };
}
