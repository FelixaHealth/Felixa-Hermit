// The time of one run with no track ticked, worked out the way the server works it out (server/ptb_app/estimate.py, seconds()) from the numbers it sends in GET /api/options, engine_modes.estimate.
// No DOM in this file, so the node tests can load it. web/tests/live_checks.mjs compares it with the server's own sums (web/tests/fixtures/estimate_grid.json, written by tests/test_estimate_grid.py).
// The Tracks pass and the Empathy pass are added by live.js, trackPass (the same sum as the server's track_work).
// The straight line of the depth cards (seconds per 100 messages, live.js modeSeconds) is only right for a long chat: the fixed seconds and the check calls do not grow with the chat, so a short chat takes more than the line says.
// A server (or a fake one) that does not send all the numbers gets null here, and the page keeps the straight line.
import { modeSeconds, modeCost, trackPass, priceOf } from './live.js';
const num = (x) => (Number.isFinite(Number(x)) ? Number(x) : null);
const DEPTH = { quick: 'screening', thorough: 'in_depth' };

// Seconds for `messages` messages in scope: engine key, model, depth (a key such as "screening"). null when the engine is the word rules, the chat is empty, or a number is missing.
export function depthSeconds(em, key, model, depth, messages) {
  const e = em && em.estimate, eng = e && e.engines && e.engines[key], tbl = eng && eng.seconds, n = Number(messages), mode = DEPTH[depth] || depth;
  if (!e || !tbl || key === 'rules' || !(n > 0)) return null;
  const models = Object.keys(tbl), id = models.includes(model) ? model : models[0], c = tbl[id];                                // a model the table does not know is read like the first (the weakest) one, as estimate.known_model does
  const fixed = num(e.fixed_seconds), per = num(e.per_message_seconds), over = num(e.overhead), share = num(e.share_ai_can_read), win = num(e.messages_per_reading_window && e.messages_per_reading_window[mode]);
  const win2 = num(e.messages_per_second_read_window), pass = num(e.passes && e.passes[mode]), cb = e.check_calls || {};
  const cbase = num(cb.base && cb.base[mode]), cper = num(cb.per_message_read && cb.per_message_read[mode]), ccap = num(cb.cap && cb.cap[mode]), par = num(eng.calls_at_once), most = num(eng.reads_up_to);
  const a = num(c && c.reading_window), s = num(c && c.second_look_per_message), big = num(c && c.big_picture), k = num(c && c.check_call);
  if ([fixed, per, over, share, win, win2, pass, cbase, cper, ccap, par, most, a, s, big, k].some((x) => x === null) || !(win > 0) || !(win2 > 0)) return null;
  const r = Math.min(most, Math.max(0, Math.ceil(share * n))), checks = r ? Math.min(ccap, cbase + cper * r) : 0;
  const windows = r / win + (mode === 'in_depth' ? r / win2 : 0), work = windows * a + r * s * pass + checks * k;
  return fixed + per * n + (work / Math.max(1, par)) * over + (r ? big : 0);
}

// The price of one run with no track ticked, worked out the way the server does (estimate.py, cost()) from engine_modes.price and the sums of depthSeconds: the characters the first read sends (a straight line between the server's points,
// by the messages read), at the price of the model. 0 for the local engine, null when the server sent no prices (the page then reads the price off the cost points of the depth, live.js modeCost).
export function depthUsd(em, key, model, depth, messages, free) {
  const pr = em && em.price, e = em && em.estimate, eng = e && e.engines && e.engines[key], n = Number(messages), mode = DEPTH[depth] || depth;
  if (key === 'rules' || !(n >= 0)) return null;
  if (free) return 0;
  const pm = priceOf(em, key, model), pts = pr && pr.first_read_chars && pr.first_read_chars[mode], cpt = num(pr && pr.chars_per_token), share = num(pr && pr.output_share && pr.output_share.first_read);
  const sh = num(e && e.share_ai_can_read), most = num(eng && eng.reads_up_to);
  if (!pm || !Array.isArray(pts) || pts.length < 2 || !(cpt > 0) || share === null || sh === null || most === null) return null;
  const r = Math.min(most, Math.max(0, Math.ceil(sh * n)));
  let chars = pts[pts.length - 1][1];
  for (let i = 1; i < pts.length; i++) { const [x0, y0] = pts[i - 1], [x1, y1] = pts[i]; if (r <= x1) { chars = y0 + ((y1 - y0) * (Math.max(0, r) - x0)) / (x1 - x0); break; } }
  return ((chars / cpt) * (pm[0] + share * pm[1])) / 1e6;
}

// The time and the price of one run, as the Engine, Volume and Review steps show them (steps.js, figures): `mode` is one depth of the engine (a mode of GET /api/options), `n` the messages that will be read, `ticked` how many tracks
// are ticked (Empathy counted), `empathy` whether Empathy is one of them, `chosen` the model the person picked for the tracks, `none` no category is read (only the tracks). `em` is engine_modes of GET /api/options.
// { sec (whole seconds), usd, raw (seconds, not rounded) }; sec and usd are null for what is not known.
export function runFigures(em, { key, mode, model, n, ticked, empathy, chosen, none }) {
  const exact = mode ? depthSeconds(em, key, model, mode.key, n) : null;                  // the server's own sum when it sent all its numbers, else the straight line of the depth card
  const sec = exact != null ? exact : modeSeconds(mode, n, model), dollars = mode ? depthUsd(em, key, model, mode.key, n, mode.free) : null, usd = dollars != null ? dollars : modeCost(mode, n, model), t = trackPass(em, key, model, n, ticked, mode, chosen, empathy);
  if (none) {                                                                              // no category is read: only the Tracks pass is left, and the first look at the start (the server's own fixed seconds and seconds for each message)
    const e = (em && em.estimate) || {}, raw = (Number(e.fixed_seconds) || 0) + (Number(e.per_message_seconds) || 0) * n + t.seconds;
    return { sec: sec == null ? sec : Math.round(raw), usd: usd == null ? usd : t.usd, raw: sec == null ? null : raw };
  }
  return { sec: sec == null ? sec : Math.round(sec + t.seconds), usd: usd == null ? usd : usd + t.usd, raw: sec == null ? null : sec + t.seconds };
}
