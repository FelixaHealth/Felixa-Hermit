// Tries Workplace and Home in a real Chrome (headless) with the fake backend (?mock=1&home=1; without home=1 the fake backend starts on Upload, as the older checks expect):
//   - Workplace is above Home in the menu; a first visit lands on Home with a way to start, and nothing forces a setup
//   - Workplace holds the organizations: add one with the plus, change it, delete it, pick the active one, add and remove teams and communities
//   - only the setup is kept in this browser (a list of organizations); the single setup of the first versions is moved into the list
//   - Home shows what this visit's analysis shows (messages, flags by strength, top patterns, where it clusters), from the result in memory
//   - 320 px: nothing sticks out, and every control is 44 px high
// Run: node web/tests/home_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const btn = (txt) => [...document.querySelectorAll('main button, .area-bar button')].find((b) => b.textContent.trim().startsWith(txt) && !b.disabled && b.offsetParent !== null);`;
const web = await serveWeb();
const chrome = await launch();
const fresh = async (query = '&home=1', size = {}) => { const p = await chrome.page({ width: 1280, height: 1000, ...size }); await p.goto(`${web.url}&dur=2${query}`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2${query}`); await p.sleep(500); return p; };
const HERE = `return { step: document.documentElement.dataset.step, hash: location.hash, h1: (document.querySelector('main h1') || {}).textContent, area: (document.querySelector('.area-bar [aria-current]') || {}).textContent, stepper: getComputedStyle(document.getElementById('stepper')).display, text: document.querySelector('main').innerText };`;
const FILL = `${SLEEP}
  const nm = document.getElementById('home-name'); nm.value = 'Acme Ltd'; nm.dispatchEvent(new Event('input', { bubbles: true }));
  const ab = document.getElementById('home-about'); ab.value = 'A software company'; ab.dispatchEvent(new Event('input', { bubbles: true }));
  return 1;`;
const RESULT = `${SLEEP}
  location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900);
  location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
  location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
  for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
  return 1;`;
const nameIn = (v) => `${SLEEP} const n = document.getElementById('home-name'); n.value = ${JSON.stringify(v)}; n.dispatchEvent(new Event('input', { bubbles: true })); return 1;`;
const finish = `${SLEEP} btn('Finish').click(); await sleep(400); return 1;`;
const store = (p) => p.eval(`return JSON.parse(localStorage.getItem('ptb.workspaces') || 'null');`);
try {
  /* ======== the first visit ======== */
  {
    const p = await fresh();
    let r = await p.eval(HERE);
    ok(r.step === 'home' && r.hash === '#home' && r.h1 === 'Home' && r.area === 'Home' && r.stepper === 'none', 'a first visit lands on Home (no row of steps)', r);
    ok(/Example data from a made-up chat/.test(r.text) && !!(await p.eval(`${SLEEP} return btn('Start an analysis') ? 1 : 0;`)) && !(await p.eval(`return !!document.getElementById('home-name');`)), 'with no analysis Home invites one, and nothing forces an organization setup');
    ok(await p.eval(`const l = [...document.querySelectorAll('.area-bar > li > button')].map((b) => b.textContent.trim()); return l.slice(0, 3).join() === 'Workplace,Home,Analytics';`), 'Workplace is above Home in the side menu');
    ok(/Set up your organization/.test(r.text), 'a quiet row on Home leads to Workplace', r.text);
    await p.eval(`${SLEEP} btn('Set up your organization').click(); await sleep(400); return 1;`);
    r = await p.eval(HERE);
    ok(r.step === 'workplace' && r.hash === '#workplace' && r.h1 === 'Workplace' && r.area === 'Workplace', 'that row opens Workplace', r);
    ok(/Add your first organization/.test(r.text) && !!(await p.eval(`return document.querySelector('.wp-add') ? 1 : 0;`)), 'Workplace with no organization shows the plus that adds one');
    await p.close();
  }
  /* ======== the two lines about the setup and about what PTB does are only in About ======== */
  {
    const p = await fresh('&home=1');
    await p.eval(`${SLEEP} location.hash = '#workplace'; await sleep(500); return 1;`);
    const seen = async () => p.eval(`return { body: document.body.innerText.replace(/\\s+/g, ' '), foot: !!document.querySelector('.footer') };`);
    const A = 'Your setup is saved only on this computer. You can delete it in Settings.', B = 'PTB looks at messages in a chat. It never rates, scores or labels people. A flag is a nudge to take a look, not proof.';
    let s = await seen();
    ok(!s.body.includes(A) && !s.body.includes(B) && !s.foot, 'Workplace shows neither line, and the page has no line at the bottom');
    ok(!/Pick the one you are looking at|Your organizations, with their teams and communities/.test(s.body) && (await p.eval(`return !document.querySelector('.wp-intro, .wp-title') && !!document.querySelector('.wp-add');`)), 'Workplace has no title and no sentence above the organizations: it starts with them');
    await p.eval(`${SLEEP} location.hash = '#home'; await sleep(500); return 1;`); s = await seen();
    ok(!s.body.includes(A) && !s.body.includes(B) && !s.foot, 'Home shows neither line');
    await p.eval(`document.getElementById('btn-help').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
    s = await seen();
    ok(s.body.includes(A) && s.body.includes(B), 'About says both');
    await p.close();
  }
  /* ======== Workplace: add, change, delete, pick ======== */
  {
    const p = await fresh('&home=1');
    await p.eval(`${SLEEP} location.hash = '#workplace'; await sleep(400); document.querySelector('.wp-add').click(); await sleep(400); return 1;`);
    let r = await p.eval(HERE);
    ok(r.h1 === 'Add an organization' && !(await p.eval(`return document.querySelectorAll('main input[name=purpose]').length || document.querySelector('.chip-btn') ? 1 : 0;`)), 'the plus opens the setup: a name first, no choice of Organization, Team or Community', r);
    await p.eval(finish);
    r = await p.eval(`const n = document.getElementById('home-name'); return { err: document.getElementById('home-err').textContent, invalid: n.getAttribute('aria-invalid'), focus: document.activeElement === n };`);
    ok(r.err === 'Type a name to go on.' && r.invalid === 'true' && r.focus, 'it does not go on without a name, says so in plain words and puts the focus in the box', r);
    await p.eval(nameIn('Northside Health')); await p.eval(finish);
    r = await p.eval(HERE);
    ok(r.step === 'workplace' && /Northside Health/.test(r.text) && /Active/.test(r.text), 'Finish shows the organization on Workplace, marked Active', r);
    let st = await store(p);
    ok(st && st.items.length === 1 && st.active === st.items[0].id && Object.keys(st.items[0]).sort().join() === 'about,departments,goals,groups,id,kind,name,purpose,role,size' && !/messages|result|upload/i.test(JSON.stringify(st)), 'only the setup is kept: a list of organizations with a name, choices and groups, no chat and no result', st);
    ok(await p.eval(`return localStorage.getItem('ptb.workspace') === null;`), 'the key of the first versions is not used');
    await p.goto(`${web.url}&dur=2&home=1#workplace`); await p.sleep(500);
    ok(/Northside Health/.test((await p.eval(HERE)).text), 'after a reload the saved organization is on Workplace');
    // groups
    ok(await p.eval(`return !document.querySelector('.home-add') && [...document.querySelectorAll('.wp-link')].map((b) => b.textContent.trim()).join() === 'Add a team,Add an online community';`), 'the active organization has "Add a team" and "Add an online community" (the form is not always there)');
    await p.eval(`${SLEEP} document.querySelectorAll('.wp-link')[0].click(); await sleep(200); return 1;`);
    ok(await p.eval(`return document.activeElement === document.querySelector('.home-add input[type=text]');`), 'a link opens a one-line form with the focus in it');
    await p.eval(`const i = document.querySelector('.home-add input[type=text]'); i.value = 'Managers'; document.querySelector('.home-add').requestSubmit(); return 1;`); await p.sleep(300);
    await p.eval(`${SLEEP} document.querySelectorAll('.wp-link')[1].click(); await sleep(200); const i = document.querySelector('.home-add input[type=text]'); i.value = 'Staff chat'; document.querySelector('.home-add').requestSubmit(); await sleep(300); return 1;`);
    st = await store(p);
    ok(st.items[0].groups.some((g) => g.name === 'Managers' && g.type === 'team') && st.items[0].groups.some((g) => g.name === 'Staff chat' && g.type === 'community'), 'a team and an online community can be added, and they are kept', st.items[0].groups);
    await p.eval(`document.querySelector('.wp-list button[aria-label="Remove Managers"]').click(); return 1;`); await p.sleep(300);
    ok(!/Managers/.test((await p.eval(HERE)).text), 'a group can be removed');
    // a second organization, and picking the active one
    await p.eval(`document.querySelector('.wp-add').click(); return 1;`); await p.sleep(300);
    await p.eval(nameIn('Harbor Logistics')); await p.eval(finish);
    st = await store(p);
    ok(st.items.length === 2 && st.active === st.items[1].id && /Harbor Logistics/.test((await p.eval(HERE)).text), 'a second organization can be added with the plus, and it becomes the active one', st);
    await p.eval(`${SLEEP} document.querySelector('.wp-card[data-active="false"] button[aria-label^="Use "]').click(); await sleep(300); return 1;`);
    st = await store(p);
    ok(st.active === st.items[0].id && (await p.eval(`return document.querySelector('.wp-card[data-active="true"] h2').textContent;`)) === 'Northside Health', '"Use this one" makes the other organization the active one', st);
    await p.eval(`${SLEEP} btn('Home').click(); await sleep(400); return 1;`);
    ok(/Northside Health/.test((await p.eval(HERE)).text), 'Home shows the name of the active organization');
    // change and delete
    await p.eval(`${SLEEP} btn('Workplace').click(); await sleep(400); document.querySelector('.wp-card[data-active="true"] button[aria-label^="Edit "]').click(); await sleep(400); return 1;`);
    r = await p.eval(`return { h1: document.querySelector('main h1').textContent, v: document.getElementById('home-name').value };`);
    ok(r.h1 === 'Your organization' && r.v === 'Northside Health', 'Edit opens the setup filled with what was saved', r);
    await p.eval(`${SLEEP} btn('Cancel').click(); await sleep(400); return 1;`);
    ok((await p.eval(HERE)).h1 === 'Workplace', 'Cancel leaves it as it was');
    await p.eval(`${SLEEP} document.querySelector('.wp-card[data-active="true"] button[aria-label^="Edit "]').click(); await sleep(400); btn('Delete organization').click(); await sleep(500); return 1;`);
    st = await store(p);
    ok(st.items.length === 1 && st.items[0].name === 'Harbor Logistics' && st.active === st.items[0].id, 'Delete organization takes that one away, and the other becomes active', st);
    await p.eval(`${SLEEP} document.querySelector('.wp-card button[aria-label^="Edit "]').click(); await sleep(400); btn('Delete organization').click(); await sleep(500); return 1;`);
    ok((await store(p)) === null && /Add your first organization/.test((await p.eval(HERE)).text), 'deleting the last one clears what was kept and asks for the first again');
    ok(p.logs.length === 0, 'no error in the console (Workplace)', p.logs);
    await p.close();
  }
  /* ======== the demo chat on the Upload step ======== */
  {
    const p = await fresh('&home=1');
    await p.eval(`${SLEEP} location.hash = '#upload'; await sleep(500); return 1;`);
    ok(await p.eval(`const b = document.querySelector('button[data-demo=sentinel]'); return !!b && /Try the demo chat of 20 people/.test(b.textContent) && b.getBoundingClientRect().height >= 43.5;`), 'the Upload step offers "Try the demo chat of 20 people" beside the sample chat (44 px high)');
    await p.eval(`${SLEEP} document.querySelector('button[data-demo=sentinel]').click(); await sleep(900); return 1;`);
    ok(await p.eval(`return !document.querySelector('button[data-demo=sentinel]') && /messages/.test(document.querySelector('main').innerText);`), 'the demo chat loads like the sample chat');
    ok(p.logs.length === 0, 'no error in the console (demo chat)', p.logs);
    await p.close();
  }
  /* ======== the demo organization, with the results of its chat ======== */
  {
    const p = await fresh('&home=1');
    await p.eval(`${SLEEP} location.hash = '#workplace'; await sleep(400); return 1;`);
    ok(await p.eval(`const b = document.querySelector('[data-demo=org]'); return !!b && /Load the demo organization/.test(b.textContent) && b.getBoundingClientRect().height >= 43.5;`), 'Workplace offers "Load the demo organization" (44 px high)');
    await p.eval(`document.querySelector('[data-demo=org]').click(); return 1;`); await p.sleep(400);
    let r = await p.eval(HERE);
    ok(r.step === 'workplace' && /Sentinel Cyber Group \(demo\)/.test(r.text) && /Cybersecurity/.test(r.text) && /SOC Analysts/.test(r.text) && /Incident Response/.test(r.text) && /Sentinel Community/.test(r.text) && /Active/.test(r.text), 'it adds Sentinel Cyber Group (demo), Cybersecurity, with two teams and one community, makes it active and stays on Workplace', r.text);
    ok(!(await p.eval(`return !!document.querySelector('[data-demo=org]');`)), 'the button is gone once the demo organization is there');
    const st = await store(p);
    ok(st.items.length === 1 && st.items[0].groups.length === 3 && st.items[0].groups.filter((g) => g.type === 'team').length === 2 && !/messages|result|upload/i.test(JSON.stringify(st)), 'the demo organization is kept like any other setup, with nothing of any chat', st);
    await p.eval(`${SLEEP} btn('Home').click(); await sleep(300); return 1;`);
    r = await p.eval(HERE);
    ok(/Demo analysis/.test(r.text) && /Trends along the chat/.test(r.text) && /Kinds of behaviour/.test(r.text), 'Home of the demo organization shows a preview of the demo analysis while its chat is read', r.text);
    await p.eval(`${SLEEP} for (let i = 0; i < 80 && /Reading the demo chat|Run the demo chat/.test(document.querySelector('main').innerText) && !document.querySelector('.hm-tile .hm-big'); i++) await sleep(150); for (let i = 0; i < 80 && !/Latest analysis/.test(document.querySelector('main').innerText); i++) await sleep(250); return 1;`);
    r = await p.eval(HERE);
    ok(/Latest analysis/.test(r.text) && !/Demo analysis/.test(r.text) && /Flags by strength/.test(r.text) && /Trends along the chat/.test(r.text) && /Kinds of behaviour/.test(r.text) && /Top patterns/.test(r.text) && /Where it clusters/.test(r.text), 'when the chat has been read, Home shows the results of that run, the tracks and the kinds of behaviour among them', r.text);
    ok(await p.eval(`const rows = [...document.querySelectorAll('.hm-trk-name')].map((e) => e.textContent); return rows.join() === 'Conflict,Escalation,Empathy,Passive aggressive';`), 'the trends are listed: Conflict, Escalation, Empathy, Passive aggressive (Moral disengagement is not shown)');
    ok(!/Cleared when you close PTB|This visit|Nothing is stored unless|Made from a made-up chat/.test(r.text), 'no heading and no line about what is stored on Home', r.text);
    await p.eval(`${SLEEP} btn('Results').click(); await sleep(700); return 1;`);
    r = await p.eval(HERE);
    ok(r.step === 'results' && !/No results|nothing to show|not run/i.test(r.text) && /flag/i.test(r.text), 'Results holds the results of the demo chat', r.text.slice(0, 200));
    ok(p.logs.length === 0, 'no error in the console (demo organization)', p.logs);
    await p.close();
  }
  /* ======== Home with an analysis ======== */
  {
    const p = await fresh('&home=1');
    await p.eval(`localStorage.setItem('ptb.workspaces', JSON.stringify({ active: 'a', items: [{ id: 'a', name: 'Northside Health', kind: 'Healthcare', size: '51 to 200 people', groups: [{ name: 'Managers', type: 'team' }, { name: 'Staff chat', type: 'community' }] }, { id: 'b', name: 'Harbor Logistics', kind: 'Company' }] })); return 1;`);
    await p.goto(`${web.url}&dur=2&home=1`); await p.sleep(500);
    await p.eval(RESULT);
    await p.eval(`${SLEEP} location.hash = '#home'; await sleep(600); return 1;`);
    const r = await p.eval(HERE);
    ok(r.step === 'home' && /Latest analysis/.test(r.text) && /Flags by strength/.test(r.text) && /Top patterns/.test(r.text) && /Where it clusters/.test(r.text) && /40\s*messages/.test(r.text), 'Home shows the tiles of this visit: the analysis, flags by strength, top patterns and where it clusters', r.text);
    ok(!/Cleared when you close PTB|This visit|Nothing is stored unless/.test(r.text) && !/Start your first analysis/.test(r.text), 'there is no heading and no line about what is stored above or below the tiles', r.text);
    ok(await p.eval(`const t = [...document.querySelectorAll('.hm-bar span')]; return t.length === 3 && !!document.querySelector('.hm-bars i.peak') && !document.querySelector('main [style]:not(.hm-bar span):not(.hm-bars i):not(.hm-spark i):not(.hm-kind-bar i)');`), 'the bars are drawn (flags by strength, and the peak along the chat)');
    ok(/Northside Health/.test(r.text) && /Healthcare/.test(r.text) && !/Managers|Staff chat/.test(r.text) && !(await p.eval(`return !!document.querySelector('.hm-groups, .hm-gchip');`)), 'the banner names the organization and its kind and size, and no list of its teams and communities (they are on Workplace)', r.text);
    ok(await p.eval(`const b = document.querySelector('.hm-change'); const m = document.getElementById('hm-menu'); return b.getAttribute('aria-expanded') === 'false' && m.hidden && b.getBoundingClientRect().height >= 43.5;`), 'the Change menu is closed at first, and its button is 44 px high');
    await p.eval(`${SLEEP} document.querySelector('.hm-change').click(); await sleep(200); return 1;`);
    ok(await p.eval(`const l = [...document.querySelectorAll('#hm-menu button')].map((b) => b.textContent.trim()); return document.querySelector('.hm-change').getAttribute('aria-expanded') === 'true' && l.length === 3 && /Northside Health/.test(l[0]) && /Harbor Logistics/.test(l[1]) && /Add organization/.test(l[2]);`), 'Change lists the organizations and "Add organization"');
    await p.eval(`${SLEEP} [...document.querySelectorAll('#hm-menu .hm-mi')].find((b) => /Harbor/.test(b.textContent)).click(); await sleep(400); return 1;`);
    let h2 = await p.eval(HERE);
    ok(/Harbor Logistics/.test(h2.text) && /Start the first analysis for Harbor Logistics/.test(h2.text) && !/Flags by strength/.test(h2.text), 'another organization has its own Home: no analysis for it yet, so it invites the first one', h2.text);
    await p.eval(`${SLEEP} document.querySelector('.hm-change').click(); await sleep(200); [...document.querySelectorAll('#hm-menu .hm-mi')].find((b) => /Northside/.test(b.textContent)).click(); await sleep(400); return 1;`);
    h2 = await p.eval(HERE);
    ok(/Flags by strength/.test(h2.text) && /Northside Health/.test(h2.text) && !/This visit/.test(h2.text), 'back on the first organization its analysis is there again');
    await p.eval(`${SLEEP} btn('Open results').click(); await sleep(500); return 1;`);
    ok((await p.eval(HERE)).step === 'results', '"Open results" opens Results');
    ok(p.logs.length === 0, 'no error in the console (Home)', p.logs);
    await p.close();
  }
  /* ======== the setup of the first versions, a bad value in storage, the header ======== */
  {
    const p = await fresh('');
    const r = await p.eval(HERE);
    ok(r.step === 'upload' && r.area === 'Analytics', 'the fake backend starts on Upload unless it is asked for Home (the older checks need that)', r);
    ok(await p.eval(`const i = document.querySelector('.brand-mark'); return i.complete && i.naturalWidth > 0 && i.getAttribute('alt') === '';`), 'the mark of Felixa is in the header (a picture with no alt: the words next to it name the app)');
    await p.eval(`localStorage.setItem('ptb.workspace', '{"name":"Old Co","kind":"Healthcare","groups":[{"name":"Ops","type":"team"}]}'); return 1;`);
    await p.goto(`${web.url}&dur=2&home=1#workplace`); await p.sleep(500);
    const st = await store(p);
    ok(st && st.items.length === 1 && st.items[0].name === 'Old Co' && st.items[0].groups.length === 1 && (await p.eval(`return localStorage.getItem('ptb.workspace') === null;`)), 'the single setup of the first versions is moved into the list, and its groups stay', st);
    await p.eval(`localStorage.clear(); localStorage.setItem('ptb.workspaces', '{"active":"x","items":[{"name":"<img src=x onerror=alert(1)>","purpose":"nope","groups":[{"name":"a"},{"x":1}],"departments":["Sales","evil"]}]}'); return 1;`);
    await p.goto(`${web.url}&dur=2&home=1#workplace`); await p.sleep(500);
    const q = await p.eval(`return { imgs: document.querySelectorAll('main img').length, text: document.querySelector('main').innerText };`);
    ok(q.imgs === 0 && /<img src=x/.test(q.text), 'a strange value in storage is shown as plain text', q);
    await p.close();
  }
  /* ======== 320 px with a finger ======== */
  {
    const p = await fresh('&home=1', { width: 320, height: 700, touch: true });
    await p.eval(`${SLEEP} location.hash = '#workplace'; await sleep(400); document.querySelector('.wp-add').click(); await sleep(300); return 1;`);
    await p.eval(nameIn('Acme Ltd')); await p.eval(finish);
    await p.eval(`${SLEEP} document.querySelectorAll('.wp-link')[0].click(); await sleep(200); return 1;`);
    const probe = `const small = [...document.querySelectorAll('main button, main input')].filter((e) => e.offsetParent !== null).map((e) => [e.textContent.trim().slice(0, 14) || e.name || e.type, Math.round(e.getBoundingClientRect().height)]).filter(([, h]) => h < 43.5);
      return { sw: document.documentElement.scrollWidth, iw: document.documentElement.clientWidth, small, h1: document.querySelector('main h1').textContent };`;
    let r = await p.eval(probe);
    ok(r.h1 === 'Workplace' && r.sw <= r.iw && r.small.length === 0, 'at 320 px Workplace has nothing sticking out sideways and every control is 44 px high', r);
    await p.eval(RESULT); await p.eval(`${SLEEP} location.hash = '#home'; await sleep(600); return 1;`);
    r = await p.eval(probe);
    ok(r.h1 === 'Home' && r.sw <= r.iw && r.small.length === 0, 'at 320 px Home has nothing sticking out sideways and every control is 44 px high', r);
    await p.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `FAILED: ${count} home checks, ${bad} failed` : `ok: ${count} home checks passed`);
process.exit(bad ? 1 : 0);
