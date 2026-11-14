// Results: "What is going on" (big picture), "Patterns" (cards with diagrams) and the "Pattern map".
// Everything here is a new layer, clearly labelled "not proven". It describes what messages do, never what a person thinks.
import { relatedRow } from './related.js';
import { h, svgEl, nextId, plural, printable, bdi } from './dom.js';
import { icon, typeIcon } from './icons.js';
import { unconfirmedTag, checkNote } from './meter.js';
import { S } from './state.js';
import { announce, callout } from './ui.js';
import { cats, catName } from './categories.js';
import { mountDiagram, stepsInWords, legend, typeLegend, roleLabel, cut } from './diagram.js';
import { typeOf, wantsSwing, swingRows, swingWords, isStepBackPattern, stepBackFlow, messageWords } from './types.js';
import { isPartial } from './live.js';
import { shownKept } from './kept.js';
import { openChat } from './chat.js';
import { STRENGTH_NAMES, patternWhere, named } from './wording.js';

const arr = (x) => (Array.isArray(x) ? x : []);
const STRENGTH_WORDS = STRENGTH_NAMES;                                  // the same five words as for a flag: it is the same 1 to 5 strength
const CONF = {
  clear: { icon: 'check', label: 'Clear', note: 'Several different signs agree' },
  likely: { icon: 'info', label: 'Likely', note: 'More than one sign points here' },
  possible: { icon: 'minus', label: 'Possible', note: 'Only a little sure. It may be nothing' },
};
const SOURCE = { rules: 'Found by word rules', ai: 'Found by the AI', both: 'Found by word rules and the AI' };

function catLabel(id) {
  const m = /^cat(\d+)$/i.exec(String(id));
  if (m && cats()[Number(m[1]) - 1]) return cats()[Number(m[1]) - 1].name;
  return catName(id);
}
export const strengthOf = (p) => Math.max(1, Math.min(5, Math.round(Number(p.strength) || 1)));
export const newTag = () => h('span', { class: 'new-tag' }, icon('sparkle'), 'New');

/* ---------- what is going on ---------- */
export function bigPictureSection(R) {
  const b = R.big_picture;
  if (!b || (!b.headline && !b.paragraph)) return null;
  const dyn = arr(b.dynamics).slice(0, 4), alt = arr(b.other_explanations), chk = arr(b.what_to_check);
  return h('section', { class: 'res-block bigpic', 'aria-labelledby': 'h-bigpic', 'data-anchor': 'sec:bigpic' },
    h('div', { class: 'section-title' }, h('h2', { id: 'h-bigpic' }, 'What is going on')),
    h('div', { class: 'bp-card' },
      b.headline ? h('p', { class: 'bp-headline' }, b.headline) : null,
      b.paragraph ? h('p', { class: 'bp-text' }, printable(b.paragraph)) : null,
      dyn.length ? h('ul', { class: 'bp-dyn', 'aria-label': 'The main moves in the messages' }, dyn.map((d, i) =>
        h('li', null, h('span', { class: 'bp-dot', 'aria-hidden': 'true' }, String(i + 1)), h('div', null, h('b', null, d.label), h('p', null, d.detail))))) : null,
      h('div', { class: 'bp-cols' },
        alt.length ? h('div', { class: 'bp-box' }, h('h3', null, 'Other explanations'), h('ul', null, alt.map((t) => h('li', null, t)))) : null,
        chk.length ? h('div', { class: 'bp-box' }, h('h3', null, 'What to check'), h('ul', null, chk.map((t) => h('li', null, t)))) : null),
      h('p', { class: 'small muted bp-foot' }, 'This is about what the messages do in the exchange. It does not say what anyone thinks or wants.')));
}

/* ---------- diagram specs ---------- */
const MAX_STEPS = 14;
const stepsOf = (p) => arr(p.mechanism?.steps).slice(0, MAX_STEPS);
function personalSpec(p) {
  const steps = stepsOf(p);
  const lanes = [];
  steps.forEach((s) => { const w = s.who || roleLabel(s.role); if (!lanes.includes(w)) lanes.push(w); });
  const loopRaw = p.mechanism?.loop;
  let loop = null;
  if (loopRaw && loopRaw.repeats > 0) {
    const idx = steps.map((s, i) => [s, i]).filter(([s]) => s.n >= loopRaw.from_n && s.n <= loopRaw.to_n).map(([, i]) => i);
    if (idx.length >= 2) loop = { repeats: loopRaw.repeats, from: idx[0], to: idx[idx.length - 1] };
  }
  const nodes = steps.map((s) => ({ lane: lanes.indexOf(s.who || roleLabel(s.role)), who: s.who, role: s.role, label: s.what_happens || roleLabel(s.role), quote: s.excerpt, n: s.n, type: typeOf(s) }));
  const n = nodes.length;
  const title = `${p.name}: how it happens in these messages`;
  const loopWords = loop ? ` Steps ${loop.from + 1} to ${loop.to + 1} repeat ${plural(loop.repeats, 'time')}.` : '';
  return { title, where: patternWhere(p), desc: `${plural(n, 'step')} in order, between ${lanes.join(' and ')}.${loopWords} The same steps are listed below the picture.`, lanes: lanes.length ? lanes : [''], nodes, loop };
}
function genericSpec(p) {
  const gs = arr(p.mechanism?.generic_steps);
  const loopOn = !!(p.mechanism?.loop && p.mechanism.loop.repeats > 0) || /repeat|again/i.test(gs[gs.length - 1] || '');
  return {
    generic: true, title: `${p.name}: how this pattern works`, where: patternWhere(p), desc: `${plural(gs.length, 'step')} in order.${loopOn ? ' The pattern can go round again.' : ''}`,
    lanes: [''], nodes: gs.map((t) => ({ lane: 0, label: t })), loop: loopOn && gs.length > 1 ? { repeats: 0, from: 0, to: gs.length - 1 } : null, loopText: 'It can go round again',
  };
}

function diagramBlock(spec, caption, key, strip) {
  const host = h('div', { class: 'dg-host' });
  mountDiagram(host, spec);
  const words = stepsInWords(spec);
  return h('figure', { class: 'dg-fig' },
    caption ? h('figcaption', null, caption) : null,
    legend(spec),
    typeLegend(spec),
    host,
    strip || null,
    h('details', { class: 'dg-words', 'data-key': key }, h('summary', { 'aria-label': named('Read these steps as a list', spec.title, spec.where) }, icon('chevron'), 'Read these steps as a list'), h('ol', null, words.map((t) => h('li', null, t.replace(/^Step \d+\. /, ''))))));
}

/* ---------- the small strips under a diagram ---------- */
// Warm <-> distant: each step sits in a row (warm, in between, distant), in the order the steps come. Shown for push and pull and for mixed signals.
function swingStrip(steps) {
  const rows = swingRows(steps), n = rows.length;
  if (n < 2 || n > 12) return null;
  const line = svgEl('svg', { class: 'swing-line', viewBox: `0 0 ${n} 3`, preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false' },
    svgEl('polyline', { points: rows.map((r) => `${r.i + 0.5},${r.row + 0.5}`).join(' ') }));
  const grid = h('div', { class: 'swing-grid', style: { '--n': String(n) }, 'aria-hidden': 'true' },
    h('span', { class: 'swing-lab r0 ty-pull' }, typeIcon('pull'), 'Warm'),
    h('span', { class: 'swing-lab r1' }, 'In between'),
    h('span', { class: 'swing-lab r2 ty-push' }, typeIcon('push'), 'Distant'),
    line,
    rows.map((r) => h('span', { class: `swing-dot ty-${r.type}`, style: { 'grid-column': String(r.i + 2), 'grid-row': String(r.row + 1) } }, String(r.n))));
  return h('div', { class: 'swing' },
    h('p', { class: 'swing-title' }, 'Warm and distant, step by step'),
    grid,
    h('p', { class: 'small muted' }, swingWords(steps)));
}

// Asking on after a clear step back: a limit is stated, then the asking comes again. Two moves, side by side.
function flowStrip(p) {
  const f = stepBackFlow(p);
  if (!f) return null;
  const who = (s) => s.who || 'Someone';
  return h('div', { class: 'flow', role: 'group', 'aria-label': 'The pattern in two moves' },
    h('div', { class: 'flow-step ty-limit' }, typeIcon('limit'),
      h('div', null, h('b', null, 'A limit is stated'), h('span', { class: 'small' }, bdi(who(f.limit)), `, ${messageWords([f.limit])}`))),
    h('span', { class: 'flow-arrow', 'aria-hidden': 'true' }, icon('arrow-right')),
    h('div', { class: 'flow-step ty-ask' }, typeIcon('ask'),
      h('div', null, h('b', null, 'Asked again after it'), h('span', { class: 'small' }, bdi(who(f.asks[0])), `, ${messageWords(f.asks)}`))));
}

/* ---------- pattern card ---------- */
function meter(p) {
  const s = strengthOf(p);
  return h('div', { class: 'pt-meter', role: 'img', 'aria-label': `Strength ${s} of 5, ${STRENGTH_WORDS[s - 1]}` },
    h('span', { class: 'label' }, 'How strong is it?'),
    h('span', { class: 'pt-segs', 'aria-hidden': 'true' }, [1, 2, 3, 4, 5].map((i) => h('i', { class: i <= s ? 'on' : null }))),
    h('b', { 'aria-hidden': 'true' }, `${s} of 5, ${STRENGTH_WORDS[s - 1]}`));
}
function list(title, items, cls) {
  const xs = arr(items);
  return xs.length ? h('div', { class: `pt-list ${cls || ''}` }, h('h4', null, title), h('ul', null, xs.map((t) => h('li', null, t)))) : null;
}

// The steps of the picture, and the other messages the server picked as the most telling ones, in message order (a silence has no number: it keeps the place after the step before it).
function evidenceRows(p) {
  const steps = arr(p.mechanism?.steps), seen = new Set(steps.map((s) => s.n).filter((n) => n != null));
  let last = 0;
  const keyed = steps.map((s) => { if (s.n != null) last = s.n; return { r: s, k: s.n != null ? s.n : last + 0.5 }; });
  arr(p.evidence).forEach((e) => { if (e && e.n != null && !seen.has(e.n)) keyed.push({ r: { n: e.n, who: e.who, excerpt: e.excerpt }, k: e.n }); });
  return keyed.sort((a, b) => a.k - b.k).map((x) => x.r);
}

// The first and the last message of a pattern.
export function spanOf(p) {
  const a = p.span?.from_n, b = p.span?.to_n;
  if (a != null && b != null) return [a, b];
  const ns = arr(p.mechanism?.steps).map((s) => s.n).filter((n) => n != null);
  return ns.length ? [Math.min(...ns), Math.max(...ns)] : null;
}
// The question the "Explain this pattern" button puts in the chat. It carries the pattern's name, so the chat can find it.
export function explainText(p) {
  const sp = spanOf(p);
  return `Explain the "${p.name}" pattern${sp && sp[0] !== sp[1] ? ` in messages ${sp[0]} to ${sp[1]}` : ''}.`;
}

// The pictures of one pattern, for a page that shows them on their own (patterns_page.js, under the Patterns Map of a question): the pattern in these messages and how this kind of pattern works. The same drawings as in the card of the pattern.
export function patternDiagrams(p, hl = 'h4') {
  const gs = arr(p.mechanism?.generic_steps), steps = arr(p.mechanism?.steps);
  if (!gs.length && !steps.length) return null;
  const spec = personalSpec(p), shown = stepsOf(p);
  const strip = wantsSwing({ ...p, mechanism: { ...p.mechanism, steps: shown } }) ? swingStrip(shown) : null;
  const flow = isStepBackPattern(p) ? flowStrip(p) : null;
  return h('div', { class: 'pt-diagrams', 'data-pattern': p.key },
    flow,
    steps.length ? h('div', { class: 'pt-diagram' }, h(hl, { class: 'sub-h' }, 'The pattern in these messages'), diagramBlock(spec, null, `p:${p.id}:words:mine`, strip)) : null,
    gs.length ? h('div', { class: 'pt-diagram pt-how-open' }, h(hl, { class: 'sub-h' }, 'How this kind of pattern works'), h('p', { class: 'small muted' }, 'This picture is about the pattern type. It has no words from your chat.'), diagramBlock(genericSpec(p), null, `p:${p.id}:words:how`)) : null);
}

function patternCard(p, hl = 'h3') {
  const tid = nextId('pt'), c = CONF[p.confidence] || CONF.possible;
  const gs = arr(p.mechanism?.generic_steps), steps = arr(p.mechanism?.steps), ce = arr(p.counter_evidence);
  const cats2 = arr(p.categories);
  const spec = personalSpec(p), shown = stepsOf(p);
  const strip = wantsSwing({ ...p, mechanism: { ...p.mechanism, steps: shown } }) ? swingStrip(shown) : null;
  const flow = isStepBackPattern(p) ? flowStrip(p) : null;
  // The chat can only explain a result the server still has: not after the run was stopped.
  // The name for a screen reader starts with the visible words and adds the title and the place of the pattern: two patterns can have one title (audit wave 4, PG-06).
  const where = patternWhere(p);
  const ask = S.jobId && !shownKept() ? h('button', { class: 'btn btn-sm', type: 'button', 'data-fkey': `explain:${p.id}`, 'aria-label': `Explain this pattern: ${p.name}${where ? `, ${where}` : ''}`,
    on: { click: (e) => openChat({ prefill: explainText(p), from: e.currentTarget }) } }, icon('message'), 'Explain this pattern') : null;
  return h('article', { class: 'pt-card', id: `pattern-${p.id}`, tabindex: '-1', 'aria-labelledby': tid, 'data-pattern': p.key, 'data-anchor': `pattern:${p.id}` },
    h('div', { class: 'pt-head' },
      h('div', { class: 'pt-title' }, h(hl, { id: tid }, p.name),
        h('span', { class: `conf-badge cf-${p.confidence}`, title: c.note }, icon(c.icon), c.label),
        (shownKept() ? shownKept().change : S.change)?.patterns?.has(p.id) ? newTag() : null,
        unconfirmedTag(p),
        p.source ? h('span', { class: 'tag' }, SOURCE[p.source] || '') : null,
        p.in_focus === false ? h('span', { class: 'out-ctx' }, 'Outside your questions') : null),
      p.definition ? h('p', { class: 'pt-def' }, p.definition) : null,
      checkNote(p),
      h('div', { class: 'pt-gauges' }, meter(p),
        h('span', { class: 'small muted' }, `${c.label}: ${c.note.charAt(0).toLowerCase()}${c.note.slice(1)}. `, p.mechanism?.loop ? `Goes round ${plural(p.mechanism.loop.repeats, 'time')}, messages ${p.mechanism.loop.from_n} to ${p.mechanism.loop.to_n}.` : '')),
      ask ? h('div', { class: 'pt-actions no-print' }, ask) : null,
      relatedRow(shownKept() ? shownKept().result : S.result, p),
      flow),
    steps.length ? h('div', { class: 'pt-diagram' }, h('h4', { class: 'sub-h' }, 'The pattern in these messages'), diagramBlock(spec, null, `p:${p.id}:words:mine`, strip)) : null,
    h('div', { class: 'pt-core' },
      gs.length ? h('div', { class: 'pt-box mech' }, h('h4', null, `Mechanism in ${gs.length} steps`), h('ol', null, gs.map((t) => h('li', null, t)))) : null,
      p.function ? h('div', { class: 'pt-box func' }, h('h4', null, 'What it does'), h('p', null, p.function), p.why_confusing ? h('h4', { class: 'pt-sub' }, 'Why it can feel confusing') : null, p.why_confusing ? h('p', null, p.why_confusing) : null) : null),
    h('div', { class: 'pt-cols' }, list('Other explanations', p.alternatives, 'alt'), list('What to check', p.what_to_check, 'chk')),
    ce.length ? h('div', { class: 'pt-counter' }, icon('info'), h('div', null, h('h4', null, 'Signs pointing the other way'),
      h('ul', null, ce.map((e) => h('li', null, h('span', { class: 'n' }, `#${e.n}`), ' ', h('b', null, bdi(e.who)), ': ', `“${cut(e.excerpt, 80)}”`,
        e.what_happens ? h('span', { class: 'small muted pt-ce-what' }, e.what_happens) : null))))) : null,
    cats2.length ? h('div', { class: 'pt-cats', 'aria-label': 'Questions this pattern helps answer' }, h('span', { class: 'muted small' }, 'Helps answer: '), cats2.map((id) => h('span', { class: 'tag' }, catLabel(id)))) : null,
    gs.length ? h('details', { class: 'evidence pt-how', 'data-key': `p:${p.id}:how` }, h('summary', { 'aria-label': named('How this pattern works', p.name, where) }, icon('chevron'), 'How this pattern works'),
      h('div', { class: 'pt-how-in' }, h('p', { class: 'small muted' }, 'This picture is about the pattern type. It has no words from your chat.'), diagramBlock(genericSpec(p), null, `p:${p.id}:words:how`))) : null,
    steps.length ? h('details', { class: 'evidence', 'data-key': `p:${p.id}:ev` }, h('summary', { 'aria-label': named(`Messages in this pattern (${evidenceRows(p).length})`, p.name, where) }, icon('chevron'), `Messages in this pattern (${evidenceRows(p).length})`),
      h('div', { class: 'ev-list' }, evidenceRows(p).map((s) => h('div', { class: 'ev' }, h('span', { class: 'n' }, s.n == null ? '' : `#${s.n}`),
        h('div', { class: 'ev-main' }, h('div', { class: 'who' }, bdi(s.who)), h('blockquote', null, cut(s.excerpt, 80)), s.what_happens ? h('div', { class: 'cue' }, s.what_happens) : null))))) : null);
}

/* ---------- pattern map ---------- */
export function patternMap(R, patterns, openCard) {
  const map = arr(R.pattern_map).length ? R.pattern_map : patterns.map((p) => ({ pattern_id: p.id, key: p.key, strength: p.strength, from_n: arr(p.mechanism?.steps)[0]?.n, to_n: arr(p.mechanism?.steps).slice(-1)[0]?.n }));
  const rows = map.map((m) => ({ m, p: patterns.find((x) => x.id === m.pattern_id) })).filter((r) => r.p && r.m.from_n != null)
    .sort((a, b) => b.m.strength - a.m.strength);
  if (!rows.length) return null;
  const total = Math.max(arr(R.timeline).length ? R.timeline[R.timeline.length - 1].to_n : 0, R.summary?.messages_in_scope || 0, ...rows.map((r) => r.m.to_n), 2);
  const pos = (n) => ((n - 1) / (total - 1)) * 100;
  return h('div', { class: 'pmap', role: 'group', 'aria-label': 'Pattern map. Each bar shows where a pattern runs along the chat. Pick one to see it.' },
    h('div', { class: 'pmap-axis', 'aria-hidden': 'true' }, h('span', null, 'Message 1'), h('span', null, `Message ${total.toLocaleString()}`)),
    rows.map(({ m, p }) => {
      const s = strengthOf({ strength: m.strength }), l = pos(m.from_n), w = Math.max(2.5, pos(m.to_n) - l);
      const left = Math.min(l, 100 - w);
      return h('div', { class: 'pmap-row' },
        h('div', { class: 'pmap-name' }, h('b', null, p.name), h('span', { class: 'small muted' }, `${STRENGTH_WORDS[s - 1]}, messages ${m.from_n} to ${m.to_n}`)),
        h('div', { class: 'pmap-track' },
          h('button', { class: `pmap-bar s${s}`, type: 'button', style: { left: `${left}%`, width: `${w}%` }, 'aria-label': `${p.name}, strength ${s} of 5, messages ${m.from_n} to ${m.to_n}. Show this pattern.`, title: `${p.name}: messages ${m.from_n} to ${m.to_n}`, on: { click: () => openCard(p.id) } },
            h('span', { 'aria-hidden': 'true' }, `${s}/5`))));
    }));
}

/* ---------- patterns section ---------- */
// opts.hidden: how many patterns the level of the meter keeps out of sight. opts.up and opts.onUp: the next level that shows more, and what to do to go there. opts.lensOn: the meter can move.
export function patternsSection(R, opts = {}) {
  const hidden = opts.hidden || 0;
  const all = arr(R.patterns).slice().sort((a, b) => (b.strength || 0) - (a.strength || 0));
  const aiOn = R.summary?.engine_used?.key && R.summary.engine_used.key !== 'rules';
  const waiting = S.running && isPartial(R) && !shownKept();                                  // the quick results are on screen and the AI still reads
  const mine = all.filter((p) => p.in_focus !== false), other = all.filter((p) => p.in_focus === false);
  const otherDetails = other.length ? h('details', { class: 'evidence pt-other', 'data-key': 'pt-other' }, h('summary', null, icon('chevron'), `Other patterns outside your questions (${other.length})`),
    h('div', { class: 'pt-list-wrap' }, other.map((p) => patternCard(p, 'h4')))) : null;
  const openCard = (id) => {
    if (otherDetails && other.some((p) => p.id === id)) otherDetails.open = true;
    const el = document.getElementById(`pattern-${id}`);
    if (!el) return;
    for (let n = el.closest('.folded'); n; n = n.parentElement?.closest('.folded')) { n.classList.remove('folded'); n.querySelector(':scope > .section-title .fold-btn')?.setAttribute('aria-expanded', 'true'); }
    el.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
    el.focus({ preventScroll: true });
    announce(`Showing ${all.find((p) => p.id === id)?.name || 'the pattern'}.`);
  };
  const map = all.length ? patternMap(R, all, openCard) : null;
  return h('section', { class: 'res-block patterns-block', 'aria-labelledby': 'h-patterns', 'data-anchor': 'sec:patterns' },
    h('h2', { id: 'h-patterns', class: 'sr-only', tabindex: '-1' }, 'Patterns Map'),          // no visible heading and no long explanation (owner request 2026-11-09)
    waiting ? callout('info', null, h('p', null, all.length ? 'These patterns come from word rules so far. The AI is still reading. It may add more patterns or make some of them stronger.' : 'The word rules did not find a pattern yet. The AI is still reading and may find some.')) : null,
    all.length ? [
      map ? h('div', { class: 'res-block' }, h('h3', null, 'Pattern map'), h('p', { class: 'small muted' }, 'Where each pattern runs along the chat. A longer bar means the steps are spread over more messages.'), map) : null,
      mine.length ? h('div', { class: 'pt-list-wrap' }, mine.map((p) => patternCard(p))) : h('p', { class: 'muted' }, 'No patterns fit the questions you picked.'),
      otherDetails,
      hidden > 0 ? h('p', { class: 'small muted lens-more' }, `${hidden.toLocaleString()} more ${hidden === 1 ? 'pattern shows' : 'patterns show'} at a higher level.`) : null,
    ] : (waiting ? null : hidden > 0 && opts.up ? h('div', { class: 'empty' }, icon('eye'),
      h('h3', null, 'No patterns at this level.'),
      h('p', null, `${plural(hidden, 'pattern')} ${hidden === 1 ? 'shows' : 'show'} at a higher level. That does not mean nothing is there.`),
      h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => opts.onUp?.(opts.up) } }, icon('sliders'), `Show Level ${opts.up}`)) : h('div', { class: 'empty' }, icon('eye'),
      h('h3', null, 'No patterns were shown.'),
      h('p', null, 'That does not mean nothing is there. Patterns need several messages that fit together, in order.'),
      h('p', { class: 'small muted' }, opts.lensOn ? (aiOn ? 'No pattern shows at any level. You can try other dates.' : 'No pattern shows at any level. An AI engine can look closer.') : (aiOn ? 'You can try the Very sensitive choice to also see patterns we are only a little sure about.' : 'You can try the Very sensitive choice, or an AI engine, to look closer.')))));
}
