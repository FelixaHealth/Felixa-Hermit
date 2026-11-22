// Checks for free navigation (check.mjs runs these). They need no browser:
//   - js/kept.js: the earlier results of a chat (parked when the next run starts, at most five, swapped in when no run is going on, read only while one is), what a result was made with, its tab label, and until when Felixa can answer about it
//   - js/forget.js: the earlier results go with the chat, on the server too, and with the page when it really goes away; the note in sessionStorage lists them
//   - js/empathy_hook.js: the two calls to the Empathy window, through window.PTB_EMPATHY
//   - the wiring in the page files: nothing asks and nothing stops, every step can be reached, Next is off in two places only, the layers of Review never trap, the style sheet
// The page itself is tried in a real Chrome with tests/nav_ui.mjs (the fake backend, which now keeps one job for each run).
export async function navChecks({ need, read, root }) {
  const code = (f) => read(f).replace(/^\s*\/\/.*$/gm, '').replace(/^\s*\/\*[\s\S]*?\*\//gm, '').replace(/\s\/\/ .*$/gm, '');

  /* ---------- kept.js and forget.js, with small stand-ins for the network and the browser storage ---------- */
  const was = { fetch: globalThis.fetch, ss: globalThis.sessionStorage, nav: Object.getOwnPropertyDescriptor(globalThis, 'navigator') };
  const calls = [], store = new Map();
  globalThis.fetch = async (url, init = {}) => { calls.push(`${init.method} ${url}`); return { ok: true, status: 200, text: async () => '{"ok":true}' }; };
  globalThis.sessionStorage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => { store.set(k, String(v)); }, removeItem: (k) => { store.delete(k); } };
  Object.defineProperty(globalThis, 'navigator', { value: { locks: undefined }, configurable: true, writable: true });
  try {
    const K = await import('../js/kept.js');
    const F = await import('../js/forget.js');
    const { S, defaults } = await import('../js/state.js');
    const fresh = () => { Object.assign(S, defaults()); calls.length = 0; store.clear(); F._testing.reset(); };
    const wait = () => new Promise((r) => setTimeout(r, 5));
    const B = Date.now() - 600000;                                       // a result finished ten minutes ago (the times below count from it)
    const mw = (engine, at, sig = engine) => ({ at, key: 'x', engine, depth: 'Screening', context: 'General', focus: 'All categories', timeframe: 'Whole chat', volume: 'All messages', sig });
    // a finished result of the chat, as the page holds it after a run
    const finish = (id, engine, n) => { const at = B + n; S.result = { stage: 'final', mark: id }; S.jobId = id; S.madeWith = mw(engine, at); S.finishedAt = at + 5000; S.partialNote = null; S.change = null; };

    need(K.KEEP_MAX === 5 && K.NOW === 'now' && K.FORGET_MS === 3600000, 'kept: five earlier results at most, and the server forgets a finished run after 60 minutes');

    // the label of a tab and "made with" are made from the run's own facts
    const t0 = new Date(2026, 10, 3, 14, 2).getTime();
    need(K.tabLabel(mw('Claude Sonnet 5.5', t0)) === 'Claude Sonnet 5.5, Screening, 14:02', 'kept: the tab says the engine, the depth and the time of the run', K.tabLabel(mw('Claude Sonnet 5.5', t0)));
    need(K.tabLabel({ at: t0, engine: 'Word rules (no AI)', depth: '' }) === 'Word rules (no AI), 14:02' && K.tabLabel(null) === 'Earlier results', 'kept: a run with no depth has none in its tab, and a result with no facts has a plain name');
    need(K.hhmm(new Date(2026, 10, 3, 9, 5).getTime()) === '09:05', 'kept: the time has two digits for the hour and the minute');
    const body = { upload_id: 'up-1', sensitivity: 'careful', timeframe: { mode: 'all' }, engine: { key: 'rules' }, context: { key: 'general', areas: [] } };
    need(K.sigOf(body) === K.sigOf({ ...body, sensitivity: 'balanced', upload_id: 'up-2' }), 'kept: the level of the meter and the upload are not choices of a run (moving the meter is not "your choices changed")');
    need(K.sigOf(body) !== K.sigOf({ ...body, engine: { key: 'ollama' } }) && K.sigOf(body) !== K.sigOf({ ...body, timeframe: { mode: 'last_days', days: 3 } }), 'kept: another engine or another time frame is a different set of choices');
    need(K.choicesChanged({ sig: 'a' }, 'b') && !K.choicesChanged({ sig: 'a' }, 'a') && !K.choicesChanged(null, 'b') && !K.choicesChanged({ sig: 'a' }, ''), 'kept: "your choices changed" needs both sides');
    const made = K.madeWithOf({ context: { v: 'Workplace' }, focus: { v: 'All categories' }, timeframe: { v: 'Whole chat' }, volume: { v: 'All messages' } }, { ...body, engine: { key: 'claude_cli' } }, { eng: { label: 'Claude' }, model: { label: 'Haiku 5.5 (fast, default)' }, mode: { key: 'in_depth' } }, t0);
    need(made.engine === 'Claude Haiku 5.5' && made.depth === 'In-depth' && made.context === 'Workplace' && made.timeframe === 'Whole chat' && made.at === t0 && made.sig === K.sigOf({ ...body, engine: { key: 'claude_cli' } }), 'kept: made-with takes the engine and model (without the words in brackets), the depth, the context, the focus, the time frame and the volume', made);
    need(K.madeWithOf({}, { engine: { key: 'rules' } }, {}, t0).engine === 'Word rules' && K.madeWithOf({}, { engine: { key: 'rules' } }, {}, t0).depth === '', 'kept: with Word rules there is no depth');
    need(K.answerUntil({ jobId: 'job-a1b2', finishedAt: t0 }) === '15:02' && K.answerUntil({ jobId: null, finishedAt: t0 }) === null && K.answerUntil({ jobId: 'job-a1b2' }) === null && K.answerUntil(null) === null, 'kept: Felixa can answer about a finished run for 60 minutes; with no run on the server, or one that has not finished, there is no such time');

    // parking: the newest result goes in front of the earlier ones when the next run starts
    fresh(); S.upload = { upload_id: 'up-1234' };
    finish('job-aaaa1', 'A', 1000);
    K.beginRun(S.jobId);
    S.result = null; S.jobId = null;
    need(S.kept.length === 1 && S.kept[0].jobId === 'job-aaaa1' && S.kept[0].id === 'job-aaaa1' && S.kept[0].result.mark === 'job-aaaa1' && S.kept[0].madeWith.engine === 'A' && S.kept[0].finishedAt === B + 6000, 'kept: the result of the run before is parked with its job, what it was made with and when it finished');
    need(!calls.some((c) => c.startsWith('DELETE')), 'kept: a parked result is not let go of on the server', calls);
    finish('job-bbbb2', 'B', 2000); K.beginRun(S.jobId); S.result = null; S.jobId = null;
    need(S.kept.map((k) => k.jobId).join() === 'job-bbbb2,job-aaaa1', 'kept: newest first');
    // no result, but a run that failed: nothing is parked, the run is let go of
    fresh(); S.upload = { upload_id: 'up-1234' };
    K.beginRun('job-fail1'); await wait();
    need(S.kept.length === 0 && calls.includes('DELETE /api/jobs/job-fail1'), 'kept: a run that failed and has no results is let go of, not parked', calls);
    // a result with no job (the run was stopped: the server forgot it) is parked too, with an id of its own
    fresh(); S.upload = { upload_id: 'up-1234' }; S.result = { stage: 'rules', mark: 's' }; S.jobId = null; S.madeWith = mw('S', B + 1000);
    K.beginRun(null);
    need(S.kept.length === 1 && S.kept[0].jobId === null && /^r/.test(S.kept[0].id), 'kept: a stopped run still gives an earlier result to look at');

    // at most five: the oldest goes, and the server lets go of its run
    fresh(); S.upload = { upload_id: 'up-1234' };
    for (let i = 1; i <= 7; i++) { finish(`job-run${i}xx`, `E${i}`, i * 1000); K.beginRun(S.jobId); S.result = null; S.jobId = null; }
    await wait();
    need(S.kept.length === 5 && S.kept[0].jobId === 'job-run7xx' && S.kept[4].jobId === 'job-run3xx', 'kept: five earlier results at most, the newest five', S.kept.map((k) => k.jobId));
    need(calls.includes('DELETE /api/jobs/job-run1xx') && calls.includes('DELETE /api/jobs/job-run2xx') && calls.length === 2, 'kept: the two oldest were let go of on the server, and nothing else', calls);

    // swapping: with no run going on, an earlier result becomes the newest and the newest takes its place in the list
    fresh(); S.upload = { upload_id: 'up-1234' };
    finish('job-old001', 'OLD', 1000); K.beginRun(S.jobId); S.result = null; S.jobId = null;
    finish('job-new002', 'NEW', 9000); S.unseen = true; S.chat.messages = [{ role: 'user', text: 'hello' }]; const e0 = F.epochNow();
    need(K.promote('job-old001') === true && S.result.mark === 'job-old001' && S.jobId === 'job-old001' && S.madeWith.engine === 'OLD' && S.finishedAt === B + 6000, 'kept: an earlier result becomes the newest one when no run is going on');
    need(S.kept.length === 1 && S.kept[0].jobId === 'job-new002' && S.kept[0].unseen === true && S.unseen === false, 'kept: the result that was the newest takes its place in the list, and keeps its "New" if it was not looked at');
    need(S.chat.messages.length === 0 && F.epochNow() === e0 + 1, 'kept: the talk with Ask Felixa starts again for the result that is shown');
    need(K.promote('nope') === false, 'kept: a result that is not there cannot be shown');
    // a run is going on: no swapping, the earlier result is only looked at
    S.running = true; S.job = { token: {}, id: 'job-live03', error: null };
    need(K.liveRun() && K.promote('job-new002') === false && S.result.mark === 'job-old001', 'kept: while a run is going on an earlier result cannot be swapped in');
    S.view = 'job-new002';
    need(K.shownKept().result.mark === 'job-new002' && K.shownTarget().jobId === 'job-new002' && K.shownTarget().readOnly === true && K.shownTarget().running === false, 'kept: an earlier result that is looked at is what Ask Felixa talks about, and it is not "still reading"');
    K.resolveView();
    need(S.view === 'job-new002', 'kept: while a run is going on the earlier result stays shown read only');
    S.running = false; S.job = null;
    K.resolveView();
    need(S.view === null && S.result.mark === 'job-new002' && S.kept.some((k) => k.jobId === 'job-old001'), 'kept: when the run is over the result that was looked at becomes the newest one');
    // a run that failed with no result: the latest earlier result takes its place
    fresh(); S.upload = { upload_id: 'up-1234' };
    finish('job-old001', 'OLD', 1000); K.beginRun(S.jobId); S.result = null; S.jobId = null; S.running = true; S.job = { token: {}, id: 'x1', error: { title: 'x' } };
    K.resolveView();
    need(S.result === null, 'kept: a failed run is still "going on" for the page (its error is on the Review step), so nothing is swapped');
    S.running = false; S.job = null; K.resolveView();
    need(S.result && S.result.mark === 'job-old001' && S.kept.length === 0, 'kept: with no run and no newest result, the latest earlier one is the newest');
    need(K.hasResults() === true, 'kept: there is something to lose when there is a result');
    fresh(); need(K.hasResults() === false && K.liveRun() === false, 'kept: nothing to lose with no run and no result');
    S.running = true; S.job = { token: {}, id: null, error: null };
    need(K.liveRun() === true && K.hasResults() === true, 'kept: a run that is still starting (no id yet) counts as going on');

    // forgetting: 60 minutes after it finished, and when the server says 404
    fresh(); S.upload = { upload_id: 'up-1234' };
    const t1 = 1_000_000;
    S.kept = [{ id: 'job-aaaa1', jobId: 'job-aaaa1', result: {}, finishedAt: t1 }, { id: 'job-bbbb2', jobId: 'job-bbbb2', result: {}, finishedAt: t1 + 1800000 }, { id: 'r9', jobId: null, result: {}, finishedAt: t1 }];
    need(K.sweep(t1 + 3600000) === 0 && K.sweep(t1 + 3600001) === 1 && S.kept.map((k) => k.id).join() === 'job-bbbb2,r9', 'kept: an earlier result is forgotten 60 minutes after it finished (one with no run on the server is not timed)');
    S.view = 'job-bbbb2';
    need(K.forgetKept('job-bbbb2') === true && S.view === null && S.kept.length === 1 && K.forgetKept('job-bbbb2') === false, 'kept: a 404 takes the tab away, and the view with it');

    // the way out: Run presses a fresh start
    fresh(); S.upload = { upload_id: 'up-1234' }; finish('job-aaaa1', 'A', 1000); S.view = 'job-zzzz'; S.unseen = true;
    K.beginRun(S.jobId);
    need(S.view === null && S.unseen === false && S.finishedAt === null, 'kept: a new run clears what was looked at and the "new" mark');

    /* ---------- forget.js ---------- */
    need(JSON.stringify(F.leavePlan({ job: 'job-5678', jobs: ['job-aaaa1', 'job-bbbb2'], upload: 'up-1234' }, false)) === JSON.stringify([{ kind: 'job', id: 'job-5678' }, { kind: 'job', id: 'job-aaaa1' }, { kind: 'job', id: 'job-bbbb2' }, { kind: 'upload', id: 'up-1234' }]), 'forget: a page that really goes away lets go of the earlier results too');
    need(F.leavePlan({ job: 'job-5678', jobs: ['job-aaaa1'], upload: 'up-1234' }, true).length === 0 && JSON.stringify(F.leavePlan({ job: 'job-5678', jobs: ['job-aaaa1'] }, true, true)) === JSON.stringify([{ kind: 'job', id: 'job-5678' }]), 'forget: a page that is only put aside keeps the earlier results, and stops only the run that is going on');
    need(F.leavePlan({ job: null, jobs: ['../x', 'job-aaaa1'], upload: null }, false).length === 1, 'forget: an id that is not a plain token is never asked for');
    need(F.leavePlan({ job: 'job-5678', upload: 'up-1234' }, false).length === 2, 'forget: with no earlier results the plan is what it was');

    fresh(); S.upload = { upload_id: 'up-1234' }; S.kept = [{ id: 'job-aaaa1', jobId: 'job-aaaa1' }, { id: 'job-bbbb2', jobId: 'job-bbbb2' }, { id: 'r9', jobId: null }];
    need(F.keptIds().join() === 'job-aaaa1,job-bbbb2', 'forget: the ids of the earlier results (the ones that have a run)');
    F.noteHeld();
    const rec = JSON.parse(store.get('ptb-held'));
    need(rec.jobs.join() === 'job-aaaa1,job-bbbb2' && rec.upload === 'up-1234' && rec.job === null && Object.keys(rec).sort().join() === 'job,jobs,page,upload', 'storage: the note lists the earlier results (ids only)');
    S.jobId = 'job-5678'; F.noteHeld();
    need(JSON.parse(store.get('ptb-held')).job === 'job-5678', 'storage: the newest run keeps its own place in the note');
    S.kept = []; S.upload = null; S.jobId = null; F.noteHeld();
    need(!store.has('ptb-held'), 'storage: nothing held, no note');

    // the page died with earlier results: the next page of the tab lets go of them too
    fresh(); store.set('ptb-held', JSON.stringify({ page: 'deadpage1', job: 'job-old11', upload: 'up-old11', jobs: ['job-ear11', 'job-ear22', '../bad'] }));
    Object.defineProperty(globalThis, 'navigator', { value: { locks: { query: async () => ({ held: [], pending: [] }) } }, configurable: true, writable: true });
    need(await F.cleanStale() === true, 'stale: a note with earlier results is read');
    await wait(); await wait();
    need(['job-old11', 'job-ear11', 'job-ear22'].every((j) => calls.includes(`DELETE /api/jobs/${j}`)) && calls.includes('DELETE /api/uploads/up-old11') && !calls.some((c) => /bad/.test(c)), 'stale: the earlier results of the page that died are let go of, and an id that is not a plain token is thrown away', calls);
    Object.defineProperty(globalThis, 'navigator', { value: { locks: undefined }, configurable: true, writable: true });

    // "Use a different chat", "Delete my upload", "Start over": the earlier results go too, on the server, and the answer covers them
    fresh(); S.upload = { upload_id: 'up-1234' }; S.jobId = 'job-5678'; S.result = { stage: 'final' }; S.view = 'job-aaaa1';
    S.kept = [{ id: 'job-aaaa1', jobId: 'job-aaaa1', result: {} }, { id: 'job-bbbb2', jobId: 'job-bbbb2', result: {} }]; S.madeWith = {}; S.unseen = true;
    const ok1 = await F.letGoOfChat();
    need(ok1 === true && ['job-5678', 'job-aaaa1', 'job-bbbb2'].every((j) => calls.includes(`DELETE /api/jobs/${j}`)) && calls.includes('DELETE /api/uploads/up-1234'), 'forget: "Use a different chat" lets go of the earlier results too, on the server', calls);
    need(S.kept.length === 0 && S.view === null && S.madeWith === null && S.unseen === false && S.result === null && S.upload === null, 'forget: the page forgets the earlier results with the chat');
    fresh(); S.upload = { upload_id: 'up-1234' }; S.kept = [{ id: 'job-aaaa1', jobId: 'job-aaaa1', result: {} }];
    S.options = { engines: [{ key: 'rules', available: true }], sensitivities: [], contexts: [] };
    const ok2 = await F.letGoOfAll();
    need(ok2 === true && calls.includes('DELETE /api/jobs/job-aaaa1') && S.kept.length === 0, 'forget: "Delete my upload" and "Start over" let go of the earlier results too');
    fresh(); S.upload = { upload_id: 'up-1234' }; S.kept = [{ id: 'job-aaaa1', jobId: 'job-aaaa1', result: {} }];
    F.onPageHide({ persisted: true }); await wait();
    need(calls.length === 0, 'pagehide: a page that is put aside keeps the earlier results');
    F.onPageHide({ persisted: false }); await wait();
    need(calls.some((c) => /DELETE \/api\/jobs\/job-aaaa1/.test(c)), 'pagehide: a page that really goes away lets go of the earlier results', calls);

    /* ---------- empathy_hook.js: the two calls to the Empathy window ---------- */
    const H = await import('../js/empathy_hook.js');
    const hadDoc = Object.getOwnPropertyDescriptor(globalThis, 'document');
    const log = [];
    globalThis.PTB_EMPATHY = { refresh: (...a) => log.push(['refresh', ...a]), close: (...a) => log.push(['close', ...a]) };
    H.empathyRefresh({ r: 1 }, true); H.empathyClose();
    need(log.length === 0, 'empathy: with no page (node) nothing is called');
    globalThis.document = {};
    H.empathyRefresh({ r: 1 }, true); H.empathyRefresh({ r: 2 }); H.empathyClose();
    need(JSON.stringify(log) === JSON.stringify([['refresh', { r: 1 }, true], ['refresh', { r: 2 }, false], ['close', false]]), 'empathy: the result changed is told to window.PTB_EMPATHY.refresh(result, partial), and the result gone to .close(false)', log);
    delete globalThis.PTB_EMPATHY;
    if (hadDoc) Object.defineProperty(globalThis, 'document', hadDoc); else delete globalThis.document;
  } finally {
    globalThis.fetch = was.fetch;
    if (was.ss === undefined) delete globalThis.sessionStorage; else globalThis.sessionStorage = was.ss;
    if (was.nav) Object.defineProperty(globalThis, 'navigator', was.nav); else delete globalThis.navigator;
    const { S, defaults } = await import('../js/state.js'); Object.assign(S, defaults());
  }

  /* ---------- the wiring ---------- */
  const app = code('js/app.js'), steps = code('js/steps.js'), results = code('js/results.js'), chat = code('js/chat.js'), kit = code('js/review_kit.js'), review = code('js/review.js'), admin = code('js/review_admin.js');
  const run = code('js/nav_run.js'), nres = code('js/nav_results.js'), mock = code('js/mock.js'), forget = code('js/forget.js'), patterns = code('js/patterns.js');

  // nothing asks and nothing stops
  need(!/askToLeave/.test(app) && !/Stop the AI\?/.test(app) && !/Stop the AI and leave/.test(app + steps + run + nres), 'nav: no "Stop the AI?" question is left in the page');
  { const go = /function go\(id, \{[^}]*\} = \{\}\) \{([\s\S]*?)\n\}\n/.exec(app)?.[1] || '';
    need(go.length > 300 && !/dropJob|stopAi|endRun|S\.running = false|confirmDialog/.test(go), 'nav: go() asks nothing and stops nothing (a run goes on while any other step is shown)'); }
  need(/addEventListener\('pagehide', onPageHide\)/.test(app) && /persisted && run/.test(forget) && /left = true/.test(forget), 'nav: going to another website still stops the run (pagehide)');
  need(/function reachable\(\) \{ return true; \}/.test(app) && /\['review'\]\.includes\(id\)\) return needsChat\(id\)/.test(app), 'nav: every step, Results too, can be opened at any time (owner request 2026-11-04); with no chat, Review says "Add a chat first."');
  need(!/disabled: !ok/.test(app) && /'aria-disabled': ok \? null : 'true'/.test(app) && /NO_CHAT/.test(app) && /title: ok \? null : NO_CHAT/.test(app), 'nav: a step that cannot be reached says why (aria-disabled, a title and a hidden sentence), and is not "disabled"');
  need(/if \(liveRun\(\)\) return;/.test(steps) && /beginRun\(earlier\)/.test(steps), 'nav: Run does nothing while a run is going on (one run at a time)');
  need(/case 'review': return S\.running \? viewRunning\(ctx, 'Check and run'\) : viewReview\(ctx\)/.test(app) && /case 'results': return viewResultsStep\(ctx\)/.test(app), 'nav: the Review step shows the run while it goes on (no Run button), and Results draws the progress, the results, or a note');
  // arrival never navigates
  { const q = /function showQuick\(ctx, R\) \{([\s\S]*?)\n\}\n/.exec(steps)?.[1] || '', f = /function finishRun\(ctx, R\) \{([\s\S]*?)\n\}\n/.exec(steps)?.[1] || '', fr = /function failRun\(ctx, err, partial\) \{([\s\S]*?)\n\}\n/.exec(steps)?.[1] || '';
    need(/S\.step === 'review'/.test(q) && /S\.step === 'results' && !S\.view/.test(q) && /arrived\(ctx/.test(q), 'nav: the quick results move the page only when the person is on Review or Results');
    need(/const here = S\.step === 'results' && !S\.view, onReview = S\.step === 'review'/.test(f) && /diffResults/.test(f) && /isPartial\(S\.result\) \? S\.result : null/.test(f) && /arrived\(ctx/.test(f), 'nav: the final results move the page only on Review or Results, and what changed is worked out on every step');
    need(/quickOk\(partial\)/.test(fr) && /ctx\.watching\(\)/.test(fr) && /arrived\(ctx/.test(fr), 'nav: a run that fails gives the quick results the server kept, and shows its error where the person is looking');
    need(/ctx\.watching\(\)\) announce\(st\)/.test(steps), 'nav: the stage names are read out only to someone who is looking at the run'); }
  need(/function repaint\(\)/.test(app) && /function watching\(\)/.test(app) && /S\.step === 'review' \|\| \(S\.step === 'results' && !S\.view\)/.test(app), 'nav: the main part is drawn again only when the run is being looked at (repaint, watching)');
  need(/empathyRefresh\(shownKept\(\) \? shownKept\(\)\.result : S\.result, !shownKept\(\) && liveRun\(\) && isPartial\(S\.result\)\)/.test(app) && /empathyRefresh\(shownKept\(\) \? shownKept\(\)\.result : S\.result, false\)/.test(app) && /empathyClose\(\)/.test(forget), 'nav: the Empathy window is told when the result changes (swap, stop) and when it goes (clearRun, letGoOfAll)');
  // Next
  need(/const HARD_GATE = new Set\(\['upload', 'review'\]\)/.test(app) && /!r\.ok && !r\.soft && HARD_GATE\.has\(S\.step\)/.test(app) && /nextBtn\.disabled = !r\.ok && !r\.soft && HARD_GATE\.has\(S\.step\)/.test(app), 'nav: Next is off only on Upload (no chat) and on Review (Run); everywhere else it stays on and the note says what is missing');
  need(/export function timeframeProblem\(\)/.test(steps) && /focusProblem\(\) \|\| minProblem\(\) \|\| engineProblem\(\) \|\| timeframeProblem\(\)/.test(steps) && /data-run-problems/.test(steps), 'nav: Run keeps its checks and adds the date range, and the Review step lists each problem with an Edit link');
  // the places that wipe results ask first
  need(/confirmReplace/.test(app) && /confirmReplace/.test(steps) && /This replaces your results/.test(run) && /if \(!hasResults\(\)\) return Promise\.resolve\(true\)/.test(run), 'nav: a new chat, "Use a different chat" and "Add the chat again" ask "This replaces your results" only when there is something to lose');
  need(/if \(await ctx\.useDifferentChat\(\)\) draw\(\)/.test(steps), 'nav: the Upload step is drawn again only when the person said yes');
  // the logo
  need(/function onLogo\(e\)/.test(app) && !/confirmDialog/.test(/function onLogo\(e\) \{([\s\S]*?)\n\}\n/.exec(app)?.[1] || 'confirmDialog'), 'nav: the logo asks nothing');
  // the layers of Review never trap
  need(/export const dialogOpen = \(\) => \{ try \{ return !!document\.querySelector\('dialog:modal'\)/.test(kit), 'nav: only a modal dialog switches off the keys of the Review (a window beside the page does not)');
  need(/lockPage\(true, \(\) => closeQueue\(\)\)/.test(review) && /lockPage\(true, \(\) => closeTeaching\(\)\)/.test(admin) && /layerNav\(\(o\) => closeQueue\(o\)\)/.test(review) && /layerNav\(\(\) => closeTeaching\(\)\)/.test(admin), 'nav: both full-screen layers close with the Back button of the browser and carry "Back to results" and the steps');
  need(/if \(layerPopstate\(\)\) return;/.test(app) && /setLayerSteps\(/.test(app) && /export function layerPopstate\(\)/.test(kit) && /history\.pushState\(\{ ptbLayer: 1 \}/.test(kit), 'nav: the Back button closes a layer and moves nothing else (app.js asks review_kit.js on every popstate)');
  need(/empathyClose\(\)/.test(review) && /empathyClose\(\)/.test(admin), 'nav: a full-screen layer closes the Empathy window');
  // the sheets and the drawer hold a history entry too: the Back button closes them and nothing else moves
  const uiJs = code('js/ui.js'), emp = code('js/empathy.js');
  need(/export function holdBack\(close\)/.test(kit) && /layers\.push\(l\)/.test(kit) && /const l = layers\.pop\(\)/.test(kit), 'nav: review_kit.js keeps the layers on a stack and gives holdBack(close) to a sheet or a drawer');
  need(/import \{ holdBack \} from '\.\/review_kit\.js'/.test(chat) && /const sheet = open && !docked\(\)/.test(chat) && /if \(sheet && !giveBack\) giveBack = holdBack\(\(\) => closeChat\(\)\)/.test(chat) && /else if \(!sheet && giveBack\)/.test(chat), 'nav: the Ask Felixa sheet (below 1100 px) holds a history entry, the docked chat holds none');
  need(/import \{ holdBack \} from '\.\/review_kit\.js'/.test(uiJs) && /giveBack = holdBack\(close\)/.test(uiJs) && /if \(giveBack\) \{ const r = giveBack; giveBack = null; r\(\); \}/.test(uiJs), 'nav: the Help drawer holds a history entry and gives it back when it closes');
  need(/import \{ holdBack \} from '\.\/review_kit\.js'/.test(emp) && /me\.giveBack = holdBack\(\(\) => closeEmpathy\(true\)\)/.test(emp) && !/onSheetBack/.test(emp) && !/addEventListener\('popstate'/.test(emp), 'nav: the Empathy sheet holds a history entry; the old popstate listener, which closed it while the page moved too, is gone');
  // earlier results are read only while a run goes on
  need(/readOnly\(\) \? null : reviewButton\(\)/.test(results) && /f\.key && !readOnly\(\) \? reviewControl\('flag'/.test(results) && /readOnly\(\) \? node : decoratePatterns\(node\)/.test(results), 'nav: an earlier result has no Review button, no review controls and no review buttons on its patterns');
  need(/S\.jobId && !shownKept\(\)/.test(patterns) && /!shownKept\(\)/.test(patterns.slice(patterns.indexOf('const waiting'))), 'nav: an earlier result has no "Explain this pattern" button and is never "still reading"');
  need(/shownTarget\(\)/.test(chat) && /target\.readOnly && forgetKept\(target\.jobId\)/.test(chat), 'nav: Ask Felixa talks about the result that is shown, and a 404 takes the tab of an earlier result away');
  // the place on the page
  need(/saveShown\(\)/.test(app) && /restoreShown\(\)/.test(app) && /capture\(document\.getElementById\('main'\)\)/.test(nres) && /new WeakMap\(\)/.test(nres), 'nav: the place on Results and the cards that were open come back (keep.js capture and restore, one place for each result)');
  // tabs
  need(/role: 'tablist'/.test(nres) && /role: 'tab'/.test(nres) && /'aria-selected'/.test(nres) && /role', 'tabpanel'|role: 'tabpanel'/.test(nres) && /tabindex: t\.id === act \? null : '-1'/.test(nres), 'nav: the tabs of the results are a tablist with a tab for each result and a panel');
  need(/Your choices changed since this result\./.test(nres + run) && /Felixa can answer about this until/.test(nres), 'nav: Results says what a result was made with, when the choices changed, and until when Felixa can answer');
  // the style sheet
  const nav = read('css/nav.css'), idx = read('index.html'), print = read('css/print.css');
  need(/<link rel="stylesheet" href="css\/nav\.css">/.test(idx), 'nav: nav.css is linked');
  need(['.res-tabs', '.setup-run', '.rv-steps', '.step-mark', '.made-changed'].every((c) => new RegExp(`${c.replace('.', '\\.')}(?![\\w-])`).test(print.slice(print.indexOf('.new-tag, '), print.indexOf('.new-tag, ') + 200))), 'nav: the tabs, the lines in the setup, the row of steps and the marks do not print');
  need(!/font(-size)?:[^;]*\d+px/.test(nav) && /\(pointer: coarse\), \(max-width: 640px\)/.test(nav) && /min-height: 44px/.test(nav) && /prefers-reduced-motion/.test(nav) && !/https?:\/\//.test(nav), 'nav: nav.css has its text in rem, 44 px for a finger and a calm spinner for a person who asked for less motion');
  need(!/style=/.test(code('js/nav_run.js') + code('js/nav_results.js').replace(/style: \{[^}]*\}/g, '')), 'nav: no inline style attribute');
  // the fake server
  need(/dur2/.test(mock) && /J\.final \|\| J\.quick/.test(mock) && /jobs\.set\(id, \{ req: json, t0: Date\.now\(\), dur:/.test(mock) && /failpartial/.test(mock), 'mock: every run is its own job, a chat question is answered from the result of the job asked, &dur2 holds the second run, &failpartial keeps the quick results after an error');
  // the words
  for (const [f, c] of [['nav_run.js', run], ['nav_results.js', nres], ['kept.js', code('js/kept.js')]]) {
    need(!/accura|verdict|diagnos|toxic person|\bsafe\b/i.test(c.replace(/\/\*[\s\S]*?\*\//g, '')), `nav words: ${f} has none of the words that are never shown`);
  }
}
