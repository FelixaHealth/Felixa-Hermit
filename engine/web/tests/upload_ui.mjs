// The Upload step in a real Chrome, with the fake backend (?mock=1): no size limit is shown or checked, every kind of file can be chosen, a long reading says how far it is and can be stopped, and a voice file goes to Transcribe.
// It serves the web folder itself on a free port of 127.0.0.1 (PTB_STATIC_PORT picks the port; PTB_WEB_ROOT another copy of the web folder). Run: node web/tests/upload_ui.mjs
// (PTB_CHROME sets Chrome; PTB_UI_VERBOSE=1 lists every check). When Chrome is not there it says so and ends quietly: check.mjs does not need it.
import { findChrome, launch, sleep } from './chrome_pdf.mjs';
import { serveWeb } from './static_server.mjs';

if (!findChrome()) { console.log('skipped: Chrome was not found (set PTB_CHROME to its path)'); process.exit(0); }
let bad = 0, count = 0;
const ok = (c, m, extra) => { count++; if (!c) { bad++; console.log('FAIL', m, extra === undefined ? '' : JSON.stringify(extra)); } else if (process.env.PTB_UI_VERBOSE) console.log('PASS', m); };

const SLEEP = `const sleep = (ms) => new Promise((r) => setTimeout(r, ms));`;
// a file chosen in the drop box, as the file dialog does it
const DROP = `const input = () => document.querySelector('.dropzone input[type=file]');
  const drop = (file) => { const dt = new DataTransfer(); dt.items.add(file); input().files = dt.files; input().dispatchEvent(new Event('change')); };
  const chat = (name, extra = '') => new File(['[2024-03-11 09:02] A: Hi there\\n[2024-03-11 09:03] B: Hello again' + extra], name, { type: 'text/plain' });
  const S = (await import('/js/state.js')).S;`;

const web = await serveWeb();
const chrome = await launch();
try {
  // ---- no limit: nothing about a size is shown, every file can be chosen, a big file is taken
  {
    const p = await chrome.page();
    await p.goto(web.url); await sleep(500);
    const r = await p.eval(`${SLEEP} ${DROP}
      const zone = document.querySelector('.dropzone');
      const before = { text: zone.innerText, accept: input().getAttribute('accept'), chips: [...zone.querySelectorAll('.fmt')].map((x) => x.textContent), help: await (async () => { document.getElementById('btn-help')?.click(); await sleep(300); const d = document.getElementById('help-drawer'); const out = d ? { chips: [...d.querySelectorAll('.fmt')].map((x) => x.textContent), db: (d.querySelector('[data-db-help]') || {}).textContent || '' } : { chips: [], db: '' }; d?.querySelector('button[aria-label=Close]')?.click(); await sleep(200); return out; })(), multiple: input().multiple };
      drop(new File([new Uint8Array(12 * 1048576)], 'big.txt', { type: 'text/plain' }));
      for (let i = 0; i < 40 && !S.upload; i++) await sleep(100);
      return { before, upload: !!S.upload, name: S.upload && S.upload.filename, error: !!document.querySelector('.callout.error'), page: document.querySelector('main').innerText.slice(0, 400) };`);
    ok(!/\bMB\b/.test(r.before.text) && /Nothing leaves this computer/.test(r.before.text), 'no limit: the drop box shows no size', r.before.text);
    ok(r.before.accept === null && r.before.multiple === true, 'no limit: the file dialog has no filter, every file can be chosen', r.before);
    ok(['Word', 'Excel', 'Web page', 'RTF', 'Zip, gzip or tar', 'WhatsApp export (.txt or zip)'].every((c) => r.before.help.chips.includes(c)) && r.before.chips.length === 0, 'the kinds that are opened are listed in "How to read this" (the About), not on the Upload page', r.before.help.chips);
    ok(['Messages or WhatsApp database', '7z or rar', 'LibreOffice', 'PowerPoint', 'JSON Lines', 'Subtitles', 'Old Excel and PowerPoint', 'Outlook message', 'Ebook', 'Pages, Numbers, Keynote'].every((c) => r.before.help.chips.includes(c)) && r.before.accept === null, 'all kinds: the new kinds are listed too, and the file dialog still has no filter', r.before);
    ok(/A Messages or WhatsApp database holds many chats\. Felixa reads the biggest one\./.test(r.before.help.db) && !/database/i.test(r.before.text), 'all kinds: one line says that a database holds many chats and that the biggest is read', r.before.text);
    ok(r.upload && r.name === 'big.txt' && !r.error, 'no limit: a file of 12 MB is taken (there is no size to check)', r);
    ok(p.logs.length === 0, `no limit: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---- a server that names a limit (one from before the limits were taken away, or PTB_MAX_UPLOAD_MB): the page uses it
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&maxmb=10`); await sleep(500);
    const r = await p.eval(`${SLEEP} ${DROP}
      const text = document.querySelector('.dropzone').innerText;
      drop(new File([new Uint8Array(11 * 1048576)], 'big.txt', { type: 'text/plain' })); await sleep(300);
      return { text, upload: !!S.upload, error: document.querySelector('.callout.error')?.innerText || '' };`);
    ok(/Up to 10 MB\./.test(r.text), 'a named limit: the drop box says it', r.text);
    ok(!r.upload && /That file is too big/.test(r.error) && /Files can be up to 10 MB\./.test(r.error), 'a named limit: a file over it is refused in plain words, with the number', r.error);
    await p.close();
  }
  // ---- a long reading: the person sees that it is still working and can stop it
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&slowread=1`); await sleep(500);
    await p.eval(`${DROP} drop(chat('long.zip')); return true;`);
    await sleep(500);
    const early = await p.eval(`const box = document.querySelector('[data-read-note]')?.closest('.callout'); const stop = document.querySelector('[data-read-stop]');
      return { box: !!box, title: box?.querySelector('b')?.textContent, note: document.querySelector('[data-read-note]')?.textContent, stopHidden: stop ? stop.hidden : null, role: box?.getAttribute('role'), longHidden: document.querySelector('[data-read-long]')?.hidden };`);
    ok(early.box && early.title === 'Reading long.zip' && early.note === 'Reading on this computer.' && early.role === 'status', 'a long reading: at once there is a box that says what is read', early);
    ok(early.stopHidden === true && early.longHidden === true, 'a long reading: a quick one has no Stop button flashing by, and no long-file note yet', early);
    await sleep(2300);
    const mid = await p.eval(`const stop = document.querySelector('[data-read-stop]'); const bar = document.querySelector('.callout .bar'); const fill = bar?.firstChild;
      return { stopShown: !!stop && !stop.hidden, stopText: stop?.textContent, note: document.querySelector('[data-read-note]')?.textContent, barShown: !!bar && !bar.hidden, now: bar?.getAttribute('aria-valuenow'), width: fill?.style.width, longHidden: document.querySelector('[data-read-long]')?.hidden, busyDropzone: document.querySelector('.dropzone')?.getAttribute('aria-disabled') };`);
    ok(mid.stopShown && mid.stopText === 'Stop', 'a long reading: after a moment there is a Stop button', mid);
    ok(/^Reading page [\d,]+ of 3,000\.$/.test(mid.note), 'a long reading: the box says how far it is, in the words of the server', mid.note);
    ok(mid.barShown && Number(mid.now) > 0 && /%$/.test(mid.width || ''), 'a long reading: a bar follows the numbers of the server', mid);
    ok(mid.longHidden === true, 'a long reading: the note for a long file waits a few seconds', mid);
    await sleep(4000);
    const late = await p.eval(`return { long: document.querySelector('[data-read-long]')?.textContent, hidden: document.querySelector('[data-read-long]')?.hidden };`);
    ok(late.hidden === false && late.long === 'Still reading. A long file can take a few minutes. You can stop it.', 'a long reading: after a few seconds the box says that a long file takes a while, and that it can be stopped', late);
    await p.eval(`document.querySelector('[data-read-stop]').click(); return true;`);
    await sleep(700);
    const after = await p.eval(`return { busy: !!document.querySelector('[data-read-note]'), error: !!document.querySelector('.callout.error'), upload: !!(await import('/js/state.js')).S.upload, toast: document.getElementById('toast-host').innerText.trim(), said: document.getElementById('live').textContent, zone: !!document.querySelector('.dropzone'), disabled: document.querySelector('.dropzone')?.getAttribute('aria-disabled') };`);
    ok(!after.busy && !after.error && !after.upload && after.zone, 'stop: the reading ends, nothing was added, and there is no error', after);
    ok(after.toast === 'Stopped. Nothing was added.' && after.said === 'Stopped. Nothing was added.', 'stop: one plain note, on the screen and for a screen reader', after);
    ok(after.disabled !== 'true', 'stop: the drop box takes a file again (the count of files being read came down)', after);
    ok(p.logs.length === 0, `a long reading: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---- a long reading that is left to finish
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&slowread=1`); await sleep(500);
    const r = await p.eval(`${SLEEP} ${DROP} drop(chat('long.zip'));
      for (let i = 0; i < 140 && !S.upload; i++) await sleep(100);
      await sleep(300);
      return { upload: !!S.upload, found: /Here is what we found/.test(document.querySelector('main').innerText), busy: !!document.querySelector('[data-read-note]'), error: !!document.querySelector('.callout.error') };`);
    ok(r.upload && r.found && !r.busy && !r.error, 'a long reading that is left alone ends with the chat loaded and the box gone', r);
    ok(p.logs.length === 0, `a long reading that finishes: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---- pasted text is read in front of the person too
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&slowread=1`); await sleep(500);
    await p.eval(`document.querySelector('#tab-paste').click(); return true;`); await sleep(100);
    await p.eval(`document.querySelector('#upload-panel textarea').value = 'Maya: Can you send it?\\nJonas: I will see.'; [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Read this text').click(); return true;`);
    await sleep(2200);
    const r = await p.eval(`return { stop: !!document.querySelector('[data-read-stop]') && !document.querySelector('[data-read-stop]').hidden, title: document.querySelector('[data-read-note]')?.closest('.callout')?.querySelector('b')?.textContent };`);
    ok(r.stop && r.title === 'Reading the text', 'pasted text: the box and the Stop button are there too', r);
    await p.eval(`document.querySelector('[data-read-stop]').click(); return true;`); await sleep(600);
    const kept = await p.eval(`return { busy: !!document.querySelector('[data-read-note]'), text: document.querySelector('#upload-panel textarea')?.value };`);
    ok(!kept.busy && kept.text === 'Maya: Can you send it?\nJonas: I will see.', 'pasted text: after Stop the text that was pasted is back in the box', kept);
    await p.close();
  }
  // ---- a dropped folder gets its own plain sentence (the browser gives it as a file that cannot be read)
  {
    const p = await chrome.page();
    await p.goto(web.url); await sleep(500);
    const r = await p.eval(`${SLEEP} ${DROP}
      const zone = document.querySelector('.dropzone');
      const ev = new Event('drop', { bubbles: true, cancelable: true });
      ev.dataTransfer = { files: [new File([], 'Telegram Export')], items: [{ kind: 'file', webkitGetAsEntry: () => ({ isDirectory: true }) }] };
      zone.dispatchEvent(ev); await sleep(300);
      const box = document.querySelector('.callout.error');
      const again = new Event('drop', { bubbles: true, cancelable: true });
      again.dataTransfer = { files: [chat('chat.txt')], items: [{ kind: 'file', webkitGetAsEntry: () => ({ isDirectory: false }) }] };
      document.querySelector('.callout.error') && document.querySelector('.dropzone').dispatchEvent(again);
      for (let i = 0; i < 40 && !S.upload; i++) await sleep(100);
      return { title: box?.querySelector('h2, h3')?.textContent, text: box?.innerText || '', upload: !!S.upload };`);
    ok(r.title === 'This is a folder' && /This is a folder, and Felixa reads files\. Compress the folder into one archive \(right-click, then Compress\), and choose that\./.test(r.text), 'a folder: the page says that it is a folder and what to do, and not "could not reach"', r);
    ok(r.upload && !/could not reach/i.test(r.text), 'a folder: a chat file dropped after it is read as usual', r);
    ok(p.logs.length === 0, `a folder: no errors in the page (${p.logs.join(' | ')})`);
    await p.close();
  }
  // ---- a sound that reaches the server (a name the page does not know) gets the offer to turn the speech into text, when this computer can
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&transcribe=1`); await sleep(500);
    const r = await p.eval(`${SLEEP} ${DROP}
      drop(new File([new Uint8Array(500)], 'talk.weirdvoice', { type: '' })); await sleep(500);
      const btn = document.querySelector('[data-voice-offer]');
      const before = { title: document.querySelector('.callout.error h2, .callout.error h3')?.textContent, text: document.querySelector('.callout.error')?.innerText || '', btn: btn?.textContent.trim(), h: btn ? Math.round(btn.getBoundingClientRect().height) : 0 };
      if (btn) btn.click();
      for (let i = 0; i < 40 && document.querySelector('#tab-paste')?.getAttribute('aria-selected') !== 'true'; i++) await sleep(100);
      await sleep(200);
      return { before, text: document.querySelector('#upload-panel textarea')?.value, tab: document.querySelector('#tab-paste')?.getAttribute('aria-selected'), still: !!document.querySelector('[data-voice-offer]') };`);
    ok(r.before.title === 'This file has sound in it' && r.before.btn === 'Turn the speech into text' && r.before.h >= 44, 'a sound that reached the server: the page offers to turn the speech into text, with a button of 44 px', r.before);
    ok(/^Ann: .*\nBob: /.test(r.text || '') && r.tab === 'true' && !r.still, 'a sound that reached the server: the button turns it into text in the paste box', r);
    await p.close();
    const q = await chrome.page();
    await q.goto(`${web.url}&transcribe=0`); await sleep(500);
    const n = await q.eval(`${SLEEP} ${DROP} drop(new File([new Uint8Array(500)], 'talk.weirdvoice', { type: '' })); await sleep(500);
      return { btn: !!document.querySelector('[data-voice-offer]'), error: document.querySelector('.callout.error')?.innerText || '' };`);
    ok(!n.btn && /This is a sound file/.test(n.error), 'a sound that reached the server: with no Transcribe on this computer there is no button, only the words', n);
    await q.close();
  }
  // ---- a voice file goes to Transcribe (any length), and says so when this computer cannot
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&transcribe=1`); await sleep(500);
    const r = await p.eval(`${SLEEP} ${DROP}
      drop(new File([new Uint8Array(2048)], 'voice note.m4a', { type: 'audio/mp4' }));
      for (let i = 0; i < 40 && document.querySelector('#tab-paste')?.getAttribute('aria-selected') !== 'true'; i++) await sleep(100);
      await sleep(200);
      return { text: document.querySelector('#upload-panel textarea')?.value, tab: document.querySelector('#tab-paste')?.getAttribute('aria-selected'), upload: !!S.upload };`);
    ok(/^Ann: .*\nBob: /.test(r.text || '') && r.tab === 'true' && !r.upload, 'a voice file: it is turned into text and put in the paste box to be checked', r);
    await p.close();
    const q = await chrome.page();
    await q.goto(`${web.url}&transcribe=0`); await sleep(500);
    const n = await q.eval(`${SLEEP} ${DROP}
      drop(new File([new Uint8Array(2048)], 'voice.mp3', { type: 'audio/mpeg' })); await sleep(300);
      return { error: document.querySelector('.callout.error')?.innerText || '', upload: !!S.upload };`);
    ok(/This is a sound file/.test(n.error) && /Felixa cannot turn speech into text on this computer yet\./.test(n.error) && !n.upload, 'a voice file: when this computer cannot turn speech into text, the page says so in plain words', n);
    await q.close();
  }
  // ---- the pictures have no limit on their number either (and an old server's numbers are still used)
  {
    const p = await chrome.page();
    await p.goto(`${web.url}&ocrdemo=choose`); await sleep(1200);
    const r = await p.eval(`${SLEEP}
      const head = document.querySelector('.pic-head .muted')?.textContent || '';
      const input = document.querySelector('.pic-row input[type=file]');
      const dt = new DataTransfer(); for (let i = 0; i < 30; i++) dt.items.add(new File([new Uint8Array(100 + i)], 'extra' + i + '.png', { type: 'image/png', lastModified: 1000 + i }));
      input.files = dt.files; input.dispatchEvent(new Event('change')); await sleep(400);
      return { head, count: document.querySelectorAll('.pic').length, headAfter: document.querySelector('.pic-head .muted')?.textContent, notice: document.querySelector('.callout.warn')?.innerText || '' };`);
    ok(!/Up to/.test(r.headAfter || '') && r.count >= 30, 'pictures: more than 20 pictures can be added, and the page does not say "Up to 20"', r);
    await p.close();
    const q = await chrome.page();
    await q.goto(`${web.url}&ocrdemo=choose&oldocr=1`); await sleep(1200);
    const o = await q.eval(`${SLEEP}
      const input = document.querySelector('.pic-row input[type=file]');
      const dt = new DataTransfer(); for (let i = 0; i < 30; i++) dt.items.add(new File([new Uint8Array(100 + i)], 'extra' + i + '.png', { type: 'image/png', lastModified: 1000 + i }));
      input.files = dt.files; input.dispatchEvent(new Event('change')); await sleep(400);
      return { count: document.querySelectorAll('.pic').length, head: document.querySelector('.pic-head .muted')?.textContent, notice: document.querySelector('.callout.warn')?.innerText || '' };`);
    ok(o.count === 20 && /Up to 20\./.test(o.head || '') && /Only 20 pictures fit/.test(o.notice), 'pictures: a server that names 20 files is believed (an old server)', o);
    await q.close();
  }
} finally { await chrome.close(); web.close(); }

console.log(`${bad ? 'FAILED' : 'ok'}: ${count} upload checks${bad ? `, ${bad} failed` : ''}`);
process.exit(bad ? 1 : 0);
