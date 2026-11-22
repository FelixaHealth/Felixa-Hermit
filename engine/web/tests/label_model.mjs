// Pure check of the labelling step (web/js/label_model.js), no browser: what a label file holds, how it is read back (also when it is damaged or hostile), the counts, false alarms and misses, how often two people agree,
// the stage an exchange really was, the key of the exchange itself, and how a later reading scores against saved labels.
// All the chats here are made up. Run: node web/tests/label_model.mjs
import { itemKey, exchangeKey, currentReading, rescore, trueStage, stagesFor, readerSnapshot, labelLine, parseLabelFile, latest, repeated, tally, agreement, impliedWay, waysFor, ANSWERS, QUESTIONS, STAGES, TASK, MAX_PEOPLE, PAGE } from '../js/label_model.js';
let bad = 0, n = 0; const ok = (c, m, x) => { n++; if (!c) { bad++; console.log('FAIL', m, x === undefined ? '' : JSON.stringify(x)); } };

// ---- a made-up result of the reader: two exchanges, one heated (S3) and one quiet (S0)
const msg = (n, speaker, band, stance, stage, extra = {}) => ({ n, speaker, t: 1000 + n * 60, band, stance, stage, stage_now: stage, quote: null, what: 'x', ...extra });
const heated = { episode_id: 'E001', fp: 'aaaaaaaaaaaa', ns: [1, 2, 3, 4, 5], window: { from_n: 1, to_n: 5, total: 5, shown: 5 }, summary: { messages: 5, replies: 4, disagreeing: 3, agreeing: 0, highest_stage: 'S3', highest_now: 'S1', calm_disagreement: false },
  messages: [msg(1, 'P1', 1, 'none', 'S0'), msg(2, 'P2', 3, 'disagree', 'S3', { quote: 'idiot' }), msg(3, 'P1', 2, 'disagree', 'S3'), msg(4, 'P2', 0, 'neutral', 'S3'), msg(5, 'P1', 0, 'agree', 'S3')] };
const quiet = { episode_id: 'E002', fp: 'bbbbbbbbbbbb', ns: [6, 7, 8], window: { from_n: 6, to_n: 8, total: 3, shown: 3 }, summary: { messages: 3, replies: 2, disagreeing: 1, agreeing: 1, highest_stage: 'S0', highest_now: 'S0', calm_disagreement: true },
  messages: [msg(6, 'P1', 1, 'none', 'S0'), msg(7, 'P2', 1, 'disagree', 'S0'), msg(8, 'P1', 0, 'agree', 'S0')] };
const T = { version: '0.1.0-unvalidated', rules: 'abcd1234', stages: { S0: 'Constructive / neutral', S1: 'Emerging tension', S2: 'Hostile incident', S3: 'Escalating conflict', S4: 'Polarization / breakdown' }, exchanges: [heated, quiet] };

// ---- the snapshot and the key
const snap = readerSnapshot(heated);
ok(snap.stage === 'S3' && snap.stage_now === 'S1' && snap.attacks.join() === '2' && snap.off_topic.join() === '3' && snap.helpful.join() === '4,5' && snap.disagreeing === 3 && snap.calm === false, 'the snapshot says what the reader said, in numbers', snap);
ok(itemKey(T, heated) === itemKey(T, JSON.parse(JSON.stringify(heated))) && itemKey(T, heated) !== itemKey(T, quiet), 'the key of a question is the same for the same exchange and differs between exchanges');
const read2 = JSON.parse(JSON.stringify(heated)); read2.messages[1].band = 2;
ok(itemKey(T, heated) !== itemKey(T, read2), 'another reading of the same exchange is another question');

// ---- a line of a label file
const line = labelLine(T, heated, { stance: 'right', said: 'wrong', stage: 'wrong', way: { said: 'too_sharp', stage: 'too_high', stance: 'too_many' } }, { reviewer: 'AB', when: '2026-11-12T10:00:00.000Z' });
ok(line.task === TASK && line.v === 2 && line.exchange === 'E001' && line.reviewer === 'AB' && line.answers.stance === 'right' && line.answers.said === 'wrong' && line.way.said === 'too_sharp' && line.way.stage === 'too_high', 'a line holds the answers and which way the wrong ones went');
ok(!('stance' in (line.way || {})), 'a way is only kept for an answer that was wrong');
ok(!('words' in line) && !JSON.stringify(line).includes('idiot'), 'no words in a line unless the box was ticked');
const withWords = labelLine(T, heated, { stance: 'right' }, { reviewer: 'AB', words: true });
ok(withWords.words.length === 1 && withWords.words[0].text === 'idiot' && withWords.words[0].n === 2, 'with the box ticked the marked words of the drawn messages come with their numbers');
ok(labelLine(T, heated, {}, {}) === null && labelLine(T, heated, { stance: 'maybe' }, {}) === null && labelLine(T, heated, null, {}) === null, 'no answer, no line');
ok(labelLine(T, heated, { stage: 'wrong', way: { stage: 'sideways' } }, {}).way === undefined, 'a way that is not one of the two is dropped');
ok(labelLine(T, heated, { stage: 'right' }, { reviewer: 'x'.repeat(100) }).reviewer.length === 40, 'a long name is cut');

// ---- reading a file back
const text = (...ls) => ls.map((l) => JSON.stringify(l)).join('\n') + '\n';
const back = parseLabelFile(text(line), 'a.jsonl');
ok(back.lines.length === 1 && back.bad === 0 && back.lines[0].exchange === 'E001' && back.lines[0].answers.said === 'wrong' && back.lines[0].way.stage === 'too_high' && back.lines[0].source === 'a.jsonl' && back.lines[0].reader.attacks.join() === '2', 'a line comes back as it went');
const evil = [
  '{"task":"disagreement_exchange","v":1,"chat":"c","item":"i","exchange":"E1","reader":{"stage":"S9"},"answers":{"stage":"right"}}',            // a stage that does not exist
  '{"task":"other","v":1}', '{"task":"disagreement_exchange","v":2}', 'not json', '[1,2,3]', 'null', '"text"', '{"__proto__":{"polluted":1},"task":"disagreement_exchange","v":1}',
  JSON.stringify({ ...line, answers: { stage: 'perhaps' } }), JSON.stringify({ ...line, answers: {} }), JSON.stringify({ ...line, item: 'x'.repeat(500) }), JSON.stringify({ ...line, exchange: 5 }),
];
const dmg = parseLabelFile([...evil, JSON.stringify(line)].join('\n'));
ok(dmg.lines.length === 1 && dmg.bad === evil.length && ({}).polluted === undefined, 'damaged, foreign and hostile lines are counted and left out; the good line stays', { good: dmg.lines.length, bad: dmg.bad });
const odd = parseLabelFile(JSON.stringify({ ...line, reader: { ...line.reader, attacks: [2, 'x', null, 7, ...Array(1000).fill(1)] }, extra: { deep: 1 }, reviewer: '  ' }));
ok(odd.lines.length === 1 && odd.lines[0].reader.attacks.length <= 400 && odd.lines[0].reader.attacks.every(Number.isFinite) && odd.lines[0].reviewer === 'Me' && !('extra' in odd.lines[0]), 'only the fields we know are kept, numbers are checked, an empty name is Me');
ok(parseLabelFile('').lines.length === 0 && parseLabelFile(null).bad === 0 && parseLabelFile('\n\n  \n').lines.length === 0, 'an empty file is nothing');
const big = parseLabelFile(Array(30000).fill('x').join('\n'));
ok(big.lines.length === 0 && big.bad >= 20000, 'a file with far too many lines is cut, and the rest is counted as not read', big.bad);
const crlf = parseLabelFile(JSON.stringify(line) + '\r\n' + JSON.stringify(line) + '\r\n');
ok(crlf.lines.length === 2, 'lines that end in carriage return and line feed are read');

// ---- more than one answer by one person for one exchange: the latest stands
const L1 = labelLine(T, heated, { stage: 'wrong', way: { stage: 'too_high' } }, { reviewer: 'AB', when: '2026-11-12T10:00:00.000Z' });
const L2 = labelLine(T, heated, { stage: 'right' }, { reviewer: 'AB', when: '2026-11-13T10:00:00.000Z' });
ok(latest([parseLabelFile(text(L1)).lines[0], parseLabelFile(text(L2)).lines[0]]).length === 1 && latest([L2, L1].map((l) => parseLabelFile(text(l)).lines[0]))[0].answers.stage === 'right', 'the latest answer of one person to one exchange stands, in whatever order the files come');

// ---- the counts
const mk = (who, ex, mine, when = '2026-11-12T10:00:00.000Z') => parseLabelFile(text(labelLine(T, ex, mine, { reviewer: who, when }))).lines[0];
const lines = [
  mk('AB', heated, { stance: 'right', said: 'right', stage: 'right' }),
  mk('AB', quiet, { stance: 'right', said: 'right', stage: 'wrong', way: { stage: 'too_low' } }),                        // the reader said S0 and the stage was too low: a miss
];
let t = tally(lines)[0];
ok(t.reviewer === 'AB' && t.exchanges === 2 && t.q.stage.right === 1 && t.q.stage.wrong === 1 && t.q.stage.ways.too_low === 1 && t.heated.checked === 1 && t.heated.false_alarms === 0 && t.quiet.checked === 1 && t.quiet.misses === 1, 'right and wrong are counted for each question, a miss at S0 or S1 is a miss', t);
const lines2 = [mk('CD', heated, { stage: 'wrong', said: 'wrong', way: { stage: 'too_high', said: 'too_sharp' } }), mk('CD', quiet, { stage: 'not_sure' })];
t = tally(lines2)[0];
ok(t.heated.checked === 1 && t.heated.false_alarms === 1 && t.quiet.checked === 0 && t.q.stage.not_sure === 1 && t.sharp.checked === 1 && t.sharp.too_sharp === 1, 'a false alarm is an exchange at S2 or higher whose stage was too high; not sure is counted apart', t);
ok(tally([mk('CD', heated, { stage: 'wrong' })])[0].q.stage.unsaid === 1 && tally([mk('CD', heated, { stage: 'wrong' })])[0].heated.false_alarms === 0, 'a wrong answer with no way is counted as such and is no false alarm');
ok(tally([]).length === 0 && tally([mk('A', heated, { stage: 'right' }), mk('B', heated, { stage: 'right' })]).length === 2, 'no lines, no counts; two names, two people');

// ---- two people
const A = [mk('AB', heated, { stance: 'right', said: 'wrong', stage: 'wrong' }), mk('AB', quiet, { stance: 'right', said: 'right', stage: 'right' })];
const B = [mk('CD', heated, { stance: 'right', said: 'wrong', stage: 'right' }), mk('CD', quiet, { stance: 'wrong', said: 'right', stage: 'right' })];
const ag = agreement([...A, ...B]);
ok(ag.length === 1 && ag[0].a === 'AB' && ag[0].b === 'CD' && ag[0].items === 2, 'two people who checked the same exchanges are one pair', ag);
ok(ag[0].q.stance.both === 2 && ag[0].q.stance.agree === 1 && ag[0].q.said.both === 2 && ag[0].q.said.agree === 2 && ag[0].q.stage.both === 2 && ag[0].q.stage.agree === 1, 'for each question: how many both answered, how many alike', ag[0].q);
ok(ag[0].q.said.reader_wrong === 1 && ag[0].q.said.reader_right === 1 && ag[0].q.stance.reader_right === 1 && ag[0].q.stage.reader_right === 1 && ag[0].q.stage.reader_wrong === 0, 'where both agree, the reader was right or wrong', ag[0].q);
ok(agreement([...A]).length === 0, 'one person is no pair');
const other = { ...T, exchanges: [{ ...heated, episode_id: 'E009' }] };
ok(agreement([...A, parseLabelFile(text(labelLine(other, other.exchanges[0], { stage: 'right' }, { reviewer: 'EF' }))).lines[0]]).length === 0, 'people who checked different chats are no pair');
const nots = agreement([mk('AB', heated, { stance: 'not_sure' }), mk('CD', heated, { stance: 'right' })]);
ok(nots.length === 1 && nots[0].q.stance.both === 0, 'not sure is not an answer to compare');


// ---- chats with no times: the key must still tell them apart (what the tab said about each message, and the fingerprint of the messages that the server makes)
const untimed = (what, extra = {}) => ({ episode_id: 'E001', ns: [1, 2, 3], window: { from_n: 1, to_n: 3, total: 3, shown: 3 }, summary: { messages: 3, replies: 2, disagreeing: 1, agreeing: 0, highest_stage: 'S1', highest_now: 'S1', calm_disagreement: false }, ...extra,
  messages: [1, 2, 3].map((k) => ({ n: k, speaker: 'P' + (1 + (k % 2)), t: null, band: 1, stance: k === 1 ? 'none' : 'disagree', stage_now: 'S1', what: what[k - 1], answers: k === 1 ? null : k - 1 })) });
ok(itemKey(T, untimed(['a', 'b', 'c'])) === itemKey(T, untimed(['a', 'b', 'c'])) && itemKey(T, untimed(['a', 'b', 'c'])) !== itemKey(T, untimed(['a', 'b', 'x'])), 'without times two chats that differ in what the tab said about a message get two keys');
ok(itemKey(T, untimed(['a', 'b', 'c'], { fp: 'aaaaaaaaaaaa' })) !== itemKey(T, untimed(['a', 'b', 'c'], { fp: 'bbbbbbbbbbbb' })) && itemKey(T, untimed(['a', 'b', 'c'], { fp: 'aaaaaaaaaaaa' })) === itemKey(T, untimed(['a', 'b', 'c'], { fp: 'aaaaaaaaaaaa' })), 'two chats that read alike are told apart by the fingerprint of their messages');

// ---- which way a wrong answer can go
ok(impliedWay('stage', { stage: 'S0' }) === 'too_low' && impliedWay('stage', { stage: 'S4' }) === 'too_high' && impliedWay('stage', { stage: 'S2' }) === undefined, 'at S0 a wrong stage can only be too low, at S4 only too high');
ok(impliedWay('said', { attacks: [], off_topic: [] }) === 'missed' && impliedWay('said', { attacks: [2], off_topic: [] }) === undefined, 'with nothing marked sharp a wrong reading can only have missed some');
ok(impliedWay('stance', { disagreeing: 0, replies: 4 }) === 'too_few' && impliedWay('stance', { disagreeing: 4, replies: 4 }) === 'too_many' && impliedWay('stance', { disagreeing: 2, replies: 4 }) === undefined, 'with no disagreeing reply a wrong count can only be too few, with all of them only too many');
ok(waysFor('stage', { stage: 'S0' }).join() === 'too_low' && waysFor('stage', { stage: 'S2' }).join() === 'too_high,too_low', 'only the ways that can apply are offered');
const noWay = (ex, mine) => parseLabelFile(text(labelLine(T, ex, mine, { reviewer: 'NW' }))).lines[0];
let tw = tally([noWay(quiet, { stage: 'wrong' }), noWay(heated, { stage: 'wrong' })])[0];
ok(tw.quiet.misses === 1 && tw.q.stage.unsaid === 1 && tw.heated.false_alarms === 0 && tw.heated.all === 1 && tw.heated.checked === 1 && tw.quiet.all === 1, 'a wrong stage with no way is a miss at S0 (the way is implied) and counted as "no way said" at S3', tw);
ok(tw.sharp.all === 1 && tw.sharp.checked === 0, 'the groups say how many exchanges the person checked and how many of them were answered');

// ---- the later answer to each question stands, the other questions stay
const early = parseLabelFile(text(labelLine(T, heated, { stance: 'wrong', way: { stance: 'too_many' }, said: 'right', stage: 'wrong', way2: 1 }, { reviewer: 'AB', when: '2026-11-12T10:00:00.000Z' }))).lines[0];
const later = parseLabelFile(text(labelLine(T, heated, { stage: 'right' }, { reviewer: 'AB', when: '2026-11-13T10:00:00.000Z' }))).lines[0];
const merged = latest([early, later]);
ok(merged.length === 1 && merged[0].answers.stance === 'wrong' && merged[0].answers.said === 'right' && merged[0].answers.stage === 'right' && !('stage' in merged[0].way), 'a later line answers only the questions it answers; the others of the earlier line stay, and the way of a changed answer goes', merged);
ok(repeated([early, later]) === 1 && repeated([early, mk('CD', heated, { stage: 'right' })]) === 0, 'lines that repeat a name and an exchange are counted');

// ---- too many names
const many = Array.from({ length: 40 }, (_, k) => JSON.stringify({ ...line, reviewer: 'N' + k })).join('\n');
const cap = parseLabelFile(many);
ok(cap.lines.length === MAX_PEOPLE && cap.bad === 20, 'a file keeps lines of at most 20 names and counts the rest as not read', { read: cap.lines.length, bad: cap.bad });
const pairsOf = agreement(cap.lines);
ok(pairsOf.length <= (MAX_PEOPLE * (MAX_PEOPLE - 1)) / 2 && agreement(cap.lines, ['N0', 'N1']).length === 1 && agreement(cap.lines, ['N0']).length === 0, 'at most 190 pairs are made, or only the people asked for');

ok(ANSWERS.length === 3 && QUESTIONS.join() === 'stance,said,stage', 'three answers, three questions');

// ---- the key of the exchange itself: the same for every reading of it
const reread = JSON.parse(JSON.stringify(heated)); reread.messages[1].band = 2; reread.messages[2].stance = 'neutral'; reread.summary.highest_stage = 'S4'; reread.episode_id = 'E007';
ok(exchangeKey(T, heated) === exchangeKey(T, reread) && itemKey(T, heated) !== itemKey(T, reread), 'the key of the exchange does not change when the reading changes (nor does it hold the number of the exchange); the key of the question does');
ok(exchangeKey(T, heated) !== exchangeKey(T, quiet) && exchangeKey(T, heated) !== exchangeKey(T, { ...heated, fp: 'cccccccccccc' }) && exchangeKey(T, heated) !== exchangeKey(T, { ...heated, ns: [1, 2, 3, 4, 6] }), 'another exchange, another text or other message numbers: another key');
ok(exchangeKey(T, { ...heated, fp: undefined }) === '' && exchangeKey(T, { ...heated, fp: '' }) === '' && exchangeKey(T, { ...heated, fp: 7 }) === '' && exchangeKey(T, null) === '', 'with no fingerprint there is no key of the exchange');
ok(!('xkey' in labelLine(T, { ...heated, fp: undefined }, { stage: 'right' }, {})) && labelLine(T, heated, { stage: 'right' }, {}).xkey === exchangeKey(T, heated), 'a line carries the key of the exchange when there is one');
ok(currentReading({ exchanges: [heated, { ...quiet, fp: undefined }] }).size === 1 && currentReading(null).size === 0 && currentReading({}).size === 0 && currentReading(T).get(exchangeKey(T, heated)).stage === 'S3', 'the reading now is by the key of the exchange, and an exchange with no key is not in it');

// ---- the stage it really was
const named = labelLine(T, heated, { stage: 'wrong', way: { stage: 'too_low' }, truth: { stage: 'S2' } }, { reviewer: 'AB', when: '2026-11-12T10:00:00.000Z' });
ok(named.truth.stage === 'S2' && named.way.stage === 'too_high', 'a wrong stage that names the real one is written with it, and the way is made from it (a way that was passed in is overruled)', named);
ok(!('truth' in labelLine(T, heated, { stage: 'wrong', truth: { stage: 'S3' } }, {})) && !('truth' in labelLine(T, heated, { stage: 'right', truth: { stage: 'S1' } }, {})) && !('truth' in labelLine(T, heated, { stage: 'wrong', truth: { stage: 'S9' } }, {})) && !('truth' in labelLine(T, heated, { stage: 'not_sure', truth: { stage: 'S1' } }, {})),
  'the real stage is only kept for a wrong answer, when it is a stage and not the stage the reader said');
ok(labelLine(T, heated, { stage: 'wrong', truth: { stage: 'S4' } }, {}).way.stage === 'too_low' && labelLine(T, quiet, { stage: 'wrong', truth: { stage: 'S2' } }, {}).way.stage === 'too_low', 'a higher real stage makes a stage that was too low');
ok(stagesFor({ stage: 'S3' }).join() === 'S0,S1,S2,S4' && stagesFor(null).length === 5 && STAGES.length === 5, 'a wrong stage can name any stage but the one the reader said');
const parsedTruth = parseLabelFile(text(named), 'f.jsonl').lines[0];
ok(parsedTruth.truth.stage === 'S2' && parsedTruth.xkey === exchangeKey(T, heated) && parsedTruth.reader.rules === 'abcd1234', 'the real stage, the key of the exchange and the id of the rules come back from a file');
const v1 = JSON.parse(JSON.stringify(line)); v1.v = 1; delete v1.xkey; delete v1.reader.rules;
const oldForm = parseLabelFile(text(v1), 'old.jsonl');
ok(oldForm.lines.length === 1 && oldForm.bad === 0 && oldForm.lines[0].xkey === '' && oldForm.lines[0].reader.rules === '' && oldForm.lines[0].way.stage === 'too_high' && !('truth' in oldForm.lines[0]), 'a file of the first form is still read (it has no key of the exchange and no real stage)');
ok(parseLabelFile(text({ ...line, v: 3 })).lines.length === 0 && parseLabelFile(text({ ...line, v: '2' })).lines.length === 0, 'a form that is not known is not read');
const hostile = [{ ...named, truth: { stage: 'S9' } }, { ...named, truth: { stage: 'S3' } }, { ...named, truth: 'S2' }, { ...named, truth: ['S2'] }, { ...named, xkey: 'x'.repeat(100) }, { ...named, xkey: 5 }, { ...line, answers: { stage: 'right' }, truth: { stage: 'S1' } }]
  .map((l) => parseLabelFile(JSON.stringify(l)).lines[0]);
ok(hostile.length === 7 && hostile.every(Boolean) && [0, 1, 2, 3, 6].every((k) => !('truth' in hostile[k])) && hostile[4].xkey === '' && hostile[5].xkey === '' && hostile[4].truth.stage === 'S2',
  'a real stage that is not a stage, is the one the reader said, is not in the shape, or goes with a Right answer is dropped; a key that is too long or not text is dropped; the line stays');
const mt = (who, ex, mine, when = '2026-11-12T10:00:00.000Z', source = '') => parseLabelFile(text(labelLine(T, ex, mine, { reviewer: who, when })), source).lines[0];
const t1 = mt('AB', heated, { stage: 'wrong', truth: { stage: 'S2' } }), t2 = mt('AB', heated, { stage: 'wrong', truth: { stage: 'S1' } }, '2026-11-13T10:00:00.000Z');
const t3 = mt('AB', heated, { stance: 'right' }, '2026-11-14T10:00:00.000Z'), t4 = mt('AB', heated, { stage: 'right' }, '2026-11-15T10:00:00.000Z');
ok(latest([t1, t2])[0].truth.stage === 'S1' && latest([t2, t1])[0].truth.stage === 'S1', 'the later real stage stands, in whatever order the lines come');
ok(latest([t1, t3])[0].truth.stage === 'S2' && latest([t1, t3])[0].answers.stance === 'right', 'a later line that does not answer the stage keeps the real stage of the earlier one');
ok(!('truth' in latest([t1, t4])[0]) && latest([t1, t4])[0].answers.stage === 'right', 'a later Right answer drops the real stage');
ok(trueStage(t1) === 'S2' && trueStage(t4) === 'S3' && trueStage(parseLabelFile(text(L1)).lines[0]) === undefined && trueStage(mk('AB', heated, { stage: 'not_sure' })) === undefined && trueStage(mk('AB', heated, { stance: 'right' })) === undefined,
  'the real stage is the one named when the answer was Wrong, the stage the reader said when it was Right, and nothing when it is not known');

// ---- the stage the tab said against the stage it was
const variant = (ex, id, fp) => ({ ...ex, episode_id: id, fp });
const tr = tally([
  mt('GH', heated, { stage: 'wrong', truth: { stage: 'S1' } }),                                  // said S3, was S1: too high, a false alarm
  mt('GH', quiet, { stage: 'wrong', truth: { stage: 'S3' } }),                                   // said S0, was S3: too low, a miss
  mt('GH', variant(heated, 'E003', 'dddddddddddd'), { stage: 'right' }),                          // said S3, was S3
  mt('GH', variant(quiet, 'E004', 'eeeeeeeeeeee'), { stage: 'not_sure' }),                        // not known
])[0];
ok(tr.exchanges === 4 && tr.stages.known === 3 && tr.stages.matrix[3][1] === 1 && tr.stages.matrix[0][3] === 1 && tr.stages.matrix[3][3] === 1, 'the stage the tab said against the stage it was: a Right answer is the same stage, a Wrong one that names the stage is another, Not sure is left out', tr.stages);
ok(tr.q.stage.ways.too_high === 1 && tr.q.stage.ways.too_low === 1 && tr.heated.false_alarms === 1 && tr.quiet.misses === 1 && tr.q.stage.unsaid === 0 && tr.heated.checked === 2 && tr.quiet.checked === 1, 'the way of a wrong stage is made from the stage that was named, so false alarms and misses need no second answer', tr);
const up = tally([mt('GH', heated, { stage: 'wrong', truth: { stage: 'S4' } })])[0];
ok(up.q.stage.ways.too_low === 1 && up.heated.false_alarms === 0 && up.stages.matrix[3][4] === 1 && up.stages.known === 1, 'a heated exchange whose real stage is higher is a wrong stage that is too low, and no false alarm');
ok(tally([mt('GH', heated, { stage: 'wrong', way: { stage: 'too_high' } })])[0].stages.known === 0 && tally([mt('GH', heated, { stage: 'wrong', way: { stage: 'too_high' } })])[0].heated.false_alarms === 1, 'a wrong stage with only a way (the first form) is a false alarm but has no real stage');

// ---- two people on the stage it really was
const g1 = mt('AB', heated, { stage: 'wrong', truth: { stage: 'S2' } }), g2 = mt('CD', heated, { stage: 'wrong', truth: { stage: 'S2' } }), g3 = mt('EF', heated, { stage: 'wrong', truth: { stage: 'S1' } });
const ag3 = agreement([g1, g2, g3]), pair = (a, b) => ag3.find((p) => p.a === a && p.b === b);
ok(ag3.length === 3 && pair('AB', 'CD').truth.both === 1 && pair('AB', 'CD').truth.same === 1 && pair('AB', 'EF').truth.both === 1 && pair('AB', 'EF').truth.same === 0, 'two people who both name the real stage: how many named the same one', ag3.map((p) => [p.a, p.b, p.truth]));
ok(pair('AB', 'EF').q.stage.agree === 1 && pair('AB', 'EF').q.stage.reader_wrong === 1, 'both said Wrong, so they are alike on the answer, and the real stages tell they were not alike on the stage');
const g4 = mt('GH', reread, { stage: 'wrong', truth: { stage: 'S2' } });                                  // another reading of the same exchange
const cross = agreement([g1, g4]);
ok(cross.length === 1 && cross[0].items === 0 && cross[0].truth.both === 1 && cross[0].truth.same === 1, 'two people who checked different readings of one exchange are compared on the stage it really was', cross);
ok(agreement([g1, mt('GH', quiet, { stage: 'wrong', truth: { stage: 'S2' } })]).length === 0, 'two people who checked different exchanges are no pair');

// ---- a newer reading scored against saved labels
const file = (who, ex, mine, name = 'file a.jsonl') => mt(who, ex, mine, '2026-11-12T10:00:00.000Z', name);
const newer = JSON.parse(JSON.stringify(T)); newer.rules = 'newrules1';
newer.exchanges[0].summary.highest_stage = 'S2'; newer.exchanges[1].summary.highest_stage = 'S1';
const sc = rescore([file('AB', heated, { stage: 'wrong', truth: { stage: 'S2' } }), file('AB', quiet, { stage: 'right' })], currentReading(newer), newer.rules);
ok(sc.length === 1 && sc[0].reviewer === 'AB' && sc[0].labels === 2 && sc[0].found === 2 && sc[0].missing === 0 && sc[0].same === 1 && sc[0].high === 1 && sc[0].low === 0, 'a newer reading is scored against the real stages in saved files: the same, too high, too low', sc);
ok(sc[0].changed === 2 && sc[0].better === 1 && sc[0].worse === 1 && sc[0].other_rules === 2 && sc[0].old_form === 0, 'what changed since the labels were made: for the better, for the worse, and labels made with other rules', sc);
const unchanged = rescore([file('AB', heated, { stage: 'right' })], currentReading(T), T.rules);
ok(unchanged[0].same === 1 && unchanged[0].changed === 0 && unchanged[0].other_rules === 0, 'the same reading and the same rules: nothing changed');
const low = rescore([file('AB', quiet, { stage: 'wrong', truth: { stage: 'S3' } })], currentReading(T), T.rules);
ok(low[0].low === 1 && low[0].high === 0 && low[0].same === 0, 'a reading below the real stage is too low');
const gone = JSON.parse(JSON.stringify(T)); gone.exchanges = [gone.exchanges[1]];
const miss = rescore([file('AB', heated, { stage: 'right' })], currentReading(gone), gone.rules);
ok(miss[0].labels === 1 && miss[0].found === 0 && miss[0].missing === 1 && miss[0].same === 0, 'a label of an exchange that is not in the result now is counted as not found');
ok(rescore([mt('ZZ', heated, { stage: 'right' }, '2026-11-12T10:00:00.000Z', PAGE)], currentReading(newer), newer.rules).length === 0, 'answers on the page are not scored again: they are about the reading on the page');
const ofold = rescore(parseLabelFile(text(v1), 'file old.jsonl').lines, currentReading(T), T.rules);
ok(ofold.length === 1 && ofold[0].labels === 0 && ofold[0].old_form === 1 && ofold[0].found === 0, 'lines with no key of the exchange are counted apart, and cannot be scored');
const two = rescore([file('AB', heated, { stage: 'right' }), file('CD', quiet, { stage: 'right' }), file('CD', heated, { stage: 'not_sure' })], currentReading(T), T.rules);
ok(two.length === 2 && two.every((r) => r.labels === 1 && r.found === 1), 'each person is scored on their own; a Not sure has no real stage');
const moved = rescore([file('AB', { ...heated, episode_id: 'E050' }, { stage: 'right' })], currentReading(T), T.rules);
ok(moved[0].found === 1 && moved[0].same === 1, 'the number of the exchange does not matter: it is found by its messages');
ok(rescore([], currentReading(T), T.rules).length === 0 && rescore([file('AB', heated, { stance: 'right' })], currentReading(T), T.rules).length === 0, 'no labels with a real stage, nothing to score');

// ---- found by the review round: merging, the key of a question, the time of a stage answer, how many exchanges were checked, damaged input
const v1like = (l) => { const o = JSON.parse(JSON.stringify(l)); o.v = 1; delete o.xkey; delete o.reader.rules; return parseLabelFile(JSON.stringify(o), 'file old.jsonl').lines[0]; };
const m1 = mt('AB', heated, { stage: 'wrong', way: { stage: 'too_high' } }, '2026-11-12T10:00:00.000Z', 'file old.jsonl'), m2 = mt('AB', heated, { stage: 'wrong', truth: { stage: 'S1' } }, '2026-11-13T10:00:00.000Z', 'file new.jsonl');
const keyless = { ...m1, xkey: '' };
const mg = latest([keyless, m2])[0];
ok(mg.xkey === exchangeKey(T, heated) && mg.truth.stage === 'S1' && rescore([keyless, m2], currentReading(T), T.rules)[0].labels === 1 && rescore([keyless, m2], currentReading(T), T.rules)[0].old_form === 0, 'a line of the first form (no key) followed by a line that has one: the merged line has the key, so its real stage can be scored', mg);
ok(latest([m2, keyless])[0].xkey === exchangeKey(T, heated), 'the key stays when the line without one is the later one');
const hs = (s, w = {}) => ({ ...JSON.parse(JSON.stringify(heated)), summary: { ...heated.summary, highest_stage: s }, window: { ...heated.window, ...w } });
ok(itemKey(T, hs('S3')) === itemKey(T, hs('S3')) && itemKey(T, hs('S3')) !== itemKey(T, hs('S2')) && itemKey(T, hs('S3')) !== itemKey(T, hs('S3', { total: 80 })), 'the key of a question holds what the questions say: the highest stage and the length of the whole talk');
ok(itemKey(T, { ...heated, summary: { ...heated.summary, disagreeing: 4 } }) !== itemKey(T, heated), 'the count of disagreeing replies is part of the question too');
const readingB = JSON.parse(JSON.stringify(heated)); readingB.messages[1].band = 2;                                          // another reading of the same exchange, also at S3
const stageOnA = mt('AB', heated, { stage: 'wrong', truth: { stage: 'S1' } }, '2026-11-12T10:00:00.000Z', 'file a.jsonl');
const stageOnB = mt('AB', readingB, { stage: 'wrong', truth: { stage: 'S4' } }, '2026-11-13T10:00:00.000Z', 'file b.jsonl');
const stanceOnA = mt('AB', heated, { stance: 'right' }, '2026-11-14T10:00:00.000Z', 'file c.jsonl');
const nowS2 = JSON.parse(JSON.stringify(T)); nowS2.exchanges[0].summary.highest_stage = 'S2';
const w1 = rescore([stageOnA, stageOnB], currentReading(nowS2), nowS2.rules)[0], w2 = rescore([stageOnA, stageOnB, stanceOnA], currentReading(nowS2), nowS2.rules)[0];
ok(w1.low === 1 && w1.high === 0 && w2.low === 1 && w2.high === 0, 'the real stage that counts is the latest stage answer of the person, not the latest line that touched a reading of the exchange', { w1, w2 });
const six = Array.from({ length: 6 }, (_, k) => variant(heated, 'E1' + k, 'f'.repeat(11) + k));
const twice = six.flatMap((ex) => [mt('AB', ex, { stage: 'right' }), mt('AB', { ...JSON.parse(JSON.stringify(ex)), messages: ex.messages.map((m, i) => (i === 1 ? { ...m, band: 2 } : m)) }, { stage: 'right' })]);
const tt = tally(twice)[0];
ok(tt.exchanges === 12 && tt.distinct === 6 && tally([mt('AB', heated, { stage: 'right' }), mt('AB', quiet, { stage: 'right' })])[0].distinct === 2, 'the count says how many readings were checked and of how many exchanges: one exchange checked under two readings is one exchange', tt);
const goodLine = JSON.stringify(labelLine(T, heated, { stage: 'right' }, { reviewer: 'AB' }));
ok(parseLabelFile(Array(20000).fill(goodLine).join('\n') + '\n').bad === 0 && parseLabelFile(Array(20001).fill(goodLine).join('\n') + '\n').bad === 1, 'an empty last line is not a line that was not read; one line beyond the cap is');
const eLine = (eng) => parseLabelFile(JSON.stringify(labelLine(T, heated, { stage: 'right' }, { reviewer: 'AB', when: '2026-11-12T10:00:00.000Z', engine: eng })), 'file e.jsonl').lines[0];
ok(eLine('rules').reader.engine === 'rules' && eLine().reader.engine === '' && eLine('x'.repeat(100)).reader.engine.length === 60 && eLine(7).reader.engine === '', 'a line says which engine read the chat (a short text; none when it is not given)');
const eng = (a, b) => rescore([eLine(a)], currentReading(T), T.rules, b)[0];
ok(eng('rules', 'openai:gpt').other_engine === 1 && eng('rules', 'rules').other_engine === 0 && eng(undefined, 'rules').other_engine === 0 && eng('rules', undefined).other_engine === 0, 'labels made with another engine are counted; no engine on either side is no difference');
const dmg2 = JSON.parse(goodLine); delete dmg2.reader.disagreeing; delete dmg2.reader.attacks; delete dmg2.reader.off_topic; dmg2.answers = { stance: 'wrong', said: 'wrong' };
const dt = tally(parseLabelFile(JSON.stringify(dmg2)).lines)[0];
ok(Object.keys(dt.q.stance.ways).length === 0 && Object.keys(dt.q.said.ways).length === 0 && dt.q.stance.unsaid === 1 && dt.q.said.unsaid === 1, 'a damaged line with no numbers is no evidence for a way: the wrong answers are counted as not saying which way', dt);
ok([{ ...heated, ns: '1,2,3' }, { ...heated, ns: 5 }, { ...heated, ns: {} }].every((e) => exchangeKey(T, e) === exchangeKey(T, { ...heated, ns: [] }) && typeof itemKey(T, e) === 'string' && labelLine({ ...T, exchanges: [e] }, e, { stage: 'right' }, {}).xkey === exchangeKey(T, { ...heated, ns: [] })), 'a damaged list of message numbers does not stop anything');
const crowd = Array.from({ length: 300 }, (_, k) => mt('N' + String(k).padStart(3, '0'), k % 2 ? heated : quiet, { stage: 'right' }, '2026-11-12T10:00:00.000Z', 'file crowd.jsonl'));
const cr = rescore([...crowd, ...crowd.slice(0, 10).map((l) => ({ ...l, item: l.item + 'x', xkey: l.xkey }))], currentReading(T), T.rules);
ok(cr.length === MAX_PEOPLE && cr.every((r) => r.labels >= 1) && cr[0].reviewer === 'N000', 'with many names the scoring is capped at 20 and ordered the same way every time', cr.slice(0, 2));
// ---- the banter level a label was made at (2026-11-13): a line says it, a label made at another level is counted as that
const Tb = { ...T, banter: 'relaxed' };
const bLine = (t, extra = {}) => parseLabelFile(JSON.stringify({ ...labelLine(t, heated, { stage: 'right' }, { reviewer: 'AB', when: '2026-11-12T10:00:00.000Z' }), ...extra }), 'file b.jsonl').lines[0];
ok(labelLine(Tb, heated, { stage: 'right' }, {}).reader.banter === 'relaxed' && bLine(Tb).reader.banter === 'relaxed' && bLine(T).reader.banter === '', 'a line says which banter level the reading was made at (nothing when the result does not say)');
ok(labelLine({ ...T, banter: 'loud' }, heated, { stage: 'right' }, {}).reader.banter === undefined && [7, {}, [], null, 'RELAXED', ' strict'].every((v) => bLine(Tb, { reader: { ...labelLine(Tb, heated, { stage: 'right' }, {}).reader, banter: v } }).reader.banter === ''), 'a level that is not one of the three is not kept, from the page or from a file');
const nowB = { ...T, banter: 'standard', rules: 'standard1' };
const at = (lvl, rules) => bLine({ ...T, banter: lvl, rules });
const sb = (line) => rescore([line], currentReading(nowB), nowB.rules, undefined, nowB.banter)[0];
ok(sb(at('relaxed', 'relaxed1')).other_banter === 1 && sb(at('relaxed', 'relaxed1')).other_rules === 0, 'a label made at another banter level is counted as that, and not as another list of words as well', sb(at('relaxed', 'relaxed1')));
ok(sb(at('standard', 'oldrules1')).other_banter === 0 && sb(at('standard', 'oldrules1')).other_rules === 1, 'a label made at the same level with other word lists is another list of words');
ok(sb(at(undefined, 'oldrules1')).other_banter === 0 && sb(at(undefined, 'oldrules1')).other_rules === 1, 'a label from before the level was written down: the id of the rules is all there is to compare');
ok(sb(at('standard', 'standard1')).other_banter === 0 && sb(at('standard', 'standard1')).other_rules === 0, 'the same level and the same rules: nothing is counted');
ok(rescore([at('relaxed', 'relaxed1')], currentReading(nowB), nowB.rules)[0].other_banter === 0 && rescore([at('relaxed', 'relaxed1')], currentReading(nowB), nowB.rules)[0].other_rules === 1, 'a call that gives no level for the reading now counts as before');
ok(sb(at('relaxed', 'relaxed1')).found === 1 && sb(at('relaxed', 'relaxed1')).same === 1, 'a label made at another level is still scored against the reading now');

console.log(bad ? `FAILED: ${n} label model checks, ${bad} failed` : `ok: ${n} label model checks passed`); process.exit(bad ? 1 : 0);
