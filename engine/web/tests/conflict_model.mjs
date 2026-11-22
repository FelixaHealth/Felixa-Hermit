// Pure check of the incident model (no browser): crafted Core result -> named incidents.
import { buildIncidents } from '../js/conflict_model.js';
let bad = 0, n = 0; const ok = (c, m, x) => { n++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };
ok(buildIncidents({}) === null, 'no escalation gives null');
const R = { escalation: { summary: { messages: 20 }, events: [{ n: 3, kind: 'harm', code: 'ESC-02', intensity: 2, quote: 'you always do this' }, { n: 5, kind: 'harm', code: 'ESC-05', intensity: 3, quote: 'idiot' }, { n: 7, kind: 'repair', tag: 'apology', quote: 'sorry' }], escalation_starts: [3], episodes: [{ episode_id: 'E001', stage: 'S3', ns: [3, 5, 7], deescalation: { state: 'cooling', steps: 1, levels: [], green_flags: [] } }] }, conflict: { matches: [] } };
const M = buildIncidents(R);
ok(M && Array.isArray(M.incidents) && M.slots.length === 10, 'ten slots and incidents', M && M.slots && M.slots.length);
if (M && M.incidents[0]) { const i = M.incidents[0]; ok(i.id === 'E001' && i.name.length > 3 && i.types.length <= 2 && i.steps.length >= 2, 'incident is named and has steps', i); }
console.log(bad ? `FAILED: ${n} model checks, ${bad} failed` : `ok: ${n} model checks passed`); process.exit(bad ? 1 : 0);
