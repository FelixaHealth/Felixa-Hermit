// Dev-only: the `reading` of the Empathy row for the fake backend (?mock=1), built the way the server builds it (server/ptb_app/empathy_read.py): counts of messages for each tag, per 100 read, who, an even spread of examples,
// the derived "sensitivity to distress" (the first message by someone else, among the next 4, that carries a care tag or a failure tag decides), the components, the series, the agreement figures.
// All text and all numbers come from mock/empathy.json and are made up. mock.js calls applyEmpathy() for the Empathy row of an AI run.
// Switch with &emp=...   (nothing: a full reading with every block filled; the chat has three people)
//   &emp=empty       no message carries a tag: every block says "Not detected"
//   &emp=one         a chat with one person: the distress moments have no one to answer them
//   &emp=gaps        a part of the chat was not read (messages 29 to 36, one part failed): the unread stretch is named, one moment "could not be told"
//   &emp=unmeasured  no agreement figure was measured for the model that read the chat (and none for the others)
//   &emp=noagree     the server sent no agreement table at all (`agreement: null`)
//   &emp=sparse      the reading has only some of its parts (the page must draw what is there and not fail)
//   &emp=null        the row carries `reading: null` and `source: "rules"` (the pass for empathy failed; the word count stays, the other tracks were read by the AI)
// `&oldtracks=1` (an older server) sends no `reading` key at all; word rules, the first look and `&trackfail=1` send `reading: null`.
const CARE = ['recognition', 'perspective', 'validation', 'concern', 'support'];
const KINDS = ['dismiss', 'mock', 'minimize', 'exploit'];
const WINDOW = 4;
const round1 = (x) => Math.round(x * 10) / 10;
const spread = (list, n) => (list.length <= n ? list : Array.from({ length: n }, (_, i) => list[Math.round((i * (list.length - 1)) / (n - 1))]));

export function applyEmpathy(row, { q, data, byAi, total, atOf, model, modelLabel, result }) {
  const emp = q.get('emp') || 'full';
  if (!byAi) { row.reading = null; return; }
  if (emp === 'null') { row.reading = null; row.source = 'rules'; row.ai_hits = 0; row.clear = []; return; }          // the pass for empathy failed: the row falls back to the word count, like the server's
  const one = emp === 'one', empty = emp === 'empty', gaps = emp === 'gaps';
  if (one && result && result.summary) result.summary.participants = ['Maya'];          // a chat of one person
  if (gaps) {                                                    // messages 29 to 36 were not read: two stretches of the row have nothing read
    row.series.forEach((s) => { if (s.from_n >= 29 && s.to_n <= 36) { s.read = 0; s.hits = 0; } });
    row.unread = [[29, 36]];
  }
  const readN = (n) => row.series.some((s) => s.read > 0 && n >= s.from_n && n <= s.to_n);
  const who = (n) => (one ? 'P1' : data.speakers[n - 1] || 'P1');
  const tagged = empty ? [] : data.messages.filter((m) => readN(m.n)).map((m) => ({ ...m, who: who(m.n), at: atOf(m.n), tags: row.hits === 0 && q.get('tracknone') === 'empathy' ? m.tags.filter((t) => !CARE.includes(t)) : m.tags })).filter((m) => m.tags.length);
  const tags = (n) => (tagged.find((m) => m.n === n) || { tags: [] }).tags;
  const ex = (m) => ({ n: m.n, who: m.who, at: m.at, text: m.text });
  const countBy = (list) => list.reduce((a, m) => { a[m.who] = (a[m.who] || 0) + 1; return a; }, {});
  const read = row.series.reduce((a, s) => a + s.read, 0);
  const per100 = (c) => (read ? round1((c / read) * 100) : 0);
  const family = (tag) => { const list = tagged.filter((m) => m.tags.includes(tag)); return { count: list.length, per100: per100(list.length), by: countBy(list), examples: spread(list, 4).map(ex) }; };
  const indicators = Object.fromEntries(CARE.map((t) => [t, family(t)]));
  const fails = tagged.filter((m) => m.tags.some((t) => t.startsWith('failure:')));
  const kinds = Object.fromEntries(KINDS.map((k) => { const list = tagged.filter((m) => m.tags.includes(`failure:${k}`)); return [k, { count: list.length, by: countBy(list), examples: spread(list, 4).map(ex) }]; }));
  const failures = { count: fails.length, per100: per100(fails.length), by: countBy(fails), kinds };
  const care = tagged.filter((m) => m.tags.some((t) => CARE.includes(t)));
  const compOf = (names) => tagged.filter((m) => m.tags.some((t) => names.includes(t))).length;
  const components = { cognitive: { count: compOf(['recognition', 'perspective']), from: ['recognition', 'perspective'] }, affective: { count: compOf(['concern']), from: ['concern'] }, behavioural: { count: compOf(['validation', 'support']), from: ['validation', 'support'] } };
  // the pairing of the codebook: the next 4 messages by someone else decide; an unread one among them, with no decision before it, makes it "unclear"
  const moments = tagged.filter((m) => m.tags.includes('distress')), outcome = (m) => {
    let looked = 0, unread = false;
    for (let k = m.n + 1; k <= total && looked < WINDOW; k++) {
      if (who(k) === m.who) continue;
      looked++;
      if (!readN(k)) { unread = true; continue; }
      const t = tags(k);
      if (t.some((x) => x.startsWith('failure:'))) return { k: 'failure', by: k };
      if (t.some((x) => CARE.includes(x))) return { k: 'care', by: k };
    }
    return { k: unread ? 'unclear' : 'none', by: null };
  };
  const decided = moments.map((m) => ({ m, o: outcome(m) }));
  const tally = (list) => ({ care: list.filter((x) => x.o.k === 'care').length, failure: list.filter((x) => x.o.k === 'failure').length, none: list.filter((x) => x.o.k === 'none').length, unclear: list.filter((x) => x.o.k === 'unclear').length });
  const by = {}, answeredBy = {};
  decided.forEach((x) => { (by[x.m.who] = by[x.m.who] || []).push(x); if (x.o.by) { const w = who(x.o.by), a = (answeredBy[w] = answeredBy[w] || { care: 0, failure: 0 }); a[x.o.k] += 1; } });
  const itemFor = ({ m, o }) => ({ n: m.n, who: m.who, at: m.at, text: m.text, outcome: o.k, reply: o.by ? { n: o.by, who: who(o.by), text: (data.messages.find((x) => x.n === o.by) || {}).text || '', tags: tags(o.by).filter((t) => t !== 'distress') } : null });
  const distress = { moments: moments.length, ...tally(decided), window: WINDOW, by: Object.fromEntries(Object.entries(by).map(([k, v]) => [k, { moments: v.length, ...tally(v) }])), answered_by: answeredBy, items: spread(decided, 8).map(itemFor) };
  const series = row.series.map((s) => { const inside = (m) => m.n >= s.from_n && m.n <= s.to_n; return { bucket: s.bucket, from_n: s.from_n, to_n: s.to_n, read: s.read, care: care.filter(inside).length, failures: fails.filter(inside).length, distress: moments.filter(inside).length }; });
  const mine = data.agreement.models.find((m) => m.id === model) || null;
  const agreement = emp === 'noagree' ? null
    : emp === 'unmeasured' ? { measured_on: null, this_model: null, models: data.agreement.models.map((m) => ({ id: m.id, label: m.label, care: { found: null, right: null }, failure: null, distress: null, tags: {} })), helpers: {}, note: '' }
      : { ...data.agreement, this_model: mine };
  row.limit = 'This counts caring wording. The Empathy window also shows how the AI saw distress being answered.';          // like the server (tracks.LIMIT_READ): the reading looks at the replies to distress
  row.reading = {
    version: 'ptb-empathy-1', model, model_label: modelLabel, read, of: total, windows: Math.ceil(total / 30), windows_failed: gaps ? 1 : 0, left_out: 0,
    indicators, failures, distress, components, series, care_messages: care.length, agreement,
  };
  row.marked = care.map((m) => m.n);                             // the row's own numbers follow the reading, like the server's (marked = the messages with a care tag)
  row.hits = care.length; row.ai_hits = care.length; row.share = read ? care.length / read : 0; row.read = read;
  row.series.forEach((s, i) => { s.hits = series[i].care; });
  row.evidence = row.marked.slice(0, 8);
  row.clear = (row.clear || []).filter((n) => row.marked.includes(n));
  if (row.trend) {                                               // the two parts of the comparison follow the stretches
    const k = row.trend.k, part = (rows) => ({ from_n: rows[0].from_n, to_n: rows[rows.length - 1].to_n, hits: rows.reduce((a, x) => a + x.hits, 0), read: rows.reduce((a, x) => a + x.read, 0) });
    row.trend = { k, early: part(row.series.slice(0, k)), late: part(row.series.slice(-k)) };
  }
  if (empty) { row.direction = 'too_few'; row.summary = 'Not detected in the messages read. That does not mean there was none.'; row.examples = []; }
  if (emp === 'sparse') {                                        // only some parts: no components, no failures block, no agreement, a distress block with no list, a care block with no examples
    delete row.reading.components; delete row.reading.failures; delete row.reading.agreement; delete row.reading.series;
    row.reading.indicators = { recognition: { count: 2, per100: 5 }, validation: null };
    row.reading.distress = { moments: 2 };
  }
}
