// Applies the settings Felixa suggests in the chat onto the setup state.
// The shapes are the same as the POST /api/analyse body. Anything unknown or not allowed is skipped, never guessed.
import { S, optionOf, defaultModel } from './state.js';
import { cats } from './categories.js';
import { modesOf, defaultMode, modeKey, modeLabel } from './live.js';
import { keyOfLevel } from './lens.js';
import { clearTracksModel } from './settings_core.js';

export const MAX_MESSAGES = 20000;
// Old names that still work: Government became Public institutions. They are never shown, only understood.
export const CONTEXT_ALIAS = { government: 'public_institutions' };
export const contextKey = (k) => CONTEXT_ALIAS[k] || k;
const isObj = (x) => x && typeof x === 'object' && !Array.isArray(x);
const int = (x) => (Number.isFinite(Number(x)) && Number(x) === Math.floor(Number(x)) ? Number(x) : null);

// The level a suggestion names: a key ("sensitive"), { key } or { level: 3 }.
function sensKey(x) {
  if (isObj(x)) return typeof x.key === 'string' ? x.key : (int(x.level) >= 1 ? keyOfLevel(int(x.level)) : null);
  return typeof x === 'string' ? x : null;
}

// Returns null when the text is a good number, else a friendly message.
export function checkCount(raw, max) {
  const t = String(raw ?? '').trim();
  if (!t) return 'Type how many messages Felixa should read.';
  if (!/^\d+$/.test(t) || Number(t) < 1) return 'Please type a whole number, 1 or more.';
  if (Number(t) > max) return max === MAX_MESSAGES ? `The most Felixa can read at once is ${max.toLocaleString()}.` : `There are only ${max.toLocaleString()} messages here, so please pick ${max.toLocaleString()} or fewer.`;
  return null;
}

// The most messages the user can ask to read: the whole file, and never more than the server cap.
export function maxMessages() { return Math.max(1, Math.min(MAX_MESSAGES, S.upload?.messages || 1)); }

// Returns the list of setup steps that were changed (step ids), so the page can say what happened.
export function applySettings(st) {
  const done = [];
  if (!isObj(st) || !S.upload || !S.options) return done;
  const o = S.options, u = S.upload;

  const tf = st.timeframe;
  if (isObj(tf)) {
    if (tf.mode === 'all') { S.timeframe.mode = 'all'; done.push('timeframe'); }
    else if (tf.mode === 'last_days' && u.has_times && int(tf.days) > 0) { S.timeframe.mode = 'last_days'; S.timeframe.days = int(tf.days); done.push('timeframe'); }
    else if (tf.mode === 'range' && u.has_times && /^\d{4}-\d{2}-\d{2}$/.test(tf.from || '') && /^\d{4}-\d{2}-\d{2}$/.test(tf.to || '') && tf.from <= tf.to) {
      S.timeframe.mode = 'range'; S.timeframe.from = tf.from; S.timeframe.to = tf.to; done.push('timeframe');
    }
  }

  const v = st.volume;
  if (isObj(v)) {
    if (v.mode === 'all') { S.volume.mode = 'all'; done.push('volume'); }
    else if ((v.mode === 'last' || v.mode === 'sample') && int(v.n) > 0) {
      S.volume.mode = v.mode; S.volume.n = Math.min(int(v.n), maxMessages()); done.push('volume');
    }
  }

  const sens = sensKey(st.sensitivity);
  if (typeof sens === 'string' && optionOf(o.sensitivities, sens)) { S.sensitivity = sens; done.push('sensitivity'); }

  const en = st.engine;
  if (isObj(en) && typeof en.key === 'string') {
    const e = optionOf(o.engines, en.key);
    if (e && (en.key === 'rules' || e.available)) {
      if (S.engine.key !== en.key) { S.engine.consent = false; clearTracksModel(); }
      S.engine.key = en.key;
      S.engine.model = en.key === 'rules' ? null : ((e.models || []).some((m) => m.id === en.model) ? en.model : defaultModel(e));
      const ms = modesOf(e), want = ms.find((m) => modeKey(m.key) === modeKey(en.mode));          // Screening or In-depth, when the engine has them and the suggestion names one of them (quick and thorough still work)
      if (ms.length) S.engine.mode = want ? want.key : (ms.some((m) => m.key === S.engine.mode) ? S.engine.mode : defaultMode(e));
      done.push('engine');
    }
  }

  const cx = st.context, ck = isObj(cx) ? contextKey(cx.key) : null;
  if (ck && optionOf(o.contexts, ck)) {
    const c = optionOf(o.contexts, ck);
    const areas = Array.isArray(cx.areas) ? cx.areas.filter((a) => (c.areas || []).some((x) => x.key === a)) : [];
    S.context = { key: ck, areas, banter: S.context.banter ?? null };          // a level the person picked stays picked
    done.push('context');
  }

  const fo = st.focus;
  if (isObj(fo)) {
    const list = cats(), known = (id) => list.find((c) => String(c.id) === String(id));
    const ids = (Array.isArray(fo.categories) ? fo.categories : []).filter(known);
    const subs = (Array.isArray(fo.questions) ? fo.questions : []).filter((q) => list.some((c) => (c.sub_questions || []).some((s) => s.id === q)));
    const all = ids.length === 0 || ids.length === list.length;
    S.focus.cats = all ? [] : ids;
    S.focus.subs = subs;
    S.focus.allForced = all; S.focus.none = false; S.focus.listOpen = false;          // settings that Ask Felixa suggests always name a pick or all: "none" is only ever set by unticking the cards
    S.focus.text = typeof fo.free_text === 'string' ? fo.free_text.slice(0, 300) : '';
    if (S.focus.text.trim()) S.focus.allForced = false;
    done.push('focus');
  }
  done.forEach((k) => S.visited.add(k));
  return done;
}

// Short, plain words for what a suggestion would set. Used on the "Use these settings" line.
export function describeSettings(st) {
  const o = S.options || {}, out = [];
  if (!isObj(st)) return out;
  const tf = st.timeframe;
  if (isObj(tf)) out.push(tf.mode === 'all' ? 'Time frame: whole chat' : tf.mode === 'last_days' ? `Time frame: last ${int(tf.days)} days` : tf.mode === 'range' ? `Time frame: ${tf.from} to ${tf.to}` : null);
  const v = st.volume;
  if (isObj(v)) out.push(v.mode === 'all' ? 'Messages: all' : v.mode === 'last' ? `Messages: latest ${int(v.n)}` : v.mode === 'sample' ? `Messages: even sample of ${int(v.n)}` : null);
  const sk = sensKey(st.sensitivity), lv = sk && optionOf(o.sensitivities, sk);
  if (sk) out.push(`Sensitivity: ${lv?.title || lv?.label || sk}`);
  if (isObj(st.engine) && st.engine.key) {
    const e = optionOf(o.engines, st.engine.key), m = modesOf(e).find((x) => modeKey(x.key) === modeKey(st.engine.mode));
    out.push(`Engine: ${e?.label || st.engine.key}${m ? `, ${m.label || modeLabel(m.key)}` : ''}`);
  }
  if (isObj(st.context) && st.context.key) out.push(`Context: ${optionOf(o.contexts, contextKey(st.context.key))?.label || st.context.key}`);
  if (isObj(st.focus)) {
    const n = (st.focus.categories || []).length;
    out.push(st.focus.free_text ? 'Focus: your own question' : n && n < cats().length ? `Focus: ${n} ${n === 1 ? 'question' : 'questions'}` : 'Focus: all questions');
  }
  return out.filter(Boolean);
}
