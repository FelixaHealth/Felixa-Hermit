// The Disagreement tab of the Escalation page: how one talk moved, message by message. Each dot is a message: its colour is the stance toward the message it answers (agrees, neutral, disagrees), its height is how it was said
// (helpful, argument, off topic, attack). The strip under the dots is the stage after each message (it goes down when a repair follows a hostile message). Up to three flags mark the turning points. A disagreement that stays at argument
// level and has nothing marked in it gets no offer. It describes messages, never people; the words of a message are shown only where the word rules marked it, behind a reviewer-only click, and are closed again whenever the tab is opened;
// nothing is stored. The reading is by word rules (server/ptb_app/talk_flow.py); its notes (provisional, not validated) travel with the result but are not printed on the tab: the owner keeps sentences of that kind to About.
import { h, svgEl, mount } from './dom.js';
import { icon } from './icons.js';
import { levelNow } from './sens.js';
import { openReview } from './review_open.js';
import { openHelp } from './ui.js';

const view = { ep: '', sel: -1, words: false, T: null };       // `T` is the result this belongs to (a weak reference: nothing here keeps a result alive after "Start over")
const ORDER = ['S0', 'S1', 'S2', 'S3', 'S4'];
const STAGE_FROM = { S4: 1, S3: 1, S2: 2, S1: 3 };            // the same as the Escalation tab: from which level of the meter an exchange of this stage shows (an exchange that never went past S0 always does)
const FORECAST = { low: 'Low', rising: 'Rising', high: 'High' };
const STANCE = { agree: 'Agrees', neutral: 'Neutral', disagree: 'Disagrees', none: 'Opens the talk' };
const TURN = { falls: 'Level falls', kind: 'Answer in kind', repair: 'First repair' };
const BAND_Y = [26, 66, 106, 146];
const BAND_WORDS = ['Helpful move', 'Argument', 'Off topic or policing', 'Attack'];
const idx = (s) => Math.max(0, ORDER.indexOf(s));
const note = (text) => h('div', { class: 'esc-note' }, h('p', null, text));
const when = (t) => { if (t == null) return ''; const d = new Date(Number(t) * 1000); return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }); };
const arr = (a) => (Array.isArray(a) ? a : []);

// On paper the folded list of what is missing is opened (and put back after), as the Results page does for its own folds.
let wasOpen = [];
addEventListener('beforeprint', () => { wasOpen = [...document.querySelectorAll('details.tf-lim')].map((d) => [d, d.open]); wasOpen.forEach(([d]) => { d.open = true; }); });
addEventListener('afterprint', () => { wasOpen.forEach(([d, o]) => { d.open = o; }); wasOpen = []; });

export const exchangesAt = (T, lv) => arr(T && T.exchanges).filter((x) => x.summary.highest_stage === 'S0' || (STAGE_FROM[x.summary.highest_stage] || 4) <= lv);

function firstOf(ex) {                                       // the message to open on: where the talk was at its worst, or for a talk with no hostile stage its first disagreement
  const m = ex.messages;
  if (ex.summary.highest_stage === 'S0') { const k = m.findIndex((x) => x.stance === 'disagree'); return k < 0 ? 0 : k; }
  let best = 0, key = -1;
  m.forEach((x, i) => { const k = idx(x.stage) * 10 + x.band; if (k > key) { key = k; best = i; } });
  return best;
}

function chart(ex, pick) {
  const m = ex.messages, n = m.length, x0 = 96, w = 536, st = w / n, r = Math.max(4, Math.min(10, st / 2 - 2)), px = (i) => x0 + st * (i + 0.5), bands = ['Helpful', 'Argument', 'Off topic', 'Attack'];
  const numbers = Math.max(...m.map((x) => String(x.n).length)) * 6.5 <= 2 * r;       // a number goes into its dot only where its digits fit
  const flags = [];                                          // the turning-point flags go in lanes under the strip, so two flags on neighbouring messages never sit on top of each other
  m.forEach((x, i) => arr(x.turning).forEach((t) => {
    const lab = TURN[t] || String(t), wd = lab.length * 6.6 + 18, cx = px(i), f = { lab, wd, cx, left: Math.min(Math.max(cx - wd / 2, x0), 632 - wd), lane: 0 };
    const clash = (k) => flags.some((p) => p.lane === k && f.left < p.left + p.wd + 6 && p.left < f.left + f.wd + 6);
    while (f.lane < 2 && clash(f.lane)) f.lane += 1;           // at most three lanes; a stem of a lower lane runs behind the flag above it
    flags.push(f);
  }));
  const lanes = Math.max(1, ...flags.map((f) => f.lane + 1)), labelY = 232 + 26 * lanes;
  const svg = svgEl('svg', { viewBox: `0 0 640 ${labelY + 10}`, class: 'tf-svg', role: 'img', 'aria-label': `One talk of ${ex.summary.messages} messages, ${n} shown. Each dot is a message, placed by how it was said. The strip underneath is the stage after each message.` });
  bands.forEach((b, i) => svg.append(svgEl('rect', { x: 0, y: BAND_Y[i] - 20, width: 640, height: 40, class: i % 2 ? 'tf-band' : 'tf-band alt' }), svgEl('text', { x: 8, y: BAND_Y[i], class: 'tf-t', 'dominant-baseline': 'central' }, b)));
  svg.append(svgEl('polyline', { points: m.map((x, i) => `${px(i).toFixed(1)},${BAND_Y[x.band] == null ? BAND_Y[1] : BAND_Y[x.band]}`).join(' '), class: 'tf-line' }));
  m.forEach((x, i) => {
    const on = i === view.sel, cx = px(i).toFixed(1), cy = BAND_Y[x.band] == null ? BAND_Y[1] : BAND_Y[x.band], turned = arr(x.turning).map((t) => TURN[t] || t);
    const g = svgEl('g', { class: `tf-dot ${x.stance}${on ? ' sel' : ''}`, 'data-i': i, tabindex: 0, role: 'button', 'aria-pressed': String(on), 'aria-label': `Message ${x.n}, ${x.speaker}: ${x.what}. ${STANCE[x.stance] || ''}. Stage ${x.stage_now}.${turned.length ? ` Turning point: ${turned.join(', ')}.` : ''}` },
      svgEl('circle', { class: 'ring', cx, cy, r: r + 3 }), svgEl('circle', { class: 'fill', cx, cy, r }), numbers ? svgEl('text', { x: cx, y: cy, class: 'tf-num', 'text-anchor': 'middle', 'dominant-baseline': 'central' }, String(x.n)) : null);
    g.addEventListener('click', () => pick(i, true)); g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(i, true); } });
    svg.append(g);
  });
  svg.append(svgEl('text', { x: 8, y: 190, class: 'tf-t', 'dominant-baseline': 'central' }, 'Stage'));
  m.forEach((x, i) => { const s = String(x.stage_now || 'S0'); svg.append(svgEl('rect', { x: (x0 + st * i + 1).toFixed(1), y: 178, width: Math.max(2, st - 2).toFixed(1), height: 24, rx: 4, class: `tf-stage ${s.toLowerCase()}` }), st >= 10 ? svgEl('text', { x: px(i).toFixed(1), y: 190, class: `tf-sn ${s.toLowerCase()}`, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, st >= 20 ? s : s.slice(1)) : null); });
  flags.forEach((f) => svg.append(svgEl('line', { x1: f.cx.toFixed(1), y1: 202, x2: f.cx.toFixed(1), y2: 218 + 26 * f.lane, class: 'tf-stem' })));
  flags.forEach((f) => svg.append(svgEl('rect', { x: f.left.toFixed(1), y: 218 + 26 * f.lane, width: f.wd.toFixed(1), height: 22, rx: 11, class: 'tf-flag' }), svgEl('text', { x: (f.left + f.wd / 2).toFixed(1), y: 229 + 26 * f.lane, class: 'tf-flag-t', 'text-anchor': 'middle', 'dominant-baseline': 'central' }, f.lab)));
  svg.append(svgEl('text', { x: x0, y: labelY, class: 'tf-t' }, `Message ${m[0].n}`), svgEl('text', { x: 632, y: labelY, class: 'tf-t', 'text-anchor': 'end' }, `Message ${m[n - 1].n}`));
  return h('div', { class: 'tf-scroll' }, svg);                // on a phone the chart keeps its size and scrolls sideways inside its card, so its words stay readable
}

const row = (a, b) => h('div', { class: 'tf-row' }, h('span', null, a), h('span', null, b));

function reading(ex, m, repaint) {
  const answers = m.answers != null ? `${m.speaker} answers ${m.answers_speaker} (message ${m.answers}${m.answers_basis === 'previous_speaker' ? ', the one before' : ''})` : `${m.speaker} opens the talk`;
  const turned = arr(m.turning).map((t) => TURN[t] || t), codes = arr(m.codes);
  const kids = [h('div', { class: 'tf-head' }, h('b', null, `Message ${m.n}`), h('span', { class: 'muted' }, `${answers}${m.t != null ? ` · ${when(m.t)}` : ''}`)),
    row('Stance toward the one it answers', STANCE[m.stance] || ''), row('What it does', m.what), row('How it was said', BAND_WORDS[m.band] || ''), row('Frame', m.frame || ''),
    row('Stage after it', `${m.stage_now}${m.stage_now !== m.stage ? ` (highest so far ${m.stage})` : ''}`), row('Forecast', FORECAST[m.forecast] || '')];
  if (turned.length) kids.push(row('Turning point', turned.join(', ')));
  if (arr(m.forecast_why).length) kids.push(h('ul', { class: 'tf-why' }, m.forecast_why.map((x) => h('li', null, x))));
  kids.push(h('div', { class: 'tf-chips' }, codes.length ? codes.map((c) => h('span', { class: 'tf-chip' }, c)) : h('span', { class: 'tf-chip' }, 'No code was marked on this message'), m.flagged ? h('span', { class: 'tf-chip' }, 'Part of a pattern the engine flagged') : null));
  if (m.quote) {
    kids.push(h('div', { class: 'no-print' }, h('button', { class: 'btn', type: 'button', 'data-words': '', 'aria-expanded': String(view.words), on: { click: () => { view.words = !view.words; repaint('[data-words]'); } } }, icon('eye'), view.words ? 'Hide the words' : 'Show the words (for a reviewer)')));
    if (view.words) kids.push(h('q', { class: 'cx-quote no-print' }, m.quote));
  } else kids.push(h('p', { class: 'muted tf-small' }, codes.length || m.flagged ? 'Its words are not shown in this tab.' : 'No finding on this message, so its words are not shown.'));
  return h('section', { class: 'esc-card tf-read', 'aria-labelledby': 'tf-read-h' }, h('h2', { id: 'tf-read-h' }, 'This message'), ...kids);
}

function offers(T, ex, m) {
  const list = (T.offers && T.offers[m.stage_now]) || [], calm = ex.summary.calm_disagreement, harm = arr(ex.harm_ns);
  const kids = [h('h2', { id: 'tf-off-h' }, 'What could be offered'), h('p', { class: 'muted tf-small' }, 'Suggestions only. PTB sends nothing and writes no message.')];
  if (!list.length) kids.push(h('p', { class: 'tf-none' }, calm ? 'Disagreement, none of it marked by the word rules.' : `Nothing to offer after this message (stage ${m.stage_now}).`));
  list.forEach((o) => kids.push(h('div', { class: 'tf-offer' }, h('b', null, o.title), h('span', { class: 'muted tf-small' }, `For ${o.for}`), h('p', null, o.text),
    o.id === 'reviewer_queue' ? h('p', { class: 'muted tf-small' }, harm.length ? `The messages behind the stage: ${harm.slice(0, 12).join(', ')}${harm.length > 12 ? ' and more' : ''}.` : 'No single message is behind the stage.') : null,
    o.id === 'reviewer_queue' ? h('button', { class: 'btn no-print', type: 'button', 'data-review-exchange': ex.episode_id, on: { click: () => openReview(ex.episode_id) } }, icon('check'), 'Review this exchange (in Review)') : null)));
  return h('section', { class: 'esc-card tf-off', 'aria-labelledby': 'tf-off-h' }, ...kids);
}

export function disagreementPanel(R, ctx, lead) {
  const T = R && R.talk_flow;
  if (!T) return [note('The disagreement reading is not in this analysis.')];
  const list = exchangesAt(T, levelNow());
  if (!arr(T.exchanges).length) return [note('No talk with three readable messages and two people was found in this chat.')];
  if (!list.length) return [note('No exchange to show at this level of the meter. Move the meter up to see more.')];
  const mine = view.T && view.T.deref ? view.T.deref() === T : false;            // another result (a new analysis) or the first time: start from its own worst message
  if (!mine) { view.T = typeof WeakRef === 'function' ? new WeakRef(T) : null; view.ep = ''; view.sel = -1; }
  view.words = false;                                                              // the words are behind a click every time the tab is opened
  const root = h('div', { class: 'tf-root' });
  const centre = () => {                                                           // a chart that scrolls sideways (a phone) keeps the chosen dot in the middle
    const sc = root.querySelector('.tf-scroll'), d = sc && sc.querySelector('.tf-dot.sel .fill');
    if (!sc || !d || sc.scrollWidth <= sc.clientWidth) return;
    const a = d.getBoundingClientRect(), b = sc.getBoundingClientRect(); sc.scrollLeft += a.left + a.width / 2 - (b.left + b.width / 2);
  };
  const paint = (focus) => {                                                       // `focus`: a selector of what gets the focus again, because the whole tab is drawn again
    try {
      if (!list.some((x) => x.episode_id === view.ep)) { view.ep = list[0].episode_id; view.sel = -1; }
      const ex = list.find((x) => x.episode_id === view.ep);
      if (view.sel < 0 || view.sel >= ex.messages.length) { view.sel = firstOf(ex); view.words = false; }
      const m = ex.messages[view.sel], upto = ex.messages.slice(0, view.sel + 1), before = (ex.window && ex.window.before) || {};
      const replies = (before.replies || 0) + upto.filter((x) => x.stance !== 'none').length, dis = (before.disagreeing || 0) + upto.filter((x) => x.stance === 'disagree').length, helpful = (before.helpful || 0) + upto.filter((x) => x.band === 0).length;
      const pick = (i, refocus) => {                       // refocus: true = the dot just chosen, or the selector of a step button
        view.sel = i; view.words = false; paint(refocus === true ? `.tf-dot[data-i="${i}"]` : refocus);
      };
      const sm = T.summary || {};
      const picker = h('div', { class: 'tf-top no-print', role: 'group', 'aria-label': 'Exchanges' }, list.map((x) => h('button', { class: 'tf-ex', type: 'button', 'aria-pressed': String(x.episode_id === view.ep), on: { click: () => { view.ep = x.episode_id; view.sel = -1; view.words = false; paint('.tf-ex[aria-pressed="true"]'); } } },
        h('b', null, `Exchange ${x.episode_id.replace(/^E0*/, '#')}`), h('span', { class: 'muted' }, `${x.summary.messages} messages · ${x.summary.calm_disagreement ? 'disagreement, nothing marked' : x.summary.highest_stage}`))));
      const info = h('button', { class: 'cf-info no-print', type: 'button', title: 'About the Disagreement tab', 'aria-label': 'About the Disagreement tab', on: { click: (e) => openHelp(e.currentTarget, 'disagreement') } }, icon('info'));
      const check = h('button', { class: 'btn btn-sm no-print', type: 'button', 'data-check-reading': ex.episode_id, on: { click: (e) => openReview(`label:${ex.episode_id}`, e.currentTarget) } }, icon('check'), 'Check this reading in Review');
      const metric = (a, b, c) => h('div', { class: 'tf-metric' }, h('small', null, a), h('b', null, b), h('small', null, c));
      const w = ex.window || { total: ex.messages.length, shown: ex.messages.length }, partial = w.total > w.shown;
      mount(root, h('div', { class: 'tf-bar no-print' }, picker, h('div', { class: 'tf-tools' }, check, info)),
        sm.left_out > 0 ? h('p', { class: 'muted tf-small' }, `${sm.exchanges} of ${sm.found} exchanges are listed: the ones with the highest stage first.`) : null,
        T.banter ? h('p', { class: 'muted tf-small', 'data-banter-note': '' }, `Banter: ${T.banter.charAt(0).toUpperCase()}${T.banter.slice(1)}. The Context step sets it.`) : null,
        h('div', { class: 'tf-metrics' }, metric('Stage now', m.stage_now, (T.stages || {})[m.stage_now] || ''), metric('Forecast', FORECAST[m.forecast] || '', 'Next few messages'), metric('Disagreeing replies', `${dis} of ${replies}`, 'So far'), metric('Helpful moves', String(helpful), 'So far')),
        h('section', { class: 'esc-card tf-chart', 'aria-labelledby': 'tf-chart-h' }, h('h2', { id: 'tf-chart-h' }, 'How the talk moved'),
          h('p', { class: 'hm-sub' }, partial ? `${w.shown} of this talk's ${w.total} messages are drawn (message numbers ${w.from_n} to ${w.to_n}), around the worst stretch. Choose a dot to read that message.` : 'Choose a dot to read that message.'),
          chart(ex, pick),
          h('div', { class: 'tf-step no-print', role: 'group', 'aria-label': 'Step through the messages' },
            h('button', { class: 'btn', type: 'button', 'data-step': 'prev', disabled: view.sel <= 0, on: { click: () => pick(view.sel - 1, '[data-step="prev"]') } }, 'Earlier message'),
            h('span', { class: 'muted tf-small' }, `Message ${m.n} (${view.sel + 1} of ${ex.messages.length} shown)`),
            h('button', { class: 'btn', type: 'button', 'data-step': 'next', disabled: view.sel >= ex.messages.length - 1, on: { click: () => pick(view.sel + 1, '[data-step="next"]') } }, 'Later message')),
          h('div', { class: 'tf-legend' }, h('span', null, h('i', { class: 'tf-sw agree' }), 'Agrees'), h('span', null, h('i', { class: 'tf-sw neutral' }), 'Neutral'), h('span', null, h('i', { class: 'tf-sw disagree' }), 'Disagrees'), h('span', null, 'Dot colour: stance toward the message it answers. Height: how it was said.'))),
        h('div', { class: 'tf-grid' }, reading(ex, m, paint), offers(T, ex, m)),
        arr(ex.limitations).length ? h('details', { class: 'cx-basis tf-lim' }, h('summary', null, 'What is missing'), h('ul', null, ex.limitations.map((x) => h('li', null, x)))) : null);
      if (focus) { const t = root.querySelector(focus); (t && !t.disabled ? t : root.querySelector('.tf-step button:not(:disabled)'))?.focus({ preventScroll: true }); }
      requestAnimationFrame(centre);
    } catch { mount(root, note('The disagreement reading could not be drawn.')); }
  };
  paint();
  return [lead || null, root];
}
