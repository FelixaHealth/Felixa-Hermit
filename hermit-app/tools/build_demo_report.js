// Builds the report that demo 1 carries inside the app, with the app's own report code, and writes it into hermit-app/index.html.
// Run after build_demo_snapshot.py or after a change to the report: node hermit-app/tools/build_demo_report.js
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const { chromium } = require('playwright');
const page_ = path.join(__dirname, '..', 'index.html');
const BLOCK = /(<script type="application\/octet-stream" id="demo-report">)([\s\S]*?)(<\/script>)/;

(async () => {
  const html = fs.readFileSync(page_, 'utf8'), old = JSON.parse(zlib.gunzipSync(Buffer.from(html.match(BLOCK)[2].trim(), 'base64')));
  // a copy of the app without the stored report, so the report is collected afresh
  const tmp = path.join(__dirname, '..', '.report-build.html');
  fs.writeFileSync(tmp, html.replace(BLOCK, '$1$3'));
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 800 } });
    await page.route('**/*', r => r.request().url().startsWith('file:') ? r.continue() : r.abort());
    await page.goto('file://' + tmp);
    await page.waitForTimeout(2500);
    await page.evaluate(() => window.HMREPORT.open());
    await page.waitForFunction(() => window.HMREPORT.list().length > 0, null, { timeout: 180000 });
    const got = await page.evaluate(() => window.HMREPORT.list()[0]);
    for (const k of ['id', 'space', 'project', 'made', 'title']) got[k] = old[k];
    const packed = zlib.gzipSync(Buffer.from(JSON.stringify(got)), { level: 9 }).toString('base64');
    fs.writeFileSync(page_, html.replace(BLOCK, (m, a, b, c) => a + packed + c));
    console.log('sections drawn from data');
    console.log('messages:', got.msgs.length, '| High Risk:', got.msgs.filter(m => m.hr).length, '| tones:', ((got.vibe || {}).tones || []).length, '| score:', (got.vibe || {}).score, '| forecast:', got.forecast.length, '| calm:', (got.calm || []).length);
  } finally { await browser.close(); fs.unlinkSync(tmp); }
})();
