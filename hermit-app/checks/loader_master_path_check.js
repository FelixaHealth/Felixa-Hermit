// Checks that the installed-app loader keeps the PATH of the master address: with "https://www.example.com/master" it calls /master/api/license/... (the website passes /master on to Felixa Master),
// not /api/license/... on the website's root (which answers 404 and made "Use a code", sign in and Forgot password fail).
// Run: node hermit-app/checks/loader_master_path_check.js   (needs Playwright and bash; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const { spawn, execFileSync } = require('child_process'); const path = require('path'), os = require('os'), fs = require('fs');
const ROOT = path.join(__dirname, '..'), PORT = 19700 + Math.floor(Math.random() * 200), SITE = fs.mkdtempSync(path.join(os.tmpdir(), 'hermit-loader-path-'));
(async () => {
  execFileSync('bash', [path.join(ROOT, 'make_site.sh'), '--strict', SITE], { env: Object.assign({}, process.env, { HERMIT_MASTER_URL: `http://127.0.0.1:${PORT}/master` }), stdio: 'pipe' });
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: SITE, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 900));
  const b = await chromium.launch(), cx = await b.newContext(), pg = await cx.newPage(), seen = [], bad = []; const ok = (c, w) => { if (!c) bad.push(w); };
  pg.on('request', r => { const u = new URL(r.url()); if (u.pathname.includes('/api/license/')) seen.push(u.pathname); });
  await pg.route('**/api/license/**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '{"enabled":true,"self_signup":true,"trial_days":14}' }));
  await pg.goto(`http://127.0.0.1:${PORT}/`); await pg.waitForTimeout(1500); const start = pg.locator('button:has-text("Start")'); if (await start.count()) await start.first().click(); await pg.waitForTimeout(2500);
  ok(seen.length > 0, 'the loader asked the master something'); ok(seen.every(p => p.startsWith('/master/api/license/')), 'every call keeps the /master path: ' + seen.join(','));
  ok(!seen.some(p => p.startsWith('/api/license/')), 'nothing goes to /api/license on the website root');
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); srv.kill(); fs.rmSync(SITE, { recursive: true, force: true }); process.exit(bad.length ? 1 : 0);
})();
