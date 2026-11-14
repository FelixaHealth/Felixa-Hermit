// The Workplace library: after a run, the page shows the counts, the engine graph, the three-count graph and the analysis in the list.
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';
if (!findChrome()) { if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose'); process.exit(0); } console.log('FAIL: Chrome was not found'); process.exit(1); }
let bad = 0, count = 0;
const ok = (c, m, x) => { count++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const web = await serveWeb(); const chrome = await launch();
try {
  const p = await chrome.page({ width: 1280, height: 900, folds: true });
  await p.goto(`${web.url}&dur=2&home=1`); await p.eval(`localStorage.clear(); return 1;`); await p.goto(`${web.url}&dur=2&home=1`); await p.sleep(500);
  await p.eval(`${SLEEP} location.hash = '#workplace'; await sleep(600); return 1;`);
  ok(await p.eval(`return /Example data from a made-up chat/.test(document.querySelector('main').innerText) && document.querySelectorAll('.wk-run').length === 0;`), 'before any run the Workplace shows example data, and no chat in the folder is a real one');
  await p.eval(`${SLEEP}
    location.hash = '#upload'; await sleep(500); [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the demo chat')).click(); await sleep(900);
    location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
    location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
    for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
    location.hash = '#workplace'; await sleep(800); return 1;`);
  const A = await p.eval(`const q = (s) => [...document.querySelectorAll(s)]; return { tiles: q('.wk-tile .hm-big').map((e) => e.innerText.replace(/\\s+/g, ' ')), eng: q('.wk-eng li').length, svg: q('.wk-svg').length, graphs: q('.wk-graphs .wk-g').length, row: q('.wk-graphs .wk-g').map((e) => Math.round(e.getBoundingClientRect().top)), runs: q('.wk-run').length, chips: q('.wk-run .wk-chip').map((e) => e.textContent), key: q('.wk-key .wk-chip').length, table: q('.wk-table tbody tr').map((e) => e.innerText.replace(/\\s+/g, ' ')), folded: document.querySelector('.wk-folder').open === false, svgText: q('.wk-svg').map((e) => e.textContent).join('|'), text: document.querySelector('main').innerText };`);
  ok(/^1 run/.test(A.tiles[0]) && A.eng === 1 && A.svg === 2 && A.graphs === 3 && A.runs === 1 && A.chips.length === 3 && A.key === 3, 'one analysis: tiles, three graphs, one list row with three counts', A);
  ok(A.row[0] === A.row[1] && A.row[1] === A.row[2], 'the three graphs sit next to each other', A.row);
  ok(A.table.length === 1 && /Word rules/.test(A.table[0]) && /\d+ \d+ \d+ \d+/.test(A.table[0]), 'the table shows counts by engine', A.table);
  ok(A.folded && !/sample/i.test(A.svgText), 'the Chats folder starts folded and no file name is on a graph', A.svgText);
  ok(!/Example data/.test(A.text), 'after the first real analysis the example data is gone from the Workplace', A.text.slice(0, 120));
  await p.eval(`location.hash = '#home'; await new Promise((r) => setTimeout(r, 900)); return 1;`);
  ok(await p.eval(`const t = document.querySelector('main').innerText; return !/Example data|Demo analysis|About this demo/.test(t) && /Latest analysis/.test(t);`), 'after the first real analysis Home shows only the real analysis');
  await p.eval(`location.hash = '#workplace'; await new Promise((r) => setTimeout(r, 700)); return 1;`);
  ok(/High Risk/.test(A.chips.join()) && !/Safety/.test(A.text), 'High Risk is named, Safety is not', A.chips);
  await p.eval(`document.querySelector('.wk-folder summary').click(); await new Promise((r) => setTimeout(r, 200)); document.querySelector('.wk-pen').click(); await new Promise((r) => setTimeout(r, 300)); const i = document.querySelector('.wk-name-in'); i.value = 'Guild leadership'; i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
  ok((await p.eval(`return document.querySelector('.wk-folder').open && document.querySelector('.wk-run .wp-name').textContent.trim();`)) === 'Guild leadership', 'the folder opens on a click and a chat can be renamed');
  await p.eval(`const f = new File(['hello'], 'raid.txt', { type: 'text/plain' }); const dt = new DataTransfer(); dt.items.add(f); const i = document.getElementById('wk-add'); i.files = dt.files; i.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 300)); return 1;`);
  ok(await p.eval(`return document.querySelectorAll('.wk-run').length === 2 && /not analysed yet/.test(document.querySelector('.wk-folder').innerText) && !!document.querySelector('[data-analyse]');`), 'Add chat only saves the file: it shows "not analysed yet" with an Analyse button');
  ok(await p.eval(`return !document.querySelector('.wk-drive') && !/Google Drive/.test(document.querySelector('main').innerText);`), 'the Workplace has no Google Drive card: Drive is in Settings only');
  await p.eval(`document.getElementById('btn-settings').click(); await new Promise((r) => setTimeout(r, 200)); document.getElementById('btn-drive').click(); await new Promise((r) => setTimeout(r, 400)); document.querySelector('dialog [data-drive=connect]').click(); await new Promise((r) => setTimeout(r, 3500)); return 1;`);
  ok(await p.eval(`return !!document.querySelector('dialog [data-drive=disconnect]') && /Connected/.test(document.querySelector('dialog').innerText);`), 'Settings > Google Drive connects it');
  await p.eval(`[...document.querySelectorAll('dialog button')].find((b) => b.textContent.trim() === 'Close').click(); await new Promise((r) => setTimeout(r, 700)); return 1;`);
  ok(await p.eval(`return !!document.querySelector('[data-drive-save]');`), 'after connecting, the Workplace shows Save to Drive on an analysed chat');
  await p.eval(`document.querySelector('.wk-folder').open = true; document.querySelector('[data-drive-save]').click(); await new Promise((r) => setTimeout(r, 800)); return 1;`);
  ok(await p.eval(`return /Saved to Drive/.test(document.querySelector('[data-drive-save]').textContent);`), 'Save to Drive saves it');
  await p.eval(`document.getElementById('btn-settings').click(); await new Promise((r) => setTimeout(r, 200)); document.getElementById('btn-drive').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
  ok(await p.eval(`return !!document.querySelector('dialog [data-drive-open]');`), 'the saved result is listed in Settings > Google Drive');
  await p.eval(`document.querySelector('dialog [data-drive-open]').click(); await new Promise((r) => setTimeout(r, 900)); return 1;`);
  ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'results', 'a result saved in Drive opens from the Workplace');
  await p.eval(`location.hash = '#workplace'; await new Promise((r) => setTimeout(r, 700)); document.getElementById('btn-settings').click(); await new Promise((r) => setTimeout(r, 200)); document.getElementById('btn-drive').click(); await new Promise((r) => setTimeout(r, 500)); document.querySelector('dialog [data-drive=disconnect]').click(); await new Promise((r) => setTimeout(r, 400)); return 1;`);
  ok(await p.eval(`return !!document.querySelector('dialog [data-drive=connect]');`), 'Disconnect in Settings goes back to Connect Google Drive');
  await p.eval(`document.querySelector('[data-open-run]').click(); await new Promise((r) => setTimeout(r, 600)); return 1;`);
  ok((await p.eval(`return document.documentElement.dataset.step;`)) === 'results', 'Open results goes to the results');
  await p.close();
  {
    const q = await chrome.page({ width: 1280, height: 900, folds: true });
    await q.goto(`${web.url}&dur=2&home=1`);
    await q.eval(`localStorage.setItem('ptb.workspaces', JSON.stringify({ active: 'o1', items: [{ id: 'o1', purpose: 'organization', name: 'Sentinel Cyber Group (demo)', kind: 'Cybersecurity', size: '51 to 200 people', role: 'Manager', departments: [], goals: [], groups: [] }, { id: 'o2', purpose: 'organization', name: 'Other', kind: 'Other', size: 'Under 10 people', role: 'Other', departments: [], goals: [], groups: [] }] })); return 1;`);
    await q.goto(`${web.url}&dur=2&home=1#workplace`); await q.sleep(900);
    await q.eval(`document.querySelector('.wk-folder summary').click(); await new Promise((r) => setTimeout(r, 200)); return 1;`);
    ok(await q.eval(`return document.querySelectorAll('[data-demo-chat]').length === 5 && /5 chats/.test(document.querySelector('.wk-folder summary').innerText);`), 'the demo organization has the five demo chats in its Chats folder');
    const pills = await q.eval(`location.hash = '#upload'; await new Promise((r) => setTimeout(r, 600)); const g = document.querySelector('.demo-pills'); return { n: g.querySelectorAll('button').length, h: Math.round(g.getBoundingClientRect().height) };`);
    ok(pills.n === 5 && pills.h < 160, 'the five demo buttons sit together in one compact block', pills);
    await q.eval(`location.hash = '#workplace'; await new Promise((r) => setTimeout(r, 700)); document.querySelector('.wk-folder').open = true; document.querySelector('[data-analyse-demo=gaming]').click(); await new Promise((r) => setTimeout(r, 1500)); return 1;`);
    ok(await q.eval(`return document.documentElement.dataset.step === 'upload' && !document.querySelector('.demo-pills');`), 'Analyse on a demo chat loads it on the upload step');
    await q.eval(`const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
      location.hash = '#engine'; await sleep(500); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300);
      location.hash = '#review'; await sleep(600); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
      for (let i = 0; i < 100 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250);
      location.hash = '#workplace'; await sleep(900); document.querySelector('.wk-folder').open = true; return 1;`);
    ok(await q.eval(`const r = [...document.querySelectorAll('.wk-run[data-run]')]; return r.length === 1 && /Toxic gaming chat/.test(r[0].innerText);`), 'the analysis stays in the folder of the organization it was run for, with the demo chat name');
    await q.close();
  }
  ok(p.logs.length === 0, 'no error in the console', p.logs);
  await p.close();
} finally { await chrome.close(); web.close(); }
console.log(bad ? `FAILED: ${count} workplace checks, ${bad} failed` : `ok: ${count} workplace checks passed`);
process.exit(bad ? 1 : 0);
