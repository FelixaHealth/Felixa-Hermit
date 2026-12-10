// Checks the Phantom page of hermit-app/index.html in Chromium: no Phantom item without result.phantom, the item and page with it, a plain message when Phantom failed,
// the Heated language card shows with the other measures (labelled as the community reading, apart from Hermit's FEM), and no script errors.
// Run: node hermit-app/checks/phantom_page_check.js   (needs Playwright; prints one JSON line and exits 1 on a failed check)
const { chromium } = require('playwright'); const path = require('path');
const FILE = 'file://' + path.join(__dirname, '..', 'index.html');
const PHANTOM = { status: 'complete', message: 'ok', read: 12, set_aside: 1, reader: 'ollama', vibe: { status: 'ok', score: 6.5 },
  measures: { health: { score: 58.3, status: 'Fair', tone: 'info' },
    cards: [{ key: 'escalation', name: 'Heated language', level: 'Too early', headline: 'x', trend: '' }, { key: 'conflict', name: 'Conflict', level: 'Some', tone: 'warn', headline: '1 of 12 showed conflict.', trend: '' },
      { key: 'empathy', name: 'Empathy', level: 'Often', tone: 'good', headline: '2 of 12 showed care.', trend: '' }, { key: 'passive', name: 'Passive-aggressive', level: 'Some', headline: '1 of 12.', trend: '' }],
    alerts: [{ level: 'medium', title: 'Some messages showed conflict', detail: 'A noticeable share.', try: 'Read the messages around them.' }],
    badges: [{ key: 'a', name: 'Courteous', earned: true, evidence: 'Polite messages.' }, { key: 'b', name: 'Calm waters', earned: false, needs: 'Needs 30 messages.' }],
    caveats: { measures: 'These describe wording, not people.', badges: 'Badges describe wording only.' } },
  metrics: [{ attribute: 'Polite', family: 'Positive', fas: 40 }, { attribute: 'Rude', family: 'Toxic', fas: 12 }] };
(async () => {
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 1500, height: 1000 } }), errs = [], bad = [];
  pg.on('pageerror', e => errs.push(e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 120)); });
  const ok = (c, what) => { if (!c) bad.push(what); };
  await pg.goto(FILE); await pg.waitForTimeout(1200); await pg.evaluate(() => { const w = document.getElementById('welcome'); if (w) w.remove(); });
  ok(await pg.locator('.nv[data-s="phantom"]').count() === 0 && await pg.locator('#phantom').count() === 0, 'nothing of Phantom before a Phantom result');
  await pg.evaluate(() => { window.__d = JSON.parse(document.getElementById('demo-result').textContent); window.setPatternResult(window.__d, { source: 'test' }, []); });
  ok(await pg.locator('.nv[data-s="phantom"]').count() === 0, 'no item for a result without Phantom');
  await pg.evaluate(p => window.setPatternResult({ ...window.__d, phantom: p }, { source: 'test' }, []), PHANTOM);
  ok(await pg.locator('.nv[data-s="phantom"]').isVisible(), 'the sidebar item appears with Phantom data');
  await pg.locator('.nv[data-s="phantom"]').click(); await pg.waitForTimeout(300);
  ok(await pg.locator('#phantom').isVisible() && await pg.locator('main > section:not(.hide)').count() === 1, 'the page opens alone');
  ok((await pg.locator('#phantom .ph-big').first().textContent()) === '58', 'the health score shows');
  const text = await pg.locator('#phantom').textContent();
  ok(/Heated language/.test(text) && /escalation stages of single conversations \(FEM\)/.test(text), 'the Heated language card shows, labelled apart from FEM'); ok(/Conflict/.test(text) && /Courteous/.test(text) && /Some messages showed conflict/.test(text) && /Rude/.test(text), 'cards, alerts, badges and signals show');
  await pg.evaluate(() => window.setPatternResult({ ...window.__d, phantom: { status: 'failed', message: 'Phantom stopped.' } }, { source: 'test' }, []));
  ok((await pg.locator('#ph-body').textContent()).includes('Phantom stopped.'), 'a failed Phantom run says why');
  await pg.evaluate(() => window.setPatternResult(window.__d, { source: 'test' }, []));
  ok(await pg.locator('.nv[data-s="phantom"]').isHidden() && await pg.locator('#phantom').isHidden(), 'the item and page go when the result has no Phantom data');
  ok(errs.length === 0, 'no script errors: ' + errs.join(' | '));
  console.log(JSON.stringify({ ok: bad.length === 0, failed: bad })); await b.close(); process.exit(bad.length ? 1 : 0);
})();
