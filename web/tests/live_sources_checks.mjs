import assert from 'node:assert/strict';
import { summaryOf, channelOf, CHANNEL, errText, rowText } from '../js/live_sources.js';
globalThis.document = { createElement: () => ({}) };
for (const [i, o] of [['Twitch.tv/Some_Name', 'some_name'], ['https://www.twitch.tv/abc123?x=1', 'abc123'], ['#chan', 'chan'], ['  Foo ', 'foo']]) assert.equal(channelOf(i), o);
assert.ok(CHANNEL.test('abc_1')); assert.ok(!CHANNEL.test('ab')); assert.ok(!CHANNEL.test('bad name'));
assert.match(errText({ code: 'already' }), /already/); assert.equal(errText({ message: 'x' }), 'x');
assert.equal(rowText({ label: 'Twitch a', messages_in_window: 3, people: 2 }), 'Twitch a: 3 messages, 2 people');
const S = summaryOf({ summary: { messages_read: 12, participants: ['P1', 'P2'] }, flags: [{ behaviour: { name: 'A' }, risk: { value: 1, level_name: 'Low' }, actor: 'P1', target: 'P2', occurrences: 2 }, { behaviour: { name: 'B' }, risk: { value: 3, level_name: 'Moderate' }, actor: 'P2', target: 'P1', occurrences: 1 }] });
assert.match(S.head, /12 messages from 2 people/); assert.match(S.head, /2 finds/); assert.match(S.top[0], /^B \(Moderate\): P2 to P1/);
assert.match(summaryOf({}).head, /Nothing found/);
console.log('ok: live sources checks passed');
{
  const { titleOf, kindName, sizeText, canRead, TABS } = await import('../js/sources_page.js');
  assert.equal(kindName({ k: 'yt' }), 'YouTube'); assert.equal(sizeText({ messages: 4, people: 2 }), '4 messages, 2 people'); assert.equal(sizeText({ messages_in_window: 9, people: 3 }), '9 messages, 3 people');
  assert.equal(titleOf({ k: 'twl', label: 'Twitch live #demo' }), 'Twitch live #demo'); assert.equal(titleOf({ k: 'text', label: 'chat.txt' }), 'Text file: chat.txt'); assert.ok(canRead({ status: 'Ready' })); assert.ok(!canRead({ status: 'Add who spoke' })); assert.deepEqual(TABS.map((t) => t[0]), ['live', 'upload', 'scrape']);
  console.log('ok: sources page helpers passed');
}
