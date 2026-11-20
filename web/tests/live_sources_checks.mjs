import assert from 'node:assert/strict';
import { channelOf, CHANNEL, errText, rowText } from '../js/live_sources.js';
globalThis.document = { createElement: () => ({}) };
for (const [i, o] of [['Twitch.tv/Some_Name', 'some_name'], ['https://www.twitch.tv/abc123?x=1', 'abc123'], ['#chan', 'chan'], ['  Foo ', 'foo']]) assert.equal(channelOf(i), o);
assert.ok(CHANNEL.test('abc_1')); assert.ok(!CHANNEL.test('ab')); assert.ok(!CHANNEL.test('bad name'));
assert.match(errText({ code: 'already' }), /already/); assert.equal(errText({ message: 'x' }), 'x');
assert.equal(rowText({ label: 'Twitch a', messages_in_window: 3, people: 2 }), 'Twitch a: 3 messages, 2 people');
console.log('ok: live sources checks passed');
