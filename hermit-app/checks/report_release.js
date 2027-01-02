// The release check: the stored sample report passes, a report with a wrong number, count or graph is held,
// and an AI sentence with an invented quote or message number is left out of the page.
// Run: node hermit-app/checks/report_release.js
const path = require('path');
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  let failed = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 800 } });
    await page.route('**/*', r => r.request().url().startsWith('file:') ? r.continue() : r.abort());
    await page.goto('file://' + path.join(__dirname, '..', 'index.html'));
    await page.waitForFunction(() => window.HMREPORT && window.HMREPORT.list().length > 0, null, { timeout: 60000 });
    const got = await page.evaluate(() => {
      const good = window.HMREPORT.list()[0], copy = () => JSON.parse(JSON.stringify(good)), run = f => { const r = copy(); f(r); return window.HMREPORT.check(r); };
      return {
        sample: window.HMREPORT.check(good),
        number: run(r => { r.flags[0].ns = [9999]; }),
        count: run(r => { r.count += 1; }),
        graph: run(r => { r.graphs = r.graphs.filter(g => g.title !== 'How replies moved the tension'); }),
        dropped: (() => { const r = copy(); r.guide.working[0].body += ' Somebody wrote "you are all completely wonderful friends". Message #9999 shows it.';
          const page = window.HMREPORT.page(r), first = good.guide.working[0].body.split('. ')[0];
          return [/completely wonderful friends|#9999/.test(page) && 'an invented sentence stayed', !page.includes(first.slice(0, 30)) && 'a sound sentence was lost', ...window.HMREPORT.check(r)].filter(Boolean); })(),
      };
    });
    for (const [name, problems] of Object.entries(got)) {
      const ok = name === 'sample' || name === 'dropped' ? problems.length === 0 : problems.length > 0;
      if (!ok) failed++;
      console.log(ok ? 'ok  ' : 'FAIL', name, JSON.stringify(problems));
    }
  } finally { await browser.close(); }
  process.exit(failed ? 1 : 0);
})();
