// Checks for the teaching files from the Tracks and Empathy (js/teach_check.js, js/teach_mock.js, css/teach.css, the words in js/wording.js). check.mjs runs these; they need no browser.
// What they cover: the wiring (the tick on the Review step, the payload field, the section after the tracks note, the mock routes), the words (no jargon, short sentences, honest legal line), the logic that needs no page
// (which answers a row offers, when the tick and the section show), the style sheet (tokens only, rem, 44 px, hidden on paper) and the fake server (it refuses like the real one).
// The page itself is tried in Chrome with web/tests/teach_ui.mjs.
import { existsSync } from 'node:fs';
import { join } from 'node:path';

export async function teachChecks({ need, read, root }) {
  for (const f of ['js/teach_check.js', 'js/teach_mock.js', 'css/teach.css']) need(existsSync(join(root, f)), `teach: ${f} exists`);
  const tc = read('js/teach_check.js'), css = read('css/teach.css'), idx = read('index.html'), steps = read('js/steps.js'), results = read('js/results.js'), state = read('js/state.js'), mockjs = read('js/mock.js'), api = read('js/api.js'), print = read('css/print.css');
  const W = await import('../js/wording.js'), T = await import('../js/teach_check.js'), M = await import('../js/teach_mock.js'), { S } = await import('../js/state.js');

  // ---------- the wiring
  need(/css\/teach\.css/.test(idx), 'teach: index.html links teach.css');
  need(/import \{ teachTick, teachPayload \} from '\.\/teach_check\.js'/.test(steps) && /teachTick\(\),/.test(steps) && /\.\.\.teachPayload\(\),/.test(steps), 'teach: the Review step has the tick and the request carries teach_keep (steps.js)');
  need(/import \{ teachSection \} from '\.\/teach_check\.js'/.test(results) && /R\.tracks_note \? h\('p', \{ class: 'small muted' \}, R\.tracks_note\) : null,\s*teachSection\(R, live\)\);/.test(results), 'teach: the section comes AFTER the tracks note in the tracks block (results.js)');
  need(/teach: false,/.test(state), 'teach: the tick is off at first (state.js) and is not written to any storage');
  need(!/localStorage|sessionStorage|indexedDB/.test(tc + read('js/teach_mock.js')), 'teach: nothing is stored in the browser');
  need(/\/api\/teach/.test(mockjs) && /teach_mock\.js/.test(mockjs), 'teach: the mock answers /api/teach');
  for (const m of ['teachStatus', 'teachCheck', 'teachAnswer', 'teachSample', 'teachExport', 'teachForget', 'teachGuide', 'teachEmpathyCheck', 'teachEmpathyAnswer']) need(new RegExp(`${m}:`).test(api), `teach: api.js has ${m}`);
  need(/'PUT', '\/api\/teach\/empathy\/check'/.test(api) && /\/api\/teach\/empathy\/check\$\{query/.test(api), 'teach: the Empathy rows and answers have their own two calls');
  need(/'PUT', '\/api\/teach\/tracks\/check'/.test(api) && /'POST', '\/api\/teach\/tracks\/export'/.test(api) && /'DELETE', `\/api\/teach\/tracks/.test(api), 'teach: the writing calls are PUT, POST and DELETE');
  need(!/lockPage|showModal|createElement\('dialog'\)|<dialog|h\('dialog'/.test(tc), 'teach: the section is no window and never locks the page');
  need(/h\('details', \{ class: 'teach-check no-print'/.test(tc), 'teach: the section is a <details> that is hidden on paper');
  need(!/\binnerHTML\b|\bouterHTML\b|insertAdjacentHTML|\.style\.[a-z]+ ?=|setAttribute\('style'/.test(tc), 'teach: no innerHTML and no inline style in teach_check.js');
  need(/\.teach-check\b/.test(print) && /\.teach-keep\b/.test(print) && /@media print \{ \.teach-check, \.teach-keep \{ display: none !important; \} \}/.test(css), 'teach: the section and the tick are hidden on paper (print.css and teach.css)');

  // ---------- the words
  const names = Object.keys(W).filter((k) => /^TEACH_/.test(k)), plain = names.map((k) => W[k]).filter((v) => typeof v === 'string');
  const ban = /\b(accuracy|verdict|diagnos\w*|toxic person|threshold|held-out|blind|kappa|F1|precision|recall)\b/i;
  const sentences = (t) => String(t).split(/(?<=[.!?])\s+/).filter(Boolean);
  for (const t of [...plain, W.teachAsk('Conflict', true), W.teachAsk('Conflict', false), W.teachAskEmp(true), W.teachAskEmp(false), ...Object.values(W.TEACH_ANSWERS), ...Object.values(W.TEACH_EMP_TAGS), ...Object.values(W.TEACH_EMP_GROUPS)]) {
    need(!ban.test(t), `teach words: no jargon in "${t.slice(0, 50)}"`);
    for (const s of sentences(t)) need(s.split(/\s+/).length <= 26, `teach words: a page sentence is 26 words or fewer: "${s}"`);
  }
  need(W.TEACH_CONSENT.includes("Anthropic's terms may limit using Claude's answers to train another model. Read them before you train.") && W.TEACH_CONSENT.includes('Other people in the chat may not have agreed to this. Use only chats where everyone agreed.'), 'teach words: the export tick has the honest legal line and the line about the other people');
  need(/Names are hidden where Felixa can see them\. It misses some, most often a name at the start of a message or a name in lower case\./.test(W.TEACH_CONSENT) && /Nothing is sent anywhere\./.test(W.TEACH_CONSENT) && /for this computer only/.test(W.TEACH_CONSENT), 'teach words: the export tick says what is hidden, that nothing is sent and that the files are for this computer');
  need(/Nothing is written until I press the export button/.test(W.TEACH_TICK) && /in memory on this computer for up to an hour/.test(W.TEACH_TICK), 'teach words: the tick says it is held in memory and nothing is written before the export');
  need(W.TEACH_ANSWERS.right === 'Right' && W.TEACH_ANSWERS.wrong === 'Wrong' && W.TEACH_ANSWERS.not_sure === 'Not sure' && W.TEACH_ANSWERS.add === 'Add', 'teach words: the four answers are Right, Wrong, Not sure and Add');

  // ---------- the logic
  const marked = { marked: true }, open = { marked: false };
  need(JSON.stringify(T.answersFor(marked)) === '["right","wrong","not_sure"]' && JSON.stringify(T.answersFor(open)) === '["add","not_sure"]', 'teach: a mark can be Right, Wrong or Not sure; a message with no mark can be Added or Not sure');
  need(T.answerLabel('right', marked, 'Conflict') === 'Right: The AI marked this message as Conflict.' && T.answerLabel('add', open, 'Empathy').startsWith('Add: The AI did not mark this message.'), 'teach: the name of an answer button says which question it answers');
  need(T.marksWords({ marks: 12, checked: { right: 2, wrong: 1, add: 0, not_sure: 1 } }) === '12 marks, 4 checked' && T.marksWords({ marks: 1, checked: { right: 0, wrong: 0, add: 0, not_sure: 0 } }) === '1 mark, 0 checked', 'teach: the marks and the checked numbers in words');
  const keep = { engine: S.engine, focus: S.focus.tracks, options: S.options, teach: S.teach, jobId: S.jobId };
  try {
    S.options = { engine_modes: { tracks: {} } }; S.focus.tracks = ['conflict']; S.engine = { key: 'rules' }; S.teach = true;
    need(!T.canKeep() && JSON.stringify(T.teachPayload()) === '{}', 'teach: the word rules keep nothing, so the tick is not offered and nothing is sent');
    S.engine = { key: 'claude_cli' }; S.teach = false; need(T.canKeep() && JSON.stringify(T.teachPayload()) === '{}', 'teach: the tick is off at first: nothing is sent');
    S.teach = true; need(JSON.stringify(T.teachPayload()) === '{"teach_keep":true}', 'teach: with the tick and an AI engine and a track, the request says teach_keep');
    S.focus.tracks = []; need(!T.canKeep() && JSON.stringify(T.teachPayload()) === '{}', 'teach: with no track ticked the tick is not offered');
    S.focus.tracks = ['conflict']; S.options = { engine_modes: {} }; need(!T.canKeep(), 'teach: a server with no AI Tracks pass keeps nothing');
    S.options = { engine_modes: { tracks: {} } }; S.jobId = 'j'; const R = { tracks_read: { by: 'ai' } };
    need(T.sectionVisible(R, false) && !T.sectionVisible(R, true) && !T.sectionVisible({ tracks_read: { by: 'rules' } }, false) && !T.sectionVisible({}, false), 'teach: the section shows for final results read by the AI, not for the first look and not for the word rules');
    S.teach = false; need(!T.sectionVisible(R, false), 'teach: without the tick the section does not show');
  } finally { S.engine = keep.engine; S.focus.tracks = keep.focus; S.options = keep.options; S.teach = keep.teach; S.jobId = keep.jobId; }
  need(T.errorWords({ message: 'Nothing was written.' }) === 'Nothing was written.' && /Try again/.test(T.errorWords(null)), 'teach: an error shows the server words, or a plain sentence');

  // ---------- the style sheet
  need(!/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsl/.test(css.replace(/\/\*[\s\S]*?\*\//g, '')), 'teach css: tokens only, no colour of its own (light and dark both work)');
  need(!/font-size:\s*[\d.]+px/.test(css), 'teach css: text is in rem');
  need(/\.teach-tab, \.teach-ans, \.teach-more, \.teach-go, \.teach-actions \.btn \{ min-height: 44px; \}/.test(css) && /\.teach-check > summary \{[^}]*min-height: 44px/.test(css), 'teach css: every control is 44 px high');
  need(/aria-pressed="true"/.test(css) && /box-shadow: inset 0 0 0 1\.5px var\(--accent-line\)/.test(css), 'teach css: a chosen answer shows more than colour (an inner ring)');
  need(/minmax\(0, 1fr\)/.test(css) && /overflow-wrap: anywhere/.test(css) && /max-width: 520px/.test(css), 'teach css: it works at 320 px (columns can shrink, long words break)');
  need(/prefers-reduced-motion: reduce/.test(css), 'teach css: no motion when it is reduced');

  // ---------- the fake server answers like the real one
  const jobs = new Map(), call = async (m, p, json) => { try { return { ok: true, v: await M.teachRequest(m, p, { json, jobs }) }; } catch (e) { return { ok: false, code: e.code, status: e.status, message: e.message }; } };
  jobs.set('on', { req: { engine: { key: 'claude_cli' }, tracks: ['conflict', 'passive'], teach_keep: true } }); jobs.set('off', { req: { engine: { key: 'claude_cli' }, tracks: ['conflict'] } }); jobs.set('rules', { req: { engine: { key: 'rules' }, tracks: ['conflict'], teach_keep: true } });
  need((await call('GET', '/api/teach/tracks/status?job_id=off')).v.kept === false && (await call('GET', '/api/teach/tracks/status?job_id=rules')).v.kept === false, 'teach mock: without the tick, or with the word rules, nothing is kept');
  need((await call('GET', '/api/teach/tracks/status?job_id=nope')).status === 404 && (await call('GET', '/api/teach/tracks/check?job_id=off&track=conflict')).code === 'not_kept', 'teach mock: a job that is gone or kept nothing answers 404');
  const st = (await call('GET', '/api/teach/tracks/status?job_id=on')).v;
  need(st.kept && st.tracks.length === 2 && st.consent_text === W.TEACH_CONSENT && st.keep_text === W.TEACH_TICK && st.min_to_show === 10, 'teach mock: the status has the tracks, the words of the ticks and the minimum for the agreement');
  const rows = (await call('GET', '/api/teach/tracks/check?job_id=on&track=conflict&offset=0&limit=10')).v;
  need(rows.rows.length === 10 && rows.total === 21 && rows.rows.every((r) => r.answer === null && !('strength' in r)) && (await call('GET', '/api/teach/tracks/check?job_id=on&track=empathy')).code === 'invalid_request', 'teach mock: rows come ten at a time, hide the strength until answered, and refuse a track that was not read');
  const mk = rows.rows.find((r) => r.marked), op = (await call('GET', '/api/teach/tracks/check?job_id=on&track=conflict&offset=10&limit=11')).v.rows.find((r) => !r.marked);
  need((await call('PUT', '/api/teach/tracks/check', { job_id: 'on', track: 'conflict', n: mk.n, answer: 'add' })).code === 'invalid_request' && (await call('PUT', '/api/teach/tracks/check', { job_id: 'on', track: 'conflict', n: op.n, answer: 'right' })).code === 'invalid_request', 'teach mock: an answer must fit the message');
  const put = await call('PUT', '/api/teach/tracks/check', { job_id: 'on', track: 'conflict', n: mk.n, answer: 'wrong' });
  need(put.ok && put.v.checked === 1 && (await call('GET', '/api/teach/tracks/check?job_id=on&track=conflict&offset=0&limit=10')).v.rows.find((r) => r.n === mk.n).answer === 'wrong', 'teach mock: an answer is kept and counted');
  need((await call('PUT', '/api/teach/tracks/check', { job_id: 'on', track: 'conflict', n: mk.n, answer: null })).v.checked === 0, 'teach mock: an answer can be taken back');
  for (let i = 0; i < 10; i++) { const r = (await call('GET', '/api/teach/tracks/check?job_id=on&track=passive&offset=0&limit=10')).v.rows.filter((x) => x.marked)[i]; if (r) await call('PUT', '/api/teach/tracks/check', { job_id: 'on', track: 'passive', n: r.n, answer: i < 7 ? 'right' : 'wrong' }); }
  const pass = (await call('GET', '/api/teach/tracks/status?job_id=on')).v.tracks.find((t) => t.key === 'passive');
  need(pass.checked.right + pass.checked.wrong === 10 && pass.agreement && pass.agreement.text === 'You agreed with 7 of 10 marks you checked.' && !ban.test(pass.agreement.text), 'teach mock: the agreement shows from ten checked marks, in the words "you agreed with"');
  need((await call('POST', '/api/teach/tracks/export', { job_id: 'on' })).code === 'consent_required' && (await call('POST', '/api/teach/tracks/export', { job_id: 'on', consent: true })).v.files.length === 6, 'teach mock: the export needs the consent tick');
  need((await call('DELETE', '/api/teach/tracks?job_id=on')).v.forgot === true && (await call('GET', '/api/teach/tracks/status?job_id=on')).v.kept === false, 'teach mock: forgetting makes the status say nothing is kept');

  // ---------- the Empathy group
  need(JSON.stringify(Object.values(W.TEACH_EMP_TAGS)) === JSON.stringify(['Emotional recognition', 'Perspective-taking', 'Emotional validation', 'Concern', 'Support', 'Shows distress', 'Dismissing', 'Mocking', 'Minimizing', 'Exploiting']) && Object.keys(W.TEACH_EMP_TAGS).length === 10, 'teach empathy words: the ten tags have the owner\'s plain names, in the fixed order');
  need(/these tags/.test(W.teachAskEmp(true)) && /no tag/.test(W.teachAskEmp(false)) && /Right keeps all its tags/.test(W.TEACH_EMP_LEAD) && /Wrong removes all of them/.test(W.TEACH_EMP_LEAD), 'teach empathy words: a row says what the AI gave, and the lead says what Right and Wrong do');
  const tagged = { tagged: true }, bare = { tagged: false };
  need(JSON.stringify(T.answersForEmp(tagged)) === '["right","wrong","add","not_sure"]' && JSON.stringify(T.answersForEmp(bare)) === '["add","not_sure"]', 'teach empathy: a tagged message can be Right, Wrong, Added to or Not sure; one with no tag can be Added or Not sure');
  need(T.answerLabelEmp('right', tagged) === 'Right: The AI gave this message these tags.' && T.answerLabelEmp('add', bare).startsWith('Add: The AI gave this message no tag.'), 'teach empathy: the name of an answer button says which question it answers');
  need(T.tagName({ key: 'distress', name: 'Shows distress' }) === 'Shows distress' && T.tagName({ key: 'failure:mock' }) === 'Mocking' && T.tagName(null) === '', 'teach empathy: a chip shows the plain name');
  need(T.empWords({ marks: 12, checked: { right: 2, wrong: 1, add: 0, not_sure: 1 } }) === '12 tagged messages, 4 checked' && T.empWords(null) === '', 'teach empathy: the tab says the tagged messages and the checked numbers');
  const lines = T.agreeLines({ agreement: { care: { agreed: 8, of: 10, text: 'You agreed with 8 of 10 readings you checked.' }, failure: null, distress: { agreed: 3, of: 11, text: 'You agreed with 3 of 11 readings you checked.' } }, group_names: { care: 'Care', failure: 'Failures', distress: 'Distress' } });
  need(lines.length === 2 && lines[0].name === 'Care' && lines[1].group === 'distress' && T.agreeLines(null).length === 0 && T.agreeLines({ agreement: { care: null, failure: null, distress: null } }).length === 0, 'teach empathy: only a group with at least ten checked readings shows its agreement');
  need(JSON.stringify(T.fewLines({ few: '3 windows.', few_by_task: {} })) === '["3 windows."]' && JSON.stringify(T.fewLines({ few: '9 windows.', few_by_task: { tracks: 'Tracks: 5 windows.', empathy: 'Empathy: 4 windows.' } })) === '["Tracks: 5 windows.","Empathy: 4 windows."]' && T.fewLines({ few: null, few_by_task: {} }).length === 0, 'teach empathy: the few-windows warning is one line for each task when there are two');
  need(/\.teach-pick \{ min-height: 44px; \}/.test(css) && /\.teach-chips/.test(css) && /\.teach-chip\b/.test(css) && /\.teach-pick\[aria-pressed="true"\][^}]*box-shadow: inset 0 0 0 1\.5px var\(--accent-line\)/.test(css), 'teach empathy css: the ten tags to pick from are 44 px high, a chosen one has an inner ring, and the chips exist');
  need(/class: 'teach-chips'/.test(tc) && /'aria-label': 'Tags the AI gave this message'/.test(tc) && /role: 'group', 'aria-label': TEACH_EMP_PICK/.test(tc) && /'aria-expanded'/.test(tc), 'teach empathy: the chips are a labelled list, the tags to pick are a labelled group, and Add says if it is open');
  const ejobs = new Map(), ecall = async (m, p, json) => { try { return { ok: true, v: await M.teachRequest(m, p, { json, jobs: ejobs }) }; } catch (e) { return { ok: false, code: e.code, status: e.status, message: e.message }; } };
  ejobs.set('both', { req: { engine: { key: 'claude_cli' }, tracks: ['conflict', 'empathy'], teach_keep: true } }); ejobs.set('emp', { req: { engine: { key: 'claude_cli' }, tracks: ['empathy'], teach_keep: true } }); ejobs.set('trk', { req: { engine: { key: 'claude_cli' }, tracks: ['conflict'], teach_keep: true } });
  const sb = (await ecall('GET', '/api/teach/tracks/status?job_id=both')).v, se = (await ecall('GET', '/api/teach/tracks/status?job_id=emp')).v, stt = (await ecall('GET', '/api/teach/tracks/status?job_id=trk')).v;
  need(sb.tracks.map((t) => t.key).join() === 'conflict' && sb.empathy && sb.empathy.tags.length === 10 && se.tracks.length === 0 && se.empathy && stt.empathy === null, 'teach empathy mock: Empathy is a group of its own beside the tracks (not one of them), and only a run that ticked it has one');
  need((await ecall('GET', '/api/teach/empathy/check?job_id=trk')).code === 'invalid_request' && (await ecall('GET', '/api/teach/empathy/check?job_id=nope')).status === 404, 'teach empathy mock: a run with no Empathy has no Empathy rows');
  const er = (await ecall('GET', '/api/teach/empathy/check?job_id=emp&offset=0&limit=10')).v;
  need(er.total === 30 && er.rows.length === 10 && er.rows.every((r) => r.before.length === 2 && r.answer === null && Array.isArray(r.tags)) && er.rows[0].reply && er.rows[0].reply.tags.length === 2, 'teach empathy mock: rows come ten at a time, one message each with two lines before it, the tags, and for a moment of distress the reply');
  const eTagged = er.rows.find((r) => r.tagged), eBare = (await ecall('GET', '/api/teach/empathy/check?job_id=emp&offset=12&limit=18')).v.rows.find((r) => !r.tagged);
  const eput = (b) => ecall('PUT', '/api/teach/empathy/check', { job_id: 'emp', ...b });
  need((await eput({ n: eTagged.n, answer: 'add', tag: 'distress' })).code === 'invalid_request' && (await eput({ n: eTagged.n, answer: 'add' })).code === 'invalid_request' && (await eput({ n: eBare.n, answer: 'right' })).code === 'invalid_request' && (await eput({ n: eBare.n, answer: 'add' })).code === 'invalid_request' && (await eput({ n: eBare.n, answer: 'add', tag: 'anger' })).code === 'invalid_request' && (await eput({ n: eTagged.n, answer: 'right', tag: 'support' })).code === 'invalid_request' && (await eput({ n: 99999, answer: 'right' })).code === 'invalid_request', 'teach empathy mock: an answer must fit the message, Add needs one of the ten tags, and only Add has a tag');
  const ok2 = await eput({ n: eTagged.n, answer: 'add', tag: 'support' });
  need(ok2.ok && (await eput({ n: eTagged.n, answer: null })).v.checked === 0, 'teach empathy mock: a tag the AI missed can be added to a message that has tags, and taken back');
  const ok1 = await eput({ n: eBare.n, answer: 'add', tag: 'concern' });
  need(ok1.ok && ok1.v.checked === 1 && (await ecall('GET', '/api/teach/empathy/check?job_id=emp&offset=12&limit=18')).v.rows.find((r) => r.n === eBare.n).added === 'concern' && (await eput({ n: eBare.n, answer: null })).v.checked === 0, 'teach empathy mock: an Add is kept with its tag, counted, and can be taken back');
  const allRows = (await ecall('GET', '/api/teach/empathy/check?job_id=emp&offset=0&limit=30')).v.rows.filter((x) => x.tagged);
  for (let i = 0; i < allRows.length; i++) await eput({ n: allRows[i].n, answer: i < 14 ? 'right' : 'wrong' });
  const ag = (await ecall('GET', '/api/teach/tracks/status?job_id=emp')).v.empathy.agreement;
  need(ag && Object.values(ag).every((x) => x === null || (/^You agreed with \d+ of \d+ readings you checked\.$/.test(x.text) && x.of >= 10 && !ban.test(x.text))) && Object.values(ag).some((x) => x !== null), 'teach empathy mock: a group shows "You agreed with X of Y readings you checked" from ten checked readings, never accuracy');
  const smp = (await ecall('GET', '/api/teach/tracks/sample?job_id=both')).v, ex = (await ecall('POST', '/api/teach/tracks/export', { job_id: 'both', consent: true })).v;
  need(smp.empathy.length === 1 && smp.windows.length === 1 && JSON.parse(smp.empathy[0].answer).r[0].t[0] === 'distress', 'teach empathy mock: the sample has windows of both tasks');
  need(ex.by_task.tracks.train === 5 && ex.by_task.empathy.train === 4 && Object.keys(ex.few_by_task).length === 2 && /Tracks: 5\. Empathy: 4\./.test(ex.text), 'teach empathy mock: one export holds both tasks and counts each one');
}
