// The DEM block's numbers (pure functions, no browser). Run: node web/tests/dem_panel.mjs
import { demFacts, attemptLine, fallLine } from '../js/dem_panel.js';
let bad = 0, count = 0;
const eq = (a, b, m) => { count++; if (JSON.stringify(a) !== JSON.stringify(b)) { bad++; console.log('FAIL', m, JSON.stringify(a), JSON.stringify(b)); } };
eq(demFacts(null), null, 'no dem yet');
eq(demFacts({ status: 'not_read', reason: 'Needs the AI reader.' }), { read: false, reason: 'Needs the AI reader.' }, 'not read is never calm');
const d = demFacts({ status: 'read', level: 3, max_level: 4, counts: { tried: 2, accepted: 1, rejected: 1, waiting: 0 }, attempts: [], falls: [], relapses: [18], resolved_at: 17, rungs_reached: [3, 5], speed: 4, depth: 1, end_note: null, hr_last_held: null, timeline: [], fall_without_behaviour: false });
eq([d.read, d.levelName, d.maxName, d.resolvedAt, d.relapses, d.speed], [true, 'D3 Calmed', 'D4 Resolved', 17, [18], 4], 'facts');
eq(attemptLine({ n: 5, rung: 3, kind: 'party', outcome: 'accepted', res_n: 6 }), 'message 5: Repair, accepted (answer at message 6)', 'attempt line');
eq(attemptLine({ n: 5, rung: 2, kind: 'third', outcome: 'waiting', res_n: null }), 'message 5: Empathy (from someone outside the conflict), waiting for an answer', 'third person line');
eq(fallLine({ n: 8, from: 3, to: 2, kind: 'cooldown_only' }).includes('no calming message before it'), true, 'cool-down fall says so');
console.log(bad ? `${bad} of ${count} failed` : `all ${count} pass`); process.exit(bad ? 1 : 0);
