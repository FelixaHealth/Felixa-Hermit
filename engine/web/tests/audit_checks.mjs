// Checks for the fixes after the audit (check.mjs runs these). They need no browser:
//   - js/forget.js: what the page lets go of on the server (the run AND the upload) when the person deletes, starts over, uses a different chat or leaves,
//     what is kept in sessionStorage (ids only), and when a page that died is cleaned up. fetch, sessionStorage and the Web Locks are small stand-ins here.
//   - the words: one name for the engine that has no AI, "context" and not "chat type", strength and not level, what the line under a message is, what each step says.
// The page itself is tried in a real Chrome with tests/audit_ui.mjs (the fake backend) and tests/audit_live.mjs (a real server).
export async function auditChecks({ need, read }) {
  // the file without its comments (a comment that starts a line, or follows code after a space; a /* inside a string such as image/* is not a comment)
  const code = (f) => read(f).replace(/^\s*\/\/.*$/gm, '').replace(/^\s*\/\*[\s\S]*?\*\//gm, '').replace(/\s\/\/ .*$/gm, '');
  const js = ['app', 'steps', 'results', 'chat', 'review', 'review_core', 'review_admin', 'patterns', 'lens', 'errors', 'live', 'ui', 'mock', 'state'].map((n) => [`js/${n}.js`, code(`js/${n}.js`)]);

  /* ---------- forget.js, with small stand-ins for the network and the browser storage ---------- */
  const was = { fetch: globalThis.fetch, ss: globalThis.sessionStorage, nav: Object.getOwnPropertyDescriptor(globalThis, 'navigator') };
  const calls = [], store = new Map();
  let reply = () => ({ ok: true, status: 200, body: '{"ok":true}' });
  globalThis.fetch = async (url, init = {}) => { calls.push(`${init.method} ${url}${init.keepalive ? ' keepalive' : ''}`); const r = reply(url, init); if (r instanceof Error) throw r; return { ok: r.ok, status: r.status, text: async () => r.body }; };
  globalThis.sessionStorage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => { store.set(k, String(v)); }, removeItem: (k) => { store.delete(k); } };
  const setLocks = (locks) => Object.defineProperty(globalThis, 'navigator', { value: { locks }, configurable: true, writable: true });
  setLocks(undefined);
  try {
    const F = await import('../js/forget.js');
    const { S, defaults } = await import('../js/state.js');
    const fresh = () => { Object.assign(S, defaults()); calls.length = 0; store.clear(); };
    const wait = () => new Promise((r) => setTimeout(r, 5));

    // the ids the page holds: the id of a finished run is S.jobId (S.job is null once a run has ended), the id of a run that goes on is in both
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; S.job = null;
    need(F.idsOf().job === 'job-5678' && F.idsOf().upload === 'up-1234', 'forget: the id of a finished run is read from S.jobId, not from S.job (which is null after a run)');
    S.jobId = null; S.job = { token: {}, id: 'job-run1' };
    need(F.idsOf().job === 'job-run1', 'forget: the id of a run that goes on is read from S.job');
    S.jobId = '../etc'; S.job = null; S.upload = { upload_id: 'a b' };
    need(F.idsOf().job === null && F.idsOf().upload === null && F.okId('Zx9_-abc') && !F.okId('') && !F.okId('a/b') && !F.okId(5), 'forget: an id that is not a plain token is never used in an address');

    // what to ask the server when the page goes away
    need(F.leavePlan({ job: 'job-5678', upload: 'up-1234' }, true).length === 0, 'forget: a page that only goes into the back/forward cache (persisted) lets go of nothing');
    need(JSON.stringify(F.leavePlan({ job: 'job-5678', upload: 'up-1234' }, false)) === JSON.stringify([{ kind: 'job', id: 'job-5678' }, { kind: 'upload', id: 'up-1234' }]), 'forget: a page that really goes away lets go of the run and the upload');
    need(F.leavePlan({ job: null, upload: null }, false).length === 0 && F.leavePlan({ job: 'job-5678', upload: null }, false).length === 1, 'forget: nothing is asked for what the page does not hold');

    // "Use a different chat" (and an upload that is replaced): the run and the upload go, on the server too; the setup stays
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; S.result = { stage: 'final' }; S.sensitivity = 'careful'; S.chat.messages = [{ role: 'assistant', text: 'about the old chat' }]; S.chat.sugg = { list: ['x'] };
    const e0 = F.epochNow();
    const ok1 = await F.letGoOfChat();
    need(ok1 === true && calls.includes('DELETE /api/jobs/job-5678') && calls.includes('DELETE /api/uploads/up-1234'), 'forget: "Use a different chat" deletes the finished run AND the upload on the server', calls);
    need(S.upload === null && S.jobId === null && S.job === null && S.result === null && S.running === false && S.chat.messages.length === 0 && S.chat.sugg === null && S.sensitivity === 'careful', 'forget: the page forgets the run, the results and the talk about them, and keeps the setup');
    need(F.epochNow() === e0 + 1, 'forget: the chat counts the time the run was let go of (an answer that was on its way is not shown after it)');

    // Delete my upload and Start over: everything, but a cloud key held for the session stays held
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; S.result = { stage: 'final' }; S.keyHeld = true; S.sensitivity = 'careful'; S.visited.add('engine');
    S.options = { engines: [{ key: 'rules', available: true }], sensitivities: [], contexts: [] };
    const ok2 = await F.letGoOfAll();
    need(ok2 === true && calls.includes('DELETE /api/jobs/job-5678') && calls.includes('DELETE /api/uploads/up-1234'), 'forget: "Delete my upload" and "Start over" delete the run AND the upload on the server');
    need(S.upload === null && S.result === null && S.jobId === null && S.sensitivity === 'balanced' && S.keyHeld === true && S.visited.size === 0, 'forget: Start over clears the whole setup, and keeps the cloud key that the person set for this session');

    // a run that goes on is stopped (the server cancels it when the job is deleted)
    fresh(); S.upload = { upload_id: 'up-1234' }; S.running = true; S.job = { token: {}, id: 'job-run1' }; S.jobId = 'job-run1';
    await F.letGoOfChat();
    need(calls.includes('DELETE /api/jobs/job-run1') && S.running === false && S.job === null, 'forget: a run that goes on is stopped');

    // the server cannot be reached: the answer says so; an upload that is gone already (404) counts as let go of
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678';
    reply = () => new Error('down');
    need(await F.dropBoth({ job: 'job-5678', upload: 'up-1234' }) === false, 'forget: when the server cannot be reached the answer is false (the page says the server forgets within an hour)');
    reply = () => ({ ok: false, status: 404, body: '{"code":"job_not_found","message":"gone"}' });
    need(await F.dropBoth({ job: 'job-5678', upload: 'up-1234' }) === true, 'forget: a run or upload that is gone already is as good as deleted');
    reply = () => ({ ok: true, status: 200, body: '{"ok":true}' });
    calls.length = 0;
    need(await F.dropBoth({ job: null, upload: null }) === true && calls.length === 0, 'forget: nothing to delete is fine, and nothing is asked');

    // the page goes away (pagehide)
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678';
    F.onPageHide({ persisted: true }); await wait();
    need(calls.length === 0, 'pagehide: a page that is kept in the back/forward cache deletes nothing');
    F.onPageHide({ persisted: false }); await wait();
    need(calls.length === 2 && calls.every((c) => /keepalive$/.test(c)) && calls.includes('DELETE /api/jobs/job-5678 keepalive') && calls.includes('DELETE /api/uploads/up-1234 keepalive'), 'pagehide: a page that really goes away deletes the run and the upload, with keepalive so the calls finish while the page closes', calls);

    // sessionStorage holds the two ids and the name of the page, never any text
    fresh(); S.upload = { upload_id: 'up-1234', filename: 'private-name.txt', preview: [{ text: 'a secret message' }] }; S.jobId = 'job-5678'; S.result = { flags: [{ evidence: [{ text: 'a secret quote' }] }] };
    F.noteHeld();
    const rec = JSON.parse(store.get('ptb-held'));
    need(rec.job === 'job-5678' && rec.upload === 'up-1234' && typeof rec.page === 'string' && Object.keys(rec).sort().join() === 'job,page,upload' && !/secret|private-name/.test(store.get('ptb-held')), 'storage: sessionStorage holds the two ids and the name of the page, and no text');
    S.upload = null; S.jobId = null; F.noteHeld();
    need(!store.has('ptb-held'), 'storage: when the page holds nothing, nothing is kept');

    // a page that died without saying goodbye: the next page of the tab lets go of what it held, unless the page that wrote the ids is still alive (a copy of the tab)
    const dead = JSON.stringify({ page: 'deadpage1', job: 'job-old11', upload: 'up-old11' });
    fresh(); store.set('ptb-held', dead); setLocks(undefined);
    need(await F.cleanStale() === false && calls.length === 0 && store.has('ptb-held'), 'stale: without the Web Locks it cannot be told whether the writer is alive, so nothing is deleted');
    fresh(); store.set('ptb-held', dead); setLocks({ query: async () => ({ held: [{ name: 'ptb-page-deadpage1' }], pending: [] }) });
    need(await F.cleanStale() === false && calls.length === 0 && store.has('ptb-held'), 'stale: the page that wrote the ids is alive (a copy of the tab), so nothing is deleted');
    fresh(); store.set('ptb-held', dead); setLocks({ query: async () => ({ held: [{ name: 'something-else' }], pending: [] }) });
    need(await F.cleanStale() === true, 'stale: the page that wrote the ids is gone: the answer says there was a chat');
    await wait();
    need(calls.length === 2 && calls.includes('DELETE /api/jobs/job-old11') && calls.includes('DELETE /api/uploads/up-old11') && !store.has('ptb-held'), 'stale: the run and the upload of the page that died are deleted, and the note is taken away', calls);
    fresh(); store.set('ptb-held', JSON.stringify({ page: 'x', job: '../../x', upload: null })); setLocks({ query: async () => ({ held: [], pending: [] }) });
    need(await F.cleanStale() === false && calls.length === 0 && !store.has('ptb-held'), 'stale: a note with an id that is not a plain token is thrown away and nothing is asked');
    fresh(); store.set('ptb-held', 'not json'); setLocks({ query: async () => ({ held: [], pending: [] }) });
    need(await F.cleanStale() === false && calls.length === 0, 'stale: a damaged note does no harm');
  } finally {
    globalThis.fetch = was.fetch;
    if (was.ss === undefined) delete globalThis.sessionStorage; else globalThis.sessionStorage = was.ss;
    if (was.nav) Object.defineProperty(globalThis, 'navigator', was.nav); else delete globalThis.navigator;
    const { S, defaults } = await import('../js/state.js'); Object.assign(S, defaults());
  }

  /* ---------- the page uses it ---------- */
  const app = code('js/app.js'), steps = code('js/steps.js'), chat = code('js/chat.js');
  need(/addEventListener\('pagehide', onPageHide\)/.test(app) && /letGoOfAll\(\)/.test(app) && /letGoOfChat\(\)/.test(app) && /cleanStale\(\)/.test(app), 'page: app.js lets go of the run and the upload on Delete, Start over, Use a different chat and when the page goes away');
  need(!/S\.job\?\.id/.test(app.slice(app.indexOf('async function forgetUpload') - 1, app.indexOf('function refreshChat'))), 'page: Delete my upload does not read the run from S.job (it is null once a run has ended)');
  need(/adoptUpload\(idsOf\(\)\.upload\)/.test(steps) && /keepOnly\(idsOf\(\)\.upload\)/.test(steps) && /dropJob\(run\)/.test(steps) && !/api\.deleteUpload\(/.test(steps), 'page: an upload that replaces another lets go of the earlier upload (and every other one this page was given) and its run');
  need(/const earlier = idsOf\(\)\.job/.test(steps) && /beginRun\(earlier\)/.test(steps) && /if \(S\.result\) park\(\); else if \(earlierJob\) dropJob\(earlierJob\)/.test(read('js/kept.js')), 'page: Run again parks the results of the run before as an earlier result (kept.js), and lets go of a run that failed');
  need(/dropJob\(job_id\)/.test(steps), 'page: a run that was only being started when the person left does not keep running');
  need(/Add the chat again/.test(steps) && /ctx\.addChatAgain\(\)/.test(steps) && /endRun\(\)/.test(steps), 'page: a lost upload offers "Add the chat again", and Back to review ends the run first');
  need(/epochNow\(\)/.test(chat), 'page: Ask Felixa does not show an answer that arrives after the chat was let go of');
  need(!/not kept after a reload/.test(steps) && !/Hi, welcome to Pre-Toxic/.test(steps), 'page: the Upload step has no note about a reload and no welcome banner (owner request 2026-11-09)');
  need(/sessionStorage/.test(read('js/forget.js')) && !/sessionStorage|localStorage/.test(code('js/steps.js') + code('js/results.js') + code('js/chat.js')), 'storage: only forget.js uses sessionStorage, and only for two ids');

  /* ---------- the words ---------- */
  const wording = await import('../js/wording.js');
  need(wording.STRENGTH_NAMES.join() === 'Low,Mild,Moderate,High,Very high', 'words: one set of five strength names');
  need(wording.cueParts('Uses guilt to win a yes: a real friend would, if you cared.').label === 'What this kind of wording looks like: ' && wording.cueParts('Uses guilt to win a yes: a real friend would, if you cared.').text.startsWith('Uses guilt'), 'words: the line under a message says it describes the kind of wording');
  need(wording.cueParts('part of the pattern').label === '' && wording.cueParts('Part of the pattern.').text === 'This message is part of the pattern.' && wording.cueParts('') === null && wording.cueParts(null) === null, 'words: "part of the pattern" is not called wording');
  for (const [f, c] of js) {
    need(!/Words that stood out/.test(c), `words: ${f} does not say "Words that stood out" (the line is a description, not words from the message)`);
    need(!/Rules only/.test(c), `words: ${f} calls the engine with no AI "Word rules (no AI)", one name`);
    need(!/chat type/i.test(c), `words: ${f} says "context", the name of the step, and not "chat type"`);
    need(!/\bat level \$\{|, level \$\{|Level \$\{l\}/.test(c), `words: ${f} does not call the 1 to 5 strength a level (Level is only the meter)`);
  }
  need(!/Rules only|chat type|Words that stood out/.test(read('mock/options.json') + read('mock/result.json')), 'words: the mock data uses the same names');
  need(JSON.parse(read('mock/options.json')).engines.find((e) => e.key === 'rules').label === 'Word rules (no AI)' && JSON.parse(read('mock/options.json')).engines.find((e) => e.key === 'ollama').label === 'Felixa PTB engine', 'words: the mock engines have the names of the real server');
  need(/A made-up work chat\./.test(steps) && !/\b40 messages\b/.test(steps), 'words: the sample button does not name a number of messages (the sample has 39)');
  need(!/does not mean it is fine/.test(steps) && !/Felixa PTB detects Behavioural Patterns/.test(steps), 'words: the Upload step has no welcome banner (owner request 2026-11-09) and no language note');
  need(!/AI.{0,40}English|English.{0,40}\bAI\b/.test(steps.replace(/Word rules \(no AI\) read English wording/, '')), 'words: nothing is claimed about how the AI engines read other languages (it was not tested)');
  need(/Areas are notes in your results\. They do not change what Felixa finds\./.test(steps) && !/This helps Felixa pick what to look for/.test(steps), 'words: the Context step says the areas are notes and do not change what Felixa finds');
  need(/The context changes what is listed first\. It also sets how much banter Felixa lets pass when it reads escalation\./.test(steps) && !/not what Felixa finds\./.test(steps.match(/context: \{ label: 'Context'[^\n]*/)?.[0] || ''), 'words: the Context step says what the context does (it changes the order and sets the banter level, and says nothing more than that)');
  need(/This chat has no dates'/.test(steps) && !/no dates or times/.test(steps), 'words: a chat with times but no dates is not called "no dates or times"');
  need(/Your upload is gone|PTB forgets a chat after 60 minutes/.test(read('js/errors.js')), 'words: the lost upload says when PTB forgets a chat');
}
