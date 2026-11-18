// Static safety checks for the PTB front end. Run: node web/tests/check.mjs
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const files = (d, ext) => readdirSync(join(root, d)).filter((f) => f.endsWith(ext)).map((f) => join(root, d, f));
const js = files('js', '.js'), css = files('css', '.css');
const html = join(root, 'index.html');
let bad = 0;
const fail = (m) => { console.error('FAIL', m); bad++; };

// every script of the page must be valid module code (a stray bracket stops the whole page, and no other static check would say so)
for (const f of [...js, join(root, 'sw.js')]) {
  const r = spawnSync(process.execPath, ['--input-type=module', '--check'], { input: readFileSync(f, 'utf8'), encoding: 'utf8' });
  if (r.status !== 0) fail(`${f}: not valid script. ${String(r.stderr).split('\n').find((l) => /Error/.test(l)) || ''}`);
}
for (const f of js) {
  const s = readFileSync(f, 'utf8');
  for (const re of [/\binnerHTML\b/, /\bouterHTML\b/, /insertAdjacentHTML/, /document\.write/, /\beval\(/, /new Function\(/, /\bon(click|change|input|load|error)\s*=/i]) {
    if (re.test(s)) fail(`${f}: ${re}`);
  }
  const code = s.replace(/\/\/.*$/gm, '').replace(/\/\*[\s\S]*?\*\//g, '');
  if (/https?:\/\/(?!www\.w3\.org\/2000\/svg)/.test(code)) fail(`${f}: external URL`);
  for (const w of ['toxic person', 'manipulator', 'liar', 'narcissist', 'abuser', 'risk score']) if (code.toLowerCase().includes(w)) fail(`${f}: forbidden wording "${w}"`);
}
for (const f of css) if (/https?:\/\//.test(readFileSync(f, 'utf8'))) fail(`${f}: external URL`);
const h = readFileSync(html, 'utf8');
if (!/Content-Security-Policy/.test(h) || !/default-src 'self'/.test(h)) fail('index.html: CSP meta missing');
if (/\sstyle=/.test(h)) fail('index.html: inline style attribute');
if (/<script(?![^>]*src=)/.test(h)) fail('index.html: inline script');
if (/\son[a-z]+=/i.test(h)) fail('index.html: inline handler');
if (/(?:href|src)="(?:https?:)?\/\//.test(h)) fail('index.html: external resource');

// ---- focus, chat, mock data
const read = (f) => readFileSync(join(root, f), 'utf8');
const need = (cond, m) => { if (!cond) fail(m); };
const steps = read('js/steps.js'), chat = read('js/chat.js'), results = read('js/results.js'), mockjs = read('js/mock.js');
need(/ORDER = \['upload', 'context', 'focus', 'engine', 'review', 'results'\]/.test(steps), 'step order: Upload, Context, Focus, Engine, Review and run, Results. The Sensitivity Meter is on the Results page only (owner request 2026-11-09), and Engine comes after every other choice so its time and price follow them');
need(/What would you like to find out\?/.test(steps), 'Focus heading missing');
need(/"label": "Claude"/.test(read('mock/options.json')), 'mock: claude_cli engine label');
need(/CLOUD_TICK = \{ claude_cli: TICK_CLAUDE, anthropic: TICK_ANTHROPIC, openai: TICK_OPENAI \}/.test(steps), 'claude_cli and anthropic acknowledgement texts are TICK_CLAUDE and TICK_ANTHROPIC (wording.js; pinned letter for letter in wave2_checks.mjs)');
{ // the tick says what really leaves: the same three facts in the page's own words, in the words the server sends, and in the mock
  const mockEngines = JSON.parse(read('mock/options.json')).engines;
  for (const k of ['claude_cli', 'anthropic']) {
    const t = mockEngines.find((e) => e.key === k)?.consent_text || '';
    need(/P1 and P2/.test(t) && /Common emails, phone numbers, links and addresses are hidden, not every kind/.test(t) && /and names written inside a message are replaced where they can be found, not every name\./.test(t) && /any question I type/.test(t) && !/Testing only/.test(t), `mock: ${k} consent_text must say what leaves`);
  }
  need(/eng\(key\)\?\.consent_text \|\| CLOUD_TICK\[key\]/.test(steps), 'the tick shows the words of the server first');
}
need(/role: 'log'/.test(chat) && /aria-live/.test(chat), 'chat: log region with aria-live');
need(/'Escape'/.test(chat) && /inert/.test(chat), 'chat: Esc and inert handling');
need(/id: 'h-asked', class: 'sr-only'/.test(results) && /Other patterns found/.test(results), 'results: the answers (no visible heading, the tab is Pre-toxic Patterns) + Other patterns found');
const opt = JSON.parse(read('mock/options.json'));
need(opt.categories?.length === 12, 'mock: 12 categories');
for (const c of opt.categories || []) {
  need(c.sub_questions.length >= 3 && c.sub_questions.length <= 4, `mock: ${c.name} needs 3-4 sub questions`);
  for (const k of ['id', 'key', 'name', 'context', 'looks_for', 'question', 'assessable']) need(c[k] !== undefined, `mock: ${c.name} missing ${k}`);
}
need(opt.engines.some((e) => e.key === 'claude_cli') && opt.engines.find((e) => e.key === 'anthropic')?.label === 'Anthropic API', 'mock: engines');
need(opt.categories.some((c) => c.assessable.active === 0), 'mock: one category must be unassessable to show the honest state');
const res = JSON.parse(read('mock/result.json'));
need(res.flags.every((f) => Array.isArray(f.categories)), 'mock result: flags need categories');
need(/found/.test(mockjs) && /nothing_reached_threshold/.test(mockjs) && /cannot_assess_yet/.test(mockjs), 'mock: all three answer states');
const bannedText = /toxic person|manipulator|\bliar\b|narcissist|abuser|risk score/i;
for (const f of ['mock/options.json', 'mock/result.json', 'mock/upload.json']) need(!bannedText.test(read(f)), `${f}: forbidden wording`);
need(!/\bhttps?:\/\//.test(read('css/chat.css') + read('css/focus.css')), 'new css: external URL');

// ---- Felixa branding, plain language, volume, chat (round 2)
import { statSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const base = read('css/base.css'), idx = read('index.html'), chatCss = read('css/chat.css'), printCss = read('css/print.css');
need(/--brand-1: #ecc680/i.test(base) && /--brand-2: #dc9a4a/i.test(base) && /--brand-3: #c8643c/i.test(base), 'brand: the three brand colours must be tokens');
need(!/#0f766e|#14213d|#14b8a6|#0f3d52/i.test(base + chatCss + read('css/layout.css') + read('css/components.css')), 'brand: old navy/teal colours must be gone');
for (const [f, max] of [['assets/felixa-logo.png', 90e3], ['assets/felixa-mark.png', 40e3], ['assets/favicon.png', 12e3]]) {
  need(existsSync(join(root, f)) && statSync(join(root, f)).size < max, `brand: ${f} exists and is small`);
}
need(/assets\/favicon\.png/.test(idx) && /class="wordmark"[^>]*>Felixa <b>PTB<\/b>/.test(idx), 'brand: header has the words Felixa PTB');
need(/class: 'wordmark'/.test(results), 'brand: logo in the print report (the welcome banner on the Upload page is gone, owner request 2026-11-09)');
need(/print-logo/.test(printCss), 'brand: print logo style');
// contrast (WCAG) from the real tokens, light and dark
const lum = (h) => { const c = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const tokens = (block) => Object.fromEntries([...block.matchAll(/--([\w-]+):\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2].toLowerCase()]));
const light = tokens(base.slice(base.indexOf(':root {'), base.indexOf('@media (prefers-color-scheme: dark)')));
const dark = tokens(base.slice(base.indexOf(':root[data-theme="dark"] {'), base.indexOf('*, *::before')));
const hue = (h) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); const mx = Math.max(r, g, b), mn = Math.min(r, g, b); if (mx === mn) return -1; let x = mx === r ? ((g - b) / (mx - mn)) % 6 : mx === g ? (b - r) / (mx - mn) + 2 : (r - g) / (mx - mn) + 4; return (x * 60 + 360) % 360; };
for (const [mode, t] of [['light', light], ['dark', dark]]) {
  const ink = t.ink || light.ink;
  for (const k of ['brand-1', 'brand-2', 'brand-3']) need(ratio(t['accent-ink'] || light['accent-ink'], k === 'brand-3' ? '#f04e37' : light[k]) >= 4.5, `contrast: dark text on ${k} (${mode})`);
  need(ratio(ink, t.paper || light.paper) >= 7, `contrast: ink on paper (${mode})`);
  need(ratio(t['ink-2'] || light['ink-2'], t.surface || light.surface) >= 4.5, `contrast: ink-2 on surface (${mode})`);
  need(ratio(t['ink-3'] || light['ink-3'], t.paper || light.paper) >= 4.5, `contrast: ink-3 on paper (${mode})`);
  need(ratio(t['accent-text'] || light['accent-text'], t['accent-soft'] || light['accent-soft']) >= 4.5, `contrast: accent text on soft accent (${mode})`);
  need(ratio(t['accent-text'] || light['accent-text'], t.surface || light.surface) >= 4.5, `contrast: accent text on surface (${mode})`);
  need(ratio(t.control || light.control, t.surface || light.surface) >= 3, `contrast: form control border (${mode})`);
  for (let n = 1; n <= 5; n++) { const hh = hue(t[`lv${n}`]); need(hh < 0 || (hh > 80 && hh < 352) || (n >= 2 && n <= 4 && mode === 'light'), `risk level ${n} (${mode}) is too close to the brand colours (hue ${Math.round(hh)})`); }
}
for (const [mode, t] of [['light', light], ['dark', dark]]) {
  const g = (k) => t[k] || light[k];
  need(ratio(g('ink-3'), g('accent-soft')) >= 4.5, `contrast: the quiet words on the meter card (${mode})`);
  need(ratio(g('ink'), g('warn-t')) >= 7, `contrast: the "Not confirmed" tag (${mode})`);
  need(ratio(g('accent-text'), g('surface')) >= 4.5 && ratio(g('ink-3'), g('surface')) >= 4.5, `contrast: the meter labels and the count on the results card (${mode})`);
  need(ratio(g('accent-ink'), g('accent')) >= 4.5, `contrast: the level number on the thumb (${mode})`);
}
need(/btn-primary \{ background: var\(--brand-grad\)/.test(base), 'brand: primary buttons use the gradient');
// plain language: no jargon in web text, and the step names stay exact
try { execFileSync('node', [join(root, 'tests/language.mjs')], { stdio: 'pipe' }); } catch (e) { fail('language: ' + String(e.stdout || e.message).split('\n').filter((l) => /JARGON/.test(l)).join(' / ')); }
for (const label of ['Upload', 'Time frame', 'Volume', 'Sensitivity', 'Engine', 'Context', 'Focus']) need(new RegExp(`label: '${label}'`).test(steps), `step name ${label}`);
need(/How strong is this flag\?/.test(results) && /How sure we are this is real/.test(results), 'results: plain level and confidence labels');
// volume
need(readFileSync(new URL('../index.html', import.meta.url), 'utf8').search(/id="btn-download"/) < readFileSync(new URL('../index.html', import.meta.url), 'utf8').search(/id="btn-print"/) && readFileSync(new URL('../index.html', import.meta.url), 'utf8').search(/id="btn-print"/) < readFileSync(new URL('../index.html', import.meta.url), 'utf8').search(/id="btn-delete"/) && /exportCurrent/.test(results), 'header: the icons for saving and printing the results come before the Delete icon');
need(/PRESETS = \[20, 100, 250, 500, 1000\]/.test(steps) && /type: 'number'/.test(steps) && /Out of \$\{max\.toLocaleString\(\)\} message/.test(steps) && /Felixa will read/.test(steps), 'volume: one button "Number of messages" opens a window with how many there are, a number box and 20, 100, 250, 500, 1000');
need(/inputmode: 'numeric'/.test(steps) && /name: 'volpick'/.test(steps), 'volume: the number box is numeric, in the window of the button');
const apply = await import('../js/apply.js');
need(apply.MAX_MESSAGES === 20000, 'volume: cap is 20000');
need(apply.checkCount('10', 40) === null && apply.checkCount('1', 40) === null && apply.checkCount('40', 40) === null, 'volume: good numbers pass');
for (const bad of ['', '0', '-3', '2.5', 'abc', '41', '1e3']) need(typeof apply.checkCount(bad, 40) === 'string' && apply.checkCount(bad, 40).length > 10, `volume: "${bad}" gets a friendly message`);
need(/only 40 messages/.test(apply.checkCount('99', 40)) && /20,000|20000/.test(apply.checkCount('30000', 20000)), 'volume: messages name the limit');
// applying chat settings onto the setup state
const { S, defaults } = await import('../js/state.js');
Object.assign(S, defaults());
S.options = { sensitivities: [{ key: 'careful' }, { key: 'balanced' }], engines: [{ key: 'rules', available: true }, { key: 'ollama', available: true, models: [{ id: 'qwen2.5:7b' }] }, { key: 'claude_cli', available: false, models: [] }],
  contexts: [{ key: 'general', areas: [] }, { key: 'workplace', areas: [{ key: 'project' }] }], categories: [{ id: 'C01', sub_questions: [{ id: 'C01.1' }] }, { id: 'C02', sub_questions: [] }] };
S.upload = { messages: 40, has_times: true, first_at: '2026-10-12 09:00', last_at: '2026-10-16 11:11' };
const done = apply.applySettings({ timeframe: { mode: 'last_days', days: 7 }, volume: { mode: 'last', n: 99999 }, sensitivity: 'balanced', engine: { key: 'claude_cli' }, context: { key: 'workplace', areas: ['project', 'nope'] }, focus: { categories: ['C01'], questions: ['C01.1', 'X'], free_text: 'hello' } });
need(S.timeframe.mode === 'last_days' && S.timeframe.days === 7, 'apply: time frame');
need(S.volume.mode === 'last' && S.volume.n === 40, 'apply: volume is capped to the messages in the file');
need(S.sensitivity === 'balanced' && S.context.key === 'workplace' && S.context.areas.join() === 'project', 'apply: sensitivity and context, unknown areas dropped');
need(S.engine.key === 'rules' && !done.includes('engine'), 'apply: an engine that is not available is skipped');
need(S.focus.cats.join() === 'C01' && S.focus.subs.join() === 'C01.1' && S.focus.text === 'hello', 'apply: focus');
apply.applySettings({ engine: { key: 'ollama', mode: 'thorough' }, volume: { mode: 'last', n: 10 } });
need(S.engine.mode === 'screening', 'apply: a mode is used only when the engine lists modes');
need(S.engine.key === 'ollama' && S.engine.model === 'qwen2.5:7b' && S.volume.n === 10 && S.engine.consent === false, 'apply: Ollama with qwen2.5:7b, small N, no consent given');
apply.applySettings({ volume: { mode: 'last', n: -4 }, sensitivity: 'nope', context: { key: 'nope' }, timeframe: { mode: 'weird' } });
need(S.volume.n === 10 && S.sensitivity === 'balanced' && S.context.key === 'workplace', 'apply: bad values change nothing');
// chat: simple, AI-powered, two jobs
need(/Help me choose my settings/.test(chat) && /Which question should I ask\?/.test(chat) && /How many messages should I use\?/.test(chat), 'chat: setup ideas');
need(/Explain my results/.test(chat) && /What should I look at first\?/.test(chat) && /Why was the top pattern flagged\?/.test(chat), 'chat: result ideas');
need(/slice\(0, 3\)/.test(chat), 'chat: at most three ideas');
need(/Use these settings/.test(chat) && /applySettings/.test(chat), 'chat: Use these settings button');
need(!/<details|chat-qs|questionChips|What would you like to find out\?/.test(chat) && !/chat-qs/.test(chatCss), 'chat: no list of 12 questions and no collapsible panels');
need(/claude_cli/.test(chat) && /ollama/.test(chat) && /consent/.test(chat) && /No AI is on/.test(chat), 'chat: default AI, cloud tick in the chat, simple-answer note');
need(/message: text, history, engine: engineBody\(eng\)/.test(chat) && !/body\.(stage|settings|current)/.test(chat), 'chat: request has only the fields the server accepts');
need(/Ask Felixa/.test(chat) && /felixa-mark\.png/.test(chat), 'chat: header with the Felixa mark');
need(/settings/.test(mockjs) && /Use these settings|demoSettings/.test(mockjs) && /I do not know that one\. I can help you choose your settings or understand your results/.test(mockjs), 'mock: chat returns settings and declines other topics');
need(opt.volumes.find((v) => v.key === 'last').options.includes(10), 'mock: small N offered');

// ---- hints from the AI
need(/Hints from Felixa/.test(results) && /Weaker than a flag/.test(results) && /These are hints from the AI\. They are weaker than flags\./.test(results), 'results: hints section, badge and note');
need(/counter_evidence/.test(results) && /Messages that show this/.test(results) && /No hints, because no AI engine was used/.test(results) && /Other hints/.test(results), 'results: counter evidence, expandable evidence, empty state, other hints');
need(!/A second look will run/.test(steps) && !/Hints need an AI engine/.test(steps) && !/Before you run/.test(steps), 'review: no long notes about hints or about what the run does (owner request 2026-11-09)');
need(/ignored\?\.media/.test(steps) && /media and system lines/.test(steps), 'upload: shows ignored media and system lines');
need(Array.isArray(res.hints) && res.hints.length >= 2 && res.hints.every((x) => x.strength >= 1 && x.strength <= 3 && ['hint', 'pattern'].includes(x.kind) && x.evidence.length && 'counter_evidence' in x), 'mock result: hints have the agreed shape');
need(res.hints.every((x) => opt.categories.some((c) => c.id === x.category_id && c.name === x.category_name)), 'mock result: hint categories exist');
need(res.hints.some((x) => x.counter_evidence) && res.hints.some((x) => !x.counter_evidence), 'mock result: hints with and without counter evidence');
need(JSON.parse(read('mock/upload.json')).ignored?.media > 0, 'mock upload: ignored counts');
need(/What are the hints\?/.test(chat) && /hint-card/.test(read('css/focus.css')), 'chat idea and hint card style');

// ---- patterns, diagrams, big picture
const pat = read('js/patterns.js'), dg = read('js/diagram.js'), patCss = read('css/patterns.css');
need(/What is going on/.test(pat) && (/'Patterns Map'/.test(pat)) && /Pattern map/.test(pat) && /How this pattern works/.test(pat) && /Mechanism in/.test(pat) && /What it does/.test(pat) && /Other explanations/.test(pat) && /What to check/.test(pat), 'patterns: section and card headings');
need(/bigPictureSection\(\{ \.\.\.R, big_picture: bigAt\(R, LV\) \}\)/.test(results) && /\['overview', 'Overview', \[strip, none \? null : bigHost, principlesSec\]\]/.test(results) && /\['flags', 'Flags', \[distSec, tlSec, flSec\]\]/.test(results) && /\['insights', 'Insights', \[strategiesHost, hintsHost\]\]/.test(results) && !/\['asked', 'Pre-toxic Patterns'/.test(results) && /\['map', 'Patterns Map', \[patternsHost\]\]/.test(results) && /\['tracks', 'Trends', \[tracksSec\]\]/.test(results) && results.indexOf("['tracks', 'Trends'") < results.indexOf("['insights', 'Insights'"), 'results: sub tabs Overview (what is going on), Flags, Patterns Map (Pre-toxic Patterns is not a tab: it has its own page), Trends (before Insights), Insights (hints from Felixa)');
need(/<title>|svgEl\('title'/.test(dg) && /svgEl\('desc'/.test(dg) && /aria-labelledby/.test(dg) && /Read these steps as a list/.test(pat), 'diagram: title, desc and text list');
need(/ResizeObserver/.test(dg) && /W >= 520/.test(dg), 'diagram: redraws by width, narrow layout');
need(/prefers-color-scheme: dark/.test(patCss) && /data-theme="dark"/.test(patCss), 'patterns css: dark mode');
need(opt.sensitivities.some((x) => x.key === 'very_sensitive' && x.label === 'Very sensitive' && x.title === 'Level 4 Very sensitive'), 'sensitivity: Level 4 Very sensitive');
need(Array.isArray(res.patterns) && res.patterns.length >= 3 && ['push_pull', 'pressure_loop', 'guilt_cycle'].every((k) => res.patterns.some((p) => p.key === k)), 'mock result: three sample patterns');
for (const p of res.patterns) {
  need(p.mechanism.steps.length >= 2 && p.mechanism.generic_steps.length >= 3 && p.alternatives.length >= 2 && p.what_to_check.length >= 2 && p.function, `mock pattern ${p.key}: complete`);
  need(p.mechanism.steps.every((x, i, a) => i === 0 || x.n > a[i - 1].n), `mock pattern ${p.key}: steps in increasing order`);
  need(p.mechanism.steps.every((x) => x.excerpt.length <= 80), `mock pattern ${p.key}: excerpts up to 80 characters`);
}
need(res.big_picture?.headline && res.big_picture.dynamics.length <= 4 && res.big_picture.other_explanations.length >= 2 && res.big_picture.what_to_check.length >= 2 && res.pattern_map.length === res.patterns.length, 'mock result: big picture and pattern map');


// ---- step types, diagrams with type visuals, the warm <-> distant strip, asking on after a step back
const types = await import('../js/types.js');
const live = await import('../js/live.js');
need(JSON.stringify(types.TYPES) === JSON.stringify(['pull', 'push', 'ask', 'limit', 'guilt', 'promise', 'deflect', 'other']), 'types: the eight step types');
for (const t of types.TYPES) {
  need(types.TYPE_INFO[t]?.label && types.TYPE_INFO[t].means && types.TYPE_PATH[t], `types: ${t} has a word, a meaning and a picture`);
  need(types.TYPE_INFO[t].label.length <= 10, `types: the word for ${t} is short`);
}
need(new Set(Object.values(types.TYPE_PATH)).size === 8 && new Set(Object.values(types.TYPE_INFO).map((x) => x.label)).size === 8, 'types: every type has its own picture and its own word (never colour alone)');
const tyTokens = (block) => Object.fromEntries([...block.matchAll(/--ty-([\w-]+):\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2].toLowerCase()]));
const tyLight = tyTokens(patCss.slice(patCss.indexOf(':root {'), patCss.indexOf('@media (prefers-color-scheme: dark)')));
const darkAt = patCss.indexOf(':root[data-theme="dark"] {'), tyDark = tyTokens(patCss.slice(darkAt, patCss.indexOf('}', darkAt)));
const tyAuto = tyTokens(patCss.slice(patCss.indexOf('@media (prefers-color-scheme: dark)'), darkAt));
for (const [mode, t, b] of [['light', tyLight, light], ['dark', tyDark, dark]]) {
  for (const k of types.TYPES) {
    need(t[k] && t[`${k}-t`], `step type colour ${k} (${mode}) is a token`);
    if (!t[k] || !t[`${k}-t`]) continue;
    need(ratio(t[k], t[`${k}-t`]) >= 3, `contrast: ${k} picture and border on its tint (${mode})`);
    need(ratio(t[k], b.surface) >= 3, `contrast: ${k} border on the card (${mode})`);
    need(ratio(b.ink, t[`${k}-t`]) >= 7, `contrast: text on the ${k} tint (${mode})`);
  }
}
need(types.TYPES.every((k) => tyAuto[k] === tyDark[k] && tyAuto[`${k}-t`] === tyDark[`${k}-t`]), 'step type colours: the automatic dark mode matches the dark theme');
const nameHue = Object.fromEntries(types.TYPES.map((k) => [k, hue(tyLight[k])]));
need(!['limit', 'ask'].some((k) => { const hh = nameHue[k]; return hh >= 0 && (hh < 15 || hh > 345 || (hh > 95 && hh < 150)); }), 'step types: no red for a limit and no green for an ask (colours must not say good or bad)');
need(/\.ty-chip/.test(patCss) && /\.dg-chip-bg/.test(patCss) && /\.swing-grid/.test(patCss) && /\.flow-step/.test(patCss) && /\.dg-types/.test(patCss), 'patterns css: chip, diagram chip, swing strip, flow and legend styles');
for (const f of ['mock/result.json']) for (const p of res.patterns) need(p.mechanism.steps.every((x) => types.TYPES.includes(x.type)), `mock pattern ${p.key}: every step has a type`);
const pushPull = res.patterns.find((p) => p.key === 'push_pull').mechanism.steps;
need(types.showsSwing(pushPull) && !types.showsSwing(res.patterns.find((p) => p.key === 'pressure_loop').mechanism.steps), 'strip: shown for push and pull, not for a pressure loop');
need(res.patterns.filter((p) => types.wantsSwing(p)).map((p) => p.key).sort().join() === 'hot_cold,push_pull' && !types.wantsSwing({ key: 'guilt_cycle', mechanism: { steps: [{ type: 'pull' }, { type: 'limit' }] } }), 'strip: only for push and pull, mixed signals and unpredictable warmth (a guilt cycle with a softening step does not get it)');
need(types.swingWords(pushPull) === 'Steps 1 and 4 are warm. Steps 3 and 6 are distant. Steps 2 and 5 are in between.', 'strip: words that say where each step sits');
need(types.swingRows(pushPull).map((r) => r.row).join('') === '012012', 'strip: warm, between, distant rows in step order');
const mixed = res.patterns.find((p) => p.key === 'hot_cold').mechanism.steps;
need(types.showsSwing(mixed) && types.swingWords(mixed) === 'Steps 1 and 3 are warm. Step 2 is distant. Step 4 is a limit.' && types.swingRows(mixed).map((r) => r.row).join('') === '0202', 'strip: mixed signals, a limit sits on the distant side and is said as a limit');
const stepBack = res.patterns.find((p) => types.isStepBackPattern(p));
need(stepBack && stepBack.name === 'Asking on after a clear step back', 'mock result: the step-back pattern card');
need(stepBack && stepBack.mechanism.steps[0].type === 'limit' && stepBack.mechanism.steps.slice(1).every((x) => x.type === 'ask') && stepBack.counter_evidence.length >= 1, 'mock step-back pattern: a limit, then asks, and a sign pointing the other way');
const flow = types.stepBackFlow(stepBack);
need(flow && flow.limit.n === 25 && flow.asks.map((x) => x.n).join() === '26,28', 'step-back flow: the limit and the asks after it');
need(!types.isStepBackPattern(res.patterns.find((p) => p.key === 'pressure_loop')) && types.stepBackFlow({ mechanism: { steps: [{ type: 'ask', n: 1 }] } }) === null, 'step-back flow: only for that pattern, and only with a limit and an ask after it');
need(types.messageWords([{ n: 12 }]) === 'message 12' && types.messageWords([{ n: 14 }, { n: 16 }]) === 'messages 14 and 16' && types.messageWords([{ n: 1 }, { n: 2 }, { n: 3 }, { n: 4 }, { n: 5 }]) === 'messages 1, 2, 3 and 2 more', 'step-back flow: message words');
need(/typeLegend/.test(dg) && /dg-chip/.test(dg) && /Type: /.test(dg) && /drawPending/.test(dg), 'diagram: type chip, legend, words and a way to draw at once');
need(/swingStrip/.test(pat) && /flowStrip/.test(pat) && /A limit is stated/.test(pat) && /Asked again after it/.test(pat) && /Warm and distant, step by step/.test(pat), 'patterns: the two strips');

// ---- Screening and In-depth, with the time before running
for (const k of ['claude_cli', 'ollama', 'anthropic']) {
  const e = opt.engines.find((x) => x.key === k);
  need(e.modes?.length === 2 && e.modes[0].key === 'screening' && e.modes[1].key === 'in_depth' && e.modes.every((m) => m.label && m.use_when && m.estimate_per_100_messages_seconds > 0 && m.reads_up_to === 2000 && m.max_messages >= 2000) && e.modes[1].estimate_per_100_messages_seconds > e.modes[0].estimate_per_100_messages_seconds, `mock options: ${k} has Screening and In-depth, each with a use-when line, a time per 100 messages and the 2,000 message limit (reads_up_to)`);
}
need(!opt.engines.find((e) => e.key === 'rules').modes, 'mock options: Rules only has no modes');
const screeningMode = opt.engines[0].modes[0];
need(live.approx(10) === 'less than a minute' && live.approx(44) === 'less than a minute' && live.approx(45) === 'about 1 minute' && live.approx(89) === 'about 1 minute' && live.approx(90) === 'about 2 minutes' && live.approx(175) === 'about 3 minutes' && live.approx(3600) === 'about an hour' && live.approx(7200) === 'more than an hour', 'time words: less than a minute, about N minutes, about an hour');
need(live.modeSeconds(screeningMode, 350) === 42 && live.modeSeconds(screeningMode, 0) === null && live.modeSeconds({}, 350) === null && live.modeSeconds(screeningMode, 1) === 5, 'time: seconds from the number per 100 messages (350 messages in Screening is about 40 seconds, as measured)');
need(live.engineSeconds(opt.engines[0], 'in_depth', 350) > live.engineSeconds(opt.engines[0], 'screening', 350), 'time: In-depth takes longer than Screening');
need(live.defaultMode(opt.engines[0]) === 'screening' && live.defaultMode({}) === 'screening' && live.modesOf({ modes: [{ key: 'a' }, null, {}] }).length === 1, 'modes: Screening is the default and bad entries are skipped');
need(live.modeKey('quick') === 'screening' && live.modeKey('thorough') === 'in_depth' && live.modeKey('in_depth') === 'in_depth' && live.modeLabel('quick') === 'Screening' && live.modeLabel('thorough') === 'In-depth' && live.modeLabel('in_depth') === 'In-depth', 'modes: the old names quick and thorough are the same two choices');
need(/Screening/.test(steps) && /Deep dive/.test(steps) && /seg\('mode'/.test(steps) && /mode: e\.mode/.test(steps), 'the depth, Screening or Deep dive, is chosen on the Sensitivity step; the Engine step shows the time for your chat');
need(/Takes \$\{approx\(engineEstimate\(\)\)\} for your chat/.test(steps) && /The AI needs \$\{approx\(engineEstimate\(\)\)\} for your chat/.test(steps), 'setup and review: the time for your chat is shown before running');
need(!/small-model/.test(steps), 'engine step: no long note about a small local model any more (owner request 2026-11-09)');
need(/engine: \{ key: 'rules', model: null, consent: false, mode: 'screening', tracksModel: null \}/.test(read('js/state.js')), 'state: the mode starts as Screening, and no Tracks model is chosen');
{
  const st = await import('../js/state.js');
  Object.assign(st.S, st.defaults());
  st.S.options = { engines: [{ key: 'claude_cli', available: true, models: [{ id: 'm' }], modes: [{ key: 'in_depth' }, { key: 'screening' }] }], sensitivities: [], contexts: [] };
  need(st.initialEngine(st.S.options).mode === 'screening', 'state: Screening is the starting mode even when the server lists In-depth first');
  Object.assign(st.S, st.defaults());
}

// ---- waiting for the AI: how long is left
need(live.remainingSeconds({ estimate: 180, startedAt: 1000 }, 61000) === 120, 'wait: seconds left from the estimate');
need(live.remainingSeconds({ estimate: 60, startedAt: 0, progress: { done: 10, total: 40 } }, 100000) === 300, 'wait: when the estimate has run out, the progress says how long is left');
need(live.remainingSeconds({ estimate: 60, startedAt: 0 }, 100000) < 0 && live.remainingSeconds({ startedAt: 0 }, 5000) === null && live.remainingSeconds(null) === null, 'wait: late is negative, unknown is null');
need(live.remainingSeconds({ estimate: 600, startedAt: 0, progress: { done: 1, total: 4, eta_seconds: 42 } }, 1000) === 42 && live.remainingSeconds({ estimate: 600, startedAt: 0, progress: { eta_seconds: null } }, 1000) === 599, 'wait: the eta from the server comes first, when it has one');
need(live.progressPercent({ done: 1, total: 4 }) === 25 && live.progressPercent({ percent: 40, done: 1, total: 4 }) === 40 && live.progressPercent(null) === 0 && live.progressPercent({ percent: 150 }) === 100 && live.progressPercent({ done: 0, total: 0 }) === 0, 'meter: the server percent when it has one, else the parts done');
need(live.modeSeconds({ estimate_per_100_messages_seconds: 50, max_messages: 200 }, 5000) === 100 && live.modeSeconds({ estimate_per_100_messages_seconds: 50, max_messages: 200 }, 100) === 50, 'time: a mode that reads at most N messages does not take longer for a longer chat');
need(live.waitText(125) === 'Results will get better in about 2 minutes.' && live.waitText(30) === 'Results will get better in less than a minute.' && live.waitText(10, 0.9) === 'The AI is nearly done.' && live.waitText(10, 0) === 'Results will get better in less than a minute.' && live.waitText(10) === 'Results will get better in less than a minute.' && live.waitText(-30) === 'This is taking a little longer than planned.' && live.waitText(null) === 'Results will get better soon.', 'wait: plain sentences');

// ---- quick results first, then the final ones: what changed
need(live.isPartial({ stage: 'rules' }) && !live.isPartial({ stage: 'final' }) && !live.isPartial({}) && !live.isPartial(null), 'stage: only "rules" is a quick result');
{
  const mk = (id, key, a, b, source = 'rules') => ({ id, key, source, span: { from_n: a, to_n: b }, mechanism: { steps: [{ n: a }, { n: b }] } });
  const hint = (c, n) => ({ category_id: c, evidence: [{ n }] });
  const flag = (key, level, band) => ({ key, risk: { level }, confidence: { band } });
  const quickR = { patterns: [mk('p1', 'pressure_loop', 10, 14), mk('p2', 'push_pull', 6, 18)], hints: [], flags: [flag('a', 3, 'x'), flag('b', 2, 'x'), flag('gone', 1, 'x')] };
  const finalR = { patterns: [mk('p1', 'push_pull', 7, 17, 'both'), mk('p2', 'pressure_loop', 10, 14, 'both'), mk('p3', 'future_faking', 30, 39, 'ai'), mk('p4', 'guilt_cycle', 19, 22, 'ai')],
    hints: [hint('C1', 3), hint('C2', 5), hint('C3', 9)], flags: [flag('a', 3, 'x'), flag('b', 2, 'y'), flag('new', 2, 'x')] };
  const d = live.diffResults(quickR, finalR);
  need(d.hintsAdded === 3 && d.patternsAdded === 2 && d.patternsBacked === 2 && d.flagsAdded === 1 && d.flagsRemoved === 1 && d.flagsChanged === 1, 'diff: counts of hints, patterns, flags');
  need(d.idMap.p1 === 'p2' && d.idMap.p2 === 'p1', 'diff: a pattern is the same when its kind matches and its messages overlap, even when its number changed');
  need(d.newPatterns.join() === 'p3,p4' && d.newFlags.join() === 'new' && d.changedFlags.join() === 'b', 'diff: which cards are new');
  need(live.describeChange({ ...d, flagsAdded: 0, flagsRemoved: 0, flagsChanged: 0, patternsBacked: 0 }) === '3 new hints and 2 patterns were added.', 'change: "3 new hints and 2 patterns were added."');
  need(live.describeChange(d) === '3 new hints, 2 patterns and 1 flag were added. 2 patterns are now backed by the AI too. 1 flag was changed. 1 flag was removed.', 'change: the whole sentence');
  { // a finding that left this level's list but is still in the result (a check moved it to a later level) is "moved", never "removed"
    const gonePattern = mk('p9', 'guilt_cycle', 40, 44, 'both');
    const kept = { ...finalR, candidates: { flags: [...finalR.flags, flag('gone', 4, 'x')], patterns: [...finalR.patterns, gonePattern] } };
    const q2 = { ...quickR, patterns: [...quickR.patterns, mk('q9', 'guilt_cycle', 41, 43)] };
    const m = live.diffResults(q2, kept);
    need(m.flagsRemoved === 0 && m.flagsLater === 1 && m.patternsLater === 1, 'diff: a finding that moved to a later level is not counted as removed');
    need(live.describeChange(m) === '3 new hints, 2 patterns and 1 flag were added. 2 patterns are now backed by the AI too. 1 flag was changed. 1 flag and 1 pattern moved to a higher level. Move the meter to see them.', 'change: moved findings are said to have moved');
    need(live.describeChange({ hintsAdded: 0, patternsAdded: 0, flagsAdded: 0, patternsBacked: 0, flagsChanged: 0, flagsRemoved: 0, flagsLater: 1, patternsLater: 0 }) === '1 flag moved to a higher level. Move the meter to see it.', 'change: one moved flag reads right');
    need(!/dropped|removed/.test(live.describeChange({ ...m, flagsChanged: 0, hintsAdded: 0, patternsAdded: 0, flagsAdded: 0, patternsBacked: 0 })), 'change: nothing is said to be dropped or removed when it only moved');
  }
  need(live.describeChange({ hintsAdded: 1, patternsAdded: 0, flagsAdded: 0, patternsBacked: 0, flagsChanged: 0, flagsRemoved: 0 }) === '1 new hint was added.' && live.describeChange(live.diffResults(finalR, finalR)) === 'The AI found nothing new, so your results stay the same.', 'change: one item reads right, no change says so');
  const stillNote = 'The AI is still reading. These first results use the word rules only, and they will change when the AI is done.';
  const quickNotes = { stage: 'rules', flags: [1], summary: { notes: ['a', stillNote, 'b'], messages_total: 5 } }; const st = live.settled(quickNotes);
  need(st.summary.notes.join('|') === `a|${live.UNFINISHED_NOTE}|b` && st.flags[0] === 1 && st.stage === 'rules' && st.summary.messages_total === 5 && quickNotes.summary.notes[1] === stillNote, 'settled: a stopped or failed run no longer says the AI is still reading (the rest is kept, the original is not changed)');
  need(live.settled(finalR) === finalR && live.settled(null) === null && !/still reading/i.test(live.UNFINISHED_NOTE) && live.settled({ summary: { notes: ['x'] } }).summary.notes[0] === 'x', 'settled: other results and notes are left alone');
  const cf = live.changeFrom(d);
  need(cf.patterns.has('p3') && cf.hints.size === 3 && cf.flags.has('new') && cf.changedFlags.has('b') && cf.idMap.p1 === 'p2', 'change: what the page keeps (tags and id map)');
}
for (const [what, re] of [['the banner says the AI is still reading', /The AI is still reading\./], ['a Stop button that keeps the results', /Stop and keep these results/], ['a progress meter', /role: 'progressbar'/], ['the AI finished note', /The AI finished/], ['the New tag', /New/], ['the stopped note', /You stopped the AI/]]) need(re.test(results + pat), `results: ${what}`);
need(/settled\(S\.result\)/.test(steps) && /settled\(S\.result\)/.test(read('js/app.js')), 'a stopped or failed run settles the first result (steps.js and app.js)');
need(/result_partial/.test(steps) && /estimate_seconds/.test(steps) && /ctx\.swap\(/.test(steps) && /diffResults/.test(steps) && /isPartial/.test(steps), 'run: shows the quick results and swaps in the final ones');
need(!/Stop the AI\?/.test(read('js/app.js')) && !/askToLeave/.test(read('js/app.js')) && /capture\(/.test(read('js/app.js')) && /restore\(/.test(read('js/app.js')) && /function repaint\(/.test(read('js/app.js')), 'app: nothing asks and nothing stops when the person leaves while the AI reads (free navigation), and a swap keeps scroll, open cards and focus');
{
  const keep = read('js/keep.js');
  need(/data-anchor/.test(keep) && /details\[data-key\]/.test(keep) && /data-fkey/.test(keep) && /idMap/.test(keep) && /drawPending/.test(keep), 'keep: scroll place, open cards, focus and moved pattern numbers');
  need(/data-key/.test(pat) && /data-anchor/.test(pat) && /data-anchor/.test(results) && /data-key/.test(results), 'results and patterns: cards carry keys for the swap');
}
need(/result_partial/.test(mockjs) && /estimate_seconds/.test(mockjs) && /stage = 'final'/.test(mockjs) && /quickVersion/.test(mockjs), 'mock: quick results first, then the final ones');
need(res.stage === 'final', 'mock result: stage final');

// ---- Explain this pattern
need(/Explain this pattern/.test(pat) && /openChat\(\{ prefill/.test(pat) && /aria-label': `Explain this pattern: \$\{p\.name\}\$\{where \? `, \$\{where\}` : ''\}`/.test(pat), 'patterns: Explain this pattern button on every card, named for screen readers (the visible words first, then the title and the place; wave 4, PG-06)');
need(/prefill/.test(chat) && /setSelectionRange/.test(chat) && /returnTo/.test(chat) && /Explain the "\$\{top\.name\}" pattern/.test(chat), 'chat: opens with the question in the box, focus goes back, and the results stage has a pattern idea');

// ---- contexts: Customer service is new, Government became Public institutions (and is never shown)
{
  const keys = opt.contexts.map((c) => c.key);
  need(keys.join() === 'general,workplace,customer_service,online_community,private,public_institutions', 'contexts: Customer service and Public institutions, no Government');
  need(!/government/i.test(JSON.stringify(opt.contexts.map((c) => [c.key, c.label]))), 'contexts: Government is never shown, as a key or as a label');
  const cs = opt.contexts.find((c) => c.key === 'customer_service'), pi = opt.contexts.find((c) => c.key === 'public_institutions');
  need(cs.areas.map((a) => a.label).join('|') === 'Complaints|Refunds and returns|Sales and renewals|Technical support|Billing and collections|Onboarding|Escalations|Live chat and social care|VIP and enterprise accounts', 'contexts: the nine Customer service areas');
  need(pi.areas.map((a) => a.label).join('|') === 'Public service desk|Permits and licences|Procurement and contracts|Council and committee meetings|Courts and legal process|Enforcement and inspections|Public consultations|International relations', 'contexts: the eight Public institutions areas');
  need(pi.label === 'Public institutions' && pi.description === 'Offices, councils, courts, agencies and other public bodies.' && cs.label === 'Customer service' && cs.description.length > 10, 'contexts: names and short descriptions');
  need(opt.contexts.every((c) => c.description && (c.key === 'general' ? c.areas.length === 0 : c.areas.length >= 6)), 'contexts: every context has a description and its areas');
  need(/customer_service: 'headset'/.test(steps) && /public_institutions: 'landmark'/.test(steps) && /headset:/.test(read('js/icons.js')), 'context step: an icon for each context');
  need(!/government/.test(steps.replace(/\/\/.*$/gm, '')), 'context step: no Government in the step');
}
// the old key still works when a chat suggestion uses it (the options and the page never show it)
{
  const st = await import('../js/state.js');
  Object.assign(st.S, st.defaults());
  st.S.options = { sensitivities: opt.sensitivities, engines: opt.engines, contexts: opt.contexts, categories: [] };
  st.S.upload = { messages: 40, has_times: false };
  const ap = await import('../js/apply.js');
  need(ap.contextKey('government') === 'public_institutions' && ap.contextKey('workplace') === 'workplace' && ap.CONTEXT_ALIAS.government === 'public_institutions', 'apply: government is an alias of public_institutions');
  const d = ap.applySettings({ context: { key: 'government', areas: ['courts_legal', 'nope'] } });
  need(d.includes('context') && st.S.context.key === 'public_institutions' && st.S.context.areas.join() === 'courts_legal', 'apply: a suggestion with the old key government sets Public institutions');
  need(ap.describeSettings({ context: { key: 'government' } }).join() === 'Context: Public institutions', 'apply: the old key is described by its new name');
  // depth: the old names quick and thorough are the same two choices; a level can be named by key or number
  ap.applySettings({ engine: { key: 'claude_cli', mode: 'thorough' } });
  need(st.S.engine.key === 'claude_cli' && st.S.engine.mode === 'in_depth', 'apply: thorough means In-depth');
  ap.applySettings({ engine: { key: 'claude_cli', mode: 'quick' } });
  need(st.S.engine.mode === 'screening', 'apply: quick means Screening');
  ap.applySettings({ engine: { key: 'claude_cli', mode: 'nonsense' } });
  need(st.S.engine.mode === 'screening', 'apply: an unknown depth changes nothing');
  ap.applySettings({ sensitivity: { level: 3 } });
  need(st.S.sensitivity === 'sensitive', 'apply: a level by number');
  ap.applySettings({ sensitivity: { key: 'very_sensitive' } });
  need(st.S.sensitivity === 'very_sensitive' && ap.describeSettings({ sensitivity: 'sensitive', engine: { key: 'claude_cli', mode: 'thorough' } }).join(' · ') === 'Sensitivity: Level 3 Sensitive · Engine: Claude, In-depth', 'apply: the words say Level 3 Sensitive and In-depth');
  Object.assign(st.S, st.defaults());
  need(st.S.sensitivity === 'balanced' && st.S.engine.mode === 'screening', 'state: Level 2 Balanced and Screening are the start choices');
}

// ---- the sensitivity meter: four levels, two short lines each (js/lens.js has no DOM)
const lens = await import('../js/lens.js');
{
  const L = lens.levelsFrom(opt.sensitivities);
  need(L.map((l) => l.key).join() === 'careful,balanced,sensitive,very_sensitive' && L.map((l) => l.title).join('|') === 'Level 1 Careful|Level 2 Balanced|Level 3 Sensitive|Level 4 Very sensitive', 'levels: four levels, in order, with their titles');
  need(opt.sensitivities.every((l) => l.key && l.level >= 1 && l.title === `Level ${l.level} ${l.label}` && l.shows && l.use_when && l.shows.split(/\s+/).length <= 8 && l.use_when.split(/\s+/).length <= 16), 'levels: Shows and Use it when are two short lines');
  need(lens.valueText(L[1]) === 'Level 2 of 4, Balanced' && lens.valueText(L[3]) === 'Level 4 of 4, Very sensitive', 'levels: the words a screen reader hears');
  need(lens.levelOf('sensitive') === 3 && lens.levelOf('nope') === 2 && lens.keyOfLevel(4) === 'very_sensitive' && lens.keyOfLevel(0) === 'balanced' && lens.keyOfLevel(9) === 'very_sensitive' && lens.DEFAULT_KEY === 'balanced', 'levels: key and number, and Level 2 is the default');
  need(L.map((l) => l.adds).join() === 'Clear,Likely,Early signs,Weak signs' && lens.levelsFrom([{ key: 'balanced', adds: 'Probable' }])[1].adds === 'Probable' && lens.levelsFrom([])[2].adds === 'Early signs', 'levels: the word for the tiny bar, from the server or our own');
  need(lens.levelsFrom([]).length === 4 && lens.levelsFrom(undefined)[0].shows === 'Only clear patterns.' && lens.levelsFrom([{ key: 'balanced', shows: 'also early signs', use_when: 'Shows: nothing' }])[1].shows === 'Also early signs.', 'levels: anything the server leaves out is filled in, and the text is made into a sentence');
  need(lens.levelsFrom([{ key: 'careful', shows: 'Shows: only clear things' }])[0].shows === 'Only clear things.', 'levels: a "Shows:" prefix is not said twice');
  need(!/careful|how careful/i.test(STEP_TITLE('sensitivity')), 'sensitivity step: no "How careful"');
  need(opt.sensitivity_step.title === 'Sensitivity Meter' && opt.sensitivity_step.lead === 'Felixa is always careful. Pick how much it shows.' && /Sensitivity Meter/.test(readFileSync(new URL('../js/ui.js', import.meta.url), 'utf8')), 'sensitivity meter: the heading is "Sensitivity Meter" (also from the server) and About explains it');
}
function STEP_TITLE(k) { const m = new RegExp(`${k}: \\{[^}]*title: '([^']*)'`).exec(steps); return m ? m[1] : ''; }

// ---- every flag, pattern and hint carries min_level, and a run is always made at the widest level
{
  const items = [...res.flags, ...res.patterns, ...res.hints];
  need(items.length >= 15 && items.every((x) => [1, 2, 3, 4].includes(x.min_level)), 'mock result: every flag, pattern and hint has min_level 1 to 4');
  const byConf = (v) => (v >= 0.8 ? 1 : v >= 0.7 ? 2 : v >= 0.6 ? 3 : 4);
  need(res.flags.every((f) => f.min_level === byConf(f.confidence.value)), 'mock result: a flag shows from the level its confidence gives (0.80, 0.70, 0.60, 0.50)');
  need(res.patterns.every((p) => (p.confidence === 'clear' ? p.min_level === 1 : p.confidence === 'possible' ? p.min_level >= 3 : p.min_level >= 2 && p.min_level <= 3)) && res.patterns.filter((p) => p.source === 'ai').every((p) => p.min_level >= 3), 'mock result: clear patterns from Level 1, likely from 2, possible from 3, and a pattern only the AI named never before Level 3');
  need(res.hints.every((x) => x.min_level === { 3: 3, 2: 3, 1: 4 }[x.strength]), 'mock result: a hint shows from the level its strength gives (a hint is weaker than a flag)');
  const t = lens.tallies(res);
  need([1, 2, 3, 4].every((n) => t[n].all === res.level_counts[String(n)] && lens.countAt(res, n) === t[n].all) && t[1].all < t[4].all && [1, 2, 3].every((n) => t[n].all <= t[n + 1].all), 'lens: the items at each level are the level_counts of the server, and a higher level never shows less');
  const rows = [1, 2, 3, 4].map((n) => ({ level: n, all: t[n].all, total: t[n].total }));
  need([1, 2, 3, 4].every((n) => lens.countAt({ level_counts: rows }, n) === t[n].all) && lens.countAt({}, 2) === null && lens.countAt({ level_counts: rows }, 9) === null, 'lens: level_counts as rows (the real server) or as { "1": n } both read');
  need(lens.countsText(lens.tallies(res)) === 'Level 1: 3 · Level 2: 10 · Level 3: 14 · Level 4: 16' || /^Level 1: \d+ · Level 2: \d+ · Level 3: \d+ · Level 4: \d+$/.test(lens.countsText(t)), 'lens: counts per level read "Level 1: 3 · Level 2: 7 · ..."');
  need(lens.hasLens(res) && !lens.hasLens({ flags: [{}], patterns: [], hints: [] }) && !lens.hasLens(null), 'lens: a result without min_level cannot filter');
  need(lens.hasLens({ flags: [], patterns: [], hints: [], level_counts: [{ level: 1, all: 0 }] }) && lens.hasLens({ flags: [], level_counts: { 1: 0, 2: 0 } }) && !lens.hasLens({ flags: [], patterns: [], hints: [], level_counts: [] }) && !lens.hasLens({ flags: [], level_counts: {} }), 'lens: a result with nothing in it still has the meter when the server sent level_counts');
  const v1 = lens.viewAt(res, 1), v4 = lens.viewAt(res, 4);
  need(v1.flags.every((f) => f.min_level === 1) && v1.flags.length === 2 && v1.patterns.length === 1 && v1.hints.length === 0 && v1.pattern_map.length === 1, 'lens: Level 1 shows only what is clear, and the pattern map follows the patterns');
  need(v4.flags.length === res.flags.length && v4.patterns.length === res.patterns.length && v4.hints.length === res.hints.length && v4.pattern_map.length === res.pattern_map.length, 'lens: Level 4 shows everything');
  need([1, 2, 3, 4].every((n) => lens.viewAt(res, n).flags.length === res.flags.filter((f) => f.min_level <= n).length), 'lens: the same filter at every level');
  const old = JSON.parse(JSON.stringify(res)); [...old.flags, ...old.patterns, ...old.hints].forEach((x) => { delete x.min_level; });
  need(lens.viewAt(old, 1).flags.length === old.flags.length && lens.minLevel({}) === 1 && lens.minLevel({ min_level: 9 }) === 1 && lens.minLevel({ min_level: '3' }) === 3, 'lens: an item without min_level (an older server) is always shown');
  // what the page shows by default: in the context and in the questions. total counts those, all counts every item
  const pick = { flag: (f) => f.in_context !== false };
  const tp = lens.tallies(res, pick);
  need(tp[4].flags === res.flags.filter((f) => f.in_context !== false).length && tp[4].all === t[4].all && tp[4].total < tp[4].all && /^\d+ more are outside your context or questions\.$/.test(lens.outsideText(tp[4])) && lens.outsideText(tp[1]) === '', 'lens: the count of what is listed, and a line for what is listed apart');
  const lv = lens.lensAt(res, 2, pick);
  need(lv.main.every((f) => f.in_context) && lv.levels.map((l) => l.count).reduce((a, b) => a + b, 0) === lv.main.length && lv.timeline.length === res.timeline.length && lv.timeline.some((b) => b.count > 0), 'lens: the strength counts and the timeline are drawn again for the level');
  need(lens.itemsText(tp[2]) === `${tp[2].total} items at this level` && lens.itemsText({ total: 1 }) === '1 item at this level' && lens.partsText({ flags: 5, patterns: 3, hints: 3 }) === '5 flags, 3 patterns and 3 hints' && lens.partsText({ flags: 1, patterns: 0, hints: 0 }) === '1 flag', 'lens: "N items at this level" and the parts in plain words');
  // the answers to "What you asked" follow the flags that show
  const fk = (key, v, cats) => ({ key, categories: cats, risk: { value: v, level: Math.round(v), level_name: 'x' }, behaviour: { name: `B ${key}` }, in_context: true, min_level: 1 });
  const R2 = { flags: [fk('a', 4), fk('b', 2)], focus: { answers: [
    { category_id: 'C1', question: 'q1', state: 'found', flag_keys: ['a', 'b'], summary: 'found two', strongest: { level: 4 } },
    { category_id: 'C2', question: 'q2', state: 'found', flag_keys: ['b'], summary: 'found one', strongest: { level: 2 } },
    { category_id: 'C3', question: 'q3', state: 'found', flag_keys: ['a', 'b'], summary: 'both', strongest: { level: 4 } }] } };
  R2.flags[0].min_level = 1; R2.flags[1].min_level = 3;
  const at1 = lens.answersAt(R2, lens.viewAt(R2, 1).flags), at3 = lens.answersAt(R2, lens.viewAt(R2, 3).flags);
  need(at3[0].summary === 'found two' && !at3[0].lens_note, 'answers: nothing changes when every flag shows');
  need(at1[0].flag_keys.join() === 'a' && /1 flag shows for this question at this level\. The strongest is "B a"\./.test(at1[0].summary) && at1[0].lens_note === '1 more shows at a higher level.', 'answers: the sentence is written again for the flags that show, and says how many wait');
  need(at1[1].state === 'nothing_reached_threshold' && at1[1].flag_keys.length === 0 && /Not detected at this level/.test(at1[1].summary) && at1[1].lens_note === '1 flag shows at a higher level.' && at1[1].lens_hint === 'Move the meter up to see more.', 'answers: when no flag shows, it says so (a fact that can be printed) and, apart, what to do (a hint for the screen only)');
  need(lens.isUnconfirmed({ confirmed: false }) && lens.isUnconfirmed({ not_confirmed: true }) && !lens.isUnconfirmed({}) && !lens.isUnconfirmed({ confirmed: true }) && !lens.isUnconfirmed(null) && lens.UNCONFIRMED === 'Not confirmed on a second look', 'lens: "Not confirmed on a second look" for an item In-depth could not confirm');
  need(lens.checkLabel({ confirmed: false }) === 'Not confirmed on a second look' && lens.checkLabel({ confirmed: false, check: { label: 'Not confirmed in its context' } }) === 'Not confirmed in its context' && lens.checkLabel({ check: { label: 'A plain explanation fits too' } }) === 'A plain explanation fits too' && lens.checkLabel({ confirmed: true, check: { label: '' } }) === '' && lens.checkLabel({}) === '' && lens.checkNoteText({ confirmed: false, check: { note: 'The ask was answered.' } }) === 'The ask was answered.' && lens.checkNoteText({ check: { note: 'x' } }) === '', "lens: the tag uses the server's own label (second look, in its context, a plain explanation fits too) and its plain reason");
  // the widest view of a result: the real server keeps only what the chosen level shows in flags, patterns and hints, and sends every item in candidates
  const cand = { ...res, flags: res.flags.filter((f) => f.min_level <= 2), patterns: res.patterns.filter((p) => p.min_level <= 2), hints: [], pattern_map: [], big_picture: { headline: 'two' }, candidates: { flags: res.flags, patterns: res.patterns, hints: res.hints, pattern_map: res.pattern_map, big_picture: { 1: { headline: 'one' }, 2: { headline: 'two' }, 3: { headline: 'three' }, 4: { headline: 'four' } } } };
  const wd = lens.widest(cand);
  need(wd.flags.length === res.flags.length && wd.patterns.length === res.patterns.length && wd.hints.length === res.hints.length && wd.pattern_map.length === res.pattern_map.length && !('candidates' in wd) && wd.big_pictures[3].headline === 'three' && lens.bigAt(wd, 1).headline === 'one' && lens.bigAt(wd, 4).headline === 'four', 'widest: a result with candidates gives the meter every item and a big picture for each level');
  need(lens.widest(res) === res && lens.widest(null) === null && lens.widest(undefined) === undefined && lens.bigAt(res, 2) === res.big_picture && lens.bigAt(null, 1) === null && lens.widest({ flags: [1], candidates: {} }).flags.join() === '1', 'widest: a result without candidates is kept as it is');
  need(lens.hasLens(wd) && lens.viewAt(wd, 1).flags.length === 2 && lens.viewAt(wd, 4).flags.length === res.flags.length, 'widest: the meter goes up as well as down');
  need(/widest\(j\.result\)/.test(steps) && /widest\(j\.result_partial\)/.test(steps), 'run: both the quick and the final result are widened when they arrive');
}

// ---- the meter itself, with a tiny stand-in for the page (keys, pointer, words for a screen reader)
{
  class Nd { }
  class Txt extends Nd { constructor(t) { super(); this.data = String(t); } get textContent() { return this.data; } }
  class El extends Nd {
    constructor(tag) { super(); this.tag = tag; this.attrs = {}; this.kids = []; this.on = {}; this.dataset = {}; this.hidden = false; this.rect = { left: 0, width: 400 }; this.styles = {}; this.focused = 0; const self = this;
      this.style = { setProperty: (k, v) => { self.styles[k] = v; } };
      this.classList = { toggle: (c, on) => { const s = new Set((self.attrs.class || '').split(/\s+/).filter(Boolean)); if (on === undefined ? !s.has(c) : on) s.add(c); else s.delete(c); self.attrs.class = [...s].join(' '); }, add: (c) => self.classList.toggle(c, true), remove: (c) => self.classList.toggle(c, false), contains: (c) => (self.attrs.class || '').split(/\s+/).includes(c) }; }
    set className(v) { this.attrs.class = v; }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
    removeAttribute(k) { delete this.attrs[k]; }
    append(...n) { n.forEach((x) => this.kids.push(x)); }
    addEventListener(e, fn) { (this.on[e] ||= []).push(fn); }
    get lastChild() { return this.kids[this.kids.length - 1]; }
    set textContent(v) { this.kids = [new Txt(v)]; }
    get textContent() { return this.kids.map((k) => k.textContent).join(''); }
    getBoundingClientRect() { return this.rect; }
    focus() { this.focused++; }
    setPointerCapture() {}
    fire(e, ev = {}) { (this.on[e] || []).forEach((fn) => fn({ preventDefault() { this.stopped = true; }, ...ev })); }
  }
  const walk = (n, f) => { f(n); (n.kids || []).forEach((k) => walk(k, f)); };
  const find = (root, pred) => { let hit = null; walk(root, (n) => { if (!hit && n instanceof El && pred(n)) hit = n; }); return hit; };
  const was = { document: globalThis.document, Node: globalThis.Node };                 // put back what was there when this block is done
  globalThis.Node = Nd;
  globalThis.document = { createElement: (t) => new El(t), createTextNode: (t) => new Txt(t), createElementNS: (ns, t) => new El(t) };
  const { levelMeter, levelCard, senseStep, resultsMeter, unconfirmedTag, checkNote } = await import('../js/meter.js');
  const seen = [];
  const m = levelMeter({ levels: opt.sensitivities, value: 'balanced', onChange: (k, l) => seen.push(`${k}:${l.level}`), labelledBy: 'step-title' });
  const sl = find(m.el, (n) => n.attrs.role === 'slider'), hit = find(m.el, (n) => (n.attrs.class || '').includes('lm-hit'));
  need(sl && sl.attrs.tabindex === '0' && sl.attrs['aria-valuemin'] === '1' && sl.attrs['aria-valuemax'] === '4' && sl.attrs['aria-valuenow'] === '2' && sl.attrs['aria-valuetext'] === 'Level 2 of 4, Balanced' && sl.attrs['aria-labelledby'] === 'step-title' && sl.attrs['aria-orientation'] === 'horizontal', 'meter: a slider with four stops, named, and read as "Level 2 of 4, Balanced"');
  const key = (k) => sl.fire('keydown', { key: k });
  key('ArrowRight'); key('ArrowRight'); key('ArrowRight');
  need(seen.join() === 'sensitive:3,very_sensitive:4' && sl.attrs['aria-valuetext'] === 'Level 4 of 4, Very sensitive' && m.get() === 'very_sensitive', 'meter: the right arrow moves up and stops at the last level');
  key('Home'); key('ArrowLeft'); key('End'); key('ArrowDown'); key('PageDown'); key('ArrowUp');
  need(seen.slice(2).join() === 'careful:1,very_sensitive:4,sensitive:3,balanced:2,sensitive:3' && m.get() === 'sensitive', 'meter: Home, End, the other arrows and the page keys');
  const stopped = { prevented: false };
  sl.fire('keydown', { key: 'a', preventDefault() { stopped.prevented = true; } }); sl.fire('keydown', { key: 'ArrowRight', ctrlKey: true, preventDefault() { stopped.prevented = true; } });
  need(!stopped.prevented && m.get() === 'sensitive', 'meter: other keys and shortcuts are left alone');
  const n0 = seen.length; m.set('careful');
  need(seen.length === n0 && m.get() === 'careful' && sl.attrs['aria-valuenow'] === '1', 'meter: set() moves the meter without calling onChange');
  hit.fire('pointerdown', { button: 0, pointerType: 'mouse', clientX: 350, pointerId: 1 });
  need(m.get() === 'very_sensitive' && seen[seen.length - 1] === 'very_sensitive:4' && sl.focused > 0, 'meter: a press anywhere on the meter jumps to that stop (and focuses it)');
  hit.fire('pointermove', { clientX: 60, pointerId: 1 });
  need(m.get() === 'careful' && /%$/.test(find(m.el, (n) => (n.attrs.class || '').includes('lm-rail')).styles['--p']), 'meter: dragging follows the finger');
  hit.fire('pointerup', { pointerId: 1 }); hit.fire('pointermove', { clientX: 350, pointerId: 1 });
  need(m.get() === 'careful', 'meter: after the finger is lifted it stays');
  hit.fire('pointerdown', { button: 2, pointerType: 'mouse', clientX: 350, pointerId: 1 });
  need(m.get() === 'careful', 'meter: a right click does nothing');
  // a finger: a touch that starts a scroll changes nothing; a tap jumps; a sideways drag follows the finger
  m.set('careful'); const t0 = seen.length;
  hit.fire('pointerdown', { pointerType: 'touch', clientX: 350, clientY: 10, pointerId: 7 }); hit.fire('pointercancel', { pointerId: 7, type: 'pointercancel' });
  need(m.get() === 'careful' && seen.length === t0, 'meter: a finger that goes down and then scrolls the page changes nothing');
  hit.fire('pointerdown', { pointerType: 'touch', clientX: 350, clientY: 10, pointerId: 7 }); hit.fire('pointerup', { pointerId: 7, type: 'pointerup', clientX: 351, clientY: 12 });
  need(m.get() === 'very_sensitive' && seen.length === t0 + 1, 'meter: a tap with a finger jumps to that stop');
  hit.fire('pointerdown', { pointerType: 'touch', clientX: 350, clientY: 10, pointerId: 8 }); hit.fire('pointermove', { pointerId: 8, clientX: 40, clientY: 12 }); hit.fire('pointerup', { pointerId: 8, type: 'pointerup', clientX: 40, clientY: 12 });
  need(m.get() === 'careful', 'meter: a sideways drag with a finger follows it');
  hit.fire('pointerdown', { pointerType: 'touch', clientX: 40, clientY: 10, pointerId: 9 }); hit.fire('pointermove', { pointerId: 9, clientX: 44, clientY: 40 });
  need(m.get() === 'careful', 'meter: a small move is not a drag');
  hit.fire('pointercancel', { pointerId: 9, type: 'pointercancel' });
  m.setCounts({ 1: 3, 2: 7, 3: 11, 4: 16 });
  need(sl.attrs['aria-valuetext'] === 'Level 1 of 4, Careful. 3 items' && find(m.el, (n) => (n.attrs.class || '') === 'lm-count').textContent === '3 items', 'meter: with counts, a screen reader also hears how many items the level has');
  m.setCounts(null);
  need(sl.attrs['aria-valuetext'] === 'Level 1 of 4, Careful', 'meter: counts can be taken away');
  // the card under the meter
  const c = levelCard({ levels: opt.sensitivities, value: 'balanced', defaultKey: 'balanced' });
  const txt = (n) => n.kids.map((k) => (k instanceof Txt ? k.data : txt(k))).join('');
  need(/Level 2 Balanced/.test(txt(c.el)) && /Shows: Clear and likely patterns\./.test(txt(c.el)) && /Use it when: A normal check of a chat\./.test(txt(c.el)) && /Default/.test(txt(c.el)), 'card: Shows and Use it when for Level 2, with the Default tag');
  const tag = find(c.el, (n) => (n.attrs.class || '').includes('tag'));
  need(tag.hidden === false, 'card: the Default tag shows on Level 2');
  c.set('very_sensitive');
  need(/Level 4 Very sensitive/.test(txt(c.el)) && /Shows: Also weak signs and guesses\./.test(txt(c.el)) && /Use it when: You want to explore everything and can ignore some false alarms\./.test(txt(c.el)) && tag.hidden === true, 'card: the lines follow the level, and Default goes away');
  const segs = [];
  walk(c.el, (n) => { if (n instanceof El && (n.attrs.class || '').split(/\s+/).includes('lm-ex')) segs.push([n.hidden ? 'hid' : 'on']); });
  need(segs.length === 4 && segs.every((s) => s.includes('on')), 'card: at Level 4 all four short lines show (what each kind of finding is)');
  c.set('careful');
  const segs1 = []; walk(c.el, (n) => { if (n instanceof El && (n.attrs.class || '').split(/\s+/).includes('lm-ex')) segs1.push([n.hidden ? 'hid' : 'on']); });
  need(segs1[0].includes('on') && segs1[1].includes('hid'), 'card: Level 1 shows only the first short line');
  // the step and the results header
  const got = []; const st = senseStep({ levels: opt.sensitivities, value: 'balanced', onChange: (k) => got.push(k), labelledBy: 'step-title' });
  find(st.el, (n) => n.attrs.role === 'slider').fire('keydown', { key: 'End' });
  need(got.join() === 'very_sensitive' && /Level 4 Very sensitive/.test(txt(st.card.el)) && /You can move this later, on the results page/.test(txt(st.el)), 'sense step: the meter moves the card, and says it can be moved later');
  const rm = resultsMeter({ levels: opt.sensitivities, value: 'balanced', onChange: (k) => got.push(`r:${k}`) });
  rm.update('balanced', lens.tallies(res));
  need(/\d+ items? at this level/.test(txt(rm.el)) && /Level 1/.test(txt(rm.el)) && /\d+ items/.test(txt(rm.el)), 'results meter: "N items at this level" and the count under each level');
  need(/Level 1: \d+ · Level 2: \d+ · Level 3: \d+ · Level 4: \d+/.test(txt(rm.el)), 'results meter: the counts of all four levels in one line ("Level 1: 3 · Level 2: 7 · ...") for a screen reader');
  const fx = resultsMeter({ levels: opt.sensitivities, value: 'careful', onChange() {}, fixed: true });
  need(!find(fx.el, (n) => n.attrs.role === 'slider') && /This run used Level 1 Careful\. To see more or less, run it again with another level\./.test(txt(fx.el)), 'results meter: an older server cannot filter, so the page says which level the run used');
  need(unconfirmedTag({ confirmed: false }) && /Not confirmed on a second look/.test(txt(unconfirmedTag({ confirmed: false }))) && unconfirmedTag({}) === null, 'tag: "Not confirmed on a second look" only on an item that failed the second look');
  const ck = { confirmed: false, check: { label: 'Not confirmed in its context', note: 'The ask was answered, agreed or only a question.' } };
  need(/Not confirmed in its context/.test(txt(unconfirmedTag(ck))) && !/second look/.test(txt(unconfirmedTag(ck))) && find(unconfirmedTag(ck), () => true).attrs.title === 'The ask was answered, agreed or only a question.' && /The ask was answered/.test(txt(checkNote(ck))) && checkNote({ confirmed: false }) === null && checkNote({}) === null, 'tag: the server\'s own label, and its plain reason in one line');
  if (was.document === undefined) delete globalThis.document; else globalThis.document = was.document;
  if (was.Node === undefined) delete globalThis.Node; else globalThis.Node = was.Node;
}
need(/<link rel="stylesheet" href="css\/meter\.css">/.test(idx), 'meter.css is linked in index.html');
{
  const meterJs = read('js/meter.js'), meterCss = read('css/meter.css');
  need(/role: 'slider'/.test(meterJs) && /aria-valuetext/.test(meterJs) && /'Home'/.test(meterJs) && /'End'/.test(meterJs) && /pointerdown/.test(meterJs) && /setPointerCapture/.test(meterJs), 'meter: slider role, valuetext, Home and End, pointer');
  need(/touch-action: pan-y/.test(meterCss) && /prefers-reduced-motion|--ease/.test(meterCss + base) && /forced-colors/.test(meterCss) && /max-width: 520px/.test(meterCss) && /brand-grad/.test(meterCss), 'meter css: touch friendly, narrow screens, forced colours, the Felixa gradient');
  const rules = meterCss.replace(/\/\*[\s\S]*?\*\//g, '');
  need(!/#[0-9a-f]{3,6}\b/i.test(rules.replace(/color-mix/g, '')), 'meter css: only tokens, so light and dark both work');
  need(/lm-thumb[^}]*44px/.test(meterCss), 'meter css: the thumb is 44 px (touch target)');
}
// ---- the results page: the meter in the header filters without a new run, and the old words are gone
{
  need(/resultsMeter\(/.test(results) && /function setLevel\(/.test(results) && /lensAt\(R/.test(results) && /S\.sensitivity = key/.test(results) && /lens\.update\(/.test(results), 'results: the meter in the header moves S.sensitivity and filters');
  need(!/api\.analyse|startRun/.test(results), 'results: moving the meter never runs anything again');
  need(/tallies\(R, pick\)/.test(results) && /No flags at this level\./.test(results) && /No hints at this level\./.test(read('js/results.js')) && /No patterns at this level\./.test(pat) && /Show Level/.test(results + pat), 'results: an honest empty state when the level hides everything, with a button to the next level');
  need(/Flags by strength/.test(results) && !/Flags by level/.test(results) && /'Strength'/.test(results) && !/Levels to show/.test(results), 'results: the 1 to 5 scale is called strength, so "Level" is only the meter');
  need(/level_shown/.test(results) && /Shown at \$\{levelInfo/.test(results), 'results: the saved file and the printed report say which level was shown');
  need(/unconfirmedTag\(f\)/.test(results) && /unconfirmedTag\(x\)/.test(results) && /unconfirmedTag\(p\)/.test(pat) && /checkNote\(f\)/.test(results) && /checkNote\(x\)/.test(results) && /checkNote\(p\)/.test(pat), 'results: Not confirmed on a second look, with its reason, on a flag, a hint and a pattern');
  need(/levelNote/.test(results) && /lensOn && levelNote\(n\)/.test(results), 'results: the server notes that name the chosen level are not shown once the meter can move (the meter says it live)');
  const code = (f) => read(f).replace(/\/\/.*$/gm, '').replace(/\/\*[\s\S]*?\*\//g, '');
  const gone = [/How careful should Felixa be/i, /How thorough should the AI be/i, /'Thorough'|"Thorough"/, /label: 'Quick'|"label": "Quick"/, /Shows a flag when we are/i, /Very sensitive also shows patterns marked Possible/i, /\bshow_from\b/];
  for (const f of ['js/steps.js', 'js/results.js', 'js/patterns.js', 'js/live.js', 'js/state.js', 'js/mock.js', 'js/ui.js', 'js/meter.js', 'js/lens.js', 'js/chat.js', 'js/apply.js']) for (const re of gone) need(!re.test(code(f)), `old name gone from ${f}: ${re}`);
  for (const re of gone.slice(0, 5)) need(!re.test(read('mock/options.json')) && !re.test(read('mock/result.json')), `old name gone from the mock data: ${re}`);
  need(/Use Level 3 when something feels off/.test(mockjs), 'mock chat: the chat can say "Use Level 3 when something feels off"');
  need(/DEPTH = \{ quick: 'screening', thorough: 'in_depth' \}/.test(mockjs) && /min_level/.test(mockjs) && /level_counts/.test(mockjs) && /candidates/.test(mockjs) && /checkThem/.test(mockjs) && /lens/.test(mockjs) && /flat/.test(mockjs), 'mock: like the real server (the chosen level in the lists, every item in candidates, level_counts as rows), a flat and an older-server switch, and the checks');
}
// ---- the AI reads every message, up to 2,000 per run, and the page says so plainly
{
  need(/aiLimit\(drawEst\)/.test(steps) && /aiLimit\(\(\) =>/.test(steps) && /api\.estimate\(body\)/.test(steps) && /The AI reads up to \$\{lim\.cap\.toLocaleString\(\)\} messages per run/.test(steps) && /Use the latest \$\{n\}/.test(steps) && /modeReads/.test(steps), 'volume, engine and review: a chat longer than 2,000 gets a plain notice (the server says how many have something to read) and a button for the latest 2,000');
  need(/estimate: \(body\) => request\('POST', '\/api\/estimate'/.test(read('js/api.js')) && /POST \/api\/estimate/.test(mockjs), 'api: the estimate route, in the mock too');
  need(live.modeReads({ reads_up_to: 2000, max_messages: 2106 }) === 2000 && live.modeReads({ max_messages: 1500 }) === 1500 && live.modeReads({}) === 2000 && live.AI_CAP === 2000 && live.modeSeconds(screeningMode, 5000) === live.modeSeconds(screeningMode, screeningMode.max_messages), 'time: more messages than the line stops at take no longer');
  need(live.modeSeconds(screeningMode, 100, 'sonnet') > live.modeSeconds(screeningMode, 100, 'haiku') && live.modeSeconds(screeningMode, 100, 'nope') === live.modeSeconds(screeningMode, 100) && live.engineSeconds(opt.engines[0], 'in_depth', 350, 'sonnet') > live.engineSeconds(opt.engines[0], 'in_depth', 350, 'haiku'), 'time: a slower model takes longer (by_model)');
  const t = live.modeText(screeningMode);
  need(t.use === 'A precise first look at the whole chat.' && live.modeText(opt.engines[0].modes[1]).use === 'A slower second look for decisions that matter.' && live.modeText({ key: 'in_depth' }).use === 'A slower second look for decisions that matter.', 'modes: one line each on when to use it (from the server, else our own)');
}

// the front end README describes the meter, the depth cards, the limit and the mock switches
{
  const readme = read('README-front.md');
  need(/js\/meter\.js/.test(readme) && /js\/lens\.js/.test(readme) && /css\/meter\.css/.test(readme) && /## The sensitivity meter/.test(readme) && /## The meter on the results page/.test(readme) && /## Screening and In-depth/.test(readme), 'README-front.md describes the meter, the lens, the depth cards and their files');
  need(/`lens=0`/.test(readme) && /`flat=1`/.test(readme) && /msgs=3500/.test(readme) && /candidates/.test(readme) && /POST \/api\/estimate/.test(readme) && /check\.label/.test(readme) && /level_counts/.test(readme), 'README-front.md describes the contract the page reads (candidates, level_counts, check, estimate) and the mock switches');
  need(!/Quick and Thorough|four Sensitivity cards|show_from. is shown/.test(readme), 'README-front.md: the old names are gone');
}

// ---- pictures of a chat: choosing, reading and checking the text (the checks are in tests/ocr_checks.mjs)
await (await import('./ocr_checks.mjs')).ocrChecks({ need, read, root });

// ---- review and teaching: the closed lists, the keys, the numbers and the fake store (the checks are in tests/review_checks.mjs)
await (await import('./review_checks.mjs')).reviewChecks({ need, read, root, ratio });

// ---- the fixes after the audit: letting go of the run and the upload, the words, the lost upload (the checks are in tests/audit_checks.mjs)
await (await import('./audit_checks.mjs')).auditChecks({ need, read, root });

// ---- the second wave of fixes: one upload is kept, a delete that failed is never "deleted", a run stops when the person leaves, the shared words, the printed report (the checks are in tests/wave2_checks.mjs)
await (await import('./wave2_checks.mjs')).wave2Checks({ need, read, root });

// ---- the third wave of fixes: the Focus hint, names in <bdi>, the logo, picture text that is let go of with a retry, the key errors, the hand-off words, the Ask Felixa tick (the checks are in tests/wave3_checks.mjs)
await (await import('./wave3_checks.mjs')).wave3Checks({ need, read, root });

// ---- the fourth wave of fixes: a finger on the meter, labels two by two, names of buttons, the tick words, one Stop dialog, big text in the style sheets, the words about names (the checks are in tests/wave4_checks.mjs)
await (await import('./wave4_checks.mjs')).wave4Checks({ need, read, root });

// ---- the Focus step's "none" and fold, the model that reads the tracks, "Not detected", the Empathy window (the checks are in tests/window_checks.mjs)
await (await import('./window_checks.mjs')).windowChecks({ need, read, root });

// ---- free navigation: the earlier results of a chat, nothing asks and nothing stops, every step can be reached (the checks are in tests/nav_checks.mjs)
await (await import('./nav_checks.mjs')).navChecks({ need, read, root });

// ---- the teaching files from the Tracks: the tick, the section, the words, the style sheet and the fake server (the checks are in tests/teach_checks.mjs)
await (await import('./teach_checks.mjs')).teachChecks({ need, read, root });

// ---- the minimums for a direction, which AI reads the tracks, Incognito (the checks are in tests/settings_checks.mjs)
await (await import('./settings_checks.mjs')).settingsChecks({ need, read, root });

// ---- the time and the price on the page against the server's own sums, for every engine, depth, chat length and combination of tracks (the checks are in tests/live_checks.mjs; the grid is written by tests/test_estimate_grid.py)
await (await import('./live_checks.mjs')).liveChecks({ need, root });

console.log(bad ? `${bad} problem(s)` : 'ok: front end static checks passed');
process.exit(bad ? 1 : 0);
