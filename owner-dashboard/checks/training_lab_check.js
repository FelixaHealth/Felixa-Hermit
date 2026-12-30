// Browser check of the Training Lab (owner-dashboard/web/teach*.js): one navigation, Home by role, the Play flow, no sideways scroll at 390 and 320 px,
// the theme switch, the Results tabs, the old hash routes, keyboard use and reduced motion. Made-up data only.
// Start the dashboard for a test first (private test machine only), with the made-up demo chats:
//   cd owner-dashboard && D=<empty folder>
//   HERMIT_DATA=$D HERMIT_NO_2FA=1 HERMIT_MIN_PASSWORD=1 python3 -c "import auth,store,teach_store as T; store.put_owner('owner@example.com', auth.hash_password('pw-test-1'), auth.new_totp_secret(), is_owner=True); store.put_owner('rater@example.com', auth.hash_password('pw-test-1'), auth.new_totp_secret(), is_owner=False); T.add_teacher('rater@example.com','owner@example.com',['sample'])"
//   HERMIT_DATA=$D HERMIT_NO_2FA=1 HERMIT_MIN_PASSWORD=1 HERMIT_DEMO=1 HERMIT_CONTRIBUTE=1 HERMIT_CONTRIB_WORKER=pull HERMIT_PORT=18940 HERMIT_HOST=127.0.0.1 python3 server.py
// Run: TL_BASE=http://127.0.0.1:18940 node owner-dashboard/checks/training_lab_check.js   (the check answers a few demo chats, so use a throw-away data folder)
const { chromium } = require('playwright');
const B = process.env.TL_BASE || 'http://127.0.0.1:18940';
const res = []; let failed = 0;
const ok = (c, m) => { if (!c) failed++; res.push((c ? 'PASS ' : 'FAIL ') + m); };
const PW = 'pw-test-1';
async function session(browser, who, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: opts.w || 1280, height: opts.h || 850 }, reducedMotion: opts.reduce ? 'reduce' : 'no-preference' });
  const r = await ctx.request.post(B + '/api/login', { data: { email: who + '@example.com', password: PW } });
  if (r.status() !== 200) throw new Error('login ' + who + ' ' + r.status());
  const me = await (await ctx.request.get(B + '/api/teach/me')).json();
  if (me.needs_agreement) await ctx.request.post(B + '/api/teach/agree', { data: { accept: true, version: me.agreement.version } });      // a rater accepts the confidentiality agreement once
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', (e) => errs.push(String(e).slice(0, 160))); p.on('console', (m) => { if (m.type() === 'error') errs.push('console: ' + m.text().slice(0, 160)); });      // a blocked inline style would show up here
  return { ctx, p, errs };
}
const open = async (p, hash) => { await p.goto(B + '/teach.html#' + hash); await p.waitForSelector('#pgh, .pl-app', { timeout: 10000 }); await p.waitForTimeout(500); };
const noSideScroll = (p) => p.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1);
const menuItems = (p) => p.locator('#hsm-g-lab a .tx').allInnerTexts();

(async () => {
  const b = await chromium.launch();
  // ---- owner, desktop
  let { ctx, p, errs } = await session(b, 'owner');
  await open(p, 'overview'); await p.waitForSelector('#hsm');
  ok((await p.locator('h1').first().innerText()) === 'Home', 'Home: page title is Home');
  ok(await p.locator('#app .tabs, #app .brand, #app a.tab').count() === 0, 'one navigation: no pill bar, no brand line, no in-page tabs on Home');
  ok(await p.locator('#app nav').count() === 0, 'Home has no navigation of its own (the side menu is the navigation)');
  const items = (await p.locator('#hsm .tx').allInnerTexts()).join('|');
  ok(/Home\|Play\|Rate chats\|Chats and raters\|Results/.test(items), 'owner menu: Home, Play, Rate chats, Chats and raters, Results (' + items + ')');
  ok(await p.locator('button.hsm-i[data-g="lab"]').getAttribute('aria-current') === 'page', 'menu marks the Training Lab row (Home) as current');
  ok(await p.locator('.hero a.btn[href="#play"]').count() === 1, 'Home: one big Play button');
  ok(await p.locator('.hero .ring').count() === 1 && await p.locator('.hero .flame').count() === 1 && await p.locator('.hero .lvl').count() === 1, 'Home: goal ring, streak flame and level badge');
  ok(await p.locator('.quiet .qcard').count() === 2, 'owner Home: two quiet cards (Rate chats, Add chats and invite raters)');
  ok(await p.locator('.learn .lnum').count() === 3, 'Home: three big numbers about how Ollama is learning');
  ok(await p.locator('#labmain table').count() === 0, 'Home has no tables');
  ok(/not measured yet|\d+%/.test(await p.locator('.learn .lnum').nth(2).innerText()), 'Home: the match number is a percent or says "not measured yet"');
  ok(await p.locator('.learn .path').count() === 1, 'Home: a path toward the next milestone');
  ok(await p.locator('.rid, :text("Rater RTR")').count() === 0, 'owner does not get a "Rater RTR-..." chip');
  ok(await noSideScroll(p), 'Home 1280: no sideways scroll');
  // theme switch
  const bg1 = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
  await p.click('[data-theme-toggle]'); await p.waitForTimeout(200);
  const dt = await p.evaluate(() => document.documentElement.getAttribute('data-theme')), bg2 = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
  ok(bg1 !== bg2 && (dt === 'dark' || dt === 'light'), 'theme switch changes the page colours (' + dt + ')');
  await p.click('[data-theme-toggle]'); await p.waitForTimeout(100);
  ok(await p.evaluate(() => getComputedStyle(document.body).backgroundColor) === bg1, 'theme switch goes back');
  // keyboard on Home: Tab reaches the Play button, Enter opens Play
  await p.evaluate(() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); });
  let reached = false;
  for (let i = 0; i < 40 && !reached; i++) { await p.keyboard.press('Tab'); reached = await p.evaluate(() => document.activeElement && document.activeElement.matches('.hero a.btn[href="#play"]')); }
  ok(reached, 'keyboard: Tab reaches the Play button on Home');
  ok(await p.evaluate(() => { const e = document.activeElement; const cs = getComputedStyle(e); return parseFloat(cs.outlineWidth) >= 2 && cs.outlineStyle !== 'none'; }), 'keyboard: the focused Play button has a visible focus ring');
  await p.keyboard.press('Enter'); await p.waitForSelector('[data-pl="start"]'); ok(/#play/.test(p.url()), 'keyboard: Enter on Play opens the Play screen');
  // Play flow
  for (let i = 0; i < 30 && !(await p.evaluate(() => document.activeElement && document.activeElement.matches('[data-pl="start"]'))); i++) await p.keyboard.press('Tab');
  ok(await p.evaluate(() => document.activeElement.matches('[data-pl="start"]')), 'keyboard: Tab reaches Start a round');
  await p.keyboard.press('Enter'); await p.waitForSelector('.pl-q h2');
  ok(await p.evaluate(() => document.activeElement && document.activeElement.id === 'plqh'), 'keyboard: the question heading takes the focus when a round starts');
  ok(/Question 1 of 8/.test(await p.locator('.pl-pos').innerText()), 'Play: question 1 of 8 with a progress bar');
  ok(await p.locator('progress.pl-prog').count() === 1, 'Play: progress bar present');
  ok(await p.locator('.pl-why').count() === 1, 'Play: a "why it matters" line under the question');
  ok(!(await p.locator('#hsm-burger').isVisible()), 'Play round: the Menu button is hidden, the round has its own close button');
  ok(await p.locator('.pl-x').isVisible(), 'Play round: close button');
  for (let i = 0; i < 9; i++) {
    if (await p.locator('.pl-app.reveal, .pl-app.pat').count()) break;
    const done = p.locator('[data-pl="none"]'); if (await done.count()) await done.click(); else await p.click('[data-pl="done"]');
    await p.waitForTimeout(150);
  }
  await p.waitForSelector('.pl-app.reveal, .pl-app.pat');
  if (await p.locator('.pl-app.pat').count()) { await p.click('[data-pat="skip"]'); await p.waitForSelector('.pl-app.reveal'); }
  ok(/Chat saved|Saved|Daily goal done|Level up/.test(await p.locator('#plrv').innerText()), 'Play: a round-complete screen says the chat is saved');
  ok(await p.locator('.pl-xp').count() === 1, 'Play: XP shown at the end of a round (the same for every chat)');
  ok(await p.locator('.confetti').count() === 1 && await p.locator('.pl-cele .mascot').count() === 1, 'Play: celebration with the emblem and sparkles/confetti (motion allowed)');
  await p.click('[data-pl="home"].pl-btn'); await p.waitForSelector('[data-pl="start"]');
  ok(await p.locator('.pl-hero .flame.lit').count() === 1, 'Play home: the streak flame is lit after a chat today');
  ok(await p.locator('.pl-hero .ring').count() === 1, 'Play home: daily goal ring');
  // Rate chats
  await open(p, 'rate'); await p.waitForSelector('.rgrid');
  ok((await p.locator('h1').first().innerText()) === 'Rate chats', 'Rate chats: page title');
  ok(await p.locator('.steps3 .stp').count() === 3, 'Rate chats: three-step progress');
  ok(await p.locator('.msg').first().locator('.mact .ib').count() <= 5, 'Rate chats: at most five mark buttons under a message');
  ok(/Mood cools|Someone is targeted|Hits back|Breakdown/.test(await p.locator('.rgrid').innerText()), 'Rate chats: plain names next to the letters');
  ok(await p.locator(':text("Pick the best reading"), :text("Is this right?")').count() >= 1, 'Rate chats: "Pick the best reading" card');
  ok(await noSideScroll(p), 'Rate chats 1280: no sideways scroll');
  // Chats and raters
  await open(p, 'data'); await p.waitForSelector('#d-raters');
  ok((await p.locator('h1').first().innerText()) === 'Chats and raters', 'Chats and raters: page title');
  for (const id of ['#d-chats', '#d-raters', '#d-files', '#d-contrib', '#d-outbox']) ok(await p.locator(id).count() === 1, 'Chats and raters: section ' + id);
  ok(await p.locator('#addbtn').count() === 1 && await p.locator('#invform').count() === 1, 'Chats and raters: add chats and invite a rater are there');
  await p.click('#addbtn'); ok(await p.locator('#addfile').count() === 1, 'Chats and raters: Add chats opens the file step'); await p.click('#addclose');
  ok(await p.locator('a[href="/api/teach/export/train"]').count() === 1, 'Chats and raters: training file link');
  ok(await p.locator('a[data-k="lab:data"]').getAttribute('aria-current') === 'page', 'menu marks Chats and raters as current');
  // Results tabs and old routes
  const tabs = [['dashboard', 'Teaching dashboard'], ['accuracy', 'Accuracy'], ['marks', 'Escalation marks'], ['models', 'Models'], ['study', 'Study']];
  for (const [h, name] of tabs) {
    await open(p, h); await p.waitForSelector('.tabbar');
    ok((await p.locator('.tabbar a.on').innerText()) === name && (await p.locator('h1').first().innerText()) === 'Results', 'old route #' + h + ' opens Results, tab "' + name + '"');
    ok(await p.locator('a[data-k="lab:dashboard"]').getAttribute('aria-current') === 'page', '#' + h + ': menu marks Results as current');
  }
  await open(p, 'accuracy'); await p.click('.tabbar a:has-text("Models")'); await p.waitForTimeout(500);
  ok(/#models/.test(p.url()) && (await p.locator('.tabbar a.on').innerText()) === 'Models', 'clicking a Results tab changes the route and the tab');
  ok(await p.locator('.ex summary:has-text("Example, not live")').count() >= 1, 'Results: static notes sit in folds marked "Example, not live"');
  ok(await p.locator('.ex[open]').count() === 0, 'Results: example folds are closed until opened');
  await open(p, 'overview'); ok((await p.locator('h1').first().innerText()) === 'Home', '#overview opens Home');
  ok(errs.length === 0, 'owner: no page errors ' + JSON.stringify(errs));
  await ctx.close();

  // ---- rater
  ({ ctx, p, errs } = await session(b, 'rater'));
  await open(p, 'overview'); await p.waitForSelector('#hsm');
  const ri = (await p.locator('#hsm .tx').allInnerTexts()).join('|');
  ok(/Home\|Play\|Rate chats/.test(ri) && !/Chats and raters|Results/.test(ri), 'rater menu: Home, Play, Rate chats only (' + ri + ')');
  ok(await p.locator('.quiet .qcard').count() === 1, 'rater Home: one quiet card (Rate on a bigger screen)');
  ok(/RTR-\d+/.test(await p.locator('.hero .eyebrow').innerText()), 'rater Home: greeting names the rater ID');
  ok(await p.locator('.hero a.btn[href="#play"]').count() === 1, 'rater Home: big Play button');
  for (const h of ['data', 'dashboard', 'accuracy']) { await open(p, h); ok((await p.locator('h1').first().innerText()) === 'Home', 'rater: owner route #' + h + ' opens Home'); }
  ok(errs.length === 0, 'rater: no page errors ' + JSON.stringify(errs));
  await ctx.close();

  // ---- phone widths: no sideways scroll
  for (const w of [390, 320]) {
    ({ ctx, p, errs } = await session(b, 'owner', { w, h: 800 }));
    for (const h of ['overview', 'play', 'rate', 'data', 'dashboard', 'accuracy', 'marks', 'models', 'study']) {
      await open(p, h); ok(await noSideScroll(p), w + ' px: no sideways scroll on #' + h);
    }
    await open(p, 'play'); await p.click('[data-pl="start"]'); await p.waitForSelector('.pl-q h2'); ok(await noSideScroll(p), w + ' px: no sideways scroll in a Play round');
    const bigEnough = await p.evaluate(() => [...document.querySelectorAll('.pl-bar .pl-btn, .pl-x')].every((e) => e.getBoundingClientRect().height >= 44 && e.getBoundingClientRect().width >= 44));
    ok(bigEnough, w + ' px: Play buttons are at least 44 px');
    ok(errs.length === 0, w + ' px: no page errors ' + JSON.stringify(errs));
    await ctx.close();
  }

  // ---- reduced motion: no confetti, no animations
  ({ ctx, p, errs } = await session(b, 'owner', { w: 390, h: 800, reduce: true }));
  await open(p, 'play'); await p.click('[data-pl="start"]'); await p.waitForSelector('.pl-q h2');
  for (let i = 0; i < 9; i++) {
    if (await p.locator('.pl-app.reveal, .pl-app.pat').count()) break;
    const done = p.locator('[data-pl="none"]'); if (await done.count()) await done.click(); else await p.click('[data-pl="done"]');
    await p.waitForTimeout(120);
  }
  await p.waitForSelector('.pl-app.reveal, .pl-app.pat'); if (await p.locator('.pl-app.pat').count()) { await p.click('[data-pat="skip"]'); await p.waitForSelector('.pl-app.reveal'); }
  ok(await p.locator('.confetti').count() === 0, 'reduced motion: no confetti is drawn');
  ok(await p.evaluate(() => [...document.querySelectorAll('.flame, .mascot img, .pl-xp, .pl-go')].every((e) => getComputedStyle(e).animationName === 'none')), 'reduced motion: flame, emblem, XP and buttons do not animate');
  ok(errs.length === 0, 'reduced motion: no page errors ' + JSON.stringify(errs));
  await ctx.close();
  await b.close();
  console.log(res.join('\n')); console.log(failed ? failed + ' FAILED' : 'ALL PASSED');
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error('FAIL', e.message.slice(0, 500)); console.log(res.join('\n')); process.exit(1); });
