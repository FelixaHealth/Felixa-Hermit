// The time and the price on the page against the server's own sums (check.mjs runs this; it needs no browser).
// tests/test_estimate_grid.py builds a grid with the real estimate.py functions (every engine and model, both depths, seven chat lengths, no track / Empathy alone / Empathy and others / others without Empathy, with and without a
// model chosen for the tracks) and writes it to web/tests/fixtures/estimate_grid.json together with the numbers the page is given (GET /api/options: engine_modes and each engine's modes). Here the page's own function
// (live_estimate.js, runFigures: the one steps.js calls) is held to it: whole seconds within half a second of the server's seconds (the page rounds), the unrounded seconds within a thousandth, the price within a hundredth of a cent (the server rounds it to that).
// If estimate.py changes, run `pytest tests/test_estimate_grid.py` (it rewrites the file) and then this check: it fails until the page does the same sum.
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

export async function liveChecks({ need, root }) {
  const file = join(root, 'tests', 'fixtures', 'estimate_grid.json');
  need(existsSync(file), 'estimate grid: web/tests/fixtures/estimate_grid.json is missing (run tests/test_estimate_grid.py)');
  if (!existsSync(file)) return;
  const grid = JSON.parse(readFileSync(file, 'utf8')), em = grid.options.engine_modes, L = await import('../js/live.js'), X = await import('../js/live_estimate.js');
  const modeOf = (key, depth) => (grid.options.modes[key] || []).find((m) => m.key === depth);
  const misses = [], none = [];
  let worstSec = 0, worstUsd = 0;
  for (const c of grid.cases) {
    const mode = modeOf(c.engine, c.mode), args = { key: c.engine, mode, model: c.model, n: c.n, ticked: c.ticked, empathy: c.empathy, chosen: c.chosen || undefined };
    const got = X.runFigures(em, { ...args, none: false }), cut = X.runFigures(em, { ...args, none: true });
    const dSec = Math.abs(got.raw - c.seconds), dUsd = Math.abs(got.usd - (c.usd ?? 0));
    worstSec = Math.max(worstSec, dSec); worstUsd = Math.max(worstUsd, dUsd);
    if (!(dSec <= 0.001) || !(Math.abs(got.sec - c.seconds) <= 0.5001) || !(dUsd <= 0.0001)) misses.push([c, got]);
    if (!(Math.abs(cut.raw - c.none_seconds) <= 0.001) || !(Math.abs(cut.sec - c.none_seconds) <= 0.5001) || !(Math.abs(cut.usd - (c.none_usd ?? 0)) <= 0.0001)) none.push([c, cut]);
  }
  need(misses.length === 0, `estimate grid: the page's seconds and price are the server's for all ${grid.cases.length} combinations (worst: ${worstSec.toFixed(4)} s, ${worstUsd.toFixed(5)} dollars); first misses: ${JSON.stringify(misses.slice(0, 2))}`);
  need(none.length === 0, `estimate grid: with no category read the page's seconds and price are the server's (first misses: ${JSON.stringify(none.slice(0, 2))})`);

  // the reason this check exists: Empathy and other tracks take TWO passes; Empathy alone takes one; the same tracks without Empathy take one
  const pass = (k, empathy, n = 1000) => L.trackPass(em, 'claude_cli', 'haiku', n, k, undefined, undefined, empathy);
  const one = pass(1, true), many = pass(3, true), flat = pass(3, false), plain = pass(1, false);
  need(one.calls === plain.calls && many.calls === 2 * plain.calls && flat.calls === plain.calls && many.seconds > flat.seconds && one.seconds === plain.seconds, 'estimate grid: Empathy with other tracks is two passes (twice the calls), Empathy alone one, the other tracks without Empathy one', { one, many, flat, plain });
  // a server from before the Empathy pass sends no engine_modes.empathy: one pass for all the ticked tracks, as it was
  const old = { ...em, empathy: undefined };
  need(L.trackPass(old, 'claude_cli', 'haiku', 1000, 3, undefined, undefined, true).calls === plain.calls, 'estimate grid: an older server (no Empathy numbers) is counted as one pass');
  // a server that sends no formula (the fake one) keeps the straight line of the depth card
  const bare = { ...em, estimate: { overhead: 1, engines: { claude_cli: { calls_at_once: 3, reads_up_to: 2000 } } } }, m = modeOf('claude_cli', 'screening');
  need(X.depthSeconds(bare, 'claude_cli', 'haiku', 'screening', 100) === null && X.runFigures(bare, { key: 'claude_cli', mode: m, model: 'haiku', n: 100, ticked: 0, empathy: false }).sec === L.modeSeconds(m, 100, 'haiku'), 'estimate grid: with no formula from the server the depth card\'s straight line is used');
  need(X.depthSeconds(em, 'rules', null, 'screening', 100) === null && X.depthSeconds(em, 'claude_cli', 'haiku', 'screening', 0) === null && X.depthSeconds(undefined, 'claude_cli', 'haiku', 'screening', 100) === null, 'estimate grid: no time for the word rules, for no message, or from a server that sent nothing');
  need(X.depthSeconds(em, 'claude_cli', 'haiku', 'quick', 350) === X.depthSeconds(em, 'claude_cli', 'haiku', 'screening', 350), 'estimate grid: an old depth name (quick) is read as Screening');
  // the server's numbers for the Empathy pass reach the page
  need(em.empathy && em.empathy.messages_per_call === em.tracks.messages_per_call && em.empathy.chars.base > 0 && em.empathy.chars.per_message > 0, 'estimate grid: the options carry the numbers of the Empathy pass');
  // the fake server sends the same Empathy numbers as the real one, and counts the two passes in its answer to POST /api/estimate
  const mock = readFileSync(join(root, 'js', 'mock.js'), 'utf8'), mm = /empathy: \{ messages_per_call: TRACK_PER_CALL, chars: \{ base: (\d+), per_message: (\d+) \} \}/.exec(mock);
  need(mm && Number(mm[1]) === em.empathy.chars.base && Number(mm[2]) === em.empathy.chars.per_message && /calls = \(ticked - \(emp \? 1 : 0\) > 0 \? pass : 0\) \+ \(emp \? pass : 0\)/.test(mock), 'estimate grid: the fake server sends the Empathy numbers of the real one and counts the Empathy pass in POST /api/estimate');
}

// run on its own: node web/tests/live_checks.mjs
if (process.argv[1] && process.argv[1].endsWith('live_checks.mjs')) {
  const { fileURLToPath } = await import('node:url'), { dirname } = await import('node:path');
  let bad = 0; const root = join(dirname(fileURLToPath(import.meta.url)), '..');
  await liveChecks({ need: (c, m) => { if (!c) { bad++; console.error('FAIL', m); } }, root });
  console.log(bad ? `${bad} problem(s)` : 'ok: the page and the server work out the same time and price'); process.exit(bad ? 1 : 0);
}
