// The Conflict page's picture of a chat, made from what is already in the result: the exchanges of the Escalation Core (steps, how hot, flags) and the matches of the Conflict module (which kind of conflict). Pure: no DOM, nothing stored.
// An incident is an exchange that has something marked in it. Its name is the kind of conflict (two names when there are two kinds, in the order they came). Everything is about messages, never people.
import { KINDS, LADDER, STEP_OF, CALM_OF, TYPE_OF, TYPE_OF_STEP } from './conflict_kinds.js';

const num = (v) => Number(v) || 0;
const STAGE_IDX = { S0: 0, S1: 1, S2: 2, S3: 3, S4: 4 };
export const SLOTS = 10;

function stepOf(ev, level, stageIdx) {
  const calm = ev.kind === 'repair';
  const tag = (ev.tags || []).find((t) => CALM_OF[t]);
  if (calm) { const c = CALM_OF[tag || 'other']; return { kind: 'calm', label: c[0], short: c[1], why: c[2] }; }
  if (ev.kind === 'boundary') { const s = STEP_OF.BND; return { kind: s[0], label: s[1], short: s[2], why: s[3] }; }
  const code = (ev.codes || []).find((c) => STEP_OF[c] && c !== 'BND') || 'ESC-02', s = STEP_OF[code];
  return { kind: s[0], label: s[1], short: s[2], why: s[3], code };
}

export function buildIncidents(R) {
  const E = R && R.escalation, CF = R && R.conflict;
  if (!E || !Array.isArray(E.episodes)) return null;
  const events = Array.isArray(E.events) ? E.events : [], starts = Array.isArray(E.escalation_starts) ? E.escalation_starts : [], total = Math.max(1, num(E.summary && E.summary.messages) || Math.max(1, ...events.map((e) => num(e.n))));
  const quotes = { ...(E.events || []).reduce((m, e) => { m[e.n] = e; return m; }, {}) };
  const matches = (CF && Array.isArray(CF.matches) ? CF.matches : []).filter((m) => m.valence === 'risk' && TYPE_OF[m.detector]);
  const out = [];
  for (const ep of E.episodes) {
    const evs = events.filter((e) => e.episode_id === ep.episode_id).sort((a, b) => a.n - b.n);
    if (!evs.some((e) => e.kind === 'harm') || ep.stage === 'S0') continue;
    const levelAt = new Map(((ep.deescalation && ep.deescalation.levels) || []).map((x) => [x.n, x.level]));
    const stageAt = new Map((ep.stage_timeline || []).map((x) => [x.n, STAGE_IDX[x.stage] || 0]));
    const steps = evs.map((e) => {
      const lv = levelAt.has(e.n) ? levelAt.get(e.n) : num(e.intensity), si = stageAt.get(e.n) || 0, st = stepOf(e, lv, si);
      const heat = st.kind === 'calm' ? Math.min(3, lv) : e.kind === 'boundary' ? Math.max(1, Math.min(3, lv || 1)) : Math.min(4, Math.max(lv, si >= 3 ? si : lv));
      return { n: e.n, kind: st.kind, label: st.label, short: st.short, why: st.why, heat, speaker: e.speaker, t: e.t, quote: e.quote || '', code: st.code || null };
    });
    // the types: the conflict matches that touch this exchange, in the order they came; else the marks of the Core
    const ns = new Set(ep.ns || evs.map((e) => e.n));
    const fromMatches = matches.filter((m) => (m.messages || []).some((n) => ns.has(n))).sort((a, b) => Math.min(...a.messages) - Math.min(...b.messages)).map((m) => TYPE_OF[m.detector]);
    const fromSteps = []; for (const s of steps) if (s.code && TYPE_OF_STEP[s.code]) fromSteps.push(TYPE_OF_STEP[s.code]);
    const uniq = []; for (const t of [...fromMatches, ...fromSteps]) if (!uniq.some((u) => u[0] === t[0])) uniq.push(t);
    const types = uniq.slice(0, 2); if (!types.length) types.push(['Conflict', 'attacks']);
    const hot = steps.filter((s) => s.kind !== 'calm' && s.kind !== 'plain'), peak = Math.max(0, ...steps.map((s) => s.heat)), peakStep = steps.find((s) => s.heat === peak) || steps[0];
    const st0 = starts.find((x) => x.episode_id === ep.episode_id), startN = st0 ? st0.n : (hot[0] || steps[0]).n;
    const turn = steps.find((s) => s.heat >= 3 && s.kind !== 'calm'), calmStep = steps.find((s) => s.kind === 'calm' && s.n > peakStep.n) || steps.find((s) => s.kind === 'calm');
    const d = ep.deescalation || {}, ok = d.state === 'resolved' ? 'calmed' : d.state === 'cooling' ? 'calming' : 'heated';
    const k = steps.findIndex((s) => s === peakStep), calmSteps = d.resolved ? num(d.steps) : null;
    const flags = { Y: startN, ...(turn ? { R: turn.n } : {}), ...(calmStep ? { G: calmStep.n } : {}) };
    const tm = (n) => { const s = steps.find((x) => x.n === n); return s && s.t != null ? s.t : null; };
    const facts = [`Started at message ${startN}`, turn ? `Turned into conflict at ${turn.n}` : 'Never turned into conflict', `Peak: ${LADDER[Math.min(4, peak)]}`, ok === 'calmed' ? `Calmed in ${calmSteps} ${calmSteps === 1 ? 'step' : 'steps'}` : ok === 'calming' ? 'Calming down, not finished' : 'Not calmed down yet'];
    const story = `It started at message ${startN} with ${steps.find((s) => s.n === startN) ? steps.find((s) => s.n === startN).label.toLowerCase() : 'a marked message'}. ${turn ? `It reached conflict at message ${turn.n}.` : `It stayed at ${LADDER[Math.min(4, peak)].toLowerCase()}.`} ${ok === 'calmed' ? `It calmed down in ${calmSteps} ${calmSteps === 1 ? 'step' : 'steps'}.` : ok === 'calming' ? 'It started to calm down.' : 'Nothing in the messages shows it calming down.'}`;
    out.push({ id: ep.episode_id, number: out.length + 1, types, kind: types[0][1], from: Math.min(...evs.map((e) => e.n)), to: Math.max(...evs.map((e) => e.n)), steps, flags, facts, story, state: ok, peak, quotes: quotes, start: startN, calmSteps });
    out[out.length - 1].name = types.map((t, i) => (i ? t[0].charAt(0).toLowerCase() + t[0].slice(1) : t[0])).join(', then ');
  }
  // the slots along the chat: how many marks of each kind, and how hot
  const size = Math.ceil(total / SLOTS), slots = Array.from({ length: SLOTS }, (_, i) => ({ i, from: i * size + 1, to: Math.min(total, (i + 1) * size), kinds: { pressure: [], attacks: [], away: [], calm: [] }, heat: 0 }));
  out.forEach((inc) => inc.steps.forEach((s) => { const sl = slots[Math.min(SLOTS - 1, Math.floor((s.n - 1) / size))]; if (s.kind !== 'plain') sl.kinds[s.kind].push({ ...s, incident: inc.number }); sl.heat = Math.max(sl.heat, s.heat); }));
  const hottest = out.length ? out.reduce((m, i) => (i.peak > m.peak ? i : m), out[0]) : null, hotStep = hottest ? hottest.steps.find((s) => s.heat === hottest.peak) : null;
  const last = out[out.length - 1];
  return { incidents: out, slots, total, size, summary: { count: out.length, calmed: out.filter((i) => i.state === 'calmed').length, hottest: hotStep ? hotStep.n : null, now: last ? (last.state === 'heated' ? 'Still heated' : 'Calmer') : 'Calm' } };
}
