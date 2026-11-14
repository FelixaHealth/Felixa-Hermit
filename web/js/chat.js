// Ask Felixa: a small helper chat with two jobs only.
//   1. Help choose how to run the analysis (and set the choices when asked).
//   2. Explain the results and answer questions about them.
// It uses an AI engine: the one picked in the Engine step, else the default one that is available.
// Docked on wide screens, a full-height sheet on narrow ones. Nothing is stored: messages live in memory only.
import { h, mount, nextId } from './dom.js';
import { icon } from './icons.js';
import { S, defaultModel, isCloud } from './state.js';
import { api } from './api.js';
import { describeError } from './errors.js';
import { announce, toast } from './ui.js';
import { applySettings, describeSettings } from './apply.js';
import { minLevel, levelOf } from './lens.js';
import { RV, REVIEW_IDEA, REVIEW_HELP, asksAboutReview } from './review_core.js';
import { epochNow } from './forget.js';
import { shownTarget, shownKept, forgetKept } from './kept.js';
import { holdBack } from './review_kit.js';
import { chatTick, CHAT_ASK_PLACEHOLDER, CHAT_LANG_NOTE } from './wording.js';

const MAX_CHARS = 1000;
const dockMq = matchMedia('(min-width: 1100px)');
// At most three ideas, and they change with the stage.
export const IDEAS = {
  setup: ['Help me choose my settings', 'Which question should I ask?', 'How many messages should I use?'],
  results: ['Explain my results', 'What should I look at first?', 'Why was the top pattern flagged?'],
};
let built = false, launcher, panel, log, input, sendBtn, sugg, statusEl, form, countEl, opts = {};

const docked = () => dockMq.matches;
// The server only knows the results while the job is kept (a stopped job is forgotten), so the chat is in the results stage only with a job id.
// The talk is about the result that is shown (kept.js, shownTarget): the newest one, or an earlier one that is looked at while a run goes on.
const stage = () => { const t = shownTarget(); return t.result && t.jobId ? 'results' : 'setup'; };

function greeting() {
  const t = shownTarget();
  const lines = !S.upload
    ? ['Hi, I am Felixa.', 'Add a chat first, then I can help you pick your settings.']
    : t.result && t.jobId
      ? (t.running ? ['Hi, I am Felixa. Quick results are ready.', 'The AI is still reading, so they may change. Ask me what they mean.'] : ['Hi, I am Felixa. Your results are ready.', 'Ask me what they mean.'])
      : t.result
        ? ['Hi, I am Felixa.', 'The run was stopped, so I cannot explain these results. I can help you pick your settings for a new run.']
        : ['Hi, I am Felixa. I can help you pick your settings.', 'Tap a button, or type your own question.'];
  return { role: 'assistant', local: true, text: lines.join('\n\n'), stage: stage() };
}

/* ---------- which AI answers ---------- */
// The engine from the Engine step, else the default one that is available (Claude testing only, then Ollama). Word rules (no AI) cannot chat.
export function chatEngine() {
  const engines = S.options?.engines || [], ok = (k) => engines.find((e) => e.key === k && e.available);
  let key = null, model = null;
  const cur = S.engine;
  if (cur.key !== 'rules' && ok(cur.key)) { key = cur.key; model = cur.model; }
  else if (ok('claude_cli')) { key = 'claude_cli'; model = defaultModel(ok('claude_cli')); }
  else if (ok('ollama')?.models?.length) { key = 'ollama'; model = defaultModel(ok('ollama')); }
  if (S.chat.simple || !key) return { key: 'rules', model: null, cloud: false, ready: true, templates: true };
  const cloud = isCloud(key);
  const ready = !cloud || S.chat.consent || (S.engine.key === key && S.engine.consent);
  // the tick: the server's words win (chat_consent_text of the engine, when it sends them), else the same words from wording.js
  const tick = cloud ? String(engines.find((e) => e.key === key)?.chat_consent_text || chatTick(key)) : '';
  return { key, model, cloud, ready, templates: false, tick, incognito: S.incognito !== false };
}
const engineBody = (e) => (e.key === 'rules' ? { key: 'rules' } : { key: e.key, ...(e.model ? { model: e.model } : {}), ...(e.cloud ? { consent_cloud: true } : {}), ...(e.incognito ? { incognito: true } : {}) });

function drawStatus() {
  if (!built) return;
  const e = chatEngine();
  if (e.templates) {
    mount(statusEl, h('p', { class: 'chat-note' }, S.chat.simple ? 'AI is off, so my answers are simple.' : 'No AI is on, so my answers are simple.'));
  } else if (!e.ready) {
    const id = nextId('chat-ok');
    const box = h('input', { type: 'checkbox', id, on: { change: () => { S.chat.consent = box.checked; drawStatus(); if (box.checked) input.focus({ preventScroll: true }); } } });
    mount(statusEl, h('div', null,
      h('label', { class: 'chat-consent', for: id }, box, h('span', null, e.tick)),
      h('button', { class: 'btn btn-ghost btn-sm', type: 'button', style: { 'margin-top': '8px' }, on: { click: () => { S.chat.simple = true; drawStatus(); } } }, 'Use simple answers instead')));
  } else mount(statusEl);
  const ready = chatEngine().ready;
  input.disabled = !ready; sendBtn.disabled = !ready || S.chat.pending;
  input.placeholder = ready ? CHAT_ASK_PLACEHOLDER : 'Tick the box above to start';
  drawIdeas();
}

/* ---------- rendering ---------- */
function paragraphs(text) {
  const out = [], isLi = (l) => /^[-*•]\s+/.test(l);
  for (const block of String(text || '').split(/\n{2,}/)) {
    let para = [], items = [];
    const flush = () => {
      if (para.length) out.push(h('p', null, para.join(' ')));
      if (items.length) out.push(h('ul', { class: 'chat-ul' }, items.map((l) => h('li', null, l.replace(/^[-*•]\s+/, '')))));
      para = []; items = [];
    };
    for (const l of block.split('\n').map((x) => x.trim()).filter(Boolean)) {
      if (isLi(l)) { if (para.length && !items.length) flush(); items.push(l); } else { if (items.length) flush(); para.push(l); }
    }
    flush();
  }
  return out;
}
function applyBlock(m) {
  const lines = describeSettings(m.settings);
  if (!lines.length) return null;
  if (m.applied) return h('p', { class: 'chat-done' }, icon('check'), 'Done. Your setup is updated.');
  return h('div', { class: 'chat-apply' },
    h('p', { class: 'chat-apply-list' }, lines.join(' · ')),
    h('button', { class: 'btn btn-primary btn-sm', type: 'button', on: { click: () => useSettings(m) } }, icon('check'), 'Use these settings'));
}
function bubble(m) {
  if (m.role === 'user') return h('div', { class: 'msg user' }, h('div', { class: 'bubble' }, h('span', { class: 'sr-only' }, 'You: '), m.text));
  const body = [h('span', { class: 'sr-only' }, 'Felixa: '), ...paragraphs(m.text)];
  if (m.settings) body.push(applyBlock(m));
  if (m.simple) body.push(h('p', { class: 'chat-meta' }, 'No AI answered, so this is a simple answer.'));
  const el = h('div', { class: `msg bot${m.error ? ' err' : ''}` },
    h('span', { class: 'avatar', 'aria-hidden': 'true' }, h('img', { src: 'assets/felixa-mark.png', alt: '', width: '14', height: '17' })),
    h('div', { class: 'bubble' }, body));
  m.el = el;
  return el;
}
function scrollEnd() { log.scrollTop = log.scrollHeight; }
function addMsg(m) { S.chat.messages.push(m); log.append(bubble(m)); scrollEnd(); }
function redrawAll() {
  if (!built) return;
  if (!S.chat.messages.length) S.chat.messages.push(greeting());
  mount(log, S.chat.messages.map(bubble));
  drawStatus(); if (S.chat.messages.length > 1) scrollEnd();
}
// The ideas for the stage. In the results stage, one of them explains the strongest pattern (by its name, so the chat can find it).
function stageIdeas() {
  if (stage() !== 'results') return IDEAS.setup.slice();
  const R = shownTarget().result;
  if (R?.focus?.none) return ['Explain my results', 'What can Felixa not do?'];          // no category was read: no pattern, flag or hint to ask about
  const lv = levelOf(S.sensitivity), pats = (Array.isArray(R?.patterns) ? R.patterns : []).filter((p) => minLevel(p) <= lv);           // only a pattern the meter shows now
  const top = pats.find((p) => p.in_focus !== false) || pats[0];
  const out = top ? ['Explain my results', `Explain the "${top.name}" pattern`, 'What should I look at first?'] : IDEAS.results.slice();
  // when there are hints, one idea explains them (stage ideas stay at three)
  if (Array.isArray(R?.hints) && R.hints.some((x) => minLevel(x) <= lv) && !out.includes('What are the hints?')) out[2] = 'What are the hints?';
  return out;
}
function ideas() {
  const s = S.chat.sugg;
  const list = s && s.stage === stage() && s.list.length ? s.list : stageIdeas();
  const out = list.slice(0, 3);
  if (RV.enabled && stage() === 'results' && !shownKept() && !shownTarget().result?.focus?.none && !out.includes(REVIEW_IDEA)) out.push(REVIEW_IDEA);        // one more idea in the results stage: how to review
  return out;
}
function drawIdeas() {
  const off = S.chat.pending || !chatEngine().ready;
  mount(sugg, h('div', { class: 'chat-chips', role: 'group', 'aria-label': 'Ideas' }, ideas().map((t) => h('button', { class: 'chat-chip', type: 'button', disabled: t === REVIEW_IDEA ? S.chat.pending : off, on: { click: () => send(t) } }, t))));
}

function useSettings(m) {
  const changed = applySettings(m.settings);
  if (!changed.length) { toast('Those settings could not be used here.'); return; }
  m.applied = true;
  m.el.replaceWith(bubble(m));
  opts.onApply?.(changed);
  announce('Your setup is updated.');
  toast(S.result ? 'Settings updated. Run again to use them.' : 'Your setup is updated.');
}

/* ---------- sending ---------- */
let typing = null;
async function send(text) {
  text = String(text || '').trim();
  if (RV.enabled && !S.chat.pending && (text === REVIEW_IDEA || (stage() === 'results' && asksAboutReview(text)))) {   // how to review is fixed text: no model is asked, so no cloud tick is needed either
    addMsg({ role: 'user', text }); addMsg({ role: 'assistant', local: true, text: REVIEW_HELP });
    input.value = ''; S.chat.draft = ''; S.chat.sugg = null; autosize(); updateCount(); drawIdeas();
    return;
  }
  const eng = chatEngine();
  if (!text || S.chat.pending || !eng.ready) return;
  text = text.slice(0, MAX_CHARS);
  const history = S.chat.messages.filter((m) => !m.local && !m.error).slice(-10).map((m) => ({ role: m.role, text: String(m.text).slice(0, MAX_CHARS) }));
  addMsg({ role: 'user', text });
  input.value = ''; S.chat.draft = ''; autosize(); updateCount();
  S.chat.pending = true; sendBtn.disabled = true; drawIdeas();
  typing = h('div', { class: 'msg bot typing' }, h('span', { class: 'avatar', 'aria-hidden': 'true' }, h('img', { src: 'assets/felixa-mark.png', alt: '', width: '14', height: '17' })), h('div', { class: 'bubble' }, h('span', { class: 'dots', 'aria-hidden': 'true' }, h('i'), h('i'), h('i')), h('span', { class: 'sr-only' }, 'Felixa is thinking')));
  log.append(typing); scrollEnd(); log.setAttribute('aria-busy', 'true');
  const body = { message: text, history, engine: engineBody(eng) };
  if (eng.templates) body.ai = false;
  if (S.upload?.upload_id) body.upload_id = S.upload.upload_id;
  const target = shownTarget();
  if (target.result && target.jobId) body.job_id = target.jobId;
  const asked = epochNow();                                              // if the chat is let go of while the answer is on its way (Delete my upload, Use a different chat), the answer is not shown
  try {
    const res = await api.chat(body);
    typing.remove();
    if (asked === epochNow()) {
      const st = res.settings && typeof res.settings === 'object' && S.upload ? res.settings : null;
      addMsg({ role: 'assistant', text: String(res.reply || ''), settings: st && describeSettings(st).length ? st : null, simple: !!res.limited || res.used?.engine === 'rules' });
      S.chat.sugg = { stage: stage(), list: Array.isArray(res.suggestions) ? res.suggestions.map(String).filter(Boolean).slice(0, 3) : [] };
    }
  } catch (e) {
    typing.remove();
    if (e && e.code === 'job_not_found' && target.readOnly && forgetKept(target.jobId)) { opts.onForgot?.(); }          // the server has let go of that earlier result: its tab goes
    if (asked === epochNow()) {
      const d = describeError(e);
      addMsg({ role: 'assistant', error: true, text: `${d.title}. ${d.text}` });
    }
  }
  typing = null; log.removeAttribute('aria-busy');
  S.chat.pending = false; drawStatus();
  if (panel.contains(document.activeElement) || !document.activeElement || document.activeElement === document.body) input.focus({ preventScroll: true });
}

function autosize() { input.style.setProperty('height', 'auto'); const cap = parseFloat(getComputedStyle(input).maxHeight) || 132; input.style.setProperty('height', `${Math.min(input.scrollHeight, cap)}px`); }          // the cap is max-height of chat.css (8.25 rem, so it follows the text size)
function updateCount() {
  const n = input.value.length;
  countEl.textContent = n > MAX_CHARS - 150 ? `${n} of ${MAX_CHARS}` : '';
}

/* ---------- open / close ---------- */
const pageParts = () => [...document.querySelectorAll('.topbar, .area-bar, .privacy-strip, .shell, .footer, .skip')];
let giveBack = null;          // what to call when the sheet closes: the history entry that it holds goes (review_kit.holdBack)
function applyMode() {
  const open = S.chat.open;
  const dk = open && docked();
  document.body.classList.toggle('chat-docked', dk);
  document.body.classList.toggle('chat-sheet', open && !docked());
  panel.setAttribute('role', dk ? 'complementary' : 'dialog');
  if (dk) panel.removeAttribute('aria-modal'); else panel.setAttribute('aria-modal', 'true');
  // On the sheet the page behind is inert, so focus and the screen reader stay inside the chat.
  pageParts().forEach((n) => { if (open && !docked()) n.setAttribute('inert', ''); else n.removeAttribute('inert'); });
  const sheet = open && !docked();          // the sheet covers the page, so the Back button closes it and nothing else moves; docked beside the page it holds no history entry
  if (sheet && !giveBack) giveBack = holdBack(() => closeChat());
  else if (!sheet && giveBack) { const r = giveBack; giveBack = null; r(); }
  opts.onDock?.();
}
// The question waits in the box until the person sends it. It also waits while the cloud tick is still needed.
function setDraft(text) {
  S.chat.draft = String(text || '').slice(0, MAX_CHARS);
  input.value = S.chat.draft; autosize(); updateCount();
}
let returnTo = null;
// o.prefill: a question to put in the box (not sent). o.from: the button that opened the chat, so focus can go back to it.
export function openChat(o = {}) {
  if (!built) return;
  returnTo = o.from || null;
  const only = S.chat.messages.length <= 1 && (!S.chat.messages.length || S.chat.messages[0].local);
  if (only) S.chat.messages = [greeting()];
  if (!S.chat.open) { S.chat.open = true; }
  redrawAll();
  panel.hidden = false; launcher.hidden = true;
  applyMode();
  if (o.prefill) setDraft(o.prefill); else if (S.chat.draft && !input.value) setDraft(S.chat.draft);
  if (S.chat.messages.length > 1) scrollEnd();
  const ready = chatEngine().ready;
  (ready ? input : statusEl.querySelector('input') || input).focus({ preventScroll: true });
  if (ready && o.prefill) input.setSelectionRange(input.value.length, input.value.length);
  announce(o.prefill ? (ready ? 'Ask Felixa opened. Your question is ready. Press Enter to send it.' : 'Ask Felixa opened. Tick the box to use the AI, then send your question.') : 'Ask Felixa opened.');
}
export function closeChat(returnFocus = true) {
  if (!built || !S.chat.open) return;
  S.chat.open = false;
  panel.hidden = true; launcher.hidden = false;
  applyMode();
  if (returnFocus) (returnTo && returnTo.isConnected ? returnTo : launcher).focus({ preventScroll: true });
  returnTo = null;
  announce('Ask Felixa closed.');
}

function onKey(e) {
  if (e.key === 'Escape' && S.chat.open && panel.contains(document.activeElement)) { e.stopPropagation(); closeChat(); return; }
  if (e.key === 'Tab' && S.chat.open && !docked()) {
    const f = [...panel.querySelectorAll('button:not([disabled]), textarea:not([disabled]), input:not([disabled]), [href]')].filter((n) => n.offsetParent !== null);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
}

function measureTopbar() {
  const t = document.querySelector('.topbar');
  if (t) document.documentElement.style.setProperty('--topbar-h', `${Math.round(t.getBoundingClientRect().height)}px`);
}

// Called when something changes the stage (results arrive, a chat is loaded or removed): refresh the greeting and the ideas.
export function refreshChat() {
  if (!built) return;
  const only = S.chat.messages.length <= 1 && (!S.chat.messages.length || S.chat.messages[0].local);
  if (only) S.chat.messages = [greeting()];
  redrawAll();
}

export function initChat(options = {}) {
  if (built) return;
  opts = options;
  const root = document.getElementById('chat-root');
  const tid = nextId('chat'), inId = nextId('chat-in'), langId = nextId('chat-lang');

  launcher = h('button', { class: 'chat-launcher', type: 'button', 'aria-haspopup': 'dialog', 'aria-label': 'Ask Felixa', on: { click: () => openChat() } },
    h('span', { class: 'launch-mark', 'aria-hidden': 'true' }, h('img', { src: 'assets/felixa-mark.png', alt: '', width: '16', height: '20' })),
    h('span', { class: 'chat-launcher-label' }, 'Ask Felixa'));

  log = h('div', { class: 'chat-log', role: 'log', 'aria-live': 'polite', 'aria-relevant': 'additions', 'aria-label': 'Conversation with Felixa', tabindex: '0' });
  sugg = h('div', { class: 'chat-sugg' });
  statusEl = h('div', { class: 'chat-status' });
  input = h('textarea', { class: 'input chat-input', id: inId, rows: '1', maxlength: String(MAX_CHARS), placeholder: CHAT_ASK_PLACEHOLDER, 'aria-label': 'Your message to Felixa', 'aria-describedby': langId,
    on: { input: () => { S.chat.draft = input.value; autosize(); updateCount(); }, keydown: (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(input.value); } } } });
  sendBtn = h('button', { class: 'btn btn-primary btn-icon chat-send', type: 'submit', 'aria-label': 'Send' }, icon('send'));
  countEl = h('span', { class: 'chat-count', 'aria-hidden': 'true' });
  form = h('form', { class: 'chat-form', on: { submit: (e) => { e.preventDefault(); send(input.value); } } }, input, sendBtn);

  panel = h('section', { class: 'chat-panel', id: 'chat-panel', 'aria-labelledby': tid, hidden: true, on: { keydown: onKey } },
    h('header', { class: 'chat-head' },
      h('span', { class: 'logo-tile sm', 'aria-hidden': 'true' }, h('img', { src: 'assets/felixa-mark.png', alt: '', width: '20', height: '25' })),
      h('h2', { id: tid }, 'Ask Felixa'),
      h('button', { class: 'btn btn-ghost btn-icon', type: 'button', 'aria-label': 'Close chat', on: { click: () => closeChat() } }, icon('x'))),
    statusEl,
    log,
    sugg,
    h('div', { class: 'chat-compose' }, form, countEl,
      h('p', { class: 'chat-foot', id: langId, 'data-lang-note': '' }, CHAT_LANG_NOTE)));          // read out with the box: "Ask in English. ..."

  mount(root, launcher, panel);
  built = true;
  measureTopbar();
  addEventListener('resize', () => { measureTopbar(); if (S.chat.open) applyMode(); });
  { const bar = document.querySelector('.topbar'); if (bar && typeof ResizeObserver === 'function') new ResizeObserver(() => measureTopbar()).observe(bar); }   // a bigger text size makes the header taller without a resize
  dockMq.addEventListener?.('change', () => { if (S.chat.open) applyMode(); });
  document.addEventListener('ptb:reset', () => { panel.hidden = true; launcher.hidden = false; applyMode(); redrawAll(); });
  // the engine, the upload or the results changed: the status line and the ideas follow
  document.addEventListener('ptb:engine', () => { if (S.chat.open) drawStatus(); });
  redrawAll();
  const q = new URLSearchParams(location.search);
  const want = q.get('chat');
  if (want === 'open' || want === 'demo') {
    if (want === 'demo') {
      import('./mock.js').then((m) => {
        S.chat.messages = [greeting()]; m.chatDemo?.(S.chat.messages, S);
        S.chat.sugg = { stage: stage(), list: ['What should I look at first?', 'How many messages should I use?'] };
        openChat();
      });
    } else openChat();
  }
}
