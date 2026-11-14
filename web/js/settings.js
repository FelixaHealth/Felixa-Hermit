// The boxes of the Track group on the Focus step that the person can set (the words and the logic are in js/settings_core.js, which node tests): the two minimums for a direction, and which AI reads the tracks.
// Built with h() only (text nodes, no markup from data). Each box is hidden while no track is ticked (and the model box for the word rules); `refresh()` shows or hides them and is called each time the Focus step is drawn again.
import { h, nextId } from './dom.js';
import { S } from './state.js';
import { announce } from './ui.js';
import { approx, dollars, cap } from './live.js';
import { MIN_LEGEND, MIN_HINT, MIN_HITS_LABEL, MIN_READ_LABEL, MIN_WARN, MIN_FLOOR, MIN_CHANCE, MIN_RESET, MODEL_LEGEND, MODEL_HINT, MODEL_RESET, MIN_DEFAULT, MIN_RANGE,
  setMin, minValue, minChosen, resetMin, clearMinProblems, incognitoRunLine, couldNotRead, tracksOptions, suggestedTrack, chosenTracksModel, pickTracksModel, trackLabel } from './settings_core.js';

// figures(id) -> { sec, usd }: the seconds and the price that the Tracks pass adds with that model (steps.js knows the chat and the depth). onChange runs after a choice, so the summaries follow.
export function trackExtras({ figures, onChange, ticked }) {
  clearMinProblems();                                              // a number typed before and left behind is not on the page now
  /* ---- the minimums ---- */
  const mid = nextId('min'), hintId = `${mid}-h`;
  const reset = h('button', { class: 'set-reset', type: 'button', 'data-reset': 'min', on: { click: () => { resetMin(); paintMin(); onChange(); announce('The usual numbers are back.'); inputs.hits.focus({ preventScroll: true }); } } }, MIN_RESET);
  const inputs = {};
  function field(kind, label) {
    const id = nextId('minf'), [lo, hi] = MIN_RANGE[kind], msg = h('p', { class: 'field-error', id: `${id}-e`, role: 'alert' });
    const input = h('input', { class: 'input num-in', id, type: 'number', inputmode: 'numeric', min: String(lo), max: String(hi), step: '1', placeholder: String(MIN_DEFAULT[kind]), 'data-min': kind, 'aria-describedby': `${hintId} ${id}-e` });
    inputs[kind] = input;
    input.addEventListener('input', () => { const p = setMin(kind, input.validity && input.validity.badInput ? 'x' : input.value);          // a lone "-" or "e" makes the box read empty: it is still not a number
      input.setAttribute('aria-invalid', String(!!p)); msg.textContent = p || ''; reset.hidden = !minChosen(); onChange(); });
    return h('div', { class: 'field min-field' }, h('label', { for: id }, label), input, msg);
  }
  const minNode = h('div', { class: 'track-extra min-box', role: 'group', 'aria-labelledby': mid, 'data-part': 'min' },
    h('p', { class: 'label', id: mid }, MIN_LEGEND),
    h('p', { class: 'hint', id: hintId }, MIN_HINT),
    h('div', { class: 'min-fields' }, field('hits', MIN_HITS_LABEL), field('read', MIN_READ_LABEL)),
    h('p', { class: 'hint min-warn' }, MIN_WARN),
    h('p', { class: 'hint min-floor' }, MIN_FLOOR),
    h('p', { class: 'hint min-chance' }, MIN_CHANCE),
    h('div', null, reset));
  function paintMin() {
    for (const k of ['hits', 'read']) { inputs[k].value = minValue(k) !== null ? String(minValue(k)) : ''; inputs[k].removeAttribute('aria-invalid'); inputs[k].closest('.field').querySelector('.field-error').textContent = ''; }
    reset.hidden = !minChosen();
  }
  paintMin();

  /* ---- which AI reads the tracks ---- */
  const lid = nextId('tm'), opts = tracksOptions(), name = nextId('tmo'), radios = [], figs = [];
  const resetModel = h('button', { class: 'set-reset', type: 'button', 'data-reset': 'model', on: { click: () => { pickTracksModel(suggestedTrack()?.id); paintModel(); onChange(); announce('The suggested AI reads the tracks.'); } } }, MODEL_RESET);
  const why = (o) => String(o.why || '').replace(/^Suggested[.:]\s*/, '');
  function figLine(o) {
    const f = figures(o.id) || {}, sec = Number(f.sec), usd = dollars(f.usd), time = Number.isFinite(sec) && sec > 0 ? `${cap(approx(sec))} more` : '';
    return [time, usd].filter(Boolean).join(', ') + (time || usd ? '.' : '');
  }
  const modelNode = h('div', { class: 'track-extra tm-box', role: 'radiogroup', 'aria-labelledby': lid, 'data-part': 'model' },
    h('p', { class: 'label', id: lid }, MODEL_LEGEND),
    h('p', { class: 'hint' }, MODEL_HINT),
    opts.map((o) => {
      const nid = nextId('tmn'), did = nextId('tmd'), input = h('input', { type: 'radio', name, value: o.id, 'aria-labelledby': nid, 'aria-describedby': did, on: { change: () => { pickTracksModel(o.id); paintModel(); onChange(); } } });   // the name is the bold words; the reason and the time are the description, so a screen reader does not say them twice
      radios.push([o, input]);
      const fig = h('span', { class: 'tm-fig' }); figs.push([o, fig]);
      return h('label', { class: 'check tm-opt', 'data-id': o.id }, input, h('span', null, h('b', { id: nid }, trackLabel(o) + (o.suggested ? ' (suggested)' : '')), ' ', h('span', { id: did }, h('span', { class: 'tm-why' }, why(o)), ' ', fig)));
    }),
    h('div', null, resetModel));
  function paintModel() {
    const on = chosenTracksModel() || suggestedTrack()?.id;
    radios.forEach(([o, input]) => { input.checked = o.id === on; });
    resetModel.hidden = chosenTracksModel() === null;
  }
  paintModel();

  const node = h('div', { class: 'track-extras' }, minNode, modelNode);
  function refresh() {
    const on = ticked().length > 0, aiOn = !!S.options?.engine_modes?.tracks && typeof S.options.engine_modes.tracks === 'object';
    minNode.hidden = !(on && aiOn);
    modelNode.hidden = !(on && opts.length > 0);
    if (on) figs.forEach(([o, el]) => { el.textContent = figLine(o); });             // the time and the price follow the tracks that are ticked
  }
  refresh();
  return { node, refresh };
}

// The Results page: the line that says whether the run was read in Incognito, put under the engine in the strip (the strip is drawn by results.js; this finds the box that is called Engine).
export function addRunLine(strip) {
  const text = incognitoRunLine();
  if (!text || !strip) return;
  const box = [...strip.querySelectorAll('.stat')].find((x) => (x.querySelector('.k') || {}).textContent === 'Engine');
  if (box) box.append(h('div', { class: 'sub run-line', 'data-run': 'incognito' }, text));
}

// The Results page: when the model that was asked to read the tracks could not read any part of the chat (the word rules read them), one sentence and a button that picks the next best model and goes to the Review step.
// Only while the engine of the setup is the engine of the run (the list of models is that engine's).
export function retryBox(R, ctx) {
  const key = S.run && S.run.engine;
  if (!key || key !== S.engine.key) return null;
  const c = couldNotRead(R, S.run.tracksModel, key);
  if (!c) return null;
  return h('div', { class: 'tm-retry no-print', 'data-part': 'retry' },
    h('p', { class: 'small' }, c.text),
    h('div', null, h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => { pickTracksModel(c.next.id); ctx.go('review'); } } }, `Run again with ${trackLabel(c.next)}`)));
}
