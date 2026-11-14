// The name of a chat and the name of the saved file, in a real Chrome (headless) with the fake backend (?mock=1): a pasted chat can be named (the name is shown instead of "pasted-text"), the name comes back after
// a Stop, and Save results asks for a file name that starts with the name of the chat and saves under the name the person types.
// Run: node web/tests/name_ui.mjs      (PTB_CHROME sets Chrome)
import { findChrome, launch } from './browser.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) {
  if (process.env.PTB_SKIP_CHROME === '1') { console.log('skipped on purpose (PTB_SKIP_CHROME=1): the page checks in a real Chrome were not run'); process.exit(0); }
  console.log('FAIL: Chrome was not found (set PTB_CHROME to its path, or PTB_SKIP_CHROME=1 to leave these checks out on purpose)'); process.exit(1);
}
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } };
const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
const CHAT = '2026-11-06 18:00:00 | Ann: Can you send the draft?\\n2026-11-06 18:01:00 | Ben: I will see.\\n2026-11-06 18:02:00 | Ann: Please do.';
const web = await serveWeb();
const chrome = await launch();
try {
  // ---- the paste box has a Name box; the name is what the File tile and "Your setup" show
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(`${web.url}&home=0`); await p.sleep(500);
    await p.eval(`document.querySelector('#tab-paste').click(); return 1;`); await p.sleep(150);
    const box = await p.eval(`const i = document.querySelector('#upload-panel input[data-paste-name]'); const l = i && document.querySelector('label[for="' + i.id + '"]'); return { there: !!i, label: l && l.textContent, placeholder: i && i.placeholder, max: i && i.maxLength, hint: document.querySelector('#upload-panel .hint').textContent };`);
    ok(box.there && box.label === 'Name this chat (optional)' && box.placeholder === 'Pasted text' && box.max === 80, 'the paste box has a Name box, optional, with "Pasted text" as its hint', box);
    ok(/date and time in front is fine/.test(box.hint), 'the hint says that a date and time in front of the name is fine', box.hint);
    await p.eval(`${SLEEP} document.querySelector('#upload-panel textarea').value = '${CHAT}'; document.querySelector('#upload-panel input[data-paste-name]').value = '  Team   chat test '; [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Read this text').click(); const S = (await import('/js/state.js')).S; for (let i = 0; i < 60 && !S.upload; i++) await sleep(100); return 1;`);
    await p.sleep(300);
    const named = await p.eval(`const S = (await import('/js/state.js')).S; const tile = [...document.querySelectorAll('.found-tile')].find((t) => /File/.test(t.querySelector('.k')?.textContent || '')); return { name: S.upload && S.upload.filename, tile: tile && tile.querySelector('.v').textContent, setup: document.getElementById('setup') ? document.getElementById('setup').textContent : '' };`);
    ok(named.name === 'Team chat test' && named.tile === 'Team chat test', 'a named paste is shown under its name (extra blanks squeezed), not as "pasted-text"', named);
    ok(/Team chat test/.test(named.setup), '"Your setup" shows the name too', named.setup.slice(0, 200));
    ok(p.logs.length === 0, `the named paste: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---- no name: as before
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(`${web.url}&home=0`); await p.sleep(500);
    await p.eval(`${SLEEP} document.querySelector('#tab-paste').click(); await sleep(100); document.querySelector('#upload-panel textarea').value = '${CHAT}'; [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Read this text').click(); const S = (await import('/js/state.js')).S; for (let i = 0; i < 60 && !S.upload; i++) await sleep(100); return 1;`);
    ok(await p.eval(`const S = (await import('/js/state.js')).S; return S.upload && S.upload.filename === 'pasted-text';`), 'without a name the pasted chat is called "pasted-text", as before');
    await p.close();
  }
  // ---- a Stop puts the text and the name back
  {
    const p = await chrome.page({ width: 1280, height: 900 });
    await p.goto(`${web.url}&home=0&slowread=1`); await p.sleep(500);
    await p.eval(`document.querySelector('#tab-paste').click(); return 1;`); await p.sleep(100);
    await p.eval(`document.querySelector('#upload-panel textarea').value = '${CHAT}'; document.querySelector('#upload-panel input[data-paste-name]').value = 'Kept name'; [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Read this text').click(); return 1;`);
    await p.sleep(2200);
    await p.eval(`document.querySelector('[data-read-stop]').click(); return 1;`); await p.sleep(700);
    const back = await p.eval(`return { text: document.querySelector('#upload-panel textarea')?.value, name: document.querySelector('#upload-panel input[data-paste-name]')?.value };`);
    ok(back.text === CHAT.replace(/\\n/g, '\n') && back.name === 'Kept name', 'after Stop the pasted text and its name are back in the boxes', back);
    await p.close();
  }
  // ---- Save results asks for a file name
  {
    const p = await chrome.page({ width: 1280, height: 900, folds: true });
    await p.goto(`${web.url}&dur=2&home=0`); await p.sleep(500);
    await p.eval(`${SLEEP} document.querySelector('#tab-paste').click(); await sleep(100);
      document.querySelector('#upload-panel textarea').value = '${CHAT}'; document.querySelector('#upload-panel input[data-paste-name]').value = 'Team chat test'; [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Read this text').click();
      const S = (await import('/js/state.js')).S; for (let i = 0; i < 60 && !S.upload; i++) await sleep(100);
      location.hash = '#engine'; await sleep(400); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300); location.hash = '#review'; await sleep(500);
      [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
      for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250); return 1;`);
    await p.sleep(600);
    await p.eval(`window.__saved = []; window.__click = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { if (this.hasAttribute('download')) { window.__saved.push(this.getAttribute('download')); return; } return window.__click.call(this); }; return 1;`);
    const press = () => p.eval(`document.getElementById('btn-download').click(); return 1;`);
    const dialog = () => p.eval(`const d = document.querySelector('dialog.dlg[open]'); const i = d && d.querySelector('input'); return d ? { title: d.querySelector('h2').textContent, label: d.querySelector('label').textContent, value: i.value, focus: document.activeElement === i, selected: i.selectionStart === 0 && i.selectionEnd === i.value.length, buttons: [...d.querySelectorAll('button')].map((b) => b.textContent.trim()).join() } : null;`);
    const saved = () => p.eval(`return window.__saved.slice();`);
    await press(); await p.sleep(250);
    const d1 = await dialog();
    ok(d1 && d1.title === 'Save results' && d1.label === 'File name' && d1.value === 'Team chat test results' && d1.focus && d1.selected && d1.buttons === 'Cancel,Save', 'Save results opens a question for the file name, starting with the name of the chat, the text selected and the box in focus', d1);
    ok((await saved()).length === 0, 'nothing is saved before the person answers');
    await p.eval(`const i = document.querySelector('dialog.dlg[open] input'); i.value = 'Draft: week 45 / A*'; return 1;`);
    await p.eval(`[...document.querySelectorAll('dialog.dlg[open] button')].find((b) => b.textContent.trim() === 'Save').click(); return 1;`); await p.sleep(300);
    ok(JSON.stringify(await saved()) === JSON.stringify(['Draft week 45 A.json']), 'Save keeps the name the person typed, takes out the signs a file name cannot hold and adds .json', await saved());
    ok(await p.eval(`return !document.querySelector('dialog.dlg[open]') && /Results saved as Draft week 45 A\\.json/.test(document.getElementById('toast-host').textContent);`), 'the question closes and the toast says the name of the file');
    await press(); await p.sleep(250);
    await p.eval(`const i = document.querySelector('dialog.dlg[open] input'); i.value = 'by enter.JSON'; i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); return 1;`); await p.sleep(300);
    ok((await saved()).slice(-1)[0] === 'by enter.json', 'Enter in the box saves (a .json the person typed is not doubled)', await saved());
    await press(); await p.sleep(250);
    await p.eval(`[...document.querySelectorAll('dialog.dlg[open] button')].find((b) => b.textContent.trim() === 'Cancel').click(); return 1;`); await p.sleep(250);
    const n1 = (await saved()).length;
    await press(); await p.sleep(250); await p.key('Escape'); await p.sleep(250);
    ok((await saved()).length === n1 && n1 === 2 && await p.eval(`return !document.querySelector('dialog.dlg[open]');`), 'Cancel and Escape close the question and save nothing');
    await press(); await p.sleep(250);
    await p.eval(`const i = document.querySelector('dialog.dlg[open] input'); i.value = '  /\\\\:*  '; i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); return 1;`); await p.sleep(300);
    ok((await saved()).slice(-1)[0] === 'ptb-results.json', 'a name with nothing left in it falls back to ptb-results.json', await saved());
    ok(p.logs.length === 0, `Save: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---- the sample chat has its own name: the file starts with it
  {
    const p = await chrome.page({ width: 1280, height: 900, folds: true });
    await p.goto(`${web.url}&dur=2&home=0`); await p.sleep(500);
    await p.eval(`${SLEEP} [...document.querySelectorAll('main button')].find((x) => x.textContent.trim().startsWith('Try the sample chat')).click(); await sleep(900); location.hash = '#engine'; await sleep(400); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300); location.hash = '#review'; await sleep(500); [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click(); for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250); return 1;`);
    await p.sleep(600);
    await p.eval(`document.getElementById('btn-download').click(); return 1;`); await p.sleep(250);
    ok(await p.eval(`const i = document.querySelector('dialog.dlg[open] input'); return !!i && i.value === 'sample-workplace-chat results';`), 'a chat from a file is called by its file name, without the .txt, and "results"');
    await p.key('Escape'); await p.sleep(200);
    await p.close();
  }
  // ---- the black flags demo: one of the demo buttons, one click, shown under its own name, and the saved file starts with it
  {
    const p = await chrome.page({ width: 1280, height: 900, folds: true });
    await p.goto(`${web.url}&dur=2&home=0`); await p.sleep(500);
    const rows = await p.eval(`return [...document.querySelectorAll('.demo-row')].map((r) => { const b = r.querySelector('button'); return { text: b.textContent.trim(), demo: b.dataset.demo || '', hint: r.querySelector('.hint').textContent, h: Math.round(b.getBoundingClientRect().height) }; });`);
    const bf = rows.find((r) => r.demo === 'black_flags');
    ok(!!bf && bf.text === 'Try the black flags demo' && /threats/.test(bf.hint) && bf.h >= 43.5 && rows.some((r) => r.text === 'Try the sample chat') && rows.some((r) => r.demo === 'sentinel') && rows.findIndex((r) => r.demo === 'black_flags') > rows.findIndex((r) => r.demo === 'sentinel'), 'the Upload step has "Try the black flags demo" after the other demo chats (44 px high, its hint says what it holds)', rows);
    ok(await p.eval(`const b = document.querySelector('button[data-demo=black_flags]'); const d = b && document.getElementById(b.getAttribute('aria-describedby') || ''); return !!d && d.textContent === b.closest('.demo-row').querySelector('.hint').textContent;`), 'the hint of the black flags button is tied to it for a screen reader (aria-describedby), so that the note about threats is heard with the button');
    await p.eval(`${SLEEP} document.querySelector('button[data-demo=black_flags]').click(); const S = (await import('/js/state.js')).S; for (let i = 0; i < 60 && !S.upload; i++) await sleep(100); return 1;`);
    await p.sleep(300);
    const d = await p.eval(`const S = (await import('/js/state.js')).S; const tile = [...document.querySelectorAll('.found-tile')].find((t) => /File/.test(t.querySelector('.k')?.textContent || '')); return { name: S.upload && S.upload.filename, tile: tile && tile.querySelector('.v').textContent, buttons: document.querySelectorAll('button[data-demo]').length };`);
    ok(d.name === 'Black flags demo' && d.tile === 'Black flags demo' && d.buttons === 0, 'one click loads the black flags demo, shown under the name "Black flags demo" (the demo buttons are gone once a chat is there)', d);
    await p.eval(`${SLEEP} location.hash = '#engine'; await sleep(400); document.querySelector('input[name=eng][value=rules]').click(); await sleep(300); location.hash = '#review'; await sleep(500);
      [...document.querySelectorAll('button.btn-primary')].find((x) => x.textContent.trim().startsWith('Run')).click();
      for (let i = 0; i < 80 && document.documentElement.dataset.step !== 'results'; i++) await sleep(250); return 1;`);
    await p.sleep(600);
    await p.eval(`document.getElementById('btn-download').click(); return 1;`); await p.sleep(250);
    ok(await p.eval(`const i = document.querySelector('dialog.dlg[open] input'); return !!i && i.value === 'Black flags demo results';`), 'Save results starts from "Black flags demo results"');
    await p.key('Escape'); await p.sleep(200);
    ok(p.logs.length === 0, `the black flags demo: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
} finally {
  await chrome.close(); web.close();
}
console.log(bad ? `${bad} of ${count} checks failed` : `ok: ${count} page checks passed`);
process.exit(bad ? 1 : 0);
