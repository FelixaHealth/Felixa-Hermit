// Pure checks of the prediction model (no browser): sizes, ranges, order, High Risk floor, determinism, the test on the chat itself.
import { predict, windowsOf, scored, DEFAULT_WEIGHTS, WINDOW, MIN_WINDOWS } from '../js/predict_model.js';
let bad = 0, n = 0; const ok = (c, m, x) => { n++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };
const chat = (total, levelAt, opts = {}) => {
  const events = [], levels = [];
  for (let k = 1; k <= total; k++) { const lv = levelAt(k); if (lv > 0) { events.push({ n: k, kind: 'harm', intensity: lv, episode_id: 'E001' }); levels.push({ n: k, level: lv }); } if (opts.repair && opts.repair(k)) events.push({ n: k, kind: 'repair', episode_id: 'E001' }); }
  return { summary: { messages_in_scope: total }, escalation: { summary: { messages: total }, events, episodes: [{ episode_id: 'E001', stage: 'S2', ns: events.map((e) => e.n), deescalation: { levels } }], escalation_starts: [] }, conflict: { matches: [] }, tracks: [], safety: { held: (opts.held || []).map((n) => ({ n })) } };
};
const rising = chat(100, (k) => (k < 30 ? 0 : k < 50 ? 1 : k < 75 ? 2 : 3));
const calm = chat(100, (k) => (k % 25 === 0 ? 1 : 0), { repair: (k) => k % 10 === 0 });
ok(predict({}) === null, 'a result without Escalation gives null');
const tiny = predict(chat(15, () => 0)); ok(tiny && tiny.tooShort && tiny.needMessages === MIN_WINDOWS * WINDOW, 'under 20 messages: too short', tiny);
const a = predict(rising), b = predict(calm), a2 = predict(rising);
ok(a && a.windows === 20 && a.sw.length === 20, '100 messages are 20 windows of 5', a && a.windows);
for (const [name, r] of [['rising', a], ['calm', b]]) for (const k of ['escalation', 'conflict', 'healthy']) { const f = r.forecast[k]; ok(f.p >= 0 && f.p <= 1 && f.lo <= f.p + 1e-9 && f.p <= f.hi + 1e-9, `${name} ${k}: a probability with a range around it`, f); }
const quiet = predict(chat(100, () => 0));
ok(quiet.forecast.escalation.p < 0.2 && b.forecast.healthy.p > a.forecast.healthy.p, 'a quiet chat forecasts little escalation, and a calm one more healthy talk than a rising one', { quiet: quiet.forecast.escalation.p, risingHealthy: a.forecast.healthy.p, calmHealthy: b.forecast.healthy.p });
ok(a.forecast.escalation.atTop && a.labels.escalation === 'At the top level', 'a chat at the top level says so');
ok(JSON.stringify(a.forecast) === JSON.stringify(a2.forecast), 'the same chat gives the same forecast (seeded)');
ok(a.tests.escalation.tests >= 8 && a.tests.escalation.enough, '100 messages can be tested on themselves', a.tests.escalation);
ok(predict(chat(39, () => 0)).tests.escalation.enough === false, 'a 39-message chat cannot be tested', predict(chat(39, () => 0)).tests.escalation);
const hr = predict(chat(60, () => 0, { held: [31] })), noHr = predict(chat(60, () => 0));
ok(hr.sw[6].state === 3 && noHr.sw[6].state === 0, 'a High Risk match puts its window at the top level, whatever the rest says', hr.sw[6]);
ok(a.sens.escalation.lo <= a.forecast.escalation.p + 0.05 && a.sens.escalation.hi >= a.sens.escalation.lo, 'the weight sensitivity gives a range');
const w2 = predict(calm, { ...DEFAULT_WEIGHTS, level: 3 }); ok(w2 && w2.sw.some((w) => w.x > 2.5), 'the weights change the window scores');
const wins = scored(windowsOf(rising).windows); ok(wins.every((w) => w.state >= 0 && w.state <= 3), 'every level is 0 to 3');
console.log(bad ? `FAILED: ${n} prediction checks, ${bad} failed` : `ok: ${n} prediction checks passed`); process.exit(bad ? 1 : 0);
