import { h, mount, nextId } from './dom.js';
import { icon } from './icons.js';
import { DANGER_NOTE } from './wording.js';
import { holdBack } from './review_kit.js';
import { conflictAbout } from './about_conflict.js';
import { disagreementAbout } from './about_disagreement.js';
import { predictiveAbout } from './about_predictive.js';
import { highRiskAbout } from './about_highrisk.js';

export function announce(msg) {
  const live = document.getElementById('live');
  live.textContent = '';
  setTimeout(() => { live.textContent = msg; }, 30);
}

let toastTimer;
// quiet: the same words are already announced to screen readers, so the toast is only for people who can see it
export function toast(msg, quiet = false) {
  const host = document.getElementById('toast-host');
  mount(host, h('div', { class: 'toast', role: quiet ? null : 'status', 'aria-hidden': quiet ? 'true' : null }, msg));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => mount(host), Math.max(4000, 1500 + String(msg).length * 55));       // long words stay a little longer
}

// A toast that is no longer true (a stopped run said "Quick results are ready, the AI is still reading") is taken away.
export function clearToast() { clearTimeout(toastTimer); const host = document.getElementById('toast-host'); if (host) mount(host); }

// One question is on the screen once. A second ask with the same title (the logo and the Back button of the browser both ask "Stop the AI?", and three quick Backs ask three times) gets the answer of the dialog that is
// open, so they cannot stack (audit wave 4, PG-09). Every dialog has an id of its own for its title.
const asking = new Map();                                              // 'title|confirm' -> the answer that is on its way
export function confirmDialog({ title, text, confirm = 'Continue', danger = false }) {
  const key = `${title}|${confirm}`;
  if (asking.has(key)) return asking.get(key);
  const answer = new Promise((resolve) => {
    const tid = nextId('dlg-t');
    const dlg = h('dialog', { class: 'dlg', 'aria-labelledby': tid });
    const done = (v) => { asking.delete(key); dlg.close(); dlg.remove(); resolve(v); };
    dlg.append(h('div', { class: 'dlg-in' },
      h('h2', { id: tid }, title),
      h('p', { class: 'muted' }, text),
      h('div', { class: 'dlg-actions' },
        h('button', { class: 'btn', type: 'button', on: { click: () => done(false) } }, 'Cancel'),
        h('button', { class: `btn ${danger ? 'btn-danger' : 'btn-primary'}`, type: 'button', on: { click: () => done(true) } }, confirm))));
    dlg.addEventListener('cancel', (e) => { e.preventDefault(); done(false); });
    document.body.append(dlg);
    dlg.showModal();
  });
  asking.set(key, answer);
  return answer;
}

// A question with one text box ("Save results": the name of the file). Resolves with the text, or null when the person cancels (Cancel, Escape). Enter in the box answers, and the text is selected so that typing replaces it.
// Like confirmDialog, one question with the same title is on the screen once.
export function askText({ title, text = '', label = 'Name', value = '', confirm = 'Save', maxlength = 100 }) {
  const key = `text|${title}|${confirm}`;
  if (asking.has(key)) return asking.get(key);
  const answer = new Promise((resolve) => {
    const tid = nextId('dlg-t'), iid = nextId('dlg-i');
    const dlg = h('dialog', { class: 'dlg', 'aria-labelledby': tid });
    const input = h('input', { class: 'input', id: iid, type: 'text', value, maxlength: String(maxlength), autocomplete: 'off', spellcheck: 'false' });
    const done = (v) => { asking.delete(key); dlg.close(); dlg.remove(); resolve(v); };
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); done(input.value); } });
    dlg.append(h('div', { class: 'dlg-in' },
      h('h2', { id: tid }, title),
      text ? h('p', { class: 'muted' }, text) : null,
      h('div', { class: 'field' }, h('label', { for: iid }, label), input),
      h('div', { class: 'dlg-actions' },
        h('button', { class: 'btn', type: 'button', on: { click: () => done(null) } }, 'Cancel'),
        h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => done(input.value) } }, confirm))));
    dlg.addEventListener('cancel', (e) => { e.preventDefault(); done(null); });
    document.body.append(dlg);
    dlg.showModal();
    input.focus(); input.select();
  });
  asking.set(key, answer);
  return answer;
}

export function callout(kind, title, ...body) {
  const ic = { info: 'info', warn: 'alert', error: 'alert', care: 'shield' }[kind] || 'info';
  return h('div', { class: `callout ${kind === 'info' ? '' : kind}`, role: kind === 'error' ? 'alert' : null },
    icon(ic), h('div', null, title ? h('h3', null, title) : null, ...body));
}

// Where the "How to read this" drawer content lives.
let drawerOpener = null;
export function openHelp(opener, section) {
  if (document.getElementById('help-drawer')) return;
  drawerOpener = opener || document.activeElement;
  const overlay = document.getElementById('overlay');
  let giveBack = null;          // the drawer covers the page: the Back button closes it and nothing else moves (review_kit.holdBack)
  const close = () => { mount(overlay); document.removeEventListener('keydown', onKey); drawerOpener?.focus?.(); if (giveBack) { const r = giveBack; giveBack = null; r(); } };
  const onKey = (e) => {
    if (e.key === 'Escape') close();
    if (e.key === 'Tab') {
      const f = [...overlay.querySelectorAll('button, a[href], [tabindex="0"]')];
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  };
  const levelRow = (n, name, text) => h('li', { class: `lv-${n}` }, glyphOf(n), h('div', null, h('b', null, `${n}  ${name}`), h('br'), h('span', null, text)));
  const closeBtn = h('button', { class: 'btn btn-ghost btn-icon', type: 'button', 'aria-label': 'Close', on: { click: close } }, icon('x'));
  mount(overlay,
    h('div', { class: 'scrim', on: { click: close } }),
    h('aside', { class: 'drawer', id: 'help-drawer', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'help-t' },
      h('div', { class: 'drawer-head' }, h('h2', { id: 'help-t' }, 'About'), closeBtn),
      h('div', { class: 'drawer-body' },
        about.principles.length ? h('section', { 'data-about': 'principles' },
          h('h3', null, 'Please keep in mind'), h('ul', { class: 'bul' }, about.principles.map((p) => h('li', null, p)))) : null,
        about.notes.length ? h('section', { 'data-about': 'notes' },
          h('h3', null, 'About these results'), h('div', { class: 'notes' }, about.notes.map((n) => n.cloneNode(true)))) : null,
        h('section', null,
          h('h3', null, 'What PTB does'),
          h('p', null, 'PTB reads a written chat. It points to messages that often come before an argument. Examples are pushing after a no, making someone feel guilty, leaving someone out, or blaming someone else.'),
          h('p', null, 'A "flag" marks one of these patterns. PTB looks at messages, never at people. It cannot know what anyone meant.')),
        h('section', null,
          h('h3', null, 'How strong is this flag?'),
          h('p', { class: 'muted' }, 'Every flag gets a strength from 1 to 5. The strength says how strong the flag is, if it is real. It is not the same as how sure we are.'),
          h('ul', { class: 'scale-list' },
            levelRow(1, 'Low', 'A small sign. Often normal.'),
            levelRow(2, 'Mild', 'Worth a quick look.'),
            levelRow(3, 'Moderate', 'Read the messages around it.'),
            levelRow(4, 'High', 'A clear pattern. Read the messages.'),
            levelRow(5, 'Very high', 'A strong pattern that repeats. A person should look.')),
          h('p', { class: 'small muted' }, 'Colour is never the only clue. Each strength also has a name, a bar shape and a pattern.')),
        h('section', null,
          h('h3', null, 'How sure we are this is real'),
          h('p', null, 'This is separate from the strength. A flag can be strong but unsure, or mild but very likely real.')),
        conflictAbout(),
        disagreementAbout(),
        predictiveAbout(),
        highRiskAbout(),
        h('section', { 'data-about': 'meter', id: 'about-meter', tabindex: '-1' },
          h('h3', null, 'Sensitivity Meter'),
          h('p', null, 'The meter does not measure the chat. It sets how sure Felixa must be before it shows you something. Think of it as a dial for how much you want to see.'),
          h('p', null, 'The chat is read once, at the widest setting. Each finding is saved with the lowest level that shows it. Moving the meter only filters the list, so no new run is needed.'),
          h('ul', { class: 'bul' },
            h('li', null, h('b', null, 'Level 1, Careful: '), 'only clear patterns. Flags need 80% confidence or more.'),
            h('li', null, h('b', null, 'Level 2, Balanced: '), 'clear and likely patterns. Flags need 70% or more.'),
            h('li', null, h('b', null, 'Level 3, Sensitive: '), 'also early signs. Flags need 60% or more.'),
            h('li', null, h('b', null, 'Level 4, Very sensitive: '), 'also weak signs, with more false alarms. Flags need 50% or more.')),
          h('p', { class: 'small muted' }, 'Patterns use the words clear, likely and possible. Hints show from Level 3. A finding that only the AI named never shows before Level 3.'),
          h('p', { class: 'small muted' }, 'The AI takes a second look at the findings up to Level 3. The weakest ones, at Level 4, get no second look, so treat them as hints.')),
        h('section', null,
          h('h3', null, 'Good to remember'),
          h('ul', { class: 'bul' },
            h('li', null, 'Treat every flag as a question, not an answer.'),
            h('li', null, '"No flags" does not mean "nothing is wrong". Messages that are too short or unclear are never counted as fine.'),
            h('li', null, 'Kind moments in other parts of the chat do not cancel a worry.'),
            h('li', null, 'A flag points at a message, not at a person. Anyone in a chat can write a flagged message.'))),
        h('section', null,
          h('h3', null, 'Messages that need a person'),
          h('p', null, `${DANGER_NOTE} It counts the ones it sets aside. If someone may be in danger, call your local emergency number.`)),
        h('section', null,
          h('h3', null, 'What you can add'),
          h('p', null, 'Add a chat file, pictures of a chat, or pasted text. Felixa knows these kinds of file by what is inside them.'),
          h('div', { class: 'formats', 'aria-label': 'Kinds of file you can add' }, ALL_KINDS.map((f) => h('span', { class: 'fmt' }, f))),
          h('p', { class: 'small muted', 'data-db-help': '' }, DB_HELP)),
        h('section', null,
          h('h3', null, 'What PTB does'),
          h('p', null, 'PTB looks at messages in a chat. It never rates, scores or labels people. A flag is a nudge to take a look, not proof.'),
          h('p', null, 'Until you run your first analysis, every page shows demo results from a made-up chat, so you can see what it does. Your own analysis replaces them.')),
        h('section', null,
          h('h3', null, 'Your privacy'),
          h('p', null, 'Your setup is saved only on this computer. You can delete it in Settings.'),
          h('p', null, 'PTB runs on your computer. There is no login and no account on it. Nothing is stored unless you keep your reviews, make teaching files or save your organization setup. It saves nothing else, except your light or dark choice. Your upload and results are forgotten after 60 minutes, when you delete them, or when you close or reload the page. If you go to another site and come Back, the results may still be here, but a run that was going on is stopped. A review you keep holds only short masked quotes, in one file on this computer. You can delete it any time in Review and teaching. Two cloud engines send text away: Claude and the Anthropic API. They only do this after you tick the box. They are for testing, so please do not send real private chats.'), h('p', null, 'Google Drive is off until you connect it. When you press Save to Drive, the chat text and its full result, with quotes, go to your own Drive. Disconnect removes the sign-in.')))));
  closeBtn.focus();
  if (section) { const t = overlay.querySelector(`[data-about="${section}"]`); if (t) { t.scrollIntoView({ block: 'start' }); t.focus({ preventScroll: true }); } }          // the window opens at that part (the "i" next to the meter)
  document.addEventListener('keydown', onKey);
  giveBack = holdBack(close);
}

import { levelGlyph } from './icons.js';
import { ALL_KINDS, DB_HELP } from './kinds.js';
import { about } from './about_store.js';
function glyphOf(n) { return levelGlyph(n); }
